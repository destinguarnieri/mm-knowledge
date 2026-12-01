# Forecasting the next candle’s low and high

Status: in progress

Opened 2026-11-30. At the close of bar `t`, can signed slope in basis points per bar and average bar range in basis points forecast **where the low and high of bar t+1 will print**? The working idea is that recent range supplies a width and signed slope shifts that width up or down from the current close. How much of the measured slope carries into the next candle is an empirical question.

## Drift of the highs and lows over time

The market-making question is how the upper and lower edges of the traded range move across a sequence of candles. Follow each candle’s high and low as separate price series on the same time axis. Both can rise, both can fall, or the edges can move apart or together. If the high rises by $10 while the low falls by $10, the midpoint stays fixed even though both potential quote levels have moved.

The pilot scored one-bar endpoint forecasts. The later 74.93% and 58.18% directional results scored only the next midpoint. How well the trajectory of each edge can be estimated over time remains open. For visual review, start with the observed high and low paths on the familiar BTC one-minute candles before choosing a smoothing window, forecast horizon or model.

The provisional study of [[research/trading/next-candle-range/body-and-range-edge-paths|candle body, range ratio and edge paths]] follows the high and low separately for fifteen minutes and checks the results on BTC and ETH.

## What a forecast means

Suppose the current close is $100, ATR is 30 BPS, and signed slope is +4 BPS/bar. The zero-drift band runs from −30 to +30 BPS around the close. Projecting one bar of slope moves both endpoints up by 4 BPS, giving −26 and +34 BPS ($99.74 to $100.34). The full forecast width is 60 BPS in both cases.

Use the current close `C[t]` as the primary anchor. For the comparison, use the current candle’s high–low midpoint `(H[t] + L[t]) / 2`. Both anchors are known at forecast time. Keep the next candle’s actual high and low as the outcome in both cases.

| Quantity | Definition at a forecast made after bar t closes |
|---|---|
| Observed low and high | For each endpoint P of bar t+1, record its signed offset as `10,000 × (P − C[t]) / C[t]`. Both endpoints may lie on the same side of the close. |
| Anchor offset a | Zero for the close. For the midpoint comparison, use `10,000 × (midpoint[t] − C[t]) / C[t]`. Keeping a common unit makes endpoint errors comparable. |
| Historical width W | Use ATR(1) or Wilder ATR(14) in price units through bar t. Convert to BPS using `10,000 × ATR[t] / C[t]`. ATR is the distance from the forecast center to each endpoint. The full projected width W is twice this ATR in BPS. |
| Baseline forecast | For signed slope s in BPS/bar, forecast low `a + s − W/2` and high `a + s + W/2` in BPS from the close. Use `C[t] × (1 + offset/10,000)` to recover each price. |
| Zero-drift control | Set s to zero with the same anchor and width. Comparing these two forecasts isolates the value of shifting the range. |

The forecast center is the halfway point between its predicted endpoints. The **current close** can anchor that forecast even though the **realized center** used for scoring is the halfway point between the next high and low.

## Slope and return candidates

Measure signed slope as 10,000 times the fitted coefficient from a trailing linear regression of log price or log EMA against consecutive bar numbers. The EMA length sets the speed of the input series. The regression lookback sets how many observations determine its slope. Keep raw BPS/bar so a one-bar drift has a direct interpretation.

| Comparison | What it tests |
|---|---|
| EMA10 vs EMA200, each with a 3-observation regression | Fast versus slow response with a common slope estimator. These are the preferred fast and slow EMA lengths. |
| EMA200 with 3, 18, 42, or 84 observations | Sensitivity to regression lookback with smoothing fixed. These windows come from the prior BTC 4h [[research/trading/ema-slope/ema-slope|EMA slope study]]. That study characterized turns and extensions. Endpoint forecast accuracy is open. |
| Regression through the last 20 log closes | A direct estimate of price drift using every close in the window. This is the original 20-observation candidate. |
| Close-to-close log return | Optional additional feature. Start with `10,000 × ln(C[t] / C[t−1])`. A 20-bar return, if compared as a speed, uses `10,000 × ln(C[t] / C[t−20]) / 20` and depends on the two endpoints. |

## Existing candle features for later model comparisons

