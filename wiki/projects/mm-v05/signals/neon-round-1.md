# Component 8: Signal Graph, Feature Computation and Strategy Lifecycle (`mm-signals`) — Gemini Neon, round 1

**Independent investigation** · 2026-12-25 · Blind Round 1 (zero exposure to peer findings)

## Scope and common inputs

Design `crates/mm-signals` (deterministic topological signal DAG, feature computation, exported model inference, and unified multi-horizon strategy lifecycle) and its minimal `mm-engine` / `mm-types` seams under the founder's **Fail-Closed > Clever** complexity budget.

- **Primary codebase inspected:** `mm_v05@fbde26e` (`Cargo.toml`, `clippy.toml`, `KNOWN_LIMITS.md`, `crates/AGENTS.md`, `mm-types`, `mm-refdata`, `mm-book`, `mm-oms`, `mm-engine`, `mm-sim`).
- **Confirmed dependency contracts:** [[projects/mm-v05/mm-v05-architecture|Architecture]] §§3.1, 3.3–3.4, 4.1–4.4; [[projects/mm-v05/event-engine/mm-v05-event-engine|EE 0.3]] §§3.4, 5.6, 6.4, 7.4, 8.1–8.3, 9.4; [[projects/mm-v05/instrument-identity/mm-v05-instrument-identity|II 0.3]] §§3.3, 7.3–7.4, 8.1, 8.4; [[projects/mm-v05/order-book/mm-v05-order-book|OB 0.2]] §§2.2, 2.6; [[projects/mm-v05/oms/mm-v05-oms|OMS 0.2]] §§2.2–2.7; [[projects/mm-v05/exchange-simulation/mm-v05-exchange-simulation|ES 0.2]] §§2.3–2.4.
- **Qualified secondary reference:** [[projects/monte-deep-dive|Monte Deep Dive]] §§4–6.1 (secondary account; not executed or directly inspected at source).
- **Verification limits:** Static source inspection and hand-worked arithmetic only; no code modified, compiled, or benchmarked in Round 1.

---

## Findings

