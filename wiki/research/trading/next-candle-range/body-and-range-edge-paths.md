# How the candle’s high and low move after an extreme close

Status: in progress

2026-11-30. Exploratory findings for Destin’s review. The source candle sets two reference prices, its high and its low. We followed each edge separately for the next 15 one-minute candles. For limit quoting, the related question was whether either old level came back within reach. [Interactive high and low paths](../../../../raw/research/next-candle-range/btc-1m-edge-paths-20261130/btc-candle-body-range-ratio.html)

## Most of the displacement happened in the first minute

A **large** candle had true range at least 2× its preceding 20-bar Wilder range baseline. A **small** candle had a ratio below 0.5. An **extreme close** fell in the top or bottom tenth of that candle’s high–low span. For a top close, the old high is the near edge and the old low is the far edge. A bottom close reverses those roles.

The following BTCUSDT medians use November 15–28 UTC. Each high is compared with the source high, each low with the source low. Both changes use the source close as their BPS denominator. Each column follows the same source events across time.

| Large source candle | Sources | High at +1 min | Low at +1 min | High at +5 min | Low at +5 min |
|---|---:|---:|---:|---:|---:|
| Closed in top tenth | 185 | +4.05 | +14.44 | +3.84 | +14.77 |
| Closed in bottom tenth | 198 | −12.96 | −3.28 | −13.54 | −3.56 |

For top closes, the new low rose much farther than the new high. For bottom closes, the new high fell farther than the new low. Across both directions, the opposite edge moved toward the close in 97.7% of the first candles. Starting the comparison **after** that first candle, its edge continued in that direction from minute 1 to minute 5 in 53.5% of events. The near edge continued in 43.6%. The old range could remain displaced for several minutes even as further directional movement weakened. With non-overlapping 15-minute paths, 268 large-source BTC events remained and the first-candle opposite-edge rate was 97.4%. [Edge changes by start and end minute](../../../../raw/research/next-candle-range/btc-1m-edge-paths-20261130/edge_changes.csv)

## Which old price came back within reach?

A high is reached when a subsequent candle trades at or above it. A low is reached when a candle trades at or below it. Counts below include **any** of the five subsequent candles. These are price-level outcomes. Limit-order fills also depend on execution and queue position.

| Sample | Far edge reached after a large extreme close | Far edge reached after a small extreme close |
|---|---:|---:|
| BTC Nov 1–14 | 248 / 912 (27.2%) | 2,178 / 2,758 (79.0%) |
| BTC Nov 15–28 | 71 / 383 (18.5%) | 705 / 968 (72.8%) |
| BTC Nov 29, newly fetched | 7 / 31 (22.6%) | 117 / 156 (75.0%) |
| ETH Nov 15–29, same thresholds | 74 / 326 (22.7%) | 637 / 874 (72.9%) |

The **near** edge was reached in 92.7% of the 383 large BTC events on November 15–28. Much of the near/far difference follows from the distances the market must travel from the close. To check direction at equal distances, we placed reference levels one current ATR(14) above and below that same close. Within five minutes, the level in the close’s direction was reached in 215/383 events (56.1%), and the opposite level in 213/383 (55.6%). Both were reached in 74. The comparison gives little reason to carry the initial edge displacement forward as a trend. [Reach counts](../../../../raw/research/next-candle-range/btc-1m-edge-paths-20261130/reach_counts.csv) · [Equal-distance comparison](../../../../raw/research/next-candle-range/btc-1m-edge-paths-20261130/equal_distance_counts.csv)

A second control sampled 256 paired high/low paths per source from earlier BTC dates, matched on ATR and range-ratio bands. It rescaled each historical path to the current ATR, placed it at the current close and kept the original high and low as reference levels. This gave five-minute far-edge rates of 24.3% after large candles and 72.1% after small ones on November 15–28. The observed gap persisted when paths were disjoint (19.4% versus 71.3%) and when the reach threshold allowed a 1 BPS near miss (21.1% versus 81.4%). A descriptive UTC-day bootstrap put the observed small-minus-large gap at 49–59 percentage points. ETH traded over many of the same dates. The new BTC day contained only 31 large extreme-close events. [Volatility-matched historical paths](../../../../raw/research/next-candle-range/btc-1m-edge-paths-20261130/revisits_and_control.csv)

## What candle body added

The study used the library’s directional body fill, body divided by the whole high–low span, direction, relative body size and smoothed body fraction. Body fraction and fill measure different things. At 14:30 UTC on November 16 the bearish candle closed at its low, giving 100% directional fill, but its body covered only 34% of its span. It was a 2.74× range candle. The very next minute traded through **both** edges. This counterexample is available in the chart’s original November 16 window.

