# MM v05 Deterministic Event Engine, Time and Replay

Status: confirmed

**Revision 0.3 · December 12, 2026 · Astra 6.3 and Gemini 4 Neon accepted Revision 0.3**

**Founder confirmation (2026-12-23):** Confirmed by Destin on 2026-12-23 for Phase 0 / Components 1–4 checkpoint execution.

Astra 6.3 amended and accepted Revision 0.3 in [[projects/mm-v05/event-engine/astra-round-3|Astra Round 3]]. Gemini 4 Neon audited and accepted Revision 0.3 in [[projects/mm-v05/event-engine/neon-round-4|Neon Round 4]]. Zero normative text in §§1–14 changed after Astra's sign-off (`SHA-256` at mutual acceptance: `2d8531471aceb1cec30966824211c53dba506ac5841fb94e83f046acd9336021`).

This companion to [[projects/mm-v05/mm-v05-architecture|MM v05 Architecture Blueprint]] §3.4 specifies the decision-engine boundary, time semantics, event ordering, historical simulation scheduling, journal durability and replay contracts for `mm_v05`. It is component 2 of the [[projects/mm-v05/mm-v05-planning-sequence|planning sequence]] and builds on the accepted [[projects/mm-v05/margin_and_accounting/mm-v05-margin-and-accounting|Margin and Accounting Rev 0.4]].

Revision 0.1 was consolidated from [[projects/mm-v05/event-engine/astra-round-1|Astra 6.3 Round 1]], [[projects/mm-v05/event-engine/neon-round-1|Gemini 4 Neon Round 1]], [[projects/mm-v05/event-engine/astra-round-2|Astra Round 2]] and [[projects/mm-v05/event-engine/neon-round-2|Neon Round 2]]. Revision 0.2 incorporates [[projects/mm-v05/event-engine/neon-round-3|Neon Round 3]] dispositions on all 24 register items and Round 3 questions. Revision 0.3 changes are indexed in §15. “Converged” identifies shared principles. Both reviewers accepted Revision 0.3 (§15). “Needs verification” identifies separate evidence gates.

The unified disagreement register in §15 maps every Round 1–2 ID (Astra used E13–E15 and Neon used E13–E17 for different topics) to one numbering.

---

## 1. Why this specification exists

The two engineering references each solve part of the problem and each fail in ways that change economic results.

- **[[projects/monte-deep-dive|Monte]] (`78067d0c`)** has the strongest packet lifecycle, signal propagation and venue-time separation. Astra's static inspection found that its simulator polls private responses around public events, derives venue-time coverage from receive-time reads, lets live market data defer scheduled clocks, partly reconstructs packet identity from timestamps, and shares clocks across batched cases. Each can change fills or signals without any change to the strategy. Monte was not compiled or executed.
- **[[projects/quantpylib-deep-dive|QuantPyLib]] (`b380ac98`)** separates exchange and client routes and four latency legs. Neon's audit, with isolated probes reproduced by Astra, found a single shared clock for exchange and receive time, a one-ahead scheduler that splits equal-time exchange events around timers, zero-latency REST reads of venue state, asynchronous re-entrancy across simulated time, asymmetric route lookahead with silent drops, and discontinuities stamped at exchange time zero.

The shared lesson: **a system can be perfectly deterministic and still economically wrong.** Acceptance must establish repeatability *and* causality. Detailed findings and source locations stay in the round files; §1.1 lists only the findings this specification answers.

### 1.1 Reference findings this specification must prevent

| # | Finding | Source | Evidence level | Answered in |
| --- | --- | --- | --- | --- |
| R1 | Simulated private responses polled around public events; a reactive order can meet a book from its future | Monte | Static inspection + constructed timing model (129 of 289 non-tied cases disagree when polling only at the next public event) | §5.2, Fixture 3 |
| R2 | Venue-time history truncated by receive-time read bounds; extending the end date changes earlier fills | Monte | Static inspection | §7.4, Fixture 9 |
| R3 | Live clocks defer to pending market data (timer starvation) | Monte | Static inspection | §5.5, Fixture 16 |
| R4 | Packet identity inferred from equal receive timestamps; recorder drains at most 256 extra frames per pass | Monte | Static inspection; needs runtime fixture | §6.1 |
| R5 | Shared batch clock resets a sibling case's previous-packet impulse | Monte | Static inspection; needs executable fixture | §6.4, Fixture 14 |
| R6 | MBO snapshot published at first ordinary record without `F_LAST` | Monte + Databento docs | Static inspection | §6.2, Fixture 10 |
| R7 | Timed 10 s hold clears incremental feed gaps | Monte | Static inspection | §11, Fixture 22 |
| R8 | Exchange and receive clocks merged onto one axis; client delivered at 100 before venue event stamped 115 | QPL | Reproduced (Astra R2 probe) | §4.4, Fixture 2 |
| R9 | One-ahead pull splits equal-time venue rows around a timer | QPL | Reproduced | §5.2 |
| R10 | Position query returns venue state 6 ms before the private notification could arrive | QPL | Reproduced | §7.3, Fixture 20 |
| R11 | Coroutine suspension lets a stale decision complete after concurrent state changes | QPL | Source inspection | §3.2 |
| R12 | Asymmetric route lookahead (1,000 vs 0) silently drops late records on one route; `tee` retention unbounded | QPL | Reproduced | §7.5 |
| R13 | Discontinuity record carries exchange time 0; dropped or sorted to epoch | QPL | Reproduced (routing) + inspection (archive rule) | §7.5, §11 |
| R14 | Cancelled sleep still advances the replay clock | QPL | Tested upstream | §5.6, Fixture 15 |
| R15 | Asynchronous sinks drop post-trade records; requests sent before action records written | Monte | Static inspection | §9.2 |

Two qualifications from Astra Round 2 apply. A constant clock offset misplaces an order on the venue timeline; it does not by itself inflate the locally measured round trip (correcting Neon Finding 1B). QuantPyLib's millisecond fill-query floor defers inclusion to the next window rather than losing fills, unless the watermark is also mishandled.

---

## 2. Scope, governing references and non-goals

### 2.1 Settled inputs (not reopened here)

- Architecture §3.4: one pure, single-threaded, synchronous `Engine::step()` core; every input is a typed `EngineInput` recorded in the unified session journal; live, shadow, backtest, DST and bug reproduction run the same `step()`.
- Architecture §§3.1, 7: distinct clock newtypes; no wall-clock calls in deterministic crates (enforced by `clippy.toml`).
- Architecture §3.4: Monte's three-phase packet lifecycle and reusable dependency bitsets.
- Accounting Rev 0.4 §5.5: every economic event carries `effective_ts_ns`, `observed_ts_ns`, `engine_seq` and `provenance`; as-observed history is never rewritten; dependent corrections replay from the latest verified ledger checkpoint strictly preceding the earliest affected event.
- Accounting Rev 0.4 §§6.3–6.5: elapsed time never proves snapshot coverage or releases a reservation; lease expiry revokes new-risk permission immediately; cancels and proven risk reduction remain operational.

### 2.2 What this specification owns

The engine/runtime boundary, clock domains, consumption sequencing, simulation scheduling and tie order, timer semantics, market-input completeness boundaries as seen by the engine, simulation coverage and prefix consistency, the journal durability boundary, checkpoint scope and the three replay modes.

### 2.3 Deferred to later components (interfaces fixed here, internals elsewhere)

| Component | What this spec requires of it |
| --- | --- |
| 3 · Reference data | Bitemporal effective and known times so the engine never learns a change before it was knowable (§5.3). |
| 4 · Capture and storage | Explicit packet and group identity; capture-location identity; consumer receive time; discontinuity records anchored on receive time and stream sequence; sealed, content-addressed segments; a block index exposing both exchange-time and receive-time bounds (§7.4). |
| 5 · Book reconstruction | Publish only at verified completeness boundaries; observable validity transitions; evidence-based gap recovery (§6.2, §11). |
| 6 · OMS | Order states, pending and ambiguous sends, send-outcome inputs, reservations under Rev 0.4 §6.3. |
| 7 · Fill modeling | Queue-position policy, book-first trade handling, L2 cross and BBA sweep behavior, self-match policy and venue tie evidence (§7.6). |
| 8 · Signal graph | Signal lifecycle scopes and allocation targets (§6.4, §10). |
| 10 · Live runtime | Ingress fairness parameters, durability tiers, watchdog (§5.5, §9.2). |

---

## 3. Engine boundary and step contract

### 3.1 Ownership

**Converged.** The engine is a state machine: identical prior state and input produce identical next state and outputs, with no unrecorded external dependency. It may be implemented as mutable Rust; purity is a property of the transition, not of the storage.

| Owned by the deterministic engine | Owned by the outer runtime or simulator |
| --- | --- |
| Strategy-visible market state and feed eligibility | Networking, decoding, signing, transmission |
| Session state | Wall-clock acquisition and waiting |
| Signal and strategy state | Durable journal I/O |
| OMS state, reservations, pending-send markers | Python execution |
| Observed ledger and valuation state (Rev 0.4) | Simulated venue state and transport lanes |
| Risk policy, latches, budget epochs | Historical data loading and ordering |
| Logical timer table and generations | Calibration of external clocks |
| Deterministic ID generation | |

The engine holds no reference to a simulated venue, socket, signer or storage writer. Every external effect leaves as a typed output; every external outcome returns as a later input. This structurally removes QuantPyLib's zero-latency venue reads (R10) and coroutine re-entrancy (R11).

### 3.2 Step signature and atomicity

**Converged (signature).**

```rust
pub fn step(
    &mut self,
    input: &InputEnvelope,
    out: &mut EngineOutputs,      // reusable, cleared per step; no per-step Vec allocation
) -> Result<StepMeta, EngineFault>;
```

This refines the architecture's `-> Vec<EngineOutput>` (alignment item in §14).

**Converged [E18] — what a failure undoes.**

- A **risk rejection is a normal output**, not a fault. It never undoes the input's observed facts.
- Only a **failed local proposal** or a **proven-unsent leg** is reversed.
- An **`EngineFault`** (invariant violation, conflicting payload hash, impossible state) publishes no ordinary executable output, stops the affected owner, retains the input for diagnosis and recovers from the last verified boundary. The outer runtime must not feed further `step()` calls into a faulted engine instance until restored or reconciled; out-of-engine emergency risk mitigation (such as `mm-watchdog` or operator cancel-all) remains operational. A whole-engine clone per step is not required.

| Input or action | State that must survive | Output |
| --- | --- | --- |
| Private buy fill +10 while a halt is active | Position +10, balanced postings, reservation transfer, halt remains | Record fill; block prohibited follow-up risk |
| Strategy proposes unauthorized new risk in the same step | All preceding facts and the rejection reason | Rejection; no executable child |
| Duplicate fill, identical economic identity and hash | Unchanged exposure and balances | Idempotent no-op |
| Same revision, conflicting hash | Conflict evidence and prior coherent ledger | `ReconciliationMismatch`; halt (Rev 0.4 §5.5) |

