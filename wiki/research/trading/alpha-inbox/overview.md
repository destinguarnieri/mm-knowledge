# Alpha Inbox

Purpose: capture potentially valuable trading ideas without interrupting funded research. An inbox entry is not a research project, commitment, or Linear task.

## Capture rules

- Capture in under 90 seconds.
- Title and observation are the only required fields.
- Screenshots, TradingView links, and rough thoughts are welcome.
- Do not begin researching while capturing.
- Return to the current primary after capture.
- Ideas enter the Research Board only after an explicit audition decision.
- Raw ideas never go directly into Linear.

## Inbox

### AI-20261024-01 — Candle close location reversal

- **Captured:** 2026-10-24
- **Status:** inbox; untested
- **Formula:** `ls_10/90(mult(div(minus(low,close),minus(high,low)),div(open,close)))`
- **Reproduce:** score = `(low-close)/(high-low) * (open/close)`. At each timestamp, short scores strictly below the cross-sectional 10th percentile, long scores strictly above the 90th, otherwise flat (`-1/+1/0`). Original Python replaces infinities with NaN, aligns to a supplied timestamp index, then forward-fills scores before ranking.
- **Observation:** tends to buy closes near the candle low and sell closes near the high; open/close scales the negative score. Rankings are across instruments, not historical percentiles.
- **Pickup:** choose universe/timeframe and a nonempty index; review zero ranges and stale forward-filled scores. Use completed candles and causally available execution prices. Source: user-provided Python in chat.

### AI-20261024-02 — Smoothed volatility adjusted return reversal

- **Captured:** 2026-10-24
- **Status:** inbox; untested interpretation
- **Formula:** `ls_10/90(neg(mean_5(csrank(div(logret_5(),volatility_12())))))`
- **Reproduce (assumed operators):** compute 5-bar log return divided by 12-bar volatility; rank across instruments each timestamp; take each instrument’s trailing 5-bar mean rank; negate; apply the same strict 10th/90th-percentile short/long rule as above.
- **Observation:** assuming ascending ranks, buys persistently low-ranked volatility-adjusted losers and shorts high-ranked winners. Average ranks first, then negate; do not average raw ratios before ranking.
- **Pickup:** confirm log-return and volatility definitions, rank direction/ties, rolling warmup/NaN rules, universe, timeframe, and causal execution timing. Windows count bars, not necessarily days. Source: user-provided expression; operator implementation not supplied.

### AI-20261124-01 — Aggregated taker flow

- **Captured:** 2026-11-24
- **Status:** inbox; untested
- **Observation:** Aggregated taker flow across venues, shown over 1m, 5m, 15m, and 1h windows, with a 1h breakdown by USD order size. Saved for later consideration at Destin's request.
- **Screenshot detail:** “ALL VENUES” taker-flow readouts: 1m 39%, 5m 47%, 15m 41%, 1h 41%. Order-size share of volume: <25K 28%, 25K–100K 24%, 100K–500K 25%, ≥500K 23%.
- **Source context:** User-provided screenshot; asset, source platform, venue coverage, and the exact definition of the taker-flow percentages are unspecified.
- **Evidence:** Original screenshot preserved below.

![Aggregated taker flow across all venues and 1h order-size volume shares](../../../../raw/research/alpha-inbox/2026-11-24-aggregated-taker-flow.png)

### AI-20261125-01 — Residual momentum

- **Captured:** 2026-11-25
- **Status:** inbox; untested
- **Observation:** Rank the top 25 Hyperliquid perpetuals on residual momentum every Monday. Regress each coin’s daily returns on BTC over 60 days, strip out the beta, sum what remains over 15 days, and divide by 30-day volatility.
- **Trade expression:** Long the top fifth only (5 of 25).
- **Timing constraint:** The ranking reads only daily closes from before entry.
- **Source:** Destin's idea supplied in chat.
- **Pickup:** Define how the top 25 are selected, regression/intercept and residual construction, whether volatility uses raw or residual returns, and Monday entry time/timezone, weighting, and exit rules before testing.

### AI-20261125-02 — Trade intensity

