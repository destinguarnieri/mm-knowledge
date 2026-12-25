# Component 7 · Exchange simulation and fill modeling — Astra 6.3, Round 2

Status: draft
**Independent cross-examination** · 2026-12-24 · Complete · Blind equal-peer turn

**Reviewed inputs** — [[projects/mm-v05/exchange-simulation/neon-round-1|Gemini Neon R1]] and [[projects/mm-v05/exchange-simulation/astra-round-1|Astra R1]], both read in full. No concurrent review material consulted. This is advice for synthesis, without acceptance or implementation authority.

**Conclusion** — Keep the second engine, integer queue model and one physical liquidity budget. Correct the F3 oracle before synthesis. Under the stated residual pairing rule the second sale reaches exactly the last lot ahead. It fills **zero** of our ten.

## Evidence boundaries

**S** denotes static inspection of `mm_v05@f88b3a9a63442dedfe9beb55d14ac1e41ca1270d`. Paths use `crates/mm-<crate>/src/`. **S:L** denotes `sim/scheduler.rs` line L.
**C** denotes confirmed contracts in `mm-knowledge@94e0957`. Positions and fixture expectations are proposals. **A** denotes independent arithmetic, including one isolated Python check. No Rust execution, performance measurement or venue validation.

- **C** [[projects/mm-v05/event-engine/mm-v05-event-engine|EE 0.3]] §§4.4, 5.2–5.4, 7, 8.2 and [[projects/mm-v05/capture-and-storage/mm-v05-capture-and-storage|CS 0.3]] §§3.2, 4.1, 5.1, 8.1 govern ordering, clocks, groups, coverage and release.
- **C** [[projects/mm-v05/order-book/mm-v05-order-book|OB 0.2]] §§2.3–2.8 and [[projects/mm-v05/instrument-identity/mm-v05-instrument-identity|II 0.3]] §§4.1, 5.3, 6, 7.3, 8 govern publication, identity, eligibility and safety.
- **C** [[projects/mm-v05/oms/mm-v05-oms|OMS 0.2]] §§2.2–2.7 and [[projects/mm-v05/margin_and_accounting/mm-v05-margin-and-accounting|AC 0.4]] §§5.3–5.5, 6.3 govern generations, physical facts, corrections and reconciliation.
- **N-08 agree on scope.** [[projects/mm-v05/mm-v05-architecture|Blueprint]] §3.4 gives direction. [[projects/monte-deep-dive|Monte]] §7 (`78067d0c`) and [[projects/quantpylib-deep-dive|QPL]] §5 (`b380ac98`) are secondary here. Monte lacks Databento matching and QPL limits replay order types and uses a separate bar path. Treat queue parameters, bar parity and shared-clock leakage as test prompts. No upstream code imported or retested.

## Findings by question

### Q1 · Who owns venue truth? — Agree with the hook-free Engine

**N-01–03.** Keep one case-local `SimRunner`, a client engine, and the existing hook-free venue engine as book writer. `VenueSimulator` owns physical orders, execution overlay, independent accounting and reads. Only the client runs strategy and OMS decisions.
**S:2110–2129,2721–2755** already checks bootstrap and steps the writer, then returns without consuming book outcomes. **S:3281–3349,3465–3507** consults client terms and traces removals regardless of side, limit or quantity. Trace removal conveys no ledger fill. Keep scripts and the dated scale-zero bridge (**S:3175–3188**) exclusive to legacy fixtures.

A bare map must reproduce route resolution, event partition, dedup, controls and scoped status fan-out. A linked snapshot without closing `F_LAST` must remain unavailable through its continuation. Matching the first image would expose private depth.
**S** `engine/engine.rs` 3124–3168, `engine/engine/books.rs` 547–582, 843–883, 999–1048. Extract a shared writer only after measured duplication warrants it and paired traces, invalidations and restores agree.

**Amend module plan.** Separate source/clock, transport/faults, selection, venue, three closed enum variants, sweep and checkpoint by ownership. Preserve scripted bytes before changing semantics. No file-length gate or dynamic plugins.
Keep the five internal dependencies via `engine/lib.rs` 11–12 re-exports (`sim/lib.rs` 7–39). Use ordered maps/sets, bounded vectors, checked arithmetic, no unsafe, ambient RNG, I/O or OS time. Root `Cargo.toml` 38–51 denies wildcard enum arms but only warns on floats. Enforce denial in sim. Preflight complete outputs and consequences or fault, withhold and recover the verified prefix.