Large bodies initially appeared to give a stronger midpoint-direction call than small bodies. Much of this coincided with where the candle closed and how large it was. We paired sources on the same UTC day and close direction with similar ATR and distances from the close to **both** edges. Full bodies covered at least 75% of the span and thin bodies at most 25%. On 945 BTC pairs during November 15–28, the opposite edge moved toward the close in 74.8% after full bodies and 72.1% after thin bodies. On 898 ETH pairs the rates were 75.6% and 76.7%. The BTC difference gives insufficient support for an independent body-direction rule. [Matched body pairs](../../../../raw/research/next-candle-range/btc-1m-edge-paths-20261130/body_pairs.csv)

Median models fitted the high and low separately. On BTC November 15–28, mean endpoint error was 3.742 BPS at one minute both with ATR(1), ATR(14) and close location, and with the additional candle-body and range-ratio features. Differences remained small at five and fifteen minutes. In the one-minute Q10-low/Q90-high experiment, adding body and ratio moved the average endpoint pinball loss from 1.1942 to 1.1953 BPS and whole-candle coverage from 77.9% to 77.5%. A five-bar history of signed body travel and above-baseline ranges gave mixed results across periods. **Body shape remains inconclusive for placing prices.** [Endpoint errors by day](../../../../raw/research/next-candle-range/btc-1m-edge-paths-20261130/models_by_day.csv) · [Quantile results by day](../../../../raw/research/next-candle-range/btc-1m-edge-paths-20261130/bands_by_day.csv)

## A baseline worth keeping for review

For each old high and low, measure its distance from the current close in ATR units. Earlier BTC paths supply the fraction that traveled at least that far within the available minutes. The estimator can also condition on the current volatility level and range ratio. For one-minute reaches on November 15–28, the mean Brier score across both edges was **0.2512** for the historical flat high/low rates, **0.1706** using distance in ATRs, **0.1664** after also conditioning on the volatility level and **0.1663** after adding range ratio. Adding body made it **0.1664**. A lower Brier score means smaller squared probability error. Range ratio describes strikingly different groups, while the continuous distance measurement captured most of their predictive difference. [Probability scores](../../../../raw/research/next-candle-range/btc-1m-edge-paths-20261130/touch_scores_by_day.csv) · [Calibration bins](../../../../raw/research/next-candle-range/btc-1m-edge-paths-20261130/touch_calibration.csv)

**Refresh the estimate as the range moves.** For the original levels still unreached after one minute, the target was whether each would be reached during the remaining four. The frozen estimate already accounted for surviving minute one. The refreshed estimate used the new close, ATR and range regime while holding the original reference price fixed. Across 20,680 unresolved BTC levels on November 15–28, the Brier score improved from **0.2409 to 0.2039**. Both highs and lows improved, and the pooled score improved on all 14 dates. ETH went from 0.2423 to 0.2048. Adding candle body after the refresh gave 0.2042 on BTC. This follow-up uses later information only once that minute has actually elapsed. [Updated level scores](../../../../raw/research/next-candle-range/btc-1m-edge-paths-20261130/updated_level_scores.csv)

## Evidence and scope

- The BTC study used checksum-verified Binance USD-M one-minute klines. September 1 supplied indicator history. Models and historical excursion distributions used September 2–October 31. Descriptive cohorts were examined on November 1–14 and the previously reviewed November 15–28 block. The November 29 archive was reserved during the initial comparison. ETH used November 14 for warmup and November 15–29 for a check with the same thresholds. Later matching, equal-distance and update analyses are exploratory across these samples. [Data provenance](../../../../raw/research/next-candle-range/btc-1m-edge-paths-20261130/sources.json)
- All horizons share source rows with a complete 15-minute forward path inside their block. This leaves 20,145 origins per BTC fortnight, 1,425 on November 29 and 21,585 on ETH. Reach probabilities count ties at the quoted level. The edge-direction test requires a strict move. All point forecasts use only completed source candles. The direction of each high and low beyond a source is distinct from the running maximum or minimum used for a reach.
- `candle_body_stats` used lengths 20 and 3. `range_ratio` used true range over the **preceding** Wilder(20) baseline. The learned reference used ATR(1), Wilder ATR(14) and close location within the current high–low span. Histogram gradient boosting used 70 iterations, at most eight leaves per tree, minimum leaf size 100 and no early stopping. All endpoint models predicted coordinates relative to the source close.
- The first large upper/lower and small upper/lower chart examples were selected chronologically by source features alone. Blue tracks highs, dashed purple tracks lows. The lower panel shows each edge’s median displacement across the chosen cohort. The body selector shows unadjusted full- and thin-body subsets with their counts. Use the matched comparisons above when interpreting body shape. The two medians need not occur together in a single candle. All conclusions remain provisional pending Destin’s review. [Offline replay](../../../../raw/research/next-candle-range/btc-1m-edge-paths-20261130/replay.py) · [Timing and sensitivity checks](../../../../raw/research/next-candle-range/btc-1m-edge-paths-20261130/checks.py)
