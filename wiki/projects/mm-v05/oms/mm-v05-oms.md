# Component 6: Order Management and Execution Lifecycle (`mm-oms`)

Status: confirmed

## Review state

| Field | Current value |
| --- | --- |
| Revision | `0.2` |
| Phase | Confirmed (accepted Revision `0.2`, confirmed by Destin 2026-12-24) |
| Equal peers | Gemini Neon and Astra 6.3 |
| Last completed action | [Neon Round 3](neon-round-3.md) accepted `0.2` as written; founder confirmed `0.2` and authorized Phase 0 implementation (2026-12-24) |
| Open decisions | None (design review closed; live venue qualification gates tracked in §5) |
| Next action | Phase 0 implementation and single Neon `XHigh` audit complete (`302/302` workspace tests across `dev` and `dst`); ready for local commit and Component 7 (`mm-sim` exchange simulation and fill modeling) |

---

## 1. Objectives, boundaries and dependencies

This specification defines `crates/mm-oms` (deterministic order lifecycle state machine, linked replacements, wire-leg evidence, pre-flight capability/SMP/reservation tracking, reconciliation, and own-visible depth projection) and its integration into `crates/mm-engine`, `crates/mm-accounting`, `crates/mm-types`, and `crates/mm-sim`, against `mm_v05@d1373b5`, the architecture blueprint and confirmed Components 1–5. See [[projects/mm-v05/mm-v05-architecture|Architecture]] §§3.5–3.6, 4.1, 5, 9; [[projects/mm-v05/margin_and_accounting/mm-v05-margin-and-accounting|AC 0.4]] §§3, 5.4–5.5, 6.3–6.4; [[projects/mm-v05/event-engine/mm-v05-event-engine|EE 0.3]] §§3, 5.3, 7.3, 9, 11; [[projects/mm-v05/instrument-identity/mm-v05-instrument-identity|II 0.3]] §§4.3, 5.3, 6–8; [[projects/mm-v05/capture-and-storage/mm-v05-capture-and-storage|CS 0.3]] §8.1; and [[projects/mm-v05/order-book/mm-v05-order-book|OB 0.2]] §§2.6–2.8.

**Fail-Closed > Clever.** One fenced owner per physical account serializes strategy and manual actions. Preserve each generation’s original account, attribution, terms and wire evidence through reassignment. Ambiguous sends retain full worst-case exposure until reconciled. Timers never synthesize terminal closure, flat positions never prove zero missed fills, and unresolved reconciliation drift immediately halts new risk while keeping authenticated cancellation and physical fact ingestion alive.

### 1.1 Crate DAG and workspace constraints (Settled)
- **Dependency edge:** `mm-engine → mm-oms → mm-types` (+ `serde`, optional `thiserror` only). `mm-oms` MUST NOT depend on `mm-format`, `mm-refdata`, `mm-book`, `mm-accounting`, or `mm-risk`.
- **Determinism:** `#![forbid(unsafe_code)]`, `BTreeMap`/`BTreeSet` only, checked integer arithmetic, exhaustive matches (`wildcard_enum_match_arm = "deny"`), `#[serde(deny_unknown_fields)]`, zero floats/I/O/wall-clock/RNG. Bound containers before mutation. Reject oversize proposals and stop if facts cannot be retained.
- **Engine & accounting seams:**
  - `mm-engine` owns orchestration: refdata pre-flight (`TradingSpec`), portfolio risk/locate checks, book visibility adaptation, unified `PrivateEventGroup` dispatch, and durability release gating.
  - `mm-accounting` adds one narrow pure readback `Ledger::applied_fill_contribution(&self, eid: &EconomicEventId) -> Option<AppliedFillContribution>` (`{ applied_revision, net_signed_qty, qty_scale, is_busted }`) so `mm-engine` passes exact net credited deltas to `mm-oms` without duplicating ledger revision logic.

---

## 2. Technical contract

### 2.1 Deterministic identity and epoch isolation (Settled)
- **Nonzero `OrderId` (`mm-types/src/id.rs`):** Tighten `OrderId` to `define_nonzero_u64_id!` (`NonZeroU64`), allocated sequentially from `1` with checked increment in emission order (exhaustion halts issuance before publication). Never reuse an emitted ID, including locally suppressed placements.
- **Canonical 128-bit generation key:**
  - `ClientOrderId = (u128::from(issuance_epoch) << 64) | u128::from(order_id.get())`, where `issuance_epoch: u64` (`>= 1`, distinct from trading `SessionId`) is durably allocated and monotonically rotated on live restart after fencing the prior writer (replay reproduces the recorded bootstrap epoch verbatim).
  - Validate both halves as nonzero for every local key. Key all OMS order tables, active reservations, cancel targets, and aliases by full **`ClientOrderId`** so a surviving pre-crash `(epoch 7, seq 1)` never collides with newly issued `(epoch 8, seq 1)`.
  - Key each outbound wire request leg by `(issuing_epoch, engine_seq, output_ordinal, leg_index)`.
