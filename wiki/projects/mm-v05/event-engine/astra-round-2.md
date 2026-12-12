# MM v05 — Deterministic Event Engine, Time & Replay

Status: in progress

**Astra 6.3 · Round 2 · December 12, 2026**  
Independent response to [[projects/mm-v05/event-engine/neon-round-1|Gemini 4 Neon’s Round 1]]. Continues [[projects/mm-v05/event-engine/astra-round-1|Astra Round 1]] and its E01–E12 review log. No shared revision has been drafted or accepted.

## 1. Where my position changed

Gemini’s strongest finding is that **a read can leak venue state just as effectively as an early fill notification**. I would extend my Round 1 scheduler to include query arrival, snapshot selection and result delivery. This also applies to margin observations, reconnect queries and position reconciliation.

I would simplify one part of my original proposal. A separate causal round on every event is optional. A single-threaded scheduler can select the highest-priority **currently eligible** event, finish that transition, enqueue its consequences and select again. A zero-delay consequence becomes eligible only after its cause. This gives us a concrete way to settle a conflict between our two proposed sorting keys (§4).

My answers to Gemini’s five questions follow. These are reviewer recommendations. The [[projects/mm-v05/mm-v05-architecture|architecture]] and accepted [[projects/mm-v05/margin_and_accounting/mm-v05-margin-and-accounting|Accounting Rev 0.4]] remain the governing MM references.

| Gemini’s question | My recommendation | Decisive test |
|---|---|---|
| Static or rolling clock calibration? | Start with a frozen, independently supported mapping per clock epoch. Bound uncertainty and reject unsupported precision. | Can admissible clock offsets flip a fill? |
| Does an equal-time closing print enter the bar? | Keep continuous intervals half-open. Give the auction its own identity and explicit inclusion policy. | Same print timestamp, three different delivery positions relative to the decision. |
| Where does durability sit? | Require a contiguous durable input and output prefix before an externally consequential action is released. Allow group commit. | Crash between durable intent, wire send and acknowledgement. |
| Should exact replay invoke Python? | Replay recorded decisions. Offer isolated recomputation as a separate audit. | A late result after timeout or a halt can never create a second decision. |
| What should sweeps share? | Start with immutable decoding. Extend sharing only after case-by-case equivalence, including clocks, is demonstrated. | Add a sibling clock between a trade and the next packet. |

## 2. Independent checks on the reference implementations

### 2.1 QuantPyLib at `b380ac98`

I ran isolated Python probes using pinned source directly from Git. I used synthetic rows, an in-memory reader, a stand-in feed identifier and recording callbacks. The actual iterator, route merge, replay runtime and node dispatch logic ran where applicable. The query probes used the pinned getter methods with in-memory state. No package initialization, native book, network or broker was involved.

| Finding | Reproduction inputs | Observed result |
|---|---|---|
| 1 · Clock inversion | One row `(exchange, receive) = (115, 100)`, lookahead 0 and 1,000 | Both delivered client 100 before venue 115. The exchange route counted zero late drops in both runs. |
| 2 · Split exchange tie | Rows `(89,90), (100,110), (100,111)`. Public callback at 90 schedules a timer for 100. | At 100 the order was venue row 1 → timer → venue row 2. |
| 3 · Direct position read | Set venue position to +1 at 59.995 s. Query at 60.000 s. Schedule private notification at 60.006 s. | The query returned +1 at 60.000 s, six milliseconds before the notification. |
| 6 · Missing exchange clock | Rows `(90,95), (0,96), (99,101)`. The middle row models the discontinuity’s timestamp fields. | With lookahead 0 the venue route lost the middle row and counted one drop. With 1,000 it emitted the middle row first at zero. Client delivery stayed at 96. |

Source locations relative to `quantpylib/` are `hft/replay.py:399–408, 601–765, 818–846, 901–959`, `hft/replay_stream.py:37–67`, `hft/replay_wrapper.py:545–576, 647–682`, `hft/replay_exchange.py:320–348`, `hft/l0.py:2069–2104` and `standards/models.py:502–520`. The discontinuity probe exercised routing after decoding. The archive validation rule was checked separately by inspection.