The first BTC 1m comparison uses slope and average bar range. Two existing Money Machine indicators return per-candle arrays that can be aligned at the forecast close for later experiments.

| Indicator and return type | Available fields | Interpretation |
|---|---|---|
| [range_ratio](../../../../../mm_v04/backend/app/lib/indicators/volatility/range_ratio.py) → [RangeRatioResult](../../../../../mm_v04/backend/app/data_models/dto/range_ratio.py) | `current_range`, `range_baseline`, `range_ratio`, `range_mean`, `range_stdev`, `range_z`, `bar_direction` | Supports true range (default) or high–low. The ratio compares the current range with the preceding Wilder-smoothed range. The z-score uses prior-window statistics. Direction is a separate −1/0/+1 series. |
| [candle_body_stats](../../../../../mm_v04/backend/app/lib/indicators/volatility/candle_body.py) → [CandleBodyStats](../../../../../mm_v04/backend/app/data_models/dto/candle_body.py) | `directional_body_fill`, `body_size`, `candle_range`, `body_to_range`, `avg_body_size`, `relative_body_size`, `body_to_range_ema`, `relative_body_ema` | Directional fill measures how far the close traveled from the open toward the candle’s directional extreme, on a 0–1 scale. Body-to-range uses the whole high–low span. Relative body size compares the absolute body with its prior simple average. |

Raw sizes, ranges and their corresponding averages or standard deviations use price units. Convert those fields explicitly if a later experiment calls for BPS. Ratios, fractions and z-scores are dimensionless.

## First study and review

1. **Start with one market, one timeframe and one bar ahead.** Use fresh, completed BTCUSDT perpetual 1m candles from Binance USD-M for the first pilot. Record source, UTC dates, cadence, gaps, warmup and exact scoring dates when run. Keep the same eligible timestamps for every paired comparison and use contiguous history for features and targets.
2. **Inspect the simple forecasts first.** Use the close anchor and fixed width. Compare zero drift, EMA10 slope, EMA200 slope and the 20-log-close slope. Start both EMAs at the 3-observation lookback. On a preselected contiguous held-out segment, overlay both forecast endpoints on the candles and include the zero-drift control. Inspect a few bars that closed near an extreme, where the midpoint and close anchors differ most.
3. **Fit the three model families on the same labels.** Linear regression estimates how much measured slope translates into endpoint displacement. XGBoost regression tests whether the relationship changes with range or slope magnitude. For each, fit the low and high offsets, compare range alone with range plus signed slope, then test the incremental contribution from log return. For the midpoint variant, fit offsets relative to that anchor and translate predictions back to the common close-relative coordinates for scoring.
4. **Use quantile regression for uncertainty.** Fit the 10th, 50th and 90th percentiles of each endpoint. The median low and median high give a typical forecast range. Score the low and high uncertainty bands separately with pinball loss, empirical coverage and band width. Also measure how often the whole candle fits between the outer low and high forecasts. Joint containment is a separate measured quantity from either endpoint’s nominal coverage.
5. **Review before expanding.** Use expanding chronological training windows, fit using only labels realized by the training cutoff, and reserve a final later block for the reviewed specification. Score low and high mean absolute error separately in BPS. Also report signed endpoint bias, center error and width error. Flag inverted endpoints and crossed quantiles. Compare the same forecasts by slope sign to see whether a center shift worked in both directions.

The first readout should answer three questions. Which slope, if any, places both endpoints more accurately than zero drift? Does the midpoint anchor improve on the close when evaluated against the same candles? How wide do the uncertainty bands have to be to achieve their observed coverage?

## Scope after the pilot

Compare the EMA200 lookbacks at horizon 1 before expanding forecast horizons. The intended timeframe coverage is **1m, 5m, 15m, 1h, 4h and 1D**. ETHUSDT perpetuals are a proposed second market. Horizons **2, 3, 4 and 5** are deferred. Revisit the distinction between the individual candle at a future horizon and the highest high / lowest low over the entire forward window when that work begins.

## BTC 1m ATR chart review

At close t, project the next candle’s low at `C[t] − ATR[t]` and high at `C[t] + ATR[t]`. The band spans two ATRs. ATR(1) uses current true range and ATR(14) uses Wilder smoothing. Apply a slope shift to both endpoints only when evaluating the drift variant.

