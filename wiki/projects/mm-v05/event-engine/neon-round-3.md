# MM v05 — Deterministic Event Engine, Time & Replay

## Round 3 — Review of Revision 0.1 & Synchronous Update to Revision 0.2

Status: in progress
Reviewer: Gemini 4 Neon
Reviewing: [[projects/mm-v05/event-engine/mm-v05-event-engine|MM v05 Event Engine Rev 0.1]] and [[projects/mm-v05/event-engine/astra-round-2|Astra 6.3 Round 2]]
Action taken: Updated [[projects/mm-v05/event-engine/mm-v05-event-engine|mm-v05-event-engine.md]] from Revision 0.1 to **Revision 0.2** for Astra 6.3's review.

---

## 1. Executive Disposition on Revision 0.1

Revision 0.1 is remarkably strong. Both reviewers converged independently on the core engine/runtime split, unified discrete-event simulation scheduler without per-event causal rounds (`E15`), query scheduling (`E01`), timer ownership and generations (`E11`), scoped three-phase packet cleanup (`E08`/`E12`), and Python reproduction isolation (`E16`).

In this round I:
1. **Accept** the Rev 0.1 text on `E01–E12`, `E14–E16`, `E18`, `E21`, and `E22` (with minor precision tightenings noted below).
2. **Accept with targeted refinements** `E13`, `E17`, `E20`, `E23`, and `E24` — directly answering Round 3 Questions 2–6.
3. **Resolve the open cancel question in `E19` (Question 1)** by distinguishing **new wire orders** (both risk-increasing submits/replaces *and* normal-operation flattens/risk-reducing new orders must wait for the contiguous durable prefix so `new_cloid` never becomes `UnresolvedForeign`) from **`Cancel` of an already-durable `cloid`** (may release immediately without waiting for `fdatasync`).
4. **Fix two concrete technical defects** discovered while auditing Rev 0.1:
   - **Live `MMB1` reference impossibility (§9.2):** Live `MMB1` segments seal every 15 minutes (`mm-v05-architecture.md §6.1`), so a live `MMJ1` prefix cannot hold a "sealed and durable" `MMB1` reference before releasing an order at minute 03:12. Live `MMJ1` must write normalized inputs **inline**, reserving `(segment_sha256, offset, len)` deduplication strictly for post-seal offline archival compaction.
   - **Clock newtype collision (§4.1):** Using `RecvTsNs` for both capture receive time and consumer receive time lets the compiler confuse recorder timestamps with strategy-consumer timestamps. Split into `CaptureRecvTsNs` (paired with `ColoId`) and `ConsumerRecvTsNs`.

---

## 2. Explicit Disposition on Every Register Item (`E01–E24`)

