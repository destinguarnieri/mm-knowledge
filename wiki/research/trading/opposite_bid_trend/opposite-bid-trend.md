# Opposite Bid Trend

Status: superseded

Historical source. The research was transferred to the [Opposite Bid Trend journal](http://localhost:5173/research-journal?itemId=e1aa4599-dfcf-575a-ac79-357e03d99823) on December 2, 2026. Continue the study and update its findings in the journal. This note preserves the original narrative, saved-run references and caveats.

Working name: Opposite Bid Trend (formerly Candle Inventory)

Updated: 2026-12-01

## Two research questions

Static and Dynamic describe how the strategy receives its direction. Standalone execution asks how well Opposite Bid trades a supplied side. A trend overlay asks whether Opposite Bid improves on the original strategy trading the same forecast and target. A changing signal can drive either experiment.

## Static

Use a fixed side or a prescribed sequence of labeled windows to isolate execution. Hold that direction stream constant when comparing clip schedules, basis improvement, profit distributions or inventory risk. Hand-labeled reversals belong here because their timestamps are inputs to the replay. The BTC controls and their execution findings stay with this workflow.

### Standalone directional execution

#### BTC standalone — profitable from daily down to one minute

With direction fixed short and full profit exits, BTC earned a positive net return at every interval tested. **The strongest standard-cost 1m result earned 10.90% net with a 10.01 Sharpe and 2.56% max drawdown.** Its only change from the fixed-clip control was to require each subsequent short add to improve the average entry.

The intraday runs cover November 5–14, 2026 UTC, with 5 bps fees and 5 bps modeled slippage per fill. The 1H and 15m runs used Hyperliquid candles. The 5m and 1m runs used Binance USD-M. The daily example covers a separate, hindsight-selected 50-day decline. All Sharpe ratios are annualized.

| Interval and execution settings | Net return | Sharpe | Max drawdown | Winning realized fills / total | Run ID prefix |
|---|---:|---:|---:|---:|---|
| Daily · 10% adds | 4.36% | 5.41 | 0.40% | 14 / 14 | `308fe3bf` |
| 1H · 10% adds | 4.27% | 8.94 | 1.50% | 26 / 37 | `cebca99a` |
| 15m · 10% adds, size every candle | 8.09% | 10.57 | 1.92% | 53 / 176 | `64c92e64` |
| 15m · 10% adds, size daily | 8.12% | 11.20 | 1.85% | 54 / 56 | `0b1d0c3f` |
| 15m · 10% adds, size weekly | 7.73% | **11.54** | 1.65% | 53 / 53 | `15abc500` |
| 15m · 20% adds, size daily | 8.66% | 10.98 | 2.05% | 48 / 50 | `59ca2f18` |
| 5m · 10% adds | 9.29% | 11.29 | 1.95% | 81 / 83 | `7445a568` |
| 1m · 10% adds | 10.29% | 9.16 | 2.56% | 87 / 89 | `418167f1` |
| 1m · ten progressively larger adds | 10.59% | 9.60 | 2.59% | 94 / 96 | `6a450e42` |
| 1m · 10% adds only at a better average entry | **10.90%** | 10.01 | 2.56% | 102 / 104 | `cded2551` |

- **15m · Recalculating size less often paid off.** Moving from every candle to daily kept net return near 8.1%, raised Sharpe from 10.57 to 11.20 and cut partial trims from 123 to two. Weekly sizing eliminated those trims and had the highest standard-cost Sharpe shown, **11.54**, with a smaller 7.73% return.
- **5m · Inventory usually came back to flat quickly.** The strategy completed 81 cycles with a 35-minute median, versus 26 cycles and a four-hour median on 1H. On $100,000, the 5m run earned **$9,289 net** after about $4,244 each in fees and modeled slippage. The longest completed 5m cycle lasted **54 hours 40 minutes**. Those long holds are the inventory problem behind the flatline experiments below.
- **1m · Better entries earned more with less turnover.** Both increasing clips and screening fixed clips for a better average entry beat equal, unscreened clips. The entry screen gave the larger improvement. Net return rose from 10.29% to **10.90%**, turnover fell from 113.12× to 109.68× and time near cap fell **3.5 percentage points**. Max drawdown rounded to 2.56% in both runs.

**Lower-cost 5m comparison.** At 1.5 bps each for fees and slippage, ten increasing clips with zero extra profit buffer produced the highest 5m Sharpe recorded here, **15.99**, with **395 of 396** winning realized fills, 5.12% net return and 1.20% max drawdown (`391bf4c5`). Restoring the 10 bps buffer at those same costs earned **8.68% net** with a 13.32 Sharpe and 1.82% max drawdown (`a9308a35`).

#### BTC 1m — staying short earned the most, going flat had the smallest drawdown

Four hand-labeled countertrend windows gave the strategy permission to go long or sit flat. Outside the windows all three replays traded short. The figures cover the full ten-day path, including the cost of switching sides.

| Side inside the four windows | Net return | Sharpe | Max drawdown | Run ID prefix |
|---|---:|---:|---:|---|
| Stay short throughout | **10.90%** | 10.01 | 2.56% | `cded2551` |
| Go flat | 8.71% | **10.57** | **1.82%** | `098e0b3a` |
| Trade long | 6.54% | 6.59 | 2.46% | `f4e43eea` |

- **The longs made money inside all four windows, then gave it back.** Each long path rose above its starting equity at some point and ended below it after the switch back to short. Long inventory spent 85.2% of the labeled minute closes at or above 99.9% of cap. The largest box had 12 profit exits, then went 11 hours 25 minutes without another fill. [Window-by-window fills and exposure](#november-26-closeout-and-pickup)
- **Reaching the cap changed the holding-time profile.** In the matched short control, adds in completed cycles that stayed below 99.9% of cap had a median **9 minutes** from fill to flat. In cycles that reached that level, the median was **65 minutes**. In a separate one-hour comparison after 15 underwater closes at cap, holding the short won 160 of 214 windows, switching long won 46, and closing and rebuilding short won 8. Those windows came from 23 cycles. Elapsed time and inventory utilization are worth tracking together. [Cycle and timer experiments](#raw-experiment-journal)

#### Research setup

**Question.** Given permission to trade long or short, can execution repeatedly take small inventory risk, realize profit after costs, and return to flat? Direction selects the side. The execution policy owns how much inventory to build and when to release it. A flat book while the signal still points the same way can be a successful outcome.

**Starting policy.** Destin’s static reference added 10–20% of the cap per qualifying candle and distributed 100% of the inventory held at a qualifying profit opportunity. Repeated adds can build meaningful exposure. Assess the entire flat-to-flat cycle, including forced or losing exits. The constant-direction version isolates execution conditional on the chosen side. A prospective signal adds a separate question about direction quality.

**Evidence.** Evaluate net P&L after costs, Sharpe and marked drawdown alongside time exposed, inventory reached and time to flat. Inspect losing cycles as well as profitable ones. If comparing a change, hold the direction stream and market window fixed and use the standalone policy as its own control. Tracking the trend strategy’s forecast size or capturing the whole trend is outside this mandate.

#### Experiment decisions

| Idea | Decision and reason |
|---|---|
| Sizing refresh and interval | Keep daily sizing refresh as the matched 1m reference. The hourly, 15m, 5m and 1m evidence and venue changes are recorded below. |
| Lower the extra profit buffer | Park at the original 5/5 bps costs. Cutting the buffer alone reduced net return with little more time flat. Revisit in a different execution-cost regime. |
| Cut and rebuild short after an underwater timer | Closed on November 26 for the BTC 1m static-short setup. At ≥99.9% of cap, every wait tested (1–120 bars) lost on average to holding over the following hour. A market event that changes the value of staying short would be a different hypothesis. |
| Increasing accumulation clips | Retain as a candidate. The modest 1m gain and stronger dependence on costs and interval argue for keeping equal clips as a control. |
| Require an add to improve average entry | Retain as a candidate after the matched 1m improvement. Freed BTC capacity could benefit another asset if a portfolio can redeploy it. That effect has yet to be measured. |
| Marginal benefit of a clip | Observe gross forecast edge, inventory charge, costs and net. The trailing 60-bar drift proxy remains an open modeling choice. |
| Switch long during flatlines | Open. Shadow labels identified some profitable switches. Four hand-labeled UTC windows have been replayed. Each had positive marked excursions and a losing long path by the switch back. Flat beat long inside each box after the switch back. See the November 26 closeout for fills and utilization. Preserve the human labels separately from any fitted signal. |
| Skip an add when estimated net clip value is negative | Park as a v1 trading rule. On the 1m basis-improving reference, the hard veto lowered average exposure and drawdown but also lowered net return and Sharpe. Retain the signal for observation and revisit with a calibrated forecast. |
| Lower fees and slippage | Retain as a cost-sensitivity result. Revisit fill attainability with tick and order-book data. |


#### Raw experiment journal

The [Opposite Bid Trend journal](http://localhost:5173/research-journal?itemId=e1aa4599-dfcf-575a-ac79-357e03d99823) includes the flatline action labels and underwater wait sensitivity entries reproduced below.

**BTC hourly static short, 2026-11-26.** Saved run `cebca99a-480e-42ea-af91-d1316f94d2b1` used a constant −1 signal on 240 Hyperliquid hourly BTC candles from November 5 through November 14, 2026 (UTC). It added 10% of cap per qualifying candle and took full profit exits, with equity compounding, 5 bps each in fees and slippage, and a 10 bps additional profit floor. The ten-day run had an annualized Sharpe of 8.94. From the retained closing positions, 26 inventory cycles returned to flat, with a median duration of 4 hours and a longest of 40 hours. One new short remained open on the final candle. This is a verified hourly reference for Destin’s lower-timeframe comparison.

**BTC 15-minute static short.** Saved run `64c92e64-58d4-449d-8d2c-eb4cd2705178` repeated the hourly run on the same ten UTC days with 960 scored candles. The side, sizing settings, full profit exits and modeled costs matched. Net return and annualized Sharpe increased, with a deeper close-to-close drawdown. There were 53 completed inventory cycles. Median time to flat fell to 75 minutes, but the longest cycle lasted 42.5 hours and one short remained open at the end. Inventory was active at 89.9% of scored closes versus 76.3% on hourly candles.

**BTC 15-minute sizing refresh.** Destin is keeping the window and other settings fixed unless he specifies a change. With 10% adds, compare every-decision sizing `64c92e64-58d4-449d-8d2c-eb4cd2705178`, daily `0b1d0c3f-dad1-4b56-a812-8c02247ea1d1`, and weekly `15abc500-7f35-493a-bc2d-36d4177ce741`. The saved requests differ only in the sizing refresh interval. All compound from marked equity and evaluate execution every candle. The daily run kept net return near the every-decision result with lower realized volatility, a shallower close-to-close drawdown and fewer fills. Partial reductions between successive nonzero closing positions fell from 123 to two with daily refresh and to zero with weekly refresh. The separate 20%-add pair also improved Sharpe moving from every-decision `77aaaffb-f97e-473e-aeb2-9b39fcc07aaf` to daily `59ca2f18-baf0-4e74-91c4-94648edc69df`. These are matched comparisons on the same ten-day static-short window.

**BTC 5-minute static short.** Saved run `7445a568-b303-4487-9e41-decf22aa9095` scored 2,880 Binance USD-M BTCUSDT candles over the same November 5–14 UTC window as the daily-refresh 15m reference `0b1d0c3f-dad1-4b56-a812-8c02247ea1d1`. Strategy settings and modeled costs matched, including 10% adds, full profit exits and daily sizing refresh. Destin switched the 5m feed to Binance USD-M to preserve the November 5 start. On November 26 the start was outside Hyperliquid’s rolling 5,000-candle window at 5m (about 17.4 days) and still available at 15m (about 52.1 days). The comparison varies both interval and price feed. [Hyperliquid candle snapshot documentation](https://hyperliquid.gitbook.io/hyperliquid-docs/for-developers/api/info-endpoint#candle-snapshot) The 5m run retained double-digit annualized Sharpe. Its 81 completed inventory cycles had a median time to flat of 35 minutes and a longest of 54 hours 40 minutes, with a short still open at the end. This verifies a new 5m result; the original recalled 5m run remains unidentified.

**BTC 1-minute static short.** Run `418167f1-eb55-4bd6-b108-291d802eb8be` completes the interval comparison on November 5–14, 2026 UTC. It scored 14,400 Binance USD-M BTCUSDT candles. Only interval and candle count differed from the 5m Binance request. The 1m run earned more after costs with lower annualized Sharpe and deeper close-to-close drawdown. It held inventory at 98.9% of scored closes. In the November 14 21:00–23:59 UTC chart, clusters of short adds move average entry, followed by stretches of unchanged size and entry while open P&L continues to move. Distinguish the opportunity to improve entry while capacity remains from the time spent carrying the built position.

**BTC 1-minute profit floor.** Compared the 10 bps baseline `418167f1-eb55-4bd6-b108-291d802eb8be` with 5 bps `20bcbd85-e62e-4384-a090-12564bf380f7` and zero added bps `1cb22754-1180-4934-82f1-8b655e9dc71c`. Only the additional exit buffer differed in the saved requests. Lowering it produced more closing trades and higher fees, with less than one percentage point of change in time exposed. At 5 bps, pre-fee P&L edged up but additional fees outweighed the gain. At zero, pre-fee P&L also fell. Net return and Sharpe declined with each cut, with little change in drawdown. Destin observed inventory reaching cap during a flat average-entry stretch. Keep 10 bps as the working reference while investigating the buildup on this window.

**BTC 1-minute accumulation pyramid.** Destin sketched independent increasing or decreasing clip sizes for accumulation and distribution. The first replay varies accumulation alone. In the static example, optional `trade_config.accumulation_pyramid_clips=N` weights successive filled adds 1 through N, normalized by their sum. Zero preserves the fixed accumulation fraction. The cap in force sizes each clip, and flattening restarts the sequence. Run `6a450e42-c485-40c5-a140-aeee3329d7b7` used ten increasing clips, a full profit exit, and the same 10 bps extra profit floor as `418167f1-eb55-4bd6-b108-291d802eb8be`. Baseline repeat `34b0fcb1-559c-44d7-bfc3-d3904526907d` includes the inventory panels and reproduced the original metrics. The pyramid modestly increased net return and Sharpe on these ten static-short days. Close-to-close drawdown deepened slightly. A marginal-value rule would answer a separate question about whether each candidate add earns its cost and incremental inventory risk.

**Flatline action labels, November 26.** For the 1m equal-clip baseline `418167f1-eb55-4bd6-b108-291d802eb8be`, the matching panel replay `34b0fcb1-559c-44d7-bfc3-d3904526907d` identifies closes at or above 99.9% of cap. Compare shadow paths after 15 consecutive underwater closes at that utilization, with a 60-minute interval between decisions and a full hour of future prices. Long stalls can supply several windows. All paths start from the same marked short, preserve the shared candle rule, use 10%-of-cap clips, and charge 5 bps each in fees and slippage on every fill. Fix starting exposure for the hour, allow new entries from the next candle, and value the paths after paying to flatten at the common endpoint. Keeping the short won 160 of 214 windows, closing and rebuilding short won 8, and closing and building long won 46. The 214 windows came from 23 inventory cycles. Against holding, short rebuild averaged −23.24 bps and long rebuild −37.51 bps of starting exposure. Median absolute difference between the shadow hold and the saved equity change adjusted for terminal liquidation was 0.003 bps, with a 4.74 bps maximum. A one-split fit on the 25th, 50th and 75th percentiles of trailing 5/15/60-minute returns, underwater streak length and distance from basis chose hold in both groups. The winning long windows are candidate labels for prospective signals. These local action comparisons do not constitute a portfolio backtest.

**Underwater wait sensitivity and long labels.** Repeated the 60-minute flatline shadow branches at matched 99.9% cap with 1, 5, 15, 30, 60 and 120 consecutive underwater closes. Average short-reset disadvantage ranged from 22 to 26 bps across waits. Each wait selects different decision times and samples some of the same inventory cycles. On the original 15-minute cohort, long won 18/54 high trailing-volatility windows but its mean advantage there was −50 bps. An exploratory two-feature fit found 8/18 long winners across nine cycles when price was in the bottom quarter of the past hour’s range following a decline of roughly 21 bps or more in the first 45 minutes of that hour. Average advantage still measured −14 bps in this subset. A late rebound is a candidate label, with little median price separation in the first five minutes and a larger separation by minute 60. Only features observable at the decision belong in future entry rules.

**Basis-improving adds and marginal clip value.** Matched 1m equal-clip run `cded2551-c3e2-4cc6-8ce2-588fd830bbe4` compared with `418167f1-eb55-4bd6-b108-291d802eb8be` at 5 bps fee and 5 bps slippage, 10 bps extra buffer, daily sizing refresh and a full profit exit. Optional `require_basis_improvement` screens adds to an existing position at the broker’s estimated fill price. Shorts require a higher fill, longs a lower fill. Initial entries, mandatory cap trims and exits follow the existing policy. Return and Sharpe improved and time near cap fell by 3.5 percentage points. Enabling the observation alone reproduced the baseline metrics in the offline engine. In Params, `observe_marginal_clip` emits dollar edge, incremental risk charge, round-trip cost estimate and net for one full scheduled clip before the decision, including a hypothetical clip at cap. First calibration uses the trailing 60-bar price change as the next 60-bar drift proxy, sample deviation of one-bar dollar changes times sqrt(60) for horizon risk, and a full-cap penalty of half of one standard deviation of full-cap dollar P&L. Clip value is diagnostic. At November 14 around 21:34 UTC the risk and cost charges together overtook the favorable short drift estimate near cap. In the zero-extra-buffer pyramid cost tests, the fraction of closes underwater at cap dropped especially strongly on 5m; some long stalls survived on both intervals.

**Marginal-value veto and average entry versus VWAP.** Offline engine replay on the original 14,400 Binance minute candles, matching saved basis-improving run `cded2551-c3e2-4cc6-8ce2-588fd830bbe4`. The control reproduced its net return. Skipping executable additions to an open position on a negative pre-decision full-clip score reduced exposure, marked drawdown, net return and Sharpe. The forecast is trailing 60-bar price change. Initial entries, exits and cap trims followed the baseline. This was an offline comparison with no additional saved run. Separately, in reference `418167f1-eb55-4bd6-b108-291d802eb8be` and its matched cap-panel replay, at the first 99.9%-of-cap close in each of 39 cycles the median absolute gap between average entry and cycle-anchored candle VWAP was 2.7 bps. The proxy weights each minute's typical price by its volume from first entry through that close. This measures initial proximity; both prices are constructed from the same narrow interval. Persistence of the relationship and participant positioning remain open.

**Frozen probe reference and clip earnings.** Destin proposes building an average entry with a small probe, freezing the reference, then increasing exposure on a break. A second reference freezes candle-volume-weighted typical price for the same buildup at the same timestamp. Define the break prospectively and track both directions against the human labels; labels, probe orders and larger follow-on orders have different roles. The 10% probe is an illustrative allocation. In the original 1m run, using first attainment of 99.9% of cap as the lock, the November 5 00:17 UTC snapshot fixed VWAP at $80,593.49 and entry at $80,585.84. The 00:36 close crossed back below frozen VWAP, then price reclaimed it before a later decline. This example uses existing full-size fills and tests no new sizing policy.

In an offline reproduction of basis-improving run `cded2551-c3e2-4cc6-8ce2-588fd830bbe4`, compare pre-trade marginal scores for actual additions to open shorts. At the score’s one-hour horizon the nonnegative group had better average net short markout, though both means were negative; score rank correlation with markout was 0.055. At the actual exit the negative-score group earned more per unit of filled notional. The one-hour markout uses the modeled entry fill and a hypothetical market cover including fees and slippage. The actual-exit attribution excludes still-open clips and clips spanning a partial reduction. Clip observations within an inventory cycle share price paths and often an exit. Keep the existing marginal score observational.

**First four hand-labeled long intervals.** November 2026 UTC, endpoints inclusive, on the Binance USD-M BTCUSDT minute series: Nov 9 08:34–Nov 10 13:09 (1,716 candles), Nov 10 17:48–Nov 12 11:25 (2,498), Nov 13 06:25–14:51 (507), and Nov 14 06:02–12:50 (409). These are selected positive examples. Unmarked bars carry the original short direction for the replay and remain unlabeled for future signal fitting. An offline three-way engine comparison used the basis-improving fixed-clip settings from `cded2551-c3e2-4cc6-8ce2-588fd830bbe4`. The always-short control reproduced that saved result. Long permission produced a positive marked equity excursion inside every box, then finished below its pre-box equity in all four when the first subsequent short decision and its costs were included. The second box peaked $1,376 above pre-box equity and finished $724 below it. Flat permission beat long in all four and beat short locally in the first three. Over the full path, always-short had the highest return and flat-in-boxes had the best Sharpe and shallowest close-to-close drawdown. The box tool’s vertical measurements differ from candle close-to-close returns. Saved BTC 1m replays use the four supplied UTC windows in the static signal config. Flat in the windows is `18d931ed-f59a-4020-8328-e923740ffda4`. Long in the windows is `7b58ae27-ca8d-43bb-8474-daa33e08272e`. Both match the offline engine results. The two IDs above retain the original summaries. After Docker build-cache cleanup, full chart retention succeeded with the same results for flat in the windows (`098e0b3a-44c2-4be6-8ce0-71673e933434`) and long in the windows (`f4e43eea-2672-42a4-8452-e493f26183f8`). The always-short control above also retains its chart.

#### November 26 closeout and pickup

The long replay held at least 99.9% of cap at 4,372 of 5,130 labeled minute closes (85.2%). Each box ended at cap and the return to short forced the remaining long out. The largest box illustrates the giveback. It had 95 long buys, 12 profit exits and then a stretch of 685 minutes without a fill. BTC's first-to-last close rose 0.33% across that box. The 3.07% shown by the drawing measures its vertical span. The execution repeatedly bought dips and banked rebounds, rebuilt at successively higher entry prices, and carried the final inventory through the retracement.

| UTC window start | Long buys | Profit exits inside box | Minutes ≥99.9% of cap / labeled minutes | Longest fill-free stretch |
|---|---:|---:|---:|---:|
| Nov 9 08:34 | 50 | 6 | 1,512 / 1,716 | 12h 51m |
| Nov 10 17:48 | 95 | 12 | 2,203 / 2,498 | 11h 25m |
| Nov 13 06:25 | 51 | 6 | 366 / 507 | 2h 58m |
| Nov 14 06:02 | 22 | 2 | 291 / 409 | 2h 28m |

Buys exclude covering the short entering each box. Exit counts exclude the forced sale on the first bar after the interval. The labeled runs used fixed 10%-of-cap adds, basis improvement on subsequent adds, full exits, 1× leverage, daily equity sizing, no volatility target and a strict 25 bps ROE gate (10 bps extra, 10 bps fee allowance and 5 bps slippage allowance). In the static example's Trade Config, `accumulation_pyramid_clips = 0` selects fixed clips. A positive N selects increasing weights from 1 to N and resets when flat. Code commit `ccd6b92b` also exposes the default in the form for saved runs that omitted the field. The labeled long run displayed 0 and an accumulation fraction of 0.1 in the browser.

**Pickup.** Flat is a valid autonomous side. Destin distinguishes the prevailing downtrend from a local countertrend rally. On the labeled intervals, inspect elapsed time since the first fill in an open cycle and since the most recent fill alongside utilization, entry price and short-horizon price movement. Both ages are observable during the trade. Eventual time to flat is an outcome used to assess them. Test whether a stale capped position gives information about side permission or re-entry. A late or stale trade by itself has yet to establish a profitable reset. The lower-timeframe EMAC 10/200 sign is an available comparison. Frozen probe VWAP breaks remain a separate idea.

**Open execution ideas from the November 26 closeout.** These are hypotheses for the standalone policy.

- Measure the current streak of same-direction candles against the average length of prior streaks. Consider signed price velocity alongside streak length when deciding how aggressively to use the remaining capacity.
- Let entry aggression choose the accumulation pyramid shape. Front-loading spends more capacity on the first clips, while back-loading leaves larger clips for later prices. Exit aggression can follow its own schedule, including partial profit distributions that leave inventory for a continuing move.
- Consider a drawdown limit to contain bad inventory excursions. The drawdown reference, threshold and size reduction remain open.
- A change in market structure may make a long stretch without fills dangerous. Trim part of the position, even at a loss, to leave room for a later add at a better price. The earlier timer experiment tested a full close followed by rebuilding the short. This partial trim still needs its own evidence and a definition of the structural change.
- Alternatively, trim when inventory is at cap and price is near average entry. The question is why the book spent its entire capacity to obtain that basis. Distinguish fills clustered from the outset from a later return to basis after a wide excursion. The trim frees capacity immediately. Its economic value depends on subsequent prices and fills after costs.

**Chart retrieval.** The full runs above each contain 14,400 candles and 14,400 position and P&L points. Flat retained 761 fills and long retained 1,009. The Research MCP PNG helper rejects the full 57,600-row signals array at its 50,000-row validation limit before applying a smaller window. A 60-bar preview on the long run reproduced `Invalid saved-run chart data at: signals`. The UI chart is available.

**Clip horizon by cycle type.** In the matched short control, 69 completed cycles stayed below 99.9% cap. For 159 adds to positions in those cycles, median time from fill to flat was 9 minutes (middle half 6–14). In 33 completed cycles that reached cap, 303 adds had median time to flat of 65 minutes (middle half 35–443). Time to flat is a lifetime proxy for clips spanning partial reductions. Exploratory 3-, 5- and 15-minute drift and markout pairings on the never-capped cohort did not improve score ranking; the cohort is identified after the fact. Keep the frozen-VWAP breakout idea as a separate strategy hypothesis. EMAC 10/200 on lower timeframes with current execution is a candidate for the autonomous side input following label inspection.

**Lower-cost sensitivity.** On BTC 1m, the zero-extra-buffer increasing-clip pair was `5ae4004d-a3ee-4a2c-9117-996d271cf300` at 5/5 bps fee/slippage and `7b97ba11-0a39-4da5-b484-40e115ca7022` at 1.5/1.5. Equal clips at the latter settings were `393941ac-63c7-4fed-b8be-9e19a771db10`. On 5m the increasing-clip zero-buffer pair was `421e0591-3779-473d-91e5-fee1bc4680c6` and `391bf4c5-0996-40f9-822c-a05e022edf6d`, and the 10 bps extra-buffer pair was `ca5e8e8d-1326-4474-bea1-1401e1cf7ce4` and `a9308a35-96c0-4bbf-97f3-9c3aa977440e` in the same cost order. Lower assumed costs improved net return and Sharpe in all three matched pyramid pairs. Costs feed the profit eligibility threshold as well as fill P&L. Revisit attainable costs with tick and order-book simulation when available.

**Reading the static inventory panels.** New full-retention runs emit opening inventory as a percentage of the current cap, a directional reference of 100% for either active side (0% for neutral or zero cap), and the post-fill gap in percentage points. The reference describes available capacity. A full profit exit on a static short deliberately opens a −100 point gap. In a fixed-cap synthetic replay, the tenth 10% fill reached the cap. The prior 1m run predates the panels. Compare the gap around the underwater stretches to distinguish exhausted capacity from unused capacity. Whether price velocity changes the value of the next add, or a prospective side change improves the whole cycle after closing the short, remains open.

### Static short example observation — 2026-11-19

Saved run `308fe3bf-a28d-4f57-9dda-d7eae1324819` ran `opposite_bid_trend_example` on 50 BTC daily candles with a constant `params.signal = -1`. Destin deliberately selected the recent 50-day window knowing the market had been down and described the performance as outstanding. The saved run confirms a successful, profitable result after simulated costs. It used 1× leverage, equity-compounding sizing, 10% fixed-fraction additions, full profit exits, a 10 BPS additional profit buffer, and 5 BPS each for fees and slippage; volatility targeting/adjustment were disabled. Detailed metrics remain in the saved run/backtest UI.

This supports the strategy's central premise in the selected regime: **get the direction right and let execution handle the rest.** A constant correct-side signal allowed the execution rules to manage accumulation and profit-taking without further signal timing. Because the direction and window were chosen with hindsight, this is an encouraging demonstration of execution conditional on correct direction; identifying that direction prospectively remains the open signal-design problem.

## Dynamic

Use a market-derived signal to choose direction on each decision candle. For direction-only runs, the signal selects the side and Opposite Bid manages inventory. For forecast-sized overlays, compare against the original strategy on matched signal and sizing settings. Keep a dynamic baseline when borrowing a rule from Static so its effect can be measured with the changing signal.

### Stateful ADX replay pending — 2026-12-01

Opposite Bid now seeds signed ADX from the first candle window and carries its smoothing state forward per asset and interval. The ten saved ADX runs below used the earlier rolling-window calculation. Treat their returns, Sharpes, drawdowns, short/flat behavior, asset rankings and timeframe conclusions as historical until matched replays establish which carry over. The reported ETH 4H ADX example still needs a run ID. The static-side and EMAC studies use independent signals.

For pickup, replay the four ETH timeframe controls, the two 20-day BTC/ETH short references, the three 50-day weekly-sizing runs and the earlier HYPE control on their saved settings and scored dates. Compare processed signal side and neutral bars alongside net return, Sharpe and max drawdown. Keep the original run IDs beside the new ones.

### Hourly ADX — profitable on all three assets

**Historical results from rolling-window ADX.** Stateful replay is pending for all six hourly references in this section.

BTC and ETH each earned over 7% net on the same 20-day short/flat signal settings, with annualized Sharpes above 10. On the longer 50-day window, all three assets finished profitable after costs. HYPE led that group with **13.70% net return and a 3.00 Sharpe**.

| Asset and scored window | Net return | Sharpe | Max drawdown (close to close) | Winning realized fills | Run ID prefix |
|---|---:|---:|---:|---:|---|
| BTC · 20 days, ADX short/flat | 7.16% | 10.08 | 1.52% | 84.21% | `0fe377cd` |
| ETH · 20 days, ADX short/flat | 7.58% | **10.93** | 1.61% | 88.24% | `6bdcbe48` |
| HYPE · 50 days, weekly sizing | **13.70%** | 3.00 | 7.38% | 94.77% | `f0cae01c` |
| ETH · 50 days, weekly sizing | 7.00% | 2.30 | 8.86% | 95.37% | `83935537` |
| BTC · 50 days, weekly sizing | 2.85% | 1.21 | 6.25% | 94.39% | `32ad0ecf` |

- **20 days · One setup worked on both BTC and ETH.** From October 31 through November 19, 2026 UTC, ADX selected short or flat throughout. Both used ADX 100/100 with RMA smoothing, 20%-of-cap adds, a 20 bps extra profit buffer and a 40% volatility target. Both kept close-to-close drawdown below 1.7%. [Matched BTC and ETH runs](#btc-and-eth-short-references)
- **50 days · HYPE gained the most, and ETH had the deepest drawdown.** From October 1 through November 19, 2026 UTC, all three used weekly sizing, 10%-of-cap adds, full profit exits and a 10 bps extra buffer. HYPE used 14-bar ADX smoothing versus 50 bars for BTC and ETH. The earlier HYPE setup also earned **7.58% net**, with a **2.47 Sharpe** and **6.46% drawdown** (`d7cfc05b`). The weekly version earned more with a deeper drawdown. Smoothing, sizing and exit fractions changed together. [Weekly run IDs and settings](#latest-adx-references)

All rows used hourly Binance USD-M candles and modeled 5 bps each for fees and slippage. The 20-day window falls inside the 50-day window.

### ETH ADX and timeframe tuning — 2026-12-01

**Historical results from rolling-window ADX.** Production candidacy and timeframe tuning await the four matched stateful replays.

**ETH reached a 2.75 Sharpe on 1H and 2.83 on 30m with fixed-fraction execution.** The table shows two comparisons. July–November tests what happened when the hourly settings went straight onto half-hour candles. September–November tests the slower ADX settings at the same 1% clip sizes.

| Scored window · interval | ADX length / RMA smoothing | Add / distribute per qualifying bar | Net return | Sharpe | Max drawdown | Run ID prefix |
|---|---|---|---:|---:|---:|---|
| Jul–Nov 2026 · 1H | 200 / 200 | 10% / 10% | **45.55%** | **2.75** | 11.95% | `e188ed5e` |
| Jul–Nov 2026 · 30m | 200 / 200 | 10% / 10% | −18.30% | −1.08 | 31.31% | `a89929a2` |
| Sep–Nov 2026 · 30m | 400 / 400 | 1% / 1% | 5.74% | 1.08 | 10.41% | `94f56e97` |
| Sep–Nov 2026 · 30m | 500 / 500 | 1% / 1% | **17.11%** | **2.83** | **7.82%** | `ec12686a` |

At 30m, 400 bars cover the same 200 hours as 200 hourly bars. Extending the half-hour lookback and smoothing to 500 bars (250 hours) raised net return by **11.37 percentage points** and reduced drawdown by **2.59 points** in the September–November pair. The independent contribution of smaller clips is still open.

Destin observed that shorter bars favored slower trend settings in bars and smaller accumulation and distribution fractions per qualifying candle. The two fractions have different denominators: accumulation uses the position cap and distribution uses inventory held. The working interpretation is that shorter bars change both the elapsed time covered by a signal lookback and the frequency of execution decisions.

- ETH 1H run `e188ed5e-7d01-481a-b218-ae80e73eba1c` used signed ADX 200/200 with RMA and 10% adds and distributions over July through November 2026. Carrying those settings to 30m on the same dates (`a89929a2-9789-4e02-b726-25ab528918f4`) produced a negative net return.
- ETH 30m run `ec12686a-bdfc-4a43-98db-e3124c4a0c26` used 500/500 RMA with 1% adds and distributions over September through November. It improved on the same-window 400/400 run with the same fractions (`94f56e97-3080-467e-a774-412416f1747d`). The favorable 1H and 30m examples cover different dates. These runs leave open how much of the improvement came from smaller clips.
- Destin also reports a favorable ETH 4H ADX result. Its run ID is open. The fourteen December 1 ETH 4H Opposite Bid requests inspected selected `emac_10_200`.
- Destin considers the observed Sharpe around 2.7–2.8 sufficient for production candidacy. The 1H and 30m ADX references achieved that with fixed-fraction execution. Requiring basis improvement on adds and using a pyramid schedule remain independent candidates to transfer from Static.

### Trend execution overlay

#### 4H trend overlay — changing execution alone moved returns substantially

On $100,000 of starting capital, filling the forecast target on an eligible add earned an extra **$38,846 on BTC** and **$22,273 on ETH**. UNI benefited most from a different change. Keeping its 10%-of-cap adds and taking smaller profits along the way earned an extra **$40,430**. Each pair used the same 2,172 four-hour candles for its asset, the same processed EMAC 10/200 forecast and the same modeled costs.

| Asset | Execution change | Net return | Sharpe | Profit factor | Max drawdown | Additional net P&L |
|---|---|---:|---:|---:|---:|---:|
| BTC | 10%-of-cap adds → fill forecast target | 78.80% → **117.65%** | 1.69 → **1.90** | 2.01 → 2.35 | 19.38% → 22.25% | **$38,846** |
| ETH | 10%-of-cap adds → fill forecast target | 90.33% → **112.60%** | 1.87 → **1.90** | 2.36 → 2.47 | 23.49% → 27.32% | **$22,273** |
| UNI | Distribute 25% → 10% of remaining inventory | 52.57% → **93.00%** | 1.54 → **1.75** | 1.62 → 1.95 | 14.79% → 18.68% | **$40,430** |

- **BTC and ETH rewarded faster accumulation.** Both had booked most of the additional profit by the final candle. Both also saw deeper drawdowns. Direct-sized EMAC still led on return and Sharpe for both assets. On UNI, filling the target lowered return from 93.00% to 83.24% as the strategy rebuilt shorts into rebounds. [Matched runs, full IDs and fill analysis](#trend-overlay-run-notes)
- **UNI rewarded slower distribution.** Selling or covering a smaller fraction on each profit take let more inventory participate in the next price move. Turnover fell from 105.78× to 83.15× average equity. Against direct-sized EMAC, the overlay earned **82% of its return with 54% of its drawdown**. Net return was 93.00% versus 112.86%, max drawdown was 18.68% versus 34.55%, and Sharpe was **1.75 versus 1.57**.
- **UNI showed why the forecast target matters at a reversal.** With 10% adds and 25% distributions, moving from direction-only to forecast-sized inventory raised return from **10.46% to 52.57%** and Sharpe from **0.46 to 1.54**. Drawdown fell from **38.67% to 14.79%**. By the June 16 flip, earlier trims had reduced the forecast-sized short to **5.46% of cap**. It booked a **$1,751 loss on the flip**, versus **$23,476** for direction-only. [June 16 reversal and earlier trims](#forecast-sized-target-and-reversal-risk)

**UNI booked the February decline before the rebound.** Eight successive 25% profit takes reduced the short from 11,610 to 1,163 UNI by the February 6 low close. The overlay had booked **$13,474** cumulatively with **$964** still open. Direct EMAC had booked **−$10,700** and carried **$64,643** of open profit. Direct EMAC overtook the overlay in cumulative realized P&L on February 12. Removing the rebalance buffer in a matched replay still left the overlay at 3.01% of cap at the low. The eight red candles allowed short distributions and provided no eligible short adds. [February fills, target and buffer replay](#february-distribution-streak-and-flat-inventory)

#### Trend overlay run notes

**Question.** Given a successful trend strategy, does changing how it trades its forecast improve the result? Compare the original strategy with the same strategy using Opposite Bid execution. Keep the forecast, target-sizing rule, risk settings, instrument, scoring window, starting capital and modeled costs matched. Actual positions and equity can diverge as a consequence of execution.

**Evidence.** Judge incremental net return alongside realized volatility, Sharpe and maximum drawdown. When exposure changes materially, report the return surrendered or gained for that change in risk. Earlier booked profit, a smaller drawdown or a flatter position alone does not establish an improvement. Inventory versus the forecast target and open versus booked P&L help explain the difference.

**Baseline comparison.** On UNI 4H, direct-sized Example `b87f2e98-3f1f-4b45-8472-c2868c004cc5` is the benchmark; forecast-sized Opposite Bid `ba18d935-eb1a-438a-88ac-170a0f9b4f2d` is the execution variant with the gap pane. They showed similar Sharpe, with lower return, volatility and drawdown under Opposite Bid. Whether that tradeoff is preferable depends on the objective for the overlay.

**Smaller profit distributions.** UNI 4H run `b26d8502-5467-4718-9452-7a4e6675cba7` kept the forecast-sized target and 10%-of-cap adds. The only effective settings change from `ba18d935-eb1a-438a-88ac-170a0f9b4f2d` was taking 10% of remaining inventory per qualifying distribution instead of 25%. Net return and Sharpe rose and turnover fell over the same 2,172 bars. Realized volatility and close-to-close maximum drawdown increased. Against direct-sized Example, the 10% distribution overlay earned less net return with higher Sharpe and a shallower drawdown on this window.

**Fill the forecast target on accumulation — 2026-11-27.** Destin proposed keeping 10% profit distributions while filling the normal signal-sized position on each qualifying accumulation candle. The existing forecast-target mode expresses this with `accumulation_fraction = 1.0`: the requested add is constrained by the buffered forecast target and hard cap. Candle eligibility, target-contraction trims, signal exits and profit eligibility remain unchanged.

Online full-retention control `46c8d1bf-c885-42a7-a245-9eca4a438f62` exactly reproduced all reported performance metrics from `b26d8502-5467-4718-9452-7a4e6675cba7`. Matched variant `3edb20c0-911d-4ceb-a332-915ab1a6b937` changed only accumulation from 0.1 to 1.0 in the saved requests. Both scored the same 2,172 UNI 4H bars, with daily sizing refresh, the 50% volatility target, 10% rebalance buffer and 5/5 bps costs. Both were verified saved with full artifacts available. Immediate target filling lowered net return and Sharpe while increasing realized volatility, close-to-close drawdown and turnover on this window. This test does not support replacing the 10% accumulation control; cross-asset behavior remains untested.

**Where target filling lost ground — 2026-11-27.** Read-only analysis of the full retained artifacts for control `46c8d1bf-c885-42a7-a245-9eca4a438f62`, target-filling `3edb20c0-911d-4ceb-a332-915ab1a6b937`, and vanilla Example `b87f2e98-3f1f-4b45-8472-c2868c004cc5` verified identical candle histories and all 2,172 processed forecasts. Vanilla also matches signal configuration, trade configuration, scoring dates and costs. The overlay's $9,769 terminal shortfall decomposes into approximately $9,024 from different quantities carried through price changes (including the subsequent compounding path), plus $745 in additional fees and modeled slippage. Stored fill-price marks cause small candle-level valuation adjustments; including their changes reconciles each overlay equity step to within $0.0004, and the total difference to within $0.0003. Both overlays have zero terminal marking adjustment.

The largest mechanism is replenishing shorts early in rebounds while EMAC remains negative. Target filling led by $7,951 at February 6 00:00 UTC. At 04:00 it added 28,775.4 UNI at modeled fill 3.190404 and closed short 43,791.3; the control added 4,340.9 and closed short 14,519.5. By 16:00 the target-filling lead had become a $1,692 deficit. On February 11 12:00, price rose from 3.263 to 3.822 while entering shorts were 33,262.5 versus 24,127 UNI, worsening the stored equity gap by $5,159. On April 7 16:00, target filling rebuilt to short 52,814.3 versus 29,276.4 UNI; the next close rose from 3.105 to 3.284 and the gap worsened by $4,286. These are selected explanatory windows, not additive shares of the terminal loss; later gains offset some damage.

Average entry also changes subsequent profit eligibility. At February 11 16:00, the control had a short basis near 3.500 and distributed 10% on the close at 3.491; target filling had a basis near 3.373 and remained underwater, so it did not distribute. Smaller adds had preserved capacity to sell later at higher prices. Target filling helped during parts of the decline before the rebound, so this evidence supports a path-dependent replenishment/basis explanation rather than a blanket rejection of larger accumulation. Both overlay maximum drawdowns span February 6 00:00 to May 23 20:00; target filling had both a higher peak and a lower trough. No strategy changes or additional backtests were made for this diagnosis.

**Two additional assets and stop for today — 2026-11-28.** Destin requested two further full-accumulation comparisons, then stopping this branch for the day without rejecting the concept. BTC and ETH were selected before viewing results. Four online single runs were saved with full artifacts: BTC 10% control `9a0ee832-0a8a-42a0-964f-03804083c993`, BTC target-filling `be1a8bd8-38af-43e4-9373-253bc5ec12ac`, ETH 10% control `f6e98238-b0ff-48d2-adde-5adbf447969b`, ETH target-filling `179ff511-7f22-4345-8b4c-1825a624e999`. Each pair changed accumulation from 0.1 to 1.0 only, retaining 10% distributions, daily sizing refresh, the same 2,172-bar 4H window, 50% volatility target, buffer, capital and costs as UNI. Saved requests, candle histories and processed forecasts were checked for parity.

Full accumulation increased net return and Sharpe on both assets, with higher realized volatility and deeper close-to-close drawdown. Most incremental terminal profit was realized rather than still open; the full-accumulation variants had both larger best and worse worst per-candle realized outcomes and higher peak unrealized P&L. Vanilla Example still led both overlay variants on return and Sharpe on these BTC and ETH windows; its saved references are `d66aea8d-86c4-4322-8fc3-53a53d0994dc` and `3b88192c-7c2b-4acb-b443-05b82a5239db`. The UNI result therefore does not generalize to a blanket rejection of full accumulation, but these shared-window comparisons do not establish broad robustness. No further accumulation tests today.

**Profit-capture assessment.** Destin requires cumulative realized P&L, per-candle P&L and unrealized P&L to be considered together alongside headline metrics. Use the stored per-candle realized series for the existing P&L panel and distinguish it from changes in marked account equity. All 2,172 closes in each new run reconciled: summed per-candle realized P&L equals cumulative realized P&L, and initial capital plus cumulative realized plus unrealized equals equity. More booked profit alone does not establish better capture if open losses or foregone participation offset it.

**Possible v2 work, deferred.** Destin wants to identify and quantify reversal characteristics affecting both vanilla trend sizing and the overlay, potentially for adaptive behavior beyond v1 production work. More aggressive scale-out paired with full accumulation is a hypothesis, not a demonstrated requirement or selected implementation. Keep full accumulation available as a candidate; do not expand this investigation now or make it a prerequisite for v1.

### Forecast-sized overlay pickup

Use `params.signal_feature = "emac_10_200"` and `trade_config.inventory_target = "signal_to_position"` for the forecast-sized version. The prior `direction_only` mode remains the default for replaying older settings. Compare pre-decision inventory and the unbuffered forecast target in the chart, both expressed as absolute percentages of the same hard cap. Review June 16 for contraction before the reversal and February for profit-taking and re-entry.

Destin originally used internal urgency to decide when to cross the spread. Here the same intuition can pace order size. Candle streaks could help estimate how many qualifying candles remain, while the market-making model could price the value of one more unit. Both are ideas for later. For the first replay, the current fixed fractions give a reference for seeing when urgency changes inventory and how much open profit is subsequently booked or given back.

The [[research/trading/emac-cross-10-200/emac-cross-10-200#Four-hour cross-asset capture baseline|four-hour EMAC comparison]] records the direct-sized reference runs and a measured open-profit giveback on every completed asset. Use these saved histories when comparing how earlier distributions change booked profit and subsequent equity.

#### UNI fixed-fraction replay

The February chart from UNI Example run `b87f2e98-3f1f-4b45-8472-c2868c004cc5` is the direct-sizing reference. A local Opposite Bid replay used its 2,172 scored four-hour candles and 253 warmup candles, signal and risk settings, 10% of cap per add, and 25% of inventory per distribution. The local replay used one decimal place for UNI order size, inferred from the saved fills. All trend scores matched the reference.

The new chart signal `inventory_pct_of_cap` measures absolute units held entering the candle decision divided by the cap in force for that decision, times 100. Longs and shorts share the scale. A downward sizing refresh can put existing inventory above 100%. Flat reads zero. A zero cap with an open position leaves a gap. The offline check reconciled every signal observation against the previous closing position and the current cap. At 12:00 UTC on February 11 the fixed-fraction strategy entered the decision at 28.14% of cap. The full-retention run is `f825b777-5680-4073-b22f-eff1add05199`. Its saved signal has 2,172 observations. At that February candle it added to the short and closed with $5,219 in unrealized losses. Example still held $13,841 in open profit at the same close. The two policies reached that candle with different inventories and cost bases. For pickup, compare its distributions and later re-entries with the direct-sizing reference across both the giveback and the preceding trend.

#### Forecast-sized target and reversal risk

On June 16, 2026, the UNI 4H forecast weakened from −0.289 at 00:00 UTC to −0.0046 at 16:00. Direction-only run `f825b777-5680-4073-b22f-eff1add05199` still entered the 16:00 decision at 100% of cap. It flattened on the positive forecast at 20:00 and booked a $23,476 loss. Over the same 00:00–16:00 interval, direct-sized Example run `b87f2e98-3f1f-4b45-8472-c2868c004cc5` reduced its closing short from 15,379 to 2,475 UNI. Destin selected Example’s forecast-sized inventory target as the next execution reference.

Run `f0357175-df04-4e01-80ae-5ec6e964aeec` changed only the inventory target mode from the direction-only UNI baseline. The shared signal-to-position mapping supplies a signed target in units. Opposite Bid limits adds to the amount allowed by the configured rebalance rule and trims excess exposure on any candle, including at a loss. Profit-taking can reduce inventory further. Zero or opposing target flattens existing inventory before entering the other side. The hard sizing cap still applies. On June 16 at 16:00 the unbuffered target was 0.46% of cap short. The 10% buffer on base size allowed an extra 5% of cap, so the strategy entered the 20:00 flip carrying 5.46%. The flip booked a $1,751 loss after earlier trims. On this UNI window the new version improved return, Sharpe, and drawdown over direction-only. Direct-sized Example still earned the highest net return.

**Possible later target derived from utility.** Destin’s reference to preferred inventory concerns the inventory that maximizes value. For a fixed position with Gaussian price change over horizon H, exponential utility gives dollar certainty equivalent `CE(q) = q m_H − γ q² s_H² / 2`. The unconstrained optimum is `q* = m_H / (γ s_H²)`, subject to the inventory bounds and executable size increments. Calibrate `γ = 2 C_Q / R_Q²` using measured dollar risk at the cap `R_Q = Q s_H` and a chosen dollar penalty `C_Q`. The quarter-cap example reflects those inputs. The [GLFT finite-horizon solution](https://arxiv.org/html/1105.3115v5) values discrete inventory states with further execution opportunities. Its finite-state problem and the fixed-position illustration have different assumptions. A utility-derived target remains a separate research candidate.

#### February distribution streak and flat inventory

Compare forecast-sized Opposite Bid `f0357175-df04-4e01-80ae-5ec6e964aeec` with direct-sized Example `b87f2e98-3f1f-4b45-8472-c2868c004cc5`. From the February 4 16:00 UTC snapshot to the February 6 00:00 low candle, eight consecutive red candles each took 25% of remaining short inventory. The short fell from 11,610.4 to 1,162.5 UNI while the forecast target reached 100% of cap. None of those candles was eligible for a short add. The next five green candles rebuilt the position to 20,478 UNI. Destin regards the near-flat exit into this low as desirable and would have liked to be fuller before the distribution streak. Preserve that distinction when evaluating accumulation. At the low close, Opposite Bid had booked $13,474 cumulatively and held $964 of open profit. Example had booked −$10,700 cumulatively and held $64,643 of open profit. Example crossed above Opposite Bid in cumulative realized P&L on February 12 at 00:00 UTC.

Across all 2,172 forecast-sized Opposite Bid bars, all 151 gaps in the saved entry price coincided with zero closing units. Of the 128 flat closes with a nonzero forecast, 15 flattened the prior side on a sign change. Among the remaining flat closes, 72 had no qualifying opposite candle, and 41 had a qualifying candle with the target inside the buffer. Some nonqualifying candles were also inside the buffer. At 08:00 UTC on February 28 the short target was 9.66% of cap, but the candle was red. The first green candle at 12:00 opened a short with a 10.37% target and a 5% of cap buffer. Inventory on the signal pane is measured before that decision.

The forecast-target mode now emits `inventory_gap_pct_of_cap` after execution. Saved UNI run `ba18d935-eb1a-438a-88ac-170a0f9b4f2d` retains all 2,172 observations with the original 10% of base rebalance buffer. Express the actual closing position in the forecast direction, subtract the magnitude of the unbuffered capped target, and divide by the active cap. Values are percentage points: negative means under target on either side. With a flat target, residual inventory is excess. This timing aligns the gap with closing position quantity. An intentional distribution can produce a large negative gap.

Offline paired UNI replays used the saved baseline candles and settings and changed only the rebalance buffer from 10% of base size to zero. On February 4 at 16:00 UTC the baseline closed at 29.90% of cap against a 90.39% target. With the buffer removed it closed at 29.88%. Both ended the February 6 low candle at 3.01% of cap. The zero buffer reduced flat closes with a nonzero forecast from 128 to 57 across the whole run, with more fills, lower net return and Sharpe, and a deeper maximum drawdown. This comparison isolates the rebalance buffer; the profit floor and candle eligibility are identical.

### Active research — 2026-11-24

The working focus is a prospective trend signal, accumulation and distribution fractions, and position sizing. The static example remains useful for isolating execution. A blend of trend features is the likely direction. The components, weights, and neutral band are open research choices.

Use saved ADX run `d7cfc05b-32d8-44d8-93b4-08a7ac9e0723` as a reference. It scored 1,200 hourly Binance HYPEUSDT candles from 2026-10-01 to 2026-11-20 exclusive (UTC) and was profitable after simulated costs. The saved request used ADX length 50 and SMA smoothing 50, a 0.20 signal clip buffer, 10% of the cap per qualifying add, 50% of remaining inventory per profit-take, and equity-compounding sizing with a 40% Centered volatility target. Fee and slippage were 5 bps each. The saved signal repeatedly entered the neutral band, where the strategy targets flat. Future signal comparisons should measure neutral-triggered exits and turnover alongside net returns and drawdown.

The combined signal is the unit of interest. Destin reported weak results from several solo features and chose to skip the solo-feature test sequence. The selector remains available for diagnostics. Its current choices are `adx`, `emac_10_200`, `vfti`, `slope`, `rsi`, and `px`. Combo v1 and Opposite Bid Trend share the raw calculations and defaults. Destin listed `emac_10_200`, `px_ema_200`, `px_ema_10_smooth_3`, `slope_ema_200`, `multi_speed_emac`, `log_ret_blend_3_9`, `ROC`, `MACD_12_26_9`, `MACD_10_200_50`, and `DPO` as future feature candidates.

Destin chose the existing BTC daily Example forecast as the starting point for execution work. The longer-term trend blend is deferred. Earlier saved BTC daily candidates from [[engineering/bounded-ema-history]] include Example equity `0aaac038-6670-4873-b77d-d8cd131776cd` (reproduced original `481bce23-80b5-4a80-a954-438521bbcaea`) and Carver multi-speed EWMAC `fb9d9729-5f4e-4f82-9d9e-7315fc254b9a`. The first scored UTC dates were 2020-07-11 and 2020-07-14 respectively, both ending exclusive 2026-11-04.

#### Example execution baseline — 2026-11-24

Saved BTCUSDT daily Example run `51d606b5-a69e-4d76-be8b-fe7b1aa204ef` uses close EMA 10/200, signed-magnitude min-max over 252 bars, scalar 1, direct sizing, and a 100% allocation at 1× leverage. It scored 2,308 bars from 2020-07-11 through 2026-11-05 exclusive with $100,000 initial capital, equity compounding, daily sizing refresh, zero deadband, volatility targeting off, and 5 bps each for fees and slippage. The processed forecast maps directly to a signed fraction of the daily base quantity. This is the reference for comparing Opposite Bid execution.

Destin flagged a possible absolute-scale sizing issue. In nearby absolute run `e34875c9-5263-4838-be4b-063dd8dc256e`, the saved forecast exceeded the 0.5 scalar in magnitude on 1,051 of 2,308 bars. With volatility targeting off, the allocation cap can map distinct forecasts to the same maximum units. This explains saturation under that configuration. A specific erroneous fill remains unverified.

#### Volatility-targeted Example comparison

Destin reports that enabling volatility targeting resolved the absolute-scaler behavior he observed. Further sizing work is deferred. BTC daily Example run `95181dd0-3944-433d-9559-00f42d114edc` used absolute scalar 0.5, a 50% annual risk target with Centered 35/200 volatility blended 70/30, a 10% rebalance buffer, and daily sizing refresh. It used the same scored dates, capital and costs as the min-max baseline. Destin calibrated the risk target against the original Example drawdown on this history. The new run delivered higher net return and Sharpe with a shallower close-to-close drawdown than the original absolute Example. Its OHLC drawdown bound approached 59%. The min-max run above remains the recorded execution baseline.

The same Example settings also produced a profitable BTCUSDT four-hour backtest. The paired run IDs, dates, and interpretation are in [[research/trading/emac-cross-10-200/emac-cross-10-200#BTC daily and four-hour Example with volatility targeting|plain EMA 10/200 research]].

#### Direction-only execution — initial November 24 choice

Destin selected option A, reusing the sign of the daily EMA 10/200 forecast, with Opposite Bid deciding when to accumulate and distribute. The alternative would carry forward Example’s forecast-to-position sizing. For intuition, run `95181dd0-3944-433d-9559-00f42d114edc` supplies a common forecast and an execution reference. Positive forecasts preceded a stronger average next-day BTC return than negative forecasts over this window. On December 18, 2024 the forecast stayed long and the account booked profit while marked equity fell. Read time in profit among active closes, the open P&L series, and candle-to-candle equity changes together. A capture-ratio denominator and the sizing rule for a direction-only replay are still open.

The working strategy accepts `params.signal_feature = "emac_10_200"`. On the saved candle history, the processed scores matched all 2,308 BTC daily scores from Example run `95181dd0-3944-433d-9559-00f42d114edc` with its signal configuration. The December snapshot displays Example fills. The Opposite Bid feature routes the sign through the existing candle rules and fixed fractions.

Destin proposed consecutive candle duration as an input to accumulation and distribution, bounded urgency based on distance to target inventory, and a possible inventory skew from market-making quotes. The target, response to streak length, and specific quoting function remain open. One candidate is the utilization-based skew in [HFT Stack](../../../../raw/research/concepts/hft-stack.md). For a market-order strategy, its potential use is to influence trade size or eligibility. No quote-placement rule has been selected.

#### Internal urgency

![Internal urgency as current risk size moves from flat to the cap](images/internal-urgency-2026-11-24.png)

Destin’s sketch places the target risk size inside the range from flat to the cap. Below target, accumulation has higher urgency. Near target both curves are low and close together. Above target, distribution urgency rises steeply as the position approaches the cap. The drawing leaves the target level and curve parameters open. Destin confirmed Guéant, Lehalle and Fernandez-Tapia’s [inventory-risk paper](https://arxiv.org/abs/1105.3115) as a related source for valuing another unit of inventory.

#### Latest ADX references

- HYPE run `f0cae01c-2174-4c06-b0e1-5bef1b287ba5`.
- ETH run `83935537-3c52-4739-930a-ec000fb367f6`.
- BTC run `32ad0ecf-7d82-4624-b984-5426f1de9817`.

All three scored 1,200 hourly Binance candles from 2026-10-01 to 2026-11-20 exclusive (UTC). They used equity compounding with weekly sizing snapshots (`604800` seconds), disabled volatility targeting, 10% adds, full distributions, a 10 bps profit buffer, and 5 bps each for fees and slippage. ADX used length 50 and RMA smoothing of 14 for HYPE and 50 for BTC and ETH. All three were profitable after simulated costs. HYPE led on net return and Sharpe (3.00), ETH had the deepest close-to-close drawdown (8.86%), and BTC had the lowest net return. The differing HYPE ADX settings and the other changes relative to the earlier HYPE reference prevent isolating the effect of the weekly sizing refresh.

#### BTC and ETH short references

- BTC run `0fe377cd-7ed1-4ab5-ab77-0d76cb4313ba`.
- ETH run `6bdcbe48-c8e8-4b49-a44a-c9a4b234f78c`.

Both saved runs scored 480 hourly Binance candles from 2026-10-31 to 2026-11-20 exclusive (UTC) and were profitable after simulated costs. Their ADX signals were negative or zero throughout. They used ADX length 100 and RMA smoothing 100, no signal scaling, a 0.10 clip buffer, a 20 bps profit buffer, 20% accumulation, and compounding equity with a 40% Centered volatility target. Both paid 5 bps each in fees and modeled slippage. The saved requests omit the distribution fraction. Both recorded annualized Sharpes above 10 with close-to-close drawdowns around 1.5–1.6% over the same 20-day short/flat window. Read those values in the context of the shared window and regime.

## Core idea

> Get me on the right side of the trend and let execution handle the rest.

The trend signal chooses direction. Execution manages when and how much inventory to accumulate or distribute. “Opposite bid” means accumulating against the immediate candle move while staying aligned with the broader trend: buy red candles in a positive trend, and mirror this for shorts. It does not currently imply passive limit orders; the prototype uses simulated market fills.

## Main dials

- **Trend signal.** Use `params.signal_feature` to run one feature through the inventory policy. Custom ADX (`signed_strength × agreement`, then shared processing) is the default. The static example uses `params.signal` directly to isolate execution. The eventual blend, including its components and weights, remains open.
- **Execution:** entry timing, accumulation size, distribution size, and exposure control. A constant accumulation fraction (default 10% of the cap) and distribution fraction (default 100% of current inventory in the ADX variant) are starting points. The static example retains full profit exits. The aim is to make accumulation and distribution adaptive.
- **Required profit after costs:** the reward demanded before distributing inventory. The additional buffer currently defaults to 10 BPS. It will likely become adaptive to asset volatility and risk: how much reward is needed to compensate for the risk taken? The risk measure, horizon, and mapping to required BPS remain undecided.

## Starting policy and assumptions

The intended policy accumulates on candles opposite the signal, distributes on aligned candles when the profit floor is exceeded, and flattens on a zero or opposing signal even at a loss. A zero signal means zero target exposure, regardless of candle direction or profit threshold; already-flat inventory stays flat. Dojis with an aligned directional signal can take available profit; otherwise they hold. New-side accumulation follows on a later qualifying candle.

### Sizing

Choose the sizing refresh cadence relative to the decision timeframe and record it alongside results. A snapshot holds base and maximum units until the first candle-close decision in the next elapsed interval. `null` recalculates on every close. Daily candles allow one sizing refresh per day at most. A strategy that refreshes sizing more often needs a shorter decision interval, which can consume a daily trend signal.

Options:
1) Let fractions use % of Capital.
2) Use Sig-to-Position Sizing for target, then Fraction of Target.

Fractions:
1) Pyramidding fractions
2) Dynamic Fractions

*Idea*
Measure frequency of consective candle duration to estimate how number of fractions needed for adverse price.



## Implementation status

**December 1 · Trend execution settings.** Trade Config holds `inventory_target`, `bps`, `accumulation_fraction` and `distribution_fraction`. Older snapshots can still supply those four in Params. The trend strategy now shares the static example’s `accumulation_pyramid_clips` (default 0) and `require_basis_improvement` (default false). Both work with either inventory target. Pyramid weights advance on a fill that increases inventory and reset when the asset goes flat.

Packaging checkpoint — 2026-11-23: Fractional distribution is committed in mm_v04
as `da3b5e28`. Updated the stale feature assertions to validate both ADX and historical
volatility outputs; all 156 tests across the two Opposite Bid Trend test modules now
pass, with scoped Ruff passing. Strategy behavior was preserved during packaging.
The snapshot MCP is committed separately as `6943c2ce` and verified through the
refreshed connection. Earlier uncommitted/excluded-test notes below describe their
original verification dates. Nothing pushed.

On 2026-11-20, added ADX Params.distribution_fraction beside accumulation_fraction, finite and in (0, 1], default 1.0. Profit-taking targets current_size × (1 − distribution_fraction), so each qualifying candle closes that fraction of remaining inventory; 0.25 closes 25%. Zero/opposing signals still flatten fully. Final caps, precision, and minimum-notional validation remain in force, so actual fills can differ from the requested fraction. The static example is unchanged. Verification: 167 focused offline checks pass, including repeated long/short partial distributions, the profit gate, full signal exits, and invalid fraction rejection; scoped Ruff/mypy pass. Eight existing ADX feature-count cases were excluded, as they expect one output while the strategy now emits two. Uncommitted.


On 2026-11-20, Destin approved zero signal → zero target exposure. The shared execution helper now returns a signal-exit event for existing inventory on zero, applying to both variants. This supersedes the previous neutral hold/profit rule; directional dojis retain the strict profit gate. Validation: 136 execution-focused offline checks plus scoped Ruff/mypy, including losing long/short exits in both variants, remaining flat on subsequent zero signals, and synthetic engine replay. A broader test attempt had eight ADX feature-count failures during concurrent feature edits; that work was left untouched. Existing order precision/minimum-notional constraints still apply.

Both the static example and ADX execution paths were repaired on 2026-11-19. Their helper decision now always supplies the inventory target, followed by the exposure cap and target-minus-current order. Fixed-fraction additions, profit-gated full exits, zero/opposing-signal flattening, directional-doji holds/profit-taking, and cap reductions on holds are covered through actual broker fills. Signal magnitude does not scale the fixed fraction; sign selects direction. Capital/risk sizing and sizing snapshots remain available. A missing finite cap is rejected explicitly for accumulation because a fraction of an unbounded maximum is undefined.

The diagnosis compared commits cca6f11a (trade events), e10f789c (fixed BPS floor), and 44f2b666 (hold caps/neutral profit-taking). Helper logic still matches 44f2b666; only its type import moved. The broken uncommitted wiring used the full signal target except when already over cap. Removed that competing path and its unused adjustment calculation from both variants. Volatility-adjustment and rebalance settings are not applied to either variant's execution policy; defining their role remains separate work. Volatility targeting still supplies the sizing cap.

The ADX working clone now uses the same decision target → cap → delta path, with ADX calculation/processing and volatility sizing preserved. Rebalancing remains deliberately excluded. Validation: 168 focused offline checks pass, including actual ADX full/summary synthetic replay, long/short execution, caps, costs and registry discovery; scoped Ruff and mypy pass. A broader run also hit 12 pre-existing Example comparison-fixture failures using the removed MIN_ADJUSTMENT_VALUE_PCT field; those fixtures were not changed. No historical backtest or runtime restart was performed. The ADX repair is uncommitted.

Code variants (registered separately):

- Working strategy: [bid_algo/opposite_bid_trend.py](../../../../../mm_v04/backend/app/backtest/strategies/bid_algo/opposite_bid_trend.py), key `opposite_bid_trend`, class `OppositeBidTrendStrategy`.
- Example: [opposite_bid_trend_example.py](../../../../../mm_v04/backend/app/backtest/strategies/opposite_bid_trend_example.py), key `opposite_bid_trend_example`, class `OppositeBidTrendExampleStrategy`. Static `params.signal` defaults to +1 (long); negative is short and zero is neutral. It bypasses signal processing and emits `static_signal` and the three inventory diagnostics (signal version 5), plus four marginal-value series when enabled and enough history is available. ADX parameters are removed from the example; warmup depends only on enabled volatility features, otherwise zero.

Destin cloned the example into the bid-algo folder; the package is named `bid_algo` for normal Python imports. Each strategy file defines its own Params, Config, and TradeConfig classes so the variants can evolve independently. InventorySide lives in dto/trade.py; the separate opposite_bid_trend DTO file was removed. Both strategies use the candle decision helper. Registration changes preserve both implementations. Historical saved configurations and runs were not rewritten; reruns using the old `candle_inventory` key need a current strategy selection.

Related: [[research/trading/research_index|Research Home]], [[engineering/bounded-ema-history|Feature and sizing implementation notes]], [[sessions/current-checkpoint|Current checkpoint]].

Code checkpoint: `f82dfe45` (2026-11-19), committed at Destin's request; not pushed.