![BTC one-minute close plus or minus one ATR aligned to the following candle](../../../../raw/research/next-candle-range/btc-1m-atr-20261130/close-plus-minus-atr.png)

Orange ticks to the left of each target candle show ATR(1). Blue ticks to the right show Wilder ATR(14). At 14:31 UTC, the prior close was 64,395.10. ATR(1) was 197.50 and projected 64,197.60 to 64,592.60. ATR(14) was 82.12 and projected 64,312.98 to 64,477.22. The lower panel compares full forecast widths (2 × ATR) with the target candle’s traded high–low. [Chart calculation](../../../../raw/research/next-candle-range/btc-1m-atr-20261130/envelope_chart.py)

Destin verified this chart convention on 2026-11-30. The earlier [ATR replay](../../../../raw/research/next-candle-range/btc-1m-atr-20261130/atr_study.py) produced fixed-baseline scores using half an ATR on each side. Its saved single-ATR inputs supply the revised chart.

## Approved BTC 1m band results · 2026-11-30

**Close ± Wilder ATR(14) contained 14,707 of 20,160 next candles (72.95%). Close ± ATR(1) contained 12,811 (63.55%).** Both bands averaged about 20.54 BPS wide. ATR(14) led on every individual day and its mean low/high errors were 6.53/6.58 BPS, versus 6.83/6.89 BPS for ATR(1). With the prior candle midpoint as anchor, ATR(14) containment fell to 64.29%. A candle counts as contained when both extremes fall inside or touch the forecast bounds. The actual high–low averaged 10.26 BPS. [Scores and breach rates](../../../../raw/research/next-candle-range/btc-1m-approved-band-20261130/scores.csv) · [Daily paired results](../../../../raw/research/next-candle-range/btc-1m-approved-band-20261130/daily.csv)

### What the current candle tells us

Current true range and the next high–low had a correlation of 0.621 in BPS. Wilder ATR(14) had a correlation of 0.646. Small candles tended to precede narrower ranges, but projecting twice a very small candle gave too little room around the close. After a current true range up to half ATR(14), the next high–low averaged 7.99 BPS. The ATR(1) envelope averaged 7.37 BPS and contained 20.9%. ATR(14) averaged 17.96 BPS and contained 75.3%. After a current true range above twice ATR(14), the next high–low averaged 16.63 BPS. The ATR(1) and ATR(14) envelopes then averaged 56.17 and 20.98 BPS and contained 92.5% and 49.2%, respectively. Band width itself contributes to these coverage differences. [Subgroup counts, widths and endpoint errors](../../../../raw/research/next-candle-range/btc-1m-approved-band-20261130/regimes.csv)

![Whole-candle coverage by current true range relative to Wilder ATR14](../../../../raw/research/next-candle-range/btc-1m-approved-band-20261130/coverage-by-current-range.png)

### Does slope improve the coordinates?

Hold each bar’s ATR(14) width fixed and shift the center by one bar of signed slope. Coverage went from 72.95% at zero drift to 69.02% with EMA10 slope and 70.63% with slope through 20 log closes. On EMA200, 3-, 18-, 42- and 84-close regression windows gave 72.75%, 72.79%, 72.77% and 72.86%. All six shifts increased mean absolute center error from the zero-drift baseline of 3.489 BPS. The 3-close EMA200 shift lowered mean endpoint error by only 0.002 BPS. These windows were compared on the same bars.

The earlier validation-selected ATR models forecast endpoint coordinates directly. The approved geometric multiplier changes the hand-built band, so the same fitted predictions can be scored against it. With ATR(14), mean endpoint error was 3.862 BPS for linear regression (ATR only), 3.818 for XGBoost (ATR, EMA10 slope and return), and 3.731 for median quantile regression (ATR and EMA10 slope). The ATR-only median scored 3.735. Median endpoints averaged 7.51 BPS apart and jointly contained 10.1% of candles. Placing the approved ATR width around that fitted median center yielded 73.02% coverage, close to the 72.95% achieved by centering on the close.

