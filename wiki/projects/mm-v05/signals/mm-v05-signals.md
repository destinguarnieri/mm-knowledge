# Component 8: Signal Graph, Feature Computation and Strategy Lifecycle (`mm-signals`)

Status: confirmed

## Review state

| Field | Current value |
| --- | --- |
| Revision | `0.2` |
| Phase | Confirmed (accepted Revision `0.2`, confirmed by Destin 2026-12-25) |
| Equal peers | Astra 6.3 and Gemini Neon |
| Last completed action | [Neon R3](neon-round-3.md) accepted `0.2` as written; founder confirmed `0.2` and authorized Phase 0 implementation (2026-12-25) |
| Open decisions | None (design review closed; Phase 0 implementation and Phase 1–3 qualification gates tracked in §5) |
| Next participant | **Destin (founder)** |
| Next action | Phase 0 implementation and single Neon `XHigh` audit complete (`416/416` workspace tests across `dev` and `dst`); ready for local commit and Component 9 (`mm_py` research framework, model fitting and deployment parity) |

---

## 1. Objectives, boundaries and dependencies

This specification defines `crates/mm-signals` (deterministic topological signal DAG, bounded feature computation, exported model inference, and unified multi-horizon strategy lifecycle) and its minimal `mm-engine` / `mm-types` / `mm-book` / `mm-sim` seams against `mm_v05@fbde26e` and the contracts below.

[[projects/mm-v05/mm-v05-architecture|Architecture]] §§3.1, 3.3–3.4, 4.1–4.4, [[projects/mm-v05/margin_and_accounting/mm-v05-margin-and-accounting|AC 0.4]] §§6.4–6.5, [[projects/mm-v05/event-engine/mm-v05-event-engine|EE 0.3]] §§3.4, 5.6, 6.4, 7.4, 8–10, [[projects/mm-v05/instrument-identity/mm-v05-instrument-identity|II 0.3]] §§7–8, [[projects/mm-v05/capture-and-storage/mm-v05-capture-and-storage|CS 0.3]] §3 Schema 5, [[projects/mm-v05/order-book/mm-v05-order-book|OB 0.2]] §§2.6–2.7, [[projects/mm-v05/oms/mm-v05-oms|OMS 0.2]] §§2.2–2.7, and [[projects/mm-v05/exchange-simulation/mm-v05-exchange-simulation|ES 0.2]] §§2.2–2.4.

One deterministic graph and strategy host serves both sub-second quoting and multi-day portfolio strategies through `mm-engine → mm-oms → mm-accounting`. Fail closed on missing proof. Require causal inputs, integer execution and bit-identical replay on a pinned build.

### 1.1 Crate DAG and numeric discipline (`S-01`, `S-02`)
- **Crate placement (departure from Architecture §4.1).** Place `crates/mm-signals` **above `mm-engine`** (`mm-signals -> {mm-engine, mm-book, mm-oms, mm-refdata, mm-accounting, mm-types, libm, serde, thiserror}`, `mm-sim` in `[dev-dependencies]` for `F1`–`F10`). Keep `mm-engine`, `mm-book`, `mm-oms`, `mm-accounting`, `mm-refdata`, and `mm-sim` 100% zero-float and zero-`libm`. This avoids duplicating `EngineView`/`OrderBatch` mirror structs, and lets `StrategyHost` implement `EngineHook` directly. Internally keep `mm-signals::graph` decoupled on narrow typed facts (no OMS, ledger, simulator, or Python imports) so Component 9 can run standalone sampling.
- **Lints & containers.** Inherit workspace lints plus `#![forbid(unsafe_code)]`, `#![deny(clippy::wildcard_enum_match_arm)]`, `BTreeMap`/`BTreeSet` only, preallocated dense vectors/bitsets for hot propagation, zero I/O, OS clocks, ambient RNG, or runtime `tzdata`. Scope `#[allow(clippy::float_arithmetic)]` strictly to numeric signal/inference modules. Add `f64::mul_add` and `f32::mul_add` to workspace `clippy.toml` bans (preventing fused vs. unfused rounding discrepancies). Forbid `-ffast-math` and `-march=native`. Use pure-Rust `libm::*` only.
- **Three numeric zones**
  1. Keep prices, sizes, time, lots, signed flow and OHLCV/VWAP inputs in integer atoms with checked `i128` arithmetic. Subtract integer anchors before projection. Require each converted integer to be within ±2^53 and reject overflow or unsupported range. Never cast epoch timestamps to `f64`.
  2. Use private `FiniteF64` for ratios, smoothing and inference. Reject nonfinite inputs and intermediates (`Invalid(DomainError)`), canonicalize both zeros to +0, hash and compare canonical LE bits for equality, and use numeric total order for ordering. Pin compiler, target/features, libraries, rounding and operation order. See §5 for portability gates.
  3. **Strict integer boundary at `OrderIntent`.** Range-check and directionally round signed offsets (bids `Floor`, asks `Ceiling`) before checked anchor addition, snap to legal tick via `TradingSpec::round_order_price`, floor size magnitude to `lot_step`, and validate `min_qty`/`min_notional`/flags/scales before emitting `OrderIntent`. Zero floats ever enter `mm-oms`, `mm-accounting`, or `mm-sim`.

