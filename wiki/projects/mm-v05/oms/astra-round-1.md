# Component 6 · Order Management and Execution Lifecycle (`mm-oms`) — Astra 6.3, round 1

Status: draft

**Independent investigation · 2026-12-24 · Design proposal for cross-examination**

## Scope and common inputs

I did not read, list, search, stat or inspect Gemini Neon's Round 1 file, any concurrent Round 1 output or any summary of those outputs.
I used the engineering-roundtable independent investigation procedure. No synthesis, implementation, venue calls or sign-off in this turn.

- [[projects/mm-v05/mm-v05-architecture|Blueprint]] §§3.5–3.6, 4.1, 5, 9–10 set scope. The ten-state sketch and 120 s window are candidates.
- [[projects/mm-v05/margin_and_accounting/mm-v05-margin-and-accounting|AC 0.4]] §§3, 5.5, 6 govern physical facts, corrections, reservations and risk.
- [[projects/mm-v05/event-engine/mm-v05-event-engine|EE 0.3]] §§3, 5, 9, 11 govern groups, release, recovery and faults.
- [[projects/mm-v05/instrument-identity/mm-v05-instrument-identity|II 0.3]] §§4–8 govern dated rules, ownership, matching paths and lifecycle.
- [[projects/mm-v05/capture-and-storage/mm-v05-capture-and-storage|CS 0.3]] §8.1 and [[projects/mm-v05/order-book/mm-v05-order-book|Book 0.2]] §§2.6–2.8 govern durable steps, visible size and safe cuts.
- Static inspection of `mm_v05@d1373b54fd6304ba15f6ea6d7429c2f943e7a23b` (HEAD). Paths below start at `crates/` except `KNOWN_LIMITS.md`.
- [[projects/monte-deep-dive|Monte]] §§6.2, 8.1, 8.5 and [[projects/quantpylib-deep-dive|QuantPyLib]] §5 supply secondary observations only. No reference architecture adopted.
- Target an offline scripted lifecycle first. Matching, live persistence qualification, real route support and capital authorization remain separate gates. Fixtures below are proposed.

## Findings

| ID | Evidence by inspection | Consequence |
| --- | --- | --- |
| A1 | `mm-types/src/id.rs:234–286` defines trading `SessionId(u64)`, `OrderId(u64)`, `ClientOrderId(u128)`. `mm-engine/src/engine.rs:3324–3357` increments only the order counter and reserves only proven reductions. | A trading session can outlive multiple process boots. Add a fenced issuance namespace. |
| A2 | `engine.rs:54–111,2929–3119` uses `pending_reductions: BTreeMap<OrderId, PendingReduction>`, signed sums and an `order:<id>[:suffix]` external tag. Matched size is capped at remaining. | The brief's `pending_reduction_reservations` is conceptual. Preserve broker IDs and detect overfills explicitly. |
| A3 | `mm-engine/src/io.rs:265,725–767` takes `PrivateEventGroup(Vec<EconomicEvent>)` and emits `OrderIntent` / `CancelIntent`. `engine.rs:3360–3376` forwards cancels without an OMS ownership lookup. | Fills use `SpotFill`, `CashSecurityFill` or `LinearDerivativeFill`. No standalone `ExecutionFill`, typed replace, ack, cancel result or send evidence here. |
| A4 | `engine.rs:2448–2514,2725–2745,3253–3313` applies economics while halted. A quantity reduction takes the calendar-close branch past ordinary gates. Flatten emits an alert. Resume clears the generic latch. | Preserve fact processing. Require independent authorization and sticky mismatch gates. |
| A5 | `mm-accounting/src/events.rs:96–165,199–266,394–400` hashes the economic kind. `ledger.rs:416–436,1575–1655,2100–2116` checks revisions and may drain staged revisions on one `Applied`. | Same economics can carry a different order binding. One applied call need not equal one fresh execution. |
| A6 | `mm-sim/src/scheduler.rs:2885–3023,3079–3114,3258–3273` can synthesize a cash fill, uses an empty group for the reject loop, ignores bridge `CancelIntent` and records venue outcomes separately. | A venue trace alone cannot close an engine reservation. |
| A7 | `mm-refdata/src/snapshot.rs:2843–2851`, `spec.rs:1294–1338,1710–1774` resolve by instrument/venue/segment and time. Plain size validation passes `false` for reduce-only. `KNOWN_LIMITS.md` §2 flags missing route selection and unit conversion. | Route-specific IBKR approvals and scaled notional require additional evidence or rejection. |
| A8 | `mm-book/src/view.rs:360–415` checks `DepthPin`, rejects unknown or excessive own size, walks past fully owned levels. | A private ack alone cannot prove public inclusion. |
| A9 | `engine.rs:42–44,790–850,872–895,949–954,1146–1227` checkpoints the counter and reductions in schema 2. Step schema also 2. `scheduler.rs:49–50` uses simulation schema 1. | Explicit schema changes are needed. Empty OMS defaults lose exposure. |