For uncertainty, the EMA10 quantile model’s 10th-percentile low to 90th-percentile high averaged 22.79 BPS wide and contained 79.92% of candles. Centering that exact same width on the previous close gave 79.94%. The ATR-only quantile envelope also contained 79.94% at 22.75 BPS. A separate symmetric baseline targeted 80% whole-candle containment on November 1–14. It selected ±1.250 ATR(14) and delivered 84.38% on November 15–28 at 25.68 BPS mean width. These figures describe the width/coverage tradeoff on this sample. Endpoint quantile levels alone do not set nominal whole-candle coverage.

**Study decision.** Carry close ± Wilder ATR(14) as the fixed-band control. On these dates ATR and the current candle’s relative size supplied information about the next range. Raw signed slope shifts and fitted centers contributed little to placing the band. Keep the BTC one-minute result scoped to the reviewed November period. Any rule combining ATR(1) with ATR(14) based on the observed subgroups would need a fresh evaluation period.

**Evidence.** The target dates were November 15–28, 2026 UTC on Binance USD-M BTCUSDT. Reused the same source archives, expanding validation folds and saved forecasts. Verified source hashes, minute continuity, ATR values, inclusive touch handling at price precision, and the November 16 14:31 candle coordinates against the approved chart. This is a matched re-analysis of the previously inspected holdout. The wider EMA200 lookback and centered-envelope comparisons are exploratory. [Reproduce scoring](../../../../raw/research/next-candle-range/btc-1m-approved-band-20261130/score_bands.py)

### Realized range drift in BPS

For a forecast made after candle `t` closes, let `M[t] = (H[t] + L[t]) / 2`. The realized midpoint `M[t+1]` becomes known after the target candle closes. Two measurements answer different questions about where to quote.

| Measurement | BPS calculation | Question |
|---|---|---|
| Midpoint offset from the prior close | `10,000 × (M[t+1] − C[t]) / C[t]` | Where did the center of the next range land relative to the price used to anchor the quotes? |
| Midpoint-to-midpoint drift | `10,000 × (M[t+1] − M[t]) / M[t]` | How far and in which direction did the center of the traded range move from one candle to the next? |

**BTCUSDT 1m, 16 November 2026.** The high and low each fell on every candle from 15:00 through 15:03 UTC. Midpoint-to-midpoint drift was −20.29, −14.62, −7.38 and −10.17 BPS, respectively. At 15:02 the midpoint fell from 64,960.75 to 64,912.80 USDT. The 15:01 candle had closed at 64,892.50, so the falling midpoint still landed **+3.13 BPS above the prior close**. [Source candles](../../../../raw/research/next-candle-range/btc-1m-approved-band-20261130/chart-bars.csv)

The interactive chart opens at 15:02 UTC. The top panel traces the high–low midpoint in price. The middle panel shows the low, midpoint and high as offsets from the prior close. The bottom panel compares midpoint-to-midpoint drift with one bar of slope measured through the prior close. Hover over a candle to align all three panels. [Interactive range-drift chart](../../../../raw/research/next-candle-range/btc-1m-approved-band-20261130/btc-range-drift-interactive.html)

**Reading the earlier results.** The endpoint models were scored on forecast lows and highs in common close-relative BPS coordinates. The earlier EMA10 directional check scored 48.1% against the next close-to-close move and 47.9% against the midpoint offset from the prior close. The following source comparison scores midpoint-to-midpoint drift directly. [Directional diagnostics](../../../../raw/research/next-candle-range/btc-1m-approved-band-20261130/direction.csv)

The earlier static figure uses the prior close as the reference in both lower panels. At 14:30 UTC its endpoints were −10.46 and +20.18 BPS and their midpoint offset was +4.86 BPS. [Static figure calculation](../../../../raw/research/next-candle-range/btc-1m-approved-band-20261130/range_drift_view.py)

![BTC one-minute candles with realized range coordinates and midpoint offset from the prior close](../../../../raw/research/next-candle-range/btc-1m-approved-band-20261130/btc-actual-range-drift-midpoint.png)

### Slope inputs for midpoint-to-midpoint drift

On the same 20,160 BTCUSDT one-minute target candles from November 15–28 UTC, changed only the EMA input price: close, HL2 (the high–low midpoint), or HLC3 (the average of high, low and close). The outcome in every case was the next HL2 midpoint’s displacement from the current HL2 midpoint. The width input in the earlier range study was ATR. Here each EMA used the existing three-observation centered regression on log EMA values through the completed source candle. Each projection applied one bar of slope to the current midpoint. Direction used the same 20,135 nonflat outcomes for every input, counting a neutral prediction on a moving candle as a miss. Center MAE used all 20,160 candles.

