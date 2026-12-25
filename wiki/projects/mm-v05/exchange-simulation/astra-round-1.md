# Component 7 · Exchange simulation and fill modeling — Astra 6.3, Round 1

Status: draft
**Independent investigation** · 2026-12-24 · Blind equal-peer turn · No exposure to concurrent work

## Scope and evidence

Can one simulator explain every fill from information available at venue arrival, reproduce the client's later reaction and survive a cut between them?

**Recommendation** — Preserve the scheduler. Give one case-local venue owner exclusive authority over executable quantities, order generations and economic facts. Start with explicit synthetic profiles and refuse unsupported histories. A replayable estimate still needs venue qualification.

**S** denotes source inspection at `/Users/destinguarnieri/Desktop/codebase/mm_v05`, clean `mm_v05@f88b3a9` (`f88b3a9a63442dedfe9beb55d14ac1e41ca1270d`). Paths below are relative to that root. **S:L** abbreviates `crates/mm-sim/src/scheduler.rs` at line L.
**C** denotes project contracts inspected under `/Users/destinguarnieri/Desktop/codebase/mm-knowledge/wiki/` at `94e0957`. **R** denotes secondary accounts. **P** is proposed, **A** is arithmetic under stated assumptions, **G** remains open. No Rust tests, venue captures or performance measurements in this turn.

- **C** [[projects/mm-v05/mm-v05-architecture|Architecture]] 24–34, 81–98, 127–167, 221–243 gives direction, including one engine and three execution models. The blueprint is in progress.
- **C** [[projects/mm-v05/event-engine/mm-v05-event-engine|EE 0.3]] 201–228, 252–296, 380–468, 485–499, 614–624 governs clock evidence, causal order, coverage, bars and isolation.
- **C** [[projects/mm-v05/order-book/mm-v05-order-book|OB 0.2]] 22–27, 95–119, 121–152, 163–176 governs publication, evidence and safe cuts. [[projects/mm-v05/oms/mm-v05-oms|OMS 0.2]] 43–89, 92–128 governs generations, release, private facts, visibility and recovery.
- **C** [[projects/mm-v05/instrument-identity/mm-v05-instrument-identity|II 0.3]] 84–91, 129–145, 248–262, 267–317, 350–365 governs identity, rules and sessions. [[projects/mm-v05/margin_and_accounting/mm-v05-margin-and-accounting|AC 0.4]] 194–235, 237–265 governs fees, revisions and economic identity.
- **C** [[projects/mm-v05/capture-and-storage/mm-v05-capture-and-storage|CS 0.3]] 89–94, 104–119, 131–133, 149–167, 172–190, 246–254 governs clock slots, controls, complete groups, skip proofs and journal framing.
- **R** [[projects/monte-deep-dive|Monte]] 7, 264–281 reports `78067d0c` level queues, remembered joins and book-first restoration. [[projects/quantpylib-deep-dive|QuantPyLib]] 7, 116–126, 155–156 reports `b380ac98` split lanes and a possible double decrement under selectable front cancellation. Back cancellation is its reported default. Neither upstream checkout was tested or inspected here. Use as hypotheses only.

## Findings at the pinned revision