**Secondary failure cases.** Monte `78067d0c`, §6.2 (`execution/src/manager.rs:309–356`) reports cancel sent with child unsent.
§8.1 reports early cancel “gone”, post-only modify rejection removing the parent, and recovery bounded by surviving orders (`live/recovery.rs:132–191`).
§8.5's single Binance row cannot qualify Spot and USD-M individually. QuantPyLib `b380ac98`, `hft/oms.py:835–858,881–900` records pending before send without demonstrated crash durability.
Use these as failure injections. No latency, cancellation guarantee or production capability follows from the audits.

## Proposed decisions

### 1. One owner and a small Rust boundary

- New direct production edges only `mm-oms → mm-types, serde` and `mm-engine → mm-oms`. Use workspace lints, `#![forbid(unsafe_code)]`, checked integers and `BTreeMap` as the only associative container.
- No floats, I/O, RNG, wall clock, async, or dependencies on book, signals, refdata, accounting, risk or transport inside OMS. Bound lists and strings before mutation. Reject oversize proposals, stop on inability to retain facts.
- Put shared capability and wire-neutral ID values in `mm-types`. Keep lifecycle policy and order records in `mm-oms`. Engine owns the OMS, book adapter, refdata resolution, ledger and risk orchestration.
- Keep `mm-sim → mm-engine` for this boundary. Re-export request/report values there. Script rank 3 arrivals and rank 4 private groups, including cancel and replace outcomes. No direct venue mutation of client state.

Proposed Rust type sketch. The engine supplies typed, immutable evidence for each candidate.

```rust
struct OrderIntent {
    account: AccountId, instrument: InstrumentId, attribution: Attribution,
    route: RouteKey, side: TradeSide, qty: Qty, kind: OrderKind, tif: TimeInForce,
    flags: ExecutionFlags, auction: Option<AuctionInstruction>,
    parent_id: Option<ClientOrderId>, legs: Option<Vec<LegSpec>>,
}
enum Intent { Submit(OrderIntent), Cancel(ClientOrderId), Replace(ClientOrderId, OrderIntent) }
enum LegStatus { ProvenUnsent, Unresolved, Confirmed }
enum PrivateRecord { Order(OrderReport), ExecutionFill(FillBinding, EconomicEvent), Economic(EconomicEvent) }
```

- `PrivateRecord` lives in engine I/O. `ExecutionFill` pairs a typed order/execution binding with the sole economic payload. Add sequenced `SendOutcome`, `ReconciliationPage` and `JournalHealth` inputs. One ordered private group includes all records. Require bindings on fill kinds, including explicit foreign bindings. Deliver the completed group once before actor decisions.
- `Oms::plan(&self, batch, context) -> Result<Plan, Reject>` builds a bounded overlay. Engine checks projected risk and locate consumption, then commits the verified plan once against the same state version.
- `Oms::observe(&mut self, fact, out) -> Result<(), Fault>` consumes reports, send results and ledger-confirmed execution changes. Expose `exposure(account, instrument)`, `checkpoint()`, `restore(...)`.
- Extend `EngineOutput` with typed submit/cancel/replace requests, queries and mismatch alerts. Preserve `engine_seq`, ordinal, actor, reason, admission class and request identity. Keep cancel authority separate from actor attribution.
- Reserve `parent_id` for a future combo and `legs` for ordered signed ratios. Reject either populated in Phase 0. Use a separate `replaces` link. Future leg postings carry parent, combo execution and leg index (II §8.3).