| ID | Observation | Evidence and method | Implication |
| --- | --- | --- | --- |
| **N1** | `EngineHook::hook_id()` defaults to `"noop"` and `snapshot_state()` is infallible (`Option<Vec<u8>>`), while `EngineCheckpoint v3` already digests and verifies `hook_id`, `hook_version`, and `hook_state` on `restore_with_hook` (propagated by `SimRunner::restore_with_hook`). | Inspected `mm_v05@fbde26e`: `crates/mm-engine/src/engine.rs:692-725, 807-812, 899-904, 1100-1111, 1179-1181`; `KNOWN_LIMITS.md:62`; `crates/mm-sim/src/scheduler/checkpoint.rs:226-230`. | Remove default `"noop"` from trait (keep on `NoopHook`); make `snapshot_state()` fallible (`Result<Option<Vec<u8>>, EngineFault>`); persist `SignalHostCheckpoint` inside `EngineCheckpoint.hook_state` with **zero `EngineCheckpoint v3` / `SimCheckpoint v3` schema bump**. |
| **N2** | `Engine::invoke_hook` collects all `HookAction`s before calling `apply_hook_actions`, runs `on_market_packet` once before Phase 3 cleanup (`evidence.clear()`, `previous_packet_signed_qty`), and has no Phase 3 hook callback. | Inspected `mm_v05@fbde26e`: `crates/mm-engine/src/engine.rs:1938-2001, 2739-2785`. | Violates EE §3.4 (*"Each [actor] sees earlier reservations, including within a phase"*) when co-hosted actors share an `Engine`, and gives signal graphs no structural Phase-3 cleanup seam. Needs a phased/per-actor commit seam and a non-actionable `on_market_packet_cleanup` callback. |
| **N3** | `EngineInput::BookControl` mutates book validity (`BeginRefresh`, `Discontinuity`, `Status`, `DeadlineCheck`) without invoking any `EngineHook` callback. | Inspected `mm_v05@fbde26e`: `crates/mm-engine/src/engine.rs:1530-1537`; `crates/mm-engine/src/engine/books.rs:845-875`. | Without `EngineHook::on_book_control`, book-derived signals stay stale/ready after a control-triggered `Valid → Seeding/Invalid` until the next packet or timer. |
| **N4** | `BookRegistry::route` returns `Err("unregistered book route")` for `RecordBody::Bar(_)` whenever any `BookRoute` is registered (`!self.routes.is_empty()`). | Inspected `mm_v05@fbde26e`: `crates/mm-engine/src/engine/books.rs:547-582`; `KNOWN_LIMITS.md:94`. | Mixed multi-asset runs (e.g., L3 ES + Bar AAPL) currently fail at packet admission. Return `Ok(None)` for `RecordBody::Bar(_)` so bars traverse the observation path into `EngineHook`. |
| **N5** | Workspace `clippy.toml` bans `HashMap`/`HashSet`, OS clocks, and 50 `f64`/`f32` transcendentals (requiring `libm::*`), and `Cargo.toml` sets `float_arithmetic = "warn"` with no `-ffast-math`/`-march=native`, **but `f64::mul_add`/`f32::mul_add` are not yet banned**. | Inspected `mm_v05@fbde26e`: `Cargo.toml:45-56`; `clippy.toml:4-72`; `crates/AGENTS.md:5-14`. | Hardware FMA (`mul_add`) can diverge across `x86_64` non-FMA vs `aarch64` targets. Add `f64::mul_add` and `f32::mul_add` to `clippy.toml` bans before enabling any float math in `mm-signals`. |
| **N6** | `Engine::rules` checks raw `first_notice_ns <= at` / `broker_closeout_cutoff_ns <= at`, without subtracting `firm_safety_buffer` in open trading time (II §8.4); `SeriesId(u64)` exists in `mm-types`, while `BarSpec` is not yet defined. | Inspected `mm_v05@fbde26e`: `crates/mm-engine/src/engine/orders/admission.rs:64-73`; `crates/mm-types/src/id.rs:253`. | Add `BarSpec` to `mm-types` and an open-time `flat_deadline` helper over `CalendarTable` so strategies flatten physically delivered futures ahead of breaks/holidays and fail closed on `MissingDeliveryExitEvidence`. |

---

## Proposed decisions

### D1 · Crate DAG, determinism & numeric representation (`mm-signals`)
- **Crate placement (Proposal):** Place `crates/mm-signals` **above `mm-engine`** (`mm-signals -> {mm-engine, mm-book, mm-oms, mm-refdata, mm-accounting, mm-types, libm, serde, serde_json, thiserror}`), rejecting Architecture §4.1's pre-Component-5 placement (`mm-signals` below `mm-oms`/`mm-engine`).
  - *Comparison:* Placing `mm-signals` below `mm-engine` either drags `libm`/floats transitively into `mm-engine` or forces duplicating mirror traits for `Oms`, `Ledger`, `TradingSpec`, and `OrderBatch` inside `mm-signals`. Placing `mm-signals` above `mm-engine` keeps `mm-engine`, `mm-book`, `mm-oms`, `mm-accounting`, `mm-refdata`, and `mm-sim` **100% zero-float** (`#![deny(clippy::float_arithmetic)]`) while letting `StrategyHost` implement `EngineHook` directly over `EngineView` and `OrderBatch`. Internally, keep `mm-signals::graph` strictly decoupled from OMS/ledger (taking a narrow read-only `MarketSignalInput`) so Component 9 (`mm_py` / offline sampling) can run the DAG standalone.
  - *Lints:* `#![forbid(unsafe_code)]`, `#![deny(clippy::wildcard_enum_match_arm)]`, `BTreeMap`/`BTreeSet` only, zero I/O, OS clocks, or ambient RNG; `#[allow(clippy::float_arithmetic)]` scoped only to numeric signal/inference modules.