**Publication boundary.** Consume ordered committed `EngineOutput::BookUpdate` values before reselecting. Inspect pre-state and verified ordered rows for affected keys. Ignore pending, duplicate and seed flow. Invalidation disables matching. One step can contain several publications of one key.
**S** `engine/engine/books.rs` 769–780, `book/contract.rs` 194–206. Outcomes contain prints and crossing evidence but no ordered depth edits. Start with unambiguous groups. Refuse unsupported sequences until per-event committed evidence exists.

### Q2 · Which L2 arithmetic and expiry? — Agree on k, dispute partial restoration

**N-06.** Use `k ∈ {1,2}` for Phase 0–1, squared baseline and linear sensitivity. No evidence here requires 1.5. Reopen only on prior-fit, held-out fill and markout improvement with a reproducible integer implementation.
For covered historical quantity H = A ahead + B behind, drop 0 < C ≤ H, use `a = clamp(floor(C × A^k / H^k), max(0,C−B), min(C,A))`. Remove a ahead and C−a behind. A drop alone fills zero.
**S** `types/fixed.rs` 371–389, 843–887, 1234–1245. Nonnegative archive atoms below 2⁶³ give A²,H² < 2¹²⁶ and C×A² < 2¹⁸⁹. `mul_div_u256` returns quotient and remainder. Check signs, sums, exact scales and narrowing. This bound excludes arbitrary widened accounting quantities.

Join behind covered H. Initially allow one synthetic resting generation per physical side/price. Suspend out-of-view estimates. Require requalification before resuming. Never infer a covered zero beyond the frontier.
Use the newest of eight unmatched rises J satisfying `10,000 × abs(J−C) ≤ 100 × J` **and** B ≥ C, once. Invalidate contradicted candidates. With A=2, B=100, J=100, C=101 tolerance passes but unchanged A=2 would exceed H′=1. The clamp removes one ahead.
Store each drop, including back pulls, by physical route, epoch, side, price and causal order. Retain the eligible generation across retirement. Pair oldest compatible first, once, through inclusive venue age L when L>0. Expire residuals as cancellations after L. L=0 disables this heuristic. Bound bytes/count and fail on ambiguity or exhaustion.

**A · Rounding matters before cancellation.** Track original (C,a), cumulative paired x and restored R(x)=ceil(a×x/C). Restore only R(x+t)−R(x) before charging paired t to the front. Debit no second image quantity. Recompute B=H−A after the slice.
Start A=2,B=2, own bid 1. Drop 3 gives a=1 and A=1,B=0. Pair sell 2 then cancel before any further print. Floor restores 0 and fills 1. Ceiling restores 1 and fills 0, then cancels 1. Both end with A=0,B=1. Conservation alone misses the difference.
For three unit prints, cumulative ceiling restores 1,0,0. Repeated fresh ceilings over-credit. **A** Python enumerated both k, all 1≤H≤30, 0≤A≤H, 1≤C≤H and C unit pairings. All 235,600 steps restored 0 or 1, kept 0≤A′≤H′ and ended with ahead max(0,A−C) and uncapped excess max(0,C−A). Single drop only.

#### Correction to Neon’s F3

**A** · Whole lots, bid 100, own 10 joins at 6 ms behind 100. L=5 ms, k=2. Assume eligible sell prints at 100 and no stronger association than the window.

| Venue or client time in ms | Input and information | Result |
| --- | --- | --- |
| 10, 12, 20 | +50 then −50, later +100 | Back pull leaves 100 ahead. Its pairing window expires. Now A=B=100. |
| 23 | Client sends cancel, outbound 4 | Still executable through the next two prints. |
| 25 | H 200→120 | a=80×100²/200²=20. A=80,B=40. |
| 25.1 | Sell 60 | Restore 15. A=80+15−60=35,B=85. Residual drop 20 with 5 ahead to restore. |
| 26 | Sell 40, still within L | Pair 20, restore 5, consume 20 leaving A=20. Remaining sell 20 reaches A=0 exactly. **Zero own fills.** |
| 27, 29 | Cancel arrives, final delivered | Cancel 10 with cumulative 0. No private fill at 28. Position and fee both zero. |