| ID | Inspected behavior | Implication for Component 7 |
| --- | --- | --- |
| A1 | **S** `crates/mm-sim/src/lib.rs` 7–21, 29–39 and `crates/mm-sim/Cargo.toml` 8–19 expose one scheduler and five internal edges. `crates/mm-engine/src/lib.rs` 11–12 re-exports book and OMS. Root `Cargo.toml` 38–51 forbids unsafe, denies wildcard enum arms and warns on float arithmetic. | Keep the DAG. Enforce the stronger zero-float budget in sim. |
| A2 | **S:1036–1051, 1213–1280, 1358–1425, 1515–1586** verifies MMB1, emits client inputs, takes packet maxima and floors ordered heads. **S:2109–2128, 2721–2758** supports an explicitly fed second hook-free engine. Its step returns without matching on book outputs. | Automatic two-view projection and an execution consumer are missing. |
| A3 | **S:89–154, 3775–3850** implements the two rank policies and protected status subrank. **S:2655–2718, 3032–3110** stages releases and schedules handed legs or queries with one outbound and one private delay. | Preserve the local release barrier and distinguish release from venue arrival. |
| A4 | **S:3281–3349, 3369–3426, 3660–3692** reads client order terms at arrival, derives cancel totals from history, accepts unscripted creates by default when enabled, and freezes a target's history before reply delay. **S:3465–3507** ignores trade quantity and removes every matching venue/instrument order into trace regardless of side or limit. | These are fixture paths. A trace removal supplies no bound execution to the ledger. This path was inspected only. |
| A5 | **S:795–837, 2907–2998, 3436–3464** defaults missing permission to true and uses the same booleans for calendar and observed changes. `KNOWN_LIMITS.md` 67, 75 names the composition gap and outstanding models. `crates/mm-book/src/session.rs` 38–85, 144–192 already separates phase and three status scopes. | A scheduled open can mask a breaker. Reuse session precedence. |
| A6 | **S** `crates/mm-engine/src/io.rs` 241–299, 634–645 and `crates/mm-engine/src/engine/books.rs` 564–574, 769–780 provide ordered book outcomes. `crates/mm-book/src/contract.rs` 194–206, 443–483 carries prints, evidence and versions, without a FIFO mutation log. `crates/mm-book/src/lib.rs` 154–188 can emit both print and evidence for one trade. | Counting both doubles flow. Reading the final ladder after several publications loses intermediate priority. |
| A7 | **S** `crates/mm-oms/src/wire.rs` 5–60 carries a key and action IDs. `crates/mm-types/src/orders.rs` 39–125, 145–175 scopes allowed tuples and parent policies. It supplies no lane-order or matching-allocation proof. | Freeze immutable terms at handoff. Pin separate simulation evidence to the capability version. |
| A8 | **S:49–50, 1800–1888, 2206–2252, 2333–2371** already saves v2 engine pair, sources, generated queue and causal state and validates queued wire handoffs. `KNOWN_LIMITS.md` 91–96 records bounded offline histories, simulated permissions and recovery limits. | Matching introduces future-affecting state beyond v2. |

## Proposed decisions · P unless marked otherwise

### Split by ownership

Extract the 3,909-line, 163,354-byte scheduler in two passes. First move existing functions without changing public exports, serialized tags or trace bytes. Compare the legacy fixtures and v2 round trips before enabling new semantics.

| Module under `crates/mm-sim/src/` | Exclusive responsibility |
| --- | --- |
| `scheduler.rs` | Select one eligible transition, stage consequences, enforce budgets and commit. |
| `source.rs`, `transport.rs` | Project verified bytes and lineage. Compute lane readiness, deterministic faults and deliveries. |
| `venue.rs` | Own physical orders, session gates, liquidity debits, venue ledger and history. Emit reports and query snapshots. |
| `execution/{mod,mbo,l2,top_or_bar}.rs` | Closed `ExecutionModel` enum with typed state. Plan queue edits and bounded slices on arrival or committed market evidence. |
| `checkpoint.rs`, `scripted.rs` | Validate and encode cuts. Isolate old scripted tests behind an exclusive mode. |

Exhaustive matching keeps model and snapshot variants aligned. Add dynamic plugins only if an independently shipped model needs them. No separate scheduler, client hooks, OMS transitions or P&L inside models.
Keep `#![forbid(unsafe_code)]` and `#![deny(clippy::wildcard_enum_match_arm)]`.
Use BTreeMap/BTreeSet only for associative state, bounded ordered vectors, checked integer/rational math and exact quantity conversion. No floats, I/O, wall clock or ambient randomness. The outer driver supplies bytes and pins.

Stage a complete transition including IDs, economic facts, byte limits and generated events. Expected business refusals are reports. Unsupported semantics, capacity, overflow or inconsistent state stop the case, withhold output and forbid a cut. Recover the previous verified prefix (**S** `crates/mm-sim/src/error.rs` 12–80, **S:2420–2431, 2680–2703**).

### One clock and two readers

