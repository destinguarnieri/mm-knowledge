# MM v05 Post-Component-9 Strategy Capabilities, Gaps & Research Ergonomics (Strategies 1–6)

Status: confirmed

## Review state

| Field | Current value |
| --- | --- |
| Revision | `0.2` |
| Phase | Confirmed (Revision `0.2`); Phase U1 + Phase U2 complete, audited & verified |
| Equal peers | Astra 6.3 (`xhigh`) and Gemini Neon (`XHigh`) |
| Last completed action | Phase U2 (`U2-A` `F8` + `U2-B` `F9`/composite `v5` `F10` + Neon `XHigh` audit + Astra surgical fix) independently verified (`476/476` Rust dev/dst, `5/5` `mm-ingest`, `48/48` `mm-py`, `179/179` Python) |
| Open decisions | None for U1/U2 design (`P-01`–`P-04` confirmed by founder). Entitled real-data qualification (`U1-c`) and Component 10 live connectors/runtime remain next. |
| Next participant | **Founder (Destin)** |
| Next action | Commit Phase U2 checkpoint, then run hands-on real-data provider tests (`U1-c`) and/or kick off Component 10 (`mm-capture`, `mm-venues`, `mm-live`). |

## 1. Objectives, boundaries and dependencies

Use the six strategies in [[projects/mm-v05/mm-v05-planning-sequence#Checkpoint after component 9|Destin’s post-Component-9 checkpoint]] to test research usability on entitled data. The current brief selects Hyperliquid maker → Binance taker for S3. Carry forward the recovery requirements of C9’s earlier venue example.

This draft proposes extensions to `mm_v05@4bf71ee` under [[projects/mm-v05/margin_and_accounting/mm-v05-margin-and-accounting|AC 0.4]], [[projects/mm-v05/event-engine/mm-v05-event-engine|EE 0.3]], [[projects/mm-v05/instrument-identity/mm-v05-instrument-identity|II 0.3]], [[projects/mm-v05/capture-and-storage/mm-v05-capture-and-storage|CS 0.3]], [[projects/mm-v05/order-book/mm-v05-order-book|OB 0.2]], [[projects/mm-v05/oms/mm-v05-oms|OMS 0.2]], [[projects/mm-v05/exchange-simulation/mm-v05-exchange-simulation|ES 0.2]], [[projects/mm-v05/signals/mm-v05-signals|Signals 0.2]] and [[projects/mm-v05/research-framework/mm-v05-research-framework|RF 0.2]].

**Fail-Closed > Clever.** Keep the Rust core synchronous, single-threaded and free of Python and network I/O. Keep floating arithmetic and pinned `libm` confined to `mm-signals` among the nine workspace crates. Use checked fixed-point economics, exact per-unit conservation and immutable catalog authority. Preserve legacy bytes and fail closed on unknown profiles. These are design requirements. §5 separates evidence and authority.

## 2. Technical contract

### 2.1 Offline intake, authority and delivery (`S-01` · F1)

- Place operator-side `mm-ingest` outside the nine crates. Inspect each authorized CSV, Parquet, DBN or depth schema. Preserve source SHA-256, units, presence, raw identities, mapping dates, clocks, conditions, gaps, revisions, empties and expected coverage. Emit candidate `MMB1`, provenance, reference mirror and tape descriptors.
- Independently verify full decode, counts, profiles, roots, dependency closure and rights before enrollment. Match canonical `BarSpec` bytes across segment catalog, recipe and route. Resolve raw IDs through the dated dictionary. Keep raw instrument and spec IDs distinct.
- Keep launcher `Catalog` authority (`colo`, pin, root) immutable per process. Admit only entitled IDs of the right kind. New exports, approvals and seals require independent enrollment and a fresh trusted process. A digest alone grants no authority.
- **Captured.** Keep ordinary `SharedMmb1Tape` decoding and `strict_through(drain)`. Require `HAS_RECV_TS = 1`, venue time ≤ local receipt, verified seed through drain and receipts through drain plus the applicable maximum lag. Deliver to the client through the pinned transport.
- **Modeled.** For end-only bars preserve absent local receipts on wire. Use a separate `ClockLabel::ModeledHistoricalBar` path with venue completion at bar end and client availability at `max(end, approved publication bound) + nonnegative pinned delay`. Pin the end-only publication assumption explicitly or refuse. Preserve group atomicity and causal order on both projections.
- `ModeledHorizonCoverage` must prove seed, all expected calendar intervals, publications, gaps and tails for both projections through drain. Reject unproved coverage and unsupported controls. Label plans, pins, results, seals and restores. No measured-latency claim.
- Before DBN MBO qualification prove capture-to-`RowContext.expansion_ordinal` mapping, native `F_LAST` across expansions, one normalized final close, distinct identities and idempotent retransmission. Refuse missing or conflicting evidence.

### 2.2 Calendar bars, limits and execution (`S-02`, `D-01` · F2, F3, F5)

- Preserve `Limits::default()` (256 closes per builder). For new plans pin native capacity per builder (1–4, proved against group cardinality) separately from derived capacity (256). Check total reserved closes ≤8,192, nodes ≤4,096, edges ≤32,768 and projected prints/bars ≤350,000 per group. Reject surplus at runtime before publication.
- Compile ordered half-open UTC fragments from dated sessions, including holidays, DST, auctions, early closes, breaks and last publication. Route dated specs with disjoint validity into one logical series. Pin the full binding schedule and checkpoint the active cursor. Bound the catalog separately, including its current 4,096-entry limit until a versioned extension is proved. Never allocate a graph node per name per date or infer complete coverage from endpoints.
- **D-01 A.** Keep single-source history in `SignalGraph`. Retain `Output::Value` for close and existing selector tags. Add typed `Open`, `High`, `Low` (price) and `Volume` (quantity) selectors on the bar builder. Bind parent, field, domain, unit/scale, anchor, interval, eligibility and reset policy into lineage. Reject incompatible ports at freeze.
- Advance once per eligible `(sequence, phase, close ordinal)`, even for equal values. Preserve ordered OHLCV, optional trade count and presence in replay with separate ordinal keys. Keep final node samples distinct from ordered close rows. Never infer native turnover from the current zero `price_volume` placeholder.
- `RollingSum(N)` takes same-unit volume atoms with zero anchor. Freeze positive bounded N, preallocate the ring, subtract the outgoing term before checked `i128` addition and warm until N eligible closes. Reject overflow. Restore ordered entries, cursor, count, sum and last key with consistency checks. Bound encoded history rows at 16 KiB, each slice at 16 MiB and actor payload at 64 KiB.
- Give `BreakReset::Carry` a distinct digest tag for completed observations. Preserve inherited event-bar carry, default duration reset and legacy digest bytes. Process eligible closing samples before cleanup. Native bars advance only on delivery. Expose excluded partials and empty bars as invalid here, with no sample or invented OHLC. Never flush a partial at tape end.
- `Event::Gap` clears dependent histories, partials, joins and cached readiness. Require verified reseed and rewarm even on same-group recovery. Ordinary native packets cannot clear `needs_seed`. Pin a restart or stop.
- **Execution.** Keep one physical liquidity budget per raw instrument. On new `BarRoute` plans validate source, units and positive `bar_spec_id` against one executable cadence, allowing disjoint dated IDs. Skip known signal-only bars before touching execution cursors or liquidity. Reject unknowns. Never replay an interval for a revision.
- Schedule each transition once through the client and forward once to venue truth. At a clean scheduled `Closed → ContinuousRth` exactly at bar start, do not stamp `last_interruption` for the opening itself. Preserve prior interruption evidence, loss, halts, mid-bar reopening and close precedence.
- Require arrival strictly before start, continuous eligibility, complete bar, price protection and shared lot-rounded participation. At scheduled close, expire Day before matching and block GTC fills. Use daily RTH bars for signals and eligible intraday bars for fills. A Day order sent at the open misses the opening interval.

### 2.3 Clocks, marks and worker safety (`S-03`, `D-03` · F5, F10)

- Use a pinned host `CutoffSchedule` cursor through silence. Keep ≤256 pending markers. Pre-arm through the maximum service delay, using one timer only with proof of rearm before the next boundary. Refuse schedules exceeding that bound. Budget bar timers and fired/stale generations separately through drain. Never evict required duplicate evidence.
- Checkpoint scope, observation times and ages, first contamination, unproved timing, cutoff sequence, boundary `B = cutoff + grace`, cursor, timer ID/generation and disposition. Carry relevant evidence across rearms. Every affected pending cut latches a relevant group observed after B before service. Equal-time facts count only if already consumed.
- On unproved, contaminated or excessively late strict cuts invoke `OnLate::{Skip, Defer, Halt}`. Never reconstruct the past. Test per-leg availability independently. Safety and economic processing continue on every path.
- Apply `[score_start, score_end)` to every strategy and external reply. Warm without opening risk. At end block new exposure including pending releases, schedule withdrawal even through silence and drain through the declared horizon. Keep racing fills, costs and unresolved obligations visible. Refuse incomplete scoring.
- **D-03 A.** Pin a compact, bounded valuation stream or generation rule separately from recipe JSON. Only the authenticated sequencer may issue `OmsInput::ValuationUpdate`. Derive each update from validated consumed client facts. Journal scope (account, instrument, capability), source identity/sequence, time, availability, quality, integer mark, expiry and expected/new policy versions.
- Require an authorized base policy, matching prior version, strictly increasing version, approved freshness and unchanged nonvaluation authority, including grant deadlines. Verify evidence before installation. Stale, partial, revised, gapped, conflicting or unbound facts cannot authorize increases. Missing required updates block the cut even if an older policy remains valid. Keep research closes distinct from liquidation and official marks.
- Apply the same policy validation, venue checks, epoch advancement and admission proof as a full policy install. Pin the feed cursor and effective policy state on restore. Require Rank 7 installation strictly before B for that decision. A Rank 6 cutoff at the same instant cannot rely on it. At release a changed proof vetoes the ticket even at unchanged price. Re-admit from current facts.
- **Bar limits.** Derive side from target minus actual position at decision or reply. Use a bounded `price_collar_bps` around a positive current mark. Round the maximum buy down and minimum sell up on the legal grid. For fills round VWAP or a pinned open proxy plus adverse costs outward to ticks and check range, bands and limits. Pin lifetime and repricing. Retain unchanged valid work.
- **Contained v4.** Keep stateless OS-isolated `BarStrategy` outside native sweeps. Send only consumed compact reads with raw ID, series, sequence, age, readiness, units, multiplier, positions and sizing inputs. Enforce 1 MiB snapshot, 2 MiB payload and 64 KiB proposal. A recent window cannot replace recursive seeds.
- Keep C9’s one pending request per actor, positive latency, deadline, typed quantity replies and current Rust admission. Capture outcomes before simulation cuts and restore without redispatch. Preserve old proxy JSON pins by explicit activation of new terms.

### 2.4 Native strategies and research workflow (`S-04`, `S-05`, `D-02`–`D-04` · F3–F5, F7, F10)

- **S-04.** Map a closed `StrategySpec` union in `mm-py` to pinned Rust `Strategy` actors with one construction path for simulation, restore and replay. Retain the two-slot `Ladder`. Add S1, skewed S2, S4, S5 and S6. Use one scoped account and at most one batch per actor per decision.
- `plan / inspect / explain` must expose effective case differences, clocks, coverage, bounds, costs and one trace from input ages through desired orders, vetoes, fills and postings. Preflight 8 MiB recipe JSON, 256 MiB segments, checkpoint and queue budgets, 512 MiB stored/decoded journal limits and one million rows per observer table.
- Pin `ObserverConfig`. Omit optional diagnostics only. Preserve independent per-step counts including zeros, required keys, prefix and final digest. Verify against an independently pinned final state digest. Publish only a drained, sealed and verified replay interval. Require separately authenticated continuations for larger studies. Discard a failed stage. Withhold aggregate equity, Sharpe and drawdown without qualified marks, flows, FX and sampling rules.
- **D-03 A, cases.** Pre-enroll typed `SweepCase` strategy parameters, domains and valid combinations. Reject unknown, duplicate or out-of-domain overrides and any input, policy, graph or model substitution. Canonically bind the base recipe, effective values, actor and valuation pins to `Provenance.config`, execution, seal, resume and replay. Retain legacy recipe hashes on unchanged paths.
- **D-04 B.** Share a sequential prepared-case runner between `SweepRunner` and `mm-py`. Retain the single-tape wrapper. Reject duplicate keys before work. Attach each required projection once per case and check every horizon. Share only immutable decoded tapes. Isolate all mutable state and return results or errors in key order. Bound retained results as well as active work.
- Version `SimFeeSchedule` for integer ppm (1 ppm = 10⁻⁶ of notional = 0.01 bp). Pin dated tiers, slice rounding and minima. Require separate signed rebate and posting proof or reject those schedules. Qualify costs before real S2/S3 P&L claims.

**S-05 · Strategy contracts**

- **S1.** On each eligible bar cut use a point-in-time roster including exits. Start with full coverage and ≥50 ready candidates. Preserve actor-wide safety on any missing required read. Partial cohorts require explicit scoped dependency and withdrawal proof. Rank volume descending then raw ID ascending, take 50, then rank EMA10(close) − EMA200(close) the same way. Long first K and short last K with `1 ≤ K ≤ 25`. Require comparable volume units and identify any close × volume proxy explicitly.
- Run linear crypto perps and equities separately with exclusive non-spot targets. For the dollar-neutral fixture use fixed research budget E per side, 2E gross, positive inverse return volatility normalized within each side. Floor magnitudes to lots with mark, multiplier, FX and scale. Recheck residual, locates, SSR, costs and caps. Show target, admitted, working and filled gross/net separately.
- Explicitly target zero for dropped holdings or work. Track blocked exits and replan from actual positions after cancels and racing fills. U1 uses additive limits. Refuse unsupported settlement or lifecycle spans. Full funded evidence requires §2.6.
- **S2.** Treat live `SamplerSink` rows as diagnostics. Use certified replay data, pinned feature lineage and offline-only future labels. Fit NNLS or supported identity GBDT on training, select and freeze model and quote parameters on validation, then evaluate once on untouched test. Enforce RF §2.3 per artifact, profile, exporter and target. Compare the actual skewed quote function against an independent oracle. Bound post-only inventory including leaves and withdraw on invalid dependencies.
- **D-02 A.** For own-excluding width d and bid/ask sizes b,a, check both the increment above bid `d·b/(b+a)` and the offset from external midpoint `d·(b−a)/(2·(b+a))` as in C8. Arithmetic overflow or any integer argument magnitude >2⁵³ gives `DomainError`. Never round an out-of-range integer, rescale sizes or fall back to public depth. Count failures and censor affected labels. Withhold qualification outside predeclared coverage tolerances.
- **S5.** At a clean daily marker update a host-owned `SeriesId` once from consumed, valid, same-date SPY/QQQ closes on a common visible basis with positive denominator. Divide adjusted levels before EMA10 − EMA200. Checkpoint both parents, date, action cut and moments. Suppress an incomplete pair and rewarm absent continuity proof. Prove prefix invariance. Keep graph edges single-domain, NNLS unchanged and synthetic series non-executable.
- Advance qualified signals even if markets are closed, independently of order permission. Enable splits only under pinned point-in-time schedules gated by visibility and effectiveness, or proved causal updates on both views. The current venue refuses changing reference data. Rewarm at the new anchor unless an exact state transformation is proved. Never rewrite prior decisions.
- **S6.** From one fine SPY stream derive session-anchored 1H cuts and a complete exchange week. Keep the shortened final fragment for weekly coverage even when excluded from hourly decisions. In the single-domain graph checkpoint the pinned calendar builder’s partial coverage, max high, min low, last close, three EMA10 states and last completed week. Require ten complete weeks.
- Finalize once at last required availability before a coincident eligible hourly cut. Otherwise use only a fresh prior completed channel if ready. Preserve the last decision key. S5 and S6 expose signals and decision timing pending P-03.

### 2.5 S4 grid and clearing (`S-06` · F2, F6)

- Use one dated NQ contract with qualified Databento definitions, sessions, status and FIFO evidence for priority claims. Derive 15-minute bars from committed prints on a routed client. Native bar clients exclude client books and `BarParticipation` rejects post-only. Pin current price, spacing, bias, cap and stable deduplicated grid and distribution slots.
- For the long fixture bid from current price down to a warmed EMA200. Refresh between bars on market, timer, private and reconciliation inputs. Distribute confirmed inventory at the first legal tick strictly above the chosen rational entry. Require reduction proof including all possible sell leaves.
- Keep cancel-first `OrderReconciler`. A cancel retains exposure until terminal proof. Reserve linked endpoints additively absent proved exclusion. Preserve intent and recompute on the next eligible callback. Submit a safe distribution in the fill decision if no cancellation is needed. Measure delay and starvation.
- Expose scoped `Context::position_basis(raw)` with signed quantity, scale, multiplier, currency, variation regime, signed remaining basis in 10¹² money atoms per unit, and optional settlement price. For multiplier a/b the price in 10⁹ atoms per unit is `basis × 10^qty_scale × b / (qty × a × 1000)`. Check the exact rational or return flat/unavailable.
- Require sequenced venue clearing events and private delivery for overnight tests. Emit replay basis changes even without contract postings. For `DailySettlementReset`, only cycle finalization resets carried clearing basis. For original-entry holds use a separate bounded checkpointed `TradeBasisTracker` from ordered applied fills including prices, scoped economic IDs, revisions and bust targets. Replay dependent changes from a verified preceding cut. Compare quantity to the ledger before new risk, fence on mismatch and never mutate clearing basis.

### 2.6 Independent U2 gates (`S-07`, `S-08` · F8, F9)

**S-07 · Funded S1.** Require authenticated capital on client and venue ledgers, settlement by trade date and sequenced lifecycle facts including funding, borrow, commissions and corporate actions delivered privately. No harness-injected economics.

- Compute NAV in checked 10¹²-scale money from cash, signed receivables/payables, signed security market value, linear derivative P&L from current basis and unsettled variation/accruals. Apply qualified FX and count each balance, flow and cost once. Separate eligible collateral from NAV.
- Reserve shared resources by account, segment and purpose under dated additive initial and maintenance rules, haircuts, borrow, fees and worst feasible fills. Keep gross limits. Recheck at admission, release and after economics. Apply `SnapshotCoverage` and `replace_reservation`. No unproved offsets or cross-venue pooling. Pin breach restrictions, liquidation order, latency, prices and costs.

**S-08 · S3.** Preserve single-venue refusal in existing profiles. Authenticate a new v5 composite with one sequencer, one client OMS and ledger, and a bounded `BTreeMap<VenueId, VenueSimulator>`. Isolate venue truth, books, ledgers, queues, debits, clocks, lanes, faults and tape pins. Namespace equal-time keys. Bind account, route, instrument, book and immutable generation through release, cancels, queries and reconciliation.

- Use `Actor_HL` on `A_hl` and `Actor_BN` on `A_bn`. Subscribe both to `Private` and `Reconciliation`. Grant the hedge actor read-only access to the named maker’s committed contributions. Derive changes from applied economics by scoped fill identity, revision and bust status. Resolve the original target even if its revision is unchanged. Before either decision expose committed hedge health and withdraw makers for debt, fencing or lost hedge coverage.
- Stage a tracked protected Binance limit-IOC per hedgeable maker fill. Precheck obligations separately. Only accepted IDs bind attempts. An atomic veto consumes no IDs and retains all unbound debt. Keep nonterminal IOC/FOK slots frozen through partial fills without ordinary cancel or replace. Preserve independent safety withdrawal. Credit only applied fill changes. Checkpoint credits, unbound debt, attempts and ambiguity. Require terminal proof before retry, reconcile ambiguity, bound retries and escalate on exhaustion.
- Scope host and engine halt flags, status scans and invalidations by venue, product group and instrument. Separate maker tradability from required portfolio valuation. A separately admissible Binance IOC may proceed during an HL halt with valid coverage. Lost marks, firm stops or mismatch fences preserve debt and require cancellation, alert and reconciliation. No emergency exemption.
- For positive cap use `x = abs(filled HL inventory)/cap` independent of Binance. Long inventory widens bid distance by `s·x/(1−x)` and tightens ask by `s·x` from half-spread s. Mirror shorts. At or above cap withdraw increases before singular division, clamp tightening to s and record breaches. Bound worst working leaves separately.
- Use a bounded allocation-free client depth walk for size, VWAP and worst price. Reserve pending and known spent depth until proved replenishment. Reject unknown coverage, conversion or unhedgeable clips. Keep HL BBO separate from L2 and require the selected Binance product’s seed bridge. Require bid ≤ executable hedge sale − costs − profit and ask ≥ executable hedge purchase + costs + profit. Round outward and recheck post-only at arrival. Never read hidden venue debits.

## 3. Worked verification matrix

These are acceptance tests to implement. Use independent branches unless stated otherwise. Use first-value EMA seeds, α = 2/(n+1), event steps and n eligible closes for readiness here. Rationals give mathematical expectations. Compare engine bits under C8 ordered binary64.

**F1 · U1 intake and clocks**
- Raw 17, spec 8001, [0,60 s), open 100.25 → 100,250,000,000 atoms, volume 1.25 at scale 2 → 125. Receipt 60.2 plus delay 0.1 gives client 60.3. Marker 60.25 sees nothing. None/Zstd preserve canonical payload with separate physical pins.
- Without receipt, ordinary decoding fails. Approved publication at end plus 0.5 s modeled delay gives 60.5. Reject a missing modeled interval. In a separate receipt-minus-lag run, drain 100 plus lag 3 requires 103, so 102 fails.
- Reject sub-nanounit prices, conflicting specs, duplicate intervals, altered descriptors and missing rights. Two DBN expansions with common native sequence and row ordinal need distinct capture IDs and expansion ordinals. Retransmission adds zero. Conflicting reuse or misplaced final flags fail.

**F2 · U1 breaks, ordinals and capacity**
- NQ fixture at 20,000, 92 + 92 + 16 eligible 15m closes across two scheduled breaks. Restore midway. Carry gives 92 → 184 → 200, first ready on day three bar 16. Default reset gives 16. Preserve inherited carry on a separate unfinished event bar.
- Two eligible closes of volumes 3 and 4 in one group advance `RollingSum(2)` twice to 7 under one actor decision. After restore, 5 yields 9. Excluded partials and empties add no observation. A gap requires reseed and fresh warmup. Exercise both DST changes, early closure, arithmetic overflow and excess burst refusal.

**F3 · U1 S6 and bar eligibility**
- Nine weeks at H/L/C 110/88/99 remain warming. Friday holiday ends week ten Thursday at 121/99/110. Restore before the final fragment. EMA10 gives 112/90/101 only on completion. Monday’s first hour sees that prior channel despite a current spike. Missing fragments block completion and duplicates cannot advance twice.
- On an open route a buy for ten arrives at 5, lot one, eligible crossing prices. At 30 present [10,30) volume 100 and [20,30) volume 10 in both orders at 10% participation. Only the short interval is executable. Require one unit either way. Unknown spec fails.
- Separate venue fixture with a still-resting prior GTC, uninterrupted [09:30,10:30) ET, volume 20 and 10% participation permits two units against four leaves. Same-start arrival or mid-bar reopening gives zero. An ordinary Day arrival after open waits for a later full interval. Verify one transition per view and zero fills on both a daily bar and an intraday bar ending at scheduled 16:00 close.

**F4 · U1 S5 pair and split**
- After 199 ratios of 2, consume 550/250 once on date 200 in either arrival order before the marker. Fast 112/55, slow 2012/1005, spread 76/2211. Late, invalid, zero or prior-date denominator gives no update.
- Separate constant 600/500 history → visible effective 2:1 SPY split. At the new anchor both adjusted prior and current ratios are 300/500 = 0.6. Earlier decisions retain 1.2. Expect zero spread after qualified rewarm or exact transition, no false crossover or synthetic order.

**F5 · U1 S1, recurrence and worker**
- Fail default builder 33 and static marker 257 separately. Run 51-name × 500-cut plans on crypto and equities with bounded native builders and 200-bar volume windows. Use an intraday schedule within dated catalog limits and prove 25,500 causal mark updates across the 500 cuts per plan. Verify encoded bounds, second-close refusal at capacity one and rejection of an oversized inline policy recipe.
- With 49 higher-volume names, raw 50 beats 51 on a tie. Give 50 a long position. Raise 51 by one volume unit, emit zero for 50, cancel its working buy and recompute after a racing fill. Reject an unready required name, missing locate or stale mark.
- K=2, E=$1,200, vols 10%/20% each side → $800/$400. Unit lots, FX and multiplier one, marks 100/50/80/40 → +8/+8/−10/−10, gross $2,400 and net zero. First mark 101 → +7, gross $2,307, net −$93. Reject at $10 tolerance.
- Mark 100, tick 0.01, range [99,101], adverse cost 0.02. At open 100 buy limit 100 misses and 2 bp fills at 100.02. Open 100.01 misses that collar. Open 99.95 fills even at zero offset. Reject absent VWAP without proxy.
- Two four-unit orders arriving 10:00:01 miss [10:00,10:05). Retained through 10:10, 5% of 100 fills 4 then 1. Repricing each bar can miss both. Halt or revision adds zero.
- At time 100, Rank 5 delivery and Rank 7 policy leave the Rank 6 marker without the new mark. Test a later clean cut. Version 7 ticket followed by version 8 before release at identical price must veto. Two allowed parameter values must yield distinct effective pins. Refuse unauthorized overrides and mismatched resume pins.
- Separate v4 two-cut run over 51 names with changed ranks. Test an unavailable leg and exclude an unconsumed row. Reject >1 MiB snapshot. A timely reply after a policy change faces current checks. At deadline time out once with no new risk.

**F6 · U1 S4 basis, cancellation and correction**
- $20/point, tick 0.25, EMA 19,999.50. FIFO buy 2 at 20,000 → immediate safe sell 2 at 20,000.25. Before a sale, buy 1 at 19,999.50 → basis $1,199,990, rational entry 19,999 + 5/6, next tick 20,000. Cancel old sell first since 2 + 3 > 3. One racing sale leaves at most two to offer after terminal proof.
- Independent three-contract hold with no prior variation. Publication alone changes no basis. Finalize at 20,001 → +$70 and reset to $1,200,060 basis with a zero-quantity-change row. Preserve original WAC through restore. Close at 20,002 adds $60, total $130 before fees.
- Separate buys at 20,030 and 20,020, one each. Finalize at 20,010 → −$600 and 800,400 × 10¹² money atoms of basis.
- From the original three-contract position before clearing, sell one at 20,001 → +2. Full replacement of that sale by −2 → +1. Bust the sale → +3. Duplicates add zero. Reconcile after each, retain rational trade WAC and fence until cleared. Cancel excess sells before resizing from confirmed quantity. Independently revise the original two-unit buy to 20,000.50 → +$20 basis, entry 20,000 + 1/6, tick 20,000.25.

**F7 · U1 S2 labels, promotion and execution**
- Public 100/102 midpoint 101 → future own-excluding 100/102 with sizes 3/1 gives microprice 101.5 and target +0.5 price units. Censor unknown visibility or gaps. With B=100 and embargo=horizon=10 require `max(t+10, label_end, availability) < 100`. Purge t=90 and availability 100. Accept 89/99/99.
- Width 10⁸ atoms and sizes 10⁸/10⁸ fail the first projection. Sizes 1/100,000,001 fail the second. Width 2²⁶ and both sizes 2²⁷ admit exactly 2⁵³. No quote on invalid required features.
- Require ≥10,000 distinct ready non-test vectors including 6,000–9,500 distinct validation rows and adversarial probes. Trees need all reachable branches and bijective leaf agreement. At threshold 1, input 1, leaves −1/+1, XGBoost `<` gives +1 and LightGBM `≤` gives −1. Require 0 ULP to the ordered oracle, RF native margin proof and zero action/tick/lot flips. Reject changed lineage or 5,999 validation rows.
- Sweep eight isolated validation cases covering `CalibratedL2` and `MboL3Fifo`. Three ahead and two own at bid 100, no prior drops or debits, qualifying sell four → fill one. Trade-less cross zero. Ambiguous MBO stops. Verify warmup zero risk, end withdrawal and drained economics.

**F8 · U2-A funded S1**
- Reconcile a $100 share before settlement ($1,200 cash − $100 payable + $100 security) and after ($1,100 + $100), both $1,200. Balance every posting group by unit.
- Separately assume $1,200 eligible and 50% IM on $2,400 gross. Accept exactly at limit. Another unresolved $100 buy requires $1,250 and fails. Unknown snapshot coverage retains existing holds. At 25% maintenance and $550 equity trigger the $50 shortfall procedure. Test a proved reduction and reject missing marks, unproved hedge removal and unsupported offsets.

**F9 · U2-B S3 skew, liquidity and recovery**
- Fixture only, HL mid 10001 cents, s=4, tick 1, Binance executable 10000/10002, costs plus edge 1, cap 10. Flat 9997/10005. HL +5 with Binance −5 gives 9993/10003. HL −5 gives 9999/10009. At ±10 and beyond suppress increases and clamp remaining ask/bid to 10003/9999. At +9 with one possible buy add no bid. Reject cap zero, stale depth and crossed post-only arrival.
- Separate protected sell of 0.5 BTC down to 99,999 against 0.3 at 100,000 and 0.5 at 99,999 gives VWAP 99,999.60. If a second HL fill races withdrawal, a protected second 0.5 IOC against unchanged depth fills at most 0.3. Two HL buys totaling 1 leave at least +0.2 residual. No fresh full-size quote until proved replenishment. For the first 0.5 bought at 99,989.50, +$5.05 gross becomes −$4.949455 at 1 bp per leg. Block that quote under those fees.
- In a separate covered book, maker fills +3 and +2 create two frozen sell IOC slots. Test grouped and successive arrivals. Restore after handoff. ACKs, duplicates and page overlap credit zero. Credit −2/−2, wait for terminal proof on the first residual, retry one and fill −1. Positions +5/−5. Bust the +2 maker → net −2, fence and reconcile.
- Exercise an atomic veto with no wire IDs and retained obligations. An HL-only halt with valid required marks permits an otherwise eligible Binance IOC. Missing valuation or a firm stop blocks it.

**F10 · All phases, scoped to enabled profiles**
- Cuts at 10/20 ms, relevant observation at 21 before service at 22 contaminates both. Restore before service for identical `OnLate` outcomes. Reject an insufficient pre-arm window. Check silence, rearm, stale generations and duplicate firing.
- Compare each case alone and in either order with a successful or failing sibling. Compare per-key results, errors and digests. Duplicate keys reject the whole request before execution. Verify unchanged tape attachment counts.
- Over identical pinned intervals compare ordered outputs, actor state, slots, samples, positions, postings, balances, prefix and final client digest across uninterrupted execution, safe-cut restore and sealed zero-Python `replay_mmj1`. Continue the simulator separately to compare queues, future fills and physical state.
- Preserve ordinary v3 golden bytes, scripted v2 isolation and quiet/pending external v4 bytes with no redispatch. Activate new input, state and digest formats explicitly at genesis. Legacy readers must refuse new tags, including `ValuationUpdate`. No inference or downgrade. For v5 authenticate the common safe cut, route map, client debt, both venues, queues, clocks, lane floors and tapes. Reject altered timer, prefix, venue, receipt, queued reply or approval.

## 4. Decisions and remaining choices

The eight agreements are identified at their contract sections. [Astra R3](astra-round-3.md) records the alternatives, evidence and limits of these engineering resolutions.

| ID | Resolution in `0.2` | Boundary or reconsideration trigger |
| --- | --- | --- |
| D-01 | **A** · Graph OHLCV and bounded rolling volume (§2.2) | A required single-source operation cannot meet graph bounds. S5 remains a host join. |
| D-02 | **A** · Explicit `DomainError` (§2.4) | Real coverage fails and a separately versioned exact rescaling profile passes parity and refusal tests. |
| D-03 | **A** · Compact sequenced marks and approved typed case parameters (§§2.3–2.4) | Full policies and pre-enrolled recipes remain valid for small runs. Never lift the trust or byte limits. |
| D-04 | **B** · Sequential prepared cases (§2.4) | Profiling shows a bottleneck and a bounded outer executor proves memory, isolation and permutation parity. Keep Rayon outside deterministic stepping. |

**Founder decisions confirmed (`P-01`–`P-04`, 2026-12-27):**
- **P-01** · Use clean defaults for S1 (`1H`/`4H` crypto + intraday equities, `K=10`, trailing 200-bar `close × volume`, 200-bar return vol, dollar-neutral; additive 2× gross in `U1-b`, full funded shared-collateral margin in `U2-A`).
- **P-02** · HL mid bounded by Binance hedge + profit edge (Yenwood skew); allow Binance IOC if HL halts trading with valid marks, halt/alert if marks go missing.
- **P-03** · S4 uses original trade entry price across overnight CME clearing (`TradeBasisTracker`); clean baseline entry/exit rules for S5 (`SPY/QQQ`) and S6 (`SPY` `1W` channel on `1H`) to test the platform.
- **P-04** · Prove all of `U1` + `U2` on provider-sourced historical data via offline `mm-ingest` (Binance, Hyperliquid, Databento/CSV/Parquet) before starting Component 10 live execution.

## 5. Phased delivery and qualification

- **U1-a** · Inspect authorized Binance/HL files, convert and enroll one bounded real case, inspect clocks and coverage, seal, replay and explain a decision.
- **U1-b** · F1–F7 and applicable F10 for additive S1, skewed S2, intrabar S4 mechanics and S5/S6 signals. Use fixture orders separately. Preserve workspace dev/dst, Clippy, cargo-deny, standalone bridge, locked wheel, containment and Python gates.
- **U1-c** · Qualify entitled L2/MBO/DBN, expansion flags and held-out S2/S4 fills separately. Predeclare tolerances for fill rates, queue misses, first-fill delay, cancel races, adverse 100 ms/1 s/5 s markouts, numeric failures and ambiguous attribution. Failed calibration or untouched test blocks the corresponding claim.
- **U2-A** · F8 and F10 for funded shared collateral on both product classes. **U2-B** · Independently require F9 and F10 with paired captures, actual small-spread simulated fills and recovery. Neither proof substitutes for the other.
- **Component 10** · Keep runtime, connectors, WAL/recovery and Linux isolation separately gated. Earlier authorized capture may be needed for paired evidence. Design acceptance authorizes no implementation, capture or live trading.

## 6. Review history and sign-off

| Peer | Revision reviewed | Date (UTC) | Disposition | Evidence or round |
| --- | --- | --- | --- | --- |
| Synthesis | `0.1` | 2026-12-28 | Unsigned | [Astra R1](astra-round-1.md), [Neon R1](neon-round-1.md), [Astra R2](astra-round-2.md), [Neon R2](neon-round-2.md) |
| Astra 6.3 (`xhigh`) | `0.2` | 2026-12-28 | **I accept Revision `0.2` for design.** | [Astra R3](astra-round-3.md) |
| Gemini Neon (`XHigh`) | `0.2` | 2026-12-28 | **Accepted `0.2` as written. I accept Revision `0.2` for design.** | [Neon R3](neon-round-3.md) |
| Founder (Destin) | `0.2` | 2026-12-27 | Confirmed (`D-01 A`, `D-02 A`, `D-03 A`, `D-04 B`, `P-01`–`P-04`); authorized U1/U2 build. | Chat confirmation |