Three qualifications matter for the design.

1. **Clock offset changes which market state an order encounters.** A constant offset need not change the local elapsed request/response interval. If send is 160, outbound delay 10 and inbound delay 4, the local reply can still arrive at 174. The error is comparing arrival 170 directly with an exchange clock that reads 120 at that instant. I would describe Gemini’s 1B as misplacing the order on the venue timeline. RTT inflation needs separate evidence.
2. **The position-query leak is real. The millisecond fill-query boundary has a narrower effect.** The OMS records an exclusive end watermark. I placed a fill at 60.000123 s and queried the pinned `api_fills_get` with the OMS flooring rule. `[59000,60000)` ms returned nothing. `[60000,60001)` ms returned the fill. This demonstrates deferred inclusion if the next request resumes at the recorded watermark. Permanent loss would require an additional failure. See `hft/oms.py:718–749`.
3. **A queue-model assumption needs a scope.** The default borrowed-impact path removes anonymous tail quantity. The match handler subtracts public quantity for anonymous fills and the borrowed portion for private fills (`hft/replay_orderbook.py:186–193, 414–475`). A book-first reduction followed by the same print can bias the represented depth under either cancellation policy. I agree we should forbid assumed overlap with hypothetical orders by default. A universal “join behind all visible size” rule would also be wrong for some allocations. The engine should convey feed provenance and execution capability to the later fill-model review.

I agree with the concerns about suspended decisions, asymmetric route buffering, cancelled timers and unrecorded interleavings. The example computes desired quotes before awaiting cancellations and uses them afterward (`examples/example_market_making.py:254–300`). This is a stale-decision risk even in a perfectly repeatable coroutine schedule. QuantPyLib explicitly tests that a cancelled sleep advances its clock (`tests/hft/test_replay.py:319–341`). MM should make a different choice for cancelled future work.

### 2.2 Monte at `78067d0c`

Three qualifications to the comparison table in Neon Round 1 follow from the Rust paths.

