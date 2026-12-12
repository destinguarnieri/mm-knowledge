MM v05 — Deterministic Event Engine, Time & Replay
Round 1 — Independent engineering investigation
Reviewer: Astra 6.3
Status: Preliminary findings · Awaiting Gemini 4 Neon’s independent review
Scope: Architecture investigation and design recommendations

I completed the prerequisite reading in the requested order and inspected the underlying implementation of both references.
Reference	Revision	Verification
[MM v05 Architecture](../mm-v05-architecture.md)	December 11	Read in full
[Margin and Multi-Asset Accounting](../margin_and_accounting/mm-v05-margin-and-accounting.md)	Accepted Rev 0.4	Read in full
[QuantPyLib Deep Dive](../../quantpylib-deep-dive.md)	December 11	Read in full
[Monte Deep Dive](../../monte-deep-dive.md)	December 11	Read in full
Monte	78067d0c	Pinned Rust source inspection
QuantPyLib	b380ac98	Pinned local source inspection and isolated Python experiments


Monte's Rust behavior below is established through static inspection, including its test fixtures. A Rust compiler was unavailable locally, so I have not executed Monte or measured its performance. I separately executed isolated QuantPyLib scheduler and iterator experiments and an independent causal-ordering experiment.

No implementation, repository changes, dependency installations or live operations were performed.
1. Executive conclusions
Monte is an exceptionally useful reference for this component. Its strongest contributions are the packet lifecycle, signal propagation discipline, strategy/runtime separation, and simulated venue-time architecture.

However, I would not adopt Monte's complete scheduling architecture for MM v05.

I found five particularly important issues.
Finding	Severity for MM	Consequence
Simulated private responses are polled around public events	Critical	A downstream order can encounter a book from its future
Venue-time replay coverage is derived from receive-time coverage	Critical	Changing the backtest end date can change earlier simulated fills
Live clocks defer to pending market data	High	Busy feeds can delay scheduled decisions and safety checks
Packet identity is partly reconstructed from timestamps	High	Capture batching can change strategy evaluation boundaries
Shared simulation clocks can affect sibling cases	High	Running a strategy in a batch can change its signal history


There are also important distinctions between deterministic historical simulation, deterministic live decision reproduction, and economically corrected replay.

My central recommendation is:
MM should have one deterministic decision engine, a causal historical simulation scheduler, and a recorded live consumption history. Each has a different responsibility.

The decision engine can remain identical across all operating modes. The mechanisms determining what it receives next necessarily differ.
2. What Monte actually implements
2.1 Engine composition
Verified — Monte

The relevant execution path is approximately:
HistoricalReplayPacketStream / LiveFeed
                  │
                  ▼
            VenueEventLoop
                  │
                  ▼
           EventLoopHandler
                  │
                  ▼
            StrategyRunner
             │          │
             ▼          ▼
       StrategyEngine   ExecutionVenue
        │    │    │        │
        │    │    │        ├── Live venue
        │    │    │        ├── Shadow venue
        │    │    │        └── Exchange simulator
        │    │    │
        │    │    └── OrderManager
        │    └─────── StrategyRuntime
        └──────────── MarketDataEngine
                         │
                         ├── Feeds / books
                         └── SignalGraph
Relevant source:
- VenueEventLoop
- StrategyEngine
- StrategyRunner
Monte has a reasonably clean separation between market-data processing, strategy evaluation, execution state and venue interaction.

However, it does not implement the exact Engine::step() boundary envisioned in MM's architecture.

Responsibilities remain distributed across the event loop, strategy runner, live runtime, simulation handler and strategy engine.

For example:
- The live runtime manages feed holds and silence detection.
- The strategy runner groups private events and sends requests.
- The strategy engine mutates order state.
- Simulation handlers advance exchange state and poll responses.
- The event loop decides when clocks and deadlines run.
This means reproducing a Monte decision requires reproducing more than its StrategyEngine.
My recommendation for MM
Keep the architecture's synchronous core and make the mutation boundary explicit.

Conceptually:
(Stateₙ, Inputₙ) → (Stateₙ₊₁, Outputsₙ)
A mutable Rust engine can implement this efficiently. Purity here means that identical prior state and input produce identical subsequent state and outputs, with no unrecorded external dependencies.
Owned by the deterministic engine	Owned by the outer runtime
Strategy-visible market state	Networking and decoding
Feed validity and session state	Wall-clock acquisition
Signal and strategy state	Waiting and waking
OMS state and reservations	Signing and transmission
Observed ledger and valuation state	Durable journal I/O
Risk policy and latches	Python execution
Logical timers and deadlines	Simulated exchange state
Deterministic ID generation	Historical data loading


The engine may request a timer, produce an order request, request reconciliation or publish an alert. The runtime performs the external work and returns its outcome through a subsequent input.

I would preserve the existing Engine::step() architectural decision while reconsidering the literal Vec<EngineOutput> allocation contract during performance testing.
3. Time semantics
3.1 Monte uses several distinct notions of time
Verified — Monte

Monte's engine distinguishes the timestamp carried by a market update from the current time exposed to signals.

Historical application generally uses the update timestamp. Live application overrides it with the consuming process's receipt time, floored against the previous engine time.

The historical venue simulator introduces another timeline derived from venue timestamps.

MarketDataEngine clock handling

This distinction is sound.

There is a further subtlety. The WebSocket recorder timestamps the read that completed a frame before subsequent processing. Several decoded frames can consequently share a receipt timestamp.