Keep the intended positive control by changing **only** the second print to 45. Excess 5 fills at 100, cancel 5, cumulative 5, private deliveries 28 then 29, position +5 and one maker charge.
Alternatively prove the 40 independent of the residual by lineage. Silently discarding the 20 changes the model. Both rounding rules agree on these integral restorations. Treat 5 ms for HL and zero for Binance as scenarios pending feed-specific evidence.

**Amend my R1 depth invariant.** Distinguish published H from modeled external H after unmatched trade-first flow. In the 40 case reserve the unmatched 20 against 120. Modeled H=100, A=0,B=100. A covering image 100 consumes no further queue. For 45 the analogous H is 95.
A sale before its diff blocks reuse by sweeps. Net it before allocating unexplained drops. Never subtract our hypothetical fills from public depth. Reject unresolved overlaps. Keep trade-first and book-first provenance separate from absolute latency.
A covered 10→4 drop before a new bid joins behind 4, then the same delayed sale of 6, cannot fill the newcomer. A per-order buffer would award 2. Keep the level association even across cancel/rejoin, or refuse attribution.

### Q3 · Hyperliquid top — Amend matching eligibility

Use `HyperliquidView::top()` for immediate price checks. **S** `book/view.rs` 297–350 and **C** OB §2.4 require valid compatible healthy lanes, comparable non-regressing clocks and a fresh strictly newer BBO. The whole quote wins, including absence. L2 wins ties. A healthy BBO cannot heal invalid L2.
At 10 ms L2 ask 102×9, at 11 BBO 101×1, at 12 post-only buy 101 must refuse. L2 alone would rest it. A size-4 market buy sees a marketable top. Block a depth-dependent L2 result while inconsistent. A separately declared top-only case takes at most 1 and cancels 3. Never concatenate levels or switch models mid-order.
Check crosses at every publication. **Dispute** passive quote-only fills and `spares_canceling` in the baseline. A quote touches our bid then retreats without a print. No observed sale supports a fill. Flag unresolved crosses, invalidate persistent external crosses in continuous trading, gate locks per OB §2.6.
Only deduplicated eligible observed prints fund passive fills. Exclude non-prints and unknown aggressors. Preserve HL subscription health and scoped (block time, coin, tid). Require Binance Spot U/u or USD-M pu synchronization and verified coverage (OB §§2.4–2.5, `book/mbp.rs` 270–282).

### Q4 · When does swept depth return? — Dispute both reset shortcuts

**S** `book/lib.rs` 340–361 increments version even on print publication. `book/contract.rs` 15–24 includes stream and channel in `BookKey`. Different versions and feed aliases need not represent new supply.
One case shares one execution budget across accounts, strategies and aliases per physical book. Select one depth source. For covered external size H and spent D allow H−D. A sweep q adds q to D. On a covered update carry `D′=min(D,H′)`.
**A** Ask 10, buy 6. A bid update or unchanged ask leaves 4. Ask 10→9 leaves 3. Resetting on price-level change offers 9. Ask 9→11 leaves 5. Verified zero then new 11 offers 11. This pessimistic choice can underfill.
Track MBO debits through the surviving native lifetime, even across edits. Retire on proved removal. Aggregate side/price disappearance outside coverage, reseed, elapsed time or alias change supplies no removal proof. Block unresolved continuity. Keep passive historical priority independent of our sweep.
**Agree** on `own_orders_in_public_feed=false`. Install `FeedEvidence::DualView` at each valid depth pin for explicit zero. A stale witness gives unknown (`engine/engine/orders/visibility.rs` 15–34, 86–110). Markouts use later covered mids for evaluation only. No claim about induced response, hidden size, routing, pacing or capacity.

### Q5 · How does a delayed commission reconcile? — Amend the proof rule

**N-07.** Use one independent instance of the existing ledger per venue accounting scope with identical opening facts, all subsequent economics and local sequence. Preserve effective time, scoped IDs, revisions, attribution, binding and payload. Client observation and sequence change at ingestion.
**S** `accounting/events.rs` 96–118, 163–169, `engine/engine/orders/private.rs` 89–126, 200–222, 321–355. The engine validates bound fills. For `fills_report_fees=false` it permits absent or estimated fee. Require an estimate for this delayed broker profile per AC §5.4. Never add an estimate to an incremental revision.