### 2. Identity and local atomicity

- Provision a globally non-reused `issuance_epoch: u64` durably outside the core before enabling a writer. Fence prior writers. Record epoch in bootstrap. Exact replay uses the recorded value.
- Inside that epoch allocate checked `OrderId` from 1 in emission order. `ClientOrderId = (u128(epoch) << 64) | u128(order_id)` keys every generation, including native edits. Never wrap, truncate or derive from time.
- Each request leg has `(issuance_epoch, engine_seq, output_ordinal, leg_index)`. Cancel targets an existing generation. A release attempt never silently mints another placement.
- Store exact wire aliases and opaque `VenueOrderId` under environment, venue, product, physical account and the venue's actual uniqueness scope (symbol, client or trading date as required).
- Require a collision-free codec or durably reserved mapping before send. Distinguish IBKR connection, API order and persistent broker identities. No client-ID support requires a proven recovery lookup or disable entry.
- Bind on first unambiguous ack, fill or query. Preserve original route, economics versions, attribution and all aliases across restart. Same venue ID across edits requires a proven generation discriminator. Otherwise disable native edit.
- Within EE actor order, validate the whole local batch against prior committed actors and earlier staged legs. Check references, counts, arithmetic, funds, duplicate targets and crosses before any publication.
- On ordinary failure discard overlay, tentative IDs, reservations and outputs together. Emit a reasoned rejection. Preserve observed facts, timers and prior actors. Keep emergency cancels outside mixed strategy batches.
- Once published never recycle an ID. A later unsent proof compensates only its leg against current facts. Never restore a snapshot over an intervening fill.

### 3. Nine states per generation, linked replacement

Keep five open and four terminal states. Derive `PendingReplace` from an unresolved replacement link.
A tenth parent state still needs child acceptance, parent fills and, for split requests, two send outcomes. Add it only if a valid transition cannot be represented by the pair plus leg evidence.

Let **S** = PendingSubmit, **R** = Resting, **C** = PendingCancel, **SC** = PendingSubmitAndCancel, **P** = PendingFill.
**F** = Filled, **X** = Canceled, **J** = Rejected, **E** = Expired. R means accepted with remaining potential, including transient non-displayed orders.
A partial execution is a quantity change. `accepted`, cancel demand and terminal evidence come from recorded facts. A transport receipt never counts as acceptance.

| Event with correlated evidence | Exhaustive legal transitions |
| --- | --- |
| Commit new generation | Absent → S. No other event creates a local order. |
| Accepted / proven working | S → R, SC → C and dispatch deferred cancel once. R/C stay. Late historical ack on P or terminal binds aliases only. |
| Authorized cancel demand | S → SC, R → C. SC/C coalesce only with an existing cancel. During native edit remember a separate cancel demand for every possible survivor. P queries outstanding fills. Terminal returns already closed. |
| Cancel proved unsent or definitively refused with live remainder | SC → S if still unaccepted, C → R. Preserve any intervening execution. Reissue persistent halt demand separately. |
| Early cancel “gone” or inconclusive cancel | SC/C stay, query and retry on confirmed acceptance if authorized. Never infer closure. |
| Unique partial fill proving acceptance | S/R → R, SC/C → C, dispatch deferred cancel once. P stays until its terminal target is met. No inference of public display. |
| Unique fill completes original size | S/R/SC/C/P → F when compatible with known final total. Keep linked reports for audit. |
| Final canceled / expired with complete execution coverage | S/R/SC/C → X/E for unfilled remainder, F if fully executed. |
| Definitive submission rejection with zero executions | S/SC → J. A rejected cancel or edit never rejects the original submit. |
| Proven-unsent creation | S/SC with no venue evidence → J with explicit local suppression reason and unsent tombstone. Resolve any deferred cancel locally. |
| Terminal indication ahead of executions, including “already filled” | S/R/SC/C → P. Record destination F/X/E and final cumulative if known. Query missing details. |
| Conclusive terminal proof and missing executions accounted | P → recorded F/X/E. An outstanding gap stays P with retained exposure and escalation. A final indication without a known reason requires a status query before closure. |
| Late execution after closure | X/E retain reason and record late partials, → F on full size with original close evidence retained. A fresh fill contradicting certified coverage always latches mismatch. J or F cannot absorb fresh quantity. |