- **Venue aliases:** Scope opaque `VenueOrderId` by `(Environment, Venue, ProductScope, PhysicalAccount, symbol/client/date scope)` and persist lossless aliases before release (retaining IBKR session order ID, persistent identity, and reference distinctly). Retire Phase 0's `"order:<u64>"` string correlation hack (`engine.rs:55–96`).

### 2.2 Order lifecycle, linked replace and wire evidence (`F2`–`F4`, `F6`)

**D-01 · Nine states per generation.** Open states are `PendingSubmit (S)`, `Resting (R)`, `PendingCancel (C)`, `PendingSubmitAndCancel (SC)` and `PendingFill (P)`. Terminal states are `Filled (F)`, `Canceled (X)`, `Rejected (J)` and `Expired (E)`. `C` means retirement pending. A partial fill changes quantity. Neither state nor acceptance proves public display.

| Ordered evidence | Transition and required action |
| --- | --- |
| Commit a creation | Allocate once and enter `S`. Only commit creates a local generation. |
| Authenticated cancel demand | `S → SC`, `R → C`. Persist independent `cancel_demand: bool` for each possible survivor. Coalesce only with an actual covering cancel. Target now if permitted, otherwise defer. Query gaps in `P`. Terminal orders stay closed. |
| Pre-ack cancel returns “gone” | Stay `SC`. On first acceptance or partial execution move to `C` and retry the deferred cancel once if needed. Inconclusive cancels retain demand and trigger a query. |
| Acceptance or unique partial execution | `S → R`, `SC → C`, `R/C` stay. A compatible late ack in `P` or terminal only binds aliases. |
| Cancel aborted or definitively refused | Undo only that cancel. Return `SC → S` if unaccepted or `C → R` on proven live remainder only when no retirement or demand remains. Pursue persistent demand separately. |
| Definitive venue refusal of creation with zero executions | `S/SC → J(VenueRejected)`. A refused edit or cancel never rejects the original creation. |
| Proven-unsent creation (D-02) | `S/SC → J(LocalSuppressed)` under the proof rule below. Resolve deferred cancellation locally. |
| Compatible complete execution | `S/R/C/SC/P → F`, even before acceptance. No later acknowledgement can reopen it. |
| Final cancel, expiry or reported completion | With complete executions close `X/E` for unfilled remainder or `F` at full size. Otherwise enter `P`, record destination and cumulative when known, hold possible outstanding exposure and query. A receipt, aggregate cancel-all result or missing open alone cannot close an order. |
| Missing execution arrives | Post once. Leave `P` only for the proved destination with complete coverage. Sequenced `PendingFillTimeout` emits alert, `ReconciliationMismatch` and query, retaining `P` and exposure. |

Exact repeats and compatible older reports are inert. Reject illegal local transitions without mutation. For incompatible venue claims preserve evidence, ingest valid economics (§2.4), latch `ReconciliationMismatch` and query. Never roll back intervening fills.

**D-02 · `Rejected(LocalSuppressed)`.** Require positive proof that the committed creation never left local control and no contrary venue evidence. Retain its ID and immutable `ProvenUnsent` tombstone. Release only its own hold. Count neither a broker cancel nor a broker reject. Any later venue evidence for that generation immediately latches `ReconciliationMismatch`, even after restart or with matching balances. Preserve the tombstone and account for physical facts once.

**Wire evidence.** Track `LegWireStatus` per outbound leg. Start `PendingRelease`. Record `ProvenUnsent` on proved pre-handoff suppression or abort, `HandedToTransport` on transfer, `UnresolvedAmbiguous` on uncertain outcome and `Confirmed` on definitive business evidence. A receipt alone never proves acceptance. A late receipt cannot regress business state. An unsent cancel says nothing about the target’s creation.

**Linked replacement.** Require unencumbered `R` with unchanged account, instrument, side and route. Child size means fresh leaves. Reject uncertain cumulative conversions. Stage parent `A: C`, child `B: S` and one `ActiveReplaceLink(A,B)` atomically. Retain immutable `B.replaces = A`. Derive pending replacement from link membership.

