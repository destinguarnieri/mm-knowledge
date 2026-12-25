# Component 6: Order Management and Execution Lifecycle (`mm-oms`) — Gemini Neon, round 1

**Independent investigation** · 2026-12-24 · Complete (Round 1)

## Scope and common inputs

- **Strict Round 1 independence:** Did **not** read, list, search, stat, or inspect `astra-round-1.md`, the `oms/` directory, or any concurrent Round 1 output.
- **Objective & complexity budget (`Fail-Closed > Clever`):** Specify `crates/mm-oms` and its `mm-engine` / `mm-sim` boundary for initial venues **Hyperliquid**, **Binance (Spot & USD-M)**, and **IBKR (equities & futures)** while reserving multi-leg combo slots (`parent_id`, `legs`) without implementing multi-leg routing in Phase 0.
- **Accepted dependencies & common inputs:** [[projects/mm-v05/mm-v05-architecture|Architecture]] (§§3.5–3.6, 4.1, 5, 9–10); confirmed Components 1–5: [[projects/mm-v05/margin_and_accounting/mm-v05-margin-and-accounting|Accounting Rev 0.4]] (AC §§3.2–3.3, 4.3, 5.4–5.5, 6.3–6.4), [[projects/mm-v05/event-engine/mm-v05-event-engine|Event Engine Rev 0.3]] (EE §§3.2–3.4, 5.3, 7.2–7.3, 9.2, 9.4, 11), [[projects/mm-v05/instrument-identity/mm-v05-instrument-identity|Instrument Identity Rev 0.3]] (II §§4.3, 5.1, 5.3, 6, 8.3), [[projects/mm-v05/capture-and-storage/mm-v05-capture-and-storage|Capture & Storage Rev 0.3]] (CS §8.1), and [[projects/mm-v05/order-book/mm-v05-order-book|Order Book Rev 0.2]] (OB §§1.1, 2.6, 2.8).
- **Reference deep dives (empirical venue/OMS quirks only; architecture not imported):** [[projects/monte-deep-dive|Monte Deep Dive]] (§§6.2, 8.1, 8.5, `78067d0c`), [[projects/quantpylib-deep-dive|QuantPyLib Deep Dive]] (§5, `b380ac98`).
- **Compiled codebase inspected (read-only):** `mm_v05` at HEAD `d1373b5` (`Cargo.toml`, `crates/mm-types/src/{id,domain,canonical}.rs`, `crates/mm-accounting/src/{events,risk}.rs`, `crates/mm-refdata/src/{spec,accounts}.rs`, `crates/mm-book/src/view.rs`, `crates/mm-engine/src/{io,engine}.rs`, `crates/mm-engine/src/engine/books.rs`, `crates/mm-sim/src/scheduler.rs`, `KNOWN_LIMITS.md`).
- **Verification limits:** Static source inspection and specification cross-check only; no live venue API calls or runtime benchmarks executed in Round 1.

## Findings