Successful cancellation requires a final disposition beyond receipt of the cancel request. If an early cancel failed before acceptance, remember cancellation demand until a fresh targeted retry is resolved.
Exact duplicate reports and provably older compatible observations are inert in every state. Distinct late facts still pass the economic gate below.
Unlisted local transitions reject without mutation. Unlisted external transitions, impossible regressions, inconsistent IDs or incompatible terminal claims latch mismatch, preserve evidence and query. No automatic reopening.
A timeout never synthesizes an ack, expiry, fill or cancellation. No matching generation means foreign reconciliation, never nearest-price matching.

**Replacement protocol**

- Only R with no active edit may be replaced. Same account, route, instrument and side. Child quantity is requested fresh leaves. Reject ambiguous cumulative-to-leaves conversions.
- Stage parent C (retirement pending), child S and link atomically. Retain both generations. No pipelining. A parent fill never automatically resizes an authorized child. Recheck any unreleased child against current exposure.
- `CancelReplace` has independent cancel and create legs. Reserve both before admitting independent sends. If overlap cannot be admitted, reject the batch. A separately authorized pure cancel can precede fresh admission after closure.
- `NativeModify` has one indivisible wire request with linked effects. Success must identify retired parent, cumulative execution boundary and accepted child. Apply normal table to both. Missing evidence keeps unresolved exposure.
- Definitive child rejection closes the child. Restore parent C → R only on verified preservation and still-live remainder, with no competing cancel. Verified removal follows terminal rules. Unknown fate stays reserved and queried.
- An independent cancel result never implies the child result. On halt suppress any unreleased create and pursue authenticated cancellation of every potentially live generation. Preserve demand if edit or ack races cancel.
- Represent a staged leg with `outcome: Option<LegStatus>`. `None` means pending release. `ProvenUnsent` reverses only that local effect. `Unresolved` retains maximum feasible exposure after handoff or ambiguity. `Confirmed` requires authoritative disposition, including rejection.
- A proven-unsent cancel with a possibly sent create leaves any surviving parent live and the child reserved. If both are proven unsent, restore the surviving parent and tombstone the child.
- An accepted write or HTTP success without a per-leg business result remains unresolved. Correlate reports by leg, ignore compatible late transport evidence, halt on contradictions. A native operation cannot be half suppressed.

### 4. Execution identity and accounting boundary