**A** Broker fill at 1 accrues USD 1 expense and payable, cash delta 0. Report issued at 5 for USD 1.25, original delivery at 9. Distinguish issue, snapshot and delivery.

- Cut 3 precedes issue. Both ledgers may show the estimate. Keep the obligation and alert past SLA. I propose withholding final incident clearance while a required report remains unissued. Retry at a fresh cut. Never leak the future amount.
- Cut 6 includes issue. Apply the report to venue truth at 5. Include it as a targeted economic record in the page history. If delivered at 8 it reverses 1, leaves expense 1.25, payable 0 and cash delta −1.25. Delivery at 9 is a duplicate. Missing coverage keeps the fence.
- Report delivered before fill stages until the target arrives. No duplicate estimate. A newer correction beating page zero invalidates the old comparison. Keep unique economics, suppress stale status and request a fresh cut.

**S** `accounting/ledger.rs` 4372–4408, 6427–6436, 6743–6793. A staged early commission, pending revision or unvalued fee can suppress the digest. A normal functional-currency accrual alone need not. Equal digests do not prove future obligations resolved. The unissued-report gate above is a conservative simulation choice.

**Read protocol.** **S:3660–3692** freezes a target history. `OmsInput::Query(ClientOrderId)` is narrower than reconnect (`engine/engine/orders.rs` 116–120, 482–496). Freeze an account read at arrival with time and selection ordinal, inclusive cursor overlap, stable scope/id, pages from zero, exact opens and all retained fill contributions plus ordered private records.
Only final completion supplies independent venue digest and proven common cut, full history and durability. Client recomputes ledger and grants after ingestion. Require matching nonzero digests, complete bidirectional order proof and no unresolved sends. Advance cursor only then. A latched incident still requires current authenticated digest-bound release.
**S** `oms/reconcile.rs` 59–91, 180–252, 276–353, 376–398 and `engine/engine/orders/private.rs` 14–44, 240–254, 423–443. Concurrent-order tracking starts with page ingestion. Track overlap from selection in sim. A timestamp alone cannot order two same-time revisions. Do not send stale status through before marking the comparison unusable.

## Other decisions and apparent agreements

### Dual views, lanes and faults · N-02, N-04, §§2, 6–7

**Agree** on immutable `Arc<SharedMmb1Tape>` for verified packets, contexts and lineage. **Amend** sharing a mapped timeline. Receipt 11 with lag 8 or 2 yields venue time 3 or 9. A request at 6 sees different books. Share projection only under identical mapping and delivery inputs. Keep cursors, dispositions and all mutable state local.
**S:1213–1292,1347–1427,1517–1586** provides client events. Project complete groups independently using latest required constituent time, preserving protocol order, epoch, capture, expansion and boundary identities. Explicitly sequence controls, deadlines and discontinuities. Preserve raw stamps and independent regression flags.
Use one axis, frozen source−offset per epoch. Qualified clocks require prior independent bounds. Reject impossible inversions, test feasible races jointly. Passive mappings require prior estimates and counted clamp ceilings. For missing/suspect exchange time require explicit labeled `ReceiveTimeApproximation` with mapped receipt r, v=r−lag ≤ r ≤ delivery=r+onward. No silent fallback.
Prove both views from seed through drain, including pending deliveries. Apply CS §5.1 to every exclusion. A complete receipt suffix through T+L proves only a bounded synthetic horizon. Refuse strict scoring on unverified tails. Bound reorder time, records, bytes and route separation. Prepare offline or stop. No silent drops.

**Agree** on priority-first reselection after each complete transition, same-time chain depth and separate work/byte limits. Only eligible lane heads compete. Baseline truth 2 before arrivals 3, swap independent same-venue rivals for sensitivity. Private 4 before public 5, compare ambiguous reversals. Timers 6, soft then discretionary 7. Recorded order wins.
**N-05 amend.** Known calendar changes are client rank 1 and venue (2,0). Unscheduled changes are venue (2,0) then observed client delivery. **S:3775–3790** recognizes `MarketStatus`, discontinuity and scheduled transition but omits `BookControl(Status)` (`book/contract.rs` 252–268, `book/lib.rs` 519–528). Under reverse ties a buy arriving at 5 can precede a halt at 5 via that encoding. Both encodings must block it. Normalize hard controls or reject that path.
Replace **S:819–837,2907–2998** boolean defaults and queued-target discovery. Bootstrap every calendar. Read the venue book’s existing `Session` for each routed book. Use the same rules for bar-only instruments. No competing latches (`engine/engine.rs` 2316–2345, `book/session.rs` 38–117, 144–192).
Closed dominates halt, then auction. Keep venue/product/instrument gates independent. Reopen cannot clear a breaker, invalidity or missing required status. Check bands, SSR, quoting, trading and freshness separately. Recheck crosses at phase exit. Preserve authorized cancels.