- **Hybrid numeric representation (Proposal):** Reject pure fixed-point everywhere in `mm-signals` (unworkable for `TreeEnsemble` XGBoost `f32` parity, time/volume-decayed `exp2`, and multi-decade `EwmaVar`/`sqrt` dynamic range). Adopt a **3-zone hybrid**:
  1. **Exact integer pre-projection:** Compute `Midpoint` (`HalfEven`), `Spread` (`diff_atoms_i128`), `Microprice(exclude_own_orders=true)` (delegating to `EngineView::microprice_excluding_own`, `crates/mm-book/src/view.rs:369-415`), `SignedTradeFlow`, and `SessionBarBuilder` OHLCV/VWAP in checked `i64`/`i128` atoms before projecting to float (eliminating catastrophic cancellation on `Microprice - Midpoint`).
  2. **Canonical `FiniteF64(f64)` inside DAG math & inference:** Constructor rejects `NaN`/`±Inf` (returning `SignalValue::Invalid(DomainError)`), normalizes `-0.0` to `+0.0`, implements `Eq`/`Ord` via canonical bits, hashes via `CanonicalEncoder::write_u64(v.canonical_bits())`, uses pure-Rust `libm::*` only, and bans `mul_add`/FMA/fast-math (N5). `TreeEnsemble` casts features to `f32`, evaluates strict `<` against `f32` thresholds (matching XGBoost/LightGBM; qualified secondary Monte §§4.2, 5), and accumulates `f32` leaves in `f64` + `libm::exp` for `Logistic`/`Exp` links.
  3. **Strict integer boundary at `OrderIntent`:** Reconciler validates finiteness and bounds, converts desired target prices to `Price(i64)` via `TradingSpec::round_order_price(..., Floor|Ceiling)` (`mm-refdata/src/spec.rs:1759-1769`) and sizes to `Qty(i128)` floored to `OrderSizeSpec.lot_step`. Zero floats ever enter `OrderIntent`, `mm-oms`, `mm-accounting`, or `mm-sim`.

### D2 · 3-phase packet lifecycle, `EngineHook` seam & zero-alloc DAG
- **Minimal `mm-engine` upgrades (fixing N1–N4):**
  1. Remove default `"noop"` from `EngineHook::hook_id()`, keep on `NoopHook`; change `snapshot_state(&self) -> Result<Option<Vec<u8>>, EngineFault>`.
  2. Add `EngineHook::on_book_control(&mut self, view, control, actions)` and allow `RecordBody::Bar(_)` to return `Ok(None)` in `BookRegistry::route()`.
  3. Replace single-shot packet dispatch with a backward-compatible phased actor seam on `EngineHook`:
     - `on_market_phase1_update(&mut self, view, pkt)` (pure DAG update, no actions) -> engine loops `next_actor_actions(PacketPhase::Phase1, view, actions)` committing `apply_hook_actions` after **each** actor in ascending `StrategyId` order (satisfying EE §3.4 same-phase reservation visibility!).
     - `on_market_phase2_eop(&mut self, view, pkt)` (EOP accumulators, `SessionBarBuilder`, `PreviousPacket` capture, coalesced `SamplerSink`) -> engine loops `next_actor_actions(PacketPhase::Phase2, view, actions)` committing after each actor.
     - `on_market_phase3_cleanup(&mut self, touched_instruments: &[InstrumentId])` — **takes no `actions` buffer**, making EE §6.4 *"no actor runs, no sampler emits in Phase 3"* a compile-time guarantee.
     - Same sequential per-actor commit loop applies to `on_timer_fired`, `on_private_records`, `on_session_transition`, `on_market_status`, `on_refdata_update`, `on_discontinuity`, `on_operator_command`. Existing single-hook tests keep default pass-through behavior.
