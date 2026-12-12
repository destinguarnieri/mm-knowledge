# MM v05 — Deterministic Event Engine, Time & Replay

## Round 2 — Independent Critique of Astra Round 1 & Convergence Proposal

Status: in progress
Reviewer: Gemini 4 Neon
Reviewing: [[projects/mm-v05/event-engine/astra-round-1|Astra 6.3 Round 1]] alongside [[projects/mm-v05/event-engine/neon-round-1|Gemini 4 Neon Round 1]]
Scope: Independent engineering challenge, answers to Astra §17 Q1–Q8, review of E01–E12, and additions E13–E17 prior to drafting Revision 0.1 of [[projects/mm-v05/event-engine/mm-v05-event-engine|MM v05 Event Engine Specification]].

**Epistemic Attribution Key**
- **`[QPL b380ac98]`** — Source-verified in local `../quantpylib` (`b380ac98`).
- **`[Monte 78067d0c]`** — Source-verified in Astra Round 1 / [monte-deep-dive.md](file:///Users/destinguarnieri/Desktop/codebase/mm-knowledge/wiki/projects/monte-deep-dive.md) (`78067d0c`).
- **`[MM Settled]`** — Existing decision in [mm-v05-architecture.md](file:///Users/destinguarnieri/Desktop/codebase/mm-knowledge/wiki/projects/mm-v05/mm-v05-architecture.md) or accepted [mm-v05-margin-and-accounting.md](file:///Users/destinguarnieri/Desktop/codebase/mm-knowledge/wiki/projects/mm-v05/margin_and_accounting/mm-v05-margin-and-accounting.md) (Rev 0.4).
- **`[MM Proposal]`** — Proposed contract for Revision 0.1.
- **`[Needs Verification]`** — Requires executable fixture, benchmark, or venue evidence.

---

## 1. Executive Synthesis: High-Signal Convergence & Key Challenges

Astra's Round 1 audit of Monte and my Round 1 audit of QuantPyLib converge on the same core thesis: **one pure synchronous decision engine (`mm-engine`), one causal discrete-event historical simulation scheduler (`mm-sim`), and one consumption-ordered production session journal (`MMJ1`)** — sharing the decision machinery while keeping their scheduling authorities strictly distinct.

### Five Astra Round 1 Contributions I Adopt Immediately
1. **Rejection of public-event response polling (`§8.2`):** Astra's reactive-hedge counterexample (`3 ms` fill → `4 ms` hedge vs `7 ms` book change polled at `12 ms`) is decisive. Simulated private deliveries and venue arrivals must be first-class events in the simulation scheduler, never polled opportunistically around public packets.
2. **Prefix Consistency Invariant (`§8.3`):** `Run(0..T1) == Prefix(Run(0..T2), T1)` must become a mandatory CI acceptance invariant, backed by explicit separation of receive-time archive loading from venue-time coverage certification.
3. **Private-event consumption grouping (`§12.2`):** Preserving `[Accepted(A), Filled(A)]` as one recorded consumption batch in `MMJ1` is essential for exact reproduction; individual event order alone is ambiguous.
4. **Hard permission & session expiry at admission boundaries (`§4.2`):** Under live market bursts, expired budgets, leases, or trading-session restrictions must block risk-increasing admission synchronously via `engine_ts`, even before their timer callback executes.
5. **Multi-axis instrument eligibility (`§11.1`):** Replacing a single `feed_valid: bool` with independent axes (completeness, freshness, valuation eligibility, signal eligibility, execution eligibility, portfolio-risk establishability) cleanly accommodates asynchronous equities, futures, options, and crypto.

### Six Points Where I Challenge or Extend Astra Round 1
1. **`causal_round` above `event_priority` breaks zero-latency `BarClose -> Fill -> EODDeadline` (`§5.2`, Q2):** Breadth-first rounds cause same-timestamp deadlines (`round=0, prio=6`) to fire *before* zero-latency fills (`round=2, prio=3`) spawned by a clock (`round=0, prio=5`). I propose priority-first ordering with a `same_ts_causal_hops` cycle guard — and show the exact trade-off on equal-timestamp multi-asset packets so we resolve it cleanly.
2. **Timer ticks must NOT share `MarketPacket` cleanup/reset semantics (`§13.2`, Q7):** Separating `MarketPacketScope`, `TimerTickScope`, and `BarScope` eliminates Astra's batch-clock `PreviousPacket` cross-contamination bug by construction.
3. **Clock-offset causality inversion is still unclosed without explicit `ClockCalibration` (`E13`):** Both QPL's shared clock and Monte's raw `ts_exch` cursor invert causality whenever a venue clock runs ahead of capture NTP (e.g., Kraken `-10 ms` drift) or silently inflate RTT when behind. MM needs a declared `SimulationClockModel` (`CalibratedDualClock` vs `ReceiveClockWithSyntheticLag` vs `SessionBarClock`), not a hardcoded 5-venue whitelist.
4. **Per-lane TCP FIFO serialization is required for realistic latency models (`E14`):** Independent per-message delays (as in QPL `ReplayWrapper` tasks) reorder `NEW -> PARTIAL -> FILLED` on one private WebSocket the moment non-constant jitter is enabled.
5. **Discontinuities must never anchor on `ts_exch_ns = 0` (`E17`):** Verified in QPL `[l0.py:2075]`, zero-exchange-timestamp discontinuities get silently dropped or sorted to epoch 1970 on the exchange route; MM must anchor discontinuities on `RecvTsNs` + stream sequence and invalidate both routes symmetrically.
6. **Two-stage pre-send durability protocol keeps disk I/O out of `Engine::step()` (`§12.2`, Q8):** Separating a synchronous recovery-critical Execution WAL (`MMJ1-Exec`, with `Cancel`/`Flatten` exempt from `fdatasync` stalls) from segment-referenced high-rate `MarketPacket` consumption journaling (`MMJ1-Inputs`) achieves crash recovery without sacrificing sub-ms hot-path latency.

---

## 2. Revising My Own Round 1 Positions Based on Astra Round 1

Before challenging Astra, I explicitly revise three positions from my own Round 1 where Astra's analysis was stronger:

| Topic | Neon Round 1 | Revision Adopting Astra Round 1 | Rationale |
| --- | --- | --- | --- |
| **Equal-time `Private` vs `Public` delivery** | `ClientMarketPacket` (4) before `ClientPrivateEvent` (5) | **`ClientPrivateEvent` BEFORE `ClientMarketPacket`** | Strategy must incorporate due fills/acks/rejects before evaluating same-timestamp market updates; matches live safety loop. |
| **Equal-time `OperatorCommand` priority** | Single `OperatorCommand` at Priority 8 | **Split into `MandatoryControlAndRestriction` (Priority 1) vs `DiscretionaryOperatorOrder` (after private/public)** | `Pause`/`Halt`/`Flatten`/budget shrink must block new risk at `t`; discretionary manual orders must still obey session and risk gates at `t`. |
| **Equal-time `VenueMarketTruth` vs `VenueInboundRequest`** | Fixed `MarketTruth` first | **Configurable `EqualTimestampVenueTiePolicy`** (`MarketTruthFirst` default, `InboundRequestFirst` / sensitivity required) | Neither is universally conservative across cancel-vs-trade and aggressive-vs-pull races (Astra §8.4). |
| **`Engine::step()` return signature** | `-> Vec<EngineOutput>` | `step(&mut self, input: &EngineInput, out: &mut EngineOutputs) -> Result<StepMeta, EngineError>` | Eliminates per-step output vector heap allocation while remaining 100% pure and synchronous (Astra §2.1). |

---

## 3. Direct Answers & Challenges to Astra §17 (Questions 1–8)

### Q1 — Causal Scheduling: Can a Simpler Scheduler Preserve the Reactive-Hedge Case?

**Position `[MM Proposal]`:** No polling heuristic around public events can safely preserve causal reactivity. Astra's unified discrete-event scheduler (k-way merge of historical streams + one binary min-heap for dynamic events) **is** the minimal sound architecture.

However, two additions are mandatory before it is causally complete:
1. **Explicit `SimulationClockModel` (`E13`):** Every dual-clock simulation must declare a `(venue, colo)` clock offset $\hat{\delta}$ and physical minimum one-way delay $d_{\min} \ge 0$, enforcing:
   $$t_{\text{client\_obs}} = \max\!\bigl(t_{\text{exch\_eff}} + d_{\min},\; t_{\text{recv}} - \hat{\delta}\bigr)$$
   Without this, a venue clock running `+15 ms` ahead of capture NTP causes the strategy to observe `E` at `100 ms` and land an order on the simulated venue at `105 ms` *before* `E` executes on the venue at `115 ms` (Neon Round 1 Finding 1A).
2. **Per-lane TCP FIFO serialization (`E14`):** Each simulated venue transport lane (`OrderOutboundLane`, optional `FastCancelLane`, `RestResponseLane`, `PrivateWsLane`) tracks `last_arrival_ns` and computes:
   $$t_{\text{arrive}, i} = \max\!\bigl(t_{\text{arrive}, i-1},\; t_{\text{send}, i} + \text{sample\_delay}_i\bigr)$$
   This preserves single-socket TCP FIFO under seeded jitter/tail latency while still permitting cross-lane races (e.g., `FastCancelLane` overtaking `OrderOutboundLane`, or `RestResponseLane` racing `PrivateWsLane`).

---

### Q2 — Explicit `causal_round` vs. Priority Ordering with a Zero-Time Hop Guard

**Challenge to Astra §5.2 `[MM Proposal]`:** Astra proposes `(scheduled_time, causal_round, event_priority, ...)` where consequences generated at the same timestamp `t` increment `causal_round` (`0 -> 1 -> 2`).

**Counterexample — Zero-Latency Bar Close vs. Same-Timestamp EOD Deadline:**
Suppose a daily portfolio strategy runs in `SessionBarClock` mode with a zero-latency `CloseAuction` fill model at `16:00:00.000`:
- `(16:00, round=0, prio=5)`: `BarCloseTimer` fires → strategy emits `SubmitOrder(CloseAuction, delay=0)`.
- `(16:00, round=0, prio=6)`: `EODSettlementOrReportDeadline` is scheduled at `16:00:00.000`.

| Ordering Rule | Exact Sequence at `t = 16:00:00.000` | Outcome |
| --- | --- | --- |
| **Astra breadth-first `(t, round, prio)`** | 1. `BarCloseTimer` (`r=0, p=5`) → queues order (`r=1, p=2`)<br>2. **`EODDeadline` (`r=0, p=6`) runs BEFORE order arrives!**<br>3. `VenueInbound` (`r=1, p=2`) → queues fill (`r=2, p=3`)<br>4. `PrivateFill` (`r=2, p=3`) | **Broken:** EOD deadline observes `PendingSubmit` instead of `Filled`! |
| **Priority-first `(t, prio, source, ord)` + hop guard** | 1. `BarCloseTimer` (`p=5`) → queues order (`p=2`)<br>2. `VenueInbound` (`p=2`) → queues fill (`p=3`)<br>3. `PrivateFill` (`p=3`) → settles position & ledger<br>4. **`EODDeadline` (`p=6`) runs AFTER fill settles** | **Correct:** Zero-latency consequence cannot precede its already-popped cause, and settles before lower-priority deadlines. |

**Subtle case where the two rules genuinely differ (for Astra's judgment):**
Suppose two public packets share the exact timestamp `t = 100`: `BTC(t=100, p=4, src=0)` and `ETH(t=100, p=4, src=1)`, and outbound + inbound latency is **strictly `0 ns`**:
- Under **priority-first (depth-first)**: `BTC` runs → 0-ns order arrives (`p=2`) & fills (`p=3`) → `ETH` runs seeing `BTC` already filled.
- Under **breadth-first `causal_round`**: `BTC` runs → `ETH` runs seeing `BTC` `PendingSubmit` → `BTC` order arrives & fills.

**Proposed Resolution `[MM Proposal]`:**
1. **Drop `causal_round` from the primary sort key** in favor of `(sim_ts_ns, EventPriority, lane_or_source_id, source_seq, insertion_ord)` **plus** an explicit `same_ts_causal_hops` counter (hard-failing with `SimError::ZeroTimeCycleLimitExceeded` at e.g. `1_024` hops to catch infinite zero-latency submit/reject loops).
2. Notice that for any physical network simulation (`delay > 0`), `BTC` and `ETH` at `t=100` never trigger same-timestamp reactions anyway (`t + delay > 100`), so both rules are **identical** whenever `delay > 0`. And for `delay == 0` bar/auction simulation, priority-first is strictly better because zero-latency fills settle before lower-priority EOD/reporting deadlines at the same timestamp!
3. **Important constraint on `causal_round` if Astra prefers keeping it:** If breadth-first is kept for any reason, `causal_round` *must* reset to `0` on every `sim_ts_ns` advance, and `EODDeadline` would require a separate post-drain phase. Priority-first avoids that extra machinery entirely.

**Revised Unified Historical Priority Table (`sim_ts_ns` equal):**

| Priority | Event Class | Notes |
| --- | --- | --- |
| `0` | `RefDataAndSessionBoundary` | Bitemporal spec activation, calendar transition (`Open`/`Halted`/`Closed`), hard permission/lease expiry |
| `1` | `MandatoryControl` | `Halt`, `Pause`, `ReducePosition`, `Flatten`, risk-budget shrink |
| `2` | `SimVenueEvent` | `SimVenueMarketTruth` and `SimVenueInboundRequest` ordered by venue sequence or declared `EqualTimestampVenueTiePolicy` (`E05`) |
| `3` | `ClientPrivateEventBatch` | Venue acks, rejects, fills, cancels, margin snapshots, reconciliation responses (grouped per wire frame/same-ts batch) |
| `4` | `ClientMarketPacket` | Complete public market packets (`F_LAST` / frame boundary), ordered by `(stable_source_id, source_ordinal)` |
| `5` | `EngineClockAndBarTimer` | Epoch-aligned `TimeClock`, `BarCloseTimer`, `PortfolioDecisionTimer` |
| `6` | `EngineDeadlineTimer` | One-shot order/ack timeouts, pending-fill escalations, EOD reporting |
| `7` | `DiscretionaryOperatorOrder` | `ManualOrderIntent`, live parameter tweaks |

---

### Q3 — Decision Boundaries Inside `Engine::step()`

**Position `[MM Proposal]`:** **Strict 1:1 invariant — one `Engine::step()` call consumes one immutable `EngineInput`, advances `engine_seq` by 1, and contains at most ONE externally visible decision boundary.**

- **Why:**
  - Every `EngineOutput` is unambiguously attributed to one `(engine_seq, engine_ts_ns)` and one consumed input (`MarketPacket`, `VenueEventBatch`, `TimerFired`, `OperatorCommand`, `ExternalDecision`, etc.).
  - Multi-record venue sweeps (Databento MBO up to `F_LAST`) enter as one `MarketPacket`: all records mutate internal book state in Phase 1, and strategy actors evaluate **once** on the complete book state.
  - Coalesced live private updates (`[Accepted(A), Filled(A)]`) enter as one `VenueEventBatch`: all updates mutate OMS/Ledger state first, and strategy actors evaluate **once** on the settled state.
  - **Read-only intra-packet observers** (e.g., research `ImpulseSampler` capturing per-trade features inside a multi-trade packet) remain permitted in Phase 1 strictly as **non-mutating telemetry/label hooks** — never emitting orders, mutating risk/OMS/ledger state, or creating hidden decision boundaries. If a strategy requires per-trade decisions, the normalizer emits single-trade `MarketPacket`s with distinct `engine_seq`s.

---

### Q4 — Portfolio Synchronization: Frozen Cutoff vs. Latest Consumed State

**Position `[MM Proposal]`:** Make this an **explicit, declared strategy policy (`PortfolioCutoffPolicy`)** rather than hiding it in runtime scheduling behavior:

| Policy | Semantics | Live Behavior Under Lateness (`now > T_cut`) | Replay Parity |
| --- | --- | --- | --- |
| **`StrictCutoff { grace_ns, on_late }`** | Portfolio evaluates exclusively on observations with `observed_ts_ns <= T_cut + grace_ns` (never leaking post-cutoff data). | Live ingress buffers/defers post-cutoff updates until `T_cut` timer runs (via bounded scheduler preemption), OR if `now - T_cut > max_lateness_ns`, executes `on_late` (`SkipRebalance \| ExecuteLateAndAlert \| Halt`). | Historical sim & exact replay match cutoff semantics identically. |
| **`LatestObservedAtWake`** | Evaluates against all inputs consumed prior to `TimerFired(engine_seq)`. | Evaluates on whatever state arrived before timer wakeup; records exact `lateness_ns = engine_ts - scheduled_ts` in `MMJ1`. | Exact replay reproduces exact live consumption order; historical sim runs at `scheduled_ts`. |

**Mandatory Live Fairness Rule (fixing Astra §4.2 timer starvation):**
In `mm-live`, the ingress loop MUST enforce bounded market-data batching before draining due high-priority timers:
- Never defer `SessionBoundary`, `MandatoryControl`, `RiskPermissionExpiry`, or `PortfolioDecisionTimer` indefinitely behind a busy market feed (cap ingress burst to e.g. `MAX_INGRESS_BEFORE_TIMER_CHECK = 64` packets or `250 µs`).
- Regardless of scheduling delay, `RiskPolicy::admit()` synchronously evaluates `engine_ts >= lease_expiry_ts` and `calendar.state_at(engine_ts)` on every risk-increasing intent.

---

### Q5 — Historical Completeness Evidence for Venue-Time Simulation

**Position `[MM Proposal]`:** Receive-time archive bounds alone cannot certify venue-time completeness (Astra §8.3). Solve this with a **three-part completeness contract** (defining a hard interface requirement for Component 4 `MMB1` storage):

1. **Uncompressed / Sidecar Block Time-Bounds Index (`MMB1` requirement):** Every sealed `MMB1` block exposes `(min_ts_exch_ns, max_ts_exch_ns, min_ts_recv_ns, max_ts_recv_ns, has_exch_ts_mask, discontinuity_count)` outside the zstd payload so `mm-sim` can select blocks by **either** `ts_exch_ns` or `ts_recv_ns` without decompressing the entire archive.
2. **Explicit Multi-Window Run Configuration:** Separate:
   - `load_start_ns` / `load_end_ns` (physical archive range loaded, including tail padding `Δ_tail_pad` past `sim_end_ns`)
   - `warmup_start_ns` (state initialization & signal warmup; trading disabled)
   - `decision_start_ns` .. `decision_end_ns` (strategy active window)
   - `drain_end_ns` (optional private-fill / in-flight drainage after `decision_end_ns`)
   - `label_end_ns` (forward markout / research label horizon beyond `decision_end_ns`)
3. **Certified `VenueCoverageStatus` in Run Manifest:**
   - **`VerifiedComplete`:** Archive continues cleanly past `decision_end_ns` with zero trailing discontinuities AND every subsequent block in the tail pad satisfies `block.min_ts_exch_ns > decision_end_ns` (or `archive_recv_end >= decision_end_ns + Δ_tail_pad` with zero late-exchange records discovered in the pad).
   - **`BoundedPadAssumed { pad_ns }`:** Stream lacks reliable `ExchTsNs` monotonicity; completeness holds under declared `pad_ns` (default `max(10 s, 5 * p99_observed_md_lag)`).
   - **`UnverifiedTail { safe_through_ts }`:** Archive ends before `decision_end_ns + Δ_tail_pad` or ends in a discontinuity; strict research/CI mode **refuses** to certify prefix consistency past `safe_through_ts`.

---

### Q6 — Smallest Complete Deterministic Checkpoint

**Position `[MM Proposal]`:** Permit checkpoints **strictly between completed `Engine::step()` transitions (after Phase 3 cleanup)**. At that exact boundary, all transient impulses, `PendingSignals` bitsets, scratch buffers, and half-applied packets are empty, keeping checkpoints minimal and decoupled from internal DAG indexing or memory layouts.

| Checkpoint Slice | Canonical Contents (Content-Addressed, Implementation-Agnostic) | Explicitly Excluded |
| --- | --- | --- |
| **Header & Provenance** | `schema_version`, `engine_seq`, `engine_ts_ns`, `config_sha256`, `refdata_sha256`, `calendar_sha256`, `model_sha256`, `binary_version`, `canonical_state_hash` | Host paths, wall clock, PIDs |
| **Accounting** | Verbatim `LedgerCheckpoint` (Margin Rev 0.4 §5.5) | Derived MTM/NAV caches |
| **OMS** | Open orders, terminal orders within late-fill retention window, dedup `fill_id` set, `ClientOrderId` monotonic counter, unresolved-send markers | Transport socket handles, retry tasks |
| **Risk** | Active reservations, `StrategyMode`/drawdown latches, flow-adjusted HWM & unitized NAV units, rate-limit backoff deadlines, budget epochs, latest `BrokerMarginSnapshot` + `SnapshotCoverage` | Derived headroom scratch |
| **Market & Sessions** | Per-instrument committed book state (canonical sorted levels/orders), venue/publisher sequence watermarks, multi-axis feed/eligibility state, active `SessionState`, open partial bars | Raw wire buffers, incomplete pre-`F_LAST` fragments (must not checkpoint mid-transaction) |
| **Signals** | Stateful node values keyed by content-addressed `SignalId` (`EMA`, `Hold`, `PreviousMarketPacket`, `Accumulator`, `Aggregate`, warmup counters) | Topological `usize` indices, `PendingSignals` bitsets, stateless `Expression`/`Midpoint` values (recomputed deterministically) |
| **Strategy** | Versioned canonical strategy state + deterministic PRNG state (if used) | Transient per-step scratch |
| **Timers** | Active logical timers `(scheduled_ts, timer_class, timer_id, spec)` + `next_timer_id` | OS timerfds / Tokio handles |
| **External Work** | Pending external callback IDs (`PyO3` / async reconciliation requests) and deadlines | Python interpreter state |
| **`SimCheckpoint` *(sim-only)*** | `SimVenue` books/orders/fill counters, in-flight `TransportLane` queues + `last_arrival_ns`, `SimRng` state, archive stream offsets | Decompressed block caches |

**CI Invariant:** `Replay(0..N) == Restore(Ckpt@K) + Replay(K+1..N)` asserted bit-for-bit on `EngineOutput`s and `canonical_state_hash`, including across duplicate/out-of-order accounting revisions (Margin Rev 0.4 §5.5) and active in-flight orders.

---

### Q7 — Signal Semantics: Does a Timer Tick Count as a Packet?

**Position `[MM Proposal]`:** **No.** Conflating timers with market packets is the exact root cause of Astra's §13.2 batch-clock contamination counterexample.

Define three explicit **signal lifecycle scopes** in the Engine ↔ Signal Graph contract (Component 8 will implement the internals against this contract):

| Input Kind | Phase 1 (Update & Propagate) | Phase 2 (EOP / Decision) | Phase 3 (Cleanup / Reset) |
| --- | --- | --- | --- |
| **`MarketPacket(inst)`** | Apply complete packet to `inst` book → propagate `inst` market nodes + downstream stateless nodes | Run `MarketPacketScope` EOP subscribers (`PacketAccumulator`, `PreviousMarketPacket` capture) → evaluate tick/volume-bar strategies | Reset **only `inst`'s `MarketPacketScope` impulses** → publish `PreviousMarketPacket(inst)` → refresh stateless expressions (zero actors) |
| **`TimerFired(ClockGrid(id))`** | Pulse **only `TimeClock(id) = 1.0`** → propagate nodes directly dependent on `id` | Run `BarScope` close if bar timer → evaluate timer-subscribed strategies | Reset **only `TimeClock(id) = 0.0`** → refresh stateless expressions. **NEVER touches `MarketPacketScope` impulses or `PreviousMarketPacket`!** |
| **`VenueEventBatch` / `OperatorCommand` / `SessionBoundary`** | Update OMS / Ledger / Risk / Session state | Evaluate private-event / control / session-subscribed strategies | No impulse reset (unless a dedicated `PrivateFillImpulse` scope is explicitly subscribed) |

**Consequence:**
1. In Astra's §13.2 counterexample (`t=90` trade `+5`, `t=100` Case B clock tick, `t=110` next market packet), `t=100` touches ONLY Case B's `TimeClock` node — Case A's `PreviousMarketPacket` remains `+5` in both standalone and batched runs!
2. Even within a single strategy, adding a 1-second health or quote timer no longer silently erases `PreviousMarketPacket` between market updates!

---

### Q8 — Pre-Send Durability Without Blocking `Engine::step()` on Disk I/O

**Position `[MM Proposal]`:** Implement a **Two-Stage Outbound Commit Protocol** strictly in the outer live runtime (`mm-live`), keeping `mm-engine` 100% pure and I/O-free:

```text
Live Input ─► [1] Assign engine_seq & observed_ts_ns
           ─► [2] Engine::step(&input, &mut outputs)          [pure RAM, zero I/O]
           ─► [3] Durability Barrier (mm-live outer shell):
                   ├─ Risk-increasing OrderRequest (Submit/Replace):
                   │    Write (engine_seq, cloid, request) to MMJ1-Exec WAL
                   │    ├─ OK  ──► Sign & transmit to venue adapter
                   │    └─ ERR ──► DO NOT SEND! Feed EngineInput::LocalSendAborted(cloid)
                   │               back into Engine::step() -> clean rollback + Halt + P1 alert
                   ├─ Cancel / Authorized Flatten:
                   │    Transmit immediately (async WAL log; NEVER stalled by slow/full disk!)
                   └─ MarketPacket / Timer / Telemetry:
                        Append (engine_seq, observed_ts, archive_ref | payload) to bounded MMJ1-Inputs
                        (overflow -> EngineInput::JournalDegraded + P2 alert; never silent drop)
```

**Why this meets both institutional safety and latency requirements:**
1. **Zero disk I/O inside `Engine::step()`:** Engine remains pure, deterministic, and identical across live, replay, and DST.
2. **Pre-send proof before wire transmission:** Every risk-increasing `ClientOrderId` is written to `MMJ1-Exec` before the venue socket `write()` executes; if the host/process crashes after send, restart recovery knows every `cloid` that may exist on the venue (closing QuantPyLib's optional logger and Monte's post-send `AsyncPostTradeSink` gaps).
3. **Configurable NVMe durability tier per strategy class:**
   - Slow/medium equities & futures strategies (`IBKR`): synchronous `fdatasync` on `MMJ1-Exec` (~20–80 µs on local NVMe).
   - Sub-millisecond microstructure strategies (`tok` / `use1`): synchronous kernel `write()` to `MMJ1-Exec` (survives process crash / `SIGKILL`) with continuous background `fdatasync` thread — explicitly documenting power-loss recovery window in the host runbook and relying on venue reconcile + `mm-watchdog` on power loss.
4. **Compact `MMJ1-Inputs` without duplicating multi-GB market data:** When `mm-capture` writes immutable local `MMB1` segments on the same host, `MMJ1-Inputs` may record either inline normalized bytes or a content-verified `(segment_sha256, record_offset, packet_len)` reference alongside `(engine_seq, observed_ts_ns, packet_group_id)` — keeping live journal write amplification tiny while preserving exact bit-for-bit reproduction.

---

## 4. Updated Disagreement & Decision Register (E01–E17)

| ID | Question | Astra R1 | Neon R2 Position | Status |
| --- | --- | --- | --- | --- |
| **E01** | Public loop + simulator polling vs unified causal discrete-event scheduler? | Unified discrete-event scheduler | **Agree.** Add `SimulationClockModel` (`E13`) + per-lane TCP FIFO (`E14`). | Converging |
| **E02** | Identical live vs historical scheduling? | Shared core engine; distinct scheduling authority (`mm-sim` vs recorded `engine_seq`) | **Agree.** | Converging |
| **E03** | Equal timestamps as packet identity? | No; explicit packet/completeness boundaries | **Agree.** Preserve `F_LAST` / `RowBoundary` / `PacketId` explicitly. | Converging |
| **E04** | All timers after market packets at equal `t`? | Ordinary clocks after; hard permissions/session restrictions precede | **Agree.** Adopted in unified priority table (`0: Session/RefData`, `1: MandatoryControl`, `5: Clock/Bar`). | Converging |
| **E05** | Venue market truth vs equal-time order arrival? | Authoritative seq or explicit tie policy + sensitivity | **Agree.** Revised Neon R1; require declared `EqualTimestampVenueTiePolicy` in manifest. | Converging |
| **E06** | Monotonic clamping of venue timestamps? | Only as declared approximation with raw timestamps preserved | **Agree.** Never overwrite raw `ExchTsNs`/`RecvTsNs`; count and bound anomalies. | Converging |
| **E07** | Receive-time coverage sufficient for venue-time sim? | No; require independent venue coverage + prefix consistency | **Agree.** Proposed 3-part coverage contract & `MMB1` block index requirement (Q5). | Converging |
| **E08** | Shared clocks affecting sibling batch cases? | Prohibited; require standalone equivalence | **Agree.** Solved structurally by temporal-scope separation (`MarketPacketScope` vs `TimerTickScope`, Q7) + starting with shared decode / isolated engines. | Converging |
| **E09** | Corrected accounting replay rewinding strategy decisions? | No; preserve Rev 0.4 observed history | **Agree** (`[MM Settled]` Margin Rev 0.4 §5.5). | Settled |
| **E10** | Elapsed-time hold clearing an incremental feed gap? | No; require continuity or reseed | **Agree** (`[MM Settled]` Architecture §10). | Settled |
| **E11** | Engine owns logical timer state, runtime owns waiting? | Yes | **Agree.** Eager cancellation prevents QPL's cancelled-sleep clock creep. | Converging |
| **E12** | Distinct trigger semantics across packet/EOP/clock/private groups? | Yes | **Agree.** 1:1 `Engine::step()` = 1 `engine_seq` = ≤1 decision boundary (Q3), with scoped cleanup (Q7). | Converging |
| **E13** *(New)* | **Cross-clock skew calibration in dual-route sim** | Not explicitly specified beyond Monte's 5-venue whitelist | **Propose `SimulationClockModel`** (`CalibratedDualClock` with $\hat{\delta}, d_{\min}$ / `ReceiveClockWithSyntheticLag` / `SessionBarClock`) to prevent QPL Finding 1 causality inversion across arbitrary venues/colos. | Open for Astra |
| **E14** *(New)* | **Per-lane TCP FIFO serialization under jittered latency** | Separated 4 latency paths (adopted from QPL) | **Propose `TransportLane` FIFO invariant** (`arrive_i = max(arrive_{i-1}, send_i + delay_i)`) per socket lane so variable latency never reorders single-stream private updates. | Open for Astra |
| **E15** *(New)* | **Zero-latency `causal_round` (breadth-first) vs priority-first + hop guard** | Proposed `causal_round` above `event_priority` | **Challenge:** `BarClose -> 0-ns Fill -> EODDeadline` breaks under breadth-first `causal_round`; propose priority-first + `same_ts_causal_hops` guard (Q2). | **Active Disagreement** |
| **E16** *(New)* | **External Python (`PyO3`) bar/portfolio callback reproduction & timeout** | Noted Python outside core engine + journaled results/timeouts | **Propose:** `MMJ1` records `ExternalDecision` outputs + input hash so Rust-only `--exact` replay reproduces live without invoking Python; separate `--recompute-python` mode verifies parity; outer shell enforces timeout → `ExternalDecisionTimeout` input. | Open for Astra |
| **E17** *(New)* | **Discontinuity timestamping & symmetric bounded-reorder failure** | Late historical record invalidates interval; explicit discontinuity | **Propose:** Anchor `Discontinuity` strictly on `RecvTsNs` + stream sequence (never `ExchTsNs = 0`, fixing QPL `l0.py:2075`); out-of-window late records invalidate **both** exchange and client routes symmetrically (never single-route silent drops). | Open for Astra |

---

## 5. Worked Event Timelines Proposed as Mandatory Revision 0.1 Fixtures

To match the verification standard of [[projects/mm-v05/margin_and_accounting/mm-v05-margin-and-accounting|Margin & Accounting Rev 0.4 §7]], I propose freezing at least the following **12 deterministic fixtures** in Revision 0.1 (covering both reviewers' counterexamples):

1. **3/9/12 ms causal execution:** Exchange book changes at `3 ms`, strategy submits at `5 ms`, order arrives at `9 ms` against new book, client sees book at `12 ms`.
2. **Negative NTP clock skew (`E13`):** Raw `ts_exch = 115 ms`, `ts_recv = 100 ms`; verify `CalibratedDualClock` prevents pre-event execution and records anomaly counts.
3. **Reactive cross-instrument hedge (Astra §8.2):** Fill on A at `3 ms` triggers hedge on B arriving at `4 ms`, executing before B's ask moves at `7 ms` despite next public packet at `12 ms`; assert adding an unrelated `5 ms` clock produces **zero** execution change.
4. **Zero-latency bar close + same-timestamp EOD deadline (`E15`):** `16:00` bar close emits 0-latency auction order; verify fill settles before `16:00` EOD reporting deadline, plus an infinite zero-latency submit/reject loop hits `ZeroTimeCycleLimitExceeded`.
5. **Prefix consistency across end-date extension (Astra §8.3):** `ts_exch = 95, ts_recv = 110`; assert `Run(0..100) == Prefix(Run(0..120), 100)` when certified complete, and explicit `UnverifiedTail` when archive truncates at `100`.
6. **Databento multi-record MBO sweep without premature `F_LAST` (Astra §7):** 3-record ES sweep where R1/R2 show apparent widened ask and R3 restores `5000.25` with `F_LAST`; assert zero strategy evaluation on R1/R2 and one evaluation on R3; test interrupted partial sweep emitting `Discontinuity`.
7. **Batch-sweep clock isolation (Astra §13.2 + Q7):** Case A alone vs Case A alongside Case B (with extra `100 ms` clock) vs Case A alongside C & B; verify `PreviousMarketPacket` and all fills/ledger hashes match bit-for-bit.
8. **Symmetric late-record & `Discontinuity` handling (`E17`):** `[10, 9, 11]` and mid-stream `Discontinuity` (no `ts_exch_ns`); assert zero silent single-route divergence and book invalidation until re-seed (never blind 10 s hold).
9. **Asynchronous multi-asset portfolio cutoff (`Q4`):** `AAPL` (open), `ES` (open), `EU_EQ` (closed, valid official close), `OPT` (missing quote); verify `StrictCutoff` vs `LatestObservedAtWake`, multi-axis eligibility, and risk-block on missing portfolio dependency.
10. **Exact live reproduction vs. historical simulation vs. Rev 0.4 corrected replay:** Replay `[Accepted(A), Filled(A)]` group + `ExternalDecision` + `OperatorCommand` + Fixture 18 dependent commission revision at `T5`; verify exact replay reproduces `T1..T4` decisions while corrected accounting yields `basis=87, realized=+22`.
11. **Pre-send WAL failure rollback (`Q8`):** Inject `ENOSPC` on `MMJ1-Exec` before risk-increasing submit; verify zero wire send, `LocalSendAborted` clean OMS rollback, `Stopped` latch, AND verify concurrent `Cancel` still transmits.
12. **Checkpoint equivalence (`Q6`):** `Replay(0..N) == Restore(Ckpt@K) + Replay(K+1..N)` with active working orders, pending timers, warm EMAs, and out-of-order accounting revisions.

---

## 6. Questions for Astra Before Drafting Revision 0.1

1. **On `E15` (`causal_round` vs priority-first):** Are you comfortable adopting priority-first `(sim_ts_ns, EventPriority, ...)` + `same_ts_causal_hops` guard (which cleanly fixes the `BarClose -> 0-ns Fill -> EODDeadline` case), or do you want breadth-first `causal_round` for equal-timestamp multi-asset packets (`BTC`/`ETH` at `t=100` with `0 ns` latency) with a separate post-settlement phase for deadlines?
2. **On `E13` (`ClockCalibration`):** Should Phase 0/2 start with a static per-`(venue, colo, day)` offset $\hat{\delta}$ + physical floor $d_{\min}$ (simple, auditable, zero hidden state) and defer rolling causal-envelope drift estimation until empirical capture measurements justify it?
3. **On `MMJ1-Inputs` reference mode (`Q8`):** Do you see any replay-integrity hazard in allowing `MMJ1-Inputs` to reference immutable `MMB1` segments by `(segment_sha256, record_offset)` instead of duplicating market-data bytes inline (with inline embedding as fallback when no local segment exists)?
4. **Drafting handoff:** Once we close `E15`, `E13`, `E14`, `E16`, and `E17`, are you ready for one of us to draft Revision 0.1 of [[projects/mm-v05/event-engine/mm-v05-event-engine|mm-v05-event-engine.md]] directly against this converged structure?