**Amend lanes.** Separate delay parameters for submit/cancel/edit/query, ack/fill/commission/result and public delivery. Map each to a proved physical ordering domain. **S** `types/orders.rs` 112–125 has no lane proof. Bind it explicitly to the capability version.
FIFO release 1+8 then 2+1 gives 9 then 9 by ordinal. Independent lanes permit 3 before 9. A fill at 4 before ack at 5 credits once, and the ack cannot reopen a completed order. Apply spikes before flooring and reserve serialization. Pin logical message, lane epoch, purpose, seed, sampler and transform. Start with constants and integer quantiles. ChaCha8 is a candidate for bounded draws subject to pinned reference vectors. No bespoke mixer required.
**Correction to my R1.** **S:2657–2663,3077–3109** passes the current prefix. `engine/engine/orders.rs` 369–376, 406–449 checks the latest cut. If step 8 commits before step 7’s receipt arrives, reporting 7 faults and claiming 8 durable fabricates proof. Start with a modeled flush covering the actual current prefix or refuse this scenario. Arbitrary lagging receipts need verified prefix history.
Reserve immediately, recheck on release, preserve the authenticated pure-cancel exception, never extend it to replacement. Freeze terms, original binding, owner and parent with every handed leg. `oms/wire.rs` 5–60 carries IDs alone. A local halt cannot recall a handed leg.

**Agree** on finite keyed fault scripts. Record physical disposition separately from observed outcome. Proven unsent suppresses locally. Ambiguous handoff branches reached/lost, keeps exposure and fences before retry. Early Gone leaves cancel demand pending. Retry once on acceptance/partial if still needed.
Drop, duplicate or reorder only whole groups within declared channel semantics. Private loss triggers `StreamLoss` on detection. Consumer-only public loss invalidates client state while venue matching continues. Missing underlying history suspends trusted matching. Never turn resource exhaustion into a simulated outage.

### FIFO, arrivals and fees · §§3–5

**Amend FIFO.** Accept a native priority boundary plus synthetic arrival ordinal. **S** `book/mbo.rs` 95–136, 186–201, 321–369. Use seq < next or seq ≤ last existing at join, with explicit empty case and valid epoch. A lone native seq 0 fails the proposed strict comparison against max=0. Only comparison is constant time. Rebuilding ahead requires quantities and earlier own leaves.
At one bid put X1, own 1, Y1. Cancel X then sell 1 against historical Y reaches us. Sell 1 against X then cancel Y misses us. Both end with empty historical FIFO and one print. Require ordered reductions, pairing and pre-state. Refuse ambiguous groups, hidden priority, unknown SMART paths or pro-rata under exact FIFO. Keep labeled proxies separate.
`Trade` emits, `Fill` does no depth work, paired reductions mutate once. A print can also emit evidence (`book/lib.rs` 154–188). Allocate one aggressor budget across better prices then touch in priority order. Two eligible own bids at 101 and 100 plus one sell lot through 101 can fill at most one, at 101. No second budget for crossing Add/Modify.