1. Preserve stream, colo, producer/connection/clock epochs, group, row and expansion ordinals, presence, provenance and raw stamps. Project complete units independently to venue and client. Keep ordered lanes and atomic groups intact. Use the latest required constituent time on each route. Refuse unresolved intragroup races. Schedule unscheduled restrictions at mapped venue time and expose them to the client only at observation.
2. Map to one strategy clock by `source − offset` per frozen epoch. Qualified offsets need independent prior bounds. Reject impossible inversions. For plausible races compare feasible orders under a consistent epoch mapping or exclude unique claims. Prior passive estimates use `ApproximatedVenueClock` with clamp counts and ceiling.
3. For dual-view replay, missing or suspect exchange time requires explicit `ReceiveTimeApproximation` with mapped receipt r, venue v = r − lag and delivery d = r + onward, both delays nonnegative. Preserve v ≤ r ≤ d and lane order or stop. Mark manifest, fills and results `ApproximateVenueClock`. Absent usable receipt fails this fallback. `SessionBarClock` is a separate declared mode.
4. Prove seed, warmup, decision and drain coverage for both views including crossing deliveries. Synthetic lag bounded by L requires complete receipts through T + L for venue horizon T. Otherwise require an independently proved suffix bound or flag unverified tail and refuse strict scoring. Check prefix equality across replay ends and chunk sizes.
5. Preserve regressions with anomaly flags. Bound reorder time, count, bytes and route separation. Require offline preparation or stop on breach. Anchor discontinuities on detection receipt and sequence. Underlying missing increments invalidate matching from the first uncertain interval. Consumer-only loss invalidates client observations while confirmed venue history continues.

Pin and hash separate submit, cancel, native edit, query, acknowledgement, private fill, commission and public delays.
Start with constants or pinned integer quantiles keyed by seed, logical message, lane epoch and draw purpose. Reserve serialization separately.
For FIFO use `arrival = max(previous, release + delay)` and lane ordinal on ties. Model spikes before flooring.
In ms, a submit released at 1 with delay 8 and cancel released at 2 with delay 1 arrive at 9 then 9 on one FIFO lane. Separate lanes permit 3 before 9 (**A**).

Only independently evidenced lanes may overtake. A fast flag alone proves nothing.
Model journal wait before handoff, check authority again there and retain local reservations immediately. Record all drops and overtakes.
A lane exposes its head only, including when a later message has higher class priority. Compare private/public reversal for unresolved independent delivery ties.

Use the minimum eligible `(time, effective rank, subrank, lane, ordinal, unique)`. Refill and reselect after each complete transition. Bound zero-delay causal depth separately from total work.
Known restrictions rank 1, hard venue status (2,0), ordinary venue truth 2, arrivals 3, private and reconciliation 4, public and newly learned status 5, timers 6, soft then discretionary 7.
`MarketTruthFirst` is baseline. `InboundRequestFirst` swaps only independent ordinary truth and arrivals on that venue before lane comparison. Run both on material ties. A trade-first fill can help or hurt depending on the next price move. Protocol sequence wins. A local halt cannot recall a handed leg.

### Arrival and accounting