Recorder socket timestamps and frame draining

QuantPyLib's Binance wrapper, by comparison, obtains receive timestamps inside its Python processing paths. These timestamp locations measure different portions of the ingestion pipeline.

We should not assume capture timestamps are interchangeable simply because both are expressed in epoch nanoseconds.
3.2 Proposed MM clock domains
Existing MM decision: Distinct clock types, four archive timestamp slots, capture-location identity and a monotonic engine sequence.

Proposed refinement: Explicitly distinguish these temporal concepts.
Time	Meaning
Exchange time	When the venue reports that an economic or market event occurred
Provider time	When a vendor received or disseminated it
Kernel time	When the local networking stack received the underlying data
Capture receive time	When our recorder received sufficient bytes
Consumer receive time	When the strategy runtime obtained the input
Engine time	Monotonic logical time used by the decision engine
Scheduled time	When a timer was supposed to fire
Effective time	When an economic or reference-data change applies
Engine sequence	Where an input actually appears in this engine's history


These are conceptual domains. I am not recommending nine timestamps on every physical record.

The archive and journal should carry the applicable fields, with explicit provenance and availability.
Why consumer time matters
Consider the following event.
Stage	Time
Exchange trade	10.000 ms
Provider receives	10.120 ms
Recorder receives	10.240 ms
Recorder publishes	10.300 ms
Strategy receives	10.850 ms
Engine consumes	11.400 ms


A historical simulation using recorder receipt can legitimately model a hypothetical consumer at 10.240 ms.

Exact reproduction of the actual strategy must preserve the 11.400 ms decision boundary and everything consumed before it.

Those are different experiments.
3.3 Timestamp regressions
Verified — Monte

Monte's historical merge selects the smallest timestamp among the current heads of its feed streams. Feed order breaks ties, and individual feed order is preserved.

Its own unit test explicitly expects:
Feed A: 30, 5
Feed B: 10
Feed C: 10

Output: 10, 10, 30, 5
Historical merge implementation · Regression fixture

The historical signal clock accepts the resulting timestamp change. The live clock has a monotonic floor.

This exposes a real asymmetry.

Suppose a clock fired at 20 before processing the packet at 30. The subsequent packet stamped 5 cannot undo the clock or any decision already produced.
Proposed MM behavior
Preserve the original timestamp, preserve authoritative source order, and prevent engine time from regressing.
Input	Raw receipt	Engine time	Treatment
B1	10	10	Normal
C1	10	10	Deterministic tie
A1	30	30	Normal
A2	5	30	Regression recorded


Whether A2 can still be applied depends on the feed contract.
- A valid, sequenced incremental update might still be necessary.
- An obsolete full snapshot might be discarded.
- A severe clock anomaly might invalidate latency-sensitive simulation.
- A correction must follow its economic revision semantics.
A monotonic floor resolves execution ordering. It does not repair timestamp accuracy.

I would prohibit silently replacing raw source timestamps with adjusted timestamps.
4. Deterministic scheduling
4.1 Monte's historical scheduler
Verified — Monte

VenueEventLoop::run_replay() implements the following ordering around timestamp t.
1. Process scheduled clocks and deadlines strictly earlier than t.
2. Process consecutive market packets at t.
3. Process clocks and deadlines equal to t.
4. Continue until the exclusive replay end.
A clock precedes a deadline at the same timestamp.

Multiple TimeClock intervals meeting on the same grid point are delivered together. The first regular clock occurs strictly after its configured start.

Replay loop · Deadline ordering · Clock initialization

This is a good starting point for historical scheduling.
Important qualification
Equal-timestamp packets remain distinct strategy evaluation opportunities.
100: BTC packet
100: ETH packet
100: 100 ms clock
The engine may act after BTC and before ETH.

The packets are grouped relative to the clock. They are not collectively atomic.

That distinction is essential for multi-asset strategies.
4.2 Monte's live scheduler
Verified — Monte

The live loop:
1. Drains control commands.
2. Drains venue responses.
3. Processes additional lifecycle checks.
4. Checks whether a timed event is due.
5. Runs that event only when market data is not already waiting.
6. Otherwise consumes another market message.
Live clock processing emits one scheduled tick per invocation.

Live loop · Between-message processing · Timed events
Counterexample — timer starvation
Assume:
- A portfolio decision is scheduled for 10:00:00.
- Market data arrives faster than the consumer can process it for 400 ms.
- The consumer always has another message available.
Wall time	Pending market data	Scheduled decision
09:59:59.999	Yes	Not due
10:00:00.000	Yes	Deferred
10:00:00.100	Yes	Deferred
10:00:00.300	Yes	Deferred
10:00:00.400	No	Fires


The eventual decision may incorporate observations that arrived hundreds of milliseconds after the intended cutoff.

For a market maker that intentionally favors fresh packets, this can be a reasonable tradeoff. For a scheduled portfolio rebalance, it changes the strategy.

It also raises concerns when silence detection, risk deadlines or session transitions share this scheduling mechanism.
Proposed MM behavior
Use explicit deadline semantics and bounded scheduling fairness.
Timer purpose	Proposed behavior
Risk and permission expiry	Enforce at every admission boundary
Session boundary	Update eligibility before affected decisions
Periodic signal clock	Deterministic grid and declared catch-up policy
Portfolio rebalance	Explicit observation cutoff and lateness policy
Bar finalization	Explicit interval and completeness rules
Diagnostics	Coalescing permitted
Recording rollover	Independent of market activity