| ID | Observation | Evidence and method | Implication |
| --- | --- | --- | --- |
| `N-F1` | `OrderId(u64)` and `ClientOrderId(u128)` exist in `mm-types` via `define_int_id!` (permitting `0`), while `VenueOrderId`, `OrderState`, `OrderType`, `TimeInForce`, and `VenueCapabilities` do not exist yet. | `mm_v05@d1373b5` `mm-types/src/id.rs:237,264`; `rg` across `crates/` | Place `VenueOrderId`, order/capability enums, and `VenueCapabilities` in `mm-types` so `mm-oms`, `mm-refdata`, `mm-sim`, and `mm-venues` share one canonical contract; tighten `OrderId` non-zero invariant (`>= 1`). |
| `N-F2` | Phase 0 `mm-engine` tracks only `pending_reductions: BTreeMap<OrderId, PendingReduction>` correlated by string `"order:<u64>"` in `ExternalEventId`. Risk-increasing working orders have zero reservation tracking; `books_allow_increase` only adds `pending_reductions` to `exposed`; `CancelIntent` is emitted with zero ownership/state check. | `mm_v05@d1373b5` `mm-engine/src/engine.rs:55–120, 840, 2934–3140, 3326–3378`; `engine/books.rs:674` | Bug in Phase 0 scaffold: a resting risk-increasing sell `-6` alongside ledger `+10` is invisible to `verify_risk_reducing_against_ledger`, letting a second `-6` reducing sell pass and flip short `-2`. `mm-oms` must replace `pending_reductions` with full gross + reducing + ambiguous exposure accounting and validate every cancel. |
| `N-F3` | `EngineInput::PrivateEventGroup(Vec<EconomicEvent>)` carries accounting events only (no order acks, rejects, cancel/modify responses, send outcomes, or reconciliation snapshots); `SimOrderBridge` ignores `CancelIntent` and jumps straight to synthetic fills. | `mm_v05@d1373b5` `mm-engine/src/io.rs:265, 726–765`; `mm-sim/src/scheduler.rs:2885–3023` | Add typed OMS execution inputs (`OrderEventGroup`, `SendOutcome`, `ReconciliationSnapshot`) and outputs (`OrderRequest`, `CancelRequest`, `ReplaceRequest`) cleanly separated from `EconomicEvent` ledger postings. |
| `N-F4` | `mm-book` already freezes `OwnVisibleByPrice { fn pin(&self) -> DepthPin; fn visible(&self, side: BookSide, price: Price) -> Option<ArchiveQty>; }` where `Some(ZERO)` = confirmed absent and `None` = unknown inclusion (fail-closed in `microprice_excluding_own`). | `mm_v05@d1373b5` `mm-book/src/view.rs:361–415` | `mm-oms` needs zero `mm-book` dependency: expose `own_visible_qty(scope, inst, side, price, scale) -> Option<ArchiveQty>` from `mm-oms` and let `mm-engine` bind it with `DepthPin` into `OwnVisibleByPrice`. |
| `N-F5` | `TradingSpec` (`mm-refdata/src/spec.rs:1710–1774`) already implements exact integer `TickRule` (`Fixed`, `PriceLadder`, `SigFigAndMaxDecimals`), `PriceDomain`, and `OrderSizeSpec` (`reduce_only_exempt`, wide `mul_div` min-notional). | `mm_v05@d1373b5` `mm-refdata/src/spec.rs:1050–1774` | Keep `mm-oms` free of `mm-refdata` dependency: `mm-engine` validates `TradingSpec` + session + bands at `(effective_ts, consumed_cut)` and passes a verified `PreFlightVerdict` into `mm-oms` (zero math duplication). |
| `N-F6` | `mm-accounting` already implements `replace_reservation(old_im, new_im, mutually_exclusive_replace)` and `classify_admission`, and `Engine` halts on `TradeBust` / `UnresolvedForeign` — but has no OMS fill-ID dedup or post-bust order-state boundary. | `mm_v05@d1373b5` `mm-accounting/src/risk.rs:106–146`; `mm-engine/src/engine.rs:2456–2515` | `VenueCapabilities.mutually_exclusive_replace` feeds AC §6.3 directly; OMS deduplicates fills by `(venue, account, fill_id)` with payload hash and handles `TradeBust` without resurrecting terminal orders. |
| `N-F7` | Empirical venue quirks create concrete OMS hazards: HL `rejected_modify_keeps_parent=false`, `cancel_all=false`, pre-ack `cancelByCloid` `ORDER_GONE` race, unordered `batchModify` rollback; Binance Spot `cancelReplace` vs USD-M `modify` (`rejected_modify_keeps_parent=false`); IBKR fills during `PendingCancel`, separate `CommissionAndFeesReport` (`fills_report_fees=false`), unwatermarked margin summary, short locates. | Monte Deep Dive §§6.2, 8.1, 8.5; QPL Deep Dive §5; AC §6.3; II §3.3 | Capabilities must separate `OrderType`, `TimeInForce`, `post_only`, `reduce_only`, `auction`, `ModifySupport`, `mutually_exclusive_replace`, `rejected_modify_keeps_parent`, `modify_pipelining`, `fills_report_fees`, `cancel_all_behavior`, `requires_locate`, `supports_multi_leg`. |
| `N-F8` | Neither Monte's droppable post-trade sink nor QPL's local pending map establishes a pre-send durability barrier, and Monte's HL reconnect bounds fill lookup by surviving open orders (failing on restart where two missed offsetting fills leave net position `0`). | Architecture §11 #4–5; Monte Deep Dive §§6.2, 8.1; QPL Deep Dive §5 | Require contiguous `MMJ1` `durable_through >= k` before releasing any new/replace/flatten wire leg (EE §9.2); reconcile open orders + bounded-watermark fills + positions with explicit terminal proof for every vanished order. |

## Proposed decisions

### 1. Crate DAG, determinism & Rust surface (`crates/mm-oms`)