- Configured orders follow engine admission → OMS staging → durable release → `HandedToTransport`. Preserve the authenticated pure-cancel exception and every replace barrier.
- **S:2657–2663** supplies the current journal prefix on release. `crates/mm-engine/src/engine/orders.rs` 408–448 validates it. Inject a writer delay by scheduling the receipt and retrying eligible waiting legs, never by pretending the current prefix is durable. Freeze `WireRequest`, immutable intent, parent, original binding, rule versions and owner then. Never consult subsequent client state for venue decisions.
- Resolve the raw contract `InstrumentId`, actual execution path, direct book and dated rules effective at arrival. Client reference updates still wait for delivery. Unknown SMART routing, aggregate depth, unproved filters or missing venue history cannot support exact matching. **G** `KNOWN_LIMITS.md` 40, 78, 87, 92.
- Recheck scoped `VenueCapabilities::allows`, session, bands, tick including permitted negatives, market-specific lot, minimum notional, reference freshness and exact scales. No order rounding. **S** `crates/mm-refdata/src/spec.rs` 1305–1363 checks lot, quantity and minimum with a reduction exemption. Require separate evidence for every additional filter.
- Install every configured calendar at bootstrap including instruments without queued orders. Update scheduled phase and venue/product/instrument restrictions independently. Closed dominates halt, then auction, then continuous eligibility. Only the matching clear releases a latch. Recheck on phase exit. Stop continuous matching during restrictions, permit authorized cancels by profile, expire Day at its boundary and retain GTC only under known rules.
- Check native reduce-only against venue position at arrival and every execution, including races with other orders. Baseline rejects excess on entry and cancels unsafe remaining leaves before further matching. Never flip. Enforce common-control self-trade prevention across overlapping paths. Baseline rejects the incoming cross atomically. Unknown overlap or unmodeled native action fails closed.
- Walk best price then priority to limit or market protection collar. Market never rests. IOC cancels residual, FOK commits a complete dry run or spends zero and expires under the synthetic profile. PostOnly/ALO and LimitMaker reject a marketable arrival before any debit. Only eligible residual limits rest. If coverage runs out, refuse any result that depends on unseen depth. A declared top-only model can cancel its residual at the visible bound.
- `CancelReplace` sends independent Retire and Create legs, each with its own arrival and possible overlap. `NativeModify` is one indivisible parent retirement and fresh-leaves child creation. Report both generations independently. Honor prior fills. No pipeline or shared alias. On refusal emit `CreationRefused` with reason. Preserved keeps parent priority, Removed supplies parent cumulative, QueryRequired hides the scripted physical disposition pending proof and fences the client (**S** `crates/mm-oms/src/lifecycle.rs` 166–198, 366–399).
- Emit ordered `PrivateRecord::Order(OrderReport)`, `ExecutionFill(FillBinding, EconomicEvent)` and `Economic` into atomic `EngineInput::PrivateEventGroup` at delivery. Independent feeds can deliver fills before acknowledgements. Bind stable scoped execution ID, revision, signed quantity, terms and original economics. Only ledger-applied contribution changes OMS credit. **S** `crates/mm-oms/src/fills.rs` 7–34, 122–200 and `crates/mm-engine/src/engine/orders/private.rs` 89–126, 200–220, 262–365.
- Per slice record maker for resting, taker for crossing, actual route, schedule version, fee unit and rounding. Use dated rational rates or explicit per-contract charges. For `fills_report_fees` attach simulated fee, otherwise estimate then deliver a separately identified IBKR-style `CommissionReport` targeting that fill. Stage early reports. Require exact estimate reversal. For percentage schedules compute `abs(exact notional) × rate_numerator / rate_denominator` with one profile-defined rounding per slice. **G** Decline unsupported rebates, duplicate fee channels and incremental revisions with estimates (**S** `crates/mm-accounting/src/events.rs` 22–38, 355–364 and `KNOWN_LIMITS.md` 44–48).

### One liquidity budget per physical book per case

Keep historical books immutable to our orders.
Pin `own_orders_in_public_feed = false` and `FeedEvidence::DualView` for `OwnVisibleByPrice` at each valid depth pin.
This gives explicit zero even during cancellation (**S** `crates/mm-engine/src/engine/orders/visibility.rs` 15–34, 86–107). No subtraction from signal depth.

All strategies and accounts targeting one physical book share one execution overlay.
Select one depth source per path. Never sum aliases, BBO and L2 or alternate providers.
Each aggressive fill spends displayed quantity once across requests. Each independent historical aggressor has one finite passive-fill budget across prices and orders.

For displayed H and spent D, available = H − D. A committed sweep of q requires 0 ≤ q ≤ available and adds q to D.
On a covered update H′ carry `D′ = min(D,H′)`.
Unchanged refresh, unrelated packet, latency and time never replenish. Positive increments alone add capacity.
Track by native lifetime for MBO, by side/price for aggregate depth. Carry MBO debits across a surviving ID's edits. Retire at verified removal.
For L2 require a covered zero to clear the whole debit. Disappearance outside coverage proves nothing.
Refuse unresolved continuity across reseeds or lane switches. This pessimistic accounting can underfill. It cannot identify actual replacement liquidity.