- Block another edit at **either** endpoint (`modify_pipelining = None`) until both parent retirement and child creation outcomes are known and associated execution gaps are closed, even if one endpoint is working or terminal. Clear only the active link on resolution. Authenticated cancellation remains available throughout.
- `NativeModify` is one indivisible send. It provides no independent cancel. Track `cancel_demand` separately and pursue each possible survivor. On success apply retirement and creation evidence independently, preserving earlier fills and `P` gaps. On proved no-send undo retirement subject to demand and suppress B locally.
- Definitive refusal of B on native edit gives `J(VenueRejected)`. Apply the reason-specific parent policy below. Unknown transport outcome alone proves neither refusal nor parent survival.
- `CancelReplace` with two independent sends uses the split rows below. A halt vetoes unauthorized creations while preserving authorized cancel legs. The durability barrier still applies to every replace leg. Revalidate any unreleased child after a parent fill without resizing it.

| Evidence, absent competing facts | Parent A | Child B |
| --- | --- | --- |
| `Preserved` | `R` on verified live remainder without demand. With demand keep `C` and ensure standalone cancel | `J(VenueRejected)` |
| `Removed` | Apply terminal coverage rules, including `P` on a gap | `J(VenueRejected)` |
| `QueryRequired` (default) | Keep `C`, link and possible leaves. Fence and query | `J(VenueRejected)` |
| Cancel sent, creation suppressed | Stay `C` pending cancel result | `J(LocalSuppressed)` |
| Cancel `LocalSendAborted`, creation ambiguous | `R` if still working without independent demand, otherwise honor demand | `S` unresolved, reserve both possible remainders |
| Both proved unsent | Restore surviving remainder only, respect independent cancellation and preserve `F` | `J(LocalSuppressed)` |

Reusing a `VenueOrderId` on native modify is disabled by default (`allow_shared_venue_id_modify = false`). Require an echoed generation discriminator (`ClientOrderId` or monotonic `order_revision`) on every ack, status and execution including corrections, plus a verified `cum_qty_at_replace` boundary. Price and receipt time cannot disambiguate.

### 2.3 Two-phase `plan`/`commit`, `VenueCapabilities`, pre-flight & SMP (`F1`, `F7`, `F8`)
- **Two-phase atomic batch (`Oms::plan` → engine risk/locate → `Oms::commit`):** `Oms::plan(&self, batch, ctx)` validates capabilities, state transitions, intra-batch/resting SMP, and exposure deltas on a read-only overlay pinned to `state_version`, returning `OmsPlan` or rejecting the entire local actor batch with zero mutation, zero IDs consumed, and zero wire outputs (preserving prior actors and committed facts). Discard failed plans. Commit only against the unchanged version, publishing IDs, holds and ordered requests together. Later actors see prior reservations. Keep emergency cancels independent.
- **Scoped `VenueCapabilities` (`mm-types`):** Versioned and keyed by `(Environment, Venue, ProductScope, AccountMode, Route)`. Uses an explicit bounded **allowlist** of valid `(OrderType, TimeInForce, ExecutionFlags, Auction)` tuples (preventing illegal combinations like `Market + PostOnly` or Binance Spot `LIMIT_MAKER + IOC`), plus `ModifySupport`, `mutually_exclusive_replace` (default `false`), per-reason `ModifyRejectParentPolicy::{Preserved, Removed, QueryRequired}` (default `QueryRequired`), `modify_pipelining` (`None` in Phase 0), `allow_shared_venue_id_modify` (`false`), `fills_report_fees`, `cancel_all_behavior`, `requires_locate`, and `supports_multi_leg`. All live permissions default off until §5 qualification.
- **Multi-leg reservation:** Reserve optional `parent_id` and `legs` (with signed ratios) on `OrderIntent`, but reject any populated multi-leg intent fail-closed (`UnsupportedMultiLeg`) in Phase 0 even under permissive profiles.
- **Digest-bound `PreFlightTicket`:** `mm-engine` validates `TradingSpec` (`validate_order_size_with_flags` with exact scale, multiplier, reference price, and verified native `reduce_only` — never rounding intents) and issues a `PreFlightTicket` bound to canonical intent digest, owner, route, consumed cut, refdata/capability/rule versions, grants, price evidence, and deadline. Stage consumable resources (e.g., short locates) across batch legs before checking the next leg (two 4-share shorts against one 6-share locate fail the batch). Revalidate session, bands, SSR, locate expiry/recall, SMP, and risk at release (veto-only; changed terms require fresh admission). Reject unresolved route grids, sub-unit notional conversions, missing required prices or delivery exit evidence (II §§5.3, 8.4).
- **Common-owner Self-Match Prevention (II §6):** Reject unprotected price/side crosses against all staged, working, pending-cancel, and ambiguous orders across common-control accounts on overlapping matching paths (e.g., direct + SMART) including implied paths. Unknown overlap requires verified native protection or serialized crossing exclusion. Check concurrent and retained grants at startup, update, admission and release. Require positive evidence for disjointness.