### 3.3 Inputs, envelopes and consumption groups

**Converged.** Every consumed input is wrapped in an envelope assigned by whichever driver feeds the engine (live runtime, simulator or journal replayer):

```rust
pub struct InputEnvelope {
    pub engine_seq: EngineSeq,        // +1 per consumed group within a session; never reused
    pub engine_ts: EngineTsNs,        // non-decreasing; may repeat
    pub group_id: ConsumptionGroupId, // the exact group consumed by this step
    pub input: EngineInput,
}
```

`EngineInput` covers, at minimum: complete market packets; private venue event groups (acks, fills, rejects, cancels, query results, margin snapshots, reconciliation results); timer firings `{timer_id, generation, scheduled_ts}`; discontinuities `{stream, reason, recv_ts, stream_seq}`; session and reference-data transitions; operator commands; external decision results, failures and timeouts; send outcomes (suppressed, aborted, ambiguous); journal-health changes. Exact enum layout is frozen with component 6 and 10 interfaces.

`EngineOutputs` carries, in emission order: order submit, cancel and replace requests; venue queries; timer schedule and cancel *descriptions* (audit only — the engine's timer table is authoritative); reconciliation requests; external decision requests; alerts; state snapshots. Every output is attributed to the `engine_seq` that produced it.

**Private-event grouping is part of the input.** `[Accepted(A), Filled(A)]` consumed together lets the strategy see a completed fill; consumed separately the strategy may react to a resting order. The journal preserves group boundaries, not just event order (Fixture 21).

### 3.4 Decision boundaries within a step

**Converged.** One step consumes exactly one group and advances `engine_seq` by one. All records in a group mutate state before any decision that depends on the group's completion. Outputs are emitted, in order, only when the step completes.

**Decision triggers [E23].**

- Each **strategy / actor subscription** declares **exactly one** decision trigger phase per input kind: complete update (Phase 1), packet end or bar close (Phase 2), timer, private group or control. Subscribing the **same actor** to both Phase 1 and Phase 2 on the same `MarketPacket` is rejected at configuration load so one strategy cannot emit self-contradictory staged intents within a single `engine_seq`.
- At most one evaluation per actor per group. Coalesce coincident triggers in the same phase, passing the complete ordered trigger set. Execute distinct actors in `(phase, StrategyId)` order with unique stable IDs. Use stable trigger ID order for the coalesced set. Each sees earlier reservations, including within a phase. Tag actor outputs with `(engine_seq, StrategyId, trigger_phase, output_ordinal)`.
- Read-only intra-packet observers (research samplers, labels) are permitted in Phase 1 strictly as non-mutating hooks; they emit no orders and change no OMS, risk or ledger state.
- Per-record decisions require individually complete, independently deliverable events configured as separate groups. A normalizer cannot split an atomic source event to satisfy a subscription (§6.2). Reject incompatible configurations.

---

## 4. Time

### 4.1 Clock domains

**Converged.** These are conceptual domains; records carry only the applicable fields, with explicit provenance and availability. No record silently substitutes one domain for another.

| Domain | Meaning | Type | Notes |
| --- | --- | --- | --- |
| Exchange time | When the venue says the event occurred | `ExchTsNs` | Optional; never filled from another clock (QPL `models.py:502` anti-pattern) |
| Provider / dispatch time | When a vendor or gateway published it | `DispTsNs` | Optional |
| Kernel time | When the host network stack received the bytes | `KernTsNs` | Provenance `Software \| Hardware` |
| Capture receive time | When our recorder had the bytes | `CaptureRecvTsNs` | Always paired with capture location (`ColoId`) |
| Consumer receive time | When the strategy runtime obtained the input | `ConsumerRecvTsNs` | Distinct newtype from capture receipt so recorder and consumer clocks cannot mix |
| Engine time | Logical time of the consumed group | `EngineTsNs` | Non-decreasing |
| Scheduled time | When a timer was due | `EngineTsNs` | Carried on `TimerFired` |
| Effective time | When an economic or reference change applies | `effective_ts_ns` | Rev 0.4 §5.5 |
| Engine sequence | Position in this engine's history | `EngineSeq` | Exact-replay order |

Why consumer time matters: a trade at exchange 10.000 ms, provider 10.120, recorder 10.240, strategy receipt 10.850 and engine consumption 11.400 supports two different experiments. A simulation may model a consumer at 10.240. Exact reproduction must preserve the 11.400 boundary and everything consumed before it.

Timestamps from different capture locations (Tokyo and Chicago recorders) cannot order observations merely because both are UTC nanoseconds. Cross-region research declares a simulated strategy location (§4.4).

### 4.2 Engine time and sequence

**Converged.**

- `engine_ts` is non-decreasing and may repeat. A regressing logical input or a missing journal sequence is a hard protocol error in replay and a fail-closed halt in live.
- `engine_seq` increments by one per consumed group within a session.
- Publisher and venue sequences are retained for continuity and duplicate detection. They never order independent producers.

### 4.3 Raw timestamp anomalies

**Converged.** Preserve the original timestamp, preserve authoritative source order, and prevent engine time from regressing. Never replace a raw timestamp in place.

| Input | Raw receipt | Engine time | Treatment |
| --- | --- | --- | --- |
| B1 | 10 | 10 | Normal |
| C1 | 10 | 10 | Deterministic tie |
| A1 | 30 | 30 | Normal |
| A2 | 5 | 30 | Regression flagged (`RecvRegressed`) and counted |

Whether A2 is still applied depends on the feed contract: a valid sequenced delta may be required; an obsolete full snapshot may be discarded; a severe anomaly may disqualify latency-sensitive simulation; a correction follows its revision semantics. A monotonic floor resolves execution order. It does not repair timestamp accuracy.

### 4.4 Simulation clock model and calibration

**Converged.**

- Every historical simulation declares a `SimulationClockModel`, hashed into the run manifest:

  ```rust
  pub enum SimulationClockModel {
      CalibratedVenueClock { calibration: QualifiedCalibrationId },     // Qualified L2/L3 microstructure
      ApproximatedVenueClock { calibration: ApproximatedCalibrationId }, // Explicitly non-qualified passive estimate
      ReceiveTimeApproximation { synthetic_md_lag: LagModelId },        // Flags run ApproximateVenueClock
      SessionBarClock,                                                  // Bar/auction/portfolio strategies
  }
  ```

- A run has **one simulation time axis**, initially the modeled strategy location's clock. Venue and remote capture clocks are mapped into it; source times and the mapping version are retained. Applying different venue-specific adjustments to the same local receipt clock is prohibited — it moves simultaneous local observations apart.
- Mapping: `offset = source reading − simulation-clock reading` at the same instant; `mapped = source − offset`.
- Start with a **frozen mapping per clock epoch**. A rolling estimator is added only if measured drift warrants it; if added, it starts from pinned state, updates only from previously available evidence, is checkpointed, and never remaps committed observations.
- `book_lead_ns` stays separate. It describes relative trade/book timing in a queue model and cannot establish absolute market-data delay.

**Clock evidence [E13] — three-tier calibration ladder and inversion rules.**

1. **`QualifiedCalibration` (independent prior evidence that bounds offset without lookahead):** Backed by either (a) PTP / documented venue-colo clock synchronization, or (b) strictly prior active RTT-bracketed probes from the same colo, where a venue acknowledgement timestamp physically bounded by local `(t_send_local, t_recv_local)` establishes `offset ∈ [t_venue_ack − t_recv_local, t_venue_ack − t_send_local]`. Pinned with evidence, validity interval, precision, offset interval `[offset_min, offset_max]`, capture site and clock epoch (epochs split at discontinuities). The probe must timestamp a causal action between send and receipt on the market feed's clock or a clock with a verified mapping to it. Bound precision, mapping error and drift through the period of use. A shared site alone proves none of these. A mapping derived from the same interval it is applied to is inadmissible.
2. Each stamp maps to an **interval** of plausible times. In a **qualified** run, an impossible causal relation (earliest plausible venue time later than latest plausible receipt minus validated minimum delay) is rejected — zero tolerance for unexplained inversions, and captured local receipts are never moved silently.
3. Use authoritative sequencing and evaluate feasible orders jointly under one consistent mapping per epoch. A two-way race needs both feasible orders. With more events, endpoint samples can miss an intermediate result. If invariance cannot be established, report sensitivity or exclude the interval from uniquely resolved claims (Fixture 2).
4. **`ApproximatedCalibration` (explicitly non-qualified discovery tier):** Permitted when qualified evidence is unavailable (e.g., passive early capture on a crypto venue). Uses strictly prior-window passive estimates (never same-day retrospective fits) with optional causal clamping (`max(t_exch_eff + d_min, t_recv)`) and mandatory clamp counts + ceiling in the manifest. Manifest marks the run non-qualified; it cannot substitute for `QualifiedCalibration`.
5. **`ReceiveTimeApproximation`** for missing or unreliable exchange stamps in a dual-view simulation. On the common axis let `r` be mapped capture time. Set synthetic venue time `v = r − lag`, with declared nonnegative capture lag. Client delivery is `r` plus any modeled nonnegative onward delay. Respect source order on both views (§7.5), preserving `v ≤ r ≤ delivery`, or reject the model for that interval. Tag the run `ApproximateVenueClock`. Record the model per stream, including any finite upper bound used for coverage (§7.4).
6. No universal microsecond tolerance is set now. Qualification measures how timing uncertainty affects the intended product and horizon. **Needs verification** per venue.

### 4.5 Live clocks

**Converged.** Live uses a monotonic duration source for elapsed time and a separately recorded mapping to civil time for session decisions. A raw wall-clock regression produces an anomaly observation, never a regressing `engine_ts`. Cross-process elapsed-time comparisons require an explicit epoch relationship.

---

## 5. Ordering and scheduling

### 5.1 Three ordering authorities

**Converged.** One decision engine, three sources of order:

| Replay mode | Ordering authority | Purpose |
| --- | --- | --- |
| Historical simulation | Declared simulator policies (§§5.2–5.4) | Evaluate a hypothetical strategy |
| Exact observed replay | Recorded `engine_seq` and consumption groups | Reproduce actual decisions bit-for-bit |
| Corrected economic replay | Economic lineage (Rev 0.4 §5.5) | Reconstruct corrected accounting |

**Counterfactual replay** — an observed session with modified logic or execution assumptions — is labeled separately: changing a decision invalidates the assumption that later private responses would have been identical.

Exact replay always follows the recorded groups, even where they differ from the simulator's tie conventions.

### 5.2 Simulation scheduler

**Converged — this closes the causal-round disagreement [E15].** Astra Round 2 dropped the per-event causal round; Neon Round 2 independently proposed priority-first ordering with a same-time hop guard. Both reach the same rule.

1. Hold one next event per ordered source, a bounded queue of generated work, and the engine's next due timer.
2. Select the highest-priority **currently eligible** item by

   ```text
   (sim_ts, class_rank, stable_source_or_lane_id, source_ordinal, unique_ordinal)
   ```

   applying the same comparison to source heads and generated work. Compute class rank including §5.4 and the §5.3 suborder within rank 7 before source ID. Timer class order follows §5.3, then stable timer class ID and timer ID (§5.6). Expose the earliest timer under that same order. Ordinals are assigned deterministically within a case.
3. Execute that transition completely. Its consequences become eligible only after it finishes. Refill a consumed source **before** the next selection (fixing QPL's one-ahead split, R9).
4. Reject scheduling into the past. Bound the depth of same-time generated consequences per causal chain. Independent archive heads and pre-existing timers start at depth zero. A same-time child, including a newly armed due timer, adds one. Advancing time resets depth. Exceeding the configured limit fails with `ZeroTimeCycleLimitExceeded` and the chain. Bound total work and queued bytes separately as resource limits (§7.5).
5. The simulator never advances any component past a time at which another component could still generate an earlier causal action. Private deliveries, venue arrivals and query results are first-class scheduled events, never polled around public events (rejecting Monte's polling, R1).

One head per ordered source is sufficient only if the source proves no earlier eligible event remains hidden. Disordered inputs require a validated time bound, an explicit progress watermark or an offline preparation pass; if that promise breaks, stop or mark the interval unusable. Heap size alone cannot prove completeness.

Consequence: with zero delay, a consequence runs before lower-ranked work at the same time (Fixture 4). With any positive delay, the consequence moves to its later time and the question disappears.

### 5.3 Equal-time tie order for independent simulated sources

Recorded ordering and protocol constraints take precedence over class rank. A single ordered lane exposes only its head. An atomic group is never split to satisfy a class preference.

**Equal-time defaults [E21].**

| Rank | Work eligible at the same simulated instant |
| ---: | --- |
| 1 | Restrictions **already known to the engine**: scheduled calendar session transitions (from `mm-refdata`), permission and lease expiries, mandatory controls already delivered (`Halt`, `Pause`, `ReducePosition`, `Flatten`, budget shrink) |
| 2 | Venue-side market events and venue status changes (including both scheduled calendar transitions and unscheduled halts/circuit breakers effective at the venue) |
| 3 | Venue requests arriving now (submit, cancel, replace, query) |
| 4 | Private deliveries, reconciliation results, risk observations and external decision results |
| 5 | Public deliveries, including newly learned unscheduled venue halts and bitemporal reference-data changes at their known time |
| 6 | Ordinary strategy clocks, bar closes and portfolio decisions |
| 7 | Soft deadlines, then discretionary operator commands with no stronger ordering evidence |

**Knowledge constraint [E21].** Scheduled exchange calendar transitions (e.g., NYSE `16:00:00 ET` close known in advance via `mm-refdata`) are known to both venue (rank 2) and engine (rank 1) at `t`. Unscheduled venue restrictions take effect at mapped `t_exch` (venue status subrank, §5.4) but become known to the engine upon the first authoritative observation (public delivery at `t_obs`, rank 5, in Fixture 8); at `mapped(t_exch) < t < t_obs` the engine may still submit and receive a venue rejection. Backdating newly learned information is prohibited (Fixture 8).

**Operator commands.** Restrictive commands already delivered rank first. Commands from one source keep their order. A command enabling trading never outruns its prerequisites. Discretionary manual orders rank last but still pass session and risk gates at that instant.

**Private before public.** Both reviewers now hold private-first as the fallback for independent ties (Neon revised its Round 1). Either order is physically possible; compare both where evidence is ambiguous (Fixture 7).

### 5.4 Equal-time venue ties

**Venue priority [E05].** Where authoritative venue sequencing is unavailable, the run declares an `EqualTimestampVenueTiePolicy`. `MarketTruthFirst` is the named baseline. For the reverse sensitivity, `InboundRequestFirst` places eligible arrivals before independent same-venue market updates at that instant. Implement this by swapping ranks 2 and 3 for those two classes on the selected venue, before comparing source IDs. Give hard venue status its own first subrank ahead of either class within the venue phase. Hard venue restrictions effective at that instant apply before requests in either case. Compare both outcomes where the race can affect results. Neither is universally conservative: trade-first can help or hurt depending on adverse selection (Fixture 6). Requests already in flight remain in the simulated venue after a local halt.

### 5.5 Live scheduling fairness

**Converged.**

- The live driver bounds market-data consumption between timer checks. Neon proposed `MAX_INGRESS_BEFORE_TIMER_CHECK = 64` packets or 250 µs. **Needs verification** by benchmark.
- Restrictive deadlines, session boundaries, permission expiries and portfolio decision timers are never deferred indefinitely behind a busy feed.
- Regardless of scheduling delay, admission synchronously checks `engine_ts ≥ lease_expiry_ts` and the calendar state at `engine_ts` on every risk-increasing intent. **An expired permission is expired even if its timer has not run.**
- During a stall, evaluate expired safety predicates immediately; record scheduled time, actual service time and missed occurrences; coalesce diagnostics where permitted; skip and report stale trading opportunities rather than emitting a burst of historical orders.

| Timer purpose | Behavior |
| --- | --- |
| Risk and permission expiry | Enforced at every admission boundary |
| Session boundary | Updates eligibility before affected decisions |
| Periodic signal clock | Fixed grid, explicit origin, declared catch-up policy |
| Portfolio rebalance | Declared cutoff and lateness policy (§8.3) |
| Bar finalization | Explicit interval and completeness rules (§8.2) |
| Diagnostics | Coalescing permitted |
| Recording rollover | Independent of market activity |

### 5.6 Logical timers

**Converged.**

- The engine owns the only authoritative timer table, keyed by `(scheduled_ts, timer_class, timer_id)`. Timer class order respects the simulator ranks in §5.3. Each registration carries an identity and a **generation**. The driver queries `next_deadline()` and delivers `TimerFired { timer_id, generation, scheduled_ts }`.
- Cancellation is eager. A cancelled registration gives the simulator no reason to advance to its time (fixing R14). A stale-generation wakeup is filtered by the driver before `engine_seq` assignment whenever possible; if already assigned an `engine_seq` and delivered to `step()`, the engine handles it as a deterministic counted no-op (never an `EngineFault`, so exact replay reproduces the identical no-op).
- Two independent deadlines sharing a time both fire unless satisfied or cancelled. Deduplication by timestamp is prohibited.
- Clocks use a fixed grid with an explicit origin. The first regular tick follows its configured start. Safety checks start at session bootstrap, before the first public packet.
- In exact replay, verify timer ID, generation and scheduled time. Fire an active registration once, only at or after its deadline. A no-op requires evidence that this exact registration was cancelled or superseded before firing. Retain that evidence while a sequenced stale wake can still arrive, including across restore. Bound this interval by draining or invalidating queued wakes before retiring evidence. An unknown, early active, mismatched or duplicate fired registration raises `ReplayCorruptionError`. Never generate a second timer stream.

---

## 6. Market input boundaries and packet lifecycle

### 6.1 Boundary vocabulary

**Converged.** These may coincide; the engine never assumes they do. A timestamp alone never establishes packet identity.

| Boundary | Meaning |
| --- | --- |
| Transport frame | Physical message or captured input |
| Source row | One normalized source record |
| Complete instrument event | Smallest coherent market-state mutation for one instrument |
| Engine packet | Explicitly recorded group delivered in one step |
| Decision boundary | Point at which a subscribed strategy may act |

Packet and group identity is preserved explicitly through capture, normalization, storage and replay (component 4 requirement).

### 6.2 Completeness assembly

**Converged.**

- Preserve every source record, including boundary-only records with no economic update (Databento `F_LAST` on a no-action row).
- Book builders may mutate private reconstruction state. Strategy-visible state publishes only at a verified completeness boundary. Completion is per instrument; an `F_LAST` cannot certify simultaneous completion across instruments.
- Assembly is bounded by records and time. Timeout or interruption emits a `Discontinuity(IncompleteTransaction)`, discards the unfinished reconstruction and requires continuity evidence or a reseed.
- An incomplete instrument never contributes a tradable mark. A timer arriving during assembly sees the last committed state with its completeness and freshness qualification, or an unavailable instrument — never a half-applied book.
- A partial refresh of a previously valid instrument needs an **observable validity transition** in the engine if it affects admission before completion. Hiding all partial state in the adapter while the engine treats the old book as current defeats the gate.
- An unfinished snapshot is never published at the first ordinary record (rejecting Monte's fallback, R6).

### 6.3 Source identity and duplicates

**Converged [E22].** Validate duplicates at the **source-defined identity and epoch** (for example `(stream, epoch, venue_seq, row_ordinal)`), preserve row ordinals, and distinguish retransmission (identical payload → counted no-op) from a conflicting payload (integrity fault). Economic revisions follow Rev 0.4 §5.5 (Fixture 11).

### 6.4 Three-phase lifecycle and signal scopes

**Converged.** Inside a market step:

1. **Apply and propagate.** Apply the complete packet; propagate the dependency graph in topological order using reusable bitsets; evaluate complete-update subscribers.
2. **Pre-reset end of packet.** Run packet-end subscribers in topological order, processing pending upstream changes through each subscriber's index first; finalize packet aggregates and event-driven bars; evaluate packet-end and bar subscribers.
3. **Cleanup.** Reset impulses, publish previous-packet values, refresh stateless derived values. No actor runs and no sampler row is emitted.

**Converged — timers are not packets (closes the Round 1 question and E08's root cause).** Each input kind resets only its own scope:

| Input | Phase 1 | Phase 2 | Phase 3 |
| --- | --- | --- | --- |
| Market packet for domain *d* | Apply to *d*; propagate dependents | *d*'s packet-end subscribers; event bars | Reset only *d*'s packet-scope impulses; publish `PreviousPacket(d)` |
| Clock tick *c* | Pulse only `TimeClock(c)` | Time-bar close if applicable; timer subscribers | Reset only `TimeClock(c)`; never touches market-packet impulses or `PreviousPacket` |
| Private group, control, session transition | Update OMS, ledger, risk, session state | Private/control/session subscribers | No impulse reset unless a dedicated scope is subscribed |

The packet domain *d* defaults to the instrument or declared market stream; a strategy may declare a wider packet group. A genuinely quiet packet within *d* may publish zero. A portfolio timer, another instrument's update or a sibling case's clock never resets *d*'s history (Fixtures 13–14).

---

## 7. Historical simulation contract

### 7.1 Two views of one record lineage

**Converged.** Each historical record has one lineage projected onto two views: the **venue view** (matching, at mapped venue time) and the **client view** (strategy delivery, at modeled consumer time). Matching state and observed state are separate. An order arriving at 9 ms meets a 3 ms book change even though the strategy sees it at 12 ms (Fixture 1). The venue never receives a request from its own past.

### 7.2 Transport lanes

**Converged with qualification [E14].** Model separate outbound submit, cancel, query, response and private-delivery paths, following QuantPyLib's latency split. Declare whether decision-to-release delay (including any modeled journal wait) is zero or modeled separately from transport. An order cannot arrive before its modeled release. Recheck any affected gates there (§9.2).

- Each lane is an actual ordering domain (for example one serialized connection within a connection epoch). FIFO delivery floors each independently sampled ready time against the lane's previous delivery: `arrive_i = max(arrive_{i−1}, send_i + delay_i)`, with a lane ordinal for ties. Serialization cost, if modeled, is reserved explicitly.
- A fast-cancel priority flag does not by itself prove a separate transport path or permission to overtake earlier bytes. A separate cancel lane requires venue evidence in `VenueCapabilities`.
- Do not impose business-event order on messages a venue actually emits in another order. A private fill can beat a REST acknowledgement; cross-lane races are allowed.
- Separate acknowledgement and fill delivery where the venue has independent channels. A single common response latency (Monte) is a baseline approximation only.

### 7.3 Queries and snapshots

**Converged.** A read can leak venue state as effectively as an early fill. Queries are scheduled venue requests: query arrival, snapshot selection at the venue at arrival time, and result delivery on a response lane. This covers position, order, fill and margin queries, reconnect queries and reconciliation.

A query result is historical evidence with explicit coverage. It never resets observed state to an older snapshot and never synthesizes a duplicate economic fill. With unknown coverage, retain uncertainty and reconcile under Rev 0.4 §6.3 (Fixture 20).

### 7.4 Coverage, run windows and prefix consistency

**Converged.** A receive-time bound on a receive-time archive cannot establish exchange-time completeness (R2).

**Prefix consistency invariant (mandatory CI).** For identical inputs, calibration, seeds and policies with adequately covered history:

```text
Run(end = T1)  ==  Prefix(Run(end = T2), T1)      for T2 > T1
```

excluding declared terminal actions (forced liquidation, end-of-run reporting). Changing chunk size, prefetch depth or replay end must not change the qualified prefix, including private reactions and bar decisions.

**Run windows** are declared separately in the manifest:

| Window | Purpose |
| --- | --- |
| `load` | Physical archive range read, including tail padding |
| `warmup` | State and signal initialization; trading disabled |
| `decision` | Strategy active |
| `venue_coverage` | Range over which matching history is certified |
| `drain` | In-flight orders and private responses after the decision window |
| `scoring` | Performance measurement |
| `label` | Research label horizon |

**Coverage rule [E24].** Prove coverage per stream on the common time axis through the last needed matching instant `T` inclusive, including any execution drain. Require a verified initial state and continuous relevant source coverage from warmup. Missing increments invoke §7.5. Verify both views and any pending deliveries crossing the start. The strategy still waits for delivery.

- `VerifiedComplete` requires a complete source interval with evidence of scope, integrity and continuity. Under calibration an excluded later block must have earliest possible mapped time strictly above `T`. For one epoch this requires `min_raw_exchange − offset_max > T` with all error included. Check all possible later blocks or a certified suffix bound. A local index alone cannot establish that missing blocks or a future late record do not exist. Missing stamps require separate evidence. A vendor completeness guarantee must cover the requested instruments, interval and channels.
- For `ReceiveTimeApproximation` a complete receive archive through `T + L` suffices when every modeled capture lag is bounded by `L` and the capture mapping is accounted for. Since `v ≥ r − L`, every modeled venue event through `T` has `r ≤ T + L`. `VerifiedComplete` here certifies only the synthetic timeline. An observed maximum or an unbounded distribution cannot supply `L`.
- `BoundedPad { bound }` uses a qualified site and stream bound `receipt ≤ mapped venue time + L`. Read through `T + L` including any remaining mapping uncertainty. No percentile default. **Needs verification** per feed.
- `UnverifiedTail { safe_through }` applies beyond the last proven point. Strict mode refuses claims there. Neither a pad nor complete coverage upgrades the clock model's precision.

**Component 4 requirement.** Every sealed `MMB1` block exposes, outside its compressed payload, `(min/max exchange time, min/max receive time, exchange-time presence mask, discontinuity count)` so the simulator can select blocks by either clock.

### 7.5 Reordering bounds and late records

**Converged.**

- Four separate limits: maximum reorder duration, maximum reorder records, maximum buffered bytes, maximum route separation between venue and client views. A time-only bound fails under bursts; a record-only bound gives different effective lateness across instruments.
- Historical simulation may use an offline deterministic preparation pass when ordering cannot be established in bounded memory. Full-history materialization is not a requirement.
- Live uses no generic cross-venue reorder buffer: direct observation order plus protocol-specific sequencing and recovery.
- Every late record has an explicit disposition. Discontinuities are anchored on receive time and stream sequence, never exchange time 0 (R13). No record is silently dropped on one view while applied on the other (R12).

**Late records [E17] — failure taxonomy and No-Silent-Drop invariant.**

| Failure | Venue simulation | Strategy visibility |
| --- | --- | --- |
| Recorded consumer transport loss, complete venue history | Matching continues, including fills on resting orders | Invalidate the affected consumer view; recover its book |
| Missing underlying incremental history | Suspend trusted matching in the interval or fail a strict run | Invalidate dependent observations until repaired |
| Simulation buffer or streaming reorder bound exhausted | Stop the affected run or use a declared offline preparation pass | Never invent a historical outage to conceal resource exhaustion |

**No-Silent-Drop Invariant:** Neither the venue view nor the client view may silently drop an archived record due to timestamp regression or streaming reorder-window overflow. In-archive disorder exceeding `max_reorder_duration` or `max_reorder_records` is classified under Row 3 (abort streaming run or require an offline deterministic preparation pass — never dropped on one view). Retain authoritative in-order regressions with raw stamps and `TimestampAnomalyFlags`. Account for each view's disposition (§4.3), including modeled consumer loss. Offline preparation preserves protocol order. If a bound breaks after affected decisions, invalidate that prefix and restart from a verified earlier boundary before claiming a repaired result.

### 7.6 Hand-off to fill modeling (component 7)

The engine conveys feed provenance (book-first vs trade-first), completeness and execution capability. Open items for component 7, recorded here so they are not lost:

- Hypothetical orders must not assume overlap with anonymous visible depth by default (QPL `BorrowedImpact`). A universal "join behind all visible size" rule is also wrong for some allocation schemes (Astra R2).
- Book-first venues must not double-decrement queue ahead when the trade print follows the book update.
- L2 updates must check crosses against resting simulated orders; BBA sweeps must check volume.
- Supported order types, negative prices, tick/lot validation and self-match policy come from `InstrumentSpec` and `VenueCapabilities`.

### 7.7 Shadow mode

**Converged.** A live shadow runner cannot read a venue event before it reaches the host. Immediate simulated feedback requires a declared observable approximation. A delayed shadow evaluation can wait for validated coverage and report its lag. The manifest preserves the distinction, and simulated exposure stays separate from live accounts. Monte's inspected shadow venue provides no market-driven fills and is not a fidelity reference.

### 7.8 Seeded randomness

**Converged.** Seeded delays are keyed by a stable logical message identity, lane epoch and draw purpose — never a global stream or queue insertion count, which would let a sibling timer move every later draw. The generator and sampling transform are pinned once selected (Neon proposed `ChaCha8Rng`). Latency samplers accept constant, empirical quantile table or seeded distributions.

---

## 8. Bars, sessions and multi-asset decisions

### 8.1 Instrument eligibility axes

**Converged.** A single `feed_valid` boolean is inadequate. Each instrument in a decision carries independent answers to:

1. Is the observation complete?
2. Is it fresh enough for this use?
3. Can it contribute to valuation?
4. Can it contribute to signal generation?
5. Can the instrument be traded now?
6. Can the portfolio's resulting risk be established?

Each carries `SessionState`, feed validity, `MarkQuality` (Rev 0.4 §6.2) and age. A strategy declares an `UnavailableInstrumentPolicy` (`SkipInstrument | HoldTargetWeight | DeferRebalance | HaltStrategy`); stale prices are never silently forward-filled into executable orders. A closed equity can contribute a qualified valuation while ineligible for trading; a missing option mark can block a portfolio risk increase even if the proposed order trades only futures (Fixture 19).

Heterogeneous venues are never floored onto a common UTC bar row (QPL `BaseAlpha` anti-pattern). Portfolio orders use the same risk → OMS → venue → accounting path as every other strategy.

### 8.2 Bars and auctions

**Converged.**

- Continuous bars are half-open: `09:30:00 ≤ event time < 09:31:00`. A trade at exchange 09:30:59.998 observed at 09:31:00.003 is late for the previous bar.
- Bar decision eligibility is a declared policy: close on known observations, wait for a bounded lateness allowance, or wait for authoritative completion evidence. Each is a different strategy.
- A late trade may correct an analytical bar; it never retroactively changes a live decision. An order generated after observing a bar close never executes against that bar's earlier high, low or opening liquidity.
- Time-based bars close on clock timers even during market silence.
- **Three separate questions:** the scheduler decides when information becomes available; the bar definition decides membership; the strategy's cutoff decides whether an observation can contribute to a decision.
- A closing auction print has its own identity and an explicit inclusion policy, separate from the continuous bar. Elapsed time alone cannot establish an official price. A decision using an auction print cannot participate in the auction that produced it. Auction flags, publication rules and order cutoffs are verified per enabled product (Fixture 17).
- A timer never manufactures broker confirmation or cash settlement; Accounting Fixture 8 still holds.

### 8.3 Portfolio cutoff policy

**Converged.** Cutoff behavior is a declared strategy policy, not an accident of scheduling:

```rust
pub enum PortfolioCutoffPolicy {
    StrictCutoff { grace_ns: DurationNs, max_lateness_ns: DurationNs, on_late: OnLate },
    LatestObservedAtService,
}
pub enum OnLate { Skip, Defer, Halt }
```

Every decision records the cutoff sequence, actual service sequence, per-instrument ages and missing-data dispositions.

**Strict cutoff [E20].**

1. The observation boundary is `B = T_cut + grace_ns`. Schedule the marker for `B`, including during silence. Grace admits observations through `B`. Service lateness is `engine_ts − B`. A marker cannot fire early. Compare times on the recorded monotonic engine axis (§4.5). Record `T_cut`, `B`, service time and disposition even on a miss.
2. A strict decision uses the **consumed** state at the sequenced marker. Freeze at the marker after the preceding complete groups and before consuming a group observed after `B` that can change the declared inputs. This includes private events, reference changes, other timers and controls. Use mapped consumer receipt for external observations and actual service time for internal triggers. A group spanning the boundary belongs on the later side. A declared feature depending on engine service time includes that time in this test. Equal-time observations count only if consumed before the marker. Historical simulation uses §5. Live records the actual order. A queued observation with an earlier stamp cannot enter the snapshot retroactively. This policy makes no completeness claim about undelivered data.
3. Never delay a safety action to satisfy a cutoff. If later data has entered the relevant state, the time comparison is unreliable, or service lateness exceeds `max_lateness_ns`, apply `on_late` even in silence. `Skip` drops this occurrence, `Defer` waits for the next declared eligible cut without replaying missed trades, and `Halt` latches the strategy. Record the boundary evidence in the sequenced input and the disposition in the output. If a relevant post-boundary group was consumed first, the engine must detect the miss even after restore. Do not reconstruct an earlier graph by filtering the current one.
4. Freeze the declared features and eligibility at the marker. Bound snapshot work and measure it under load. Slow optimization runs externally over the frozen inputs (§9.3). Recheck current eligibility and risk at admission and release. New restrictions always apply.
5. `LatestObservedAtService` uses the state actually consumed before service and records lateness from its scheduled time. Alert above the configured threshold.

---

## 9. Journal, durability and exact reproduction

### 9.1 Journal content

**Converged.** Exact replay disables external effects, consumes the verified input prefix and compares ordered outputs at each step and canonical state at recorded verification points. Stop at the first mismatch, reporting the sequence and discrepancy. The unified session journal (`MMJ1`) preserves:

| Category | Content |
| --- | --- |
| Identity | Run, session, engine, account and strategy identities |
| Consumption | `engine_seq`, input kind, `engine_ts`, consumption group boundaries |
| Market data | Normalized payload inline, or a durably resolvable immutable reference with integrity evidence |
| Time | Scheduled, observed and applied time where relevant |
| Private events | Acks, fills, fees, rejections, query results, reconciliation |
| Controls | Operator commands, authorization outcomes, deduplication IDs |
| External decisions | Python requests, results, failures and timeouts |
| Risk | Budget epochs, snapshot coverage, policy changes, admission decisions |
| Outputs | Ordered intents, requests, postings, timer changes, alerts |
| Execution | Durable intent identity, send evidence, suppressions, unresolved outcomes |
| Environment | Initial state or reproducible bootstrap, binary, config, refdata, calendar, model and numerical-policy hashes, clock mappings and durability profile |

Diagnostic traces are not recovery journals. Best-effort telemetry may drop with counted losses; recovery-critical records may not.

### 9.2 Durability boundary

**Converged.**

- No disk I/O inside `step()`. The outer runtime enforces the release rules below.
- A durable intent alone does not prove transmission; once the sender has taken a request, a later halt cannot prove it stayed local.
- Use a **single-owner atomic handoff** from `PendingRelease` to either `HandedToTransport` or `ProvenUnsentSuppressed`. At handoff recheck applicable permission epoch, halt, expiry and admission conditions using a fresh clock observation even during engine inactivity. Record the release evidence with the request identity and time. Return any decision-relevant outcome as a sequenced input. Sequence every consequential suppression, abort or ambiguity back into the engine as an input (`SendSuppressed`, `LocalSendAborted`, `SendOutcomeAmbiguous`). If proven unsent, reverse only the staged proposal; if already handed to transport, never emit `SendSuppressed` — retain exposure and let the active halt schedule cancellation upon ack (or early cancel by `cloid` where supported).
- A crash after release authorization but before a known send outcome leaves the request ambiguous: retain worst plausible exposure and reconcile before retry.
- Private economic observations and operator commands are recovery-critical even when they trigger no send. Never acknowledge durable application of an operator command before it is durable. Apply restrictive controls immediately while their write is pending.
- On journal failure: block new exposure, preserve the authenticated emergency cancel path where operationally possible, alert, and identify any interval whose effects cannot be reproduced.
- **Live inline market inputs vs. post-seal compaction:** Because live `MMB1` segments seal every 15 minutes (Architecture §6.1), live `MMJ1` **writes normalized market inputs inline** to satisfy the contiguous durable prefix at step *k*. Replacing inline market payloads with `(segment_sha256, block_idx, record_offset, length)` references is permitted only during **offline post-seal archival compaction** after both `MMB1` and `MMJ1` segments are sealed and integrity-verified. Require byte-identical reconstruction of the normalized payload, retention of the referenced segment and preservation of the consumer envelope and group boundaries. Otherwise keep inline bytes.

**Release and recovery [E19].**

1. One logical ordered session journal (`MMJ1`) with a monotonic `durable_through: EngineSeq` watermark covering inputs, grouping and outputs. Group commit is permitted. (Physical files may be split only if `durable_through` strictly covers all causing inputs and outputs contiguously.)
2. **All new wire orders**, including replacements, reducing orders and authorized flattens, require a contiguous durable prefix through the authorizing step *k*. If an intervening change invalidates authorization, suppress the pending request or require fresh admission with its own barrier. A release check can veto an existing authorization. It cannot grant a new one outside the engine.

   | Step | Journal and external state | Permitted behavior |
   | ---: | --- | --- |
   | 80 | Durable through 80 | Verified recovery prefix |
   | 81–83 | Market inputs buffered inline | Compute and stage results |
   | 84 | New order (`Submit`/`Replace`/`Flatten`) from 81–83; reservation held | No wire release until durable through 84 |
   | 85 | Halt competes with release | While persistence is pending the halt always wins. After commit use the atomic handoff above. Suppress only if proven unsent |

3. **Pure cancel** of an already-durable, owned order may leave immediately after in-memory staging and non-blocking journal enqueue. The exception creates no new executable leg. It never covers a replace. Retain all executable exposure until confirmed evidence transfers or releases it (Accounting §§6.3–6.4). After a crash, label the unverifiable tail `CrashTailUncommitted` and reconcile orders, fills, balances and positions even when no cancel survives locally. A missing open order alone proves neither cancellation nor absence of fills.
4. **Failure scope.** Pin one release durability requirement per journal before startup. The initial default requires recovery after local power interruption with intact qualified storage, including file discovery after rotation. A completed kernel write alone cannot advance that watermark. A weaker process-crash-only profile requires explicit selection, separate labeling and qualification. It cannot claim power-loss recovery. Never downgrade after a stall or error. A partial record, failed synchronization or unknown commit never authorizes release. Verify the surviving contiguous prefix on restart and start stopped. Use a fresh session identity and prevent order ID reuse across lost tails. Unattributed effects follow Accounting §3.2.
5. **Journal failure.** Keep the authenticated emergency cancel path available even on enqueue failure. Alert and mark the gap on recovery. A journal error grants no flatten authority. Any separately authorized emergency liquidation still requires Accounting §6.4 bounds, collars and recorded reasons, plus durable identity and authorization before sending. If those guarantees cannot be met, withhold the new order and escalate. This design assumes no second emergency writer.

**Needs verification.** Benchmark release latency including the barrier. Inject process termination, interrupted writes, rotation, loss of power and journal saturation for the declared profile.

**Limit of the guarantee.** Buffered, uncommitted decisions may be lost in a crash; exact reproduction covers the verified prefix. A clean session seals its final prefix. After a crash, label the missing tail and reconcile external effects before enabling new risk. Raw market capture cannot recover input interleaving, timer observations or Python replies. Surviving loss of the entire host requires durability evidence beyond a local journal.

### 9.3 External Python decisions

**External deadline [E16].**

- Record request and outcome: request ID, strategy and model version, immutable snapshot hash, cutoff sequence, deadline, policy epoch and ordered proposed intents.
- The runtime returns result, failure or timeout as a typed input. Rust re-evaluates current admission. A result is timely only while the request is pending and `engine_ts < deadline`. At or after the deadline, the first timeout or result closes a pending request as timed out exactly once, even if timer service is late. Retire the timer on any terminal outcome. Preserve a late reply for audit, count it stale and emit zero orders.
- Exact replay uses the recorded outcome and never invokes Python. A separate recomputation audit compares Python proposals before Rust gating and reports divergence; it never replaces the recorded answer (Fixture 24).

### 9.4 Checkpoints

**Converged.** Checkpoints are taken only between completed steps (after Phase 3), when impulses, pending-signal bitsets, scratch buffers and half-applied packets are empty. Contents are canonical and implementation-agnostic.

| Slice | Contents | Excluded |
| --- | --- | --- |
| Header | Schema version, `engine_seq`, `engine_ts`, config/refdata/calendar/model hashes, binary version, canonical state hash | Host paths, wall clock, PIDs |
| Accounting | Full Rev 0.4 `LedgerCheckpoint` | Derived MTM/NAV caches |
| OMS | Open orders, terminal orders within late-fill retention, fill dedup set, client-order-ID counter, pending and unresolved sends | Socket handles, retry tasks |
| Risk | Reservations, latches, flow-adjusted HWM and units, budget epochs, latest margin snapshot and coverage, rate-limit backoffs | Derived headroom scratch |
| Market and sessions | Committed books, sequence watermarks, eligibility state, session state, open partial bars, source-specific dedup state | Raw wire buffers, pre-completion fragments |
| Signals | Stateful node values keyed by content-addressed `SignalId`, warmup counters, previous-packet values | Topological indices, bitsets, stateless values |
| Strategy | Versioned canonical strategy state, PRNG state if used | Per-step scratch |
| Timers | Active registrations, generations, next ID and bounded stale-wake evidence (§5.6) | OS timer handles |
| External work | Pending request identities, owner, snapshot hash, cutoff, deadline, policy epoch and validation state (§9.3) | Python interpreter state |
| Simulation only | Venue books and orders, in-flight lane queues and last-arrival times, calibration and estimator state, random-draw counters, source cursors, buffered records, pending events, ordinals, same-time limits and causal depth | Decompressed block caches |

Preserve pending cutoff state and relevant observation boundaries. A recovery checkpoint after *K* binds to the verified journal prefix through *K* and its manifest. A simulation checkpoint binds to its run manifest and input history. If an upstream simulation assembler has incomplete state, retain the equivalent pending data or a deterministic reread point, or defer that checkpoint. Exact replay consumes the recorded complete groups.

**CI invariant:** `Replay(0..N) == Restore(checkpoint after K) + Replay(K+1..N)`, bit-for-bit on ordered outputs and canonical state, including working orders, pending timers, warm signals, stale callbacks and out-of-order accounting revisions. Exact observed replay restores engine state only; historical simulation restores engine and simulator state.

### 9.5 Accounting corrections and observed decisions

**Converged.** A dependent accounting correction never rewinds the signal graph, strategy state or past decisions. It enters current state through an explicit accounting transition at its observation `engine_seq`. Corrected replay uses the latest verified **ledger** checkpoint strictly before the earliest affected event; an engine checkpoint taken after that event cannot substitute. If recomputation cannot finish synchronously, affected risk admission stays constrained until a verified result arrives. The same rule covers trade busts, settlement corrections, corporate-action revisions and delayed assignment reports (Fixture 26).

---

## 10. Sweep isolation, determinism and performance

### 10.1 Sweep isolation

**Converged [E08].** Start with shared immutable decoded rows and pinned data. Keep book visibility, clock subscriptions, signal history, OMS, risk, accounting, simulated venues and random draws case-local. Share more only when each reader provably sees the same effective depth, order visibility, calibration and event boundaries as standalone.

```text
Result(A alone) == Result(A with B) == Result(A with C, B)
```

compared over signals, orders, fills, risk decisions and ledger outcomes (Fixture 14).

### 10.2 Determinism

- `clippy.toml` bans wall-clock calls, `HashMap`/`HashSet` and OS `libm` transcendentals in deterministic crates (architecture §7).
- No `-ffast-math`; no `-march=native` in shared builds.
- Bitwise reproduction is initially guaranteed for a pinned binary, target architecture, numerical policy and configuration. Cross-platform identity is earned by validation before it is promised.

### 10.3 Allocation targets

The architecture's allocation claim narrows to individually measured components:

| Component | Initial target |
| --- | --- |
| Pending dependency tracking | Zero steady-state allocations |
| Book update | Zero where preallocated capacity permits |
| Signal propagation | Zero for qualified built-in graphs |
| Strategy output buffering | Reusable bounded storage |
| Simulation scheduling | Bounded and measured |
| Journal serialization | Measured separately |
| Checkpoint construction | Cold-path allocation permitted |

### 10.4 Benchmarks (needs verification)

The one-million-events-per-second objective remains a target, not a claim. Workloads: single-instrument L2; bursty L3 MBO; 20-instrument L2 microstructure; multi-venue signal propagation; reactive order simulation; sparse public stream with dense private responses; multi-asset bar portfolio; exact journal replay; journal under load; large sweeps. Report separately rows, packets, complete updates and decisions per second; p50/p95/p99/p99.9 step latency; allocations and bytes per operation; peak RSS; queue high-water marks and peak buffered bytes per route; scheduled-to-service delay; decision-to-wire-eligibility delay including the durability barrier; output and state-hash equivalence. Optimizations must keep golden outputs identical.

---

## 11. Failure behavior

**Converged.** Rev 0.4 cancel and proven-risk-reduction rules continue to apply: a data failure never prevents an authenticated cancel merely because ordinary trading is suspended. Elapsed time never certifies feed repair (rejecting Monte's timed hold, R7).

| Failure | Immediate behavior | Recovery evidence |
| --- | --- | --- |
| Missing incremental update | Invalidate affected state | Sequence repair or reseed |
| Lost final delta with no following packet | Silence or explicit loss detection gates the feed | Sequence repair or reseed |
| Partial instrument event interrupted | Suppress affected decisions; discard reconstruction | Complete reconstruction |
| Raw clock regression | Preserve raw time; flag and count | Clock policy satisfied |
| Untrusted venue clock | Reject precision-dependent simulation | Valid calibration or declared approximation |
| Timer backlog | Record lateness; enforce permissions at admission | Scheduling health restored |
| Public ingress overflow | Explicit `Discontinuity(IngressOverflow)`; invalidate affected feeds | Resynchronization |
| Private input loss | Halt affected new risk | Broker reconciliation |
| Journal failure | Withhold every new wire order, including flattens, unless §9.2 identity, authorization and persistence guarantees are met; keep the authenticated cancel path | Durable journal health and reconciliation |
| Corrupted exact replay (sequence gap, backwards `engine_seq`, checksum) | Stop at first unverifiable transition | Verified replacement or earlier checkpoint |
| Unknown outbound result | Retain worst plausible exposure | Positive external evidence |
| Missing portfolio dependency | Apply declared eligibility policy | Valid observation or authorized fallback |
| Stalled external callback | Timeout input; strategy skips or halts; risk and cancel paths unaffected | New request after recovery |
| Simulation buffer exhausted | Stop run or use offline preparation | Never reported as a market outage |
| Same-time causal depth exceeded | `ZeroTimeCycleLimitExceeded` with causal chain | Model or strategy fix |

---

## 12. Worked fixtures

Times are in milliseconds unless noted. "Expected" states the required engine or simulator behavior. Fixtures 1–28 and their variants form the Revision 0.3 design acceptance set; each needs an executable implementation.

### 12.1 Causality and scheduling

#### Fixture 1 — 3/9/12 ms causal execution
| Time | Venue | Strategy-visible | Event |
| ---: | --- | --- | --- |
| 0 | Ask 100 | Ask 100 | — |
| 3 | Ask → 101 | Ask 100 | Venue change |
| 5 | Ask 101 | Ask 100 | Strategy submits buy limit 100 |
| 9 | Ask 101 | Ask 100 | Order arrives |
| 12 | Ask 101 | Ask 101 | Strategy observes change |

**Expected:** the order at 9 does not fill at 100.

#### Fixture 2 — Clock offset and calibration ambiguity
- **Inversion.** Exchange stamp 115, local receipt 100 (exchange clock ahead). Uncalibrated single-axis replay delivers to the client at 100 and lets an order arriving at 105 match the pre-event book. With calibrated offset +16 (exchange reads 115 when local reads 99), the event maps to 99, receipt at 100 leaves 1 ms delay, and the order at 105 meets the updated book.
- **Ambiguity.** Exchange stamp 100, local receipt 110:

  | Offset | Mapped venue event | One-way delay | Order arriving at local 98 meets |
  | ---: | ---: | ---: | --- |
  | +5 | 95 | 15 | Updated book |
  | −5 | 105 | 5 | Prior book |

**Expected:** if both offsets are admissible under the calibration's bounds and the fill differs, the interval is not uniquely resolved; report sensitivity or exclude. A clamp never hides this.

**Probe variant.** Send at 10, receive at 14, causal acknowledgement stamped 27. The acknowledgement clock's offset is in `[13,17]` before drift and timestamp errors. A different, unmapped feed clock remains unqualified. **Joint-order variant.** Two venue changes stamped 100 and 104 move the ask `101 → 99 → 101`. An immediate-or-cancel buy limit 100 arrives at 102. With shared offset −5 or +5 it misses, with 0 it fills. Assume later client receipts and no other liquidity. Endpoints alone cannot certify the fill.

#### Fixture 3 — Reactive cross-instrument hedge
| Time | Scheduler event | Result |
| ---: | --- | --- |
| 0 | Public A update | Submit A |
| 2 | A arrives at venue | A filled; schedule private fill |
| 3 | Private A fill | Strategy submits hedge B |
| 4 | B arrives | Hedge fills at ask 100 |
| 7 | Venue B ask 100 → 101 | — |
| 12 | Public B update | Strategy sees 101 |

**Expected:** hedge fills at 100. Inserting an unrelated clock at 5 changes nothing.

#### Fixture 4 — Zero-delay chains at one instant
Model permits zero latency. At 100: venue event E1, equal-time E2, public packet P, and a pre-existing ordinary timer.

| Eligible before selection | Selected | New work |
| --- | --- | --- |
| E1, timer | E1 | Reveal E2 |
| E2, timer | E2 | Reveal P |
| P, timer | P emits zero-delay order | Venue arrival O |
| O, timer | O matches | Private delivery F |
| F, timer | F updates position | — |
| Timer | Timer sees filled position | — |

Variant: a 16:00 bar-close timer emits a zero-delay order; arrival and fill settle before a 16:00 end-of-day deadline, which observes `Filled`. Variant: a zero-delay submit/reject loop hits `ZeroTimeCycleLimitExceeded`. This fixture tests scheduling only; whether a 16:00 decision may join a 16:00 auction is a product rule (§8.2).

With a depth limit of 1,024, 1,025 independent archive groups at one instant all run given adequate capacity. A generated chain attempting depth 1,025 fails even across checkpoint restore.

#### Fixture 5 — Equal-time packets are separate decisions
At 100, BTC precedes ETH by source ID, then the clock. BTC reserves the last unit of capacity and submits. With positive outbound delay, ETH sees the reservation and no fill. With zero outbound and private delay and an immediate match, ETH sees the position instead. Positive private delay alone allows a venue fill with the engine still pending. A modeled release wait of 2 and outbound delay of 1 put arrival at 103, provided release is still allowed at 102.

#### Fixture 6 — Cancel racing a trade at the venue
At 10: our cancel arrives; a trade would consume our resting order. **Expected:** `MarketTruthFirst` fills; `InboundRequestFirst` does not. The run declares its policy; a material difference triggers a sensitivity report.

If the venue instead closes at 10 and disallows new executions from 10 inclusive, neither ordering may execute an arriving buy at 10.

#### Fixture 7 — Private versus public at equal time
Pending buy A holds the last capacity. At 100: rejection of A and a public trigger for buy B. **Expected:** private-first releases A then admits B; public-first rejects B then releases A. Simulation uses private-first and reports the alternative where material. Exact replay follows the recorded groups.

#### Fixture 8 — Knowledge constraint on a halt
Venue halt effective 100, publicly delivered 104. **Expected:** venue rejects execution from 100; at 101 the engine may submit and then receives a rejection; the engine learns the halt at 104 if the rejection gives no authoritative status. A definitive halt notice in a private rejection at 102 gates new submissions then. A scheduled halt already known to the engine gates admission at 100.

### 12.2 Coverage, boundaries and lifecycle

#### Fixture 9 — Prefix consistency across end-date extension
Ask 100 → 101 at venue 95, received 110. Our order reaches the venue at 98. **Expected:** with qualified bound L = 20, the run ending at 100 reads venue events received through 120, and the order meets 101 in both the 100-end and 120-end runs. Without a qualified bound the tail past the last verified point is `UnverifiedTail`. Changing chunk size or prefetch depth leaves the qualified prefix unchanged.

**Exclusion test.** At `T = 100`, offset `[15,17]`, a later block with minimum exchange stamp 111 can contain a change at 94–96. Read it. Minimum 117 can still map to 100. Minimum 118 permits exclusion of that block alone. For synthetic capture lag bounded by 20, capture at 120 can still affect 100, capture at 121 cannot. A missing intermediate block defeats a completeness claim in either case.

#### Fixture 10 — Incomplete MBO event
Initial ES bid 5000.00 / ask 5000.25.

| Record | Action | `F_LAST` | Apparent ask |
| --- | --- | --- | --- |
| R1 | Remove 5000.25 | No | 5000.50 |
| R2 | Remove 5000.50 | No | 5000.75 |
| R3 | Add 5000.25 | Yes | 5000.25 |

**Expected:** no strategy evaluation or price sample at R1/R2; one publication at R3. Variants: a snapshot fragment without completion keeps ES ineligible; an NQ completion mid-assembly publishes NQ only and a strategy needing both stays gated; a no-action ES record carrying `F_LAST` closes the event; a timeout emits a discontinuity and requires reseed.

#### Fixture 11 — Multi-row message identity
Two adds share sequence 42 with row ordinals 0 and 1. **Expected:** both apply. A retransmission of row 0 with identical payload is a counted no-op; a conflicting payload is an integrity fault.

#### Fixture 12 — Timestamp regression
Feeds A: 30, 5; B: 10; C: 10. **Expected:** consumption B1, C1, A1, A2; engine time 10, 10, 30, 30; A2 keeps raw 5 and is flagged; its disposition follows the feed contract (§4.3).

Variant with authoritative sequences 10, 11 and 12 in archive order 10, 12, 11. If one route cannot buffer 12 until 11, abort or prepare offline. The repaired stream applies 10, 11, 12 once on each intact view. With proven consumer-only loss of 11, venue matching continues and the client book becomes invalid.

#### Fixture 13 — Packet lifecycle values
One packet: buy 10, sell 4. Previous packet signed quantity +3.

| Boundary | Last trade | Packet sum | Previous packet | Eligible |
| --- | ---: | ---: | ---: | --- |
| Before packet | 0 | 0 | +3 | No |
| Buy 10 | +10 | +10 | +3 | Explicit intra-packet observers only |
| Sell 4 | −4 | +6 | +3 | Complete-update subscribers |
| Packet end | −4 | +6 | +3 | Packet-end subscribers |
| Cleanup | 0 | 0 | +6 | No |

Variant with one remaining reservation slot. Actor 2 acts in Phase 1 and takes it. Actor 1 subscribes to both packet end and a coincident event-bar close in Phase 2. It evaluates once with both triggers, sees the reservation and is rejected. Actor 1 subscribing across both phases fails configuration. Splitting R1–R3 of Fixture 10 to create decisions also fails.

#### Fixture 14 — Sweep and clock isolation
Case A: trade impulse +5 at 90; next market packet at 110. Case B adds a clock tick at 100. **Expected:** A's scoped previous trade stays +5 alone, beside B, and with reversed case order; all fills and ledger hashes match.

#### Fixture 15 — Timer generations
Arm deadline D gen 4 for 100; cancel at 90; rearm D gen 5 for 120. **Expected:** a queued wakeup for gen 4 is stale and cannot fire gen 5; the simulator does not advance to 100 for it. Two independent deadlines at 120 both fire.

Restore after cancellation before a sequenced stale wake. Gen 4 at 100 produces one counted no-op. Gen 5 at 119 is early and invalid. On a separate valid branch gen 5 fires at 120 once. A second firing is corruption.

#### Fixture 16 — Live timer starvation
Portfolio decision due 10:00:00.000; market data arrives faster than consumption until 10:00:00.400. **Expected** under the benchmark service budget. The driver checks and services the timer within the declared bound, ahead of the end of the burst. Lateness is recorded. Any permission expiring at 10:00:00.000 blocks risk-increasing admission from that instant regardless of timer service.

### 12.3 Bars and portfolio decisions

#### Fixture 17 — Closing auction at the bar boundary
Session ends T = 16:00:00.000. Last continuous trade 100 at T − 2 ms; closing auction print 103 with exchange time T. Continuous bar `[15:59, T)`.

| Delivery history | Continuous close | Auction known at decision? | Strategy requiring the auction |
| --- | ---: | --- | --- |
| Auction consumed at T before timer | 100 | Yes, 103 | Evaluates with 103 |
| Timer at T, then auction at T | 100 | No | Defers or skips per policy |
| Auction received T + 8 | 100 | No | Defers until receipt or expires |

Accounting Fixture 8 still holds: a 15:00 settlement publication does not close the cycle; finalization gives +50 and carried basis 103.

#### Fixture 18 — Late portfolio timer
| `engine_seq` | Applied time | Observation |
| ---: | --- | --- |
| 41 | T − 1 | AAPL 100 |
| 42 | T + 2 | AAPL 101 |
| 43 | T + 4 | Portfolio timer scheduled for T |

**Expected** with zero grace and receipt equal to applied time. `StrictCutoff` with the boundary honored would have consumed the timer before 42 and decided on 100. Here the boundary was missed, so the engine applies `on_late` and never reconstructs 100 by timestamp filtering. `LatestObservedAtService` decides on 101 and records 4 ms lateness.

For `T_cut = 100`, grace 2 and maximum service lateness 3, the marker is due at 102. Each row starts with AAPL 100 at 99 and position 0.

| State of ingress at marker | Service | Expected with `on_late = Skip` |
| --- | ---: | --- |
| Price 101 received and consumed at 102 | 102 | Freeze 101 |
| No further updates | 105 | Freeze 100 at the lateness limit |
| No further updates | 106 | Skip, lateness 4 |
| Private fill observed at 103, position now +1 and part of the features | 104 | Preserve +1, skip the missed cut |
| Price 101 received at 102 but still queued at the marker | 102 | Freeze 100, then consume 101 |

In all variants normal freshness checks still apply. A halt after freezing blocks new risk even when optimization returns a timely buy.

#### Fixture 19 — Asynchronous multi-asset eligibility
At 16:00:00 ET: AAPL observed 15:59:59.980 (trading), ES 15:59:59.995 (trading), BTC 15:59:59.999, a European equity closed with a valid official close, an equity option with no quote. **Expected:** the European equity contributes valuation but is not tradable; the missing option mark blocks any portfolio risk increase even if the order trades only ES; the strategy's `UnavailableInstrumentPolicy` is applied and recorded.

### 12.4 Private events, durability and replay

#### Fixture 20 — Position query racing a fill
| Time | Event | Venue position | Observed position | Expected |
| ---: | --- | ---: | ---: | --- |
| 1 | Query sent | 0 | 0 | Schedule arrival |
| 3 | Venue snapshots Q | 0 | 0 | Freeze response at 0, coverage through 3 |
| 4 | Buy fills | +1 | 0 | Schedule private delivery |
| 6 | Fill delivered | +1 | +1 | Post once; update reservation |
| 8 | Q delivered | +1 | +1 | Keep Q as evidence; no reset |

Variant: snapshot beats the fill; no duplicate fill is synthesized. Variant: QPL-style direct read at 60.000 s of a fill delivered at 60.006 s is impossible by construction.

#### Fixture 21 — Private consumption groups
Live consumes `[Accepted(A), Filled(A)]` as one group. **Expected:** strategy sees the fill; exact replay reproduces the single group; replay that splits it fails verification.

#### Fixture 22 — Incremental gap and timed recovery
Sequence 100 (ask 101 qty 50) received; 101 (remove ask 101) lost; 102–500 received. **Expected:** the book stays invalid until sequence repair or reseed; ten seconds of further updates do not certify it.

#### Fixture 23 — Durability barrier
Use steps 80–85 of §9.2. Test each branch independently.

| Condition | Required result |
| --- | --- |
| Halt before commit or before transport takes ownership | No send, inject `SendSuppressed`, reverse only the staged proposal |
| Transport wins after commit, then halt | No suppression, retain exposure and attempt cancellation |
| `ENOSPC` before release of a pending new order | Send nothing, signal `LocalSendAborted` if proven unsent, latch `Stopped`, keep emergency cancellation available |
| Submit, replace or flatten at 84, written through 84 but power-loss durable through 80 | Under the default profile hold all three, even with a fresh permission |
| Commit finishes after lease expiry with no further engine input | Suppress pending new risk |
| Cancel of an existing durable order during the same stall | May release immediately. No reservation release on intent |

**Crash race.** At durable step 80 a buy for 10 rests, position zero. Cancel at 81, crash before 81 commits. Reproduce through 80 only. Reconciliation showing fill 4 and confirmed cancellation of 6 yields position +4, zero working and zero remaining order reservation. A full fill yields +10. With unresolved evidence retain worst plausible exposure and block new risk. Never infer a terminal outcome from the missing tail.

#### Fixture 24 — Late external decision
Request R at `engine_seq` 90; halt at 91; R times out at 92; Python returns a buy at 93. **Expected:** reply preserved as stale; zero orders; exact replay reproduces the outcome without invoking Python. Variant: Python returns at 92 *before* timeout (95) while halt at 91 already advanced `policy_epoch` → Rust re-evaluates admission, rejects the risk-increasing proposal, clears R, and eagerly cancels the 95 timeout.

Deadline variant with no halt. Freeze immediately before the deadline and restore. A result serviced at 95 against deadline 95 produces one timeout and no orders in either arrival order with the timer. A result serviced at 94 receives normal admission checks.

#### Fixture 25 — Risk rejection preserves observations
As in §3.2: fill +10 during a halt is recorded; the proposed follow-up is rejected; duplicates are idempotent; a conflicting hash halts.

#### Fixture 26 — Accounting correction without decision rewind (Accounting Fixture 18)
T1 acquire 0.20 BNB; T2 pay 0.10 BNB fee; T3 acquire 0.10 BNB; T4 sell 0.10 BNB realizing 20; T5 fee revised to 0.05 BNB. **Expected:** exact replay reproduces decisions T1–T4 on original information; the correction is appended at T5 giving remaining basis 87, realized gain 22, inventory 0.15 BNB; no strategy or signal state rewinds.

#### Fixture 27 — Checkpoint equivalence
Restore immediately before a fill, a timer collision, a stale callback and a correction, with working orders, pending timers, warm signals and out-of-order revisions. **Expected:** identical ordered outputs and canonical state at every later comparison point.

After offline compaction, replay must reproduce the same groups, consumer timestamps, outputs and state. A missing segment, altered group or changed output stops verification at the first affected step. A checkpoint from another journal prefix must fail before resumption.

#### Fixture 28 — Independent saturation
Saturate the journal writer, ingress queue and timer queue separately. **Expected:** bounded memory, observable failure, no unauthorized release, no false exact-replay claim.

---

## 13. Implementation and evidence checklist

Before freezing `mm-engine`, `mm-sim` and `MMJ1` types:

- [x] Obtain mutual acceptance of the same revision after reviewing §15 (Revision 0.3 accepted by Astra 6.3 and Gemini 4 Neon, 2026-12-12).
- [ ] Implement Fixtures 1–28 as golden tests; run each twice for identity and across checkpoint restore.
- [ ] Reproduce the Monte source-derived counterexamples (R1, R4, R5) against a compiled reference, or record why not.
- [ ] Qualify per-venue clock calibration evidence and inversion sensitivity (§4.4).
- [ ] Qualify venue coverage bounds per venue and capture site (§7.4).
- [ ] Benchmark ingress fairness parameters and the durability barrier on target hosts (§5.5, §9.2).
- [ ] Confirm whether any venue provides an independent cancel transport path (§7.2).
- [ ] Run the benchmark workloads in §10.4 with allocation and equivalence reporting.

---

## 14. Cross-component and blueprint alignment

Once a revision is accepted, align [[projects/mm-v05/mm-v05-architecture|the blueprint]]:

- §3.4: `step()` signature becomes the reusable output-buffer form (§3.2); the equal-time rule "drain clocks before t, packets at t, clocks then deadlines" is extended by the full tie table (§5.3).
- §3.1: clock types — reconcile `EventTsNs` (blueprint) with `EngineTsNs` (this spec), split `RecvTsNs` into `CaptureRecvTsNs` and `ConsumerRecvTsNs`, and add `DispTsNs`.
- §3.2: `MMJ1` content and the durability boundary (§9); `MMB1` dual-clock block index (§7.4).
- §7: add prefix consistency, sweep isolation and checkpoint-equivalence CI invariants.
- §10 "Causality" checklist: point to this spec's fixtures.

Component requirements recorded in §2.3 move into components 3–10 as each is specified.

---

## 15. Review, disagreement log and completion

Destin requires both reviewers to accept the same revision before this specification is implementation-ready. Agreement on direction is insufficient. Design agreement does not authorize implementation, deployment or trading.

| Reviewer | Revision accepted | Disposition | Outstanding |
| --- | --- | --- | --- |
| Astra 6.3 | Rev 0.3 (2026-12-12) | Accepted Revision 0.3 in [[projects/mm-v05/event-engine/astra-round-3|Astra Round 3]] | None for design sign-off |
| Gemini 4 Neon | Rev 0.3 (2026-12-12) | Accepted Revision 0.3 in [[projects/mm-v05/event-engine/neon-round-4|Neon Round 4]] | None for design sign-off |

### Final design review of Revision 0.3 · 2026-12-12

Both reviewers accepted the exact same revision (Revision 0.3; pre-signoff `SHA-256: 2d8531471aceb1cec30966824211c53dba506ac5841fb94e83f046acd9336021`). Neon independently verified all 11 Revision 0.3 amendments (`E05`, `E11`, `E13`, `E15–E17`, `E19–E21`, `E23`, `E24`), including the mapped block-exclusion inequality (`min_raw − offset_max > T`), RTT probe clock-domain scope, two-change joint-order interior fill (`offset ∈ [−2, 2)`), `StrictCutoff` grace/lateness/contamination boundaries, pure-cancel crash reconciliation outcomes, and emergency flatten containment under Accounting Rev 0.4 §§6.3–6.4. Implementation, fixtures, venue qualification and benchmarks in §13 and blueprint alignment in §14 remain open.

### 15.1 Unified register

A and N refer to the original Astra and Neon round IDs. All 24 register items are resolved and accepted under Revision 0.3.

| ID | Topic | Round IDs | Astra 0.3 | Neon 0.3 | Section | Status |
| --- | --- | --- | --- | --- | --- | --- |
| E01 | Independent scheduling of private responses, venue arrivals, queries | A-E01, N-E01 | Required; extended to queries | Accepted Rev 0.3 | §5.2, §7.3 | Accepted |
| E02 | Live vs historical scheduling | A-E02, N-E02 | Shared engine; recorded groups for exact replay | Accepted Rev 0.3 | §5.1 | Accepted |
| E03 | Explicit packet boundaries | A-E03, N-E03 | Per-instrument completion across frames | Accepted Rev 0.3 | §6.1–6.2 | Accepted |
| E04 | Restrictions before ordinary timers | A-E04, N-E04 | Known restrictions first | Accepted Rev 0.3 | §5.3 | Accepted |
| E05 | Venue market vs request ties | A-E05, N-E05 | Keep market-first baseline and sensitivity within hard venue restrictions | Accepted Rev 0.3 | §5.4 | Accepted |
| E06 | Timestamp clamping | A-E06, N-E06 | Only as declared approximation | Accepted Rev 0.3 | §4.3 | Accepted |
| E07 | Venue coverage and prefix consistency | A-E07, N-E07 | Qualified bound or verified interval | Accepted Rev 0.3 | §7.4 | Accepted |
| E08 | Sweep isolation | A-E08, N-E08 | Shared decode; prove before sharing | Accepted Rev 0.3 | §6.4, §10.1 | Accepted |
| E09 | Corrections never rewind decisions | A-E09, N-E09 | Rev 0.4 | Rev 0.4 | §9.5 | Settled |
| E10 | No elapsed-time gap recovery | A-E10, N-E10 | Evidence-based | Evidence-based | §11 | Settled |
| E11 | Engine-owned timers | A-E11, N-E11 | Validate due time and restore stale-wake evidence | Accepted Rev 0.3 | §5.6 | Accepted |
| E12 | Trigger semantics and scoped cleanup | A-E12, N-E12 | One group per step; scoped `PreviousPacket` | Accepted Rev 0.3 | §6.4 | Accepted |
| E13 | Clock calibration and inversions | N-E13, A §3 | Require applicable clock evidence and jointly feasible timing | Accepted Rev 0.3 | §4.4 | Accepted |
| E14 | Transport lane FIFO | N-E14, A §5.1 | Actual ordering domain; fast-cancel needs evidence | Accepted Rev 0.3 | §7.2 | Accepted |
| E15 | Causal round vs priority-first | N-E15, A §4.1 | Keep eligible-first, separate chain depth from burst size and count local reservations | Accepted Rev 0.3 | §5.2 | Accepted |
| E16 | External Python reproduction | N-E16, A-E15 | Enforce deadline at consumption and restore validation state | Accepted Rev 0.3 | §9.3 | Accepted |
| E17 | Late records and failure symmetry | N-E17, A §5.2 | Account for both dispositions, preserve actual consumer loss | Accepted Rev 0.3 | §7.5 | Accepted |
| E18 | Rollback scope | A-E13 | Preserve facts and contain faults | Accepted Rev 0.3 | §3.2 | Accepted |
| E19 | Durability boundary & cancel timing | A-E14, N Q8 | Immediate pure cancel, reconcile actual outcomes, qualify durability, preserve emergency controls | Accepted Rev 0.3 | §7.2, §9.2 | Accepted |
| E20 | Strict portfolio cutoff mechanism | N Q4, A §6.3 | Sequence the consumed state at grace expiry and enforce maximum lateness | Accepted Rev 0.3 | §8.3 | Accepted |
| E21 | Knowledge constraint on rank-1 restrictions | A §4.2, N rank 0 | First authoritative knowledge, hard venue status precedes tie policy | Accepted Rev 0.3 | §5.3 | Accepted |
| E22 | Market-row duplicate identity | A §6.1, N R1 §3.10 | Source-defined identity + row ordinal | Accepted Rev 0.3 | §6.3 | Accepted |
| E23 | Decision boundaries per step | N Q3, A §6.1 | One evaluation per actor and group, preserve atomic events | Accepted Rev 0.3 | §3.4 | Accepted |
| E24 | Default coverage pad | N Q5 | Map block bounds, require complete source scope and bounded synthetic lag | Accepted Rev 0.3 | §7.4 | Accepted |

### 15.2 Revision history

**Revision 0.2 (Gemini 4 Neon, 2026-12-12):**
1. **§3.2 (`E18`), §5.3 (`E21`), §6.3 (`E22`):** Accepted Astra's Rev 0.1 positions; added `EngineFault` containment rule and explicit scheduled-calendar vs. unscheduled-halt split.
2. **§3.4 (`E23`):** Prohibited subscribing the **same actor** to both Phase 1 and Phase 2 on one `MarketPacket` (rejected at config load) while preserving deterministic `(phase, StrategyId)` ordering for distinct co-hosted actors.
3. **§4.1 & §14:** Split `RecvTsNs` into `CaptureRecvTsNs` (paired with `ColoId`) and `ConsumerRecvTsNs`.
4. **§4.4 (`E13`):** Formalized the 3-tier calibration ladder — adding strictly prior active RTT-bracketed probes (`[t_venue_ack − t_recv_local, t_venue_ack − t_send_local]`) as admissible `QualifiedCalibration` evidence alongside PTP, and separating `ApproximatedVenueClock` (explicitly non-qualified) from `ReceiveTimeApproximation`.
5. **§5.6 (`E11`):** Clarified stale timer generation handling (driver pre-filter or deterministic counted no-op in `step()`, vs. unknown/duplicate active generation = `ReplayCorruptionError`).
6. **§7.4 (`E24`):** Accepted removal of the `5 × p99` default pad; specified exact `L = max_synthetic_md_lag` coverage under `ReceiveTimeApproximation` and vendor-certified complete archives under `VerifiedComplete`.
7. **§7.5 (`E17`):** Accepted Astra's 3-class failure taxonomy and added the **No-Silent-Drop Invariant** closing streaming reorder-window overflow.
8. **§8.3 (`E20`):** Accepted sequenced cutoff marker + frozen snapshot + `OnLate::{Skip, Defer, Halt}` and clarified why synchronous snapshot freezing does not starve sibling strategies.
9. **§9.2 (`E19`) & §12.4 (Fixture 23–24):** Adopted Astra's single logical contiguous durable prefix for all **new** wire orders (including normal-operation `AuthorizedFlatten` / `RiskReducing` new orders); allowed **`Cancel` of an already-durable `cloid`** to release immediately with explicit `CrashTailUncommitted` reconciliation; added the single-owner atomic handoff boundary for Step 85; fixed live `MMJ1` to write normalized market inputs **inline** (restricting `MMB1` references to offline post-seal compaction); added pre-timeout `policy_epoch` rejection variant to Fixture 24.

**Revision 0.3 (Astra 6.3, 2026-12-12)**

| Items | Change since 0.2 | Discriminating fixtures |
| --- | --- | --- |
| E13, E17, E24 | Clock applicability, admissible mappings, suffix exclusion and explicit loss | 2, 9, 12 |
| E05, E15, E21 | Venue restrictions, causal depth and immediate local reservations | 4–6, 8 |
| E11, E16 | Registration evidence, external expiry, checkpoint and replay verification | 15, 24, 27 |
| E20, E23 | Observation cut, service limit, actor coalescing and atomic groups | 10, 13, 18 |
| E19 | Decision-to-release delay (§7.2), failure scope, pure cancel race, emergency authority, inline fidelity | 5, 23, 27–28 |

**Completion** — Mutually accepted at Revision 0.3 by Astra 6.3 ([[projects/mm-v05/event-engine/astra-round-3|Astra Round 3]]) and Gemini 4 Neon ([[projects/mm-v05/event-engine/neon-round-4|Neon Round 4]]). Open implementation/evidence gates remain tracked in §13 and blueprint alignment in §14.

**Editorial note (2026-12-12, after mutual acceptance; no normative change):** Removed a stale header sentence saying Revision 0.3 still awaited Neon's review. Aligned the §11 "Journal failure" row with §9.2, as Neon noted in [[projects/mm-v05/event-engine/neon-round-4|Round 4]] §2. The file hash therefore differs from the accepted hash `2d853147…`.