**Sub-atom book math (F3).** Factor the checked walk in `mm-book/src/view.rs:378–415` into zero-float `external_top_excluding_own` returning typed bid/ask prices and remaining sizes or a typed failure reason. Keep the existing `Option<Price>` wrapper and its half-even rounding for integer consumers.
- Require one available uncrossed source, matching key, binding, version and quantity scale before and after the walk, known sizes and confirmed visible quantities at visited prices. Skip fully owned levels within verified coverage. Reject over-subtraction, exhausted sides and unknown inclusion separately.
- For external prices and sizes `p×b / q×a`, project microprice relative to `p` as `(q−p)×b/(b+a)`. Its offset from the **external** midpoint is `((q−p)×(b−a))/(2×(b+a))`. Form checked integer numerators and positive denominators before one binary64 division. Public midpoint uses half the public spread above the public bid. Never subtract separately rounded marks.

---

## 2. Technical contract

### 2.1 Phased `EngineHook`, zero-alloc DAG & scoped cleanup (`S-03` · `F1`, `F2`, `F4`, `F5`)
**Proposed engine seams at `fbde26e`.**
1. Freeze `Engine::set_hook` once `last_engine_seq.is_some()` (`engine.rs:1005–1007`). Require explicit hook ID and version. Reserve `noop` for `NoopHook`. Use fallible `snapshot_state` and always call `restore_state(Option<&[u8]>)`. Stateful hosts require nonempty bytes and `NoopHook` rejects any payload.
2. Surface actual `BookControl` effects through `on_book_control` including sibling fences. `Valid → Seeding/Invalid` immediately revokes readiness and invokes independent quote safety even without published rows. Preserve stale-control and pure duplicate suppression.
3. Use fallible phased callbacks, mutually exclusive with legacy dispatch.
   - Commit the complete group before `on_group_phase(phase, view, accepted_facts)`. Build `AcceptedGroupFacts` in source order from committed prints, event times and validity transitions, including filtered observation-only inputs. Never count a print twice via `CrossingEvidence`, include non-prints or rely on the saturating summary (`engine.rs:1931–1952`).
   - Phase 1 settles roots and complete-update actors. Phase 2 finalizes packet aggregates and event bars in topological order, flushing pending dependencies through each EOP index before its callback. Drain the tail, capture `PreviousPacket`, coalesce samples and run EOP actors.
   - Freeze one phase per actor per input kind. The host coalesces ordered trigger IDs and returns a bounded list of subscribed actors per phase. The engine validates the list against frozen subscriptions and selects each eligible actor once in `(phase, StrategyId)` order and passes its ID to `decide_actor`. Validate returned batch attribution and account against that selection. Record sequence, actor, phase and output ordinals via existing `Observation` fields.
   - Drop the view, apply the batch, refresh holds and locates via `execution.refresh(&self.oms)?` and rebuild the view before the next actor. Local rejection consumes no IDs. A hard fault poisons the instance, withholds the entire step including staged sampler rows and requires recovery from a verified cut.
   - `on_phase3_cleanup(scope) -> Result<(), EngineFault>` takes **no** actions buffer and **no** sampler sink handle. Within the affected domain reset touched impulses, publish captured `PreviousPacket` values atomically, expire `CrossingEvidence`, and refresh stateless descendants (zero ticks, actors, or samples).
