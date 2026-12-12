# Range-band confirmation: multi-slice, top-10 perps and timeframe ladder

Status: in progress

Recorded 2026-12-06. Confirmation study testing whether Part 1’s BTC 1m containment findings (`72.95%` for `Close ± Wilder ATR(14)` and `~80%` for outer quantiles / calibrated bands) generalize across a full year of non-overlapping slices, the top-10 crypto perpetuals by market cap, and the full timeframe ladder from `1m` through `1d`.

## Walk-forward design and Part 1 parity

A shared, venue-agnostic evaluation harness ([sources.py](data/range-band-confirmation-20261206/sources.py), [bands.py](data/range-band-confirmation-20261206/bands.py), [walkforward.py](data/range-band-confirmation-20261206/walkforward.py)) loads SHA-256 checksum-verified Binance USD-M kline archives, validates OHLC sanity and timestamp cadence, marks contiguous `t → t+1` transitions (`is_contiguous_next`), computes Wilder `ATR(1)` and `ATR(14)` via Money Machine’s `ATR_P`, and fits all models strictly on preceding completed bars.

**Part 1 parity gate (BTCUSDT 1m, 2026-11-15..2026-11-28, 20,160 bars).** Before running new slices, the harness reproduced the approved Part 1 numbers to the decimal: `fixed_atr14` `72.9514%` (width `20.54` bps), `fixed_atr1` `63.5466%`, `q10_q90_atr14` `79.9405%` (width `22.75` bps), `q10_q90_atr14_centered` `79.9206%`, `calibrated_sym_atr14` `84.3800%` (`k = 1.250`), and `q50_atr14` median endpoint MAE `3.735` bps.

**Walk-forward schedule (exact `60:14` = `4.29:1` rolling train-to-test ratio across every timeframe).** Slices are aligned backward from `2026-11-29 00:00 UTC`, so 1m Slice 26 coincides exactly with Part 1’s `2026-11-15..2026-11-28` holdout:

| Timeframe | Archive span | Train window | Test slice | Slices | Test bars / asset |
|---|---|---:|---:|---:|---:|
| `1m` | `2025-09 .. 2026-11` | 60 d | 14 d | 26 | 524,160 |
| `5m` | `2025-09 .. 2026-11` | 60 d | 14 d | 26 | 104,832 |
| `15m` | `2023-08 .. 2026-11` | 120 d | 28 d | 36 | 96,768 |
| `30m` | `2022-09 .. 2026-11` | 120 d | 28 d | 48 | 64,512 |
| `1h` | `2022-01 .. 2026-11` | 240 d | 56 d | 26 | 34,944 |
| `4h` | `2022-01 .. 2026-11` | 360 d | 84 d | 17 | 8,568 |
| `1d` | `2020-09 .. 2026-11` | 720 d | 168 d | 9 | 1,512 |

Every run evaluates the approved `Close ± ATR(14)` control alongside all three `~80%` candidates (`q10_q90_atr14`, its close-centered width control `q10_q90_atr14_centered`, and rolling `calibrated_sym_atr14` `Close ± k × ATR(14)`), plus `q10_q90_dual_atr` (`ATR(1)` + `ATR(14)`), `fixed_atr1`, and `q50_atr14`, with a 4-bucket `ATR(1)/ATR(14)` regime breakdown (`≤0.5×`, `0.5–1×`, `1–2×`, `>2×`).

## Stage 1 · BTC 1m multi-slice confirmation

Across 26 contiguous 14-day slices (`2025-11-30` .. `2026-11-28`, 524,160 candles, 0 gaps):

- **`Close ± ATR(14)` averaged 69.31% (`67.24%–72.95%`, slice std `1.57 pp`)** at `13.14` bps mean width (`2.00×` actual H–L of `6.57` bps). Part 1’s `72.95%` on Nov 15–28 was the single highest fortnight of the entire year.
- **`Q10/Q90 (ATR14)` held 80.31% (`78.48%–81.65%`, std `0.88 pp`)** at `15.49` bps width (`2.36×` actual H–L). Re-centering that exact width on `C[t]` gave `80.31%` (`std 0.88 pp`), confirming that on 1m the gain comes from the affine width (`intercept + slope × ATR14`) rather than center shift.
- **`Calibrated k × ATR(14)` averaged 79.98%** (`k_median = 1.240`, range `1.187–1.300`), but was noisier across slices (`76.29%–85.12%`, std `2.24 pp`) and wider (`16.40` bps) than `Q10/Q90`.
- **Regime shock discovery (`>2×` relative true range, 32,151 bars):** `fixed_atr14` dropped to **48.34%**, `calibrated_sym_atr14` to **61.72%**, and `q10_q90_atr14` to **64.37%**. Adding `ATR(1)` in **`q10_q90_dual_atr` held 79.08%** (`≤0.5×` `78.65%`, `0.5–1×` `80.18%`, `1–2×` `81.43%`, `>2×` `79.08%`) at slightly *narrower* overall pooled width (`15.44` vs `15.49` bps) and lower endpoint MAE (`5.18` vs `5.23` bps).

