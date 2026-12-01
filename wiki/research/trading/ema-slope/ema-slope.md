# EMA slope study

Status: draft

Parked on 2026-11-28. This study records how the EMA200 slope measured broad turns, chop and profit giveback, and how the proposed scale-outs behaved on BTC and ETH 4H. The strategy-specific profit-capture experiments and saved runs live in [[research/trading/emac-cross-10-200/emac-cross-10-200#From plain EMAC to slope-based profit capture — 2026-11-28]].

## BTC 4H window comparison

The figure uses the 2,172 scored closes from BTC run `d66aea8d-86c4-4322-8fc3-53a53d0994dc`. Each row shows the same EMA200. Color indicates the sign of the trailing regression slope of log EMA at that close. The bottom panel shows slope magnitude in basis points per four-hour bar. All windows use only data available at the close.

![BTC EMA200 colored by trailing slope with the four slope series below](btc-ema200-slope-windows.png)

The 3-, 18-, 42- and 84-close windows changed sign 50, 18, 14 and 12 times on these dates. The 42-close estimate retained the small March turn. In October it turned down on the 19th, back up on the 22nd, and down again on the 25th. The 84-close estimate made a single downward turn on the 26th. The 42-close window was a visual candidate for broad tilt. The existing profit-capture research used the 3-close window to measure sharp extensions. Trading performance for the longer windows remains untested.

## What the slope measured

On a 4H chart, the three-close regression measures eight hours from first close to last. In basis points per bar it equals `10,000 × ln(EMA200[t] / EMA200[t−2]) / 2`. The one-close EMA update equals `(2 / 201) × (close − previous EMA200)`. That explains how a smooth EMA can produce a jagged slope panel. A widening price gap steepens the line and a narrowing gap flattens it while the EMA can still be rising. The longer windows above address broad tilt. The execution experiments below used three closes.

## Open profit, giveback and chop

Across the 2,172 BTC 4H baseline closes, the correlation between **absolute** one-bar EMA200 slope and open P&L was +0.819. Absolute three-close slope gave +0.820. The signed three-close slope gave −0.320 because profitable extensions occurred in both directions. Signing slope by the current position direction gave +0.811. The signed three-close slope also correlated +0.985 with the raw EMAC forecast and +0.921 with its processed forecast. These are same-close associations on the vanilla position path. Peak timing and executable profit require a separate comparison.

The four marked months illustrate why the research tracked cumulative realized, per-candle realized and open P&L together. Starting at each month’s peak open P&L, follow the position through its next change of side, or through the last scored close in November. Values below are USD thousands. The equity giveback equals peak open P&L less subsequent realized P&L and remaining open P&L, to rounding.

| BTC move | Peak open | Realized after peak | Open at endpoint | Equity giveback |
|---|---:|---:|---:|---:|
| February short | 57.8 | 32.4 | 0.0 | 25.4 |
| June short | 69.7 | 45.6 | 0.0 | 24.1 |
| August long | 56.3 | 41.2 | 0.0 | 15.1 |
| November short | 156.3 | 45.8 | 66.8 | 43.7 |

The orange-box observation concerned small absolute slope and repeated price/EMA200 crosses. Twelve of the 20 worst realized candles occurred within two bars of a cross. The worst followed eight crosses in 100 bars, with a 14-bar mean completed gap. The completed-gap mean can stay low while the current gap grows. Read it alongside bars since the last cross. A diagnostic haircut used a 75% maximum size reduction, a 12-bar penalty half-life and a flatness penalty tapering to zero at the 20th percentile of absolute slope. Its chart reused baseline fills. Its trading benefit remains untested. [BTC candle data with crosses, positions and P&L](../../../../raw/research/ema-slope/btc-cross-and-pnl.csv)

## Scaling the same raw slope

- **Min-max and percentile.** The corrected chart used the repo min-max processor with a 252-bar lookback, and the signed trailing percentile rank of absolute slope over 252 bars including the current close. Both are bounded at ±1. A modest positive turn can reach the top of its recent range, so the chart magnified some small moves and flattened successive record spikes. The earlier position-signed custom chart and its `marked-moves.csv` first hits were superseded. [Corrected BTC scores](../../../../raw/research/ema-slope/scores.csv)
- **Signal statistics.** The 200-bar signed statistics included mean, population standard deviation and one- and two-standard-deviation bands. Correlation with raw signed slope on BTC was 0.571 for the centered Z-score, 0.929 for PERCENT (slope divided by twice its 200-bar standard deviation), and 0.917 for STDDEV (slope divided by twice its 100-bar EW dispersion). Clipping was disabled for these two scalers. [BTC signal statistics](../../../../raw/research/ema-slope/signal-stats.csv)
- **Return volatility.** Divide three-close log slope by the prior bar’s 200-span EW standard deviation of 4H log returns, then multiply by √201. This produces a dimensionless Z-like score with an approximate EMA noise scale. Smooth compression uses `b = z / √(1 + z²)`. It preserves sign and ordering and progressively compresses the tails. A bounded reading of 0.94 expresses an amplitude on the compressed scale. Favorable score magnitudes of 80, 85, 90 and 94 correspond to |Z| of 1.333, 1.614, 2.065 and 2.755. Z = 2.7 maps to 93.77.
- **Signal extension.** All three variants used a 200 lookback and the helper’s signed `extension_value`. Symmetric divides slope by the mean of absolute slope plus twice its standard deviation. Asymmetric divides by the magnitude of the corresponding positive or negative two-standard-deviation band using sign-specific history. Decomposed uses the corresponding band built from same-sign observations in the prior 200 bars. A ratio of +1 or −1 reaches that method’s band. ETH’s largest decomposed ratio was +7.88 with only four prior observations on that side.

On closes where all five measures were finite, correlation with raw signed slope was as follows. This measures shape preservation. Execution value was assessed in the saved runs below.

| Measure | BTC | ETH |
|---|---:|---:|
| Return-volatility Z | 0.987 | 0.984 |
| Smoothly compressed Z | 0.935 | 0.927 |
| Symmetric extension | 0.930 | 0.913 |
| Asymmetric extension | 0.641 | 0.628 |
| Decomposed extension | 0.820 | 0.814 |

The BTC unbounded Z peak fell within one 4H candle of the raw absolute slope peak in each marked month. The original BTC/ETH plots also show both raw signed extension bands. The ETH price diagnostic used candles from run `f6e98238-b0ff-48d2-adde-5adbf447969b`. [BTC volatility and extension series](../../../../raw/research/ema-slope/BTC-vol-extensions.csv) · [ETH volatility and extension series](../../../../raw/research/ema-slope/ETH-vol-extensions.csv)

## What the EMAC exit replays established

An early chart comparison used the first retreat inside the **symmetric raw-slope extension band**. Relative to exiting on the first favorable Z of 2.7, it helped the August long, was close in June, and gave back equity in February and November on baseline holdings. The subsequent online tests used **compressed return-volatility Z** for their 90–94 band.

- **BTC first fit.** The dedicated vanilla control matched Example’s closing equity on every bar. Flattening on the first favorable Z of 2.7 captured four extensions. Moving to 94 in bounded units moved only the August exit, by one candle. Both thresholds were selected on these BTC dates. Control `55c6d631-99d7-4372-82d2-86d8cf3ad80e`, Z 2.7 `1249fdb1-061f-4c47-9d47-d5dcda1d56e2`, bounded 94 `0a4b4703-3f2f-49a9-b3b8-47cad50c333f`.
- **BTC scale-out and retreat.** Tested 1% of band-entry inventory per new 0.04 score points from 90 to 94, and 1% per qualifying close. Each retained a full exit at 94 and same-side lockout until an opposite forecast. February and November dipped to 89.44 and 89.90 before reaching 94. A first-close retreat below 90 cleared both positions early. Holding through the dip improved all three matched schedules, including the no-trim control. Per-close retained more exposure than the ladder. All four episodes eventually reached 94. The common maximum drawdown occurred before the variants diverged. Per-close with retreat `32ff2282-41d5-46fb-b2c6-4fe9901e8963`, without retreat `31d88229-1f62-4bff-8877-c5d32b1d8e14`.
- **ETH transfer.** On the original ETH 4H dates, three of four armed episodes reached 94. November peaked at 92.74. The 85 retreat cleared the short at 84.66 after nine trims, realizing $93,942 on the exit candle. At sample end this left $91,431 more realized and $4,911 less total equity than holding. The 80 retreat matched no retreat on every equity close. The 90 retreat closed two trends that subsequently reached 94. Per-close at 85 `b5565ade-12dd-4c9c-ba53-a50ce7b0504f`, at 80 `761a4cb2-d49e-40a8-b8b5-ac63c83de5fe`.

The recorded decision was to retain 90 as the arm, retire 90 as a retreat exit and keep 85 provisional. One ETH episode distinguishes 85 from 80 on dates shared with BTC. Pairing the scale-out with full accumulation and 10% distribution remains an untested idea. The standalone slope study is parked. The full comparison run IDs, settings and chronology are in [[research/trading/emac-cross-10-200/emac-cross-10-200#From plain EMAC to slope-based profit capture — 2026-11-28]].