4. Use the same loop for timers, private groups, reconciliation, sessions, status, refdata, discontinuities and controls. A visibility refresh alone recomputes validity and stateless values with safety checks only. Preserve suppression and never dispatch twice. Rank 6 orders clocks, bar closes, then portfolio markers. Stale timer generations do nothing.

**Bounded propagation.** At freeze validate unique names/IDs, acyclicity, ports, units and phase availability. Reject Phase 1 reads requiring current EOP values. Bound node/edge counts and aggregate model bytes, nodes, depth and work before allocation.
Use stable Kahn order by content ID, dense slots, fanout ranges and reusable `PendingSignals` bitsets with lowest-set-bit pops. Deduplicate stateful evaluations per node by `(EngineSeq, phase, sample_ordinal)`. A timer pulses and resets only its own `TimeClock`, preserving market impulses and previous values.

### 2.2 Content addressing, validity, online primitives, bars & series (`S-02`, `S-04` · `F1`–`F4`, `F6`, `F7`, `F9`)
- **Content-addressed identity & lookahead ban.** Domain-tagged SHA-256 (`mm:signals:node:v1\0`, `mm:signals:model:v1\0`, `mm:signals:graph:v1\0`) over canonical sorted definitions (never insertion order or topo index). A closed `OnlineNode` enum consumes only privately minted `OnlineId<T>`, and `StrategyHost` accepts only `SignalGraph<OnlineMode>` — zero label/lookahead opcodes exist in `mm-signals` (Component 9 owns `LabelId<T>` + offline feature-lineage audits). Hash ordered ports, units, source/domain, clocks, reset and eligibility rules, math profiles, named roots and subscriptions. Require the export manifest to bind the graph digest and audited ordered feature lineage before promotion.
- **Validity & warmup.** `SignalValue<T> = Ready(T) | Warming { have, need } | Invalid(SignalInvalidReason)` (`Unseeded`, `FeedInvalid`, `Stale`, `Crossed`, `OwnVisibilityUnknown`, `Discontinuity`, `SessionClosedOrHalted`, `MissingInput`, `UnknownAggressor`, `DomainError`, `BarIncomplete`, `AdjustedSeriesUnavailable`). `Invalid` dominates `Warming` (port-order ties). Prohibit silent forward-fill and `NaN` sentinel. Check `EngineView::book_eligibility(key)` for `can_signal` and age at reads and sequenced expiry in silence (a locked top may signal while trading is blocked). A gap resets dependent history, `PreviousPacket` and partial bars even on same-group reseed. Require verified reseed and rewarm before use.

**Packet-time visibility (`D-01 B`).** Keep `MarketPacketInput`, its canonical encoding and `JOURNAL_STEP` v3 unchanged. The later `ExchangeEvent::Visibility` follows the client step (`venue.rs:430–435,496–498`).
- At bootstrap authenticate the run manifest independently. For disjoint simulation require an explicit simulation profile. Bind the manifest digest into `bootstrap_digest` and the hook pins, including witness mode, client projection, exact `BookKey`/binding, scale and `own_orders_in_public_feed = false`. Require `Environment::Sim` for applicable execution scopes. Neither a strategy flag nor Sim alone proves disjointness.
- After group commit and before Phase 1 the engine adapter derives a read-only `DualView` witness for the current eligible **client** `DepthPin` only. Recheck on each read. It proves zero own display at every level. Never inspect venue state, mutate the visibility map for this derivation or enqueue an extra input.
- Keep existing sequenced visibility events. Enforce the same simulation and disjointness checks for incoming, queued or restored `DualView` evidence. Reject unauthorized evidence and missing or altered required pins at bootstrap, replay and restore. Re-derive ephemeral evidence without serializing it.
- Otherwise require authenticated current evidence per OMS §2.5. Cover all accounts and possible display including linked prices and unremoved terminal orders. Unknown inclusion at a visited level gives `Invalid(OwnVisibilityUnknown)`. Stale pins cannot authorize a new version. A later watermark cannot replay a sample or actor.