**Agree** on arrival validation. Resolve raw instrument, actual route, effective dated rules and exact allowed tuple. Client updates wait for knowledge. **S:2721–2733** excludes `ReferenceDataUpdate` from venue inputs. Require pinned applicable rules or supported sequenced changes. Refuse unmodeled transitions.
Check signed tick domain, lot and market-specific filters, reference freshness, multiplier, notional and reduction exemption without rounding (`refdata/spec.rs` 1305–1363, 1735–1774, `types/orders.rs` 145–175). Invalid history stops the claim. A known business refusal produces a report.
Sweep best-first within limit, collar and band. Protected market never rests. Refuse known empty market under this profile. Rest eligible GTC/Day residuals, expire Day at its boundary. Post-only/LimitMaker/ALO reject a crossing arrival before spending. IOC cancels residual. Insufficient covered FOK cancels with cumulative zero after atomic dry run. Unknown depth cannot prove insufficiency.
**Amend** arrival-only reduce checks. If a valid reduce sell 2 rests against long 2 and another sale removes 1, cancel unsafe leaves before execution. Default reject excess, no implicit clamp. Enforce common-control SMP across possible direct, SMART and implied overlap at admission, release and venue. Reject unprotected incoming crosses. Require evidence before any native cancel mode.
Native modify is atomic with fresh child leaves and separate parent facts. Same-price non-increase retains priority only if proved. Increase/reprice rejoins tail. Split replacement has independent arrivals. Preserve prior executions, parent reason policy, pending gaps and demand. Unknown reason requires query. No pipelining or ambiguous shared IDs.

**Agree** on rank-4 atomic private groups, separate channels where proved, fill-before-ack and ledger contribution deltas only. Bust targets the original fill. Recompute dependent facts from a preceding verified cut, preserve prior decisions, fence without current leaves proof. Gate unsupported revisions per `KNOWN_LIMITS.md` 44–48.
**Dispute signed rebates in F6.** `accounting/ledger.rs` 4102–4106 rejects negative fees. A −1 bp rebate on USD 200 would supply −0.02. Reject the schedule before running. Never drop or flip the sign. Use nonnegative inline simulated maker/taker charges, or the delayed channel above.
Pin schedule version, role, fee unit, exact rate or per-contract charge, minimum scope and rounding. Two slices with USD 0.10 each and a USD 1 minimum cost 2 per-execution versus 1 per-order. Support only declared semantics. HalfEven is a profile choice.

### Top and bars · §3.3

**Amend.** Direct top consumes known unspent size only. Aggregate top needs an explicit proxy label. **S** `format/records.rs` 1381–1415 defines bars. `engine/engine.rs` 3142–3151 calls `engine/engine/books.rs` 547–582, which rejects bars with registered routes. Require an explicit non-depth path for mixed runs. Preserve the same client OMS, risk and ledger.
Allow a declared participation limit arriving before a complete half-open interval and continuously eligible through completion. Share floor(volume×bps/10,000) rounded down to lots in arrival order. Carry GTC residuals. Empty, partial, halted or missing intervals give zero. No repeated liquidity on revision.
Range touch alone cannot justify a price. Require supplied VWAP or declared next-open proxy, adverse spread/slippage, outward tick rounding, range, limit, collar and bands. Reject infeasible slices. A gap can improve at the chosen proxy. No retrospective post-only rejection.
A 09:31 decision cannot use the 09:30 bar. IOC/FOK cannot wait for a future bar. Disable unsupported market, maker-only and immediate tuples on bar-only profiles. Defer close/mid proxies and auctions until independently justified. Auction phase alone gives no official price, cutoff, allocation or volume.

### Sweep isolation and SimCheckpoint v3 · §7

**Agree.** Own engines, clocks, cursors, queues, signals, timers, risks, OMS, ledgers, visibility, fault state and journal per case. No shared mutable DAG. A sibling timer, failure or deeper subscription must leave standalone bytes unchanged.
**S:49–50,1800–1888,2206–2258,2333–2371.** Use `mm:sim:checkpoint:v3\0` for matching. Reject v2 there. Retain v2 for unchanged scripts. Engine v3, OMS v1, Book v1 and MMJ1 step v3 stand only while payloads remain compatible.
Bind trusted manifest, tape identity and journal prefix. Preserve both writers, cursors, pending release proofs, frozen legs, generated queues, tie/depth ordinals, lane epochs/floors, draws, faults, sessions, generations and anchors.
Include spent depth, print IDs, joins, partial pair credits and expiry, trade reservations, bar budgets, physical ledger, fee obligations and frozen reads. No scratch evidence. Defer through refresh, incomplete groups, Binance buffering and active pagination. No cut after failure.
Validate sorted tagged bytes, digests, schema, pins, links, uniqueness, counters and quantity invariants. Restore without external effects and regenerate venue truth from pinned sources. Client MMJ1 alone omits undelivered events.

## Changes to my own position

