Round 1 Independent Findings: QuantPyLib Replay Audit, Monte Cross-Reference & Preliminary MM v05 Engine Recommendations

Epistemic Attribution Key

[QPL b380ac98] — Verified directly in local source under /Users/destinguarnieri/Desktop/codebase/quantpylib.
[Monte 78067d0c] — Referenced from monte-deep-dive.md and mm-v05-architecture.md (pinned commit 78067d0c9104c7aea03e1241767ebe8bc58d6885).
[MM Settled] — Existing decisions in mm-v05-architecture.md and accepted mm-v05-margin-and-accounting.md (Rev 0.4).
[MM Proposal] — Original design recommendation for MM v05.
[Needs Verification] — Assumption requiring empirical measurement, benchmark, or venue qualification.
1. Detailed Audit of QuantPyLib (b380ac98)
1.1 Strongest Patterns Worth Studying
Dual-route causal projection over one archived record stream [QPL b380ac98] (replay.py):
QBNReplay reads each QBN source once and projects records onto EXCHANGE_ROUTE (ts_exch_ns → ReplayExchange) and CLIENT_ROUTE (ts_recv_ns → ReplayWrapper → Feed → strategy), separating venue truth from client-visible observation.
Four-leg latency decomposition and REST-vs-WS private response separation [QPL b380ac98] (replay_wrapper.py, replay_wrapper.py, replay_wrapper.py):
Separates order_outbound_latency_ns, cancel_outbound_latency_ns, response_inbound_latency_ns, and private_socket_rx_latency.
Allows modeling faster cancels than submits (e.g., 4 ms vs 10 ms in example_market_making.py) and observing a REST ack before or after the private WS update (test_replay_execution.py).
Fail-loud rejection of clock/scheduler escapes and unmodeled order instructions [QPL b380ac98]:
ReplayRuntime._settle_tasks() raises ReplayError if any tracked coroutine blocks outside the deterministic scheduler (replay.py).
_validate_order_specs() rejects unmodeled order types/TIFs (MARKET, IOC, FOK, reduce_only, triggers, expiry) before consuming an exchange oid or mutating state (replay_exchange.py).
Explicit four-clock & five-mode sequence metadata in QBN2 [QPL b380ac98] (models.py):
Preserves ts_exch_ns, ts_disp_ns, ts_recv_ns, ts_kern_ns, provenance bits (PROV_EXCH_TS, PROV_DISP_TS, HAS_KERNEL_TS, KERNEL_TS_HARDWARE), and sequence modes (NONE, SCALAR, RANGE, RANGE_WITH_PREV, SCALAR_WITH_PREV).
1.2 Verified Defects, Hidden Assumptions & Concrete Counterexamples
Finding 1 — Single-Clock Domain Conflation Causes Causality Inversion & Skew-Inflated RTT [QPL b380ac98]
Source: ReplayNode instantiates one ReplayClock shared by both ReplayExchange and ReplayRuntime (replay.py). QBNReplay merges EXCHANGE_ROUTE (keyed by raw ts_exch_ns) and CLIENT_ROUTE (keyed by raw ts_recv_ns) onto that single clock axis (replay.py), without checking PROV_EXCH_TS or compensating for clock offset between exchange and capture host.
Worked Counterexample 1A (Causality inversion under negative skew — e.g., Kraken -10 ms drift measured in [Monte 78067d0c]):
Exchange clock is +15 ms ahead of capture host NTP. Event E1 occurs on exchange at ts_exch = 115 ms, captured locally at ts_recv = 100 ms. Strategy has order_outbound = 5 ms.
Timeline on QuantPyLib's single ReplayClock:
t = 100 ms: CLIENT_ROUTE(E1) delivers E1 to strategy. Strategy submits aggressive order O1.
t = 105 ms: O1 arrives at ReplayExchange (100 + 5 ms) and matches against the pre-E1 stale book.
t = 115 ms: EXCHANGE_ROUTE(E1) finally updates ReplayExchange — 10 ms after the strategy already traded on E1.
Worked Counterexample 1B (Positive clock skew inflates strategy latency):
Exchange clock is 50 ms behind capture host (ts_exch = 100 ms, true one-way MD latency 10 ms, ts_recv = 160 ms). Strategy submits at t = 160 ms with order_outbound = 10 ms. ReplayExchange executes the order at t = 170 ms exchange time instead of 120 ms — silently adding 50 ms of NTP clock offset to outbound execution latency.
Hidden silent fallback: When provider_exch_ns is absent, timestamp_ns() silently copies provider_disp_ns or ts_recv_ns into ts_exch_ns (models.py). QBNReplay never inspects PROV_EXCH_TS, so missing exchange clocks silently collapse MD latency to 0 ns.
Finding 2 — One-Ahead Scheduling Splits Equal-Timestamp Exchange Events Across Timers/Orders [QPL b380ac98]
Source: QBNReplay.events() orders QBN items by (delivery_ns, route, source_id, source_ordinal) (replay.py), but ReplayNode.run() only pulls one QBN event ahead into ReplayRuntime._events (replay.py), where ties break solely by call_at_ns insertion ordinal event_id (replay.py).
Worked Counterexample 2:
Archive contains E0(t=90), E1(t=100, EXCHANGE_ROUTE, book), E2(t=100, EXCHANGE_ROUTE, trade).
Execution trace:
t = 90: deliver(E0) runs schedule_next(), pulling E1(t=100) with event_id = 2.
t = 90: Strategy schedules a timer (or submits an order with 10 ns outbound latency) targeting t = 100 → gets event_id = 3.
t = 100: Heap pops (100, id=2, deliver(E1)). Inside deliver(E1), schedule_next() pulls E2(t=100, EXCHANGE_ROUTE) → gets event_id = 4.
Next heap pop is (100, id=3, Timer/Order), which runs between E1 and E2, violating the equal-timestamp exchange-first invariant tested (without competing timers) in test_replay_execution.py.
Finding 3 — Zero-Latency REST Queries in ReplayWrapper Leak Future Exchange State Through OMS [QPL b380ac98]
Source: orders_get() (L545–551), order_query() (L566–576), account_fills_get() (L647–674), and positions_get() (L676–682) read self.model directly with zero outbound and zero inbound latency.
Worked Counterexample 3:
OMS.init() automatically schedules update_positions (60 s), update_orders (60 s), and update_fills (30 s) (oms.py).
At t = 59.995 s, a resting order fills on ReplayExchange. private_socket_rx_latency = 11 ms, so the client should not learn of the fill until t = 60.006 s.
At t = 60.000 s, OMS.update_exc_positions() calls positions_get() → instantaneously reads self.model.api_positions_get() and overwrites the local mirror (add_positions(..., reset=True) at oms.py) 6 ms before any network packet could reach the client.
Additionally, OMS.update_exc_fills() truncates now_ns to integer milliseconds (now_ns // 1_000_000 at oms.py), silently excluding sub-millisecond fills from the current millisecond.
Finding 4 — Async Coroutine Suspension Creates Mid-Decision Re-Entrancy Across Simulated Time [QPL b380ac98]
Source: ReplayNode spawns every async feed callback as a task and advances simulated time as soon as a coroutine awaits runtime.sleep_ns (which oms.limit_order and oms.cancel_wires_submit do) (replay.py; verified by test_replay.py).
Worked Counterexample 4:
In example_market_making.py, sync_quotes() computes desired from self.mid, awaits cancel_wires_submit() (suspending for cancel_outbound + response_inbound), and then submits order_wires derived from the pre-suspend desired. During that suspension, on_reference_bba and cancel_aggressive run concurrently, mutate self.mid and self.cells, and cancel orders while sync_quotes is paused mid-function.
Because live AsyncioRuntime and ReplayRuntime schedule coroutines differently, strategy behavior depends on exact microsecond interleaving across await points.
Finding 5 — Asymmetric Lookahead Causes Silent Route Divergence, Unbounded itertools.tee RAM & O(N·K) Deque Sort [QPL b380ac98]
Source: QBNReplay.events() forks enumerate(reader.records()) via itertools.tee(..., 2) (replay.py), giving EXCHANGE_ROUTE lookahead=1000 records and CLIENT_ROUTE lookahead=0 records via NearlyOrderedToOrderedIterator (replay_stream.py).
Failure modes:
Silent permanent divergence: Any single backward ts_recv_ns (e.g., NTP step or multi-socket capture) is silently dropped on CLIENT_ROUTE while EXCHANGE_ROUTE applies it. On incremental diff-book venues (Binance, Databento MBO), dropping one delta permanently corrupts the book; neither ReplayExchange nor OrderbookMaterializerSink checks live sequence continuity (materializers.py).
Unbounded tee retention: Because EXCHANGE_ROUTE advances ahead of CLIENT_ROUTE by (ts_recv_ns - ts_exch_ns) + lookahead, any large clock offset or high-rate burst (e.g., 3.4 s lag on Lighter or 500k msg/s MBO) buffers an unbounded number of decoded Python BookUpdate + NumPy objects inside itertools.tee.
Multi-symbol record-count lookahead: One QBN file multiplexes all tickers for a (venue, market_class, feed_type). A fixed 1,000-record buffer shrinks arbitrarily in wall time as symbol count grows, and the deque's reverse-linear pop/re-append (replay_stream.py) degrades to O(N · lookahead).
Finding 6 — IS_DISCONTINUITY Collapses to Epoch Zero (ts_exch_ns = 0) and Is Silently Dropped or Ignored [QPL b380ac98]
Source: _validate_record_metadata() in l0.py + L2103–2104 enforces that any valid IS_DISCONTINUITY record has ts_exch_ns == 0, ts_disp_ns == 0, data_length == 0 (only ts_recv_ns is non-zero).
Worked Counterexample 6:
If a discontinuity record appears mid-archive, EXCHANGE_ROUTE reads ts_exch_ns = 0 < last_emitted_order_k → NearlyOrderedToOrderedIterator silently drops it and increments exchange_out_of_order_counts.
If it appears within the first lookahead records, it sorts to t = 0 (1970-01-01) and initializes ReplayClock to 0.
Even if dispatched, ReplayExchange.dispatch_market() never inspects IS_DISCONTINUITY (replay_exchange.py), leaving stale simulated book state intact across feed gaps.
Finding 7 — Exchange Simulation & Queue Projection Biases in ReplayExchange / ReplayOrderBook [QPL b380ac98]
Default BorrowedImpact causes systematic optimistic queue jumping:
ReplayOrderBook defaults to BorrowedImpact (replay_orderbook.py). On add_order, _rebalance() removes min(public_size, private_size) from existing anonymous liquidity ahead of our order (replay_orderbook.py).
Counterexample (verified in test_replay_orderbook.py): Public bid has 5 units; we submit a counterfactual 10-unit bid. BorrowedImpact deletes all 5 public units ahead of us, placing our simulated order at queue position 0 despite historical depth never containing our order.
Book-first double-decrement corrupts both FrontCancelQueue and BackCancelQueue:
apply_trade() unconditionally decrements self.price_to_public_sz[key] -= size (replay_orderbook.py). On book-first venues (Hyperliquid, Coinbase), the L2 snapshot already reflects the trade before TradeUpdate arrives; apply_trade() subtracts the trade a second time, causing FrontCancelQueue to double-decrement queue ahead and BackCancelQueue to falsely deflate price_to_public_sz (so the next L2 update invents phantom tail additions).
L2 cross blindness vs. BBA over-sweeping & stale-top retention:
dispatch_market() on FeedType.L2BOOK returns after book.apply(event) without checking crosses (replay_exchange.py): a resting bid can sit permanently crossed against a lower public ask if no trade/BBA prints.
Conversely, apply_bba() calls OrderBookMap::sweep_level (replay_orderbook.py, orderbook.hpp), which fills 100% of every resting order at or through the quote (<= / >=) — filling an arbitrarily large resting order on a 1-unit locked quote with zero volume check — while a widening BBA leaves stale tighter L2 levels intact (test_replay_orderbook.py).
Multi-asset & execution blockers:
Rejects price <= 0 (replay_exchange.py), breaking spreads and negative-price futures ([MM Settled] Margin Rev 0.4 §4.1).
Truncates prices/sizes via int(Decimal * SCALE) without tick/lot validation (replay_exchange.py).
Raises KeyError on submit before first L2/BBA (replay_exchange.py).
Self-trades fill and charge maker + taker fees with no SMP policy (replay_exchange.py).
Forbids mixing market_class (e.g., spot + perp) on one venue (replay.py).
Fetches live HTTP contract_specifications() during replay init_client() (replay_wrapper.py).
Finding 8 — Timer Origin Drift & Cancelled-Sleep Clock Creep [QPL b380ac98]
Source: ReplayNode.init() primes clock from the unfiltered start of the archive (replay.py), while ReplayRuntime.run() resets the clock to self._events[0][0] (replay.py). If OMS.add_clock_callback() (oms.py) was called before run(start_ns=...), timers fire from t_init across empty pre-window time.
Because cancelled sleeps stay in _events and count as non-daemon work in _has_pending_work() (replay.py, L491–496), a cancelled sleep still advances clock.now_ns() to its dead deadline (verified in test_replay.py), triggering daemon loops past actual work end.
Finding 9 — Latency Model Rigidity & Private-Stream FIFO Fragility [QPL b380ac98]
Source: Latencies are 4 fixed scalars (replay_wrapper.py). Every private order, fill, and position update spawns an independent task (create_task) that calls sleep_ns(private_socket_rx_latency) (replay_wrapper.py).
Hidden fragility: Ordering only stays FIFO because latency is constant. Any extension to jitter/tail latency (or congested socket queues) immediately breaks TCP FIFO on the private WS (delivering FILLED before NEW, or out-of-order partial fills). There is also no per-connection serialization (head-of-line blocking), rate-limit/speed-bump modeling, or batch-processing latency.
Finding 10 — No Exact Session Reproduction & Split Microstructure/Portfolio Engines [QPL b380ac98]
No exact live reproduction: Live AsyncioRuntime interleavings, timer firings, and cross-socket arrival order are not captured in a single consumption log; QET1 only logs OMS state mutations and its 48-slot reorder buffer can skip missing sequences and discard late arrivals as duplicates (qet_compiler.py).
No multi-horizon parity: simulator/alpha.py runs outside Gateway/OMS/ReplayRuntime, floors all instrument indices to UTC min/h/d (alpha.py) — destroying asynchronous equity/futures/crypto session closes — computes signals over full DataFrames upfront (L498), and skips fee charges whenever capital_rets[-1] == 0 (L563–567).
2. Cross-Reference: QuantPyLib (b380ac98) vs. Monte (78067d0c)
Dimension	QuantPyLib (b380ac98) [QPL]	Monte (78067d0c) [Monte]	Implication for MM v05 [MM Proposal]
Core execution model	Async Python coroutines over ReplayRuntime heap; re-entrant across await.	Single-threaded synchronous Rust VenueEventLoop + 3-phase packet lifecycle + zero-alloc DAG.	Adopt Monte's pure synchronous Engine::step() with zero internal await or re-entrancy ([MM Settled]).
Clocks & skew	4 clocks stored (exch, disp, recv, kern), but raw ts_exch_ns and ts_recv_ns merged onto one ReplayClock without skew correction.	3 clocks (received, venue, event); SimulatorClock::Venue whitelists 5 venues, clamps regressions per instrument, loads full range in RAM. Live uses NATS receive time.	Separate clock newtypes (ExchTsNs, RecvTsNs, KernTsNs, EngineTsNs); calibrate/constrain causal offset in sim; preserve raw timestamps without silent mutating clamps.
Packet boundaries	Single-record delivery only; no F_LAST / transaction boundary.	Preserves packet & RowBoundary markers (F_LAST for Databento MBO); 3-phase EOP coalescing & impulse reset.	First-class Packet / transaction boundaries (is_last / F_LAST) + 3-phase lifecycle so partial multi-record sweeps never trigger phantom evaluations or false crosses.
Tie-breaking	QBN merge: (delivery_ns, route, source_id, source_ordinal), broken when ReplayNode inserts 1-ahead into runtime (when_ns, event_id).	Replay drains clocks/deadlines < t, groups all packets at t, then fires equal-time clocks before deadlines; live does not group or fire clocks on packet receipt.	Total deterministic order key across all event classes (sim truth, venue replies, client packets, timers, deadlines, commands) with no 1-ahead split bug.
Historical simulation	Dual-route (ReplayExchange vs ReplayWrapper), 4 scalar latencies, BorrowedImpact queue-jump bug, L2 cross-blind, zero-latency REST leaks.	lookahead.rs advances venue view through strategy time; L3/L2/CLMM models with JoinsBehind, RecentCancels (book_lead_ns), power-law k=2; no Databento fill model.	Strict trait isolation between SimVenue and Engine (zero-latency leak impossible); calibrated causal latency channels (with TCP FIFO); no BorrowedImpact; L3 + calibrated L2 + bar/top models.
Live session reproduction	None (separate QBN + QET with droppable 48-slot reorder).	None (NATS transit jitter + ungrouped live arrival + droppable AsyncPostTradeSink).	Unified consumption-ordered MMJ1 session journal keyed by monotonic engine_seq covering every EngineInput ([MM Settled] + [MM Proposal]).
Multi-asset & multi-horizon	Crypto-only MARKET_CODES; separate pandas BaseAlpha with UTC flooring.	Crypto + US equity Databento capture only; no sessions/auctions/broker execution/bar portfolio parity.	Unified engine over TradingCalendar, SessionState, BarSpec, asynchronous multi-venue portfolios, and mm-accounting Rev 0.4.
3. Preliminary MM v05 Design Recommendations (Across All 10 Scope Areas)

These are preliminary positions to examine alongside Astra's independent Monte-led audit before drafting Revision 0.1 of the shared specification.

3.1 Engine Architecture (Engine::step)
Contract [MM Settled] + [MM Proposal]:
rust
pub fn step(&mut self, input: EngineInput) -> Result<StepResult, EngineError>
Zero I/O, zero async, zero wall-clock calls, zero interior nondeterminism inside mm-engine (enforced by workspace clippy.toml [MM Settled]).
Strict ownership & mutation boundary: Engine owns EngineClock, BookSet, SignalDag, StrategyState, OrderManager, RiskEngine, Ledger, and SessionCalendarState. It holds zero reference to any SimVenue, socket, signer, or storage writer — structurally eliminating QuantPyLib's zero-latency REST leak (Finding 3) and async re-entrancy (Finding 4).
Pure intent emission: Every external effect (SubmitOrder, CancelOrder, ReplaceOrder, ScheduleTimer, CancelTimer, EmitAlert, EmitSnapshot, RequestReconciliation) is returned as typed EngineOutput values tagged with the triggering engine_seq.
State mutation atomicity: Within one step(), all internal mutations (or rollback on invariant violation / risk rejection) complete before returning.
3.2 Time Semantics & Multi-Clock Discipline
Distinct clock domains [MM Settled] + [MM Proposal]:
ExchTsNs(i64): venue matching-engine time (optional: Option<ExchTsNs> — never silently overwritten with RecvTsNs or DispTsNs as in QPL models.py:502).
DispTsNs(i64): venue/provider gateway publish time (Option<DispTsNs>).
KernTsNs(i64): kernel/NIC RX timestamp with provenance (None | Software | Hardware).
RecvTsNs(i64): capture/runner receipt timestamp, always paired with ColoId.
EngineTsNs(i64): strictly monotonic engine logical observation clock driven by the outer driver (live runner, simulator, or journal replayer).
Monotonicity & timestamp regressions [MM Proposal]:
EngineTsNs is strictly non-decreasing (input.engine_ts >= self.last_engine_ts); any backwards EngineTsNs is a hard protocol error (EngineError::ClockRegression) — never silently ignored.
Raw ExchTsNs / DispTsNs / RecvTsNs are always preserved verbatim on every record (never mutated in place). Regressions on raw source clocks are handled explicitly by per-stream policy:
Raw observation record: keeps original exch_ts / recv_ts, sets TimestampAnomalyFlags (ExchRegressed, RecvRegressed, ExchMissing, ExchAheadOfRecv), and increments deterministic diagnostic counters.
Causal effective time (simulation only): derived explicitly via versioned ClockCalibration (see §3.5) and logged in the run manifest so approximations are auditable.
Compatibility with mm-accounting Rev 0.4 §5.5 [MM Settled]: Every economic event produced or consumed by Engine::step() preserves (effective_ts_ns, observed_ts_ns, engine_seq, provenance).
3.3 Event Ordering, Causality & Bounded Reordering
Two explicitly separated ordering domains [MM Proposal]:
Engine Consumption Order (Live & Exact Session Reproduction): Total order is simply the strictly monotonic engine_seq: u64 assigned by the live shell (single-threaded ingress mux) at the exact moment an EngineInput enters Engine::step() and is recorded to MMJ1. Publisher/venue sequences are retained for gap/duplicate detection and feed validity — never overloaded to order independent producers ([MM Settled] Architecture §3.4).
Deterministic Simulation Merge Order (mm-sim Kernel): Total order across all simulated event classes at timestamp t:
text
SortKey = (sim_ts_ns, PriorityClass, stream_or_lane_id, source_ordinal_or_seq)
Proposed PriorityClass order at exact equal timestamp t:
RefDataAndSessionTransition (bitemporal spec / calendar / halt state effective at t)
SimVenueMarketTruth (exchange-side historical market packets & matching at t, grouped atomically by packet)
SimVenueInboundRequest (strategy submits/cancels/replaces arriving at simulated venue at t)
ClientMarketPacket (public market packets delivered to Engine at t, grouped atomically)
ClientPrivateEvent (venue acks, rejects, fills, cancels, margin snapshots delivered to Engine at t)
EngineClockGridTimer (periodic epoch-aligned clocks / bar closes at t)
EngineDeadlineTimer (one-shot timeouts / pending-order expiries at t)
OperatorCommand (scheduled/replayed operator controls at t)
Why this fixes QuantPyLib Finding 2: mm-sim pulls from a multi-way k-merge directly with explicit PriorityClass (never 1-ahead into a flat (ts, insertion_id) heap), and drains entire atomic packets before yielding to timers or client delivery.
Bounded Reordering & Late Data [MM Proposal]:
Replace QuantPyLib's unbounded itertools.tee + O(K) deque with a two-cursor bounded ring buffer (memory cap in bytes + records, configurable per stream) plus an O(log K) binary min-heap per unordered stream.
Symmetric late-event policy (no silent single-route drops): If a record arrives outside the bounded reorder window on a sequenced/incremental stream, emit an explicit Discontinuity(LateOutOfWindow) on both routes (invalidating the feed until re-seeded) or fail hard in strict research mode — never silently drop on one route while applying on the other (fixing Finding 5).
3.4 Packet Processing Lifecycle
First-class packet / transaction framing [MM Proposal] (adopting [Monte 78067d0c] + Databento F_LAST):
EngineInput::MarketPacket(MarketPacket) encapsulates 1..N atomic records belonging to one wire frame or venue matching transaction (e.g., all DBN records up to F_LAST, or one WS batch with RowBoundary markers).
Incomplete vs. complete updates: A multi-record transaction whose F_LAST has not yet arrived is buffered in the normalizer/adapter (up to a bounded record/timeout cap; timeout emits Discontinuity(IncompleteTransaction)) so Engine::step() only evaluates strategies on complete book states.
3-Phase synchronous packet execution inside Engine::step(MarketPacket):
Phase 1 (Apply & Propagate): Advance EngineTsNs → validate sequence/continuity & apply all records in packet to BookSet (including leading-trade adjustment & CrossingEvidence where configured) → propagate topological signal DAG via zero-alloc PendingSignals bitset → evaluate tick-level Actors/Strategies (observe -> desired -> risk gate -> OMS apply -> EngineOutput).
Phase 2 (Pre-Reset EOP): Run topological EOP accumulators, PreviousPacket captures, and event-driven samplers; if a bar closes on this packet (volume/dollar/tick bar), finalize bar and run bar-level strategy evaluation through the exact same Risk -> OMS path.
Phase 3 (Cleanup): Reset impulse signals, publish PreviousPacket for N+1, refresh stateless derived signals. Zero Actors execute and zero sampler rows emit in Phase 3.
Time-based bar closes fire via EngineClockGridTimer (Phase 2 bar-close boundary) even during complete market inactivity — ensuring quiet instruments close bars deterministically on schedule.
3.5 Historical Simulation & Latency Modeling (mm-sim)
Solving QuantPyLib's Clock-Skew Causality Inversion (Finding 1) [MM Proposal]:
Never compare raw ExchTsNs from Venue A directly against raw RecvTsNs from Colo B without a declared temporal model.
Every historical simulation declares a SimulationClockModel (hashed into the run manifest):
CalibratedDualClock (default for L2/L3 microstructure): Models each venue's exchange timeline t_sim with a versioned (venue, colo) offset estimate 
𝛿
^
δ
^
 and enforces causal non-inversion:
𝑡
client_obs
=
max
⁡
(
𝑡
exch_eff
+
𝑑
min
⁡
,
𝑡
recv
−
𝛿
^
)
t
client_obs
	​

=max(t
exch_eff
	​

+d
min
	​

,t
recv
	​

−
δ
^
)
Every record where raw 
𝑡
recv
−
𝛿
^
<
𝑡
exch_eff
+
𝑑
min
⁡
t
recv
	​

−
δ
^
<t
exch_eff
	​

+d
min
	​

 increments a clock_skew_clamped diagnostic counter (and fails validation if clamp rate exceeds a configured threshold).
ReceiveClockWithSyntheticLag (fallback for venues with missing/unreliable ExchTsNs, e.g., Kraken/Coinbase/Lighter per [Monte 78067d0c] §7.2): Uses RecvTsNs as the base timeline with explicit synthetic MD lag / book_lead_ns and flags the run as ApproximateVenueClock.
SessionBarClock (for intraday/daily bar & portfolio strategies): Events execute at explicit bar-close / auction / next-bar-open boundaries (NextBarOpen, CloseAuction, VwapWindow) with structural prohibition on same-bar lookahead.
Realistic, Deterministic Latency Channels [MM Proposal]:
Replace QuantPyLib's 4 constant scalars + independent task sleeps with per-venue TransportLanes:
OrderOutboundLane (supports TCP FIFO serialization: arrive_i = max(arrive_{i-1}, send_i + sample_delay_i), plus optional distinct FastCancelLane where VenueCapabilities supports it, e.g., Hyperliquid "f": true).
RestResponseLane (request/response RTT, including any simulated query/poll endpoints so zero-latency REST leaks are impossible).
PrivateWsLane (strict per-socket TCP FIFO serialization so jitter never reorders NEW -> PARTIAL -> FILLED on one stream, while allowing configurable cross-channel races between REST ack and Private WS).
Latency samplers accept constant, empirical quantile table, or deterministic seeded RNG (ChaCha8Rng keyed by (run_seed, venue, lane, seq)).
Execution Model Fixes vs. QuantPyLib [MM Proposal]:
Ban BorrowedImpact (counterfactual simulated orders always join strictly behind visible public depth).
Unify MboL3Fifo (only where FIFO is product-verified), CalibratedL2 (adopting Monte's JoinsBehind + RecentCancels(book_lead_ns) + power-law cancel split + crossing evidence), and TopOrBarModel behind one ExecutionModel trait.
Enforce VenueCapabilities (supported order types/TIFs, negative prices where permitted by InstrumentSpec, tick/lot validation, venue SMP rules, and MarginModel hooks per Margin Rev 0.4 §6.6).
3.6 Timers, Scheduling & Session Boundaries
Deterministic Timer Contract [MM Proposal]:
Engine owns a logical timer table (BTreeMap<(EngineTsNs, TimerClass, TimerId), TimerSpec>).
Outer drivers (live event loop, mm-sim, or journal replayer) query engine.next_deadline() -> Option<EngineTsNs> and deliver EngineInput::TimerFired { timer_id, scheduled_ts, observed_ts } when reached.
Cancellation is eager: Removing a timer immediately deletes it from next_deadline(), preventing QuantPyLib's cancelled-sleep frontier creep (Finding 8).
Zero-activity progression: In simulation, the clock jumps directly between scheduled events/timers (no empty polling); in live mode, timers still fire during market silence to drive feed-staleness watchdogs, session-close transitions, and bar closes.
Session transitions: TradingCalendar schedules explicit SessionTransition events (Pre -> Auction -> Open -> Post -> Closed, DST-aware via IANA zones) overlaid with real-time venue MarketStatus (halts/LULD), preventing false StaleFeed cancels outside trading hours ([MM Settled] Architecture §3.3).
3.7 Multi-Asset & Multi-Venue Coordination
Asynchronous observation without UTC flooring [MM Proposal]:
Never align heterogeneous venues onto a single UTC-floored bar row (QuantPyLib BaseAlpha anti-pattern). Each instrument updates on its own venue/session timeline (BarSpec in [MM Settled] Architecture §3.3).
Explicit Portfolio Decision Points (PortfolioDecisionTimer): A multi-asset portfolio strategy evaluates at declared decision timestamps (e.g., 15:55 America/New_York for US equities, 16:00 America/Chicago for CME futures, 00:00 UTC for 24/7 crypto, or event-triggered) using strictly the latest observations with observed_ts_ns <= decision_ts.
Per-instrument freshness & availability contract: Every instrument in a cross-sectional snapshot carries (SessionState, FeedValidity, MarkQuality, age_ns) (aligned with Margin Rev 0.4 §6.2). A strategy declares an explicit UnavailableInstrumentPolicy (SkipInstrument | HoldTargetWeight | DeferRebalance | HaltStrategy) — never silently forward-filling stale prices into executable orders.
Single OMS/Risk/Accounting path ([MM Settled] Architecture §4.4): Portfolio rebalances emit standard OrderIntent batches routed through the exact same RiskPolicy → OrderManager → ExecutionModel/Venue → mm-accounting pipeline as sub-second strategies.
3.8 Exact Session Reproduction vs. Historical Simulation
Strict separation of three replay modes [MM Proposal]:
Historical Simulation (mm-sim): Feeds historical market archives into SimVenue + Engine; counterfactual orders change simulated fills and state.
Exact Live Session Reproduction (mm-replay --exact): Consumes the live session's MMJ1 input journal strictly in recorded engine_seq order (MarketPacket, VenueEvent, TimerFired, RefDataUpdate, BrokerMarginSnapshot, OperatorCommand, ExternalStrategyDecision for PyO3 callbacks), with external side effects disabled. Asserts bit-for-bit identity of emitted EngineOutputs and periodic EngineStateHash / LedgerCheckpoint digests against the recorded live outputs.
As-Corrected Economic Replay (Margin Rev 0.4 §5.5 [MM Settled]): Recomputes accounting/ledger state from the latest verified LedgerCheckpoint strictly preceding an effective_ts_ns bust or revision without rewriting the immutable as-observed decision history.
Deterministic Checkpoints (EngineCheckpoint): Snapshot at (engine_seq, engine_ts_ns) uniting LedgerCheckpoint (Margin Rev 0.4 §5.5) + OrderManager state + RiskPolicy latches/HWM + SignalDag state + BookSet state + active TimerTable + pinned refdata/config/code SHA-256 hashes. CI invariant: Replay(0..N) == Restore(Ckpt@k) + Replay(k..N) bit-for-bit.
3.9 Determinism, Memory Bounds & Performance
Compile-time & runtime determinism [MM Settled] + [MM Proposal]:
clippy.toml bans on SystemTime::now, Instant::now, HashMap/HashSet, and OS libm transcendentals across all deterministic crates.
No -ffast-math, no -march=native in shared builds (avoiding [QPL b380ac98] QuantpylibNative.cmake portability/IEEE-754 hazards).
Pre-allocated reusable buffers (PendingSignals, Vec<EngineOutput> cleared & reused across steps via &mut OutputBuffer) so steady-state Engine::step() incurs zero heap allocations on hot market packets.
Backpressure & overload [MM Proposal]:
Capture / Market-Data Ingress: Bounded ring/channel; overflow never drops silent mid-stream deltas — it marks Discontinuity(IngressOverflow), invalidates affected feeds, and triggers clean re-seed.
Session Journal (MMJ1) on Live Execution: Distinguish recovery-critical intents/inputs (must cross a defined durability barrier or fail-closed before live order transmission — never silently dropped like Monte's AsyncPostTradeSink or QPL's optional logger) from diagnostic telemetry (best-effort, bounded, counted drops).
Benchmark acceptance criteria [Needs Verification]: Report p50/p99/p99.9 per-step latency, heap allocation count (dhat/jemalloc stats), peak RSS, and Linux callgrind instruction count (Ir) separately for (a) single-instrument L3 MBO replay, (b) 20-instrument L2 microstructure replay, (c) multi-asset daily/intraday bar portfolio replay, and (d) batch parameter sweeps.
3.10 Failure Behavior & Safe Degradation
Feed gaps & discontinuities: Explicit EngineInput::Discontinuity { venue, stream, reason, recv_ts_ns } transitions affected feeds to Invalid(Gapped) (never ts_exch_ns = 0!), cancels resting orders per policy, and requires continuity proof or a fresh snapshot seed before resuming — rejecting Monte's fixed 10 s blind timer hold ([MM Settled] Architecture §10).
Invalid sequences & replay corruption: Duplicate (stream, venue_seq) with identical payload → counted no-op; differing payload or backwards engine_seq or CRC32 failure in MMJ1 → hard abort in replay (ReplayCorruptionError) and fail-closed halt in live.
Clock anomalies: Large NTP step / ExchTsNs drift beyond configured threshold → emit ClockAnomaly alert, mark feed Degraded/Stale if age breaches SLA, and never permit backwards EngineTsNs.
Stalled external Python callbacks (PyO3 bar hook): Bounded execution timeout in the outer shell; timeout emits ExternalDecisionTimeout input → engine skips/halts strategy safely without blocking risk/cancel loops.

4. Open Questions & Design Tensions to Resolve with Astra (Round 2)
Multi-clock simulation calibration vs. simplicity: Should CalibratedDualClock use a static per-(venue, colo, day) offset 
𝛿
^
δ
^
 (simple, auditable) or a rolling causal minimum-delay envelope 
𝛿
^
(
𝑡
)
δ
^
(t) (tracks intraday NTP drift but adds state)? What is the exact fail-closed threshold where a venue's ExchTsNs is rejected in favor of ReceiveClockWithSyntheticLag?
Equal-timestamp tie order between ClientMarketPacket and EngineClockGridTimer: Monte drains < t, processes packets at == t, then fires clocks at == t (so an EOP clock at t sees packets stamped t). Does that rule also hold when a bar-close timer at 16:00:00.000 collides with a 16:00:00.000 closing auction print, or should closing-auction/bar-close semantics distinguish < t vs <= t explicitly?
Live MMJ1 durability vs. hot-path latency: For sub-second strategies (tok/use1), synchronous fsync per market packet is unacceptable, yet OrderIntent / VenueResponse durability is required for crash recovery and exact reproduction. Where should the exact durability boundary sit (e.g., sync/fdatasync or durable local WAL on OrderIntent / VenueEvent / OperatorCommand vs. buffered segment flush on high-rate MarketPacket with raw-wire recovery)?
External Python decision reproduction: When a slower bar/portfolio strategy runs via PyO3, should MMJ1 record the Python callback's emitted OrderIntents (so Rust-only exact reproduction replays the recorded ExternalDecision without invoking Python), while also supporting a --recompute-python audit mode?
Multi-strategy batch sweep sharing vs. isolation ([Monte 78067d0c] §7.2): How should mm-sim separate shared read-only market decoding/book/signal-DAG work from per-case mutable state (own-order-excluding Microprice, OMS, risk, ledger) so that sweep results are provably bit-identical to standalone runs?