Keep passive queue evidence on historical external depth. Never promote our resting order merely because our own sweep removed a historical predecessor. If a synthetic intervention makes subsequent priority or opposing flow indeterminate, exclude that segment from exact claims.

Measure selection separately by signed future mid change against execution price at fixed venue horizons, with coverage and missing counts. Keep labels out of matching. Historical replay cannot demonstrate induced cancellations, hidden priority, routing, information leakage, market response or realizable capacity.

### ExecutionModel variants

**MboL3Fifo** — **S** `crates/mm-book/src/mbo.rs` 104–136, 186–201, 320–386 exposes valid FIFO/order reads, reprioritizes increases and reprices, and keeps Trade/Fill separate from depth actions.

- Require a proved direct price-time product, complete priority seed and observable execution pairing. Refuse pro-rata, implied, hidden or unknown allocation for FIFO. Label any simpler research fallback separately. A reconstructed ladder alone establishes displayed order only.
- Overlay a synthetic node at arrival behind existing priority sequences and earlier synthetic ties. Ahead equals remaining earlier native quantities plus earlier own leaves. Same-price non-increase retains its slot only if the venue confirms that rule. Increase or reprice rejoins tail. Cancels remove only identified leaves.
- Use one pre-event ordered queue. Pair each aggressor with its affected passive reductions. Allocate its volume once across better prices then FIFO, including synthetic nodes. Apply historical paired reductions to the external ladder once. A cancel alone cannot fill. Never count Trade, Fill, paired Cancel and book cross as four aggressors.
- **G** Addressing A6 requires a committed per-event pre/post view with ordered mutations or a proven equivalent. First support unambiguous single-event groups with captured pre-state, verified rows and committed outcome. Refuse ambiguous sequencing. Add a narrow engine publication callback only where real captures require it.

**CalibratedL2** — Explicit queue estimate.
**S** `crates/mm-book/src/mbp.rs` 4–17, 270–283 and `crates/mm-book/src/view.rs` 4–14, 297–350 expose synchronization, depth frontiers and a separate HL top.
The Binance view here is synchronized `MbpBook` plus coverage. No distinct `BinanceView` type was found in `crates/mm-book/src/`.

1. Admit one synthetic resting generation per physical side/price initially. Refuse a second until an ordered multi-node model passes flow conservation. At join set ahead A to covered displayed H and behind B to zero. Missing coverage suspends estimates and disqualifies unresolved fills. Require verified reseed and reinitialization after gaps.
2. Increases join behind. Remember the last eight unmatched rises in `JoinsBehind`. Match newest eligible J once if `100 × abs(J−C) ≤ J` and behind covers drop C. Charge behind first. Clear stale candidates on contradictory depletion. This is a heuristic.
3. Otherwise for H = A + B > 0 and 0 < C ≤ H debit ahead by `a = clamp(floor(C × A² / H²), max(0,C−B), min(C,A))`. Debit B by C−a. Use checked widened products with exact factor cancellation or fail. Reject overflow before mutation. Depth changes alone never fill.
4. Book-first stores every drop, including a behind match, in bounded `RecentCancels` by route, epoch, side, price, time and eligible generation with (C,a,matched). Within inclusive `book_lead_ns`, pair oldest compatible drops once. For cumulative paired x restore the increment of `ceil(a × x / C)` to A before charging that printed quantity to the front. Restore the other paired units to B. For paired slice t and restored front r, set `A′ = max(0,A+r−t)` and `B′ = H−A′` at the current covered level. Award at most `max(0,t−A−r)` to eligible own leaves. No second image debit. Expire unmatched drops as cancellations.
5. Never apply a pre-join drop's later paired print to a new generation. Retain price-level pairing through cancel/rejoin. Without evidence of ordering, flag the ambiguity and refuse unique attribution. Trade-first instead reserves printed depletion until the covering diff, nets it before cancel splitting and blocks reuse by sweeps. Use the remaining modeled external size as H in the execution overlay. For an unpaired print reduce modeled external H and A by printed volume down to zero independently, then recompute B. Reconcile the next verified covering image against that modeled H. Unresolved overlap, exhausted buffers or inconsistent totals stop that estimate.
6. At touch a qualifying observed aggressor consumes A first, then own leaves up to residual flow. For through prints allocate one budget best-price-first across eligible better queues then touch, respecting intervening external priority. A better-price fill executes at the resting limit. Deduplicate by scoped event and print identity. Unknown aggressor, non-print or unpaired quote cross supplies zero passive volume. Check every publication for crosses and flag unresolved trade-less crosses.
7. HL uses only a compatible, fresh, strictly newer BBO for top decisions. L2 wins ties. While tops disagree, block depth walks and new queue estimates there. Never splice or repair depth. Binance requires synced Spot U/u or USD-M pu continuity and covered levels. **G** Compare 5 ms and zero lead as scenarios, fit on prior captures and validate by product on held-out paired prints and own fill/markout evidence.