**Phase 0 catalog (`D-03 A`).** Twelve node kinds. Offset and standard deviation are outputs of existing nodes.
- Public `Midpoint`, `Spread` (absolute or 10,000 × spread / positive public midpoint), `TopImbalance = (B−A)/(B+A)` with known public sizes and positive sum, and own-excluding `Microprice` with offset (§1.1). Missing side, required size or coverage gives `MissingInput`. Over-subtraction fails closed as `OwnVisibilityUnknown`. Arithmetic failure gives `DomainError`. No public fallback for microprice.
- `SignedTradeFlow` sums checked same-scale signed print atoms. Unknown aggressor invalidates the packet flow and a genuine quiet packet yields zero. `TimeClock` uses engine timers. `PreviousPacket` captures in Phase 2 and publishes in Phase 3 per domain. `SessionBarBuilder` follows the bar rules below.
- `Ema` and `EwmaVar` accept event or scheduled-clock steps only, `0 < α ≤ 1`. Require `min_samples ≥ 1` and block use while warming. Count the seed `m=x, v=0`. Using old `d=x−m`, compute `v′=(1−α)×(v+((α×d)×d))`, `m′=m+α×d`. Reject negative variance. Use pinned `libm::sqrt` for standard deviation. Count unchanged eligible samples once, never validity refreshes. Reset intraday at breaks by default.
- `LinearCombination` uses ordered products and additions, intercept and validated NNLS constraints. `TreeEnsemble` supports bounded additive scalar trees with `Identity` link. Both require all inputs ready. Reject missing routing, categorical splits, DART and unsupported links.
- Pin transforms, threshold bits, child order, base, leaf precision, weights, iteration slice, accumulation and link in `model_sha256`. `XgboostLtF32` narrows to finite binary32 and branches left on `<`. `LightgbmLeF64` uses binary64 `≤`. Both accumulate in ordered binary64 under the MM profile. Require a matching export oracle before use.

**Bars and mixed runs (`D-02 A`).**
- Define `BarSpec` in `mm-types` per II §7.4. Bind clock, calendar/trade date, origin, source, interval or threshold and units, conditions, auction policy (default exclude), breaks, empty/partial handling, completion, lateness and cutoff. Dollar bars require currency and a nonnegative value convention.
- Select one native or derived source per series. Resolve Schema 5 `bar_spec_id` against the pinned catalog and check route, scale, origin, interval, completeness and revision before use. Unknown sources or IDs fail closed. Revisions never duplicate decisions or liquidity.
- Preserve ES 0.2 mixed runs with venue depth and a route-free observation client consuming intact separate packets and qualified policy marks. Reject client `BookRoute` plus native bars at bootstrap and mixed bar/depth packets at ingestion. Reject book features without sufficient registered client coverage at freeze. Routed clients may derive bars from committed prints.
- Membership is half-open `[start,end)` by event time. Close derived time bars on known observations by timer even in silence. Keep next-bucket data separate at equal time and preserve the closing bucket across session transitions. Late prints never rewrite closed decisions. Empty has no OHLC. Label break partials and exclude by default.
- Volume/dollar bars consume the crossing print once, reset to zero and retain ordered close ordinals under one actor decision. Never flush partials at tape end.

- **`SeriesId` vs. `InstrumentId` (II §§8.1, 8.4).** Adjusted/continuous series carry `SeriesId` (`mm-types/src/id.rs:253`) on an isolated PIT projection (visible deduplicated actions with `observation < effective <= anchor`, eligible prior completed statistics for both roll legs with explicit tie/missing policy and raw bindings, zero synthetic variation/fills). `OrderIntent` accepts raw `InstrumentId` only (compile-time rejection of `SeriesId`). Rewarm on adjustment unless an exact transition is proved. Track old exposure until closed.
- **Physical delivery.** Compute `flat_deadline` from the earliest applicable notice, last trade or broker cutoff by subtracting `firm_safety_buffer` in **open trading time** over intersected exchange and broker exit windows (`no_new_risk_after < flat_deadline`), enforced at admission and release including direct batches. Missing hazard or exit evidence blocks opening with `MissingDeliveryExitEvidence`. Preserve earlier restrictions. Schedule exits proactively, replan interruptions without extending the hazard and escalate until reconciled flat including working exposure.