| EMA input | EMA10 direction | EMA10 center MAE (BPS) | EMA200 direction | EMA200 center MAE (BPS) |
|---|---:|---:|---:|---:|
| Close | 53.38% | 4.799 | 50.03% | 4.725 |
| HL2 | 49.90% | 4.978 | 49.32% | 4.735 |
| HLC3 | 51.00% | 4.915 | 49.57% | 4.732 |

In this reviewed period, the close-based EMA10 slope led the tested slopes on direction. Carrying the current midpoint forward gave 4.709 BPS center MAE. Using the current close as the next midpoint estimate gave 3.489 BPS and called the midpoint’s direction correctly on 74.93% of moving candles. This control uses the position of the close within the completed range, information already available when quoting. These results describe one-bar center projections on a previously inspected sample. Endpoint accuracy and whole-candle coverage for models trained with the new inputs are open. [Reproduce source comparison and controls](../../../../raw/research/next-candle-range/btc-1m-approved-band-20261130/midpoint_slopes.py)

### Close location and the next midpoint

On the reviewed November 15–28 block, the prior close called the next midpoint’s direction on **15,087 of 20,135 moving midpoints (74.93%)**. The call is up when the completed candle closes above its own high–low midpoint and down when it closes below. The target is the direction from that midpoint to the next candle’s midpoint. This score counts five neutral calls as misses and excludes 25 flat outcomes. Inspect the magnitude as well as the sign. At 15:02 UTC on November 16, the call was −10.51 BPS and the realized move was −7.38 BPS.

The linked chart uses the original 45-minute window, where the rule got 36 of 45 directions right. It also shows the full-period scores. The forecast selector includes unsmoothed two-observation log slopes through close, HL2, HLC3 and per-candle trade VWAP (quote volume divided by base volume). The EMA10 and EMA200 comparisons use three observations of log EMA and one bar of projected slope. All forecasts use completed source candles and appear at the target candle’s open time. [Interactive midpoint forecast comparison](../../../../raw/research/next-candle-range/btc-1m-approved-band-20261130/btc-midpoint-forecast-review.html) · [Reproduce forecast series and scores](../../../../raw/research/next-candle-range/btc-1m-approved-band-20261130/forecast_chart_data.py)

**Repeat the last realized midpoint move.** For midpoint `M[t] = (H[t] + L[t]) / 2`, use `10,000 × (M[t] − M[t−1]) / M[t−1]` BPS as the forecast of the next midpoint-to-midpoint move. The interactive comparison opens on this rule. It called 11,714 of 20,135 moving midpoints correctly (58.18%), including 31 of 45 in the chart window. Carrying the full move forward gave 5.646 BPS mean absolute midpoint error across all 20,160 minutes. Holding the last midpoint gave 4.709 BPS. At 15:02 UTC the prior move was −14.62 BPS and the realized move was −7.38 BPS. The earlier raw two-bar HL2 log slope gives the same directions by construction.

**Research follow-up.** Keep the close-location rule as a baseline when evaluating the candle-body and range-ratio features. Examine where it succeeds or misses by directional body fill and by current range relative to its prior Wilder baseline. Close location, body fill and range ratio measure different candle properties. Start slope comparisons at the shortest usable lookback (two completed observations) and work outward, varying the input smoothing and regression lookback independently. Compare volume-weighted prices directly. Slower EMAs remain candidates for a later blend. The incremental value of these features and blends remains open.

### Price and slope at the candle close

The price panel and both slope panels use the same candle-open timestamps. Read each slope after that candle closes. Values are signed log-regression slopes in BPS per one-minute bar. The middle panel compares EMA10 and EMA200 over three observations with the 20-close raw-price regression. The lower panel magnifies the EMA200 curves for all four lookbacks. At 14:36 UTC the EMA10 slope was +14.35 BPS/bar and the next closing price rose 23.84 BPS. At 14:38 the slope was still +13.68 and the next closing price fell 12.50 BPS.

![BTC 1m candle prices and contemporaneous slopes](../../../../raw/research/next-candle-range/btc-1m-approved-band-20261130/btc-price-and-slopes.png)