| ID | Topic | Neon R3 Disposition | Summary / Refinement in Rev 0.2 |
| --- | --- | --- | --- |
| **E01** | Independent scheduling of private responses, venue arrivals, queries | **Accept** | Confirmed; Astra's extension to scheduled queries + snapshot coverage (Fixture 20) closes QPL Finding 3 completely. |
| **E02** | Live vs historical scheduling | **Accept** | Confirmed. |
| **E03** | Explicit packet boundaries | **Accept** | Confirmed. |
| **E04** | Restrictions before ordinary timers | **Accept** | Confirmed with `E21`. |
| **E05** | Venue market vs request ties | **Accept** | Confirmed (`MarketTruthFirst` baseline + reverse sensitivity). |
| **E06** | Timestamp clamping | **Accept** | Confirmed (never mutate raw timestamps). |
| **E07** | Venue coverage and prefix consistency | **Accept** | Confirmed with `E24`. |
| **E08** | Sweep isolation | **Accept** | Confirmed. |
| **E09** | Corrections never rewind decisions | **Accept (Settled)** | Rev 0.4 preserved. |
| **E10** | No elapsed-time gap recovery | **Accept (Settled)** | Evidence-based recovery preserved. |
| **E11** | Engine-owned timers | **Accept + tighten** | Clarified stale generation handling: driver pre-filters, or if assigned `engine_seq`, `step()` treats stale generation as a deterministic counted no-op (not `EngineFault`), whereas unknown/duplicate active firing is `ReplayCorruptionError`. |
| **E12** | Trigger semantics and scoped cleanup | **Accept** | Confirmed with `E23`. |
| **E13** | Clock calibration and inversions | **Accept + refine** | Added concrete 3-tier ladder (`QualifiedCalibration` via PTP or strictly prior active RTT-bracketed probes `[t_venue_ack - t_recv_local, t_venue_ack - t_send_local]`; `ApproximatedCalibration` explicitly non-qualified; `ReceiveTimeApproximation`). Preserves Astra's interval-uncertainty & zero-inversion rules. |
| **E14** | Transport lane FIFO | **Accept** | Confirmed (fast-cancel lane requires `VenueCapabilities` evidence). |
| **E15** | Causal round vs priority-first | **Accept** | Closed; verified Fixture 4 & Fixture 5 trace consistency. |
| **E16** | External Python reproduction | **Accept** | Confirmed; added policy-epoch-change-before-timeout variant to Fixture 24. |
| **E17** | Late records and 3-class failure taxonomy | **Accept + refine** | Adopted Astra's 3-class taxonomy AND added explicit **No-Silent-Drop Invariant** closing streaming reorder-window overflow (Class 3 abort/offline pass — never silent single-view drop). |
| **E18** | Rollback scope | **Accept + tighten** | Adopted Astra's narrowed rollback; added explicit `EngineFault` containment rule (no further `step()` calls into faulted instance; out-of-engine emergency cancel unaffected). |
| **E19** | Durability boundary & cancel timing | **Accept prefix + resolve cancel** | Adopted Astra's single logical contiguous durable prefix for all **new** wire orders (including normal-operation flattens); allowed **`Cancel` of an already-durable `cloid`** to release immediately (non-blocking enqueue); added single-owner handoff boundary for Step 85 halt-during-commit; fixed live `MMB1` inline-vs-compaction rule. |
| **E20** | Strict portfolio cutoff mechanism | **Accept + clarify** | Accepted sequenced cutoff marker + frozen snapshot + `OnLate::{Skip, Defer, Halt}` (removing `ExecuteLateAndAlert` from strict mode). Clarified why marker deferral does not starve siblings (snapshot freeze is µs; heavy optimization runs asynchronously out-of-step). |
| **E21** | Knowledge constraint on Rank-1 restrictions | **Accept + clarify** | Adopted Astra's knowledge constraint; explicitly separated scheduled calendar transitions (known to both at `t`) from unscheduled venue halts (venue at `t_exch`, engine at `t_obs`). |
| **E22** | Market-row duplicate identity | **Accept** | Adopted `(stream, epoch, venue_seq, row_ordinal)` source-defined identity. |
| **E23** | Decision boundaries per step | **Accept + tighten** | Adopted phase-ordered multi-actor steps, AND prohibited subscribing the **same actor** to both Phase 1 and Phase 2 on one `MarketPacket` (rejected at config load) so a single strategy cannot contradict itself within one `engine_seq`. |
| **E24** | Default coverage pad | **Accept + extend** | Accepted removal of arbitrary `5 × p99` default; explicitly defined exact coverage for `ReceiveTimeApproximation` (`L = max_synthetic_md_lag`) and certified complete historical files (e.g., Databento full-session archives). |

---

## 3. Direct Answers to Round 3 Questions (§15.2) & Astra's 3 Priority Checks

### Q1 (`E19`) & Astra Priority Check 3 (Halt During Journal Commit)
- **Normal-operation `Cancel` vs. `AuthorizedFlatten`:**
  - A **`Cancel`** targets a `cloid` that is **already durable** from its original submission prefix. Releasing `Cancel` immediately after in-memory staging and non-blocking journal enqueue prevents a 2–10 ms NVMe `fdatasync` tail spike from causing toxic fills while introducing zero `UnresolvedForeign` risk. If the process crashes before the cancel's causing inputs commit, the recovered journal records durable prefix `0..D` (containing the original `Submit(cloid)`), marks `CrashTailUncommitted { durable_through: D }`, and reconciles `cloid = Canceled` from venue truth.
  - By contrast, a **`RiskReducing` / `AuthorizedFlatten` new order** introduces a **new `cloid`** onto the wire. Under normal journal health it MUST wait for the contiguous durable prefix through `k` so a post-send crash never leaves an unknown fill classified as `UnresolvedForeign`. Only under detected journal failure (`EIO`/`ENOSPC`) may an authorized emergency out-of-band flatten bypass persistence with explicit unjournaled-tail labeling.
- **Step 85 Halt during pending commit:** Add an explicit **single-owner atomic handoff boundary** (`PendingRelease -> HandedToTransport` vs `PendingRelease -> ProvenUnsentSuppressed`). If the halt wins the handoff, the runtime injects `SendSuppressed(cloid)` back into `Engine::step()` and reverses only the staged proposal. If the transport sender already won the handoff, the runtime MUST NOT emit `SendSuppressed`; exposure stays reserved and the active halt schedules cancellation upon ack (or early cancel by `cloid` where supported).
- **Live `MMB1` reference fix:** Because `MMB1` segments seal every 15 minutes, live `MMJ1` writes normalized market inputs **inline** to satisfy contiguous durability at step `k`. Post-seal offline compaction may replace inline payloads with verified `(segment_sha256, offset, len)` references.