A critical distinction:

An expired permission must remain expired even when its timer callback has not run.

This follows directly from Accounting Rev 0.4 §6.5.
5. Event ordering and causal identity
5.1 QuantPyLib exposes an important scheduling difference
Verified and experimentally reproduced — QuantPyLib

QuantPyLib's market-data merge uses:
(delivery_time, route, source_id, source_ordinal)
Its runtime scheduler uses:
(execution_time, insertion_ordinal)
Only the next merged market route is scheduled at a time.

I executed the pinned ReplayClock, ReplayRuntime and ReplayNode.run() logic using isolated stubbed feeds.

All three events below were due at time 10.
Experiment	Observed execution order
Timer registered before replay begins	Timer → Exchange → Public
Timer registered by a callback at time 5	Exchange → Timer → Public


Both executions are deterministic. They implement different ordering semantics.

Source: [replay.py (line 399)](/Users/destinguarnieri/Desktop/codebase/quantpylib/quantpylib/hft/replay.py#L399), particularly lines 399–408, 649–685 and 934–957.

The lesson is that deterministic insertion order alone does not establish the desired economic ordering.
5.2 Proposed MM ordering model
I recommend three distinct sequence identities.
Identifier	Scope	Purpose
Venue sequence	Venue-defined stream	Source continuity and recovery
Publisher sequence	Publisher, session and stream	Transport continuity
Engine sequence	Consuming engine session	Exact decision reproduction


For historical simulation, introduce an explicit scheduling key conceptually equivalent to:
(
    scheduled_time,
    causal_round,
    event_priority,
    stable_source_id,
    source_sequence,
    deterministic_ordinal
)
The final field resolves remaining ties. Its generation must itself be deterministic.

The important addition is causal round.
Counterexample — zero latency
At time 100:
1. A public packet triggers a strategy.
2. The strategy emits a submit.
3. Simulated outbound latency is zero.
4. The venue immediately fills the order.
5. Private delivery latency is zero.
A comparator that gives venue events unconditional precedence over public events cannot express this correctly without accounting for causation.
Time	Round	Event
100	0	Existing venue activity
100	0	Public delivery
100	0	Strategy decision
100	1	Generated order reaches venue
100	2	Generated fill reaches strategy


Events generated during a transition cannot precede their cause.

Rounds also need a deterministic upper bound. A zero-latency strategy producing an infinite submit/reject loop should produce a diagnosed simulation failure.
Preliminary historical priority
My starting position for review is:
1. Effective session restrictions, mandatory controls and permission changes.
2. Previously scheduled venue-side events and outbound arrivals.
3. Due private deliveries.
4. Public market-data deliveries.
5. Scheduled signal and portfolio clocks.
6. Remaining ordinary deadlines.
Within venue-side ties, use authoritative venue sequencing where available. Otherwise require an explicit matching assumption.

This priority order remains open for Gemini's challenge. It is a simulated convention where historical evidence cannot settle the ordering.

Exact production reproduction must follow recorded consumption order, even when that differs from this convention.
6. Packet lifecycle and signal propagation
This is where Monte provides its strongest engineering reference.
6.1 The three phases are worth preserving
Verified — Monte
Phase 1 — Market updates
Monte applies normalized updates sequentially, advances signal time, updates the relevant feed and propagates dependencies.

One update can produce multiple internal callbacks.

For example, a leading trade can produce a synthetic book change followed by the trade callback.

The strategy path collects the packet's notifications and evaluates against the resulting state.
Phase 2 — Pre-reset end of packet
Monte runs end-of-packet subscribers in topological order.

Before invoking subscriber i, it processes pending upstream changes through the relevant topological index. Downstream nodes wait until their other prerequisites have settled.

This is a particularly valuable implementation detail.
Phase 3 — Cleanup
Impulse signals reset. PreviousPacket publishes its captured value. Derived expressions refresh without restarting the ordinary actor evaluation cycle.

Signal graph phases · Strategy packet handling · Strategy tail
Worked example
Assume one packet contains two trades.
- Buy 10
- Sell 4
Signals:
- Last signed trade quantity
- Packet signed quantity
- Previous packet signed quantity
Boundary	Last trade	Packet sum	Previous packet	Strategy eligible
Before packet	0	0	+3	No
Buy 10	+10	+10	+3	Only explicitly subscribed intrapacket consumers
Sell 4	−4	+6	+3	Complete-update consumers
Pre-reset EOP	−4	+6	+3	Packet-level consumers
Cleanup	0	0	+6	No
Next packet begins	0	0	+6	According to next trigger


This lifecycle prevents reset operations from accidentally generating a second trade signal or false sampler observation.
6.2 A packet needs a stronger definition
Monte's LiveBatcher preserves individual row boundaries while combining updates sharing a receive timestamp. The replay reader also groups consecutive equal-timestamp rows.

LiveBatcher · Historical packet construction

The recorder also limits its immediate frame-draining work to 256 additional ready frames before returning to other responsibilities.

That creates a potential boundary mismatch when a large burst is published in pieces that retain the same receive timestamp.

This is a source-derived counterexample requiring a runtime fixture.
Proposed MM distinction
Boundary	Meaning
Transport frame	Physical message or captured input
Source row	Individual normalized source record
Complete instrument event	Smallest coherent market-state mutation
Engine packet	Explicitly recorded group delivered together
Decision boundary	Point at which a subscribed strategy may act


These boundaries may coincide. The engine should not assume they always do.

Packet identity must be preserved explicitly through capture, normalization, storage and session replay.

A timestamp alone cannot establish packet identity.
7. Databento and incomplete market updates
This deserves separate treatment because it exposes a limitation in transferring Monte's crypto-oriented packet design to listed products.

Verified — Monte and vendor documentation

Monte's Databento implementation accumulates snapshot records and publishes a complete snapshot when it encounters F_LAST.

However, if snapshot records cease without F_LAST, it also contains a fallback that publishes the accumulated snapshot when the first ordinary record arrives.

Monte MBO implementation

Databento explicitly warns that an incomplete snapshot may remain invalid until a subsequent MBO record carrying F_LAST. It also establishes that F_LAST applies per instrument, including records with no book-changing action. Databento snapshot semantics · CME MDP 3.0 normalization
Counterexample
Initial ES book:
Bid 5000.00
Ask 5000.25
A single matching event consists of:
Record	Action	F_LAST	Apparent ask
R1	Remove 5000.25	No	5000.50
R2	Remove 5000.50	No	5000.75
R3	Add 5000.25	Yes	5000.25


A strategy evaluating at R1 or R2 might react to a spread that never existed as a complete observable book.
Proposed MM behavior
- Preserve every source record.
- Allow the book builder to mutate private reconstruction state.
- Publish strategy-visible book state only at a verified completeness boundary.
- Preserve boundary-only records even when they contain no economic update.
- Prevent an incomplete instrument from silently contributing a tradable mark.
- Treat an interrupted partial event as a discontinuity requiring repair.
This is also relevant to timers arriving during partial reconstruction.

A portfolio timer should see the last committed state with its completeness and freshness qualification, or an unavailable instrument. It must never see a half-applied book.
8. Historical simulation — the most important investigation
8.1 Monte's venue-time architecture
Verified — Monte

Monte supports two simulator clock modes.
Mode	Matching timeline
Receive	Recorder receive-time market updates
Venue	Restamped venue-time market updates


Venue-time simulation is restricted to supported instruments.

The implementation:
1. Loads historical market packets.
2. Extracts updates for selected instruments.
3. Preserves the original order within each instrument.
4. Floors regressing venue timestamps.
5. Supplies fallback times for missing timestamps.
6. Sorts by adjusted venue time and original ordinal.
7. Constructs a separate venue-side stream.
Venue-time transformation

The simulation cursor advances this stream through the strategy's current time, independently of public delivery.

Simulation lookahead cursor

This is the correct architectural direction.
The existing MM 3/9/12 ms example
Time	Venue state	Strategy-visible state
0 ms	Ask 100	Ask 100
3 ms	Ask changes to 101	Ask 100
5 ms	Ask 101	Strategy submits buy limit 100
9 ms	Order arrives against ask 101	Submit pending
12 ms	Ask 101	Strategy receives ask 101


The order cannot execute against the old ask merely because the strategy has not yet observed its removal.

Monte and QuantPyLib both recognize this underlying requirement.
8.2 Critical finding — private responses are not independent scheduling events
This is the most consequential issue I found.

Verified implementation behavior — Monte

The venue-time adapter advances the simulator, polls responses, runs the public strategy event, advances again and polls again.

It does this around:
- Public market packets
- Signal clock ticks
- Strategy deadlines
The simulator itself can schedule submissions, cancellations, replacements and order responses at intermediate times.

However, the outer event loop does not independently select the next private response as its next scheduling boundary.

Lookahead adapter · Simulator polling · Venue advancement

The strategy is allowed to generate new orders in response to these private events, using the event timestamp.

Order-event strategy evaluation
Counterexample — reactive hedge
Assume:
- Instrument B has an ask of 100.
- A fill on instrument A causes an immediate hedge on B.
- The hedge has 1 ms outbound latency.
- No other strategy clock or public packet occurs until 12 ms.
Time	Event
0 ms	Strategy submits order A
2 ms	Venue fills A
3 ms	Private fill A reaches strategy
4 ms	Reactive hedge B should arrive
7 ms	Venue B ask moves from 100 to 101
12 ms	Next public packet reaches strategy


Causally correct result

At 3 ms, the private fill wakes the strategy. The hedge arrives at 4 ms and can execute at 100.

Potential result under the inspected polling architecture

The venue advances through 12 ms before the private response at 3 ms is processed. The response generates a hedge nominally arriving at 4 ms, but the venue book has already reached its 7 ms state.

The hedge can encounter 101, despite being logically timestamped earlier.

This is a source-derived failure scenario. I have not reproduced it directly against a compiled Monte binary.
Independent experiment
I examined the scheduling mechanism with a small independent timing model.
- Private response delivery from 1–8 ms.
- Reactive order latency from 1–4 ms.
- Book change from 2–11 ms.
- Next public evaluation at 12 ms.
- Exact arrival/change ties excluded.
There are 289 non-tied combinations.
Scheduling policy	Cases disagreeing with causal execution
Poll only at 12 ms	129
Additional unrelated wakeup at 5 ms	29
Wake at every integer millisecond	0


These counts describe the constructed model. They are not measured Monte error rates.

The important implication is that adding an unrelated clock can change simulated execution quality.

That should become a mandatory MM regression test.
8.3 Critical finding — receive-time coverage can truncate venue history
Verified implementation behavior — Monte

Monte extends its replay input end by the maximum receive-time lookahead. Venue-time simulators contribute zero to that extension.

The underlying historical readers filter records by receive time.

Replay range construction · Historical level reader
Counterexample
Simulation ends at 100 ms.
Event	Venue time	Receive time
Ask changes from 100 to 101	95	110
Our order reaches venue	98	—
Simulation ends	100	—


The historical read may exclude the book change because receipt occurred after the end.

The simulated order could fill at 100.

Extend the simulation end to 120 ms, and the historical reader includes the update. The same order may now fail to fill.

The longer run has changed the earlier result.
Proposed MM invariant — prefix consistency
For two runs using identical assumptions and adequately covered historical inputs:
Run ending at T₁
    ==
Prefix through T₁ of run ending at T₂

where T₂ > T₁
This comparison excludes explicitly terminal actions such as forced liquidation or end-of-run reporting.

MM needs separate concepts for:
- Historical loading coverage.
- Warmup.
- Strategy decision window.
- Venue matching coverage.
- Private-response drainage.
- Performance scoring.
- Research-label coverage.
A timestamp bound on a receive-time archive alone cannot establish exchange-time completeness.
8.4 Venue arrival ties
Verified — Monte

Before applying a market update, Monte calls advance_to(update.timestamp()).

Pending actions with visibility timestamps less than or equal to the update time are eligible. Equal-time pending actions are resolved using their sequence.

Simulator scheduling · Due-action selection

This creates a meaningful modeling assumption.
Time	Event
10 ms	Our cancel reaches venue
10 ms	Trade consumes our resting order


Cancel-first produces no fill.

Trade-first produces a fill.

Both are deterministic. Only additional venue evidence could establish which occurred.

I recommend MM support an explicitly declared tie policy when authoritative sequencing is unavailable, with sensitivity analysis for material ambiguous cases.

I would resist calling either policy universally conservative. A trade-first assumption can improve or degrade a strategy's performance depending on adverse selection and subsequent price movement.
9. My proposed simulation architecture
Original MM recommendation

Use one single-host discrete-event scheduler for historical simulation.
Historical source readers
          │
          ├── Venue-side market events
          └── Public delivery events
                          │
                          ▼
              Simulation Scheduler
             ┌────────────┴────────────┐
             ▼                         ▼
      Simulated Venues             MM Engine
      ────────────────             ─────────
      Exchange books               Observed books
      Matching state               Signals
      Outstanding orders           Strategies
      Execution outcomes           Risk / OMS
      Venue positions              Observed ledger
             │                         │
             └── Private delivery ─────┘
             ▲                         │
             └── Outbound requests ────┘
The scheduler selects the earliest eligible event from:
- Next exchange-side market event.
- Next public delivery.
- Next submit arrival.
- Next cancellation arrival.
- Next modification arrival.
- Next private acknowledgement.
- Next private fill or execution update.
- Next scheduled engine wakeup.
- Next external control or lifecycle event.
A single priority queue is sufficient initially, potentially combined with a small merge structure for streaming historical readers.

The critical requirement is that no simulated component advances beyond a time at which another component could generate an earlier causal action.
Worked simulation
Time	Scheduler event	Venue state	Engine state	Output
0	Public A update	Flat	Flat	Submit A
2	A arrival	A filled	A pending	Schedule private fill
3	Private A fill	A filled	Long A	Submit hedge B
4	B arrival	Hedge filled	B pending	Schedule private fill
5	Private B fill	Hedged	Hedged	None
7	Venue B update	Ask 101	Old B book	None
12	Public B update	Ask 101	Ask 101	Strategy evaluation


The venue never receives a request from its own past.
QuantPyLib comparison
QuantPyLib has a valuable pattern here. It separately models:
- Submit outbound latency.
- Cancellation outbound latency.
- API response inbound latency.
- Private socket delivery latency.
[ReplayWrapper (line 394)](/Users/destinguarnieri/Desktop/codebase/quantpylib/quantpylib/hft/replay_wrapper.py#L394), lines 394–396, 463–465 and 742–779.

I would carry this distinction into MM, including separate acknowledgement and fill delivery when the venue supports independent channels.

Monte's venue-time simulator uses a common response latency for its venue responses. That is a useful baseline approximation, but insufficient as MM's general temporal contract.
10. Bounded reordering and memory
10.1 QuantPyLib's dual-route divergence
Experimentally reproduced

QuantPyLib forks an underlying reader. Its exchange route defaults to 1,000 records of sorting lookahead and its client route defaults to zero.

I reran its pinned NearlyOrderedToOrderedIterator.
Input	Lookahead	Output	Late drops
[10,9,11]	0	[10,11]	1
[10,9,11]	1,000	[9,10,11]	0
[1…1001,0]	1,000	[1…1001]	1
[10,10,10]	0	[10,10,10]	0


[Iterator implementation (line 37)](/Users/destinguarnieri/Desktop/codebase/quantpylib/quantpylib/hft/replay_stream.py#L37)

This illustrates how separate processing routes can eventually contain different economic records.

Its forked reader can also retain data proportional to the distance between route consumers, independently of the sorting buffer.
10.2 Monte's alternative
Monte's ordinary receive-time replay uses windowed streaming with per-feed read-ahead.

Venue-time replay and negative fill-offset simulation materialize the historical packet collection.

Monte explicitly acknowledges that the streaming window size can affect output when archives contain timestamp regressions.

Historical streaming implementation · Simulation loading paths
10.3 Proposed MM approach
Separate four independent limits.
Limit	Controls
Maximum reorder duration	Temporal disorder
Maximum reorder records	Event-count exposure
Maximum buffered bytes	Actual memory footprint
Maximum route separation	Retention between venue and public delivery


A time-only bound is insufficient under bursts. A record-only bound means different effective lateness across instruments and regimes.

For historical simulation, I favor allowing an offline, deterministic preparation pass when the necessary ordering cannot be established within bounded memory.

For live operation, I would avoid a generic cross-venue reorder buffer. Prefer direct observation ordering with narrowly scoped, protocol-specific sequencing and recovery.

A late historical record should have an explicit disposition. An incremental book delta dropped outside a bound invalidates the relevant reconstruction interval unless a separate repair establishes continuity.
11. Multi-asset coordination and bar semantics
11.1 Portfolio decisions require explicit observation cutoffs
A unified event engine cannot assume every instrument updates simultaneously.

Consider an equity/futures/crypto portfolio.
Instrument	Latest observed state at decision	Market state
AAPL	15:59:59.980 ET	Trading
ES	15:59:59.995 ET	Trading
BTC	15:59:59.999 ET	Trading
European equity	Earlier official close	Closed
Equity option	Quote unavailable	Unknown


At 16:00:00 ET, a scheduled strategy receives a consistent view of everything available at its declared cutoff.

The European equity can have a valid closed-session valuation while remaining ineligible for immediate execution.

The missing option quote may invalidate a risk calculation even if the strategy proposes trading only ES.

This requires separate answers to:
1. Is the observation complete?
2. Is it fresh enough for this use?
3. Can it contribute to valuation?
4. Can it contribute to signal generation?
5. Can the instrument be traded?
6. Can the portfolio's resulting risk be established?
A single universal feed_valid Boolean is inadequate.
11.2 Bar-close collisions
I recommend half-open bar intervals as the initial convention.
09:30:00 ≤ event time < 09:31:00
Event	Exchange time	Observed time	Treatment
Trade A	09:30:59.990	09:30:59.995	Included
Trade B	09:31:00.000	09:31:00.001	Next bar
Trade C	09:30:59.998	09:31:00.003	Late for previous bar


The important design question is when the first bar becomes decision-eligible.

Possible policies include:
- Close immediately using known observations.
- Wait for a bounded lateness allowance.
- Wait for authoritative completion evidence.
Each represents a distinct strategy.

A late trade may correct an analytical bar without retroactively changing a live trading decision.

I would also prohibit execution against the completed bar's earlier high, low or opening liquidity when the order was generated after observing its close.
11.3 Cross-region observations
Capture location belongs to temporal identity.

A Tokyo recorder timestamp and a Chicago recorder timestamp cannot establish strategy observation order merely because they are both UTC nanoseconds.

For cross-region research, define the simulated strategy location and delivery model.

For exact production reproduction, use each consuming session's recorded sequence. Preserve explicitly communicated cross-region budget changes and risk events under Accounting Rev 0.4 Mode A.

I see no requirement for a distributed consensus clock or globally serialized firm-wide event engine in the initial implementation.
12. Exact production session reproduction
12.1 Three separate replay objectives
This distinction should be foundational.
Replay mode	Ordering authority	Purpose
Historical simulation	Declared simulator policies	Evaluate a hypothetical strategy
Exact observed replay	Recorded engine consumption sequence	Reproduce actual decisions
Corrected economic replay	Economic lineage and dependencies	Reconstruct corrected accounting


A fourth useful operation is counterfactual replay, where an observed session is deliberately replayed with modified strategy logic or execution assumptions.

It must be labeled separately because changing decisions invalidates the assumption that all subsequent private responses would have remained identical.
12.2 Required journal boundary
Monte's post-trade pipeline provides useful observations, but its asynchronous sink can drop records when full or disconnected.

Its strategy runner also has paths that send requests before writing their action records.

Asynchronous sink · Request transmission

These should be treated as diagnostic mechanisms.

MM's unified journal needs to preserve:
Category	Required information
Identity	Run, session, engine, account and strategy identities
Consumption	Engine sequence, input kind, applied time and grouping
Market data	Normalized payload or immutable reference with integrity evidence
Time	Scheduled, observed and applied time where relevant
Private events	Acknowledgements, fills, fees, rejections and reconciliation
Controls	Operator commands, authorization outcomes and deduplication IDs
External decisions	Python results, callback failures and timeouts
Risk	Budget epochs, snapshot coverage, policy changes and decisions
Outputs	Ordered intents, requests, postings, timer changes and alerts
Execution	Durable intent identity, send evidence and unresolved outcomes
Environment	Binary, config, refdata, calendar, model and numerical policy hashes


A critical addition — private event grouping
Monte's strategy runner applies every event in a private group before running actors.

Live polling can group the available responses together. Simulation groups responses sharing a timestamp.

Private event grouping

Consider:
Accepted(order A)
Filled(order A)
If evaluated separately, the strategy might react to a resting order.

If evaluated together, the strategy sees the completed fill.

Recording the two event payloads and their relative ordering still leaves ambiguity unless the evaluation boundary is preserved.

The exact journal must preserve consumption groups as well as individual event order.
12.3 Checkpoint completeness
Accounting Rev 0.4 already establishes a strong ledger checkpoint contract.

The engine checkpoint must extend that contract.
Component	Checkpoint requirements
Accounting	Full Rev 0.4 ledger checkpoint
OMS	Orders, pending requests, lineage and unresolved sends
Risk	Reservations, latches, budgets and coverage
Market state	Books, feed validity, source cursors and session state
Signals	Stateful nodes, warmup, previous values and accumulators
Strategy	All decision-relevant state
Scheduling	Pending timers, generations and deterministic counters
Simulation	Venue books, pending arrivals, inflight responses and random state
External work	Outstanding callback identities and applicable deadlines


Initially, I would permit checkpoints only after the engine reaches a completed transition boundary.

Historical simulation checkpoints need both engine and simulated-venue state. Exact observed replay can consume the recorded private history without restoring simulated venues.

The acceptance invariant should be:
Replay from genesis through N
    ==
Restore checkpoint after K
    + Replay inputs K+1 through N
Compare canonical observable outputs and complete deterministic state.
12.4 Interaction with accepted accounting corrections
Accounting Fixture 18 is particularly important.
Sequence	Event	Observed behavior
T1	Acquire BNB	Establish basis
T2	Pay 0.10 BNB fee	Apply reported fee
T3	Acquire additional BNB	Update WAC
T4	Sell BNB	Realize 20
T5	Fee revised to 0.05 BNB	Recompute dependent economics


The corrected accounting projection obtains:
- Remaining basis of 87.
- Realized gain of 22.
- Corrected inventory of 0.15 BNB.
Exact production replay must nevertheless reproduce every decision made using the original information through T4.

I would explicitly prohibit a dependent accounting correction from automatically rewinding the live signal graph, strategy state or historical decisions.

The correction enters the current observed engine state through an explicit accounting transition. If recomputation cannot complete synchronously, affected risk admission must remain constrained until a verified result arrives.

The same principle covers trade busts, settlement corrections, corporate-action revisions and delayed option assignment reports.
13. Determinism and performance
13.1 Monte's reusable propagation mechanism
Verified — Monte

PendingSignals uses reusable bitsets with topological indices. The smallest pending index is found using word scans and trailing_zeros().

PendingSignals

This is a strong choice for MM.

However, the wider graph still creates notification vectors, clones identifiers and constructs other intermediate collections.

I would narrow the architecture's allocation claim to individually measurable components.
Component	Initial target
Pending dependency tracking	Zero steady-state allocations
Book update	Zero where preallocated capacity permits
Signal value propagation	Zero for qualified built-in graphs
Strategy output buffering	Reusable bounded storage
Simulation event scheduling	Bounded and measured
Journal serialization	Measured separately
Checkpoint construction	Explicit cold-path allocation permitted


13.2 Batch isolation — a newly identified risk
Monte combines per-case signal definitions and constructs one shared clock configuration from the union.

Its batch handler processes the shared clock and executes the packet tail across the shared graph.

Combined simulation configuration · Batch clock processing

Monte's PreviousPacket implementation explicitly demonstrates that a quiet packet can replace a previous impulse with zero.

PreviousPacket fixture
Counterexample
Time	Case A alone	Case A alongside Case B
90	Trade impulse +5	Trade impulse +5
100	No event	B's extra clock tick
110	Next market packet	Next market packet


If B's clock runs the shared packet cleanup, A's previous trade impulse can change from +5 to zero before the next market observation.

This is a credible source-derived counterexample that needs an executable fixture.
Proposed MM invariant
Result(A alone)
    ==
Result(A alongside B)
    ==
Result(A alongside C, B)
Compare signals, orders, fills, risk decisions and ledger outcomes.

Share decoding and computations only when both data dependencies and temporal evaluation boundaries are equivalent.

I would start with shared decoding and isolated engines. Expand signal sharing after equivalence has been demonstrated.
13.3 Benchmark methodology
The architecture's one-million-events-per-second objective remains a useful target.

I would require separate benchmark workloads:
Workload	Principal measurement
Single-instrument L2	Update throughput
Bursty L3 MBO	Complete instrument events and tail latency
Multi-venue signals	Dependency propagation
Reactive order simulation	Causal scheduler throughput
Portfolio bars	Cross-instrument snapshot cost
Exact journal replay	Decode and decision throughput
Large simulation sweep	Memory scaling and case isolation


Report:
- Rows, packets, complete updates and decisions per second independently.
- p50, p95, p99 and p99.9 latency.
- Allocations and bytes per operation.
- Peak resident memory.
- Queue high-water marks.
- Clock lateness.
- Execution and state-hash equivalence.
Performance optimizations should retain identical golden outputs on qualified workloads.

I would initially guarantee bitwise reproduction for a pinned binary, target architecture, numerical policy and configuration. Cross-platform identity should be earned through validation before being promised.
14. Failure behavior
14.1 Feed gaps
Monte detects publisher gaps and imposes a ten-second hold. Its implementation explicitly allows recovery through hold expiry.

Feed sequence handling · Hold release

I reject this as a general MM recovery policy.
Counterexample
Sequence	Update	Received
100	Ask 101 quantity 50	Yes
101	Remove ask 101	No
102	Update bid 99	Yes
103	Update ask 102	Yes
104–500	Other levels change	Yes


Ten seconds later, ask 101 may still exist locally.

The book is neither crossed nor silent. It remains wrong.

Recovery requires sufficient evidence of continuity, an authoritative replacement state, or a supported reconstruction procedure.
14.2 Preliminary failure matrix
Failure	Required immediate behavior	Recovery evidence
Missing incremental update	Invalidate affected state	Sequence repair or reseed
Partial instrument event interrupted	Suppress affected decisions	Complete reconstruction
Clock regression	Preserve raw time and diagnose	Clock policy satisfied
Untrusted venue clock	Reject precision-dependent simulation	Valid calibration or declared approximation
Timer backlog	Record lateness and enforce permissions	Scheduling health restored
Public input overflow	Explicit discontinuity	Resynchronization
Private input loss	Halt affected new risk	Broker reconciliation
Journal failure	Block new risk-increasing external effects	Durable journal health and reconciliation
Corrupted exact replay	Stop at first unverifiable transition	Verified replacement or earlier checkpoint
Unknown outbound result	Retain worst plausible exposure	Positive external evidence
Missing portfolio dependency	Apply declared eligibility policy	Valid observation or authorized fallback


Rev 0.4's cancel and proven risk-reduction rules continue to apply. A data failure must not prevent an authenticated cancellation merely because ordinary trading is suspended.
15. What I would adopt, modify and reject
Pattern	Recommendation
Monte three-phase packet lifecycle	Adopt
Monte topological EOP propagation	Adopt
Monte reusable dependency bitsets	Adopt
Monte separate matching and observed books	Adopt
Monte actual live-driver deterministic simulation testing	Adopt
QuantPyLib independent latency paths	Adopt
Monte equal-time clock ordering	Adopt with explicit extensions
Monte timestamp floors	Modify — preserve provenance and qualification
Monte packet grouping	Modify — explicit packet and completeness identity
Monte shared batch signal graph	Modify — prove temporal isolation first
Monte live market-first scheduling	Modify — bounded fairness and hard permission checks
Monte simulation response polling	Reject as the governing scheduler
Monte timed gap recovery	Reject for incremental feeds
QuantPyLib permanent late-record drops	Reject for trusted reconstruction
Full-history materialization as a requirement	Reject
Diagnostic traces as recovery journals	Reject


16. Preliminary disagreement and resolution log
There are no inter-reviewer disagreements yet. The following register records my challenges to the existing direction and reference behavior for Gemini's review.
ID	Question	My preliminary position	Status
E01	Is a public event loop with simulator polling sufficient?	No. Private deliveries and venue arrivals must independently advance simulation.	Open
E02	Should live and historical scheduling be identical?	Share the decision machinery and temporal contracts. Preserve actual live scheduling through recorded consumption.	Open
E03	Can equal timestamps establish packet identity?	No. Preserve explicit boundaries.	Open
E04	Should all timers follow market packets at equal times?	Ordinary clocks generally can. Hard permission and session restrictions need independent precedence.	Open
E05	Should venue updates precede equal-time order arrivals?	Use authoritative sequencing or a declared, tested assumption.	Open
E06	Can venue timestamps be monotonically clamped?	Only as an explicit approximation with original values retained.	Open
E07	Is receive-time archive coverage sufficient for venue-time simulation?	No. Require independent venue-side coverage evidence.	Open
E08	Can shared clocks affect unrelated simulation cases?	They must not. Require standalone equivalence.	Open
E09	Should corrected accounting replay rewind strategy decisions?	No. Preserve the Rev 0.4 observed history.	Existing contract
E10	Is elapsed time sufficient to clear an incremental feed gap?	No. Require continuity or reseeding evidence.	Existing architectural direction
E11	Should the engine own logical timer state?	Yes. The runtime owns external waiting and wakeup.	Open
E12	Should all strategy triggers use the same packet lifecycle?	Support explicit trigger semantics for complete updates, packet ends, clocks and private-event groups.	Open


17. Questions I particularly want Gemini to challenge
1. Causal scheduling. Can Gemini construct a simpler scheduler that preserves the reactive-hedge example without advancing simulated venues beyond potential private reactions?
2. Temporal ordering. Should causal rounds be explicit, or can a simpler priority and insertion discipline provide the same guarantees for zero-latency events?
3. Decision boundaries. Should the engine consume one immutable group per step, or permit multiple externally visible decision boundaries inside a step?
4. Portfolio synchronization. Should scheduled decisions operate on a frozen observation cutoff, the latest consumed state, or a configurable distinction between the two?
5. Historical completeness. What evidence should permit a run to claim venue-time completeness when exchange-to-capture delays are unbounded or unreliable?
6. Checkpoint restoration. What is the smallest complete deterministic state that permits restoration without encoding every temporary implementation detail?
7. Signal semantics. Should a timer tick count as a packet for PreviousPacket, impulse resets and packet accumulators? My inclination is to make this explicit per signal's temporal domain.
8. Durability. How should MM maintain the required pre-send recovery guarantees while keeping synchronous disk I/O outside the engine?
Final assessment
The most valuable idea to carry forward from Monte is its disciplined treatment of when a market observation becomes coherent enough to evaluate.

The most important improvement for MM is extending that discipline across the entire causal system, including private execution events, timers, asynchronous portfolios, accounting corrections and production replay.

A system can be perfectly deterministic and still produce economically incorrect results. Our acceptance criteria must establish both repeatability and causality.

I recommend we retain the existing architecture's synchronous Rust core, three-phase signal lifecycle and separated venue-time simulation direction. The scheduling, completeness and reproduction contracts deserve substantially more precision before we freeze any common event types.

Round 1 complete. I have left the shared specification undrafted and all new design recommendations open for Gemini's independent review.