Across the same November 15–28 target minutes, the three-observation EMA10 slope sign matched the next close-to-close move 48.1% of the time and the next high–low center’s displacement from the current close 47.9%. Across all six slope specifications, the respective ranges were 48.1–49.5% and 47.9–50.2%. Excluding ties left 20,083 close moves and 20,132 center moves. An always-down call matched 50.7% of nonflat closing moves. An always-up call matched 50.9% of nonflat center moves. These are one-minute, unconditional sign comparisons over the previously reviewed fortnight. A conditional trajectory effect remains an open question. [Sampled candles](../../../../raw/research/next-candle-range/btc-1m-approved-band-20261130/chart-bars.csv) · [Directional diagnostics](../../../../raw/research/next-candle-range/btc-1m-approved-band-20261130/direction.csv) · [Reproduce plot and diagnostics](../../../../raw/research/next-candle-range/btc-1m-approved-band-20261130/slope_view.py)

### Dual ATR inputs, slope fit and acceleration

Reused the chronological BTC 1m folds and the reviewed November 15–28 block. Each model learned separate low and high offsets from the preceding close. ATR(1) and Wilder ATR(14) were separate features in BPS. The fixed reference band still spans ± one ATR. Linear regression, shallow XGBoost and linear quantile regression used the original hyperparameters. The earlier quantile model with ATR(14) and EMA10 slope had mean endpoint errors of 3.731 BPS for the median pair and 7.410 BPS for the wider pair (Q10 low, Q90 high). Their full widths averaged 7.51 and 22.79 BPS and their respective whole-candle coverage was 10.08% and 79.92%. Joint coverage is measured empirically.

**Dual ATR.** Median endpoint error fell from 3.735 BPS with ATR(14) alone to 3.713 with both ATRs. The paired gain occurred on all 14 days. XGBoost went from 3.854 to 3.830. The dual-ATR quantile envelope averaged 22.57 BPS wide, contained 79.22% of whole candles, and had outer endpoint error of 7.285 BPS. More precise endpoints came with slightly lower coverage than the ATR(14)-only envelope. [Forecast errors](../../../../raw/research/next-candle-range/btc-1m-fit-20261130/scores.csv) · [Quantile scores](../../../../raw/research/next-candle-range/btc-1m-fit-20261130/bands.csv)

**Library check.** The earlier pilot computed OLS slopes directly from log prices. In this audit we ran the repo’s actual lr_slope on full-history EMA_P arrays and compared identical trailing windows with centered OLS. Full-series library R² for EMA200 over three observations exceeded 1.001 on 13,078 of 20,160 scored bars. The maximum was 115.689. Direct squared Pearson correlation on those exact three log EMA observations was 0.991558. Invoking the library with just those three prices gave 0.993827. The 99th percentile absolute slope difference for this speed was 0.0215 BPS/bar. The evidence establishes history-dependent numerical error in this invocation; it does not quantify the behavior of every streaming caller. The model comparisons use centered OLS and independently checked R². [Window reproduction](../../../../raw/research/next-candle-range/btc-1m-fit-20261130/worst-window.json) · [All speed checks](../../../../raw/research/next-candle-range/btc-1m-fit-20261130/fit-audit.csv)

**Verified repair (2026-12-01).** The [shared log-price and signed-slope indicator](../../../../../mm_v04/backend/app/lib/indicators/momentum/slope.py) now fits each trailing window with centered least squares. On the saved EMA200/3 window, the full history and the three prices alone both give +0.025928 BPS/bar and R² 0.991558. Across the 20,160 scored BTC minutes at each of the eight audited speeds, the largest absolute differences from the study reference were below 2 × 10⁻¹⁵ for slope in BPS/bar and for R². Every full-history R² was within [0, 1]. The study already used the centered reference for its forecasts.