## Stage 2 · Top-10 Binance USD-M perps on 1m

All 10 symbols ran cleanly across 26 slices each (**5,241,600 scored bars**, `0` gaps, `0` inverted bands across all fixed and 80%-target models). [Stage 2 summary CSV](data/range-band-confirmation-20261206/aggregated/stage2_top10_1m_summary.csv) · [Stage 2 `>2×` CSV](data/range-band-confirmation-20261206/aggregated/stage2_top10_1m_above2x.csv)

| Symbol | `fixed_atr14` (std) | `q10_q90_atr14` (std) | Centered | `calibrated k×ATR14` (`k`, std) | `q10_q90_dual` | `>2×` Fixed → Dual |
|---|---:|---:|---:|---|---:|---:|
| `BTCUSDT` | 69.31% (1.57) | 80.31% (0.88) | 80.31% | 79.98% (`1.240`, 2.24) | 80.25% | 48.3% → **79.1%** |
| `ETHUSDT` | 71.42% (1.42) | 80.29% (0.88) | 80.30% | 79.94% (`1.190`, 1.64) | 80.28% | 48.3% → **79.3%** |
| `XRPUSDT` | 72.20% (0.86) | 80.22% (1.00) | 80.25% | 79.96% (`1.159`, 1.10) | 80.23% | 53.5% → **79.3%** |
| `BNBUSDT` | 69.39% (1.38) | 80.19% (1.15) | 80.22% | 79.74% (`1.233`, 2.07) | 80.21% | 52.0% → **79.8%** |
| `SOLUSDT` | 73.21% (0.88) | 80.25% (1.09) | 80.27% | 79.95% (`1.134`, 1.03) | 80.23% | 52.4% → **78.7%** |
| `TRXUSDT` | 69.28% (1.46) | 80.58% (1.42) | 80.60% | 79.81% (`1.395`, 1.16) | 80.60% | 58.4% → **80.6%** |
| `DOGEUSDT` | 72.91% (0.73) | 80.26% (0.98) | 80.26% | 79.96% (`1.142`, 0.72) | 80.24% | 54.1% → **79.4%** |
| `ADAUSDT` | 74.28% (0.66) | 80.12% (1.19) | 80.16% | 80.12% (`1.104`, 0.75) | 80.13% | 55.2% → **78.0%** |
| `HYPEUSDT` | 72.64% (0.91) | 80.27% (1.07) | 80.29% | 79.87% (`1.144`, 0.96) | 80.30% | 57.5% → **79.4%** |
| `LINKUSDT` | 71.45% (0.65) | 80.13% (1.16) | 80.13% | 79.84% (`1.173`, 0.95) | 80.07% | 53.6% → **79.0%** |

- **Universal 80% stability:** `q10_q90_atr14` landed between **80.12% and 80.58%** on every asset; `q10_q90_atr14_centered` matched within `≤0.03 pp` on all 10.
- **Universal `>2×` shock rescue:** `q10_q90_dual_atr` held **78.0%–80.6%** on `>2×` bars across all 10 assets (+12.7 to +18.9 pp over `q10_q90_atr14`, +22.2 to +31.0 pp over `fixed_atr14`) at equal or slightly tighter overall pooled width.
- **Tick-size discretization effects:**
  - **TRXUSDT:** `29.6%` of 1m bars had `H−L ≤ 1 tick` (`1e-5` tick, mean H–L `2.57` bps), compressing `ATR(14)`, lifting `>2×` share to `11.3%`, lowering `fixed_atr14` to `69.28%`, and raising `k_median` to `1.395` (`width/actual` `2.74×` vs `2.23–2.36×` elsewhere).
  - **ADAUSDT:** As price fell from `$0.95` to `$0.13`, `0.0001` tick grew from `1.05` to `7.47` bps (`34.0%` of bars `≤ 2 ticks`), pushing `fixed_atr1` (`77.15%`) paradoxically above `fixed_atr14` (`74.28%`) and making auxiliary `q50_atr14` unstable. Both quantile and calibrated 80% bands stayed cleanly calibrated (`80.12%`).
  - **DOGEUSDT** (`1e-5` tick ≈ `1.09` bps at median price) was not materially tick-discretized and tracked `SOLUSDT` closely.
  - Auxiliary `q50_atr14` median bands had minor low-vol inversions on ETH (809 bars), BNB (620), and TRX (921); all fixed and 80%-target models had **0 inversions** across all 5.24M bars.

## Stage 3 · Timeframe ladder (`1m` → `1d`) on BTC, ETH and SOL

Completed all 21 symbol×timeframe runs across `1m, 5m, 15m, 30m, 1h, 4h, 1d` (~940k additional scored bars beyond 1m). Two early gaps in historical `SOLUSDT 1h/4h/1d` (pre-test warmup) were isolated by `is_contiguous_next`; all test slices had full bar counts and zero inverted 80%-target/fixed bands. [Stage 3 summary CSV](data/range-band-confirmation-20261206/aggregated/stage3_tf_ladder_summary.csv) · [Stage 3 `>2×` CSV](data/range-band-confirmation-20261206/aggregated/stage3_tf_ladder_above2x.csv)