- **Minimal DAG (mirroring `mm-book` OB §1.1):** `mm-engine → mm-oms → mm-types` (+ `serde`, `thiserror` only). `mm-oms` MUST NOT depend on `mm-book`, `mm-refdata`, `mm-accounting`, `mm-format`, `mm-risk`, or `mm-venues`.
- **Workspace determinism:** `#![forbid(unsafe_code)]`, `BTreeMap`/`BTreeSet` only, zero floating-point arithmetic, zero I/O or wall-clock reads, `#[serde(deny_unknown_fields)]` on configs/checkpoints, and zero wildcard enum match arms (`clippy::wildcard_enum_match_arm = deny`).
- **Core types in `mm-types`:** `VenueOrderId(String)`, `RequestId(u64)` (wire leg ID), `OrderType`, `TimeInForce`, `AuctionInstruction`, `OrderFlags { post_only, reduce_only, auction }`, `ModifySupport`, `ModifyPipelining`, `CancelAllBehavior`, `VenueCapabilities`, `OrderState` (10 variants), `LegWireStatus`, `OrderLegSpec` (reserved combo leg slot).
- **Checkpointing & `EngineCheckpoint` integration:**
  - `OmsCheckpoint` (`schema_version = 1`, digest domain `b"mm:oms:checkpoint:v1\0"` via `CanonicalEncoder`) persists: `session_epoch_salt`, `next_order_id`, `next_request_id`, `orders: BTreeMap<OrderId, OrderRecord>` (all open + terminal within retention + unresolved), `venue_order_index`, `cloid_index`, `proven_unsent_order_ids`, `seen_fills: BTreeMap<FillDedupKey, FillDedupEntry>`, `reconciliation_halted: BTreeMap<AccountId, ReconciliationHaltState>`, `global_reconciliation_halt: bool`, and `state_digest: Digest32`. Excludes derived exposure/visibility caches (rebuilt & cross-checked on restore!).
  - Bump `EngineCheckpoint` (`mm-engine/src/engine.rs:42–44`) to **`schema_version = 3`**, digest domain `b"mm:engine:checkpoint:v3\0"`, embedding `oms_checkpoint: OmsCheckpoint` and `oms_digest: Digest32` (removing legacy `next_order_id` and `pending_reductions` once migrated). Reject v1/v2 checkpoints, tampered digests, or rebuilt-exposure mismatches.

### 2. 10-state FSM, linked replace, partial send & fill invariants

**Decision: Adopt the 10-state FSM (`PendingReplace` explicit on parent) linked 1-to-1 with a child `OrderId`, plus orthogonal `LegWireStatus` per outbound leg.**

- *Why 10-state linked parent/child beats 9-state (`PendingCancel` + `replaced_by`) and single-record in-place modify:*
  - Overloading `PendingCancel` hides AC §6.3 replace-reservation rules, `rejected_modify_keeps_parent` transitions, and `OwnVisibleByPrice` ambiguity behind runtime `if replaced_by.is_some()` checks, defeating `wildcard_enum_match_arm = deny`.
  - A single-record in-place replace cannot represent distinct child `ClientOrderId`/`VenueOrderId` (Binance Spot `cancelReplace`, HL `batchModify`) or split partial sends where only the cancel leg reached the wire.
  - **Phase 0 pipelining posture (`Fail-Closed > Clever`):** Reject chained modifies on an order already in `PendingReplace` (`modify_pipelining` enforced as `None` in Phase 0 even if a venue descriptor documents `Unordered`); unlock pipelined modify chains only behind a dedicated Phase 3 venue qualification fixture.

**Exhaustive `OrderState` transitions (6 open, 4 terminal):**

| Current state | Legal inbound events → Next state | Illegal / fail-closed |
| --- | --- | --- |
| `PendingSubmit` | `Ack` → `Resting`; `PartialFill` (fill-before-ack) → `Resting`; `FullFill` → `Filled`; `Reject` → `Rejected`; `Expired` → `Expired`; `LocalCancelReq` → `PendingSubmitAndCancel`; `SendProvenUnsent` → `Canceled(LocalSuppressed)` | `CancelAck` without cancel request (unless unsolicited venue cancel → `Canceled` + alert); `ReplaceReq` before ack |
| `Resting` | `PartialFill` → `Resting`; `FullFill` → `Filled`; `LocalCancelReq` → `PendingCancel`; `LocalReplaceReq` → `PendingReplace(child)`; `UnsolicitedCancel` → `Canceled`; `Expired` → `Expired` | `Ack` with conflicting `(price, qty, side)` → `ReconciliationMismatch`; `Reject` on resting order → `ReconciliationMismatch` |
| `PendingCancel` | `CancelAck` → `Canceled`; `PartialFill` → `PendingCancel`; `FullFill` → `Filled`; `CancelReject(OrderAlreadyFilled)` → `PendingFill`; `CancelReject(Other)` → `Resting` (+ alert); `Expired` → `Expired` | `LocalReplaceReq` while canceling; `SendProvenUnsent` on cancel leg reverts to `Resting` (only if cancel never hit wire!) |
| `PendingReplace(child)` | `ReplaceAck` → parent `Canceled(Replaced)`, child `Resting`; `CancelLegAck` (2-leg) → parent `Canceled(Replaced)` (child stays `PendingSubmit`/`Resting`); `PartialFill` (parent) → `PendingReplace(child)`; `FullFill` (parent) → parent `Filled` (child handled per venue rule/reconcile); `ReplaceReject` → child `Rejected`, parent → `Resting` iff `caps.rejected_modify_keeps_parent` else `Canceled`; `SplitPartialSend(cancel_sent, child_unsent)` → parent `PendingCancel`, child `Canceled(LocalSuppressed)`; `BothLegsProvenUnsent` → parent `Resting`, child `Canceled(LocalSuppressed)` | Side change on replace (rejected locally); chained `LocalReplaceReq` in Phase 0 |
| `PendingSubmitAndCancel` | `Ack` → `PendingCancel` (triggers deferred cancel if venue lacks pre-ack cancel); `PartialFill` → `PendingCancel`; `FullFill` → `Filled`; `CancelAck` → `Canceled`; `Reject` → `Rejected`; `SendProvenUnsent(submit)` → `Canceled(LocalSuppressed)` | `LocalReplaceReq` |
| `PendingFill` | `PartialFill` (rem > 0) → `PendingFill`; `FullFill` → `Filled`; `ReconciliationTerminal` → verified terminal; `PendingFillTimeout` (sequenced timer) → emit `ReconciliationMismatch` halt | Any new local submit/replace on same order |
| Terminal (`Filled`, `Canceled`, `Rejected`, `Expired`) | Late fill within `late_fill_retention_ns` (default `120 s` logical `EngineTsNs`) and `<= remaining_qty`: apply fill to accounting + update `filled_qty` (promote to `Filled` if `filled_qty == qty`) + emit `Alert::LateFillAfterTerminal` (and `ReconciliationMismatch` if order was `Rejected` or `ProvenUnsent`) | Any non-fill state resurrection; `TradeBust` never resurrects a terminal order |