**Straightness and lag.** Corrected median trailing R² was 0.964 on EMA10/3, 0.998 on EMA200/3 and 0.391 on raw closes/20. In the high-fit EMA10 group (R² above the training 75th percentile of 0.9961), slope sign matched the next close 48.9% of the time across 3,999 nonflat observations. Across the whole block the same rate was 48.1%. EMA smoothness and a three-point lookback contribute to the high in-window fit. Over return offsets −20 through +1, EMA10 slope correlated most strongly with the preceding minute’s log return (0.557) and had correlation 0.017 with the next minute. The 20-close regression peaked nine minutes back (0.318), with 0.008 next minute. The mechanical overlap with past returns makes these descriptive alignment checks. [R² groups and direction](../../../../raw/research/next-candle-range/btc-1m-fit-20261130/fit-groups.csv) · [Lag profiles](../../../../raw/research/next-candle-range/btc-1m-fit-20261130/lag-profile.csv)

![Alignment with preceding and next returns and verified trailing fit](../../../../raw/research/next-candle-range/btc-1m-fit-20261130/lag-and-fit.png)

**Acceleration and multiple speeds.** Test EMA10 slope change over one bar and the three-point linear slope through signed EMA10 slopes (BPS/bar²). With both ATRs and EMA10 slope, median endpoint MAE was 3.7105 BPS. Adding the three-point acceleration gave 3.7100. A Carver-inspired equal-weight blend of EMA10, EMA50 and EMA200 slopes, all measured over three observations, first divided each speed by its training mean absolute slope. This blend with both ATRs gave 3.7106 for the median model. XGBoost improved endpoint MAE from 3.8302 with both ATRs to 3.8039 with the blend; width MAE improved from 3.7829 to 3.7029 while center MAE went from 3.4930 to 3.4967. The blend is a slope experiment with no EWMAC crossovers or published Carver multipliers. A learned combination of the three slopes and a combined fit/acceleration specification are also saved. These exploratory differences use the same previously inspected dates. [Daily paired errors](../../../../raw/research/next-candle-range/btc-1m-fit-20261130/daily.csv) · [Feature audit](../../../../raw/research/next-candle-range/btc-1m-fit-20261130/fit_audit.py) · [Reproduce models](../../../../raw/research/next-candle-range/btc-1m-fit-20261130/compare.py)

## BTC 1m pilot · 2026-11-30

Historical pilot using SMA(20) of high–low BPS. Use the ATR chart above for the current study definition.

**The current close was the better anchor. Carrying a full bar of signed slope into the next range worsened placement for all three slopes.** On 20,160 held-out minutes, the zero-drift forecast averaged 3.912 BPS absolute error across low and high. That rose to 4.315 with EMA10, 3.933 with EMA200 and 4.172 with the 20-log-close slope. The zero-drift midpoint anchor scored 5.015. All three fitted model families also favored the close after validation selected their features independently for each anchor. [Paired day-level comparisons](../../../../raw/research/next-candle-range/btc-1m-20261130/paired.csv)

**How much drift carried forward?** Across the 9,707 test minutes with positive EMA10 slope, the slope averaged +1.76 BPS/bar and the next high–low center averaged +0.20 BPS above the current close. Across the other 10,453 minutes, slope averaged −1.71 and the realized center averaged +0.01. In training, a +1 BPS/bar change in EMA10 slope at fixed range shifted the center of the linear endpoint forecasts by +0.040 BPS. The corresponding shift for the pair of median endpoint forecasts was −0.062 BPS. Either estimate is small relative to the baseline’s assumed +1. [Results by slope sign](../../../../raw/research/next-candle-range/btc-1m-20261130/by-slope-sign.csv)

**Model accuracy.** The validation-selected close-anchored models averaged 3.855 BPS per endpoint for linear regression (range alone), 3.811 for XGBoost (range, EMA10 slope and one-bar return), and 3.753 for linear quantile regression (range and EMA10 slope, median endpoints). The winning model’s low MAE was 3.660 BPS and high MAE was 3.847. Both endpoints landed within 5 BPS of their respective forecasts on 63.8% of bars. The range-only quantile model already scored 3.757 BPS. Adding EMA10 slope improved 12 of 14 days, for a mean gain of 0.0038 BPS. The XGBoost feature additions improved width MAE from 3.942 to 3.770, while center MAE went from 3.491 to 3.493. Model rankings here use absolute error, which favors fitting endpoint medians. [Validation selections](../../../../raw/research/next-candle-range/btc-1m-20261130/selection.csv) · [Endpoint, center and width scores](../../../../raw/research/next-candle-range/btc-1m-20261130/scores.csv)