1. Require a stable venue execution key with its full documented uniqueness scope. Normalize to one `EconomicEventId` per economic fill across private stream, query and restart. Preserve raw `ExternalEventId`, revision, effective and observed times.
2. Bind execution key to original generation independently of economic hash. A repeated key mapped to another order is a conflict even if quantities, price and ledger hash match. Never dedup by order, timestamp or cumulative alone.
3. Validate account, instrument, sign, exact scale, positive size, remaining bound and applicable execution limit against original terms. Preserve unexpected physical activity even on failure. Never clip an overfill or round an off-grid report.
4. Feed economics once through `Ledger::apply_event`. Same identity/revision/hash and binding is inert. Conflicting payload or binding halts. Stale revisions cannot advance quantities. Staged predecessors await commit with exposure held.
5. On a fresh ordinary commit transfer the exact executed amount from outstanding to position in the same step. Status cumulative alone never posts cash. Reconcile status totals against unique executions before releasing missing amounts.
6. For amendments use AC §5.5 semantics. Add an accounting readback of the final applied contribution per affected execution after draining revisions. Compare with the prior credited contribution. Never subtract a full replacement twice.
7. `TradeBust` is a distinct linked ledger event. Accounting owns recomputation from strictly before the earliest affected event, append-only deltas, tombstones, fees and balance corrections. OMS records corrected quantity separately from historical venue closure.
8. A bust or quantity revision cannot imply a new working order. Freeze uncertain scope, preserve feasible risk until status and ledger agree, require explicit acknowledgement of observed busts. No replay of old strategy decisions.
9. Preserve terminal generations, aliases, execution bindings and seen revisions for the complete offline run. For live, require durable searchable history through correction and recovery horizons before eviction. 120 s may bound a cache only. Stop before exhausting retention.

### 5. Release and crash ordering (EE §§9.2, 11 and CS §8.1)

- Engine outputs are staged permissions. Outer runtime writes complete ordered groups to inline `MMJ1` including identities, risk decisions, reservations and requests. Apply Book §2.7 whole-step bounds before append or release.
- Submit, both legs of a replace, native edit, reducing order and authorized flatten at step k wait for `durable_through >= k` across contiguous inputs, outputs, dependencies and rotation under the pinned durability profile.
- Under one owner serialize `PendingRelease → HandedToTransport` or `ProvenUnsentSuppressed`. Recheck fresh time, deadline, permission and grant epochs, ownership, halts, current rules, SMP, risk and journal health. Veto only. Changed terms require a new engine decision.
- Sequence release evidence and outcomes back with leg ID and time. Pre-handoff veto → `SendSuppressed`, positive no-send proof → `LocalSendAborted`, uncertain result → `SendOutcomeAmbiguous`. No suppression after handoff. A timeout or ambiguous send triggers an immediate scoped admission fence and reconciliation. No blind resend.
- A pure cancel of an already durable owned order may leave after in-memory staging and nonblocking enqueue. For an undurable pending submit revoke release first. Send early by client ID only if qualified, otherwise defer until binding. A combined replace never qualifies. Keep exposure until disposition.
- On journal failure latch Stopped, alert, withhold every new executable leg. Preserve authenticated emergency cancel even on enqueue failure. Never treat a failed sync, partial step or successful kernel write alone as durable.
- After crash label `CrashTailUncommitted`. A durable request without conclusive outcome may have escaped even if handoff evidence was lost. Reserve it, boot stopped, replay verified prefix without effects, reconcile before any retry.

### 6. Capability and preflight contract

Pin a versioned `VenueCapabilities` by environment, venue, product, account mode, endpoint and route. Config checker, OMS, simulator and live driver use the same immutable revision.
Start offline with single-leg Limit/GTC and explicit scripted capability overrides. Use an allowlist of combinations. Independent support bits cannot authorize their Cartesian product. Unknown material behavior disables that operation.

| Dimension | Admission or evidence |
| --- | --- |
| `supported_order_types`, TIF, flags, auction | Separate Limit/Market/Stop with typed prices, GTC/IOC/FOK/Day/GTD with expiry, PostOnly (ALO encoding), ReduceOnly, opening/closing auction. Reject conflicting flags, missing required post-only or unqualified combinations. |
| `client_order_ids` | Wire encoding, scope, lookup, pre-ack cancel and reuse constraints. Never infer send idempotency. |
| `modify_support` | Unsupported, NativeModify or CancelReplace. Record `rejected_modify_keeps_parent` per reason, `mutually_exclusive_replace`, ID continuity, leaves semantics and `modify_pipelining`. Disable pipelining initially. |
| `supports_reduce_only`, `requires_locate`, `supports_multi_leg` | Verify native flag and account mode. Reserve approved locate quantity through expiry/recall checks, apply SSR. No combo admission even if a venue supports it. |
| `fills_report_fees` | Attached versus separate commission path and currency. Missing fees follow AC accrual policy. Block unqualified duplicate sources per `KNOWN_LIMITS.md` §2. |
| `cancel_all_behavior` | Unsupported, scoped per-order results or aggregate acknowledgement. Require exact authority over scope. Reconcile each remainder independently. |