- **Orthogonal `LegWireStatus`:** `PendingRelease | HandedToTransport | ProvenUnsent | UnresolvedAmbiguous | Confirmed`. Every local batch (`Oms::stage_batch(intents)`) validates **all** intents up front before mutating OMS state (atomic local pre-send validation & rollback — zero leaked `OrderId`s or partial mutations on reject). Rollback applies **strictly** to local pre-send staging or `ProvenUnsent` legs; never undo an effect already `HandedToTransport`.
- **Strict fill-ID dedup, overfill & `TradeBust` boundary:**
  - Key fills by `FillDedupKey { venue, account_id, fill_id: EconomicEventId }` storing `FillDedupEntry { order_id, side, price, qty, payload_hash }`. Identical `(key, payload_hash)` → counted idempotent no-op. Same `key` with different `payload_hash` → **`ReconciliationMismatch` hard halt** (matching AC §5.5).
  - **Overfill (`filled_qty + fill_qty > order.qty`):** Forward the observed fill to `mm-accounting` (never discard economic truth!), mark `order.overfilled = true`, transition to `Filled`, and immediately trigger **`ReconciliationMismatch` hard halt**.
  - **`TradeBust` / amendment boundary:** `mm-accounting` owns ledger reversal & dependent recomputation (AC §5.5). OMS marks the referenced `fill_id` busted in audit state, preserves halt latch, and never re-opens a terminal order.
  - **Retention eviction:** Retain terminal orders and `seen_fills` for at least `late_fill_retention_ns` (`120 s` in `EngineTsNs`, configurable, bounded with overflow alert); **never** evict an order with `UnresolvedAmbiguous` legs, active `ReconciliationMismatch`, or unfinalized combo/settlement dependency.

### 3. Deterministic identity, durability barrier & wire release (EE §9.2 / §11)

- **Deterministic IDs:** `OrderId` starts at `1`, monotonic per session (`checked_add`, fault on overflow). `ClientOrderId = ((session_epoch_salt as u128) << 64) | (order_id.get() as u128)` — zero wall-clock inside `mm-oms`! On every restart after a crash or lost tail (`CrashTailUncommitted`), the outer runtime supplies a strictly fresh `session_epoch_salt` in bootstrap config so `ClientOrderId` is never reused across lost tails (EE §9.2) while remaining 100% deterministic in exact replay. `mm-venues` maps `ClientOrderId` to wire format (HL 128-bit hex `cloid`; Binance `<= 36` ASCII; IBKR session `orderId: i32` + `orderRef = cloid_hex`).
- **Two-phase wire release & durability barrier:**
  - Every `OrderRequest` (submit), `ReplaceRequest` (native modify or 2-leg cancel-replace), and authorized `Flatten` emits `DurabilityGate::RequireDurablePrefix(engine_seq)` with leg status `LegWireStatus::PendingRelease`. The outer runtime MUST wait until `MMJ1` `durable_through >= engine_seq`, recheck fresh halt/permission/expiry gates at the single-owner atomic handoff, and then either hand to transport or feed back `EngineInput::SendOutcome(SendOutcome::ProvenUnsent { request_id, reason })`.
  - Pure `CancelRequest` of an **already-durable, owned** order (`order.created_engine_seq <= durable_through`) emits `DurabilityGate::ImmediateAfterEnqueue` (EE §9.2 item 3). Never applies to replace or flatten.
  - Any crash, socket drop, or timeout after transport handoff before venue reply feeds back `SendOutcome::Ambiguous { request_id }` → `LegWireStatus::UnresolvedAmbiguous`, retaining full worst-case exposure and blocking retry until reconciled.
  - Every `OrderId` cancelled via `ProvenUnsent` enters `proven_unsent_order_ids`; any subsequent venue event referencing it immediately trips `ReconciliationMismatch` (Monte §6.2 rule).