### 2.4 Unified reservations, halt matrix and execution accounting (`F3`, `F5`, `F6`)
- **Unified exposure tracking (replaces Phase 0 `pending_reductions`):** Track checked gross buy and gross sell open/unresolved leaves per `(AccountId, InstrumentId)` (sharing spot base inventory across pairs in exact native units), with ambiguous totals tracked as explicit subsets. For additive models default replace reservation to `old + new` (use `max(old, new)` only with proved mutual exclusion including in-flight partials; revert to worst-case sum under ambiguity). For nonlinear margin evaluate feasible portfolio outcomes or reject. Unknown broker coverage never releases local holds (AC §6.3).
  - **Engine wiring:** Feed OMS exposure into **both** `books_allow_increase` (`books.rs:660–705`) AND `apply_update_with_exposure` (`engine.rs:2348–2355, 3454–3513`) including flat accounts with pending orders. Latch unexplained economic mutations with exposure and preserve original bindings. On tick or lot changes suppress only proven-unsent violations and cancel illegal working terms unless verified grandfathering and current risk approval both apply (II §4.3).
  - **Reduction & halt matrix (fixes `engine.rs:3297` bypass):** Single-instrument non-crossing checks ALL possible same-side leaves (`all_possible_sell_leaves + proposed <= long_pos`) alongside AC §6.4 portfolio risk proofs. Separate three control regimes strictly:
    1. **Hard `EngineFault` (EE §3.2):** Existing-revision payload-hash conflict, `FillBinding` conflict, journal/checkpoint corruption, or internal OMS invariant violation → stop, withhold ordinary outputs, recover from verified cut.
    2. **Latched scoped `ReconciliationMismatch`:** Unknown venue order, `UnresolvedForeign` fill, missing terminal proof, balance/position drift, truncated history, overfill, or venue reply for `ProvenUnsent` → alerts with both observations, fences the owner if scope is uncertain, blocks submits and edits including ordinary `RiskReducing`, preserves queries, authenticated `Cancel` and physical facts. Cleared **only** by `ReleaseReconciliationLatch` (never by `Resume`).
    3. **Ordinary `Pause` / `Halt`:** Blocks new risk increases; permits independently proven AC §6.4 `RiskReducing` only when trading status and `can_close` allow, with no unresolved economic mutation or account risk halt. Preserve authenticated `Cancel`. Emergency `Flatten` requires separate authority, explicit quantity bounds, collar, journaled reason and durability.
- **Unified `PrivateEventGroup` & single execution authority:** Replace Phase 0's `PrivateEventGroup(Vec<EconomicEvent>)` with `PrivateEventGroup(Vec<PrivateRecord>)` (`Order(OrderReport) | ExecutionFill(FillBinding, EconomicEvent) | Economic(EconomicEvent)`) so atomic venue groups like `[Accepted(A), Filled(A)]` apply in one step with at most one evaluation per subscribed actor (EE §§3.3–3.4, Fixture 21).
  - Preserve verbatim `ExternalEventId` and normalize scoped lineage to one `EconomicEventId` across streams, queries and restarts. Require `FillBinding` on every local execution, including revisions. Validate original account, attribution, instrument, sign, scale and terms before credit. Check binding conflict **before** accepting `IdempotentNoOp`. Preserve known-account unmapped facts as `UnresolvedForeign`. Quarantine undecodable evidence and fence the scope.
  - After `Ledger::apply_event` read `Ledger::applied_fill_contribution` for each affected fill, including a bust’s **target**. Transfer the signed difference from its last credit once. Status totals, staged increments, duplicates and stale revisions never transfer quantity independently. Require authoritative working leaves after correction or fence and query.
  - Book overfills in full, zero ordinary leaves, retain excess and latch `ReconciliationMismatch`. Process late physical facts even while halted. A fresh contradiction of certified closure latches mismatch. Never reopen by inference.
  - For dependent corrections use the latest verified ledger cut strictly before the earliest affected economics. Preserve prior decisions. Observed live `TradeBust` halts risk pending reconciliation and acknowledgement. Apply AC §5.4 fee staging and estimate reversal, gating unsupported combinations under `KNOWN_LIMITS.md` §2.
- **Retention:** Retain all terminal generations, aliases, `FillBinding`s, and `ProvenUnsent` tombstones for the full bounded offline run (stop on capacity exhaustion — never evict on a `120 s` timer). In live runs, treat `120 s` strictly as a late-fill alert SLA / hot-cache bound backed by durable history through correction and recovery horizons.

