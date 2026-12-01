# EMA Cross 10/200 Research

> **Strategy retirement, 2026-09-29:** `emac`, `emac_cross`, `emac_v4`, and `emac_v5` implementations/catalog entries are retired. Use `example` with explicit replacement settings for new runs; historical names/run IDs below remain provenance. See [replacement guide and verification limits — archived](../../../../archive/history-compaction-2026-11-23/retired-pages/trading/backtest-strategies-index.md#retired-ema-strategies--example-2026-09-29). The historical V4 event-study fixture contract remains supported.


Status: in progress

Related process: [[research/trading/research_process_v2|Research Process V2]]
Signal-stats event study: [[event_study_anchor_findings|Anchor + Holdout Findings]] · label definitions [[event_labels_v1|Event Labels V1]]

Current focus is the vanilla 10/200 production candidate. The [[research/trading/ema-slope/ema-slope|EMA slope study]] holds the parked window comparison, scaler definitions, candle-level findings and exit comparisons. The three-close profit-capture evidence is recorded below.

## From plain EMAC to slope-based profit capture — 2026-11-28

Destin’s interpretation is **first fit, then generalize**. BTC was used to discover both the feature and threshold. The fitted replay demonstrates that realizing profit on a favorable slope extension can improve this particular execution path. The transferable hypothesis is the exit mechanism. Its threshold, same-side lockout, asset breadth and behavior on fresh dates remain open.

1. **Establish vanilla breadth.** BTC 4H min-max Example `d66aea8d-86c4-4322-8fc3-53a53d0994dc` anchored a matched 4H screen. Thirteen assets completed and eleven finished positive. Large open gains followed by giveback motivated reviewing cumulative realized, per-candle realized and open P&L together. See [[#Four-hour cross-asset capture baseline]] for the sample, missing history and run registry.
2. **Isolate execution.** The UNI 10% accumulation/distribution overlay reproduced. Filling immediately to target improved early trend participation but enlarged rebound losses on UNI. BTC and ETH improved versus their gradual-add controls with deeper drawdowns. Retained full accumulation as a candidate and parked it. Standalone Opposite Bid is a separate track. The sizing-refresh knob and the MACD histogram cousin remain separate research choices.
3. **Test the lower timeframe.** November BTC 15m comparisons isolated transform and refresh effects. The frozen exponential/every-candle setup failed across the longer matched window, with material modeled turnover costs. Returned to the profitable 4H base. Exact settings, run IDs and dates are below.
4. **Distinguish reversal losses from spike giveback.** EMA10/200 price-cross stats, then v1 count per 100 bars, completed-gap mean and current age identified chop and losses around reductions. Price crossing an MA can precede a forecast sign flip. Destin’s three orange boxes suggested a decaying size penalty for repeated crosses and low absolute three-bar slope. The 75% cap, 12-bar half-life and bottom-quintile taper were a diagnostic sizing sketch. The four favorable spikes in February, June, August and November motivated a distinct full-exit experiment. Some open P&L had already been banked on the subsequent givebacks.
5. **Repair the measurement and compare normalizers.** The initial held-side score/custom scaler chart was superseded by raw signed `Slope(EMA200, 3)`, the repo min-max processor and signed rolling magnitude ranks. Rolling records can saturate early and flatten the spike. Signed signal stats on raw slope, PERCENT with a twice-rolling-dispersion denominator and STDDEV with its default EW dispersion changed the shape to different degrees. The later price-only BTC/ETH comparison used symmetric, asymmetric and decomposed extensions. Sparse same-side history can inflate the latter ratios. Lagged per-bar EW return volatility (span 200) gave the closest shape to raw slope among the tested transforms. The execution score is raw log slope times sqrt(201) divided by that volatility. The factor is an approximate EMA noise scale. BTC/ETH charts are diagnostics on common dates. Reproducible figures and scripts are under `mm_v04/backend/test-results/research/btc-4h-slope-scores/`.
6. **Compare exit concepts before changing execution.** In the annotated BTC moves, an armed retreat inside the symmetric extension band helped the August long relative to the first favorable 2.7 close, was close in June, and gave back equity in February and November. This comparison used baseline holdings. The dedicated strategy then reproduced vanilla close by close with the exit disabled, and executed the full first-extreme exit with an opposite-forecast reset. Control `55c6d631-99d7-4372-82d2-86d8cf3ad80e`; first fit `1249fdb1-061f-4c47-9d47-d5dcda1d56e2`. The four expected triggers flattened. November contributed materially.
7. **Test one nearby compressed threshold.** Online full-artifact BTC 4H run `0a4b4703-3f2f-49a9-b3b8-47cad50c333f` used the same configuration and same re-entry. Chose bounded cutoff 0.94 before this replay. With b = z / hypot(1,z), exact z = 2.7 maps to b = 0.9377487607. A rounded b = 0.94 maps to z = 2.7551887942745803, the value stored in the request. Checked the bounded and raw threshold comparisons on all 2,172 scored closes. All four positions closed fully. Only August moved: August 21 at 08:00 UTC instead of 04:00. The extra candle improved realized capture on this sample, with subsequent compounding affecting November proceeds. The same BTC dates and nearly identical exits make this a local sensitivity check. Freeze the rule before assessing generalization on another asset or period.
8. **Scale out between 90 and 94.** Matched online BTC 4H ladder `af12e561-42d2-4ffe-accb-3c64a679a59b` trimmed 1% of inventory held at band entry per new 0.04 score points (0.0004 on the normalized scale). The per-close alternative `32ff2282-41d5-46fb-b2c6-4fe9901e8963` trimmed 1% of that original inventory each qualifying close. Both capped inventory against rebuilding and cleared the balance at 94 or on the first armed close below 90, retaining the opposite-forecast reset. Both cleared early in February (89.44) and November (89.90), before the later favorable extremes. June and August reached the upper exit. Per-close retained more exposure through those trends and outperformed the ladder on this fitted window. Both had the same maximum close-equity drawdown as the single 94 exit. The effect of a brief retreat is inseparable from the subsequent lockout in this comparison.
9. **Isolate the retreat exit from partial trims.** Completed the three missing BTC 4H comparisons with the same upper exit at 94 and same-side lockout. No trims plus armed retreat `c9dd7ee3-d248-41ca-bf25-768fd9bbc02b` isolated the cost of clearing on a dip below 90. Ladder without retreat `3bbed37a-ff55-48dc-9504-486ff7bb2c0e` and per-close without retreat `31d88229-1f62-4bff-8877-c5d32b1d8e14` kept the unsold inventory available through the February and November dips. Both reached all four upper exits. Every pair first diverged on February 2 at 08:00 UTC. Removing the retreat improved capture with each trim schedule. Per-close retained more than the ladder, while the full 94 exit retained the most on this fitted path. The common maximum drawdown occurred January 28, before the comparisons diverged.
10. **Transfer the per-close rule to ETH 4H and widen the armed retreat.** Reused vanilla Example `3b88192c-7c2b-4acb-b443-05b82a5239db` and its original window. Saved upper-only 94 `2271be34-420d-4ac2-b0f0-dfe1fa1c72e2` and 1% of arm inventory per qualifying close with no retreat `0b4af83d-7724-4f33-ae95-f7ecb64ae02e`, retreat at 90 `d95703fe-32f9-4195-9fe2-43001cd2d046`, at 85 `b5565ade-12dd-4c9c-ba53-a50ce7b0504f`, and at 80 `761a4cb2-d49e-40a8-b8b5-ac63c83de5fe`. Held the 90 arm, 94 upper exit and opposite-forecast reset fixed. Three of four armed episodes reached 94. November peaked at 92.74 and was still unresolved at the end under no retreat. The 85 rule first diverged from no retreat on November 23 at 00:00 UTC, clearing on 84.66 after nine trims. It banked the remaining short with a modest reduction in closing equity versus holding through the final day. The 80 and no-retreat runs matched on every closing equity observation. The 90 rule exited three episodes on retreats, including two that later reached 94. ETH supplies a new execution comparison on the BTC calibration dates, with one episode distinguishing 85 from 80.

Session close: retire 90 as the retreat exit in future comparisons. Keep 90 as the arm, retain 85 as provisional, and keep vanilla production as the primary objective. On the favorable side the 85, 90 and 94 scores correspond to Z magnitudes of 1.614, 2.065 and 2.755.

**Untested combination.** Destin proposed pairing full accumulation and 10% distribution with the favorable-slope scale-out. On UNI, check whether the 90 arm preceded the damaging short replenishments on February 6, February 11 and April 7. Once armed, the remaining inventory cap would have to take precedence over full accumulation so a trim cannot be immediately refilled. A matched comparison of gradual and full accumulation, each with and without the same slope overlay, could distinguish the benefit of protecting full adds from the benefit of the exit alone. See [[research/trading/opposite_bid_trend/opposite-bid-trend#Trend execution overlay]].

## Dedicated strategy and next comparison — 2026-11-27

Destin selected a dedicated backtest strategy in `backend/app/backtest/strategies/ema/emac_10_200.py`, registered as `emac_10_200`. It copies Example's behavior and defaults with independent class and feature identities. Example is unchanged. The saved BTC reference `d66aea8d-86c4-4322-8fc3-53a53d0994dc` still supplies the explicit comparison configuration; its volatility target and rebalance settings were not promoted to class defaults. Source AST equality was checked after normalizing identities, and 14 offline registry checks passed. No new historical replay or database strategy record was created.

The selected objective is a production candidate with broader cross-asset support, favoring the lowest viable timeframe and retaining 4H as a fallback. The working sequence is a bounded expansion of the frozen 4H baseline and matched trend execution comparison, then lower-timeframe evaluation. MACD histogram remains a later signal candidate. Production readiness and numerical acceptance thresholds remain to be established; this is not authorization to deploy or start live trading.

For the execution comparison, UNI run `b26d8502-5467-4718-9452-7a4e6675cba7` uses EMAC's forecast-sized target, 10%-of-cap additions and 10%-of-remaining-inventory distributions. It reduced the distribution fraction from the prior 25% overlay. Later standalone pyramid, basis-improvement and clip-value work has not been ported into this trend overlay. See [[research/trading/opposite_bid_trend/opposite-bid-trend#Trend execution overlay]] for the comparison and [[research/trading/opposite_bid_trend/opposite-bid-trend#Standalone directional execution]] for the separate track.

### Sizing refresh and immediate accumulation — 2026-11-27

Destin identified sizing-refresh frequency as another research knob, especially on lower timeframes. For daily bars, candidate refresh intervals are daily, weekly, fortnightly and approximately monthly; shorter intervals should be considered on lower timeframes. The current setting retains base and maximum units between refreshes, then recalculates using current capital, price and targeting volatility together. It is an elapsed-seconds interval, not a calendar-month scheduler. No refresh sweep has run.

The first isolated accumulation comparison retained daily refresh. Full-retention online control `46c8d1bf-c885-42a7-a245-9eca4a438f62` reproduced the UNI 10%/10% overlay reference exactly in reported metrics. Variant `3edb20c0-911d-4ceb-a332-915ab1a6b937` filled to the buffered forecast target on qualifying accumulation candles while retaining 10% distributions. Net return and Sharpe fell, and drawdown and turnover rose. Details and fixed assumptions are in [[research/trading/opposite_bid_trend/opposite-bid-trend#Trend execution overlay]]. These executions use `opposite_bid_trend`; the new plain `emac_10_200` strategy has not yet had a saved historical replay.

### Additional accumulation comparisons — 2026-11-28

Completed the two additional assets Destin requested: BTC controls/variant `9a0ee832-0a8a-42a0-964f-03804083c993` / `be1a8bd8-38af-43e4-9373-253bc5ec12ac`, and ETH `f6e98238-b0ff-48d2-adde-5adbf447969b` / `179ff511-7f22-4345-8b4c-1825a624e999`. All four saved online with full artifacts. Target filling improved return and Sharpe on both versus 10% accumulation, with deeper drawdown; vanilla retained higher return and Sharpe on both. Stop this branch for today, retain the concept, and treat reversal characterization/adaptive scale-out as possible later v2 work rather than a v1 production dependency. Evaluate profit capture through cumulative realized, per-candle realized and unrealized P&L together. Matched assumptions and interpretation: [[research/trading/opposite_bid_trend/opposite-bid-trend#Trend execution overlay]].

## BTC 15-minute transform and sizing-refresh lead — 2026-11-28

Destin supplied Example run `dcc00ea1-5fe8-4924-b82e-81db7ed0f2c5` after shortening the selected window to fit a single run and comparing exponential versus tanh processing. It scores 2,496 Binance BTCUSDT 15m candles from November 1 to November 27, 2026 exclusive (UTC), plus 253 warmup candles. It uses close EMAC 10/200, min-max scalar 1/lookback 252, exponential transform, a 10% rebalance buffer, the same 50% Centered volatility-target settings and 5/5 bps costs, but `SIZING_REFRESH_INTERVAL_SECONDS = null`: sizing updates every candle. The earlier 4H reference refreshes daily. This is a 26-day result during a substantial BTC decline, not a matched timeframe comparison with the 362-day 4H sample.

Nearby saved comparisons isolate the choices. Daily-refresh controls are no transform `6106de65-372a-4ad1-901c-85f5678b861b`, tanh `9d160f35-9334-49f5-b315-d301424eb1d6`, and exponential `403a2002-be7f-4d18-a66e-f3334e187ac5`. Saved requests differ only in transform within this trio. Exponential daily versus the supplied exponential run differs only in refresh frequency. Tanh improved Sharpe and drawdown versus no transform with similar return. Exponential daily reduced volatility and drawdown further but surrendered return. Every-candle refresh then improved exponential return, Sharpe and drawdown on the same window. Therefore the supplied run's advantage over daily tanh cannot all be attributed to the transform.

Profit-capture inspection used all 2,496 retained P&L and position points per run. Initial capital plus cumulative realized plus unrealized reconciles to stored equity on every close, and the sum of per-candle realized P&L reconciles to cumulative realized. The supplied run ended with positive realized P&L and a small unrealized loss; most of its ending profit was booked. Full artifacts remain the source for the three series.

The implemented exponential curve is `x * exp(-x**2)`, applied after scaling/buffering and before clipping. It damps extreme magnitudes, peaking near absolute input 0.707 and output 0.429, unlike monotonic tanh saturation. This changes target exposure even with the same nominal volatility target. The 5% buffer run `d90f47a3-ba44-4d13-87a6-b8fef5ada2bf`, zero-deadband run `3bf5e830-70fa-45b0-8385-20ac072c7e9d`, and 10% deadband run `c0c9badc-2909-4366-ba37-07a3f48f5028` all use exponential/every-candle refresh. The supplied 10% buffer run had the highest return and Sharpe among those inspected; duplicate `55775af7-8ba5-436a-a67b-d8287882d5c1` has identical settings and metrics.

### Longer window and cross-stat diagnostics — 2026-11-28

With Destin's authorization, online full-retention run `e924fe01-9567-4f3e-860a-0032ce728f27` reused the supplied exponential/every-candle-refresh configuration over the original 4H date window: November 27, 2025 through November 24, 2026 exclusive UTC. It scored 34,752 candles plus 253 warmup candles, within the MCP limit. Saved status and full-artifact availability were verified. This configuration lost substantially over the longer window; the promising short-window behavior did not persist. Recorded fees and slippage were material. Adding them back to the realized execution path is not a zero-cost backtest because costs affect subsequent compounding. This result does not reject other assets, configurations or all lower timeframes.

Destin proposed stop-loss ratchets/invalidation for the EMAC family and recalled `ma_cross_stats`. Read-only diagnostics applied the existing helper to EMA10 and EMA200 using the saved closes, including warmup. Reconstructed EMAs matched saved indicators to less than 1e-9; timestamp alignment and closing equity = initial capital + cumulative realized + unrealized were checked. The helper measures price crossing a single MA and bars since that cross, not the EMA10/EMA200 spread crossing zero. No strategy rules or chart emissions were changed.

The 20 largest negative realized candles were all within zero to two bars of a price/EMA200 cross; nine were on the cross itself. Nineteen already had price on the adverse side of EMA10 on the prior bar. Only six coincided with a direct positive/negative processed-signal flip (zero transitions excluded). Among reduction/reversal candles, prior-bar price adverse to the held position versus EMA200 was associated with a much higher loss frequency than the complementary group. This is descriptive association, not a validated stop rule: reductions mechanically realize existing losses, dollar losses depend on exposure, multiple bars may belong to one reversal, and same-bar information may arrive too late to avoid the move. Prior-bar labels address timing but do not establish counterfactual benefit.

Proposed discussion only: distinguish initial thesis invalidation from protecting an established favorable excursion; use price/per-unit or volatility-normalized ratchets rather than raw open-dollar-P&L thresholds distorted by resizing; specify re-entry to prevent immediate reopening under an unchanged forecast. Before selecting a rule, compare losses avoided against recoveries cut short and additional costs. No stop implementation, threshold sweep or further backtest was authorized by the request to hear thoughts first. Evidence and per-candle prints: `mm_v04/backend/test-results/research/btc-15m-long/` (`cross_stats.csv`, `cross_summary.json`, request, result summary and provenance); saved run remains the metric source. Cross-asset replication of these diagnostics is untested.

### Chop and slope on the profitable BTC 4H base

Destin chose a profitable vanilla baseline for viewing price/MA chop. The diagnostic chart uses saved BTC Example run `d66aea8d-86c4-4322-8fc3-53a53d0994dc`. It computes `ma_cross_stats_v1` from retained closes and warmup for EMA10 and EMA200, with a trailing 100-bar count and mean of completed gaps inside that window. EMA200 slope is the one-bar percent change in the EMA expressed in basis points. The 100-bar window and slope convention were analysis choices. Partial windows after the helper's warmup are blank. The interactive plot marks adverse EMA200 crosses relative to the incoming position and includes all three P&L series. Local outputs are under `mm_v04/backend/test-results/research/btc-4h-cross-v1/`.

Twelve of the 20 largest realized losses occurred within two bars of a price/EMA200 cross. The worst candle followed eight crosses in 100 bars with mean spacing of 14 bars. A late loss 63 bars after a cross illustrates that completed-gap spacing can stay short after chop ends. Full and half exits remain proposed comparisons. This view reuses baseline fills.

### Signed EMA200 slope chart — 2026-11-28

Corrected the chart for BTC 4H baseline `d66aea8d-86c4-4322-8fc3-53a53d0994dc`. The preceding diagnostic multiplied scores by held-position direction and used a custom min-max calculation. Destin suspended interpretation of that view and its exit/haircut findings. Historical first-hit records in `marked-moves.csv` refer only to the superseded diagnostic.

The corrected chart compares raw three-close `Slope(EMA200, 3)`, the strategy's `Slope_SIGNAL` with `SignalScale.MIN_MAX` and 252-bar lookback, and the signed empirical percentile of that same slope magnitude over the same window (current close included). The two score axes are locked to [−1, +1]. Verified scored timestamps against the saved EMA200 and all 2,172 normalized values against the scalar strategy processor. HTML, preview, source and corrected candle scores are in `mm_v04/backend/test-results/research/btc-4h-slope-scores/`. No execution replay.

### BTC 4H first full exit at a favorable slope extreme — 2026-11-28

Created the authorized backtest catalog entry for `emac_10_200` (ID `f060511b-c120-4da9-b342-955e35d74ff3`). Online full-retention control `55c6d631-99d7-4372-82d2-86d8cf3ad80e` reproduced every closing equity point of BTC Example `d66aea8d-86c4-4322-8fc3-53a53d0994dc`. Online variant `1249fdb1-061f-4c47-9d47-d5dcda1d56e2` enabled only `trade_config.slope_exit_z=2.7`. It flattens at the first qualifying favorable score and suppresses that side until a strictly opposite processed forecast permits normal execution. Zero forecast does not clear the block. The forecast-flip re-entry convention is a first-test assumption. The exit defaults to disabled.

The measured score uses the three-close slow-EMA log slope and lagged unbiased per-bar EW log-return volatility (span equal to slow EMA span). Stored scores match the earlier plotted series to within 0.000026; all four expected triggers closed to zero. Return and Sharpe improved, drawdown and time exposed fell. A large November realization and full liquidation of the final position matter when comparing realized to total profit. This is the same sample that suggested the threshold. No validation on a fresh window or asset, retreat variant or production authorization.

## BTC daily and four-hour Example with volatility targeting

On 2026-11-24 Destin flagged plain EMA 10/200 for another look now that Example supports volatility targeting and buffered rebalancing. These saved BTCUSDT runs use the processed close EMA 10/200 forecast to size positions directly. Both use absolute scalar 0.5, a 50% annual volatility target (Centered 35/200, weighted 70/30), a 10% rebalance buffer, daily sizing refresh, $100,000 starting capital, and 5 bps each for fees and slippage.

- **4H** · `287994b6-1ab1-4c2b-94d6-7f007dc86bf7` scored 2,172 candles from 2025-11-27 to 2026-11-24 exclusive (UTC). It returned 155.2% net with a 1.90 Sharpe and 29.3% maximum close-to-close drawdown.
- **1D** · `95181dd0-3944-433d-9559-00f42d114edc` scored 2,308 candles from 2020-07-11 to 2026-11-05 exclusive (UTC). Sharpe was 1.01 and maximum close-to-close drawdown was 56.3%.

The same settings produced profitable backtests on both intervals. The four-hour sample spans 362 days, mostly within the daily sample. EMA and volatility spans are measured in candles, so the four-hour forecast and volatility estimate respond over shorter calendar horizons. The runs leave open how much of the performance difference came from the interval, the market window, or the sizing controls. Destin flagged the direct-sized strategy as a research lead in its own right. The direction-only execution work is tracked in [[research/trading/opposite_bid_trend/opposite-bid-trend]].

### Four-hour scaling comparison

BTCUSDT Example run `d66aea8d-86c4-4322-8fc3-53a53d0994dc` used min-max scaling with scalar 1 on the same 2,172 four-hour candles as absolute run `287994b6-1ab1-4c2b-94d6-7f007dc86bf7`. Only `SIG_SCALE` and `SIG_SCALAR` differed in the saved requests. Min-max produced a higher net return and Sharpe with a shallower close-to-close drawdown. Turnover fell while time in the money stayed near 71% in both runs.

Destin reports that min-max and affine scaling have usually performed better in his earlier work. Absolute scaling was introduced to support the Carver methodology. This pair compares min-max and absolute only.

### Four-hour cross-asset capture baseline

On 2026-11-25 the latest 15 single-run records contained 14 matching Example submissions, including the original BTC min-max baseline. All requests matched BTC apart from instrument identity. Thirteen assets completed the same 2,172 Binance USD-M four-hour candles from 2025-11-27 to 2026-11-24 exclusive (UTC). LIT lacked 413 candles across warmup and scoring. The remaining record was a separate daily BTC multi-speed EWMAC run.

Eleven of 13 completed assets finished positive after modeled costs, including ten of the twelve additions to BTC. Across the 13, the median net return was +112.9%, median annualized Sharpe 1.57, and median close-to-close maximum drawdown 34.5%. HYPE finished slightly negative and PUMP lost 4.0%. This establishes a cross-asset baseline within one shared market window.

Destin observed sizable unrealized gains followed by giveback across the charts. Matching saved position snapshots to closing equity and per-candle realized P&L confirms this on every completed asset. Using open P&L of at least 10% of same-close account equity as a descriptive threshold, every asset spent 184–516 scored closes above or at that level (median 312). Across assets, the peak share ranged from 24.8% to 45.3%. For each asset there was also a pair of consecutive closes with unchanged position size, zero realized P&L on the second candle, and at least 4.7% of prior closing equity given back from positive open P&L. On UNI, the 2026-02-11 12:00 UTC snapshot shows open profit falling from $34,275 to $13,841 in one such candle. These observations identify opportunities to study earlier distributions. The net value of acting earlier depends on subsequent trend participation and costs.

Saved run IDs, newest first:

- UNI `b87f2e98-3f1f-4b45-8472-c2868c004cc5`, ZRO `73870906-2663-4022-96ec-0f208d5f03a3`, LIT `16c1fee7-a322-4adf-82b0-bd356842297d`, XMR `c261de56-e05a-4616-a643-d18bcac68378`.
- VVV `24b625f0-d95f-4f4e-9205-907cb42c34f4`, PUMP `a3d06172-1824-488d-94a6-44986b9691b8`, MON `00143cfa-8a54-4134-bea7-190ead53c60d`, XRP `92e65496-0870-4285-8aff-06eaa1080e67`.
- NEAR `7e18ee8b-0976-441b-9687-1753461bacad`, SOL `cdc4bb25-7bc1-4e8e-9101-fc8849bbb064`, ZEC `bcbd9a55-8ccb-489e-9e24-454599cfdbd7`, HYPE `1a23fe9b-3a60-4664-a81a-0b12fe5ce9e4`.
- ETH `3b88192c-7c2b-4acb-b443-05b82a5239db`, BTC `d66aea8d-86c4-4322-8fc3-53a53d0994dc`.

<!-- ================= LIVING HEAD — rewrite in place each session ================= -->

## TL;DR & What's Working

Testing whether the near-parameter-free EMA 10/200 family carries tradable edge, and how to monetize it. **Directional and traversal evidence remains promising. The frozen 100-name liquid-universe 1D slice executed for repaired flip-only `emac_cross`, direct continuous `emac` V1, fixed-`±0.01` transition-only V4, and fixed-`±0.01` continuous V5, but its fixed-floor windows are now classified as regime-confounded diagnostics rather than admissible lifespan/population evidence. The four mappings remain paired within each executed asset-window; breadth, winner identity, correlations, medians, and generalization claims are quarantined pending planner redesign and rerun.**

**What's working — live threads worth capturing:**

- **Direction is promising where tested.** Positions sit in profit for `77.84%`–`88.21%` of active bars across BTC intervals (and ~`84–88%` median across the multi-asset 4h batches), despite only `10–28%` realized win rates. That gap is a *capture/exit* problem, not a direction problem. The boundary matters: basic `emac_cross` has multi-asset coverage at 4h and selected lower intervals, but its 1D result is BTC-only. Cites: BTC scan `ce0bc93e` (1d) → `987817d2` (1m); 20-asset 4h batch `3c0f2043`.
- **A real 4h leader cluster.** SUI, ETH, ARB, DOGE cleared Sharpe `1.0` in the 20-asset 4h batch (`3c0f2043`); roughly 30–40 assets show usable 4h/1h stats. ETH is the strongest risk-balanced name.
- **Escalation ladder — most monetizable structure found so far, and it generalizes.** In the signal-stats event study, mean→±2σ band-to-band traversal is positive with payoff *and* hit rate rising up the ladder: mean→2σ hit `94%` (anchor) / `96%` (holdout), with conditional touch rates stable across two disjoint 50k-bar windows (P(1σ|mean) ≈ 0.69–0.71, P(2σ|1σ) ≈ 0.62–0.63). **Net positive at realistic maker costs (~1–2 bps/side)** — the ~20 bps figure that earlier read as a kill is a max-taker *ceiling*, not a floor. Cites: anchor `8077b0dd`, holdout `9c96c57f`; full numbers in [[event_study_anchor_findings]].
- **Cross-asset generalization on 5m confirmed (leg 1, 2026-07-23).** The ladder is not BTC-specific: across a 20-asset cross-section of the ≥$250k Hyperliquid universe (majors + high-vol alts), P(1σ|mean) sits at `0.63–0.71` on every asset vs an unconditional mean-touch base rate of only ~`0.45–0.54`, P(2σ|1σ) is always `0.53–0.70`, and mean→2σ traversal is positive on all 20 at a mid-90s% hit rate (`91–98%`). Higher-vol alts show *larger* per-rung bps (better edge-to-fixed-cost ratio). The naive mean-cycle (S1-in/S4-out) stays negative-median everywhere — the band-to-band *traversal*, not the naive cycle, is the capture target. Artifacts + run pointers in the Write Log entry below; leg 2 sweeps the timeframe axis.
- **Cross-timeframe invariance confirmed on BTC (leg 2, 2026-07-23).** Same config swept over `1m/5m/15m/30m/1h/4h/1d`: the *conditional structure is timeframe-invariant* — P(1σ|mean) stays `0.65–0.71` and P(2σ|1σ) `0.58–0.66` across `1m`→`4h`, mean→2σ hit `93–100%` — while the *payoff scales monotonically with timeframe*: median mean→2σ traversal `+17 → +56 → +75 → +115 → +224 → +404 bps` from `1m` to `4h`. So the edge-to-cost ratio improves up the timeframe ladder: `1m` (+17 bps) is thin vs maker round-trip (~2–4 bps) but net positive; `≥15m` is comfortable. The naive mean-cycle stays negative through `4h`. `1d` is unreliable (14 legs, 2 mean→2σ obs). Side note: the flip-only *control* Sharpe also climbs with TF and turns positive at `4h` (+0.96) — same "bigger moves vs fixed cost" mechanism.
- **Timeframe-invariance confirmed off-BTC (leg 2 tail, 2026-07-24).** Ran the `1m` and `1h` extremes on ETH/SOL/DOGE/AVAX. Both BTC signatures replicate on every asset: at `1m`, P(1σ|mean) `0.63–0.69`, P(2σ|1σ) `0.59–0.62`, mean→2σ hit `91–96%`, median payoff `+17–30 bps`; at `1h`, P(1σ|mean) `0.67–0.69`, mean→2σ hit `91–96%`, median payoff `+224–556 bps` (higher-vol AVAX/SOL largest), mean-cycle negative on all. So the ladder is a joint asset×timeframe invariant, not a BTC or 5m artifact. Pointers in the Write Log entry below (`panel_tf_extremes_escalation.csv`).
- **The 1D version ladder is matched but window-confounded.** Every strategy completed the same 96 planned Binance USD-M asset-window cells, so same-asset/same-window execution and mapping differences remain diagnostic evidence. The planner assigned each asset to the largest fixed floor it cleared and set `start_ms = common_end_ms - floor × interval_ms`, silently discarding up to the gap below the next floor. At 1D the 2,500-bar window begins 2019-10-03 while the 2,000-bar window begins 2021-02-14, omitting a market-defining regime from assets that had more than 2,000 but fewer than 2,500 contiguous bars. Do not use the prior breadth/median read as lifespan or population evidence.
- **Overlap/correlation and threshold sensitivity are paused behind planner design.** The similar positive counts may reflect shared trendability, mapping-specific winners, or arbitrary regime truncation. Calculating winner overlap/correlation on these windows would precisely analyze the avoidable planner artifact. The preregistered `±0.05`/`±0.10` runs are also paused.

**Best next step:** pause EMAC expansion and resolve [MON-214](https://linear.app/money-machine/issue/MON-214/redesign-binance-batch-planning-to-preserve-auditable-crypto-history), which owns the planner's research estimand and history-retention contract. The current implementation discovers trailing contiguous availability backward from a fixed common end, then replaces each asset's available start with a synthetic floor start. Decide how much available calendar history a shared batch may discard, require that loss to be visible per asset, then re-plan before any rerun. Do not calculate overlap/correlation or run `±0.05`/`±0.10` on the current fixed-floor windows.

## Current Read (provisional — not a verdict)

Living per-question status. A row only becomes a recorded **Decision** at a promotion gate (Research Process V1 §12) or an explicit kill; until then it stays provisional.

| Question | Current read | Confidence | Key evidence | What would change it |
|---|---|---|---|---|
| (B) Does 10/200 put you on the right side? | Leaning strongly yes | Med–High | `77.8–88.2%` time-in-money across intervals and multi-asset batches | fails on a fresh untouched holdout or a different venue |
| (A) Can dead-simple flip-only make money as-is? | Leaning no (flip-only) | Med | flip-only net-negative after costs at ≤1h; severe drawdown at 1d/4h | a real selection rule clears net after realistic costs |
| (C) Can a capture mechanism monetize the 80%? | Open — top priority | Low (early) | escalation ladder net-positive at maker cost; V4/V5 built | a mean-cycle / continuous variant beats the control out-of-sample |
| (D) Is the EMAC version ladder comparison-ready? | No; 1D execution is paired but window-confounded | High | Four variants completed the same 96 cells, but fixed floors discarded materially different market regimes | planner retention contract, audited re-plan, then rerun affected cells |

Reframing note: this doc previously carried a hard "Verdict" table calling (B) *Supported* and (A) *Kinda/maybe*. The substance is unchanged — (B) strong, (A) weak as flip-only — but it is now tracked as a provisional read, because no promotion/kill gate has been run and the capture question (C) is still open.

## Coverage Audit

| Variant | Evidence actually available | Material gap | Linear |
|---|---|---|---|
| Basic flip-only `emac_cross` | Causal repair verified on persisted ETH fixture; fixed-floor 1D control executed 96/96 planned cells | Fixed-floor windows are not admissible lifespan/population evidence; planner redesign and rerun required | [MON-210](https://linear.app/money-machine/issue/MON-210/complete-the-multi-asset-1d-emac-cross-control) — window-confounded diagnostic runs |
| Unthresholded continuous `emac` V1 | Direct-position V1 executed on the same 96 fixed-floor cells | 1D rerun after planner decision; `5m`/`1h`/`4h` remain | [MON-211](https://linear.app/money-machine/issue/MON-211/establish-the-unthresholded-continuous-emac-v1-baseline) — window-confounded 1D diagnostics |
| Transition-only thresholded `emac_v4` | Fixed `±0.01` executed on the same 96 fixed-floor cells | Planner redesign/rerun before overlap, threshold sensitivity, or remaining timeframes | [MON-165](https://linear.app/money-machine/issue/MON-165/compare-thresholded-continuous-emac-v5-with-continuous-v1-and-v4) — window-confounded 1D diagnostics |
| Thresholded continuous `emac_v5` | Fixed `±0.01` executed on the same 96 fixed-floor cells | Same boundary as V4; full MON-211 dependency remains | [MON-165](https://linear.app/money-machine/issue/MON-165/compare-thresholded-continuous-emac-v5-with-continuous-v1-and-v4) — window-confounded 1D diagnostics |

## Open Threads / Next Experiments

Ranked by expected information value:

1. **Redesign the batch planner's research contract in [MON-214](https://linear.app/money-machine/issue/MON-214/redesign-binance-batch-planning-to-preserve-auditable-crypto-history).** The current start is synthetic: availability counts contiguous bars backward from `common_end_ms`, fixed floors assign the largest floor cleared, and each plan computes `start_ms = common_end_ms - n_bars × interval_ms`. Define a maximum permitted loss of available calendar history, expose available-versus-executed start/loss per asset, and accept more/smaller batches when required by crypto's episodic regimes.
2. **Audit a plan before rerunning.** Produce plan-only output under the accepted retention contract. Verify the actual common end, each asset's trailing contiguous availability, executed start, discarded days/bars, and explicit exclusions. Stop if a batch boundary removes a materially distinct regime.
3. **Rerun the affected 1D ladder before attribution.** Only after clean windows exist should winner overlap/correlation and the `±0.05`/`±0.10` threshold prediction be tested.
4. **Complete the version ladder beyond 1D only under the accepted planner.** MON-211 still requires direct V1 at `5m`/`1h`/`4h`; MON-165 remains dependency-blocked for its full verdict.
4. **Capture the 80%.** Independently spec a bounded mean-cycle variant (S1 entry / S4 mean-retreat exit, optionally escalation-aware) and evaluate against the flip-only control on both event-study fixtures. The hinge is cutting the non-escalating branch cheaply. See [[event_study_anchor_findings]] bottom line.
4. **Dynamic vs static thresholds.** Thresholds derived causally from the signal's own rolling mean/σ (no lookahead) versus static controls, on the same fixtures.
5. **Selection rule, done right.** If an asset/universe filter is reopened, pre-register the rule and consume a genuinely untouched window exactly once. Standing post-hoc leads (candidates only): lower prior cross count; high 4-bar variance ratio + high 1-bar return autocorrelation.
6. **Rolling-lens breakout episode** (Destin, 2026-07-22): enter on rolling ±2σ breach, exit on close back inside; needs a rolling-lens episode builder plus economics on both fixtures.
7. **Compression/expansion market-state label** — pending Destin's corrected phrasing before re-running the chop split.

Deferred: timeframes outside the frozen `5m`/`1h`/`4h`/`1d` comparison and any parameter sweep. Within those cells, full eligible-universe coverage is required; a handpicked representative panel is not sufficient.

<!-- ================= STABLE ================= -->

## Strategy & Data Facts

- Strategy ladder: `emac_cross` is the basic flip-only EMA 10/200 control; `emac` V1 (strategy `be3545d2`) is the unthresholded continuous signal-to-position control; `emac_v4` is transition-only threshold gating; `emac_v5` adds continuous magnitude inside the V4 threshold regime.
- Data depth: Hyperliquid serves only ~5,000 candles per timeframe; Binance USD-M provides full history via `candle_source: binance_usdm` (explicit `start_ms`/`end_ms`, 50,000-candle single-run cap, non-US egress). See [[vendors/binance-market-data-access|Binance Market Data Access]].
- Positioning family so far: flip-only, `sig_to_position` (amplitude → target) and its inverse, continuous V5, and a proposed quantile-regression mapping (Q90/Q50/Q10 with proximity-to-quantile sizing weighted by r²). Build philosophy: start simplest, add complexity progressively. All-in/all-out is the intentional control condition, not the destination.
- Methodology: asset selection is an explicit optimization axis for trend strategies (assets differ in serial correlation / trending behavior).
- Timeframe priority (Destin, 2026-07-20): prefer `1m`/`5m`; the higher the timeframe the less weight. Fast-interval flip-only rejections are verdicts on that monetization rule, not on the intervals.
- Started: 2026-07-11 00:18 EDT. Initial asset: BTC; liquid-universe screen used a point-in-time `$250,000` rolling 24-hour Hyperliquid notional-volume floor.

## Diagnosis — why flip-only leaks the edge

`pct_time_in_money` is the fraction of active bar snapshots whose position ROE is positive; it is not a direct signal-classification accuracy measure. Even so, `77.84%`–`88.21%` time-in-money alongside only `10.22%`–`28.07%` realized win rates is the core signal: positions are profitable during most active bars, but the hold-until-opposite-cross exit gives the favorable excursion back before realization.

Two failure textures, separated by worst position ROE vs portfolio drawdown:

- `1d`/`4h` allow large adverse in-position excursions (worst ROE `-17.93` / `-32.85` pts) alongside severe portfolio drawdowns.
- `1h`→`1m` keep worst individual adverse ROE small (`-4.18` to `-0.94` pts) yet still accumulate `-25.85%` to `-36.94%` portfolio drawdowns through repeated losses and costs.

Implication: the fix is profit retention + churn reduction (better exit / scale-out) and asset selection — not widening the EMA parameter search. Destin's selected-cohort Hyperliquid `1h`/`30m` runs also show interval rejection must be asset- and venue-specific, not inferred from BTC alone.

## Fixed Baseline Assumptions

- Candle source: Binance USD-M perpetual `BTCUSDT`.
- Initial capital: `$10,000`.
- Position sizing: compounding.
- Maximum position: `100%` of equity at `1x` leverage.
- Fee rate: `0.0005` (`5 bps`).
- Slippage input: `5.0` (`5 bps`; this field is expressed directly in basis points).
- Initial state: flat until the first observed cross; subsequent crosses flip between maximum long and maximum short.
- Funding is absent from OHLCV results and remains an explicit limitation.
- Timeframes may require different calendar windows because the explicit-request cap is 100,000 candles. Cross-timeframe results are therefore intuition-building, not a controlled ranking unless their windows overlap.

<!-- ================= APPEND-ONLY TAIL — do not edit past entries ================= -->

## Run Registry (pointers, not tables)

Identity + interpretation index. Metrics live in Destin's backtest UI and in persisted saved runs — re-fetch via Research MCP `get_saved_run` / `get_saved_batch_run` rather than pasting tables here. Cumulative reviewable asset-window evaluations: `86` successful.

**BTC timeframe scan (Binance USD-M):**

- `ce0bc93e-01c6-41cb-8a2b-3b08a5ef26a1` — BTC `1d` — positive absolute return, weak Sharpe, severe drawdown; continue-scan quality, not a candidate.
- `78ee3fe1-ee12-40d7-b68c-e962344d8652` — BTC `4h` — strongest BTC interval by Sharpe/profit factor, but extreme drawdown; the reasonable interval for a first cross-asset screen.
- `2c8223d5-4c4a-445e-82ac-cbd957379c14` — BTC `1h` — ~flat gross edge → negative after costs. Flip-only monetization rejected on this interval, not the directional signal.
- `756fade0-fc72-4397-96be-8790607f9080` — BTC `30m` — negative before and after fees despite high time-in-money.
- `e40c891e-8302-4317-b588-5a00a9a5a169` — BTC `5m` — structurally poor over the short recent sample.
- `987817d2-0c0f-406d-aa92-09b0da5fae38` — BTC `1m` — rapid churn overwhelms the rule over a one-week sample.
- A 57,192-bar BTC `1h` attempt completed computation but failed autosave.

**Cross-asset 4h batches:**

- `3c0f2043-aeac-44da-945f-523965b33c97` — 20-asset 4h — 19/20; SUI/ETH/ARB/DOGE cleared Sharpe `1.0`; coherent leader cluster with ETH best-balanced; monetization gap generalized. MATIC failed cleanly on missing post-delisting history.
- `8c3d5e49-5026-4146-a7be-d7fe1a6a1f7f` — 30-asset liquid 4h — broader breadth weakened the median; ZEC high headline Sharpe but fails risk/cost.
- `c98d9c89-971c-440a-9647-44929937e3bf` — 32-asset liquid 4h — 11/32 full history; no clean new leader (HBAR/IOTA fail risk).
- `28a4f773-c94c-48c1-892f-de1ff8ce6ab0` — MEGA 4h history check — insufficient candles; joins the new-listing cohort.
- `a32d01a7-096b-4ba8-b17f-b3c35baad2c3` — 29-asset 2,500-candle 4h cohort — weak aggregate; POL and PAXG materially better than cohort median.
- `687ef1b4-2043-4fc3-8742-5330d2ec415a` — 9-asset 1,000-candle 4h cohort — HYPE/MET/MON positive but only 4–8 trades → watchlist observations, not ranking-quality.

**Selected-cohort Hyperliquid (Destin's 4h leaders on lower timeframes):**

- `351ecce1-bb07-4b15-82e6-a1a9dccf1fac` — `1h` — materially stronger than the BTC-alone 1h rejection implied; falsifies "lower intervals are dead." Selected-set / different-venue caveat.
- `a8e58e9a-7ed8-4062-9008-0588d6b60475` — `30m` — remains live for this set; do not close from BTC alone.
- `1059fdc6-ad67-411e-94b3-9bedd21de364` — `5m` — cohort mostly collapses; weak/failed for the current flip-only rule.

**Direct-position `emac` + universe-filter holdouts (2026-07-23):**

- eval `aa84b35a-1ca6-4776-be07-dfeec643297a` (`emac_cross` 30m) vs qualification `61a85dcb`/`acdeb9f8`/`07d5b326` (+corrected `9ee37d7d`, `fafee3b7`): prior-winner persistence weak (3/9 repeated); reject a deployment universe filter from this evidence. Winner label = positive net return and Sharpe > `1.0`.
- eval `eac34bc8-49f6-4a19-b64b-960c08be6862` (direct `emac`, strategy `be3545d2-e597-41c7-a508-9f7be7b8d46d`) vs qualification `ba6c9314`/`c6251adf`/`44126629`: prior-strategy performance anti-predictive; freeze high 4-bar variance ratio + high 1-bar autocorrelation as a post-hoc candidate only, requiring a genuinely untouched window before any use. One cross-venue temporal split, not multi-fold walk-forward.

**Signal-stats event study:**

- anchor `8077b0dd-e440-48d7-8e64-a4ef81d1074e` (BTC Binance USD-M 5m, 49,800 scored bars, ~Jan 28 → Jul 19 2026) + Hyperliquid screenshot companion `d82eda65-aaf0-4a76-b536-12921c6682bb`; holdout `9c96c57f-733d-4b0b-a063-9a8824349d80` (disjoint ~Aug 7 2025 → Jan 27 2026). Findings and label definitions: [[event_study_anchor_findings]], [[event_labels_v1]].

**Continuous/version-control development:** older direct `emac` V1 runs in the universe-filter section are not the clean baseline. V4's older saved sequence (`a1688414` discarded config mismatch; `6108178a`, `eea81901`, `b12d3a50`, `bad11f56`, `f2299e5b`, `e43db176`, `43036e20`, `e58f3c5d`) primarily establishes transition correctness on sparse BTC fixtures.

**Frozen 1D version ladder (2026-08-10) — WINDOW-CONFOUNDED DIAGNOSTIC RUNS, NOT LIFESPAN/POPULATION EVIDENCE:** frozen 100-name `>$250k` Hyperliquid-volume snapshot; Binance USD-M; common end `2026-08-07T00:00:00Z`; EMA 10/200; `$10,000`; 100% equity at 1x; compounding; 5 bps fee/side + 5 bps slippage/side; no funding; summary retention; fixed floors `2500/2000/1500/1200/1000/800/600/500/300/201`. Each variant executed 96/96 planned cells across 11 batches. Explicit exclusions: SKR and MEGA below 201 bars; MNT and kNEIRO unsupported. Preserve these IDs for audit, implementation verification, and same-asset/same-window diagnostics only. Do not cite their breadth, winner membership, correlation, medians, or generalization as evidence. Standard metrics remain in the saved runs/UI.

- causal ETH full-retention acceptance: `8f7051b2-1987-4072-812d-0b849fcf894e`
- repaired `emac_cross`: `e56367fb-d8de-443f-99ce-116621b28460`, `b2840ef4-5274-4948-92e1-c9c2b5c3f6f5`, `8d09702d-1cbd-44c4-93e2-415d75ba8803`, `1bad79f1-1545-48a2-a569-0f5d0a1ff664`, `be0041c4-f64a-4bf4-99ab-9ef75e125453`, `e7e51536-1ab0-40e9-9276-93ae9acef3e7`, `bbe1f2ec-e2c5-47f9-b16c-84b901c63bd6`, `6bc6c218-6d17-4691-b8c2-448c976cb8c1`, `66ff2ce3-8077-41e4-a8ab-ee562fbc12ab`, `eb049363-7f14-4ec9-adfc-2690200e602b`, `2bfa45a4-274f-4604-a918-71a423484490`
- direct continuous `emac` V1: `5ab11145-e7a6-4c21-bedd-97132c42941c`, `33b4248f-676a-42c8-950e-c8c8adae3d82`, `b97666f7-fee1-467f-8647-d7327345fecd`, `418570a7-38e0-4689-b97b-6621c7f2c53a`, `bb31afeb-fb3b-4d5b-a72a-f687be9368c7`, `64395b79-3b09-4e54-a08a-37cf1b9001cc`, `22e5dcbe-f5f2-46c5-96fb-1cd77245829d`, `d1b5dd56-42d3-492b-845d-cc847b75e9e2`, `b392bcc1-a62d-42bc-bcc2-ea23f93e352a`, `33c6790e-e7b8-418f-b63a-b547c6494521`, `afc3d014-7079-42e0-a128-4113cef8b7b1`
- fixed-`±0.01` transition-only V4: `c629001b-9438-4070-88d4-7db0e016662f`, `4e7d05bf-8b88-4048-9f6c-80dc89636379`, `2113d85f-cc62-4a7f-8350-fafe98f7bcb8`, `c2ceb9ad-1622-4a09-8c72-a807d537b985`, `74dffb39-61cf-4f40-8155-1c7c3fcf8421`, `32e7ad01-de40-463d-8b8f-2cace0b5059e`, `dd7aed7a-dcf2-4292-9c56-0ab16b7ab955`, `dbd799e5-ac2a-4e87-bce9-fd3ec3bf1154`, `b850252f-064d-43b2-bcdd-ccc9122b7ea9`, `52c971c3-79c8-4b5b-8ea0-92df6020fa3c`, `a7e57026-447b-43be-9837-80c2634d4db1`
- fixed-`±0.01` continuous V5: `627260af-b2ac-4b34-92e0-0c5079368be1`, `50fc12ea-b11c-4e30-b482-8b723b20f58b`, `2900e56b-55a3-4bd2-8118-31d226b4041f`, `4ad31719-b716-4fee-8bbc-46a59c26386a`, `bdfc0698-91f1-45ca-927f-9b2d36927809`, `fd1e2e83-2716-4975-922d-d2f4e4c90515`, `0bfa93da-c6c5-404a-9563-c7d06c7e20b4`, `cbc5572d-2588-499d-9a39-dc583e83ba00`, `7ead3532-af4d-4c1e-b8f5-8e160b1efe19`, `7241a523-251e-4a22-b54e-d84fd03af0f5`, `e6f78bba-4161-4ce2-9bc2-34c01fcd4791`

## Preliminary Risk-Filtered Top 10 (screen, not a promotion gate)

Selection requires positive net return, profit factor above one, maximum drawdown better than `-70%`, and worst position ROE better than `-25` percentage points, then ranks by Sharpe:

1. SUI
2. ETH
3. ARB
4. DOGE
5. kBONK
6. kPEPE
7. XLM
8. WLD
9. BTC
10. SEI

ZEC, HBAR, and IOTA rank highly on headline Sharpe but fail the stated risk filter.

## Write Log

### 2026-07-11 00:18 EDT

Opened the BTC 10/200 baseline timeframe scan. The first run is BTC `1d`; each result will be interpreted before advancing to the next interval.

### 2026-07-11 00:20 EDT

Completed BTC `1d` run `ce0bc93e-01c6-41cb-8a2b-3b08a5ef26a1`. The run loaded all 2,383 requested Binance candles and scored 2,183 after warmup. Net return was positive, but `0.471` Sharpe and `-45.77%` maximum drawdown indicate poor risk-adjusted quality. Continue to `4h` to learn whether the faster interval improves responsiveness without allowing turnover and costs to dominate.

### 2026-07-11 00:40 EDT

Completed the remaining BTC timeframe scan. The six-year `4h` run materially outperformed `1d` on Sharpe (`0.935` versus `0.471`) but suffered `-68.25%` maximum drawdown. A 57,192-bar `1h` attempt exposed an autosave timeout after generating roughly 250,000 artifacts, so the reviewable `1h`, `30m`, `5m`, and `1m` runs were limited to 10,000 requested bars each. All four were net-negative; deterioration accelerated as interval length shortened. Next question: does the fixed 10/200 configuration show a coherent `4h` edge across other assets, or was BTC performance asset-specific?

### 2026-07-11 01:08 EDT

Revised the interpretation to include time in money and worst position ROE. Every interval spent at least `77.84%` of active bars with positive position ROE, despite low realized win rates. The combination points to profit giveback and poor exit monetization rather than a clean rejection of directional information. Worst position ROE is now tracked alongside portfolio maximum drawdown for every run.

### 2026-07-11 01:48 EDT

The existing shared-config Research MCP batch path now supports Binance USD-M with per-asset symbol derivation and partial failure isolation. The request bound is 32 assets while execution concurrency remains eight. This removes the tooling blocker for the planned `4h` cross-asset screen; no new strategy result was produced in this implementation step.

### 2026-07-11 02:04 EDT

Completed 20-asset Binance USD-M `4h` batch `3c0f2043-aeac-44da-945f-523965b33c97`. Nineteen assets completed across a common 5,000-candle window; MATIC failed cleanly on missing post-delisting history. ETH, SUI, ARB, and DOGE cleared Sharpe `1.0`, but median profit factor remained below one and median maximum drawdown was `-64.38%`. The high-time-in-money/low-realized-win pattern persisted across the batch, strengthening the profit-retention diagnosis. Pause before wider screening to choose whether the next test should validate the leader cluster or modify exit monetization.

### 2026-07-11 02:28 EDT

Applied a point-in-time `$250,000` rolling 24-hour Hyperliquid notional-volume floor and expanded the common-window screen through three additional batch calls. The two substantive runs requested 30 and 32 assets; a final one-asset MEGA check completed the known liquid set available within the first 200 Research MCP assets. Thirty-four additional assets produced reviewable results and 29 liquid assets lacked the full 5,000-candle Binance window. Broader breadth weakened the median outcome and produced no cleaner leader than ETH. Formed a preliminary risk-filtered Top 10 for lower-timeframe testing while keeping the 29 newer assets in a separate cohort.

### 2026-07-11 02:38 EDT

Worked backward through the 29 incomplete-history assets. A common trailing 2,500-candle run recovered 20 assets; a trailing 1,000-candle run recovered seven of the remaining nine. POL and PAXG were the strongest shorter-history results. HYPE, MET, and MON were positive in the 1,000-candle cohort but produced only 4–8 trades, so they remain provisional. APEX has no Binance USD-M symbol and MEGA is 31 candles short of the 1,000-candle requirement. Kept all three calendar-window cohorts separate to avoid biased ranking.

### 2026-07-12 15:40 EDT

Destin rejected premature closure of lower timeframes from BTC-alone Binance results and ran selected 4h leaders on Hyperliquid `1h` (`351ecce1-…`), `30m` (`a8e58e9a-…`), and `5m` (`1059fdc6-…`). The `1h`/`30m` cohorts remain live; `5m` mostly fails under the current rule. Accepted methodological correction: asset selection is part of optimization for a trend strategy because assets differ in serial correlation / trending behavior. Remaining work is not “prove it on every asset,” but define a reusable selection rule and test whether selected-asset + interval claims survive holdout time and realistic costs/risk. Research MCP saved-batch 404s for Destin-owned runs retrieved by a non-superuser agent are under Destin's investigation as an auth/scoping issue.

### 2026-07-12 15:58 EDT

Closed the primary EMA-cross research loop against Destin's actual questions. (B) Directional usefulness of 10/200 is supported by `% time in money`. (A) Dead-simple prod monetization is only a weak/maybe under selection; Destin would prefer better entry/exit controls and does not want exhaustive further research on this flip-only rule. Optional one–two cleanup runs only; next move for expansion of this exact strategy: none.

### 2026-07-15 03:03 EDT

Started behavioral-parity work for `emac_v4` using Threshold Engine V3. The comparison target remains BTC Binance USD-M `1d`, 2020-01-01 through 2026-07-10 UTC, EMA 10/200, `$10,000`, 100% equity at 1x, compounding sizing, `0.0005` fees, and `5.0` bps slippage. Saved artifacts from baseline run `ce0bc93e-01c6-41cb-8a2b-3b08a5ef26a1` confirm compounding sizing: post-loss flips target reduced current equity rather than restoring a static `$10,000` notional.

Two diagnostic V4 runs completed. Static run `a1688414-48d3-430b-88b1-1cfe6a0bc802` was intentionally discarded as a configuration mismatch. Exact compounding run `6108178a-4411-41c8-bd13-fe0f9777aab3` proved that the zero-level paired V3 rules are accepted, but failed parity through repeated hold-period resizing. Its first short also occurred one bar before the baseline because rolling min-max normalization emitted zero while the raw EMA spread remained positive, and V3 treats landing on the threshold as a crossing. Decision: resolve these two behavioral mismatches before varying thresholds or evaluating economics.

### 2026-07-15 03:11 EDT

Updated `emac_v4` so order execution occurs only when Threshold Engine V3 reports a state-changing transition; unchanged state now holds the existing position without resizing. Added a focused negative-path test for a materially off-target existing position with no transition. Ruff, compilation, strategy mypy, and IDE diagnostics pass. The identical baseline rerun returned 503 after backend reload because the backtest manager was stopped, so behavioral parity remains unverified. Min-max normalization remains the accepted control signal.

### 2026-07-15 03:13 EDT

Completed the transition-only V4 baseline run `eea81901-fc13-44f0-b2a0-b727e6a83d52` on the identical BTC Binance USD-M `1d` fixture. The resizing defect is resolved: V4 produced 19 orders instead of the pre-fix run's 928, versus 23 for `emac_cross`. The remaining event difference is expected from the accepted V4 identity: rolling min-max emits exact zero samples, while V3 triggers when landing on a threshold and does not retrigger when starting exactly on it. This shifts the first short one bar earlier and merges several rapid raw-spread flips. Treat this saved run as the V4 zero-threshold baseline for incremental threshold work, not as exact event parity with raw `emac_cross`.

### 2026-07-15 03:33 EDT

Ran symmetric hysteresis candidate `b12d3a50-b3e9-4c4a-b8ed-4fb10a604f5b` on the identical fixture: long entry/short exit at `+0.01 CROSS_OVER`, long exit/short entry at `-0.01 CROSS_UNDER`. The run completed with 16 trades, reducing turnover and improving drawdown versus the zero-threshold V4 baseline, but weakening return and Sharpe. Treat this as a positional-control comparison for visual review, not a promotion decision.

### 2026-07-15 23:27 EDT

Completed `MON-146` verification with full-artifact run `bad11f56-d676-4577-92a0-4527b3577f92` on the identical BTC Binance USD-M `1d` fixture. The strategy now compares consecutive decision-time emitted min-max values. The visible 2023-03-13 to 2023-03-14 move from `0.0094370696` to `0.0368437059` immediately flipped the stale short to long on March 14; it no longer remained short through August. The corrected path produced 18 trades. Treat this run as the canonical symmetric `±0.01` V4 baseline for subsequent threshold work.

### 2026-07-15 23:44 EDT

Corrected the shared signed-magnitude min-max series contract without changing its normalization formula. Every array index now uses only the trailing window ending at that index and matches the scalar value that would have been emitted from the corresponding prefix. The full-series path uses SciPy's compiled O(n) one-dimensional min/max filters with explicit non-finite sentinels; unbuffered current-value consumers use a dedicated scalar path, while history-dependent buffers consume the causal series. Summary rerun `f2299e5b-bc39-44d1-ac1d-0644df0b6cef` reproduced the canonical V4 baseline metrics exactly, confirming the V4 emitted-history behavior is unchanged.

### 2026-07-16 00:16 EDT

Standardized the processing API as `process_signal()` for causal full-series consumers and `process_signal_last()` for current-value-only consumers; removed the misleading `normalize_signal` name and updated all callers. Because V4 needs the previous processed value, it now consumes `process_signal(...)[-2:]` directly and no longer maintains strategy-local emitted history. Ring buffers remain reserved for true streaming boundaries where complete source history is unavailable. Summary run `e43db176-6384-460d-a663-61e2e9f87807` exactly reproduced the canonical V4 baseline metrics.

### 2026-07-20 00:45 EDT

Corrected the preceding no-ring decision after BTC 5m run `43036e20-bce1-47d6-88f1-b7cc339f75a9` exposed four missed threshold transitions. The scaler's causal series is prefix-correct for one input array, but the backtester's sliding 512-bar input window changes the EMA seed and can rewrite the recomputed penultimate EMAC value. EMAC V4 again retains the last two actual decision-time emissions per asset/timeframe while continuing to use the causal full series for current signal statistics and slope overlays. Corrected full run `e58f3c5d-e501-4105-9278-f1bcc3ee2b7f` executed all four previously missed transitions with no new transition mismatches. Treat consecutive emitted values—not adjacent values recomputed from a later sliding window—as the threshold-crossing identity contract.

### 2026-07-20 03:15 EDT

Ran fresh BTC Hyperliquid 5m anchor `d82eda65-aaf0-4a76-b536-12921c6682bb` for the signal-stats event study (full retention, `emac_v4` defaults, ±0.01 hysteresis, $10k/1x/5bps+5bps). A 20,000-bar request failed: Hyperliquid 5m history only reaches back to ~2026-06-28 (~6,100 bars), so the anchor uses the maximum clean 5,600-scored-bar window (~June 30 → July 20 UTC). Flip-only behavior on this window matches the standing diagnosis: heavy churn, low realized win rate, high time-in-money. Separately, prior 5m run `e58f3c5d-…` is retrievable via Research MCP (`saved`, full artifacts) but was not visible in Destin's UI table — possible recurrence of the saved-run UI scoping/auth issue from 2026-07-12.

### 2026-07-20 03:30 EDT

Destin confirmed Hyperliquid serves only ~5,000 bars per timeframe and directed depth runs to Binance. After a geo-block fix on his side, ran the primary event-study anchor `8077b0dd-e440-48d7-8e64-a4ef81d1074e`: BTC Binance USD-M (`BTCUSDT`) 5m, 49,800 scored bars (~2026-01-28 → 2026-07-19 UTC), complete candle load, summary retention, same canonical config. Flip-only control economics over the ~6-month window are decisively negative net of costs (net −75.1%, gross −31.7% before fees, 689 trades, 16.1% win rate, 80.3% time-in-money, cost drag 86.8% of initial capital) — the strongest confirmation yet that direction survives but flip-only monetization fails at 5m, and the reference the event-study mechanisms must beat. Learned constraints: `binance_usdm` requires explicit `start_ms`/`end_ms`; single-run `min_candles` cap is 50,000; the Hyperliquid run `d82eda65-…` is retained as the screenshot-parity companion.

### 2026-07-16 02:05 EDT

Destin marked Threshold Engine V3 complete and reframed the next session around three bounded control questions. Static thresholds remain useful experimental controls but are unlikely to be the final solution; dynamic thresholds derived causally from signal statistics such as rolling mean and standard deviation are the stronger hypothesis. Position sizing should also move from discrete full-position states toward a continuous signal-to-target-position mapping using `sig_to_position` or an equivalent function. Next session: compare static controls, dynamic thresholds, and explicit continuous position semantics without reopening broad universe/timeframe expansion.

### 2026-07-23 04:10 EDT

Implemented registered backtest strategy `emac_v5` as the continuous-position counterpart to `emac_v4`. Detail retained in the session change log; superseded as the head focus by the leg-1 generalization work below.

### 2026-07-23 23:40 EDT

Leg 1 of the signal-study expansion (escalation ladder beyond the BTC anchor, on 5m). Extended the read-only event-study tooling so one canonical `emac_v4` config run can be reused per asset off cached candles: `run_event_study` gained `--asset-id`, `fixtures.load_run_fixture` resolves the per-asset `source_symbol` from `backtest_candle` (fails loudly on zero/ambiguous series) and reads the target symbol from the asset catalog so the asset need not belong to the config run, and a new `aggregate_escalation.py` CLI collates one cross-fixture comparison table (writes `output/universe_5m_escalation.csv`). Backend files were edited only during the tooling step (each edit bounces the fastapi-dev backtest manager). Candles cached via Research MCP summary batches over the anchor window (`start_ms 1769505600000` → `end_ms 1784505600000`, 5m, `binance_usdm`); chunk-1 batch run `c9bdf9fe-fcb5-4618-8a8e-1042bb1a1ae1` (MCP poll times out but the backend finishes caching), plus single ETH run `656f267e-3375-4da2-ab3e-3c8fc21d5df0`. Event study run per asset with `--run-id 8077b0dd-… --asset-id <asset>`; artifacts in `mm_v04/backend/app/lib/analysis/event_study/output/<SYMBOL>_8077b0dd-…/` (local, uncommitted).

Result: the escalation ladder generalizes strongly across the tested 20-asset cross-section — see the living head "What's Working". Destin reviewed and called leg 1 good; the mid-90s% mean→2σ hit rate replicating across the universe was the headline. Decision: leg-1 (cross-asset, 5m) is **closed as supported**; do not exhaustively grind the remaining ~90 universe names (confirmatory + thin-history coverage only). Next: leg 2 — sweep the same ladder across the timeframes MM uses (`1m`/`15m`/`30m`/`1h`/`4h`/`1d`) on a representative panel to get the full-picture timeframe dependence. Metrics live in the per-asset artifacts + `universe_5m_escalation.csv`; re-run `aggregate_escalation` to re-read rather than transcribing here.

### 2026-07-23 23:50 EDT

Leg 2 (timeframe axis) — BTC sweep. Reused the anchor recipe (`emac_v4`, params `10/200`, `signal_stats_lookback=200`, `binance_usdm`, costs immaterial to the event study) at each timeframe MM uses; each per-timeframe single run is both the event-study config source and the candle cache. BTC config runs: `1m 916530d8-6863-47a5-8141-314c99378577`, `5m 8077b0dd-…` (anchor, leg 1), `15m f4cb602b-6bd9-4773-8959-081b17827a7f`, `30m 4b8f6e7d-a4c6-4b9f-a1e7-352c6fe188e2`, `1h 3be86756-00f5-4fb3-b9bb-beea20afb1a4`, `4h 6ffedbdc-4349-4b9e-8b8b-e1f003746632`, `1d 9c30124d-744d-4743-b9ca-811e97da101c`. `1m`–`1h` ran full 50k-bar windows (49,800 scored); `4h`/`1d` are listing-capped (13,800 / 2,100 scored). Event studies + interpretations written per run; cross-timeframe collation in `output/btc_timeframe_escalation.csv` (added a `tf_sec` column to `aggregate_escalation.py` and sort by it). Backend edit was tooling-only (bounces the fastapi-dev manager on save).

Result (living head "What's Working" has the full read): conditional structure is timeframe-invariant across `1m`→`4h` (P(1σ|mean) `0.65–0.71`, P(2σ|1σ) `0.58–0.66`, mean→2σ hit `93–100%`), while median mean→2σ payoff scales monotonically `+17 → +404 bps` from `1m` to `4h`. Destin reviewed and accepted ("remarkably consistent, bingo on bps increasing with timeframe"). `1d` unreliable (14 legs). Naive mean-cycle negative through `4h`. Decision: BTC timeframe sweep **supported**; leg-2 tail = confirm invariance on a few non-BTC assets at the timeframe extremes (`1m`+`1h`) before any full panel×TF grid. Metrics live in the per-run artifacts + `btc_timeframe_escalation.csv`; re-run `aggregate_escalation` to re-read.

### 2026-07-24 00:05 EDT

Leg 2 tail — non-BTC timeframe-invariance confirmation. Ran the `1m` and `1h` extremes on a deep-history alt panel (ETH/SOL/DOGE/AVAX), each its own single run + config source (same anchor recipe). Run IDs — `1m`: ETH `9ea7a2cd-448d-4465-8d3e-c49bf3757581`, SOL `cb67d560-f29d-4bdd-81d2-16ddf3f3c653`, DOGE `6a7ebd16-a75a-43aa-a30e-992a0be80db8`, AVAX `6ccdd9a4-eb04-41eb-ad70-e83b2debed89`; `1h`: ETH `c3ea4023-98ed-4695-a19f-de9fd26b1575`, SOL `1d78a2fd-642c-49b3-a9d9-94b2d7f42be3`, DOGE `0f3cf6dc-d184-4430-8ff2-ff0b83ff61ab`, AVAX `a4afedce-6c0a-42a6-bc32-c8f80010d48e` (all 49,800 scored bars). Collation `output/panel_tf_extremes_escalation.csv`. Result: both BTC signatures replicate on all four alts at both extremes (living head has the numbers) — the ladder is a joint asset×timeframe invariant. Decision: **leg 2 complete/supported.** No further universe×TF grid needed to establish generalization; next research move is a decision (spec the bounded band-to-band capture variant vs the flip-only control, and which timeframe(s) to target given the payoff/cost scaling) rather than more coverage. Metrics live in the artifacts; re-run `aggregate_escalation` to re-read. It preserves V4's EMA 10/200 processed signal, emitted-history, slope overlay, signal-stat modes, Threshold Engine V3 configuration, volatility adjustment, position caps, and execution safeguards. Threshold Engine V3 still controls the persistent `LONG` / `FLAT` / `SHORT` regime; `signal_to_position` controls exposure magnitude continuously inside that regime, with the configured target floor and adjustment deadband applied before execution. Threshold state is retained independently from actual position size so a zero-magnitude target does not erase the active regime. V4 remains transition-only and unchanged. Focused V4/V5 tests pass (17 total), including threshold gating, state retention through a zero target, continuous resize, and unchanged-target omission; focused Ruff, formatting, source mypy, IDE diagnostics, and diff checks pass. No backtest was run and no live/capital mutation was performed.

### 2026-08-07 14:34 EDT

Prepared MON-210 without launching a backtest. Froze the point-in-time `>$250,000` rolling 24-hour Hyperliquid-notional population at 100 assets, ordered by observed volume: BTC, ETH, HYPE, SOL, ZEC, XRP, LIT, PUMP, ACE, ONDO, ENA, WLD, ADA, UNI, XMR, DOGE, BNB, XPL, PAXG, AAVE, NEAR, kBONK, SUI, KAITO, TAO, FARTCOIN, CC, LTC, AVAX, LINK, ETHFI, CRV, WLFI, kPEPE, LDO, VINE, ZRO, ARB, PENGU, MON, XAI, VVV, JUP, BCH, DOT, TRUMP, FET, INJ, NIL, AERO, XLM, JTO, FIL, RESOLV, PENDLE, OP, kSHIB, ASTER, MORPHO, ALGO, SKR, SPX, TRX, PEOPLE, SAGA, SUSHI, APT, ETC, EIGEN, VIRTUAL, HEMI, POL, SEI, SKY, MNT, 2Z, STBL, RENDER, GRASS, MET, RUNE, STABLE, MOVE, USUAL, TIA, MEGA, HBAR, ZORA, STRK, ATOM, GMX, ICP, WIF, CAKE, kNEIRO, BABY, AVNT, AXS, PNUT, DASH. Snapshot observed at approximately `2026-08-07T18:33Z`; DASH was the boundary asset at approximately `$251.9k`, and a 200-result request returned only these 100, so the tool result was not limit-truncated.

The deterministic `binance_cohort_pack_v1` plan uses completed common end `2026-08-07T00:00:00Z`, `1d`, `max_history`, relative tolerance `0.8`, maximum 16 assets per batch, and a strategy-aware minimum of 201 candles (EMA-200 warmup plus at least one scored bar). `max_history` was chosen over the standard cohort floors because MON-210 asks for available history; it retains each lifespan pack's maximum common window while bounding within-pack lifespan loss to 20%. It produced 13 plans covering 96 assets at 2,525 (BTC), 1,969 (two runtime chunks, 28 assets), 1,687 (2), 1,233 (8), 1,009 (7), 848 (12), 634 (6), 498 (14), 393 (4), 309 (9), 274 (4), and 227 (1) daily bars. Four eligible-universe assets remain explicit pre-result exclusions: SKR (197 bars) and MEGA (189) fall below the minimum; MNT and kNEIRO have unsupported Binance USD-M symbols. Frozen execution assumptions remain EMA 10/200, `$10,000`, 100% equity at 1x, compounding, 5 bps fee/side, 5 bps slippage/side, summary retention, and no funding. The first refresh-backed planning call timed out during provider preflight; the cache-backed retry completed and did not enqueue a backtest. Next: call `run_binance_cohort_batches` with this exact universe, common end, packing policy, and strategy configuration; preserve each plan's separate `run_id` and do not compare aggregate metrics across unlike lifespan cohorts.

### 2026-08-07 15:10 EDT

Shipped `binance_cohort_pack_v2` fixed-floor planning in `mm_v04` without launching a backtest. Both `plan_binance_batch_windows` and `run_binance_cohort_batches` now accept optional descending `cohort_floors`; each eligible asset is assigned to the largest supplied floor its exact trailing continuous history satisfies, each floor remains runtime-chunked at 16 by default, and the accepted floor list is echoed for audit. Invalid empty, unordered, duplicate, below-minimum, or wrong-mode floor policies fail validation; assets that clear the general viability threshold but miss the smallest supplied floor are explicit `below_smallest_cohort_floor` skips. Existing `cohort_floor` and `max_history` modes remain available and retain their API/MCP defaults. The backtest UI now defaults to fixed floors `[2500, 2000, 1500, 1200, 1000, 800, 600, 500, 300, 200]`; MON-210 must substitute `201` for the final floor because its strategy-aware minimum is 201. The earlier 13-plan max-history output remains planning evidence but is superseded as MON-210's execution policy. Verification passed: 16 focused backend tests, backend Ruff and source mypy, 10 MCP focused/smoke tests and Ruff, regenerated OpenAPI client, frontend lint, and production build. No backtest, manager, live/capital action, database migration, commit, or push occurred.

### 2026-08-07 16:33 EDT

Attempted MON-210 with fixed-floor batches, then invalidated the entire result set at Destin's direction. Many assets returned zero/no metrics, and Destin identified the strategy file itself as broken. No batch metric, cohort comparison, or prior continue/narrow/reject interpretation is admissible evidence. Preserve the saved IDs only as invalid diagnostic artifacts: `3f87759f-c6ab-44c8-94d9-77105d983f21`, `2c304705-fb14-4679-96db-5cdcd98b114c`, `69457916-1183-4852-90ea-3e96cee27c0b`, `c6a21f75-639c-45dd-b6e5-37ed93a62069`, `74aca9ab-b27f-4d4c-8ce8-dbf12e6d8c3f`, `230187a8-c7ab-45dc-b801-5362fa7deb29`, `625c4427-128b-4cb0-b9c5-e19c14a37c32`, `70aa6e22-075d-434b-9412-4efcfc30ce3c`, `4e3483b2-8c59-4cfa-be78-82740600d92c`, and `0c297049-5852-4bf4-bc48-84b50e350e92`. MON-210 is blocked until Destin repairs and verifies `emac_cross`; then rerun from the frozen universe and assumptions.

### 2026-08-10 23:29 EDT

Completed and persisted the matched frozen-universe 1D version ladder after validating the causal `emac_cross` repair with full-retention ETH acceptance run `8f7051b2-1987-4072-812d-0b849fcf894e`. Repaired flip-only cross, direct continuous V1, fixed-`±0.01` transition-only V4, and fixed-`±0.01` continuous V5 each completed the same 96 planned asset-window cells across 11 lifespan-cohort batches without failure or liquidation. The canonical batch IDs and fixed assumptions are in the Run Registry above; the earlier broken-strategy batches remain inadmissible.

The provisional population-center read is that `±0.01` behaves as a near-zero threshold control, consistent with Destin's preregistered prediction that material effects should begin around `±0.05`–`±0.10`. V5 shows a small broad improvement over direct V1, while V4 stays near the cross control; continuous magnitude generally reduces drawdown but clips several large trend paths. All four variants remain negative-median over the informative cells, so none is promoted.

The similar positive-asset counts do not answer whether the same assets won. Two distinct questions are therefore parked: positive-set membership overlap and correlation of continuous asset-level outcomes, with lifespan cohort/window identity preserved. A common underlying trendability subset and mapping-specific substitution remain competing explanations. Destin explicitly paused computation until these thoughts and the runs were recorded. No overlap/correlation calculation and no `±0.05`/`±0.10` sensitivity run occurred.

### 2026-08-11 00:12 EDT

Destin identified a material fixed-floor regime confound and paused EMAC work to reconsider the batch planner. The fixed 2,500-bar 1D start is 2019-10-03, while the 2,000-bar start is 2021-02-14; assets with 2,001–2,499 trailing contiguous bars silently lose up to 499 available days, potentially excluding the March 2020 crash and early 2020–21 bull phase. The implementation does not use each asset's first/listing date as the run start: preflight counts contiguous candles backward from the fixed common end, assigns the largest floor cleared, and the packer calculates `start_ms = common_end_ms - floor × interval_ms`.

Decision: reclassify all four 1D run families above as **window-confounded diagnostic evidence**. Their exact same-asset/same-window pairing remains useful for implementation and conditional mapping comparisons, but their breadth, winner identity, correlations, population medians, and lifespan/generalization interpretations are quarantined. Do not run the parked correlation audit or `±0.05`/`±0.10` sensitivity until the planner's history-retention contract is accepted, a plan-only audit passes, and affected baseline cells are rerun.

Created [MON-214](https://linear.app/money-machine/issue/MON-214/redesign-binance-batch-planning-to-preserve-auditable-crypto-history) as the governing investigation/design issue. It documents the full bounded 5,000-bar availability check, the precise point where fixed-floor planning discards exact availability, the unresolved estimand and loss-policy choices, required per-asset plan audit fields, and acceptance criteria. MON-214 blocks MON-210, MON-211, and MON-165 and is related to the shipped MON-143/MON-173/MON-176 infrastructure.