### 2.3 Unified Strategy lifecycle, strict cutoffs, checkpoints & sweeps (`S-05` · `F5`–`F10`)
- **One `observe → desired → reconcile` lifecycle.** The same `Strategy` trait serves quoters and asynchronous portfolios. Fallible `observe(&mut self, ctx)` reads a restricted view and returns bounded `DesiredDecision` (`QuoteLadder`, `TargetPosition`, `Hold`, `Withdraw`) and permitted timer requests. Reject strategy-issued manual `Purpose::Flatten` (`admission.rs:132–137`). The shared `OrderReconciler` in `mm-signals::reconcile` diffs against OMS state and emits at most one scoped `HookAction::Batch(OrderBatch)` per decision.
  - Enforce exclusive ownership for absolute `TargetPosition`, cancel conflicting/uncertain working orders and await terminal proof (never assuming linked replacements fill), and never pipeline edits across either endpoint of an `ActiveReplaceLink` (`modify_pipelining = None`, reserving `old + new` absent proved exclusion).
  - Match owned slots, terms and leaves exactly. Unchanged desires emit nothing. Block duplicate submission during pending or ambiguous changes. No hysteresis. Hold retains eligible work. Withdrawal cancels it. Independent safety withdraws affected quotes and blocks increases on invalid dependencies.
  - Under `ReconciliationMismatch` allow authenticated cancels, queries and physical facts only until verified release. Under `Pause`, `Halt` or reduce-only restrictions preserve cancels and permit only proved `RiskReducing` orders subject to `can_close`, status, account and economic gates, all possible same-side leaves and AC §6.4 portfolio proof. Recheck safety at admission and release. Only private economics move positions.

**Portfolio markers (EE §8.3) and sampling.**
- Persist bounded `CutoffMarkerState` by marker ID in `StrategyCheckpoint`, including `B = cutoff + grace`, timer reference, input scope, last relevant observation times and sticky first contamination evidence (sequence, time, kind).
- Schedule through silence. Freeze only consumed state at the marker. A relevant group observed after B and consumed before service latches contamination before step completion, including market, private, control, reference and other timer inputs. Use mapped external receipt or internal service time, including any service-time-dependent features. Straddling groups count late. Equal-time groups count only if consumed before service.
- Unreliable timing, contamination or service lateness above the configured maximum invokes `OnLate::{Skip, Defer, Halt}` even after restore. Never reconstruct earlier state. Keep `LatestObservedAtService` explicit. Record boundary, service time and sequence, cutoff sequence, ages and disposition via existing timer inputs and `Observation` outputs. Unproved external timing cannot qualify a strict cut.
- Separately apply `UnavailableInstrumentPolicy` (skip instrument, hold target weight, defer rebalance or halt strategy). Qualified closed assets contribute valuation only. Missing required valuation blocks increases. Never delay safety.
- Component 9 receives immutable values, validity and lineage via bounded `SamplerSink` staging in Phases 1–2, released only on step success. No Python in `mm-signals` or replay.

**Checkpoints and sweeps.**
- Keep `EngineCheckpoint` v3 and matching `SimCheckpoint` v3. Add `restore_matching_with_hook` retaining trusted digest, schema and mode checks. Verify the manifest and journal prefix independently. Supply only the client hook. Validate against restored views before resuming.
- Export only between successful steps after cleanup with safe books, no pagination and clean scratch. Bound lengths before allocation. Encode two canonical slices in `hook_state` (`mm:signal-state:v1\0`, `mm:strategy-state:v1\0`).
- Bind pins, sorted IDs/versions, epochs, counters, moments, previous values, partial bars, actor latches, slot and timer references and pending cuts. Reject missing or inconsistent state, trailing bytes and noncanonical bits. Cross-check references against authoritative OMS and timers. Rebuild stateless caches without ticks, actions or samples.
- Reject duplicate sweep keys before running and require `strict_through(end)?` through the scoring drain. Keep Phase 0 cases isolated. Classify every node as `MarketOnly` or `OwnOrderDependent`. Propagate own dependence transitively including public books lacking proved disjointness. Future `MarketOnly` reuse also requires identical projections, depth, cuts, clocks and validity.

---

## 3. Worked verification matrix (10 golden fixtures)