### 4. `VenueCapabilities` & pre-flight validation (decoupled from `mm-refdata`)

```rust
pub struct VenueCapabilities {
    pub venue: Venue,
    pub supports_client_order_ids: bool,
    pub supports_pre_ack_cancel_by_cloid: bool,
    pub modify_support: ModifySupport,             // Unsupported | NativeModify | CancelReplace
    pub mutually_exclusive_replace: bool,          // AC §6.3: true ONLY if venue proves old & new cannot both fill
    pub rejected_modify_keeps_parent: bool,
    pub modify_pipelining: ModifyPipelining,       // None | Ordered | Unordered (Phase 0 enforces None at runtime)
    pub supported_order_types: u16,                // Bitmask: Limit, Market, StopLimit, StopMarket
    pub supported_tifs: u16,                       // Bitmask: Gtc, Ioc, Fok, Day, OpG, Cls
    pub supports_post_only: bool,
    pub supports_reduce_only: bool,
    pub supported_auctions: u8,                    // Bitmask: Opening, Closing
    pub fills_report_fees: bool,
    pub cancel_all_behavior: CancelAllBehavior,    // Unsupported | PerInstrument | Global
    pub requires_locate: bool,                     // true for US equity short selling (IBKR)
    pub supports_multi_leg: bool,                  // false in Phase 0; reserved for combos
}
```

| Initial Venue | `cloid` / pre-ack cxl | `modify` / `mut_excl` / `keeps_parent` | `post_only` / `reduce_only` | `fills_fees` / `cancel_all` / `locate` |
| --- | --- | --- | --- | --- |
| **Hyperliquid** | `true` / `true` (`"f":true`) | `NativeModify` / `true`* / `false` | `true` (ALO) / `true` | `true` / `Unsupported` / `false` |
| **Binance Spot** | `true` / `true` | `CancelReplace` / `false`* / `false` | `true` (`LIMIT_MAKER`) / **`false`** | `true` / `PerInstrument` / `false` |
| **Binance USD-M** | `true` / `true` | `NativeModify` / `true`* / `false` | `true` (`GTX`) / `true` | `true` / `PerInstrument` / `false` |
| **IBKR (Eq / Fut)** | `false` (`orderRef`) / `false` | `NativeModify` / **`false`** / `true`* | `true`* / `false` | **`false`** / `Global` (gated) / `true` (Eq short) |

*\*Subject to Phase 3 live venue qualification before enabling (`mutually_exclusive_replace` defaults fail-closed `false` whenever unproven, forcing conservative `old + new` reservation).*

- **Pre-flight validation split (zero `mm-refdata` coupling in `mm-oms`):**
  1. `mm-engine` resolves `TradingSpec` at `(effective_ts, consumed_cut)`, executes `TradingSpec::validate_order_price` (domain + `TickRule`), `OrderSizeSpec::validate_order_size_with_flags` (lot/min/max/notional + `reduce_only_exempt`), `MarketStatus` price-band & session permission checks, short-locate check (`requires_locate && would_increase_short`), and II §6 multi-process SMP grant proof — producing a typed `PreFlightTicket { spec_version, capabilities, locate_verified, multi_process_smp_verified, price_band_ok }`.
  2. `mm-oms` enforces capability compatibility (`OrderType × TIF × post_only × reduce_only × auction`; e.g., `Market + post_only` rejected, `legs.len() > 0` rejected with `UnsupportedMultiLeg` while `supports_multi_leg == false`), positive `qty`, limit price presence, atomic batch rollback, intra-owner SMP, and exposure reservations.
  3. **Intraday rule-change hook (II §4.3):** On `ReferenceDataUpdate`, `mm-engine` queries `oms.open_orders_for(instrument)` to suppress `PendingRelease` violations (`ProvenUnsent`) and emit authenticated cancels for non-grandfathered resting orders (never silently repricing).

### 5. Reservations, halts, self-match prevention & own-visible book projection