**Engine adapter.** Resolve consumed, effective `TradingSpec` and route rules at admission and recheck before release. Pass OMS a typed validation result bound to canonical intent digest, versions, decision cut, reference prices and validity deadline.
Use `validate_order_price` for domain and tier grid, `validate_order_size_with_flags` for lot, min/max and exact multiplier-aware minimum notional. Apply exemptions only on verified instructions.
Check dynamic bands, stop prices, session permissions and collars. Require qualified market reference and filter windows. Reject unsupported conversions, overflow, stale evidence or missing route data. No implicit rounding.
On rule change revalidate pending work. Keep illegal resting terms only with proven grandfathering and current risk approval, else cancel and reconcile. Keep original bindings and latch unexplained economic mutations (II §4.3).

**Target profiles to qualify, all live permissions default off**

- Hyperliquid main perps first. Separate dex and vault scopes, 128-bit cloid mapping, size decimals, integer exception and five-significant-digit rule. Test early cancel, TIF grouping and rejected ALO parent removal.
- Binance Spot and USD-M independently. Verify symbol-specific lot versus market lot, bands and notional reference, execution ID scope and cancel results. Test Spot split outcomes separately from USD-M edit semantics, position mode and reduce-only.
- IBKR equities and futures independently. Require account/client visibility, conId, order aliases, route-specific market rules, hours and fee linkage. Qualify SMART reachability, equity locate/SSR/auction, futures multiplier and delivery deadlines. Reject ambiguous routes today.

### 7. Exposure, halt and self-match controls

- Remove the reduction-only map and counter from engine. Derive per `(AccountId, InstrumentId)` gross buy and sell leaves from OMS, with separate native reduce-only and proven-reduction subsets. Include manual and unresolved exposure. Never net opposing open orders.
- Reserve full potential in S/SC, remaining in R/C, outstanding execution gap in P (worst remainder if final total unknown). Transfer committed fills exactly once. Release only proven unfilled size or proven-unsent size. No TTL or snapshot-based disappearance.
- Start with additive old + new. Allow max only with verified exclusion covering in-flight partial executions. Nonlinear margin must bound feasible resulting portfolios or reject. Risk owns budget and margin holds with AC §6.3 coverage. Do not charge the same order twice locally.
- For long q, sell candidate s must satisfy `all possible prior sell leaves + s <= q` to avoid flipping. Mirror for shorts. Include shared spot base custody across pairs in exact units. This test alone cannot prove AC §6.4 portfolio reduction.
- Require no hard constraint increase, at least one strict reduction and no unauthorized reversal or hedge removal. Respect actual trading restrictions. A native flag or strategy assertion grants no bypass.
- Live starts Stopped. Operator, private loss, ledger, refdata, feed and reconciliation gates compose independently. Process fills during halts, suppress unreleased prohibited requests and cancel outstanding risk. Generic Resume cannot clear mismatch or economic locks.
- Preserve authenticated cancellation. Permit independently proven reductions only under applicable policy and adequate evidence. Emergency flatten additionally needs explicit authority, bounds, collar, reason and the same durable barrier.
- At planning and release reject unprotected crosses including same-batch, pending, canceling, replacing and ambiguous orders. For overlapping paths buy limit ≥ own sell limit crosses. Treat unbounded prices and unknown reachability conservatively.
- Expand II §6 common ownership across accounts, SMART routes, implied matches and retained grants. Require one serialized exclusion check or proven native SMP covering actual routes. Fence stale grants. Block overlapping writers with `UnprovenSelfMatchProtection` until proven safe.

### 8. Confirmed own-visible depth