**TopOrBarModel** — Use the same wire, status and economics path. **S** `crates/mm-format/src/records.rs` 1381–1409 supplies bar interval, OHLC, volume, VWAP, completeness and revision. The route match in A6 excludes bars from depth lanes.

- BBO takes at most known unspent opposite size at the quote, with optional adverse tick slippage within limit, collar and band. Missing size supplies no capacity. No deeper sweep or passive inference from a touch.
- For a declared bar participation order require arrival strictly before a complete eligible half-open interval and continuous eligibility through completion. Allocate only at completion, in arrival order, from one shared `floor(volume × p/q)` rounded down to tradable lots, 0 ≤ p ≤ q. No invented intrabar path, IOC wait, or reuse of the decision bar.
- Start from supplied VWAP or an explicitly selected next-bar open proxy. Add signed half-spread and adverse slippage, round outward to tick, require low ≤ price ≤ high and respect limit, collar and bands. Reject infeasible slices instead of improving them to fit. Skip incomplete, empty or halted intervals. A gap through a limit cannot fill at yesterday's close.
- Disable auctions unless eligible instructions, cutoff, official uncross, allocation and volume are supplied separately. Decisions observing the uncross miss it. **G** Validate bar participation role and fee assumptions separately from tick fills.

### Faults, reads and recovery

**S** `crates/mm-engine/src/engine/orders.rs` 92–125, 426–452, 494–496 accepts send evidence and pages with records. `crates/mm-oms/src/wire.rs` 302–348, 382–426 separates ambiguous, unsent and cancel results. A4's target query has no account-wide coverage proof.

- Pin a finite fault script to logical leg/message, occurrence and transition. Log the trigger, actual physical disposition and separately observable outcome. Inject release waits, spikes, independent-lane reordering, disconnect, dropped or duplicated delivery, venue reject, revisions and busts. Never split an atomic group or change a FIFO epoch silently.
- Before handoff prove suppression or local abort. After handoff a lost outcome yields `SendOutcomeAmbiguous`. Branch explicitly on reached versus lost. Retain exposure, fence and reconcile. No blind retry. Private loss emits `StreamLoss` on detection. An early `Gone` cannot erase a pending creation. OMS owns the deferred cancel.
- Keep an independent venue-side instance of the existing accounting ledger seeded from the same opening facts. Apply all venue economics there, including non-fill facts. Use venue-effective times and a separate local sequence. This supports reduce-only and independent comparison without exposing future state to the client.
- Freeze a read at query arrival, including same-time selection ordinal. A reconnect pins one immutable snapshot for all pages. Emit monotonically identified `ReconciliationPage` sequences starting at zero with scope, inclusive cursor overlap, fixed cut, exact opens/terms/leaves, full retained fill contributions and ordered private records for statuses, corrections and commissions.
- Only the final page carries comparison. Compute venue digest independently. Client recomputes ledger and grants after ingest. Require proven common cut, complete history and modeled durable completion. A newer conflicting delivery invalidates the comparison, including changes before page zero. Keep unique economics, request a new cut and never reset client state.
- **S** `crates/mm-engine/src/engine/orders/private.rs` 423–443, `crates/mm-oms/src/reconcile.rs` 59–80, 193–222, 277–353, 376–390 and `crates/mm-accounting/src/ledger.rs` 6743–6793 support those checks. **G** The simulator must establish the pre-page overlap and completion evidence itself. Absence, a zero digest or equal net position cannot clear ambiguity.
- Bust targets the original execution. Feed revisions through the original binding and apply only credited differences. Recompute dependent economics from before the earliest affected fact. Preserve previous decisions. Require current working proof or fence. Clean comparison advances the cursor. Only a separately authenticated, digest-bound latch release restores incident clearance.