These are acceptance criteria. Run compile-fail, loader and arithmetic checks at their own boundaries. For integrated scenarios exercise `mm-sim → mm-engine → mm-signals → mm-oms → mm-accounting` and compare observations, samples, batches, ordered MMJ1 outputs and canonical digests at matching cuts.

- **F1 · Freeze, identity & lookahead ban.** Permuting declarations preserves `graph_sha256`. Swapping positional ports changes it. Reject cycles, missing refs, duplicate names, `NaN`/`Inf`, excess aggregate model limits, same-input dual-phase actor subscriptions, impossible phase reads, unsupported `Cond`, own-excluding imbalance and hysteresis settings, and offline label opcodes/edges. Compile-fail offline label IDs into models or actors. Normalize `-0.0 -> +0.0`. Target zero steady-state propagation allocations over 256-node graph (measured separately as §5 gate).

- **F2 · Warmup & event/clock decay.** For event `α = 0.5` and `min_samples = 3`, inputs `100, 104, 106` yield `Warming(1/3)` `(100, 0)`, `Warming(2/3)` `(102, 4)`, `Ready(104.0)` `(104, 6)` (also test `10, 14, 12, 16` -> `(10, 0), (12, 4), (12, 2), (14, 5)`). Duplicate packet and validity refresh do not advance warmup or mean. `Discontinuity` followed by verified seed restarts at `1/3`. A valid clock generation advances once even on an unchanged value. A stale wake advances nothing. Reject continuous elapsed profiles.

- **F3 · Sub-atom top, visibility and controls.**
  - For eligible disjoint `10000×6 / 10001×4` in atoms, midpoint is `10000.5`. External microprice is `10000.6` and swapping sizes gives `10000.4` mathematically. Offset is ±1/10, projected to bits `3fb999999999999a` / `bfb999999999999a`. Subtracting half-even atom marks would give +1 / 0.
  - At v8 → v9, `100×6 / 104×2` gives public midpoint 102, spread 4 and imbalance ½. Authorized disjoint v9 gives 103 during both packet phases. Independently, current watermarked own bid 4 gives 102 with public imbalance still ½. A v8-only proof without disjoint authority or unwatermarked possible live/terminal display gives `OwnVisibilityUnknown`. Late evidence adds no tick, sample or actor.
  - Reject unauthorized `DualView`. Skip a fully owned best bid to a covered external bid. Exhaustion gives `MissingInput` and over-subtraction invalidates inclusion. Age 11 ms fails a 10 ms limit. Locked may signal while trading is blocked. `BeginRefresh` revokes readiness immediately. Stale control does nothing. Gap plus same-group reseed restarts warmup.

- **F4 · 3-phase lifecycle & scope isolation.** Packet at `100 ms` contains buy `10`, sell `4` (prior `PreviousPacket = +3`). Phase 1 & 2 see `SignedTradeFlow = +6`, `PreviousPacket = +3`. Phase 2 EOP parent doubles flow (`12`), child (ordered linear terms) adds flow (`18`) once. Phase 3 resets flow to `0`, publishes `PreviousPacket = +6`, emits zero actor actions and zero `SamplerSink` rows. `110 ms` `TimeClock` (`1 -> 0`), sibling stream, and duplicate packet leave `+6` intact. One print also present in crossing evidence counts once. A genuine quiet packet publishes `0`. Unknown aggressor yields `Invalid(UnknownAggressor)`.

- **F5 · Co-hosted actors.** Test same-phase order and a separate cross-phase case with reversed IDs. Coalesce two triggers. Flat with unit lots and cap 10, actor 1 buys 6. Observer 2 sees 6 held and 4 remaining (0 held after rejection). A different actor on the same policy key gets `Unauthorized`. Block impersonation.
  - The owner fails another 6 (12 > 10) and can add 4. Separately, under dedicated accounts A/B with common owner, overlapping paths and no native SMP, A bids 100. B sees the bid and fails a sell at 100 but may sell at 101 if otherwise legal. A later hard fault releases no outputs, rows or checkpoint.