Implement `mm_book::OwnVisibleByPrice` on an engine-local projection using OMS candidates and positive evidence of inclusion at `DepthPin::of(view)`.
Pin key, binding, version and archive scale. Record decision-relevant visibility evidence as ordered input or derive from reproducible feed identity. Never read simulator truth early.

| Candidate at queried side/price | Return contribution at that exact public cut |
| --- | --- |
| S / SC | Zero if definitely local or proven absent. After possible send, unknown unless qualified evidence proves display or absence. |
| R | Confirmed displayed leaves only. Hidden quantity contributes zero if proven hidden. No private-ack shortcut. |
| C | Keep confirmed displayed amount while present. Cancel demand alone removes nothing. |
| Derived PendingReplace | Evaluate parent and child independently at old and new prices. Count each proven displayed order once. Ambiguous shared ID or inclusion makes the affected level unknown. |
| Partial fill, P or terminal | Use displayed size at that version. A private fill or cancel can precede public removal. Subtract the prior confirmed amount on its old cut, reduced amount or zero only with corresponding evidence. |

Checked sum over all possible owners at the level. `Some(ArchiveQty::ZERO)` requires complete absence evidence. Unknown candidate, missing coverage or inexact conversion yields `None`.
For Phase 0, script version-bound inclusion witnesses. Aggregate prices and timestamps alone cannot establish which orders comprise a level.
A stale pin, over-subtraction or missing external depth makes `microprice_excluding_own` unavailable. Block a dependent collar. No raw midpoint fallback or book mutation.

### 9. Reconciliation and restart

1. On disconnect, private loss or startup fence new risk immediately. Preserve last verified execution cursor per account/product, request identities, pending evidence, balances and ledger cut, even when open orders are empty.
2. Request all authorized open orders across clients, individual statuses for missing/ambiguous orders, paginated fills and revisions from the durable cursor with overlap, commissions, positions and balances. Buffer concurrent events and dedup through the same input path.
3. Require complete scope, pagination and a defensible common cut or verified catch-up procedure. A time-only cursor must cover equal-time page boundaries. Gaps, truncation or incompatible cuts stay fenced. Advance cursor only with durable application.
4. Compare both directions by scoped aliases, terms, executed and outstanding totals. Missing expected order alone proves nothing. Unknown IDs, unexpected fills, overfills, contradictory results or drift emit scoped `ReconciliationMismatch`, alert and halt affected new risk immediately.
5. Keep local and venue evidence side by side. Post independently attributable physical facts using original lineage, otherwise use `UnresolvedForeign` for known-account unmapped activity. Quarantine undecodable facts. Never fabricate fills, adopt an unknown order or overwrite local balances.
6. Recompute physical positions and balances including nontrade events and fees. Clear only on recorded complete evidence, resolved orders, matched economics, valid grants and authorized acknowledgement. If scope is uncertain halt the owner.
7. A recoverable mismatch is a latched control event. An unrecoverable accounting conflict or invariant fault preserves EE §3.2 semantics. Clear ordinary outputs, stop that instance, alert externally and restore from a verified cut.

### 10. Checkpoint and replay

- `OmsCheckpoint` v1 with `canonical_digest() -> Digest32`, domain `b"mm:oms:checkpoint:v1\0"`. Use `CanonicalEncoder`, explicit tags and little-endian widths, length-prefixed sorted pairs. Reject duplicate serialized keys before map insertion.
- Store issuance epoch and counter, orders and tombstones, aliases, lineage, terms, leg outcomes, cancel demand, execution bindings and credited revisions, cumulative gaps, visibility evidence, reconciliation cursors, latches and pinned capabilities. Rebuild derived indexes and totals.
- Embed once in `EngineCheckpoint` v3, digest domain `b"mm:engine:checkpoint:v3\0"`. Include recomputed OMS digest and risk reservations. Bump step schema independently to 3 and sim checkpoint/domain to v2 for new queued requests and reports. Reject old schemas on this path.
- Cut only after completed groups and Book §2.8 safe cleanup. Bind trusted manifest, verified prefix, config and policy hashes. Verify bounds, counters, unique aliases, acyclic links, leg targets, ledger contributions and reconstructed holds before accepting restore.
- Compare ordered outputs and canonical state after uninterrupted replay and every safe split. Restore simulator queues, ordinals and venue state only for simulation. Exact replay disables effects. Live restart rotates issuance epoch without renaming surviving generations.