| TF | BTC Fix / Q / Cal (`k`) | ETH Fix / Q / Cal (`k`) | SOL Fix / Q / Cal (`k`) | `>2×` Fixed → Dual (BTC / ETH / SOL) |
|---|---|---|---|---|
| `1m` | 69.3% / 80.3% / 80.0% (`1.24`) | 71.4% / 80.3% / 79.9% (`1.19`) | 73.2% / 80.2% / 80.0% (`1.13`) | 48→**79** / 48→**79** / 52→**79**% |
| `5m` | 74.3% / 80.2% / 79.9% (`1.12`) | 75.6% / 80.3% / 80.0% (`1.10`) | 76.3% / 80.2% / 80.0% (`1.07`) | 46→**78** / 48→**78** / 51→**78**% |
| `15m` | 77.0% / 80.2% / 79.8% (`1.06`) | 77.7% / 80.2% / 80.0% (`1.05`) | 77.3% / 80.2% / 80.0% (`1.05`) | 44→**80** / 48→**80** / 50→**81**% |
| `30m` | 77.3% / 80.3% / 79.8% (`1.06`) | 77.3% / 80.2% / 79.9% (`1.06`) | 77.6% / 80.3% / 79.9% (`1.05`) | 45→**80** / 51→**82** / 49→**80**% |
| `1h` | 77.1% / 80.3% / 79.8% (`1.08`) | 77.3% / 80.4% / 79.9% (`1.06`) | 77.3% / 80.3% / 79.8% (`1.05`) | 48→**82** / 54→**81** / 52→**83**% |
| `4h` | 76.2% / 80.6% / 79.8% (`1.09`) | 76.2% / 80.6% / 80.0% (`1.09`) | 77.2% / 80.9% / 79.7% (`1.05`) | 61→**83** / 60→**80** / 61→**83**% |
| `1d` | 74.7% / 80.5% / 79.0% (`1.11`) | 76.4% / 80.2% / 79.6% (`1.07`) | 76.9% / 83.5% / 80.0% (`1.04`) | 49→**77** / 60→**83** / 55→**82**% |

Key cross-timeframe insights:

1. **No accuracy degradation on higher timeframes.** Both `Q10/Q90` (`80.2–80.9%` through `4h`, `80.2–83.5%` on `1d`) and `calibrated k × ATR(14)` (`79.0–80.0%`) hold calibration across the entire ladder.
2. **Fixed ATR(14) peaks at `15m–1h` (`~77%`) with a U-shaped `k` multiplier.** Moving off `1m` noise lifts `Close ± ATR(14)` by `+4` to `+8 pp` to `77.0–77.7%` at `15m–1h`, where `k` troughs at `1.05–1.06` (`width/actual` `~2.09–2.12×`) before gently easing at `4h–1d`.
3. **Downside tail skew emerges at `15m–4h` under symmetric centering.** Re-centering `Q10/Q90` on `C[t]` keeps pooled coverage nearly unchanged (`≤0.14 pp`), but `low_breach − high_breach` widens monotonically from `+0.14–0.24 pp` on `1m` to `+1.03 pp` (BTC), `+1.89 pp` (ETH), and `+1.02 pp` (SOL) on `4h`. Uncentered `Q10/Q90` stays balanced (`~0.0–0.4 pp`) by pricing asymmetric lower tails.
4. **Slice-variance tradeoff:** On `1m`, `Q10/Q90` beats `calibrated k × ATR(14)` on both width and slice stability (`std 0.88–1.15 pp` vs `1.64–2.24 pp` on BTC/ETH/BNB). On `30m–4h`, `calibrated k × ATR(14)` has tighter slice-to-slice std (`0.67–1.68 pp` vs `1.22–2.32 pp` for quantile) because pure multiplicative scaling tracks abrupt multi-month vol shifts faster than a fixed bps intercept.
5. **`Q10/Q90 Dual ATR` rescues `>2×` volatility shocks at every single timeframe (`77.1%–83.0%` from `1m` through `1d`)** while remaining equal to or narrower than single-ATR14 quantile width overall.

## Evidence, reproducibility and next directions

- **Evidence bundle:** [range-band-confirmation-20261206](data/range-band-confirmation-20261206) (`sources.py`, `bands.py`, `walkforward.py`, `aggregate.py`, `build_chart.py`, [interactive overview](data/range-band-confirmation-20261206/confirmation_overview.html), per-run `results/*_{summary.json,slices.csv,regimes.csv}`, and `aggregated/*.csv`).
- **Headerless Binance archives:** Pre-2022 monthly USD-M zips (`2020-09..2021-12`, plus `SOLUSDT 2022-03`) ship without CSV headers; `_read_kline_zip` in `sources.py` detects header presence automatically while preserving SHA-256 verification.
- **Next directions:**
  - Extend the venue-agnostic `OHLCVSource` interface to **equities and futures** (handling overnight/session gaps via `is_contiguous_next`).
  - Test **longer training windows and pooled cross-asset training** to see whether additional history reduces higher-timeframe quantile slice dispersion and generalizes across crypto and TradFi.