- Adopt Neon’s bounded k set and existing wide quotient helper. Drop my generic factor-cancellation suggestion. The archive bound suffices.
- Accept the compact FIFO anchor with the inclusive-max correction. Adopt Neon’s synthetic FOK cancellation over my expiry convention. Both are representable (`oms/lifecycle.rs` 36–46). Reserve expiry for the Day boundary here.
- Narrow my delayed writer proposal to receipts the engine can verify. Separate published and reserved depth explicitly. Add an issue-time obligation gate to my earlier digest comparison. These distinctions change F1, F3 and F6.
- Retain cumulative ceiling, print-backed passive volume, debit carry and complete next-bar eligibility. Preserve dissent on alternatives until evidence resolves it.

## Synthesis guidance and merged golden fixtures

Use Neon’s numbering for this proposal. Keep the competing rules visible wherever the expected result changes. Require one net ledger contribution per execution lineage across all three models. A-numbers below refer to Astra R1 fixture numbers. Start each branch fresh, in continuous trading with valid synthetic rules, unit lots and ticks, zero fees unless stated. Times are ms. Require successful controls as well as refusals.

| ID | Merge | Decisive oracle |
| --- | --- | --- |
| F1 | A1, A2 | Ask 102→100 at 3, receipt 11, delivery 12. Post-only buy 100 arrives 9, refused at venue, learned 10. T=9,L=8 needs receipts through 17. Tied cancel/sell 1 flips 1→0 under reverse order. Hard halt wins both. Test stale writer receipt. |
| F2 | A3 | X3, own 2, Y2. X→2, Y→3, sell 3 fills own 1. X→4 instead moves behind, fills own 2. Test seq 0, own shrink/increase, paired detail, ambiguous order and non-FIFO refusal. |
| F3 | A5, A6 | Run corrected 40/45 pair above, partial ceiling and pre-join cases. Own bid 2 behind 10. Drop 10→4 then paired 2+4 leaves 4 ahead. In a separate branch the same drop followed only by a sale of 6 after expiry fills 2. Test trade-first 8→5 after sell 3 and HL top disagreement. |
| F4 | A8 | Buy 5, range 104–108, VWAP 105+1+1=107, volume 23 at 10% fills 2. Next eligible volume 30 fills 3. Limit 106, empty, same-bar, immediate wait and late auction each yield zero. Verify bound ledger records. |
| F5 | A7, A4 | FOK 6 against 5 spends zero. IOC 6 takes 5, cancels 1. Exercise maker cross, reduce race and SMP. Parent 5 filled 2, child 4. Preserve 3, remove with cumulative 2 or fence 3. Split overlap 7. |
| F6 | A2, A9 | Halt, close, reopen, unrelated clear still blocked. Day expires. Matching clear plus fresh valid book restores eligibility. USD 200 each at 1 bp maker and 3 bp taker gives 0.02+0.06=0.08. Reject rebate. Exercise both commission cuts, early report and duplicate. |
| F7 | A4 | Against 10 two IOC buys of 6 take 6+4 across accounts. Repeat after first with bid-only, unchanged, shrink, rise and verified replacement variants from Q4. Assert explicit own zero at current pin and unknown if stale. |
| F8 | A10 | Ambiguous send, early Gone, dropped partial 1 of 2 at 5, read at 6, second fill at 7 before page zero at 8. Reject stale comparison. Fresh paginated cut credits 2 once. Bust second → net 1, fence, no inferred reopening. Test lost branch and authenticated release. |
| F9 | A10, A1 | Three cases alone and permuted, including different lags, depth and extra timer. Compare exact per-case traces and covered shorter prefix across chunks, excluding terminal actions. Inject sibling failure and unverified tail. |
| F10 | A5, A9, A10 | Restore before/after partial pairing, pending release, in-flight cancel, spent depth, joins and delayed commission. Require identical suffix and final digests. Reject corrupted references, counters, pins and v2. Defer unsafe cuts. |

**Keep open** actual route/allocation proof, matched latency and queue calibration, bar routing, lagging durability evidence and broker fee coverage. Compare held-out fill rates and signed markouts by product, feed, queue and latency bucket. Determinism, fidelity and throughput require separate evidence.

**Handoff** — Astra 6.3 Round 2 complete. After both independent responses finish, the assigned synthesizer should draft one specification, retaining disputed choices and these discriminating tests.