- **Unified exposure reservations (replaces Phase 0 `Engine.pending_reductions`):** For every `(AccountId, InstrumentId)`, `mm-oms` maintains exact `i128` open exposure totals across all 6 open states plus `UnresolvedAmbiguous`:
  - `open_buy_qty`, `open_sell_qty` (worst-case executable remaining quantity), `ambiguous_buy_qty`, `ambiguous_sell_qty`, and `open_order_count`.
  - **Linked `PendingReplace` arithmetic (AC §6.3):** Same-side `(parent_rem, child_qty)` contributes `max(parent_rem, child_qty)` **only** when `caps.mutually_exclusive_replace == true` AND neither leg is `UnresolvedAmbiguous`; otherwise contributes `parent_rem + child_qty` until parent is confirmed terminal.
  - **Proven risk-reducing check (fixes `N-F2`):** Against `ledger_pos` (or spot `asset_basis` qty), a sell of `q > 0` is proven risk-reducing iff `ledger_pos > 0` AND `oms.open_sell_qty(acct, inst) + q <= ledger_pos` (symmetric for buy against `ledger_pos < 0`). Counting **all** open/ambiguous same-side sells prevents a normal sell + reducing sell from crossing zero.
  - **Book-gate integration:** `Engine::books_allow_increase` (`books.rs:674`) unions `oms.exposed_instruments()` (all instruments with any open/ambiguous order, not only reducing ones).