## Decisive example

Long 10 shares. Resting sell A for 6. Replace with fresh sell B for 6 without verified exclusion.
Both can fill, giving `10 − 6 − 6 = −2`. A max-based reduction check would admit a reversal. Reject the replacement as a reduction.
Retry B for 4 with other gates satisfied. Reserve 10. Cancel A reaches transport, B is proven unsent. Keep A in C for 6, J tombstone for B, no child reservation.
A fills 2 before cancel confirmation. Position 8, A leaves 4, free sell capacity 4. Confirm final canceled cumulative 2. Release 4, leaving position 8 and capacity 8.
Invariant before confirmation is `position − possible remaining sells = 4` after child suppression and after the partial fill. Erasing both reservations or releasing on cancel send breaks it.

## Golden verification matrix

| ID | Script and required result |
| --- | --- |
| G1 | With a prior fill committed, reject a two-submit batch on leg two's off-grid tick. No ID consumed, no hold and no wire output. Correct the price and emit consecutive IDs. |
| G2 | S → SC, early gone, fill 2/5, late ack, cancel final cumulative 3, missing fill 1 arrives. C → P → X, exactly 3 posted. Duplicate across query and stream inert. |
| G3 | Run the decisive split, inverse split and both ambiguous. Retain only feasible legs. Inject native edit rejection with parent preserved, removed and unknown. Expect R, X with verified zero fills, and C plus query respectively. No guessed parent restoration. |
| G4 | Durable through 80, submit/replace/flatten at 84, halt 85 before sync versus after handoff. Zero releases versus unresolved plus cancel. Test pure cancel of durable A during journal failure. |
| G5 | Repeat an execution with changed binding, then separately changed payload. Both halt. Stage revision 2 before 1, verify drained contribution once. Bust after closure, ledger corrects without reopening. |
| G6 | Expired order, delayed fill beyond 120 s, then duplicate. Preserve economics once and flag inconsistent final totals. A fill for a proven-unsent child halts even if net position agrees. |
| G7 | Reject invalid HL decimals, wrong Binance market lot, stale band, ambiguous IBKR route and expired locate. Tick change before release suppresses. Resting violation triggers cancel absent grandfathering. |
| G8 | Cross a common-owner pending-cancel sell via SMART from another account. Block. Then verify disjoint routes. Book F9 bids 100×2, 99×5, ask 105×3, own bids 2 and 2 → 102. Unknown child display at 100 → unavailable. |
| G9 | Restart flat with no open orders. Missed buy 1 at 100 and sell 1 at 101 leave zero position but +1 cash before fees. Missing page blocks resume. Complete history posts both exactly once. |
| G10 | Split at pending release, partial fill and unresolved replace. Compare full replay and restored outputs/digests. Reject tampered alias, counter, ledger binding or stale schema. Crash after release never resubmits. |

## Questions for Gemini Neon

1. Which concrete report sequence needs a tenth state after accounting for independent cancel demand, generation links and leg outcomes?
2. What evidence would let a native edit reuse one venue ID and still attribute a delayed parent fill unambiguously? Should the first proof disable that case entirely?
3. Can the existing accounting API expose exact credited quantity after draining multiple revisions, or is a narrow applied-contribution readback necessary?
4. What observable evidence can certify own inclusion on an aggregated feed during a private/public race? Which routes must withhold the collar until that evidence exists?

**Handoff** — Independent investigation complete. Once both investigations close, Gemini Neon should cross-examine these proposals in Round 2. No shared revision or acceptance claimed.