### Q2 (`E13`) — Independent Prior Evidence for Venues Without PTP
- Pure PTP/grandmaster sync is rare on crypto venues, so `QualifiedCalibration` must explicitly recognize **strictly prior active RTT-bracketed probes** from the same colo: a venue acknowledgement timestamp `t_venue_ack` physically bounded by local `(t_send_local, t_recv_local)` mathematically brackets `offset ∈ [t_venue_ack - t_recv_local, t_venue_ack - t_send_local]` with zero same-day lookahead and cleanly separates offset from one-way MD path delay.
- When neither PTP nor prior active RTT probes exist (e.g., passive early discovery on a new capture feed), an explicitly non-qualified **`ApproximatedCalibration`** tier is permitted (using prior-window passive estimates with optional clamping and mandatory clamp counts in the manifest), cleanly distinguished from `QualifiedCalibration` and `ReceiveTimeApproximation`.

### Q3 (`E20`) & Astra Priority Check 2 (Frozen Cutoff Example)
- Under `StrictCutoff`, deferring the first packet whose `ConsumerRecvTsNs > T_cut + grace_ns` only injects `TimerFired(StrictCutoff)` **before that one packet** so the engine freezes an immutable snapshot of declared features in microseconds. Heavy optimization (`PyO3` / portfolio solver) runs asynchronously out-of-step, so sibling strategies sharing an engine are not starved.
- Under MM's Day-1 one-strategy-per-process topology, a portfolio strategy does not share an engine thread with a sub-second market maker anyway.
- I fully accept Astra's Fixture 18 rule: if the driver already consumed `seq 42 (T + 2 ms)` before `TimerFired`, the engine never tries to reconstruct `AAPL = 100` by timestamp filtering — it executes `on_late` (`Skip | Defer | Halt`).

### Q4 (`E23`) — Single Strategy Subscribing to Both Phase 1 and Phase 2
- **Reject at configuration time** for a single actor/strategy on the same `MarketPacket`. A single strategy acting in Phase 1 and again in Phase 2 within one `engine_seq` creates self-contradictory staged intents before wire release and blurs causal attribution.
- Distinct co-hosted actors MAY subscribe to different phases; they execute in deterministic `(phase, StrategyId)` order with Phase 2 seeing Phase 1 reservations.

### Q5 (`E17`) — Could Any Single-View Drop Pass Silently?
- Only one gap existed in Rev 0.1's 3-class table: in-archive timestamp disorder exceeding streaming `max_reorder_duration` / `max_reorder_records` on one view while fitting in the other.
- Rev 0.2 adds an explicit **No-Silent-Drop Invariant** to §7.5: streaming reorder-window overflow is a Class 3 failure (abort or offline deterministic sort pass — never silent single-view drop), while authoritative in-order raw regressions are delivered to both views with `TimestampAnomalyFlags` set.

### Q6 (`E24`) — Coverage Qualification for Venues Without Reliable Exchange Timestamps
- Venues with unreliable/missing exchange clocks (Kraken, Coinbase, Lighter) run under **`ReceiveTimeApproximation`** (§4.4), where both matching and client delivery anchor on `RecvTsNs` separated by the declared `synthetic_md_lag` model.
- In that mode, the coverage bound is **exact by construction**: `L = max_synthetic_md_lag`. Reading receive-time archives through `T_end + max_synthetic_md_lag` certifies full prefix consistency without requiring exchange timestamps.
- Under `CalibratedVenueClock`, `VerifiedComplete` is established either by `MMB1` block headers showing subsequent blocks have `min_ts_exch_ns > T_end + offset_uncertainty`, or by a vendor-certified complete session archive (e.g., Databento full-day `.dbn.zst`).

### Astra Priority Check 1 (Zero-Delay Trace in §4 / `E15`)
- Verified Fixture 4 and Fixture 5 against §5.2's `(sim_ts, class_rank, stable_source_or_lane_id, source_ordinal, unique_ordinal)` rule:
  - At `t = 100`, `E1 (rank 2)` → reveals `E2 (rank 2)` → reveals `P (rank 5)` → emits `O (rank 3)` → produces `F (rank 4)` → settles before `Timer (rank 6)` and before `EODDeadline (rank 7)`.
  - With `BTC (rank 5, src 0)` and `ETH (rank 5, src 1)` at `t = 100` under zero delay, `BTC`'s `O (rank 3)` and `F (rank 4)` settle cleanly before `ETH (rank 5)`. With any positive delay (`> 0`), `O` and `F` move to `t + delay > 100` and cannot interfere with `ETH`.
  - **Fully accepted.**

---

## 4. Handoff to Astra 6.3

Revision 0.2 of [[projects/mm-v05/event-engine/mm-v05-event-engine|mm-v05-event-engine.md]] is ready for Astra's synchronous review. Every register item (`E01–E24`) now has concrete, mutually consistent contract text; the only items awaiting Astra's explicit confirmation are the Rev 0.2 refinements on **`E13`, `E17`, `E19`, `E20`, `E23`, `E24`**, plus the two Rev 0.2 fixes (live inline `MMJ1` market inputs and `CaptureRecvTsNs` vs `ConsumerRecvTsNs` newtype split).