- **Captured:** 2026-11-25
- **Status:** inbox; untested
- **Observation:** Estimates how traded volume varies with distance from the midprice. Listens to order-book trade events, matches each trade to the latest recorded midprice strictly before it, and groups traded amounts by absolute price distance over a rolling sample buffer (default 30 populated timestamp buckets). Fits `volume(distance) = alpha * exp(-kappa * distance)`: alpha sets the fitted volume level at zero distance; kappa controls how quickly it falls with distance. Outputs both parameters and retains the previous values when fitting fails.
- **Interpretation:** A volume-versus-distance feature that could inform quoting research. This implementation pools both sides and fits summed trade amounts, without normalizing by elapsed time; it does not directly measure trades per second or provide a directional trading rule.
- **Documentation:** [QuantPyLib intensity](https://quantpylib.hangukquant.com/hft/stats/?h=intensity#quantpylib.hft.stats.intensity), signature `intensity(lob_timestamps, lob_mids, trades, alpha_0=0, kappa_0=0)`. The description supplied by Destin uses historical LOB timestamps, midprices, and trades to fit `A = alpha * exp(-kappa * delta)`, where A is trade amount, alpha is scale, kappa is decay rate, and delta is distance from midprice. It associates larger kappa with higher liquidity and tighter spreads; retain this as the source's interpretation, not a validated trading claim.
- **Source:** Destin supplied the documentation-to-code reference: [Hummingbot trading_intensity.pyx at commit f111d1c](https://github.com/hummingbot/hummingbot/blob/f111d1c90de9189ee4e2de3f7e7c56d8f6f2b1cf/hummingbot/strategy/__utils__/trailing_indicators/trading_intensity.pyx#L28). The saved implementation is Cython (`cdef`/`cimport`, C++ build directives) with Hummingbot dependencies; QuantPyLib's function signature is separate from this event-driven class interface. Original paste, including its title, preserved unchanged as text.
- **File:** [Trade intensity source](../../../../raw/research/alpha-inbox/2026-11-25-trade-intensity-source.txt).

### AI-20261129-01 — Orderbook breakout

- **Status:** Untested observation
- **Observation:** For much of the 5-minute chart, green bids sat just below price and red asks just above it. When price broke below the green band, it snapped lower in one large candle. The next several candles traded below the old band.
- **Trade idea:** Look for an aggressive entry in the direction of the break as price leaves the band. The screenshot shows the short side.

![Five-minute order book heatmap showing price breaking below the green bid band](../../../../raw/research/alpha-inbox/2026-11-29-orderbook-breakout.png)

### AI-20261129-02 — VD divergence

- **Status:** Untested hypothesis
- **Observation:** Volume delta (VD) is buyer-initiated volume minus seller-initiated volume within one candle. Divergence occurs when that candle closes red with positive VD or green with negative VD.
- **Prediction:** This disagreement on a completed candle predicts the next candle’s return. Whether that return tends to follow the sign of VD or the direction of the price candle is open.

![Hyperliquid Delta Volume histogram showing per-candle VD](../../../../raw/research/alpha-inbox/2026-11-29-vd-divergence.png)

### AI-20261208-01 — Feature-to-portfolio pipeline (vol-scaled weights vs ridge + constrained MVO)

- **Captured:** 2026-12-08
- **Status:** inbox; untested
- **Observation:** Whiteboard sketch from an X discussion laying out two ways to move from features to portfolio weights on a 1–7d return horizon: direct volatility-scaled feature-to-weight heuristics (`Features -> Weight`) versus a structured expected-return and portfolio-optimization pipeline (`Signals -> E[r] -> optimizer`, with end-to-end optimization also noted).
- **Whiteboard concepts:**
  - **Direct feature-to-weight heuristics:** Compute `w = rank(feature) / vol` per feature and average across features (`w_meta = mean(w)`). Also contrasts `w = signal / vol` (using 7-day vol) with `w = signal / vol^2` when `signal = 7 day return` (diagonal mean-variance scaling when the signal is in return units).
  - **Alpha + risk model pipeline:** `Alpha model (expected returns for each feature) -> Ridge optimization` combined with `Risk factor model -> covariance`, feeding into `MVO optimization with constraints -> final positions for execution`.
  - **Example convex optimizer:** `Max return - lambda * sum(w^2)` subject to `vol < 10%`, `w <= 2% (INSURANCE)` (single-asset cap), and `factor exposure < 2%`.
- **Why it might work:** Separates signal combination (ridge shrinkage across features) from risk control (covariance, vol cap, concentration cap, factor neutrality), while giving a simple vol-scaled rank-ensemble baseline (`w_meta`) to test whether full covariance + constrained MVO improves net after-cost performance.
- **Source context:** Third-party Excalidraw whiteboard from X; universe, asset class, rebalance cadence, exact ridge target/formulation, signed vs absolute weight/factor bounds, and turnover/cost terms are unspecified.
- **Pickup:** If auditioned later, specify universe, rebalance cadence vs 1–7d horizon, causal feature/vol/covariance definitions, turnover/transaction-cost penalty, and compare the simple `w_meta` baseline against ridge + constrained MVO out of sample after costs.
- **Evidence:** Original whiteboard preserved below.

![Feature-to-portfolio whiteboard comparing direct vol-scaled weights, convex optimizer constraints, and alpha/risk-model MVO pipeline](../../../../raw/research/alpha-inbox/Feature_Pipeline.jpeg)

### AI-YYYYMMDD-01 — Short descriptive name

- **Captured:** YYYY-MM-DD
- **Status:** inbox
- **Observation:** What did I see?
- **Market/timeframe:** Optional
- **Why it might work:** Optional rough mechanism
- **Trade expression:** Optional entry/exit/direction thought
- **Evidence:** Screenshot, TradingView link, or note
- **Related work:** Existing strategy, signal, or component if obvious
- **Time-sensitive:** no / yes — explain why

## Audition queue

Ideas selected for one bounded investigation.

### AI-20260813-01 — EMA-200 trend side and opposite-candle forward response

- **Captured:** 2026-08-13
- **Status:** audition pending
- **Source framing:** Destin proposed one event study with two parts and two claims. Both claims remain hypotheses until measured; no run IDs or results are attached yet.
- **Related work:** [[trading/catalog_v1|Trading Catalog]] `200 EMA` and `Opposite Only`; [[research/trading/emac-cross-10-200/emac-cross-10-200|EMA 10/200 Research]]; [[research/trading/ema_px_trend/codification|EMA/PX Trend Codification]]. This study isolates price relative to the 200-period EMA and does not require a 10/200 cross.
- **Portable trend-state definition:** on closed candle `t`, `close_t > EMA200_t` is the long trend state and `close_t < EMA200_t` is the short trend state. Equality handling, EMA price source, warmup, and whether the causal EMA value includes candle `t` must be frozen before measurement.
- **Part 1 — next-candle direction:** test whether the 200-EMA trend state changes the probability of candle `t+1` direction.
  - Long-side claim: when price is over the 200 EMA, candle `t+1` is more likely to close up than down.
  - Short-side inverse: when price is under the 200 EMA, candle `t+1` is more likely to close down than up.
  - Primary comparison: conditional direction probability versus the asset/timeframe's unconditional candle-direction base rate, not only versus `50%`.
- **Part 2 — opposite-candle forward return:** condition on a candle whose direction opposes the EMA trend state, then measure signed forward return over prespecified horizons `n`.
  - Long event: price is over the 200 EMA and candle `t` is down; enter long after the event is observable and test whether signed forward return is positive over horizon `n`.
  - Short event: price is under the 200 EMA and candle `t` is up; enter short after the event is observable and test whether signed forward return is positive over horizon `n`.
  - Keep gross signal validity separate from executable, after-cost monetization. Freeze entry timing (`close_t` with a feasible fill model versus `open_{t+1}`), exit mark, overlapping-event treatment, and realistic/stress costs before any trading claim.
- **Leading hypothesis:** a persistent long-term trend creates directional drift, while an opposite candle offers a temporary price concession before continuation.
- **Credible alternatives / nulls:** the effect is only the unconditional drift or candle imbalance of the asset/timeframe; opposite candles mean-revert regardless of EMA side; apparent edge comes from volatility/regime selection, overlapping horizons, or same-close leakage; the gross response exists but is too small or unstable to transact after costs.
- **Decision needed:** determine separately whether EMA side contains next-candle directional information and whether the opposite-candle condition adds positive signed forward response beyond trend state alone.
- **Cheapest useful test:** preregister one liquid asset/venue/timeframe development fixture; report both conditional probabilities and complements for Part 1; for Part 2 compare opposite candles with all candles in the same EMA state, same-direction candles, and a matched/null baseline across a small fixed horizon set. Preserve a disjoint untouched validation window before any expansion or parameter choice.
- **What would strengthen it:** both sides reproduce with economically meaningful lift over their conditional baselines, forward-return distributions remain favorable across adjacent horizons, and the result survives causal timing, non-overlapping/cluster-aware inference, validation, and realistic costs.
- **What would weaken or falsify it:** one-sided or regime-local results, no lift over base rates, disappearance under causal entry timing or independence controls, unstable horizon sign, or after-cost economics that reject the proposed transaction mapping while leaving only descriptive trend evidence.
- **Audition outcome:** pending. Required design inputs before execution: deployment market/venue, timeframe(s), EMA source convention, fixed horizon set, entry timing, data splits, and cost regimes.

### AI-YYYYMMDD-01 — Name

- **Decision needed:** What would the audition determine?
- **Cheapest useful test:** Smallest evidence capable of changing our view
- **What it could displace or improve:** Current candidate/component
- **Audition outcome:** pending

## Processed

Move reviewed ideas here with one outcome:

- **Promoted:** Added to the Research Board
- **Merged:** Belongs inside an existing candidate or mechanism
- **Incubating:** Worth retaining, but not worth research capacity now
- **Closed:** No longer worth retaining, with a one-line reason