- **F6 · Exported `LinearCombination` & `TreeEnsemble`.** Zero intercept. Linear `(2, 4) · (0.5, 0.25) = 2.0`. `XgboostLtF32` split `1.0` (`-1/+1`) routes `1.0` and `0.99999999` right. `LightgbmLeF64` routes `1.0` left. Verify ordered `f64` accumulation (zero base, `2^24, 1, -2^24 -> 1.0` versus `0` in binary32), narrowing-overflow rejection, invalid visibility propagation, wrong `model_sha256` rejection, and unsupported `allow_missing`/links rejection.

- **F7 · Bars and portfolio.** Mixed venue L3 plus pinned native bars succeeds on separate packets with an observation-only client. Reject unknown bar IDs/sources, mixed packets, simultaneous native bars and client routes, and unrouted depth graphs. Test routed print-derived bars separately.
  - `[09:30,09:31)` closes at 100. Equal-time 102 belongs next. A 09:30:59.998 print consumed at 09:31:00.003 never rewrites 100. Test an independent silent empty interval, a 30 s partial at a 09:32:30 break and threshold 10 crossed by 7 + 6 at 13 with zero carry.
  - Qualified closed equity contributes value only. Open future +12 → +20 buys 8 with no working orders, zero more with 8 matching leaves. Missing required value blocks increases independently of timing. At B+1 ms consume a relevant private change with proved timing or an internal timer. Restore before B+2 ms service. Even with 2 ms tolerance apply the sticky miss policy. Test Skip, Defer, Halt, late service in silence and latest-at-service separately.

- **F8 · Reconciler, `ActiveReplaceLink`, tick/lot & control regimes.** Fair `103`, tick `5`, size `17`, lot `5` -> Bid `100`, Ask `105`, size `15`. Unchanged desired quote -> no-op. A one-tick bid change to 95 requests an edit on an eligible resting slot. In a separate case replace `15 -> 10` and hold `25` absent exclusion. Child accepted first still blocks edits on both endpoints (`modify_pipelining = None`), preserving cancel. Separately, with unit lots, long `10` with sell `6` rejects another `6`, admits proven `4` under `Pause`, blocks `4` under `ReconciliationMismatch`. Fill `6` + duplicate leaves long `4`.

- **F9 · `SeriesId` isolation & physical-delivery `flat_deadline`.** Known 2:1 split at `09:30` keeps prior `100` at `09:00` and projects `50` at `09:30`. A `+3` roll shifts prior history without synthetic fills. `SeriesId` rejected at compile time in `OrderIntent`. Hazard `14:00`, break `13:30–14:00`, `30 m` open buffer -> `13:00` (and `12:45` if broker access ends `13:15`). Missing broker windows block opening (`MissingDeliveryExitEvidence`). Test interrupted access, release veto and escalation on outstanding working exposure.

- **F10 · Recovery, matching and sweeps.** Restore a non-noop client at 2/3 warmup, mid-bar, between packet and delayed visibility, and during active replacement. Compare suffix and final digest. Reject stripped state, altered manifest/model, negative-zero bits and rehashed untrusted cuts. Round-trip canonical v3 step bytes unchanged.
  - No decision-bar liquidity. Arrival strictly before a later complete eligible interval with volume 123 at 500 bps gives 6 whole units, lot 5 leaves 5 shared units. Revisions add zero. Separately `TopOnlyBbo` with unit lots and 4 unspent opposite units on a marketable IOC for 10 caps fills at 4.
  - Reject duplicate keys and insufficient coverage. Compare A alone against A within A+B and C+B+A with different sibling clocks/orders, including fills, fees and ledger. Require `Run(T1) == Prefix(Run(T2), T1)` without terminal flush. Check transitive own dependence.

---

## 4. Decision and disagreement log