- **Zero-alloc topological DAG:** Freeze validates DAG acyclicity (Kahn's sort -> dense `NodeId(usize)`), unique specs, and hard caps (`MAX_NODES = 4096`, `MAX_EDGES = 16384`), preallocating two reusable `PendingSignals { words: Vec<u64> }` bitsets (`pop_lowest()` via `trailing_zeros()`, zero heap allocations per steady-state packet; inspired by qualified secondary Monte §4.1).
  - *Phase 2 flush invariant:* Before running EOP subscriber at topo index `i`, flush pending dependencies strictly `<= i` so upstream EOP outputs settle before downstream EOP nodes read them without prematurely firing nodes beyond `i`.
  - *Strict scope isolation (EE §6.4):* Market packet Phase 3 resets impulses and publishes `PreviousPacket` strictly for `touched_instruments`; `TimeClock(c)` pulses and resets only clock `c`, never touching market impulses or `PreviousPacket`.

### D3 · Content-addressed identity, validity, warmup & session/series boundaries
- **Content addressing:** Hash frozen DAG topology, node variants, `FiniteF64::canonical_bits()`, input bindings, and pinned model digests into `graph_sha256` (`b"mm:signals:graph:v1\0"`) and `model_sha256` (`b"mm:signals:model:v1\0"`).
- **Explicit `SignalValue` (zero silent `NaN`):**
  ```rust
  pub enum SignalValue {
      Ready(FiniteF64),
      Warming { observed: u64, required: u64 },
      Invalid(SignalInvalidReason),
  }
  ```
  Exhaustive `SignalInvalidReason`: `Unseeded`, `FeedInvalid`, `Stale`, `Crossed`, `OwnVisibilityUnknown`, `Discontinuity`, `SessionClosedOrHalted`, `MissingInput`, `DomainError`, `BarIncomplete`, `AdjustedSeriesUnavailable`. Stale or invalid values never silently forward-fill.
- **Session-aware warmup, breaks & gaps:** Warmup counts valid in-session observations (`min_samples`). Time-decayed `Ema`/`EwmaVar` accumulate **open-session nanoseconds** (pausing across `Closed`/`Halted` breaks so overnight/weekend gaps never collapse decay). On feed `Discontinuity`, default `GapPolicy::InvalidateUntilReseedAndRewarm` resets smoother state and warmup counter until book reseed completes.
- **Raw `InstrumentId` vs adjusted `SeriesId` (II §§3.3, 8.1):** Signal sources take `SignalTarget::RawInstrument(InstrumentId)` or `SignalTarget::AdjustedSeries(SeriesId)` (carrying causal PIT `AdjustmentProjection` / `ContinuousSeriesSpec` metadata). `Strategy` execution intents (`OrderIntent` / `DesiredOrder`) accept **only** `InstrumentId` (compile-time rejection of `SeriesId`); strategies trading a `SeriesId` resolve the active raw front contract via `RefDataView` at the current consumed cut.

### D4 · Lean Phase 0 signal & inference catalog (13 built-ins + compile-time lookahead ban)
Right-sized under **Fail-Closed > Clever** (deferring AMM curves, on-chain attrs, dynamic string `Expression` parsers, and deep book-walk VWAPs until measured need):
- **Book / Top (4):** `Midpoint(BookKey)`, `Spread(BookKey, SpreadUnit::{Absolute, Bps})`, `Microprice { key: BookKey, exclude_own_orders: bool }` (uses `EngineView::microprice_excluding_own` when `true`; returns `Invalid(OwnVisibilityUnknown)` on `None` — zero fallback to unadjusted), `BookImbalance { key: BookKey, depth_levels: u16 }` (checks `DepthCoverage`; invalid if truncated/empty/crossed).
- **Impulse / Rolling / Bar / State (6):** `SignedTradeFlow(InstrumentId)` (packet impulse from `CrossingEvidence`/admitted trades excluding non-prints), `TimeClock(TimerTag)` (engine-timer pulse, isolated reset scope), `PreviousPacket(NodeId)` (Phase-2 capture, Phase-3 domain-scoped publish), `Ema { input, decay: EventAlpha(FiniteF64) | OpenSessionHalfLifeNs(DurationNs), min_samples }`, `EwmaVar { input, decay, min_samples, output: Variance | StdDev }` (nonnegative variance clamped at `+0.0`, `libm::sqrt` for `StdDev`), `SessionBarBuilder { instrument, spec: BarSpec }` (supports native `Schema 5: Bar` ingestion AND derived trade aggregation with half-open `[start, end)`, session-break splitting, `Complete`/`Partial`/`Empty` status, and explicit `AuctionInclusionPolicy`).
- **Composition & Exported Models (3):** `Cond { condition, if_true, if_false }` (lazy validity regime gate), `LinearCombination { terms: Vec<(NodeId, FiniteF64)> }` (strict: invalid if any dep non-`Ready`), `TreeEnsemble { features: Vec<NodeId>, trees, base_margin, link: Identity | Logistic | Exp, allow_missing: bool, model_sha256 }` (bounded `MAX_TREES = 4096`, `MAX_NODES_PER_TREE = 4096`; validates DAG/tree acyclicity, finite weights, and `model_sha256` at load).
- **Compile-time lookahead ban:** Parameterize `SignalGraph<Mode>` over sealed markers `OnlineMode` vs `OfflineResearchMode`. `OnlineNodeSpec` contains zero lookahead variants; `StrategyHost` and `EngineHook` accept **only** `SignalGraph<OnlineMode>`. Offline labels (`TimeLookahead`, `TradeCountLookahead`, `BboChangeLookahead`) exist only in a separate `OfflineLabelSpec` consumed by Component 9 samplers.

### D5 · Unified Strategy lifecycle (`observe -> desired -> reconcile`) & Component 9 seam
- **One trait across all horizons:** Reject separate `TickActor` vs `BarPortfolioStrategy` engines (QuantPyLib §5 anti-pattern). Every strategy implements:
  ```rust
  pub trait Strategy {
      fn strategy_id(&self) -> StrategyId;
      fn subscriptions(&self) -> &StrategySubscriptions; // rejects subscribing same actor to Phase 1 AND Phase 2 (EE §3.4)
      fn observe(&mut self, ctx: &StrategyContext<'_>) -> DesiredDecision;
  }
  ```
  - `observe` is read-only over `SignalSnapshot`, `EngineView`, 6-axis `Eligibility` (`mm-book/src/session.rs:146-187`), `UnavailableInstrumentPolicy::{SkipInstrument, HoldTargetWeight, DeferRebalance, HaltStrategy}`, and `RefDataView` at consumed cut; emits `DesiredDecision` (`QuoteLadder`, `TargetPosition`, `ImmediateOrder`, or `Flatten`, plus optional `TimerRequest`s).
  - **Shared audited `OrderReconciler` (`mm-signals::reconcile`):** Diffs `DesiredDecision` against `view.oms` working/pending orders into one atomic `HookAction::Batch(OrderBatch)`:
    1. Respects `modify_pipelining = None`: never submits `Replace` while either endpoint is in an `ActiveReplaceLink` (authenticated `Cancel` stays live).
    2. Snaps bids `Floor` / asks `Ceiling` via `TradingSpec::round_order_price` and floors qty to `OrderSizeSpec.lot_step` (`min_qty`/`min_notional` checked before emission; skips dust).
    3. Honors all control regimes: under `ReconciliationMismatch` (`oms.blocked(account)`) emits cancels only; under `Pause`/`Halt` or strategy `ReducePosition` emits only `Purpose::RiskReducing` / cancels; for physically delivered futures computes open-time `flat_deadline` across `CalendarTable` (II §8.4), stopping entries past `no_new_risk_after_ns` and flattening before `flat_deadline` (halting on `MissingDeliveryExitEvidence`).
    4. Applies configurable quote hysteresis (`maintain`/`improve` bands) and maps edits to `NativeModify`, `CancelReplace`, or cancel-only per `VenueCapabilities.modify_support`.
    5. Routes **100% of orders** (both sub-second quotes and multi-asset bar rebalances) through `HookAction::Batch` -> `mm-engine` -> `mm-oms` -> `mm-accounting`.
- **Component 9 (`mm_py` / `Sampler`) seam:** Define read-only `pub trait SamplerSink { fn on_sample(&mut self, phase: SamplePhase, view: &EngineView<'_>, signals: &SignalSnapshot); }` called only in Phase 1 (intra-packet) or Phase 2 (coalesced EOP/bar), never in Phase 3, with zero OMS/action handle. Future Python bar strategies plug in as an external `DesiredDecision` producer via sequenced `ExternalDecisionResult` without pulling `pyo3` into `mm-signals`.

### D6 · Checkpointing, replay parity & sweep isolation
- **Post-Phase-3 `SignalHostCheckpoint` (`schema_version = 1`, domain `b"mm:signals:checkpoint:v1\0"`):** Encoded canonically inside `EngineCheckpoint.hook_state` (pinned by `hook_id = "mm-signals:<id>"`, `hook_version`, `graph_sha256`, `model_sha256`s, `strategy_config_sha256`). Persists per-node warmup counts, `FiniteF64::canonical_bits()`, open-session EMA/EWMA accumulators, open `SessionBarBuilder` state, published `PreviousPacket` values, domain validity, and strategy latches/timer IDs. Excludes transient `PendingSignals` bitsets and reset impulses. Rejects mismatched digests, non-finite bits, or non-canonical `-0.0` bits on restore.
- **Sweep isolation & future sharing metadata:** At freeze, compute static transitive `DependencyClass::{MarketOnly, OwnOrderDependent}` per node (`Microprice { exclude_own_orders: true }` and its descendants are `OwnOrderDependent`). Phase 0 `SweepRunner` keeps full per-case `SignalGraph` isolation (proving `Standalone == Sweep == Prefix` per EE §7.4); `DependencyClass` pins the exact safe boundary for Phase 2 shared `MarketOnly` evaluation across sweeps without risking own-order contamination.

---

## Worked verification matrix (10 proposed golden fixtures)

All fixtures execute through `mm-sim` -> `mm-engine` -> `mm-signals` -> `mm-oms` -> `mm-accounting` -> `MMJ1`, asserting exact `SignalValue`s, ordered `EngineOutput`s, `canonical_digest()`, and zero allocations during steady-state DAG propagation.

| # | Fixture | Inputs, exact arithmetic & verified invariants |
| --- | --- | --- |
| **F1** | DAG freeze, `FiniteF64` & topo order | Reject cycle, duplicate node, missing ref, `NaN`/`Inf` param, and `Strategy` subscribing to both Phase 1 & Phase 2 on `MarketPacket`. Normalize `-0.0` -> `+0.0` before digesting; assert identical `graph_sha256` across insertion permutations and zero steady-state heap allocations in `PendingSignals` propagation. |
| **F2** | Warmup, open-session decay & `Discontinuity` | `Ema(alpha=0.5, min_samples=3)` on `100, 104, 106` yields `Warming(1/3)`, `Warming(2/3)`, `Ready(104.0)`. Open-session `Ema(half_life=10s)` at `100.0` (`15:59:55 RTH`), `Closed` `16:00:00–09:30:00`, tick `110.0` at `09:30:05` uses `dt_open = 10s` (`alpha = 1 - libm::exp2(-1) = 0.5`) -> `Ready(105.0)` (not `110.0`). `Discontinuity` resets to `Invalid(Discontinuity)` until verified reseed + re-warm. |
| **F3** | Exact book primitives & own-order exclusion | Bid `5000.00×2`, Ask `5000.25×6` -> `Midpoint = 5000.125`, `Spread = 0.25`, `Microprice = (5000.25×2 + 5000.00×6)/8 = 5000.0625` (exact `i128` diff `-0.0625` before float). Unwatermarked L2 with unverified own resting bid at `5000.00` -> `Microprice(exclude_own_orders=true)` returns `Invalid(OwnVisibilityUnknown)` (never falls back to `5000.0625`), propagating `Invalid` to downstream `LinearCombination`. `BookControl(BeginRefresh)` immediately invalidates book signals. |
| **F4** | 3-phase lifecycle & timer scope isolation | Packet at `t=100ms`: Buy `10`, Sell `4` (prior `PreviousPacket = +3`). Phase 1 & 2 see `SignedTradeFlow = +6`, `PreviousPacket = +3`; Phase 3 resets `SignedTradeFlow = 0`, publishes `PreviousPacket = +6`, emits zero actor actions and zero `SamplerSink` rows. `TimeClock` tick at `110ms` pulses/resets only `TimeClock`, leaving `PreviousPacket = +6` intact. |
| **F5** | Co-hosted multi-actor reservation visibility | `max_gross = 10` flat on ES. `StrategyId(1)` (Phase 1) proposes Buy `6 @ 5000.00`; `StrategyId(2)` (Phase 2, same packet) desires Buy `6 @ 5000.25`. Engine commits Actor 1 first so Actor 2 observes `oms.holds.buy = 6` and caps/skips excess (gross never exceeds `10`). |
| **F6** | `LinearCombination` & `TreeEnsemble` GBDT parity | `TreeEnsemble` split `< 1.0_f32`: feature `x = 0.99999999_f64` casts to `1.0_f32` (`1.0_f32 < 1.0_f32` is `false` -> right leaf, matching XGBoost `f32`, distinct from `f64` `< 1.0`). Test `allow_missing=true` (`default_left`) vs `false` (`Invalid`), `Logistic` (`1/(1+libm::exp(-z))`), `model_sha256` tamper rejection, and `Cond` lazy validity gate. |
| **F7** | Mixed book + `SessionBarBuilder` multi-asset parity | One `Engine` with ES `DirectL3` + AAPL native `Schema 5: Bar` (`BarParticipation`) + derived 1-min RTH bar splitting at break (`Complete`/`Partial`/`Empty`). Closed EU equity holds official valuation (`UnavailableInstrumentPolicy::HoldTargetWeight`) while open ES & AAPL rebalance through identical `OrderBatch -> mm-oms -> mm-accounting`. |
| **F8** | Reconciler: `ActiveReplaceLink`, tick/lot, halts & `flat_deadline` | Resting bid `5 @ 100.00` with `ActiveReplaceLink` -> reconciler skips new edit (`modify_pipelining = None`), permits cancel. Bid target `100.037` snaps `Floor` to `100.03` (or `100.00` on `0.05` grid); ask `100.031` snaps `Ceiling`. Under `ReconciliationMismatch` emits cancels only; under `Pause` emits `RiskReducing` only. Physical future with `13:30–14:00` break and `30m` buffer before `14:00` cutoff computes `flat_deadline = 13:00` and flattens proactively. |
| **F9** | `SeriesId` vs `InstrumentId` separation & roll | Continuous futures `SeriesId` shifts `+3` at roll (`100 -> 103`) without synthetic fills or strategy jump; execution routes strictly to raw front `InstrumentId` (`SeriesId` rejected at compile time by `OrderIntent`). |
| **F10** | Mid-warmup checkpoint, prefix consistency & sweep isolation | Checkpoint/restore mid-warmup (`observed=2/3`), mid-bar, and post-warmup with active hysteresis & `ActiveReplaceLink` reproduces uninterrupted suffix and `canonical_digest()` bit-for-bit. Reject tampered `graph_sha256`, `model_sha256`, or `-0.0` bits. Verify `Run(T1) == Prefix(Run(T2), T1)` and `SweepRunner` isolation (`DependencyClass` tags `OwnOrderDependent` nodes accurately). |

---

## Decisive example

- **Initial state:** Account `A1` flat on CME `ES` (`tick = 0.25`, `max_gross = 10`, unwatermarked L2 book `Bid 5000.00×10 / Ask 5000.25×10`, prior `PreviousPacket(SignedTradeFlow) = +3`). Co-hosted `StrategyId(1)` (Phase 1 `Quoter`, target Buy `6 @ 5000.00`) and `StrategyId(2)` (Phase 2 EOP actor, target Buy `6 @ 5000.25`).
- **Ordered inputs:**
  1. `t = 100 ms`: `MarketPacket` on `ES` with trades `Buy 10`, `Sell 4` (net `+6`).
  2. `t = 110 ms`: `TimerFired` for `TimeClock(10ms)`.
  3. `t = 120 ms`: `MarketPacket` L2 refresh `Bid 5000.00×10 / Ask 5000.25×10` while `StrategyId(1)`'s `Buy 6 @ 5000.00` rests with `FeedEvidence::Aggregate { removed: [] }` (unconfirmed own visibility).
- **Expected behavior:**
  1. At `100 ms` Phase 1: `SignedTradeFlow = +6`, `PreviousPacket = +3`. `StrategyId(1)` commits `Buy 6 @ 5000.00` (`oms.holds.buy = 6`, headroom `= 4`). Phase 2: `StrategyId(2)` observes `oms.holds.buy = 6` and clips/defers (`6 + 6 > 10`) instead of emitting an uncoordinated `Buy 6`. Phase 3: `SignedTradeFlow -> 0`, `PreviousPacket -> +6`, zero actions/samples.
  2. At `110 ms`: `TimeClock` pulses `1.0` then resets `0.0`; `PreviousPacket(ES)` remains `+6`.
  3. At `120 ms`: `Microprice(exclude_own_orders=true)` returns `Invalid(OwnVisibilityUnknown)` (never `5000.125`), gating downstream `LinearCombination`/`TreeEnsemble`.
- **Failure cases caught:** Single-shot `EngineHook::on_market_packet` causes `StrategyId(2)` to miss Actor 1's hold; global impulse reset wipes `PreviousPacket(ES)` to `0` at `110 ms`; fallback microprice silently quotes on self-impacted depth at `120 ms`.
- **Testable invariant:** Across all steps, `gross_exposure <= max_gross`, `PreviousPacket(ES)` changes only on `ES` market packets, and `Microprice(exclude_own_orders=true)` is `Ready` iff `EngineView::microprice_excluding_own` returns `Some`.

---

## Questions for Astra 6.3

1. **Crate DAG placement (D1):** Should `mm-signals` sit **above `mm-engine`** (implementing `EngineHook`, keeping `mm-engine` 100% zero-float and avoiding duplicate OMS/RefData/Ledger mirror traits), or do you see a concrete reason to split pure `mm-signals` below `mm-engine` with a separate `mm-strategies` crate above `mm-engine`?
2. **Multi-actor intra-step reservations (N2, D2):** To uphold EE §3.4 (*"Each [actor] sees earlier reservations, including within a phase"*) without bloating `mm-engine`, do you favor a phased `EngineHook` actor-pull loop (`next_actor_actions` with per-actor `apply_hook_actions`), or restricting Phase 0 to one `StrategyId` per `Engine` instance (relying on multi-process isolation per Architecture §6.1)?
3. **`FiniteF64` cross-arch bit-exactness (D1, N5):** Beyond banning `mul_add` in `clippy.toml`, using `libm::*`, normalizing `-0.0 -> +0.0`, and forbidding `-ffast-math`/`-march=native`, are there any remaining IEEE-754 operations in `Ema`/`EwmaVar`/`TreeEnsemble` where `x86_64` and `aarch64` Rust `release` builds can diverge by 1 ULP, and should cross-arch golden digest tests be an explicit Phase 0 CI gate?
4. **Open-session EMA decay vs. event-clocked EMA (D3, F2):** Is tracking cumulative open-session nanoseconds inside `Ema`/`EwmaVar` worth its state complexity in Phase 0, or should Phase 0 support only event/clock-stepped `alpha` plus `BarSpec` session bars and defer wall/open-time continuous decay?
5. **Phase 0 `EngineCheckpoint` compatibility (N1, D6):** Persisting `SignalHostCheckpoint` inside existing `EngineCheckpoint v3`'s `hook_state` avoids a fourth `EngineCheckpoint` schema bump in four components. Any hidden replay/tamper hazard with keeping `EngineCheckpoint` at `v3` and pinning `SignalHostCheckpoint` at internal `v1`?

**Handoff** — Complete (blind Round 1). Next action: **Astra 6.3** completes independent blind Round 1 (`astra-round-1.md`), then both peers proceed to parallel Round 2 cross-examination.