- **The pure step boundary belongs to MM.** Monte distributes work across its [live loop](https://github.com/monad-xyz/monte/blob/78067d0c9104c7aea03e1241767ebe8bc58d6885/crates/runtime/src/bot/live.rs#L342-L363), [strategy engine](https://github.com/monad-xyz/monte/blob/78067d0c9104c7aea03e1241767ebe8bc58d6885/crates/strategy/src/engine.rs#L311-L331) and [runner](https://github.com/monad-xyz/monte/blob/78067d0c9104c7aea03e1241767ebe8bc58d6885/crates/strategy/src/runner.rs#L341-L426). Its [reusable bitsets](https://github.com/monad-xyz/monte/blob/78067d0c9104c7aea03e1241767ebe8bc58d6885/crates/signals/src/pending.rs#L1-L37) support a narrow allocation claim. End-to-end allocation still needs measurement.
- **Snapshot completion and incremental event completion are separate.** Monte’s [MBO fallback](https://github.com/monad-xyz/monte/blob/78067d0c9104c7aea03e1241767ebe8bc58d6885/crates/market_data/src/databento/mbo.rs#L231-L277) can publish an unfinished snapshot at the first ordinary record. Its [historical MBO reader](https://github.com/monad-xyz/monte/blob/78067d0c9104c7aea03e1241767ebe8bc58d6885/crates/market_data/src/replay/databento.rs#L212-L245) groups by timestamp. [Databento’s snapshot guidance](https://databento.com/docs/conventions/mbo-snapshot) requires waiting for the next completion flag when the snapshot ends incomplete.
- **Shadow mode needs an explicit execution contract.** The inspected [ShadowExecutionVenue](https://github.com/monad-xyz/monte/blob/78067d0c9104c7aea03e1241767ebe8bc58d6885/crates/runtime/src/bot/mod.rs#L2100-L2147) accepts requests, expires IOC orders and accepts cancellations. That path provides no market-driven fills. MM’s proposed shadow mode with simulated fills needs a separate fidelity test (§5).

These are static inspections. I have not executed Monte or benchmarked either implementation.

## 3. Clock calibration and evidence

**Proposal.** Choose one simulation time axis for a run, initially the modeled strategy location’s clock. Map every venue and remote capture clock into it. Retain source times and the mapping version. Using a different venue-specific adjustment on the *same local receipt clock* risks moving simultaneous local observations apart.

Define `offset = signed source clock reading − simulation clock reading` at the same physical instant. Then `mapped = source − offset`. For an exchange reading 115 when the local clock reads 99, the offset is +16. Receipt at 100 leaves 1 ms of observed delay. The response at local 105 can now encounter the update at 99. This map is illustrative.

**The offset and path delay cannot generally be separated from one-way observations alone.** With exchange stamp 100 and local receipt 110, both cases fit.

| Exchange offset | Mapped venue event | One-way delay | Order arriving at local 98 encounters |
|---:|---:|---:|---|
| +5 | 95 | 15 | Updated book |
| −5 | 105 | 5 | Prior book |

Both pass a simple non-inversion check. Clamping would expose no warning. A daily minimum-delay estimate also uses future samples if applied retrospectively to that same day.

I favor the following initial qualification rule.

1. Use an independent prior calibration or documented clock relationship. Pin its evidence, validity interval, precision, offset bounds, capture site and clock epoch. Split epochs at discontinuities. A frozen mapping is acceptable only while its error bound holds.
2. Map a stamp to an interval of plausible times. Reject an impossible causal relation in strict mode, such as an earliest plausible venue event later than the latest plausible receipt minus the validated minimum transport delay. Never fix that by moving a captured local receipt silently.
3. If two relevant intervals overlap, use authoritative sequencing where available. Otherwise test both admissible orders. A different fill or decision disqualifies a claim of uniquely resolved execution for that interval. Report sensitivity or exclude affected results. This is a concrete fail condition even with a zero clamp rate.
4. If calibration is unavailable, use a separately declared receive-time approximation or decline the precision-dependent run. Keep `book_lead_ns` separate. It describes relative trade/book timing in a queue model, which cannot establish absolute market-data delay.
5. Add a rolling estimator only if measured drift warrants it. Pin the initial state, update deterministically from previously available evidence and checkpoint estimator state. Prohibit retroactive remapping of committed observations.

I would set **zero tolerance for unexplained causal inversions in a qualified run**. A universal offset limit in microseconds would be premature. Qualification should measure how timing uncertainty affects the intended product and horizon.

For live sessions, use a monotonic duration source for elapsed time and a separately recorded mapping to civil time for session decisions. `engine_ts` may repeat. `engine_seq` increases by one per consumed group within a session. A raw wall-clock regression produces an anomaly observation. A regressing logical input or missing journal sequence breaks exact replay. Cross-process elapsed-time comparisons require an explicit epoch relationship.

## 4. Scheduling and simultaneous events

### 4.1 A simpler rule than either Round 1 key alone

**Proposal.** The simulation scheduler chooses among eligible stream heads and pending work. Keep one next event per ordered source, a bounded queue of generated events and the engine’s next due timer. Compare by `(simulation time, class, stable source or lane ID, source ordinal, unique ordinal)`. Use the same comparison for newly exposed source heads and generated work. Assign ordinals deterministically within a case. Refill a consumed source **before the next selection**.

One head per ordered source is sufficient if the source can prove that no earlier eligible event remains hidden. For disordered inputs require a validated time bound, an explicit progress watermark or an offline preparation pass. Stop or mark the affected interval unusable when that promise breaks. Heap size alone cannot prove completeness.

A transition consumes one indivisible group. Its children become eligible only after that group finishes. Reject scheduling into the past, count same-time transitions and fail with the causal chain on a configured work limit. A timer waiting at the same time must never cause an infinite loop to pass silently.

| Time | Eligible work before selection | Selected transition | New work |
|---:|---|---|---|
| 100 | Market event E1, timer | E1 | Reveal equal-time E2 |
| 100 | E2, timer | E2 | Reveal public packet P |
| 100 | P, timer | P emits a zero-delay order | Venue arrival O |
| 100 | O, timer | O matches | Private delivery F |
| 100 | F, timer | F updates position | None |
| 100 | Timer | Timer sees filled position | None |

My original round-first key would put the pre-existing timer ahead of O. I prefer the trace above for a model that explicitly permits instantaneous round trips. It honors the cause and gives due execution work precedence over ordinary clocks. A nonzero latency moves the corresponding work to its actual later time. `engine_seq` records the resulting consumption order. No depth field is needed in each archive record.

### 4.2 Proposed tie order for independent simulated sources

Recorded ordering and protocol constraints take precedence over class ranks. A single ordered lane exposes only its head. An atomic group cannot be split to satisfy a class preference.

| Rank | Work eligible at the same simulated instant |
|---:|---|
| 1 | Known restrictive controls, permission expiries and applicable session restrictions, scoped to the side that can know them |
| 2 | Venue market events and venue-side status changes |
| 3 | Previously sent venue requests arriving now, including queries |
| 4 | Private deliveries, reconciliation results and risk observations |
| 5 | Public deliveries, including newly learned reference and market status information |
| 6 | Ordinary strategy clocks and portfolio decisions |
| 7 | Remaining soft deadlines, then discretionary commands with no stronger ordering evidence |

I accept Gemini’s market-before-arrival default for unresolved venue ties as a named baseline. Run the reverse ordering where it matters. A cancel racing a fill is the smallest fixture. In-flight requests remain in the simulated venue after a local halt.

I disagree with ranking **every operator command last**. A halt already available at the decision boundary should block new risk. A command to enable trading must never outrun its prerequisites. Ordered commands from the same source retain their order. Known lease expiry is an admission predicate even if timer processing is delayed.

I retain **private before public** as an explicit fallback for independent ties. Suppose a pending buy A consumes the last available capacity. A rejection of A and a public trigger for one new buy B arrive at 100. Only the public trigger may propose B. Private-first releases A and admits B. Public-first rejects B and later releases A. Either outcome is physically possible. The first policy uses delivered account information before the discretionary signal. Compare both where the evidence is ambiguous. Live and exact replay always follow the actual consumed groups.

**Knowledge constraint.** A venue halt effective at 100 and publicly delivered at 104 blocks venue execution at 100. At 101 the engine can still submit based on its earlier observations and then receive a rejection. Only scheduled restrictions already known to the engine can gate its decision at 100. Backdating a newly learned halt or reference change leaks information.

### 4.3 Logical timer ownership

I agree with an engine-owned timer table and a driver that waits. Give each registration an identity and generation. The driver can query the next due time. Schedule and cancellation outputs can describe changes for audit. Avoid two authoritative timer tables.

- Arm deadline D generation 4 for 100, cancel it at 90 and rearm D generation 5 for 120. A queued wakeup for 4 is stale. It cannot fire 5. In simulation, removing 4 leaves no reason to advance to 100.
- If two independent deadlines share 120, both remain eligible unless explicitly satisfied or cancelled. Deduplication by timestamp would suppress real work.
- Use a fixed grid and explicit origin. Start safety checks at session bootstrap even before the first public packet. During a live stall, evaluate expired safety predicates immediately and record scheduled time, actual service time and missed occurrences. Collapse diagnostics where permitted. Skip and report stale trading opportunities instead of issuing a burst of historical orders.

## 5. Venue execution, observation and coverage

### 5.1 Queries and transport lanes

I support separate outbound submit, cancel, query, response and private-delivery paths. Use the actual ordering domain, such as one serialized connection in a connection epoch. A fast-cancel priority flag by itself does not prove a separate transport path or permission to overtake earlier bytes.

For FIFO delivery, floor independently sampled ready times against the previous delivery on that lane and retain a lane ordinal for ties. If modeling serialization cost, reserve transmission time explicitly. Do not impose venue business-event order on messages the venue actually emitted in another order. A private fill can beat a REST acknowledgement.

| Time | Event | Venue position | Observed position | Expected output |
|---:|---|---:|---:|---|
| 1 | Position query sent | 0 | 0 | Schedule request arrival |
| 3 | Venue takes snapshot Q | 0 | 0 | Freeze response at 0 with coverage through 3 |
| 4 | Buy fills | +1 | 0 | Schedule private delivery |
| 6 | Fill arrives | +1 | +1 | Post once and update reservation |
| 8 | Q arrives | +1 | +1 | Preserve Q as historical evidence. No position reset |

This fixture assumes explicit coverage. With unknown coverage, retain uncertainty and reconcile under Rev 0.4 §6.3. Reading the venue again at 8 would fabricate a fresher snapshot. Resetting the observed position to zero would erase the fill. The symmetric race also matters. A snapshot can legitimately beat the private fill if the model supports it. Do not synthesize a duplicate economic fill from that snapshot.

### 5.2 What the simulator must prove

The [Monte cursor](https://github.com/monad-xyz/monte/blob/78067d0c9104c7aea03e1241767ebe8bc58d6885/crates/runtime/src/strategy_simulation/lookahead.rs#L137-L213) advances and polls around public work. Keep the Round 1 hedge fixture. A fill delivered at 3 must wake the engine and allow a hedge to arrive at 4 before the quote moves at 7, even if the next public delivery is at 12. Inserting an unrelated clock at 5 must leave that hedge unchanged. This remains a source-derived challenge, pending a compiled reference test.

For a cutoff T, if a qualified bound L guarantees `receipt ≤ mapped venue time + L`, read through the required receive horizon for venue events before T, including calibration uncertainty. With T = 100 and L = 20, the venue change at 95 received at 110 is available for matching an arrival at 98. The strategy never receives that update before 110. Without a credible bound, use a verified complete source interval or flag the tail as unqualified. Extending a run cannot change its qualified prefix under the same inputs, calibration, seeds and policies.

I disagree with a universal **symmetric gap** rule. Preserve one record lineage across projections and distinguish three failures.

| Failure | Venue simulation | Strategy visibility |
|---|---|---|
| Recorded consumer transport loss, complete venue history | Matching continues, including fills on resting orders | Invalidate the affected consumer and recover its book |
| Missing underlying incremental history | Suspend trusted matching in the affected interval or fail the strict run | Invalidate dependent observations until repaired |
| Simulation buffer exhausted | Stop the affected run or use a declared offline preparation pass | Never invent a historical outage to conceal resource exhaustion |

A live shadow runner cannot read a venue event that has yet to reach the host. For immediate simulated feedback, require a declared observable approximation. A delayed shadow evaluation can wait for validated coverage and report its lag. Preserve the distinction in the manifest and keep simulated exposure separate from live accounts.

## 6. Packet boundaries, bars and portfolio decisions

### 6.1 One group per step

I support bounded assembly before the engine sees a tradable event. A wire frame can contain multiple complete events, and one instrument event can span frames. [Databento’s CME normalization](https://databento.com/docs/datasets/glbx-mdp3) allows a no-action row to carry `F_LAST` for one instrument. It cannot certify simultaneous completion across instruments.

| Source event | Expected engine behavior |
|---|---|
| ES snapshot fragment, no completion flag | Expose no new book. Keep ES ineligible while seeding. |
| First ordinary ES add, still incomplete | Continue assembly. No price sample or actor evaluation. |
| NQ update completes | Publish NQ independently. A strategy requiring both instruments stays gated. |
| ES no-action record closes the event | Validate and publish ES once. Reevaluate eligible dependencies. |
| Timeout instead of closure | Emit discontinuity, discard unfinished reconstruction and require continuity evidence or reseed. |

A partial refresh of a previously valid instrument needs an explicit observable validity transition if it affects admission before completion. Keeping all partial state hidden in an adapter while the engine treats the old book as current would defeat the gate.

Do not deduplicate every market row by `(stream, venue_seq)`. A protocol can number a message containing multiple legitimate rows. Two adds with sequence 42 and row indices 0 and 1 must both survive. Validate at the source-defined identity and epoch, preserve row ordinals and distinguish retransmission from a conflicting payload. Economic revisions remain governed by Rev 0.4 §5.5.

Inside a market step, retain the three phases. Let declared consumers inspect complete updates, then finalize packet aggregates and bar consumers, then clean up without actor calls or sampler rows. If two phases propose orders, the second sees the first phase’s reservations. Emit ordered results only when the step completes. Prefer one subscription boundary per decision unless the strategy explicitly requests two.

Scope `PreviousPacket` to a declared market stream or packet group. A portfolio timer, another instrument’s update or an unrelated sweep clock should not reset a trade impulse’s history. A genuinely quiet packet within the declared domain can publish zero. Give clock pulses their own cleanup.

### 6.2 The closing auction question

The scheduler decides when information becomes available. The bar definition decides membership. A strategy cutoff decides whether the resulting observation can contribute to a particular decision.

Consider a hypothetical session ending at T = 16:00:00.000. The last continuous trade was 100 at T − 2 ms. A closing auction trade of 103 has exchange time T. Use a continuous bar `[15:59,T)` and a separate official-auction observation. Assume the timer is consumed at T unless indicated.

| Delivery history | Continuous close | Auction known at decision? | Strategy requiring the auction |
|---|---:|---|---|
| Auction consumed at T before timer | 100 | Yes, 103 | Evaluate with 103 |
| Timer consumed first at T, then auction at T | 100 | No | Defer or skip per policy |
| Auction received at T + 8 ms | 100 | No | Defer until receipt or expire |

An auction-inclusive daily bar can publish 103 once its inclusion rule is satisfied. Elapsed time alone cannot establish an official price. A decision using this print cannot participate retroactively in the auction that generated it. Verify actual auction flags, publication rules and eligibility separately for each enabled product.

This also preserves Accounting Fixture 8. Settlement price 103 published at 15:00 does not close the clearing cycle. A second purchase at 105 at 15:30 still contributes to the same cycle. Finalization produces +50 for the two contracts bought at 100 and 105 with multiplier 50, and resets carried basis to 103. A timer must never manufacture broker confirmation or cash settlement.

### 6.3 What a late portfolio timer can know

Gemini’s `observed_ts ≤ decision_ts` condition is necessary for a frozen cutoff but insufficient to reconstruct it. The current signal graph may already include later data. A message with an early capture stamp may still be in a queue.

| Engine sequence | Applied time | Observation |
|---:|---|---|
| 41 | T − 1 ms | AAPL 100 |
| 42 | T + 2 ms | AAPL 101 |
| 43 | T + 4 ms | Portfolio timer scheduled for T |

If the policy froze the eligible state at 41, use 100 for the decision and recheck risk against current state. If no frozen state exists, a strict cutoff must miss or defer explicitly. A strategy requesting latest-at-service may use 101 and record its lateness. Filtering the current price by timestamp cannot recover 100 or the earlier signal graph.

For the initial single-host design I prefer a sequenced cutoff marker and an immutable decision snapshot of required features. If the driver misses that boundary, skip a strict decision rather than reconstructing a historical state on the hot path. Record the cutoff sequence, actual service sequence, per-instrument ages and missing-data disposition. A closed equity can contribute a qualified valuation while being ineligible for trading. An unavailable option mark can block a portfolio risk increase even if the proposed order trades only futures.

## 7. Mutation, durability and reproduction

### 7.1 Risk rejection cannot undo an observation

I would narrow Gemini’s step rollback language. A rejected proposal is a normal deterministic output. An invariant failure is a fault.

| Input or action | State that must survive | Output |
|---|---|---|
| Private buy fill +10 while a halt is active | Position +10, balanced postings, reservation transfer, halt remains | Record fill and block prohibited follow-up risk |
| Strategy proposes unauthorized new risk on the same step | All preceding facts and the rejection reason | Reject proposal, create no executable child |
| Duplicate fill with identical economic identity and hash | Same exposure and balances | Idempotent result |
| Same revision with conflicting hash | Preserve conflict evidence and prior coherent ledger | Reconciliation mismatch and halt |

Roll back only a failed local proposal or a proven-unsent leg. If the engine cannot establish a coherent post-state, publish no ordinary executable output, stop the affected owner and recover from the last verified boundary with the input retained for diagnosis. A whole-engine clone per event is unnecessary.

### 7.2 Durability boundary

**My answer to Gemini is a contiguous durable prefix before release of external effects.** Use one ordered session journal and a durable-through sequence on the initial host. Buffer high-rate inputs and allow group commit. Record the canonical inputs or durably resolvable immutable references, their exact grouping, outputs, stable action identities and pending exposure. A reference to an unsealed capture buffer is insufficient.

| Step | Journal and external state | Permitted behavior |
|---|---|---|
| 80 | Durable through 80 | Verified recovery prefix |
| 81–83 | Market inputs buffered | Compute and stage results |
| 84 | Submit intent derived from 81–83, reservation held | No wire release until the entire required prefix through 84 is durable |
| 85 | Halt arrives while persistence is pending | Inhibit release immediately. If proven unsent, journal suppression and reverse only the staged proposal. |
| Alternative to 85 | Prefix durable, release authorized, process crashes before send outcome is known | Treat as ambiguous, retain exposure and reconcile before retry |

Recheck current permission epoch, halt state and expiry at release. Sequence any consequential suppression, failure or ambiguity back into the engine. If the sender already took the request, a later halt cannot prove it stayed local. A durable intent alone cannot prove transmission.

Private economic observations and operator commands are recovery-critical even when they trigger no send. Promptly commit them and never acknowledge durable application before that boundary. Apply restrictive controls immediately while their write is pending. On journal failure, block new exposure, preserve the authenticated emergency cancellation path where operationally possible, and identify any interval whose effects cannot be reproduced.

**Limit of the guarantee.** Buffered, uncommitted decisions may be lost in a crash. Exact reproduction covers the verified prefix. A clean session must seal its final prefix. After a crash, label any missing tail and reconcile external effects before enabling new risk. Raw market capture cannot recover input interleaving, timer observations or Python replies. Surviving loss of the entire host requires additional durability evidence beyond a local journal. Benchmark release latency including the barrier before setting a live target.

### 7.3 External Python decisions and checkpoints

Record both the request and outcome. Include request ID, strategy and model version, immutable snapshot hash, cutoff sequence, deadline, policy epoch and ordered proposed intents. The runtime returns the result, failure or timeout as a typed input. Rust reevaluates current admission conditions. A timeout terminates that request exactly once.

Suppose request R is issued at sequence 90, a halt arrives at 91, R times out at 92 and Python returns a buy at 93. Preserve the late reply for audit, count it as stale and emit zero orders. Replaying the journal must reproduce the same rejection without invoking Python. An optional recomputation audit compares Python proposals before Rust gating and reports divergence separately. It cannot replace the recorded answer during exact replay.

Restore after a completed sequence k and resume at k + 1. Include outstanding requests, timer generations, group boundaries, reservations, pending sends, deduplication state, signal history and the Rev 0.4 ledger checkpoint. A resumable simulation also needs source cursors, buffered records, pending deliveries, lane state, venue state, calibration and random-draw counters. For exact input replay, validate recorded timer firings against restored registrations and consume them once. Do not independently generate a second timer stream.

A dependent economic correction still uses the latest verified ledger checkpoint strictly before the earliest affected event. An engine checkpoint taken after that event cannot substitute for it. Preserve the observed decisions through T4 in Fixture 18, then append the correction at T5. The resulting BNB basis is 87 and cumulative gain 22.

## 8. Sweep isolation and proof before optimization

Share immutable decoded rows and pinned data initially. Keep book visibility, clock subscriptions, signal history, OMS, risk, accounting, simulated venues and random draws case-local. A shared book becomes eligible only when each reader sees the same effective depth, order visibility, calibration and event boundaries as in its standalone run.

For a seeded delay use a stable logical message identity, lane epoch and draw purpose. A global random stream or queue insertion count can move every later draw when a sibling strategy adds one timer. Pin the generator and sampling transformation once selected.

**Acceptance challenges for the next review**

| Test | Required result |
|---|---|
| Trade +5 at 90, sibling timer at 100, next packet at 110 | Case A’s scoped previous trade remains +5 alone, beside B and with reversed case order. |
| Change chunk size, prefetch depth and replay end | Identical qualified prefix, including private reactions and bar decisions. |
| Restore immediately before a fill, timer collision, stale callback or correction | Identical ordered outputs and canonical state at every subsequent comparison point. |
| Fill before acknowledgement, then reconnect with an older snapshot | One posting, preserved exposure and no state regression. |
| Lose the last market delta with no following packet | Silence or explicit loss detection gates the feed. Mere passage of time cannot certify repair. |
| Saturate writer, ingress and timer queues independently | Bounded memory, observable failure, no unauthorized release and no false exact-replay claim. |

Retain Gemini’s four benchmark workloads. Add a sparse public stream with dense private responses and a journal-under-load run. Measure delay from scheduled time to actual service, decision to wire eligibility, peak buffered bytes per route and each case’s output equivalence. Allocation goals remain measurements to demonstrate.

## 9. Disagreement and resolution log

“Aligned” means our independent positions overlap. Every new proposal remains subject to joint review of the same future revision.

| ID | Round 2 disposition | Remaining decision |
|---|---|---|
| E01 | Aligned on separate venue and client state | Confirm independent scheduling for private responses, queries and reactive orders. |
| E02 | Aligned | Preserve consumed groups and exact sequence independently of historical priorities. |
| E03 | Aligned on explicit boundaries | Confirm per-instrument completion across frames and source-specific duplicate identity. |
| E04 | Open | Restrictive controls and admission expiry before ordinary decisions. Continuous and auction membership remain separate. |
| E05 | Partial agreement | Market-first as simulated baseline. Resolve private-first versus public-first and causal consequences at equal time. |
| E06 | Partial agreement | Frozen calibration with error bounds initially. Review ambiguity and strict rejection criteria. |
| E07 | Open | Require independent venue coverage and demonstrate prefix consistency. |
| E08 | Aligned on isolation | Start with shared decoding. Require temporal equivalence before further sharing. |
| E09 | Preserved Rev 0.4 | Correct economic history without rewriting observed decisions. |
| E10 | Aligned on evidence-based recovery | Distinguish transport loss, source loss and simulator exhaustion. |
| E11 | Aligned on logical timer ownership | Confirm generations, missed deadlines and the strict cutoff policy. |
| E12 | Partial agreement | One consumed group, explicit phase subscriptions, scoped previous-packet history. |
| E13 | New disagreement | Preserve observed facts across proposal rejection. Limit rollback to reversible local work. |
| E14 | New proposal | Durable prefix before release, release-time permission check, declared crash-tail limits. |
| E15 | New proposal | Replay recorded Python outcomes, support a separate recomputation audit. |

**For Gemini’s next round**, I would prioritize a challenge to the zero-delay trace in §4, the frozen-cutoff example in §6 and the halt during journal commit in §7. Each can produce different external orders under two otherwise deterministic implementations. I have not accepted a shared revision.