### Case isolation and checkpoint choice

Share verified immutable MMB1 decode and pinned configuration only.
Every case owns both engines, cursors, clocks, lanes, faults, ordinal spaces, visibility, model, venue, risk, OMS, ledger, signals and journal.
Compare canonical per-case bytes standalone, with reordered siblings and after restore. A sibling's draws, failure or extra timer cannot perturb them.

Choose `SimCheckpoint` v3 and domain `mm:sim:checkpoint:v3\0` for matching. Reject v2 there. Keep v2 only for unchanged scripted fixtures.
Preserve Engine v3, OMS v1, Book v1 and MMJ1 step v3 while their payloads are unchanged. A new serialized field requires its own schema review.

Retain all A8 state plus frozen handoffs and pending reports, lane floors and epochs, sampler/fault positions, venue sessions, generations, priority anchors, consumed depth, print identities, A/B, `RecentCancels` with partial credits, `JoinsBehind`, outstanding trade debits, bar budgets, fee obligations, venue ledger and query history.

Cut after whole transitions and cleanup only.
Defer through assembler work, book refresh, Binance buffering and active pagination. Persist no scratch evidence.
Bind sorted tagged bytes and recomputed digests to the trusted manifest, source lineage and MMJ1 prefix. Reject duplicate keys, wrong versions, stale pins, impossible quantities, broken references, invalid ranks or exhausted counters.

Restore without external effects. Regenerate venue transitions from pinned sources and compare client journal bytes and terminal state. Replaying client MMJ1 alone cannot reconstruct undelivered venue truth.

## Decisive example · A

One resting bid of 2 lots at 100 behind 10 external lots. The venue image at 10 ms drops 10 → 4. At 11 ms the feed prints the same aggressive sale of 6 at 100. The client has seen neither event. Assume a 5 ms pairing window and no intervening flow.

| Step | Charge both independently | Restore matched front first |
| --- | --- | --- |
| Image | Ahead 4 | Ahead 4, retain (6,6) |
| Print | 6 − 4 = 2 own fills | 4 + 6 − 6 = 4 ahead, zero fills |
| Final | Own leaves 0 | Own leaves 2, public depth 4 |

One six-lot aggressor cannot reach rank eleven. A cut at 10.5 ms must preserve this answer.
As a control, an independent six-lot cancellation leaves four ahead. A new six-lot sale outside the window reaches both own lots under that assumption. Timing alone cannot prove which world occurred.

**A** An isolated Python integer check enumerated every A,B ≥ 0 with 1 ≤ A+B ≤ 30, every drop C in [1,A+B] and all unit-sized partial pairs under the squared split.
Across 117,800 partial steps, each restoration increment was 0 or 1, ahead stayed within remaining depth and final ahead equaled max(0,A−C).
This checks one drop without interleaving. It does not validate pairing or venue behavior.

## Ten proposed golden fixtures · P/A

All times below are ms, sizes are whole lots, prices are unit ticks unless specified. Each fixture starts fresh with valid rules, continuous trading and zero fees unless overridden. Arithmetic was independently checked. Behavioral assertions await implementation tests.