### 2.5 `OwnVisibleByPrice` inclusion witness contract (`F8`)
Public aggregate L2 books cannot distinguish our `PendingCancel` order from an external order of identical size (`mm-book/src/view.rs:353–415`'s `ours <= qty` guard passes in both worlds). Keep an engine-local adapter pinned to `(BookKey, BookBinding, version, archive_qty_scale)` with replayable witnesses and checked exact conversion across covered accounts, including both replacement prices. Local-only proposals contribute zero.
1. **Dual-view historical simulation (`own_orders_in_public_feed = false`):** Guaranteed `Some(0)` at every level.
2. **Direct MBO/L3 (`MboBook` with `VenueOrderId == native_order_key`):** Exact displayed sum at `DepthPin(v)` when linkage is complete. Return `None` for any possible unmatched own display at that level, including after private closure.
3. **Matching-engine-watermarked L2:** Certified only when venue sequence strictly brackets inclusion (`ack_seq <= v_seq < terminal_seq` with no straddling partial/modify).
4. **Unwatermarked L2 (HL `l2Book`, Binance depth):** Return `None` at any price carrying a live, pending, **or recently terminal** displayed order lacking a post-terminal public removal witness (poisoning only visited levels — unaffected external levels stay `Some(0)`; never fall back to unadjusted microprice).

### 2.6 Durability barrier, wire release and paginated reconnect reconciliation (`F4`, `F9`)
- **EE §9.2 / Fixture 23 release barrier.** Require contiguous `durable_through >= k` covering inline `MMJ1` steps, identities, outputs and dependencies before any submit, replace leg, reduction or authorized flatten. Only authenticated pure cancel of a durable owned order can leave after staging and nonblocking enqueue. Verify lineage across boots. This exception never covers a replace.
- At one atomic single-owner handoff recheck fresh clock, authority, deadlines, halts and admission. Sequence evidence back by leg with request identity and time. Never suppress after handoff. A cancel winning before creation handoff revokes locally (`SendSuppressed → ProvenUnsent → J(LocalSuppressed)`). A proved local abort (`LocalSendAborted`) reverses only that leg. After handoff retain exposure and pursue cancellation on halt. Sequence `SendOutcomeAmbiguous` on lost outcome, fence and reconcile before retry.
- Apply restrictive controls immediately. Acknowledge durable application only after commit. On journal failure latch `Stopped`, block new wire orders, alert and mark the gap. Preserve authenticated emergency cancels even on enqueue failure.
- **Paginated reconnect reconciliation (`ReconciliationPage`):**
  1. On startup, private stream loss, ambiguous send, or reconnect, fence affected scope (on crash label `CrashTailUncommitted`, start stopped in a fresh live session after replaying the verified prefix without external effects, treat inconclusive durable requests as possibly sent).
  2. Ingest paginated `ReconciliationPage`s (`reconciliation_id`, `page_seq`, `is_final`, `coverage_cut`, equal-time overlap) covering all authorized clients' opens, statuses, fills, revisions, commissions, positions, and balances from the last durable cursor (persisted even when flat). Buffer concurrent arrivals and prove a common cut or validated catch-up. Apply unique economics through the normal path before comparison. Never overwrite newer state from an older snapshot. Advance the cursor only on durable completion.
  3. Compare bidirectionally (IDs, terms, totals, cash/balances). Every missing expected order requires full execution proof or explicit terminal proof with complete executions. Truncated pages, missing history (closing the flat-position-masks-two-fills hazard), unknown venue opens, or drift keep the scope latched in `ReconciliationMismatch`.
- **Explicit clearance (`OperatorCommand::ReleaseReconciliationLatch`, Rank 7):** Carries `{ operator_id, scope, authorization_id, reconciliation_digest, reason }`. Requires authenticated authority, a current complete reconciliation, and **exact equality** with the stored digest covering incident generation, scope, cut, order dispositions, ledger comparison, and grants (a new gap invalidates prior digests; reject zero, stale, wrong-scope, or reused digests; `Resume` never clears this latch; call `Ledger::acknowledge_risk_halt` only when all account-wide ledger causes are resolved and explicitly covered). Keep operator, economic and journal gates independent. Clean startup without mismatch requires no incident clearance.

### 2.7 Deterministic multi-schema checkpointing and replay (`F10`)
Cut checkpoints strictly after completed steps, Phase 3 cleanup, and OB §2.8 safe boundaries (defer through book refresh, buffering, incomplete assembly, or active uncheckpointed reconciliation; never checkpoint past a failed step):
- **`OmsCheckpoint` v1 (`b"mm:oms:checkpoint:v1\0"`):** Persists `issuance_epoch`, `next_order_id`, active/retained generations with original bindings and terms, authoritative aliases (rebuild reverse indexes & gross totals on restore and cross-check against risk holds & ledger credits), `ActiveReplaceLink` pairs, `cancel_demand`, deferred retry state, pending-fill targets, wire-leg evidence, `ProvenUnsent` tombstones, `FillBinding`s & last credited contributions, gaps, durable reconciliation cursors, and active latches.
- **`EngineCheckpoint` v3 (`b"mm:engine:checkpoint:v3\0"`):** Replaces legacy `next_order_id` and `pending_reductions` with `OmsCheckpoint`, binds recomputed OMS digest, visibility witnesses, capability/policy versions, and risk/locate holds. Rejects v1/v2 checkpoints on OMS-enabled runs.
- **`JOURNAL_STEP_SCHEMA_VERSION = 3`:** Encodes typed `PrivateEventGroup`, controls, `SendOutcome`, `ReconciliationPage`, `JournalHealth`, and ordered outputs under existing `MMJ1` framing. Preflight input with empty outputs before stepping, then the complete step before append or release. Require `24 + align8(n) ≤ 67,108,864 B` in a fresh block. Oversize stops without prefix advance (OB §2.7 item 8).
- **`SimCheckpoint` v2 (`b"mm:sim:checkpoint:v2\0"`):** Persists full `ClientOrderId` keys, rank-3 request / rank-4 private delivery queues (fixing Phase 0 `SimOrderBridge` ignoring `CancelIntent`), scripted venue state, and causal ordinals. Ranks break independent ties only. Freeze query snapshots at venue arrival and apply results only at delivery.
- Bind canonical tagged, length-delimited sorted state to the trusted manifest and journal prefix. Reject duplicate keys before insertion, invalid links, targets, counters, bounds, digests or schemas. Replay emits no external effects.

---

## 3. Worked verification matrix (10 golden fixtures)

Offline acceptance criteria for `mm-sim` driving `mm-engine` with OMS, accounting, book and `MMJ1`. Assert ordered outputs, IDs, holds, latches, postings and `canonical_digest()` at each cut. Run branches independently unless a sequence is explicit.

### F1 · Atomic admission and grouping
- Preserve a prior actor’s holds and a committed fill. Fail leg 2 of two submits on tick, capability, locate or risk. A mixed cancel/invalid submit also fails atomically. No IDs, holds or requests leak. Corrected retry emits consecutive IDs. Refuse stale plans.
- Group `[Ack(A), Fill(A,5/5)]`. One subscribed actor evaluation sees `F`. Splitting the group fails replay verification.

### F2 · Nine-state lifecycle and missing executions
- Hand off 5, request cancel (`S → SC`), receive early `ORDER_GONE`. Stay `SC`. Fill 2 proves acceptance (`SC → C`, one deferred cancel). Late ack binds aliases only.
- Final cancel `cum=3` against 2 credited enters `P` targeting `X`, gap 1. Retain exposure through timeout, alert, latch and query. Deliver the missing 1 then repeat it via query. End `X`, 3 posted, 0 open. The latch survives closure.
- From either `S` or `SC`, full execution before ack yields `F`. A definitive venue refusal with zero executions yields `J(VenueRejected)`. A cancel receipt alone closes neither.

### F3 · Linked replacement and independent cancellation
Long 10, reducing sells only, A resting 6 at 100. Without exclusion reject a fresh 6 at 101 (`12 > 10`). Retry B for 4. Stage `A:C`, `B:S`, `ActiveReplaceLink(A,B)`. Hold 10, or 6 with certified exclusion covering partials. Ambiguity restores the additive bound.

| Ordered branch | Required result |
| --- | --- |
| Split cancel sent, B suppressed, A fills 2, final cancel `cum=2` | `B:J(LocalSuppressed)`, `A:C` holds 6 then 4. Free capacity `10−6 = 8−4 = 4`. Final `A:X` releases 4, leaving position 8. |
| Cancel `LocalSendAborted`, B ambiguous | Without independent demand `A:R`, `B:S`. Hold 10, retain link, fence and query. |
| A fills 2, both legs proved unsent | `A:R` holds 4, `B:J(LocalSuppressed)`. Full A fill instead preserves `F`. |
| Native refusal of B | `B:J(VenueRejected)`. `Preserved` returns A to `R` or keeps `C` with standalone cancel if a halt demanded it. `Removed` with final zero fills gives `X`. `QueryRequired` retains `C`, link and 6 pending proof. |
| B accepted before A retires | Reject another edit on either endpoint. Permit authenticated cancels. If B fills 4 before success ack, keep `B:F`. A retirement with `cum=3` against 2 credited gives `A:P`, then `X` after the missing 1. |
| A fills 6 before B disposition | Preserve `A:F` and the link until B resolves. Never infer B’s status. Reject ambiguous same-ID edits even when price changes. |

### F4 · Durable release and crash tail
- Durable through 80, stage a new order at 84. No release yet. At 85 halt before commit or before handoff after commit → `SendSuppressed`, `J(LocalSuppressed)`. Repeat with a replacement creation and revoked flatten authority. Cancel an undurable `S` locally with zero wire requests. Later venue ack immediately latches mismatch.
- After commit and handoff, halt keeps exposure and demands cancellation. Lost outcome adds `UnresolvedAmbiguous`. Crash without outcome → `CrashTailUncommitted`, reconcile without blind resend.
- `ENOSPC` before handoff → `LocalSendAborted` only with proof, `Stopped`, no new orders. Authenticated emergency cancel of a durable target stays available.

### F5 · Execution credit, correction and bust
- Buy 8. Credit r0 of 2, stage incremental r2 (+2), credit stays 2. Incremental r1 (+1) drains both → 5 credited, 3 leaves. Full replacement r3 of 4 transfers −1. Query uncertain working quantity. Same revision with changed payload hash or changed binding → `EngineFault`.
- Separate buy 5. Fills 4 and 2 post +6, excess 1, ordinary leaves 0, mismatch latched. Bust the second fill → +4 and no automatic reopening. For separate commissions, report first books observed once at fill, report later reverses the exact estimate once.

### F6 · Late facts and retention
- Expire at 0 s. At 180 s a fresh delayed execution contradicting certified zero fills posts once with original attribution, a late alert and a mismatch latch. Duplicate at 181 s is inert.
- Deliver a late fill and duplicate after restoring `J(LocalSuppressed)`. Any venue evidence immediately latches `ReconciliationMismatch` even if net position agrees. Retain the tombstone, process valid physical activity once, record zero broker cancels.

### F7 · Capabilities and intraday rules
- Scripted profiles reject `Market + PostOnly`, Binance Spot `reduce_only` or `LIMIT_MAKER + IOC`, HL unsupported bulk cancel and noninteger 100000.1 (integer 100000 passes the price rule), IBKR ambiguous route or expired locate, and populated combo fields. Test `fills_report_fees=false` via F5. Two shorts of 4 against one locate of 6 fail together. One leaves 2.
- Tick change invalidating orders suppresses unsent violations and cancels unprotected resting terms. Separately change multiplier unexpectedly on a flat account with a pending buy. Expect an economic-mutation latch and preserved original binding.

### F8 · Reduction, self-match and display
- Start flat, leave sell 6 at 105 working, fill buy 10 at 99. Under ordinary halt reject sell 6 (`10−6−6 = −2`). Both sells of 6 and 4 reach zero together. Admit the 4 only with AC §6.4 proof. Repeat with shared spot inventory. Refuse hedge removal or missing required valuation. Mismatch blocks even the 4 while authenticated cancel remains available.
- Block same-batch crossing and sibling SMART buy 100 against direct sell 100 pending cancel. Permit proven disjointness. Veto stale grants at release. Include all working and ambiguous exposures in `books_allow_increase`.
- Reproduce OB F9 (`102`). Bid 100×4, asks 104×2 and 108×4, pending cancel of 2 at 104. Certified own 2 skips 104 → 104. Certified absent → `616/6` rounds to 103. Unknown → `None`. Check MBO key, archive exclusion (`Some(0)`), stale pin, inexact scale, excessive subtraction and private terminal before public removal.

### F9 · Reconnect with matching positions
Restart flat with durable cursor and empty opens. Missed buy 1 at 100 and sell 1 at 101 with zero fees leave position 0 and cash +1. Apply overlapping pages and concurrent duplicates once. Even equal-price round trips require complete history. Truncation, foreign fill, unknown open or missing terminal proof latches mismatch. `Resume` and stale or wrong-scope proofs cannot clear it. After complete comparison, exact authorized clearance preserves unrelated holds.

### F10 · Replay and epoch rotation
- Restore across pending release, partial fill, linked edit, deferred retry, `P`, retained tombstone and active latch. Require identical suffix outputs and canonical state. Live restart then rotates epoch 7 → 8. An epoch-8 cancel targeting (7,1) leaves (8,1) untouched.
- Reject zero ID halves, allocator wrap, engine v2, step v2, sim v1, duplicate aliases or keys, altered prefix or digest, broken links, wrong credits and inconsistent holds.

---

## 4. Decision and disagreement log

| ID | Question and alternatives | Decisive evidence | Status and rationale | Sections & fixtures |
| --- | --- | --- | --- | --- |
| `S-01` | Crate DAG (`mm-engine → mm-oms → mm-types, serde`) & engine-owned `PreFlightTicket` + `Oms::plan`/`commit` | [Neon R2](neon-round-2.md), [Astra R2](astra-round-2.md) | **Settled:** Minimal OMS crate; digest-bound `PreFlightTicket`; read-only `plan` + `commit` overlay; staged resource holds. | §§1.1, 2.3, F1, F7 |
| `S-02` | Phase 0 modify pipelining & reused-`VenueOrderId` native edits | [Neon R2](neon-round-2.md), [Astra R2](astra-round-2.md) | **Settled:** `modify_pipelining = None` across both endpoints; reused-`VenueOrderId` edits disabled by default without echoed discriminator + verified quantity boundary. | §2.2, F3 |
| `S-03` | Identity (`NonZeroU64` `OrderId`, 128-bit `ClientOrderId` key, fenced `issuance_epoch`) & 5 `LegWireStatus` | [Neon R2](neon-round-2.md), [Astra R2](astra-round-2.md) | **Settled:** Full `ClientOrderId` prevents crash-tail low-64 collisions; 5 wire states separate transport handoff from lost outcome. | §§2.1–2.2, F4, F10 |
| `S-04` | Unified `PrivateEventGroup`, `Ledger::applied_fill_contribution`, `FillBinding` conflict & retention | [Neon R2](neon-round-2.md), [Astra R2](astra-round-2.md) | **Settled:** One atomic private group; narrow ledger readback; no `120 s` eviction cutoff; full offline / durable live retention. | §2.4, F1, F5, F6 |
| `S-05` | `OwnVisibleByPrice` positive inclusion witnesses & paginated reconciliation + `ReleaseReconciliationLatch` | [Neon R2](neon-round-2.md), [Astra R2](astra-round-2.md) | **Settled:** 4-tier feed-class witness contract (no private-ack shortcut on aggregate L2); paginated `ReconciliationPage`; digest-bound Rank 7 clearance; 4 schema bumps. | §§2.5–2.7, F8–F10 |
| `D-01` | Nine states plus typed link or ten with `PendingReplace(child)` | [Astra R3](astra-round-3.md) · A can fill before B resolves | **Resolved in 0.2** · Nine states, one `ActiveReplaceLink` per unresolved pair and independent `cancel_demand`. | §§2.2, 2.7, F2–F3, F10 |
| `D-02` | `Canceled` or `Rejected` for proven-unsent creation | [Astra R3](astra-round-3.md) · No venue cancellation occurred | **Resolved in 0.2** · `Rejected(LocalSuppressed)`, immutable tombstone, no broker cancel or refusal, immediate mismatch on contrary evidence. | §§2.2, 2.6, F3–F4, F6 |

---

## 5. Remaining evidence and delivery gates

- **Live venue qualification (Phase 3, before enabling live order routing):**
  - Hyperliquid perps: integer exception, 5-sig-fig / decimal ceiling, ALO behavior, early-cancel race, modify parent-survival semantics, unsupported bulk cancel, cloid hex codec round-trip.
  - Binance Spot & USD-M: separate market lots, reference price windows, position modes, `reduce_only`, cancel-replace vs. native modify generation attribution, string cloid codec.
  - IBKR equities & futures: route-specific grids, client visibility, global-cancel account scope, auction/locate/SSR rules, futures physical-delivery cutoffs, delayed commission linkage.
  - Verify paginated history coverage, restart reconciliation and release durability under interrupted writes, rotation, power failure and saturation (EE §9.2, CS §8.1).
  - Reused-`VenueOrderId` native edits, pipelined modifies, and any aggregate-L2 own-visibility inference remain disabled until matched venue captures prove unambiguous attribution/inclusion.
- **Phase 0 implementation & audit gate:**
  - Implement `crates/mm-oms` (`mm-types`, `serde`, optional `thiserror` only), `NonZeroU64` `OrderId`, `Ledger::applied_fill_contribution`, `mm-engine` / `mm-sim` integration (`EngineCheckpoint v3`, `JOURNAL_STEP v3`, `SimCheckpoint v2`), and `F1`–`F10` passing all five workspace Cargo gates (formatting, tests under `dev` and `dst`, Clippy with warnings denied, `cargo deny check`) and one targeted read-only code audit.

---

## 6. Review history and sign-off

| Peer | Revision reviewed | Date | Disposition | Evidence or round |
| --- | --- | --- | --- | --- |
| Synthesis | `0.1` | 2026-12-24 | Unsigned | [Neon R1](neon-round-1.md), [Astra R1](astra-round-1.md), [Neon R2](neon-round-2.md), [Astra R2](astra-round-2.md) |
| Astra 6.3 | `0.2` | 2026-12-24 | Explicitly accept Revision `0.2` for design | [Astra R3](astra-round-3.md) |
| Gemini Neon | `0.2` | 2026-12-24 | Explicitly accept Revision `0.2` as written | [Neon R3](neon-round-3.md) |
