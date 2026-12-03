# ADX-Based Strategies

Status: draft

Started 2026-12-01.

Research on strategies that use signed ADX for direction, including how lookback, smoothing, and neutral periods interact with timeframe and execution. The first evidence comes from [[research/trading/opposite_bid_trend/opposite-bid-trend#Dynamic|Opposite Bid Trend]], where processed ADX selected the side and fixed-fraction rules managed inventory. A neutral signal targeted flat.

## Preliminary Opposite Bid Trend evidence

All ten saved runs below used rolling-window ADX. The current Opposite Bid Trend implementation seeds the indicator from the initial candle window and carries smoothing state forward per asset and interval. Matched replays with the saved settings and scored dates are pending. Compare signal direction, neutral periods, exits, and turnover alongside net return, Sharpe, and drawdown. [[research/trading/opposite_bid_trend/opposite-bid-trend#Stateful ADX replay pending — 2026-12-01|Stateful replay notes]]

- **BTC and ETH 1H, October 31 to November 20 exclusive.** Both ran short or flat and finished profitable after simulated costs. The shared setup used 100-bar ADX and 100-bar RMA smoothing, 20%-of-cap adds, a 20 bps extra profit buffer, and a 40% Centered volatility target. BTC `0fe377cd-7ed1-4ab5-ab77-0d76cb4313ba`, ETH `6bdcbe48-c8e8-4b49-a44a-c9a4b234f78c`. [[research/trading/opposite_bid_trend/opposite-bid-trend#BTC and ETH short references|Short-window settings]]
- **BTC, ETH, and HYPE 1H, October 1 to November 20 exclusive.** All three finished profitable after simulated costs with weekly sizing, 10%-of-cap adds, and full profit exits. HYPE led on net return and used 14-bar RMA smoothing while BTC and ETH used 50. BTC `32ad0ecf-7d82-4624-b984-5426f1de9817`, ETH `83935537-3c52-4739-930a-ec000fb367f6`, HYPE `f0cae01c-2174-4c06-b0e1-5bef1b287ba5`. Earlier HYPE run `d7cfc05b-32d8-44d8-93b4-08a7ac9e0723` also finished profitable and repeatedly entered the neutral band. Its smoothing, sizing, and exit fractions differed from the weekly reference. [[research/trading/opposite_bid_trend/opposite-bid-trend#Hourly ADX — profitable on all three assets|Hourly comparisons]]
- **ETH 1H and 30m, July–November 2026.** The profitable 1H run `e188ed5e-7d01-481a-b218-ae80e73eba1c` used 200/200 RMA and 10% adds and distributions. Applying those settings to 30m over the same dates yielded a net loss in `a89929a2-9789-4e02-b726-25ab528918f4`.
- **ETH 30m, September–November 2026.** At 1% adds and distributions, 500/500 RMA (`ec12686a-bdfc-4a43-98db-e3124c4a0c26`) improved net return and Sharpe and reduced drawdown versus 400/400 (`94f56e97-3080-467e-a774-412416f1747d`). The two runs held clip sizes fixed, so the independent effect of smaller clips remains open. [[research/trading/opposite_bid_trend/opposite-bid-trend#ETH ADX and timeframe tuning — 2026-12-01|ETH timeframe comparisons]]
- **ETH 4H.** Destin reported a favorable ADX run. The saved run ID is still open.

## Standalone Custom ADX

### ETH 1H with volatility-normalized ADX

Saved run `2786d8cc-b8a5-4a15-ba26-35cf4cf6389d` used `custom_adx` with direct forecast-to-position sizing. It scored 2,928 Binance USD-M ETHUSDT hourly candles from August 1 to December 1, 2026 (UTC, end exclusive), with 501 warmup bars and 5 bps each for fees and modeled slippage.

The forecast used `S_A` (signed strength × agreement), 200-bar ADX and 200-bar RMA smoothing, Centered 35/200 volatility normalization, absolute scaling with a 0.5 scalar, clipping, and no signal buffer. Sizing used a 20% Centered volatility target, reduce-only RMS volatility adjustment, weekly sizing refresh, compounding from booked P&L, and a zero rebalance buffer.

The run earned a positive return after simulated costs and retained both the regular and volatility-normalized processed signals. The normalized forecast drove trading. This provides a direct-sizing reference for ADX. A matched comparison would be needed to isolate the effects of volatility normalization or Opposite Bid execution.

## Additional ADX strategy ideas