| ID | Ordered inputs and information | Expected result and invariant |
| --- | --- | --- |
| F1 | Client sees ask 102. Ask becomes 100 at 3, received at 11 and delivered at 12. Post-only buy 100 released at 4 with delay 5, reply delay 1. | Arrival 9 rejects, client learns refusal at 10 and quote at 12. Missing exchange stamp with lag 8 reproduces 3 only with approximation label. Lag bound 8 requires receipts through 17 for T = 9. |
| F2 | Resting bid 1 at 100, ahead 0. Sell print 1 and cancel arrival tie at 5. Repeat with a hard halt at 5, scheduled close at 5.5, reopen at 6 and another request at 7. | Truth first fills 1, cancel sees gone. Arrival first cancels, fills 0. Halt prevents both fills in either ordering and persists at 7 until explicitly cleared. |
| F3 | FIFO bid queue external X3, own A2, external Y2. X shrinks to 2, Y increases to 3. One paired sell of 3 at bid. Repeat with X increased to 4 instead of shrunk. | First consumes X2 then A1. Second moves X behind A, fills A2. Paired detail adds zero. Reject pro-rata configuration. |
| F4 | Ask 5 at 100, no further depth. Buy FOK 6, IOC 4, unrelated bid update, repeated ask 5, IOC 3, then ask 7. | FOK spends 0. IOC fills 4 then 1, cancels 2. H=7, D=5 leaves 2. Another account shares the debit. Public own quantity remains zero. |
| F5 | Repeat decisive example with split prints 2 then 4 within lead. Separately start A=5, B=5, H=10 and drop 4 without a remembered join. | Restore 2 then 4, finish ahead 4 with no fill. Independent split gives floor(4×25/100)=1 ahead and 3 behind removed, leaving (4,2). |
| F6 | Ahead 8, behind 0, rise 4 then pull 4. Trade-first sell 3 then depth 8 → 5. Separately HL ask BBO 101×1 newer than L2 102×9. | Requote leaves 8 ahead. Sale leaves 5, covering diff removes zero more. HL top is 101, depth walk blocked. Top-only buy 4 can take at most 1. |
| F7 | Long 3, prior sale 2 arrives before reduce-only sell 2. Separately replace parent 5 after 2 fills with fresh child 4, native refusal. | Remaining long 1, reject excess sale. Preserved leaves 3, Removed closes with cum 2, unknown reason fences 3 pending query. Split replacement can expose 3+4=7 before retirement. |
| F8 | Prior bar close 100. Buy 5 arrives before next complete bar [low 104, high 108], VWAP 105, spread cost 1, slip 1, volume 23, cap 1/10. | At completion fill 2 at 107, leave 3. Limit 106, a missing bar or an auction observed after cutoff each yields 0. No reuse of earlier range. |
| F9 | Two unit-multiplier fills of 2 at 100 each. Maker 1 bp, taker 3 bp. Separate broker fill estimates USD 1, later report USD 1.25, then duplicate. | Fees USD 0.02 + 0.06 = 0.08. Broker expense 1 → 1.25, payable 1 → 0, fee cash delta −1.25 once. Early report converges to same totals. |
| F10 | Submit released 1, independent cancel arrives 2, Gone at 3, creation arrives 4 despite ambiguous send. Drop private feed before acceptance, partial 1 of 2 at 5. Query at 6, remaining lot fills at 7 before reply at 8. | First cut shows 1 filled and 1 open. New cut proves 2 filled once. Deferred cancel after first acceptance/partial cannot undo either. Bust second fill → net 1 and latched, no inferred reopening. Compare cuts at 1 and 5, standalone and reordered sweep. |

**G** Run each with repeated decode, restore before and after the decisive transition, tampered-state rejection and a successful control.
Measure calibration by venue, product, latency regime and queue bucket before relying on passive rates. Keep numerical equivalence, observed fill fidelity and throughput as separate gates.

## Questions for Gemini Neon · Round 2

1. What minimum publication evidence distinguishes a pre-trade cancel from paired removal within one MBO group when both end with the same FIFO? Which cases must refuse exactness?
2. Can a pre-join image reduction and a post-join print ever justify filling the newcomer without stronger lineage? Challenge the partial restoration rule with interleaved generations.
3. What observation would safely clear spent depth earlier than a verified removal, especially across a fresher HL BBO or a route alias?
4. Can the current page contract prove a common cut when a correction beats page zero? Which evidence belongs at the venue and which at client delivery?

**Handoff** — Independent investigation complete. Gemini Neon should cross-examine these claims once both Round 1 investigations are complete. No synthesis, technical acceptance or implementation implied.
