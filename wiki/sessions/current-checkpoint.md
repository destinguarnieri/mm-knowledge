# Current Checkpoint

Status: in progress

Compacted: 2026-11-23. These are the latest **recorded** states, not a fresh code/runtime audit or an instruction to resume every topic. Follow the current request; [[goals|Goals]] owns selected outcomes. Recheck code, branches, migrations, and ticket status before relying on older observations.

## Research journal — 2026-12-04

Resume plain EMAC 10/200 in the [EMAC 10/200 journal](http://localhost:5173/research-journal?itemId=090e9376-3d95-59a5-8b08-c1e281ce2e78). Its current pickup is broader frozen vanilla 4H coverage. Its pinned results cover the 13-asset baseline, BTC 15m window test and matched execution overlays. The [EMA slope study](http://localhost:5173/research-journal?itemId=bc87a786-1339-557c-8acc-31c5842e6a32) is a separate paused study with five verified candle datasets and the BTC/ETH exit comparisons.

The local application database is on `c8df960d6c21`. Shared study ordering is active in the schema. All five studies retained their prior list order, versions and update timestamps. The [[projects/research-journal-schema|journal schema]], API, frontend and MCP support structured documents, comparisons, pins, finding reviews and focused charts.

Resume Opposite Bid research in the [Opposite Bid Trend journal](http://localhost:5173/research-journal?itemId=e1aa4599-dfcf-575a-ac79-357e03d99823). Use Static for fixed direction and Dynamic for the XMR 4H signal comparisons. The [[research/trading/opposite_bid_trend/opposite-bid-trend|wiki note]] preserves the original source.

## MM Vaults — 2026-11-30

The standalone dashboard and local database are ready in the sibling `mm-vaults` repo. The [[projects/mm-vaults#Existing implementations reviewed November 30, 2026|allocator and alpha research comparison]] includes verified HyperAI holdings as a reference for allocating MM’s own capital directly across native vaults. Next compare direct and provider daily returns on active managers.

## Next-candle range forecast — 2026-12-06

Completed crypto walk-forward confirmation of the Part 1 band findings across **6.18M Binance USD-M candles** in the [Forecasting Candle Range journal](http://localhost:5173/research-journal?itemId=ba42f880-36a2-5a1a-942b-15e4c109b9f7) and [[research/trading/next-candle-range/range-band-confirmation|range-band confirmation note]]. On BTC 1m (26 contiguous 14d slices, 60d rolling train), `Close ± ATR(14)` averaged **69.31%** (Part 1’s `72.95%` was the year’s highest slice), while `Q10/Q90` held **80.1–80.6%** across all top-10 perps on 1m (5.24M bars) and **80.2–83.5%** up the `5m`–`1d` ladder on BTC, ETH and SOL. `Close ± ATR(14)` rose to a ~77% plateau at `15m–1h` (`k` troughing at `1.05–1.06`), uncentered `Q10/Q90` corrected monotonic downside skew at `15m–4h`, and `Q10/Q90 Dual ATR(1)+ATR(14)` held **77.1–83.0%** on `>2×` volatility shocks across every asset and timeframe at equal or narrower pooled width. Next: extend the venue-agnostic harness to equities/futures and test longer / cross-asset pooled training.

Earlier exploratory branches remain preserved in [[research/trading/next-candle-range/next-candle-range|next-candle-range]] (dual-ATR, `lr_slope` Dec 1 repair, midpoint drift, close location `74.93%`) and [[research/trading/next-candle-range/body-and-range-edge-paths|body-and-range-edge-paths]] (edge paths, distance-in-ATRs, level refresh).

## Trading infrastructure review & MM v05 Architecture — 2026-12-28

**Components 1–9 committed locally (`mm_v05@4bf71ee` — no remote configured; `mm-knowledge@822776c` local commit). [[projects/mm-v05/usability-and-strategies/mm-v05-usability-and-strategies|Post-C9 Strategy Capabilities Rev 0.2]] (`D-01 A`, `D-02 A`, `D-03 A`, `D-04 B`, `P-01`–`P-04`) is confirmed and Phase U1 is implemented, single-pass Neon `XHigh`-audited, surgically fixed, and independently verified (uncommitted).** See [[projects/mm-v05/mm-v05-walkthrough-guide|Walkthrough Guide]] and [[projects/mm-v05/mm-v05-planning-sequence|planning sequence]].

- **Pure-Rust core (`mm_v05`, 9 root crates):** `460/460` tests passing in `dev` and `dst` (1 ignored 256-node release probe: `0` allocs), `0` fmt/clippy/deny warnings, zero `libm`/PyO3/Arrow/HTTP/TLS/Rayon in `mm-engine`/`mm-sim`. Adds split bar-builder limits, `BreakReset::Carry`, `OHLCV` bar outputs, bounded `RollingSum`, `CutoffSchedule`, `ClientProfile::ResearchV6` + `OmsInput::ValuationUpdate` (preserving byte-identical `v2`/`v3`/`v4` goldens), `BarRoute.bar_spec_id`, calendar fragments + equity `09:30`/shortened-close fixes, `price_collar_bps`, `Context::position_basis()` + `TradeBasisTracker`, `ModeledHorizonCoverage`, sub-bps `SimFeeSchedule::ppm`, and shared sequential `run_prepared`.
- **Standalone `crates/mm-ingest` & `crates/mm-py` + `python/research/`:** `5/5` `mm-ingest` tests (`fetch`/`build`/`inspect`/`verify` + live public Hyperliquid 24-bar smoke replay; Binance REST returned HTTP 451 geo-block), `35/35` locked `mm-py` tests, `154/154` Python tests (`F1`–`F7`, `F10`, closed `StrategySpec` registry for S1/S2/S4/S5/S6, `plan/inspect/explain`, `SweepCase` overrides, `ObserverConfig`, `backtest_summary`, locked release wheel excluding `experiments/`).
- **Next:** Commit Phase U1 checkpoint (including `docs/mm-v05-walkthrough.html` if desired), then run **Phase U2** (`U2-A` funded shared-collateral S1 `F8` + `U2-B` two-venue/two-actor S3 `F9`) and real-data qualification before Component 10 (`mm-capture`, `mm-venues`, `mm-live`).

## Plain EMAC 10/200 — recorded 2026-11-28

- Created independent `ema/emac_10_200.py` and registered `emac_10_200`, preserving Example behavior/defaults. Now registered in the backtest catalog; an optional full exit at a favorable 2.7 slope extreme has a matched BTC replay. Control equity matched the Example reference on every candle. See [[research/trading/emac-cross-10-200/emac-cross-10-200#BTC 4H first full exit at a favorable slope extreme — 2026-11-28]].
- Use saved BTC `d66aea8d-86c4-4322-8fc3-53a53d0994dc` for explicit baseline settings. Next comparison is broader asset coverage using the frozen vanilla 4H settings. The [[research/trading/ema-slope/ema-slope|EMA slope study]] is parked. MACD remains a later candidate.
- Accumulation comparison: UNI worsened with target filling; the two additional BTC/ETH pairs improved return and Sharpe versus 10% accumulation but deepened drawdown. All four new runs saved online with full artifacts; IDs and parity checks are in the research note. Stop this branch for today (November 28), retain full accumulation as a candidate. Reversal characterization and adaptive scale-out are possible later v2 work, not prerequisites for v1.
- Profit capture: assess cumulative realized, per-candle realized and unrealized P&L together with headline metrics. Sizing-refresh frequency remains a separate knob; no sweep yet. Standalone execution remains separate.
- **15m extended:** Frozen exponential/every-candle-refresh run `e924fe01-9567-4f3e-860a-0032ce728f27` saved online with full artifacts over 34,752 candles on the original 4H dates. Short-window strength did not persist; losses and turnover costs were substantial. Read-only `ma_cross_stats` diagnostics associate large realized losses with recent price/EMA200 crossings, including losses booked before forecast flips. For the separate fitted 4H slope exit and re-entry rule, see the current research history. Details and limitations are in the research note.
- BTC and ETH 4H per-close comparisons saved. On ETH the 85 retreat preserved the three upper exits and banked the November short that peaked below 94. The 80 retreat never fired. This is one distinguishing episode on shared dates. Retire the retreat at the arm level. Keep 85 provisional. Destin’s sequence is first fit, then generalize. See [[research/trading/emac-cross-10-200/emac-cross-10-200#From plain EMAC to slope-based profit capture — 2026-11-28]].

## Opposite Bid Trend — recorded 2026-12-01

- **2026-12-27 UTC** [[research/trading/sizing/sizing#Backtest sizing update — 2026-12-27 UTC|BASE is half MAX]] in both modes. Opposite Bid adds now use BASE. Account for the change when comparing older XMR runs.

- **XMR 4H, 2026-12-25** The [monthly walk](http://localhost:5173/research-journal?itemId=e1aa4599-dfcf-575a-ac79-357e03d99823&entryId=677a277c-93ed-5d49-b552-f25fe2423ee1) and [spread veto replay](http://localhost:5173/research-journal?itemId=e1aa4599-dfcf-575a-ac79-357e03d99823&entryId=ab2ce8f2-e689-5fb1-88ed-ade83cf31039) use lagged signal windows through shared Opposite Bid execution. The retrospective improvement failed the earlier check. The candidate remains research-only. Forward observation would require generating permissions from fresh candles.
- **Cycles and PX, 2026-12-25** Both backtests expose optional `cycle_lookback` diagnostics. Trend adds `px_low_10` and `px_low_10_trend` for previous-bar long/flat permission. See [XMR 4H Dynamic comparison](http://localhost:5173/research-journal?itemId=e1aa4599-dfcf-575a-ac79-357e03d99823&sectionId=2616cde2-d8b8-5885-8900-d6e30ac57f68&entryId=a6964a06-659e-5868-ab59-28f5d1a4b978) for the matched runs, timing and limits. Sizing remains independent of the observations.
- **Execution, 2026-12-19** Both variants use [[engineering/bounded-ema-history#Shared Opposite Bid execution — 2026-12-19|shared execution and config]]. The example still accepts final fixed or windowed signals. Matched synthetic replays passed in both inventory modes.
- **Dynamic** ETH signed ADX is the direction-only reference for tuning lookback and clips by timeframe. See [[research/trading/opposite_bid_trend/opposite-bid-trend#Dynamic]] for the historical 1H and 30m runs and the reported 4H result. Opposite Bid now uses stateful ADX. The ten identified ADX baselines await matched replay.
- **Overlay** Compare direct-sized Example with forecast-sized Opposite Bid on matched settings. The UNI 4H pair and its inventory-gap diagnostic are recorded in the strategy note.
- **Static** Code commit `ccd6b92b` packages the fixed/pyramid clips, basis gate, inventory and marginal-value observations, and hand-labeled signal windows. Full BTC 1m comparisons and the four intervals are in the strategy note. Short led in return and flat had the best Sharpe and shallowest drawdown. Repeated longs finished every box at cap. Pickup for autonomous side selection is to inspect age since entry and last fill during local countertrends. EMAC 10/200 is a candidate comparison. The frozen-VWAP breakout is a separate idea. The original recalled 5m run ID is still open.
- Context [[research/trading/opposite_bid_trend/opposite-bid-trend]].

## Chart snapshot MCP — recorded 2026-11-23

- `render_backtest_snapshot` is committed as `6943c2ce`; refreshed MCP connection returned a native PNG and warning-free receipt for saved run `d7cfc05b-32d8-44d8-93b4-08a7ac9e0723` with `save=false`. The connection reload blocker is resolved; 167 offline tests and scoped lint/types passed.
- Preview is ephemeral; explicit saves verify strategy identity and retain deduplicated PNG/JSON. Fresh checkouts need the reviewed resvg binary provisioned locally. UI-local studies/zones and batch snapshots remain unsupported.
- Operating/storage instructions: [[ops/research-mcp-runbook]].

## Backtest dates and candles — recorded 2026-11-20

- Explicit scoring dates (`4d8b9839`), Latest N completed scoring candles plus warmup (`7269ac88`), and per-span half-open fresh-fetch filtering (`316ac7ed`) are committed.
- Saved verification runs: explicit dates `8256221e-4a8b-411a-8518-be91f3305500`; Latest N `e28447ab-3b23-44f7-92f6-98efba0faf63`. Those checks used cache; the fresh-fetch repair has 61 focused offline tests.
- Remaining issue: existing cached unfinished boundary candles are not retroactively repaired. Inspection/repair requires a separately scoped request.
- Contract and evidence: [[engineering/backtest-date-windows]].

## Terminal and live lifecycle — recorded 2026-11-11 / 2026-10-30

- Terminal execution and USD sizing committed as `19e78138`. Market/limit/stops/scale arrays and Cancel/Close are wired through existing paths. Percentage/MAX controls were deliberately removed. OrderManager was preserved; account feeds own displayed state.
- Order-metadata discovery remains unresolved, including whether an exchange fetch is necessary. No separate frontend order registry, retained placement requests, or unfamiliar-ID tracking was approved. Context: [[projects/trading-terminal-ui]].
- Separate live startup/recovery plan: dedicated accounts per strategy and explicit stop-and-flatten retained for stage one; service startup, synchronization, and explicit flattening are to be separated. Detailed implementation was not approved or begun at the recorded checkpoint.
- [MON-8](https://linear.app/money-machine/issue/MON-8/separate-live-startup-account-recovery-and-explicit-flattening), children MON-237–244: last recorded as Backlog. MON-237 is contract only; Destin deleted the proposed lifecycle test program. If resumed, review lifecycle/account scope first and preserve risk-halt exposure reduction. Each implementation chunk requires Destin's code review/acceptance before Done or continuing.

## Other pickup context — dated records, no automatic queue

- **Sizing, 2026-11-24:** committed `06a380bf`: one calculate_sizing for all nine callers, volatility max = 2 × risk base, reference_size mapper argument, no Carver allocation cap. 360 focused tests, two synthetic replays and six saved MCP runs passed; 4,386 candle decisions reconciled within execution tolerances. No push. [[engineering/bounded-ema-history#MCP sizing verification and commit — 2026-11-24]].
- **Indicators, 2026-11-17:** grouped package paths and imported helper/indicator behavior are documented in [[engineering/bounded-ema-history]]. ATR v1 remains a feature scaffold without trading rules; old streaming tests were stale after simplification. Do not treat earlier passing suites as validation of revised code.
- **NaN handling, 2026-11-16:** RSI/slope padding (`3da05787`) and uniform scaler cleanup (`15cb8800`) committed. Transform-units work and broader policy remain deferred; [[projects/nan-handling-positioning-audit]].
- **Account equity, 2026-11-03:** backend-derived series/UI delivered; migration `e24b6c91a703` was applied locally. This does not establish any other database's migration state; [[engineering/backtest-risk-measurement]].
- **Test isolation, 2026-11-03:** accepted and merged locally (`7e891a59`, merge `38fc3c93`); MON-149/245/246/247 recorded Done. Existing full-suite failures remain documented; [[ops/backend-testing]].
- **Engine V2, 2026-10-18:** earlier core rewrite was removed by Destin; do not restore it or resume its roadmap without new direction. Historical design context: [[projects/backtest-engine-v2-plan]].

## History and maintenance

[Full checkpoint before compaction](../../archive/history-compaction-2026-11-23/current-checkpoint.md) preserves detailed verification, earlier decisions, run IDs, and superseded state. [Archive guide](../../archive/history-compaction-2026-11-23/README.md) also routes to the full changelog and recovered deleted sources.

Replace the affected topic's state when it changes. Move completed detail to its domain page/history; keep this checkpoint under roughly 100 lines. Documentation cleanup did not run tests against the trading system, start services, mutate accounts, commit, or push.