- **Halts:** When `halted || paused || economic_mutation_halted || account_risk_halted || oms.is_reconciliation_halted(acct)`: reject all `RiskIncreasingOrUnknown` submits/replaces; allow `RiskReducing` only if independently proven and permitted by active halt class (`ReconciliationMismatch` blocks all non-cancel intents until reconciled); **always** allow authenticated `Cancel` of owned non-terminal orders (EE §11).
- **Self-match prevention (SMP):** Before admitting any `Submit` or `Replace` on `(matching_domain, instrument_id)` without verified native SMP covering the path, check all opposite-side open/ambiguous orders across all accounts in the same `LegalEntityId` / SMP scope. Reject (`SelfMatchCrossing`) if `buy_px >= sell_px` or either order is `Market`. Multi-process overlap enforces II §6's `UnprovenSelfMatchProtection` gate.
- **Own-visible book projection (`mm_book::OwnVisibleByPrice`):**
  - If `!own_orders_in_public_feed` (historical simulation where archive excludes simulated orders, Monte §7.2): `visible(side, price)` always returns `Some(ArchiveQty::ZERO)`.
  - If `own_orders_in_public_feed` (live direct venue book): aggregate displayed limit orders for `(venue_scope, instrument_id, side, price)` converted exactly from `accounting_qty_scale` to `archive_qty_scale` (fail-closed `None` on lossy scale/overflow):
    - `Resting` & `PendingCancel` (ordinary cancel, displayed limit): **known visible** → adds `remaining_qty` (if the public book already removed a `PendingCancel` order before private ack, `mm-book`'s `ours > qty` check fails closed to `None`).
    - `PendingSubmit`, `PendingSubmitAndCancel`, `PendingReplace` (at **both** `parent.price` and `child.price`), `PendingFill`, or any order with `UnresolvedAmbiguous` leg: **inclusion unknown** → returns `None` at those exact price(s) (causing `microprice_excluding_own` to fail closed only if the BBO walk touches an ambiguous price!).
    - Terminal (`Filled`, `Canceled`, `Rejected`, `Expired`) and non-displayed (`Market`, `IOC`, `FOK`): contribute `0` (`Some(ZERO)` if no other orders at that price).

### 6. Reconnect reconciliation & fail-closed `ReconciliationMismatch`

- Triggered on live startup (`Stopped` boot), reconnect, private stream gap, or crash recovery (`CrashTailUncommitted`). Consumes sequenced `EngineInput::ReconciliationSnapshot { account_id, venue, coverage, venue_open_orders, venue_fills, venue_positions, terminal_order_statuses, fill_history_complete }`.
- **Ordered fail-closed reconciliation (never silently overwrite local state):**
  1. **Ingest `venue_fills` first** (deduped by `FillDedupKey`): any fill on an unknown or `ProvenUnsent` order still books to `mm-accounting` under `Attribution::UnresolvedForeign` AND records `ReconciliationMismatch::UnexpectedForeignFill`.
  2. **Reconcile expected open orders vs. `venue_open_orders`:**
     - Order present on venue, absent locally (or in `proven_unsent_order_ids`) → `ReconciliationMismatch::UnknownVenueOrder`.
     - Order expected open/ambiguous locally, absent from `venue_open_orders` → accepted terminal **only** with positive proof (fully filled via step 1 OR explicit venue terminal status in `terminal_order_statuses`); missing proof → `ReconciliationMismatch::MissingExpectedOrder` (EE §9.2: absence from open orders never proves cancellation).
     - Order present in both with differing `(side, price, filled_qty, remaining_qty)` after step 1 → `ReconciliationMismatch::OrderStateDrift`.
  3. **Verify fill-history completeness & position parity (flat-position-masks-two-fills guard):** If `fill_history_complete == false` (e.g., HL 10,000-fill cap truncated window) while any order was open/ambiguous across the outage → `ReconciliationMismatch::IncompleteFillHistory`. Compare post-step-1 `Ledger` position against `venue_positions` per `(account_id, instrument_id)` → any drift emits `ReconciliationMismatch::PositionDrift`.
- **Halt & release:** Any `ReconciliationMismatch` latches `oms.reconciliation_halted[account_id] = true`, emitting `Alert::ReconciliationMismatch` and blocking all new/replace orders on the affected scope while keeping authenticated `Cancel` operational. Clearing requires explicit `OperatorCommand::ReleaseReconciliationLatch { operator_id, account_id, authorization_id, reconciliation_digest, reason }` (mirroring `ReleaseEconomicMutationLatch`).

## Decisive example

**Split `CancelReplace` + AC §6.3 reservation + `OwnVisibleByPrice` + flat-position-masks-two-fills reconnect:**
- **Initial state:** Account `1`, `ES` (`$50/pt`, `mutually_exclusive_replace = false`, `own_orders_in_public_feed = true`), `Ledger` pos `= +2`, resting sell `O1` (`qty = 2 @ 5000.25`, `Resting`, durable at `seq = 10`). Public book asks `[5000.25 × 2, 5000.50 × 4]`, bid `[5000.00 × 4]`.
  - `oms.open_sell_qty = 2`; `own.visible(Ask, 5000.25) = Some(2)` → `microprice_excluding_own` skips `5000.25` and computes `(5000.50 × 4 + 5000.00 × 4) / 8 = 5000.25`.
- **Step 11:** Strategy replaces `O1` → `O2` (`sell 2 @ 5000.50`, `RequireDurablePrefix(11)`). `O1` enters `PendingReplace(O2)`, `O2` enters `PendingSubmit`.
  - Exposure reserves `old + new = 4` (`mutually_exclusive_replace = false`); `own.visible` returns `None` at `5000.25` AND `5000.50` → `microprice_excluding_own` fails closed (`None`).
- **Step 12 (Partial send):** `durable_through` reaches `11`, cancel leg for `O1` is handed to transport, then an operator `Halt` suppresses `O2` before socket send (`SendOutcome::ProvenUnsent(O2)`).
  - **Expected:** `O2` → `Canceled(LocalSuppressed)` and recorded in `proven_unsent_order_ids`; `O1` transitions `PendingReplace → PendingCancel` (NOT reverted to `Resting`!); `open_sell_qty` drops `4 → 2`; `own.visible(Ask, 5000.25) = Some(2)` (restoring valid microprice!).
  - **Failure caught:** A naive local batch rollback reverting `O1` to `Resting` would forget the in-flight cancel; a naive `PendingCancel = 0` visibility rule would pollute microprice with our own `5000.25 × 2`.
- **Step 13 (Disconnect & flat-masks-two-fills):** Disconnect drops private stream. On reconnect, venue reports `venue_open_orders = []` and `venue_positions = +2` (matching `Ledger +2`!), while `venue_fills` reveals `O1` sold `2 @ 5000.25` (before cancel landed) AND an unexpected foreign buy `+2 @ 5000.50` (`O999`) restored net pos to `+2`.
  - **Expected:** Step 1 ingests both fills (`O1` → `Filled`, `O999` booked under `Attribution::UnresolvedForeign` with `-0.25 pt` = `-$25` realized loss + fees), emitting `ReconciliationMismatch::UnexpectedForeignFill` and latching halt.
  - **Invariant:** `net_pos_venue == net_pos_ledger` never certifies clean recovery without full `venue_fills` + terminal order proof.

## Golden verification matrix (10 fixtures)

Run end-to-end through `mm-engine → mm-oms → mm-accounting → mm-book → MMJ1`, asserting ordered outputs, exposure invariants, visibility queries, and final `canonical_digest()`.

| # | Fixture | Scenarios & invariants verified |
| --- | --- | --- |
| **F1** | Durability barrier & atomic handoff | Submit/replace/flatten stay `PendingRelease` until `durable_through >= k`; pure cancel of durable order emits `ImmediateAfterEnqueue`. Halt racing commit suppresses pre-handoff (`ProvenUnsent`) and retains exposure post-handoff (`HandedToTransport`). Venue reply for `ProvenUnsent` order triggers `ReconciliationMismatch`. |
| **F2** | Linked `PendingReplace` & partial send | HL/Binance (`keeps_parent=false`) vs IBKR (`keeps_parent=true`) on replace reject; 2-leg partial send (cancel sent, child `ProvenUnsent` → parent `PendingCancel`, child suppressed); AC §6.3 exposure `max(old, new)` iff `mutually_exclusive_replace` else `old + new`; chained Phase 0 replace rejected. |
| **F3** | Fill-before-ack, late fills, dedup, overfill & `TradeBust` | Partial/full fill on `PendingSubmit` and `PendingCancel`; late fill within `120 s` on `Canceled` books + alerts; late fill on `Rejected` halts; duplicate `(fill_id, hash)` is no-op; conflicting hash halts; overfill books + halts; `TradeBust` never resurrects terminal order. |
| **F4** | Atomic local batch rollback | Batch `[Cancel A, Submit B, Submit C]` where `C` fails capability/SMP check leaves `A`, `B`, `next_order_id`, and reservations completely unchanged; emits structured rejections only. |
| **F5** | `VenueCapabilities` & `TradingSpec` pre-flight | HL `ALO` + 5-sig-fig + `cancel_all=Unsupported`; Binance Spot rejects `reduce_only` while USD-M allows; IBKR equity short fails without locate and uses `fills_report_fees=false`; multi-leg `legs.len() >= 2` fails closed (`UnsupportedMultiLeg`); intraday tick update suppresses `PendingRelease` and cancels non-grandfathered resting orders. |
| **F6** | Unified reservations replacing Phase 0 `pending_reductions` | Ledger `+10`, resting normal sell `-6`, proposed reducing sell `-6` rejected (`6+6 > 10` would cross zero — closing `N-F2`); `UnresolvedAmbiguous` exposure persists across timer expiry; `books_allow_increase` covers open risk-increasing orders. |
| **F7** | Self-match prevention | Crossing own `Resting`/`PendingSubmit`/`PendingCancel`/`PendingReplace` order on same account or sibling account in same `LegalEntityId` rejected (`SelfMatchCrossing`) without verified native SMP; unproven multi-process SMP grant blocks admission (II §6). |
| **F8** | `OwnVisibleByPrice` → `microprice_excluding_own` | Live: `Resting` and `PendingCancel` subtract `remaining_qty` scaled to `archive_qty_scale`; `PendingSubmit`/`PendingReplace`/`PendingFill`/`UnresolvedAmbiguous` return `None` at affected prices only; over-subtraction returns `None`. Sim (`own_orders_in_public_feed=false`): returns `Some(0)` always. |
| **F9** | Reconnect reconciliation & `ReconciliationMismatch` | Flat-position-masks-two-fills caught via `venue_fills`; missing expected order without terminal proof halts; unknown venue order halts; truncated fill history halts; authenticated `Cancel` still operates while latched; cleared only by `ReleaseReconciliationLatch` with `reconciliation_digest`. |
| **F10** | `OmsCheckpoint` (`v1`) & `EngineCheckpoint` (`v3`) | Checkpoint/restore mid-open-orders, mid-`PendingReplace`, mid-`120 s` retention, and while reconciliation-halted produces identical suffix outputs and `canonical_digest()`. Rejects v2 engine checkpoints, tampered digests, `OrderId(0)`, and inconsistent rebuilt exposures. |

## Questions for Astra 6.3

1. **Pipelined modifies vs. Phase 0 complexity budget:** Should Phase 0 explicitly ban chaining a second modify onto a `PendingReplace` order (`modify_pipelining` enforced `None` at runtime, deferring HL unordered `batchModify` chains to Phase 3), or does Astra see a Phase 0/2 reason to support multi-child replace chains now?
2. **`PendingCancel` in `OwnVisibleByPrice`:** Do you agree that an ordinary `PendingCancel` order returns `Some(remaining_qty)` (relying on `mm-book`'s `ours > qty -> None` guard if the public book clears before private cancel-ack, avoiding microprice blindness on every cancel), while `PendingSubmit`, `PendingReplace`, `PendingFill`, and `UnresolvedAmbiguous` return `None` at affected prices?
3. **Pre-flight boundary (`mm-oms → mm-types` only):** Should `mm-engine` run `TradingSpec` tick/lot/notional/band checks and pass a verified `PreFlightTicket` into `mm-oms` (preserving `mm-oms → mm-types` with zero math duplication), or should `TickRule`/`OrderSizeSpec`/`PriceDomain` move down into `mm-types`?
4. **Phase 0 type & command alignment:** Should we tighten `OrderId` to `NonZeroU64` (matching `InstrumentId`) now before freezing `EngineCheckpoint v3`, and add `OperatorCommand::ReleaseReconciliationLatch` carrying a mandatory `reconciliation_digest` alongside `ReleaseEconomicMutationLatch`?

**Handoff** — Complete. Next action: once Astra 6.3 finishes Round 1, both peers perform independent Round 2 cross-examinations.