**Quantile interpretation.** The median low and median high averaged 7.29 BPS apart. Only 9.4% of whole candles fit inside that point forecast. For the separate 10th–90th percentile endpoint bands, empirical coverage was 79.5% for the low and 78.4% for the high, at mean widths of 11.18 and 11.17 BPS respectively. The outer envelope from the 10th-percentile low to the 90th-percentile high contained the whole candle 78.7% of the time and averaged 22.37 BPS wide. Unconditional historical endpoint quantiles yielded a 13.70 BPS envelope with 53.1% containment. Range-conditioned bands adapted to this period. The close-anchored, range-only quantile model had similar coverage and width to the version with EMA10 slope. [Coverage, widths, quantile crossings and pinball losses](../../../../raw/research/next-candle-range/btc-1m-20261130/bands.csv)

### Inspect the forecasts

The chart window was fixed before scoring. Each pair of colored ticks belongs to the candle beside it and was forecast from the preceding close. The lower panel places each signed slope on the same scale as the observed shift in the next candle’s center.

![BTC one-minute candles with endpoint forecasts and actual center shifts](../../../../raw/research/next-candle-range/btc-1m-20261130/overlay.png)

Two consecutive bars illustrate the anchor choice. At 14:30 UTC, the prior midpoint sat 3.11 BPS above the prior close. Using it shifted the zero-drift forecast closer to the realized high and farther from the low. At 14:31 the prior midpoint was 15.33 BPS above the close. Its forecast placed even the low above the close (+7.83 BPS), while the actual low printed just below it (−0.84 BPS). Inspect the same timestamps in the [bar-level holdout forecasts](../../../../raw/research/next-candle-range/btc-1m-20261130/holdout.csv.gz).

### Data and reproducibility

- Fresh Binance USD-M BTCUSDT perpetual trade-price klines, 1m, September 1 through November 28, 2026 UTC inclusive. Verified all 30 archives against Binance SHA-256 checksums and all 128,160 candles for one-minute continuity, unique timestamps, valid OHLC and completed close times. [Source URLs and hashes](../../../../raw/research/next-candle-range/btc-1m-20261130/sources.json)
- September 1 supplied 1,440 warmup bars. Target timestamps denote the **next** candle’s open. The expanding validation weeks were November 1–7 and 8–14. Features were selected per anchor and family by average validation endpoint MAE. Models were refit on 106,560 labeled minutes through November 14 and scored on November 15–28. All variants used identical rows, and training labels were complete at each forecast boundary. Champion comparisons use locked validation selections. Other grid entries are exploratory.
- Features were the trailing mean of 20 high–low ranges in BPS of their opens, 3-observation slopes of log EMA10 and EMA200, the 20-observation regression through log closes, and the latest close-to-close log return. Both forecast and realized coordinates use the preceding close as their common BPS denominator. The midpoint variants fit targets relative to the midpoint and translate back for scoring. Historical inputs use completed candles through the forecast close.
- Linear and XGBoost point models used squared-error fits. Quantile regression fit a linear function for each endpoint with smoothed pinball loss (0.001 BPS smoothing). XGBoost 3.1.2 used depth 3 and 100 trees. Scores preserve raw endpoint ordering. Python 3.11, NumPy 2.3.3, pandas 2.3.2, SciPy 1.16.3, scikit-learn 1.7.2 and Matplotlib 3.10.8. With these dependencies available, run the source fetcher, pilot and review scripts in order. The saved replay bundle includes the original archives. [Fetch](../../../../raw/research/next-candle-range/btc-1m-20261130/fetch.py) · [Fit and score](../../../../raw/research/next-candle-range/btc-1m-20261130/pilot.py) · [Audit and chart](../../../../raw/research/next-candle-range/btc-1m-20261130/review.py)
- This was an offline supervised forecast study. Its evidence identifier is the dated bundle `btc-1m-20261130`. Backtest strategy metrics and trading run IDs do not apply.

**Interpretation for review.** Keep the close-anchored, zero-drift and fitted range-only controls for the next slope comparison. On this two-week BTC sample, full slope projection overshot, and most of the median model’s gain was available from range alone. Review the overlay before testing the longer EMA200 lookbacks. Reserve a fresh time block for confirmation if this readout informs feature selection. Longer forecast horizons remain deferred.