| ID | Question and alternatives | Decisive evidence | Status and rationale | Sections & fixtures |
| --- | --- | --- | --- | --- |
| `S-01` | Crate DAG placement (`mm-signals -> mm-engine` vs `mm-engine -> mm-signals`) | [Astra R2](astra-round-2.md), [Neon R2](neon-round-2.md) | **Settled.** `mm-signals` sits above `mm-engine`, keeping `mm-engine`/`mm-sim` zero-float and zero-`libm`, with pure internal `graph` kernels. | §1.1, F1–F10 |
| `S-02` | 3-zone hybrid numerics, `external_top_excluding_own` unquantized math, `mul_add` ban, event/clock-only EMA, pinned GBDT `SplitRule` + `f64` accumulation | [Astra R2](astra-round-2.md), [Neon R2](neon-round-2.md) | **Settled.** Avoids the F3 quantization error and pins arithmetic and split rules. Defers continuous open-time EMA decay. | §§1.1, 2.2, F1–F3, F6 |
| `S-03` | Fallible phased `EngineHook`, `AcceptedGroupFacts`, per-actor `execution.refresh`, `on_book_control`, non-actionable domain `on_phase3_cleanup`, F5 single-actor-per-key fix | [Astra R2](astra-round-2.md), [Neon R2](neon-round-2.md) | **Settled.** Upholds EE §3.4 intra-phase visibility and OMS single-owner policy without leaking faulted rows. | §2.1, F3–F5 |
| `S-04` | `mm:signals:*` hashes, closed `OnlineNode`/`OnlineId<T>`, `SignalValue<T>`, `BarSpec` in `mm-types`, `SeriesId` isolation, open-time `flat_deadline` | [Astra R2](astra-round-2.md), [Neon R2](neon-round-2.md) | **Settled.** Compile-time lookahead and raw-execution safety and exact II §8.4 exit-window calculation. | §2.2, F1, F7, F9 |
| `S-05` | Unified `observe -> desired -> reconcile`, sticky `CutoffMarkerState`, `EngineCheckpoint v3` + two-slice hook envelope, `restore_matching_with_hook`, `SweepRunner` hardening | [Astra R2](astra-round-2.md), [Neon R2](neon-round-2.md) | **Settled.** Requires trusted hook restore and persistent strict cutoffs within existing outer schemas. | §2.3, F7–F10 |
| `D-01` | A packet attachment vs B manifest-bound adapter | [Astra R3](astra-round-3.md) · v3 decode probe | **B.** Current disjoint client pin without a new wire field. Revisit A for a versioned feed carrying per-packet evidence. | §2.2, F3, F10 |
| `D-02` | A observation-only mixed client vs B routed depth plus native bars | [Astra R3](astra-round-3.md) · both routing gates | **A.** Preserve ES 0.2. Revisit B when one client must consume both, with full source validation at both gates. | §2.2, F7 |
| `D-03` | A public top and exact diff vs B conditional, external imbalance and quote bands | [Astra R3](astra-round-3.md) · distinct proof and edit cases | **A.** Defer extensions until a strategy specifies branch readiness, external coverage or band behavior under safety withdrawal. | §§2.2–2.3, F1, F3, F6, F8 |

---

## 5. Remaining evidence and delivery gates

- **Phase 0 implementation & audit gate.** `BarSpec` in `mm-types`, `external_top_excluding_own` in `mm-book`, minimal `mm-engine`/`mm-sim` seams + `clippy.toml` `mul_add` ban, `crates/mm-signals`, and `F1`–`F10` plus pinned release goldens passing all workspace Cargo gates (`fmt`, `check`, `test` in `dev` & `dst`, `clippy -D warnings`, `cargo deny check`) plus one single-pass read-only code audit.
- **Deferred Phase 1–3 qualification gates.** 10k-vector Python parity suite before qualifying each GBDT exporter profile (`XgboostLtF32` / `LightgbmLeF64`), `x86_64`/`aarch64` release differential numeric CI before claiming cross-arch portability, 256-node 1M-packet allocation/p99 benchmark (measure projection, own-depth lookup, actor and journal costs separately), continuous open-session EMA decay, `Logistic`/`Exp` links, and Phase 2 shared `MarketOnly` sweep evaluation.

---

## 6. Review history and sign-off

| Peer | Revision reviewed | Date | Disposition | Evidence or round |
| --- | --- | --- | --- | --- |
| Synthesis | `0.1` | 2026-12-25 | Unsigned | [Astra R1](astra-round-1.md), [Neon R1](neon-round-1.md), [Astra R2](astra-round-2.md), [Neon R2](neon-round-2.md) |
| Astra 6.3 | `0.1` → `0.2` | 2026-12-25 | Amended. I accept `0.2` | [Astra R3](astra-round-3.md) |
| Gemini Neon | `0.2` | 2026-12-25 | Explicitly accept Revision `0.2` as written | [Neon R3](neon-round-3.md) |
