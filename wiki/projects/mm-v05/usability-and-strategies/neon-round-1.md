# Post-Component-9 Strategy Capabilities, Gaps & Research Ergonomics — Gemini Neon, round 1

**Independent investigation** · 2026-12-28 · Status: draft

## Scope and common inputs

- **Objective:** Stress-test `mm_v05@4bf71ee` (9 pure-Rust core crates + standalone `crates/mm-py` + `python/research/harness`) against Destin's six representative strategies in [[projects/mm-v05/mm-v05-planning-sequence|Planning Sequence]] (lines 47–63) before starting Component 10 (live capture, venue connectors, live runtime).
- **Accepted contracts:** [[projects/mm-v05/margin_and_accounting/mm-v05-margin-and-accounting|AC 0.4]], [[projects/mm-v05/event-engine/mm-v05-event-engine|EE 0.3]], [[projects/mm-v05/instrument-identity/mm-v05-instrument-identity|II 0.3]], [[projects/mm-v05/capture-and-storage/mm-v05-capture-and-storage|CS 0.3]], [[projects/mm-v05/order-book/mm-v05-order-book|OB 0.2]], [[projects/mm-v05/oms/mm-v05-oms|OMS 0.2]], [[projects/mm-v05/exchange-simulation/mm-v05-exchange-simulation|ES 0.2]], [[projects/mm-v05/signals/mm-v05-signals|Signals 0.2]], [[projects/mm-v05/research-framework/mm-v05-research-framework|RF 0.2]] (`D-01 A`, `D-02 A`), and `mm_v05/KNOWN_LIMITS.md`.
- **Preserved invariants:** Zero Python/float/`libm` leaks into `mm-types`, `mm-refdata`, `mm-accounting`, `mm-format`, `mm-book`, `mm-oms`, `mm-engine`, `mm-sim`; `v3` ordinary vs `v4` external codec isolation; double-entry zero-sum conservation; clean-room OS-sandboxed Python containment; bit-for-bit `replay_mmj1` and checkpoint restore parity; `OrderReconciler` cancel-safety.
- **Verification limits & blindness:** All findings are source-verified directly against `mm_v05@4bf71ee` with hand-worked numerical calculations (no edits or test executions; strictly blind to Astra 6.3's Round 1).

## Findings

### Strategy 1–6 Readiness Matrix (`mm_v05@4bf71ee`)

| Strategy | Works today | Hard blockers (`N-*` IDs below) |
| --- | --- | --- |
| **S1** Top-50 vol, EMA 10/200, L/S delta-neutral, inv-vol, 2× cross-margin, crypto & equities, per-bar | `CashSecurity` + `Perpetual` ledger; `BarParticipation`; 2-asset 1-cutoff synthetic demo | `N-01`, `N-02`, `N-03`, `N-04`, `N-05`, `N-09` (if EMA in Rust) |
| **S2** Microstructure FV quoter (`SamplerSink` → fit → `model_sha256` → `SweepRunner` L2/MBO) | Full C9 pipeline works end-to-end on synthetic L2/MBO (NNLS/XGB/LGB + 10k parity) | `N-05` (real L2/MBO ingest, `1M` observer cap, `256 MiB` segment cap, sequential sweep), `N-06`, `N-12` |
| **S3** HL maker quoted vs Binance taker hedge + margin; HL-only skew `s·x/(1-x)` & `-s·x`; Binance IOC hedge | `mm-book` supports HL+Binance; `mm-oms`/`Ledger` support multi-account; L2 IOC matching works | `N-07`, `N-08`, `N-11`, `N-06`, `N-05` |
| **S4** NQ Futures (Databento) 15m 200 EMA, trend grid `[px..EMA]`, fill → distribute above avg entry, intra-bar refresh | CME `MboL3Fifo` + `$20` multiplier; `Derived` `SessionBarBuilder`; `QuoteLadder` up to 256 slots; `Strategy::snapshot` | `N-09` (daily break wipes `Ema(200)` at 92 bars!), `N-10`, `N-11`, `N-05`, `N-06` |
| **S5** 2-series ratio (`SPY/QQQ`), 1D, 10–200 EMA spread | `series.rs::adjusted` split math exists (unwired); Python can compute ratios if `N-01..03` fixed | `N-12` (single-domain DAG; **no `BinaryOp`**), `N-09`, `N-15`, `N-01..03`, `N-05` |
| **S6** Multi-TF `SPY`: `1W` EMA 10 H/L/C channel traded on `1H` | `BarBody` stores OHLCV + `bar_spec_id`; `BarCatalog` registers multiple `bar_spec_id`s | `N-13`, `N-14`, `N-09`, `N-15`, `N-01..03`, `N-05` |

### Source-Verified Gap Catalogue

| ID | Observation | Exact evidence (`mm_v05@4bf71ee`) | Implication |
| --- | --- | --- | --- |
| `N-01` | Hard cap of `256` pre-armed portfolio cutoffs per run; no recurring cutoff schedule | `mm-signals/src/host.rs:235` (`cfg.markers.len() > 256`), `mm-py/src/driver.rs:180-191` | Multi-year 1D (S1/S5) or multi-week 1H (S1/S6) backtests fail at startup with `FreezeError::Capacity`. |
| `N-02` | Observation bar marks stay frozen at genesis `ExecutionPolicy.valuation`; `ExternalRoute` hardcodes `offset = 0`; `open_proxy=false` requires `vwap_px` | `mm-signals/src/host/safety.rs:5-11`, `host/external.rs:95`, `mm-sim/src/scheduler/execution/top_bar.rs:48-58`, `venue/market.rs:537`, `mm-py/examples/synthetic.rs:248` | Real bar prices drift away from static marks; with any positive `half_spread+slippage`, zero-offset limits fail `h.crosses(p)` and silently miss fills (synthetic S1 jumped prices `-6/+6` toward the limit). Pre-scheduling 50k policies overflows `MAX_SPEC = 8 MiB` (`input.rs:14`). |
| `N-03` | `BarStrategy.history` is one immutable pre-cutoff list; `Snapshot` omits NAV/equity & bar OHLCV; per-bar `sandbox-exec` spawn | `python/research/harness/worker.py:113-122,140`, `host/external.rs:64-71`, `portfolio_worker.py:15-19`, `strategy_1_bar_portfolio.py:12` | Multi-bar Python strategies cannot receive rolling causal bars; worker hardcodes `equity=1000`, ignores `multiplier`/`qty_scale`, and conflates `bar_spec_id` with `instrument_id`. |
| `N-04` | No account-level equity, leverage, or cross-margin risk gate; `PortfolioMargin` rejected; `Spot` banned in `TargetPosition` | `mm-engine/src/engine/orders/admission.rs:18,233-244`, `reconcile.rs:405`, `external.rs:42` | Engine enforces only per-instrument `max_gross: Qty`. Cannot enforce 2× account-wide leverage across 50 assets or long/short margin offsets (S1 crypto must use `Perpetual`; equities need locate config when shorting). |
| `N-05` | Zero offline data ingestion CLI; `OnceLock` pins one `catalog.json` per process; sequential sweeps; `1M` observer row cap; missing OHLC/basis/PnL metrics | `mm-py/src/input.rs:70`, `driver.rs:628-647`, `mm-sim/src/scheduler/sweep.rs:373-399`, `mm-py/src/replay.rs:19,429-435,647-668`, `mm-py/src/tape.rs:6`, `harness/metrics.py:1-46` | Real Binance/HL/Equity/Databento files cannot be loaded without bespoke Rust scripts; multi-stage notebooks require subprocess workarounds; real MBO/L2 days exceed `1M` observer rows; no equity/Sharpe/DD reporting. |
| `N-06` | `mm-py` hardcodes one 2-slot zero-skew `Ladder` struct; no Rust strategy registry or parameter override in sweeps | `mm-py/src/driver.rs:212-221`, `mm-py/src/graph.rs:212-268` | Cannot host S2 with inventory skew, S3 maker-taker, S4 NQ grid, or Rust S1/S5/S6 via `mm_py.simulate`/`sweep`. |
| `N-07` | Matching simulator, checkpoint, `RunManifest`, and `Recipe` hardcode a single `venue_id` / `VenueSimulator` | `mm-sim/src/scheduler.rs:479`, `checkpoint.rs:47-51`, `mm-engine/src/engine/manifest.rs:8`, `mm-py/src/driver.rs:94,249-269` | Blocks S3 (Hyperliquid + Binance), despite `SimEventPayload::Exchange`/`VenueBook` (`scheduler.rs:219-231`) and `SimConfig.venue_tie_overrides` (`scheduler.rs:413`) already carrying `venue_id: u64`. |
| `N-08` | `Actor`/`OrderBatch` bind one `AccountId`; `Context` lacks multi-account reads & L2 sweep-price; global `permit.invalid` blocks hedges; `reads` scoped per `InputKind` | `mm-signals/src/host.rs:150,185,808,856`, `admission.rs:277`, `host/safety.rs:70-81` | One S3 actor cannot read physically segregated HL + Binance accounts (`AC §5.3`), walk Binance L2 for taker hedge price, or fire a Binance IOC hedge if HL feed blinks; reading Binance signals on `InputKind::Private` requires explicit `Private` subscription. |
| `N-09` | `Event::Break` wipes every `Duration`-bar `Ema`/`EwmaVar` to `UNSEEDED` at every daily session close | `mm-types/src/bars.rs:88`, `mm-signals/src/graph/freeze.rs:364-366`, `graph/run.rs:367-374`, `host/projection.rs:212-227` | NQ 15m has only 92 bars/day, so `Ema(200)` never warms up; SPY/QQQ 1D/1W EMAs reset every evening/weekend! |
| `N-10` | `Context` hides `PositionState` (`remaining_basis`, `settlement_basis_price`); `DailySettlementReset` resets ledger basis to EOD settlement price | `mm-signals/src/host.rs:150`, `mm-accounting/src/ledger.rs:85-115,6054-6055` | S4 cannot read accounting basis via `Context`, and overnight CME settlement resets ledger basis away from cumulative trade entry cost. |
| `N-11` | `OrderReconciler` drops ALL `Submit`/`Replace` requests whenever ANY `Cancel` appears in the same batch; `BarParticipation` bans `PostOnly` | `mm-signals/src/reconcile.rs:482-492`, `mm-sim/src/scheduler/venue/orders.rs:281-283`, `venue/market.rs:587` | S4 grid refresh cancelling 1 outer level drops new distribution sells; S3 cancelling HL bid at `x>=1` drops its Binance IOC hedge; S4 requires MBO/MBP (not bar fills) for passive limit grids. |
| `N-12` | `SignalGraph` forbids cross-domain parent edges; `OnlineNode` has **no `BinaryOp`** (walkthrough doc is inaccurate); `series.rs::adjusted` is unwired | `mm-signals/src/graph/mod.rs:134-153`, `graph/freeze.rs:294`, `series.rs:1-89`, [[projects/mm-v05/mm-v05-walkthrough-guide|Walkthrough Guide]] (line 97) | Cannot express `SPY / QQQ` or `EMA(10) - EMA(200)` natively in `SignalGraph`; unadjusted equity splits corrupt multi-year ratios. |
| `N-13` | `SessionBarBuilder` exposes only `Close` (`Output::Value`); no `High`/`Low`/`Open`/`Volume` output channels | `mm-signals/src/graph/mod.rs:101-106`, `freeze.rs:76-92`, `run.rs:272-279` | Cannot wire `1W EMA(10)` of High/Low (S6) or rolling 200-bar Volume (S1) in `SignalGraph`. |
| `N-14` | `VenueSimulator::bar` and `BarRoute` lack `bar_spec_id` filtering and reject second bar streams for the same instrument | `mm-sim/src/scheduler/venue.rs:20-28,138-144`, `venue/market.rs:41-52,552-591` | Feeding `1H` + `1W` native bars for `SPY` (S6) either fails (`"unexpected bar source"`) or fills 1H orders using 1W open/VWAP & weekly volume! |
| `N-15` | `BarInterval` supports fixed `Duration(DurationNs)` only; `BarCatalog::accept` enforces `start+d==end && (start-origin)%d==0` | `mm-types/src/bars.rs:51-62`, `mm-signals/src/bars.rs:256-264` | Rejects US equity RTH `1D` (S1/S5) and `1W` (S6) bars across DST spring/fall shifts, market holidays, and 13:00 ET half-days. |

## Proposed decisions

### D-01: Bar Signals, Multi-Timeframe Channels & Break Continuity (`N-09`, `N-12`, `N-13`, `N-14`, `N-15`)
- **Alternatives compared:**
  - *(A)* Push all multi-TF / OHLC / ratio / multi-day EMA logic into Python `BarStrategy` workers.
  - *(B)* Minimal surgical extensions to `mm-types`, `mm-signals`, and `mm-sim::BarRoute` while keeping `mm-engine`/`mm-sim` 100% float-free.
- **Adopt (B)** (rejects A because S4 needs sub-second Rust `Ema(200)` and S1/S6 need native Rust execution speed and `SamplerSink` lineage):
  1. **Break policy on `Decay` (`N-09`):** Add `#[serde(default)] pub break_policy: BreakReset` (`Reset` default preserving existing `mm:signals:node:v1\0` digests byte-for-byte; `Carry` hashing an explicit tag byte) to `Decay` on `Ema`/`EwmaVar`. `SessionBarBuilder` keeps `BreakPolicy::Reset` for partial duration bars, while downstream `Ema(200)` / `1W Ema(10)` opt into `Carry` across scheduled session closes (still wiping to `Discontinuity` on unscheduled `Event::Gap`).
  2. **OHLCV bar ports (`N-13`):** Extend `Output` (`Value=0, Offset=1, StdDev=2, Open=3, High=4, Low=5, Volume=6`) and cache `bar_channels: Option<(Ohlc, i128)>` on `SessionBarBuilder` `Slot` (zero steady-state allocs). Expose `open`, `high`, `low`, `trades` in `mm-py` replay `bars` table (`replay.rs:647-668`).
  3. **Calendar-aligned bar intervals (`N-15`):** Add `BarInterval::Session { kind: SessionBarKind }` (`Daily` | `Weekly`) validated against the pinned `TradingCalendar` session intervals (failing closed if `[start, end)` does not match a covered session/week range, replacing `% d == 0` for `TradeDateDaily` / `Weekly`).
  4. **Execution `bar_spec_id` filter (`N-14`):** Add `#[serde(default)] pub bar_spec_id: Option<u64>` to `mm_sim::BarRoute`. In `VenueSimulator::market_step`, rows for a registered `InstrumentId` matching a declared signal-only `bar_spec_id` skip `VenueSimulator::bar()` while still reaching client `SignalGraph`; unregistered or mismatched sources fail closed.
  5. **Stateless `BinaryOp` + host-synchronized ratios (`N-12`):** Add single-domain `OnlineNode::BinaryOp(Add | Sub | Mul | Div)` (`Div` by `0` or non-finite → `Invalid(DomainError)`). Keep `SignalGraph` **strictly single-domain** (rejecting cross-domain DAG edges to prevent async stale-leg lookahead). Compute `SPY / QQQ` explicitly at a **synchronized `Cutoff` boundary** using `series::adjusted` split factors from `RefData` and `UnavailableInstrumentPolicy::DeferRebalance`; a ~40-LOC checkpointed `RatioMoments` helper updates `EMA(10)`/`EMA(200)` strictly when both legs closed at the same cutoff.

### D-02: Bar Cutoff Scalability, Live Bar Marks & `BarStrategy` Ergonomics (`N-01`, `N-02`, `N-03`)
- **Alternatives compared:**
  - *(A)* Raise static caps (`markers = 100_000`, `MAX_SPEC = 256 MiB`) and keep pre-arming every cutoff and policy at genesis.
  - *(B)* Recurring `CutoffSchedule` + bar-derived marks + `ExternalRoute` collar + causal Rust-assembled rolling window.
- **Adopt (B)** (rejects A because 50 assets × 2,000 bars bloats recipe JSON and timer tables linearly):
  1. **Recurring cutoffs (`N-01`):** Add an optional `CutoffSchedule` on `StrategyHost` (`first_cutoff`, `step_ns` or `on_bar_close(bar_spec_id)`, `grace`, `max_lateness`, `policy`, `on_late`, `end_ts`) that self-rearms a single active `PortfolioCutoff` timer after each service (`O(1)` active timers, while retaining explicit `Vec<Cutoff>` for irregular calendars).
  2. **Causal bar valuation + collar (`N-02`):** Add `ValuationSource` (`ExplicitPolicy` default, or `LatestAcceptedBar { bar_spec_id, max_age }` populated purely in `Price` atoms from committed `Schema 5` closes inside `Engine`—zero floats). Add `price_collar_bps: u16` (default `0`, capped) to `ExternalRoute` so `TargetPosition` buys submit at `mark · (1 + collar)` and sells at `mark · (1 - collar)` (conservatively tick-rounded), enabling realistic `BarParticipation` crosses with `open_proxy = true` (never fabricating `vwap_px = close` when bars omit VWAP).
  3. **Causal rolling history & account summary (`N-03`):** Add exact integer `AccountSummary` (`cash_available`, `net_equity_est`, `realized_pnl`) and a Rust-assembled bounded causal bar window (`window_bars <= 256` from committed `AcceptedBar`s, never trusted from Python caller) to `ExternalSnapshot`. Keep `BarStrategy` OS-sandboxed for low-frequency research; run multi-year 50-asset sweeps via Rust `StrategySpec`s (`D-04`) to avoid thousands of `sandbox-exec` spawns.

### D-03: `Context` Readbacks & Two-Phase Cancel-Then-Submit `OrderReconciler` (`N-10`, `N-11`)
- **Alternatives compared:**
  - *(A)* Let strategies bypass `OrderReconciler` and emit raw `OrderBatch`es.
  - *(B)* Extend `Context` read-only accessors and split `OrderReconciler` output into `[Option<CancelBatch>, Option<SubmitReplaceBatch>]`.
- **Adopt (B)** (rejects A because bypassing `OrderReconciler` duplicates slot tracking, tick rounding, and in-flight gating):
  1. **`Context` readbacks (`N-10`):** Add `Context::position_state(&self, i: InstrumentId) -> Option<&PositionState>` (`remaining_basis`, `settlement_basis_price`, `multiplier`, `qty_scale`) plus pure integer `accounting_avg_entry(&PositionState) -> Option<Price>` (`None` if flat). Because CME `DailySettlementReset` resets `remaining_basis` to EOD settlement (`ledger.rs:6054`), S4 maintains cumulative trade average entry in `Strategy::snapshot()` from `ctx.private` fills across overnight holds.
  2. **Cancel-first dual batch (`N-11`):** Keep `Engine::batch` all-or-nothing, and have `OrderReconciler::reconcile` emit `Vec<OrderBatch>` per account: **Batch 1 = all `Cancel`s**, **Batch 2 = all `Submit`/`Replace`s**. `Engine` commits Batch 1 before planning Batch 2 in the same step—so a rejected placement can still never roll back a safety cancel, while S4 grid refresh + distribution sell and S3 HL withdraw + Binance IOC hedge execute in one step.
  3. **Immediate orders in `Desired`:** Add `Desired::Composite { quotes: Vec<Quote>, immediate: Vec<ImmediateOrder> }` (`ImmediateOrder` requires `TimeInForce::Ioc | Fok`, is never slot-tracked, and routes into Batch 2).

### D-04: Offline Data Ingestion, Rust Strategy Registry & Research UX (`N-05`, `N-06`)
- **Alternatives compared:**
  - *(A)* Keep bespoke fixture binaries (`examples/synthetic.rs`) and `OnceLock` single-catalog runs.
  - *(B)* Standalone `crates/mm-ingest` CLI + typed Rust `StrategySpec` registry in `mm-py` + Rayon parallel sweeps + configurable observer bounds.
- **Adopt (B):**
  1. **`crates/mm-ingest` (standalone CLI outside the 9 deterministic core crates):** Deterministic offline converters:
     - **CSV/Parquet OHLCV** (immediately consuming Destin's on-disk Binance & Hyperliquid bars + Equities) → sealed `MMB1` (`Schema 5`) + `RefDataSnapshot` (`mirror_manifest.json`) + `Tape` + `catalog.json`.
     - **Databento `.dbn.zst` MBO/Trades/OHLCV** → sealed `MMB1` (closing `KNOWN_LIMITS` DBN multi-row `F_LAST` expansion runs and `mm-engine` multi-expansion MBO dedup discriminator).
     - **HL/Binance L2+BBO+Trades** → sealed `MMB1`. Every output is SHA-256 pinned in `catalog.json`, keeping zero unverified paths in `mm-py`.
  2. **Typed `StrategySpec` registry (`N-06`):** Replace `Recipe.quotes: Vec<Ladder>` with `Recipe.strategies: Vec<StrategySpec>` (`FairValueQuoter` with `skew_per_lot`/`max_inventory`, `CrossVenueMakerTaker`, `EmaLimitGrid`, `CrossSectionalBarPortfolio`, `RatioEmaSpread`, `MtfChannelBar`), each compiled natively in Rust with canonical `Strategy::pin()`.
  3. **Ergonomic `mm-py` & harness upgrades (`N-05`):**
     - **Parallel `sweep`:** Use `rayon` in `mm-py/src/driver.rs::sweep` over immutable `Arc<SharedMmb1Tape>`, collecting into `BTreeMap` for bit-identical deterministic output.
     - **Parameter-overlay `SweepCase`:** Allow `Case { key, recipe, overrides: Option<StrategyParamOverrides> }` canonically hashed into `Provenance.config` (no `catalog.json` rewrite per grid point, while raw tapes/mirrors/approvals stay strictly catalog-pinned).
     - **Derived artifact pin readback:** Keep `MM_RESEARCH_CATALOG_SHA256` immutable for raw inputs (`OnceLock`), while letting `mm-py` reference derived `seals`/`exports` in `derived/` by explicit content SHA-256 pin without respawning Python.
     - **Configurable observer (`replay.rs:19`):** Add `ObserverConfig { max_rows, record_tops, record_samples }` (default `1_000_000` preserved; opt-in selective tables / higher cap for multi-day MBO sweeps) and add `remaining_basis`/`settlement_basis_price` to replay `positions`.
     - **Trading metrics (`harness/metrics.py`):** Add `backtest_summary(run)` computing exact MTM equity curve, Sharpe, max drawdown, turnover, fees/funding breakdown, and fill rate.

### D-05: Multi-Venue Simulator & Multi-Account Actor for Strategy 3 (`N-07`, `N-08`)
- **Alternatives compared:**
  - *(A)* Fake two venues inside one `VenueSimulator` & one `AccountId`.
  - *(B)* Promote `SimRunner::matching` to `BTreeMap<u64, VenueSimulator>` and `Actor` to multi-account + per-leg eligibility.
- **Reject (A):** Violates `AC §5.3` physical custody segregation, conflates independent venue latency/clocks/books, and breaks HL-only inventory skew.
- **Adopt (B):**
  1. **`BTreeMap<u64, VenueSimulator>` in `mm-sim` (`N-07`):** Route `SimEventPayload::Exchange { venue_id, .. }` and `VenueBook { venue_id, .. }` by `venue_id`. Route `OmsEvent::{Staged, HandedToTransport, Query}` via `policy.profile.scope.venue -> venue_id` (fail closed if unmapped); each venue owns its own hook-free `venue_books: Engine`, `Transport`, `FaultScript`, and `TapePin`s; `strict_through(drain)` checks all venues. Extend `SimulationProfile` with `venues: BTreeMap<u64, VenueSimPin>` (retaining byte-identical `v3` codec for single-venue runs, or explicit `v5` multi-venue version).
  2. **Multi-account `Actor` + L2 sweep-price read (`N-08`):** Allow `Actor.accounts: BTreeSet<AccountId>`, `Context::position_in(account, instrument)`, `Context::sweep_price(domain, side, qty) -> Result<(Price /*vwap*/, Price /*worst*/), SignalInvalidReason>` (pure integer zero-alloc walk over `EngineView::book`, fail-closed if depth uncovered), and `Terms.account: AccountId`. Subscribe Binance signals under both `InputKind::Market` and `InputKind::Private` (`host.rs:808`) so HL fills can read Binance immediately.
  3. **Per-instrument eligibility:** Scope `safety.rs:70-81` book eligibility per target instrument instead of actor-wide `permit.invalid`, so an HL feed blip never blocks an urgent Binance IOC hedge for an already-filled HL leg.
  4. **Skew singularity invariant:** Require `max_inv > 0` at config; compute `x = |inv_HL| / max_inv` using **Hyperliquid inventory only**. If `x >= 1.0`, **withdraw the inventory-increasing side before division**, clamp tightening at `min(x, 1.0)` (floored at `min_edge >= 0`), and never evaluate `1 / (1 - x)`.

### D-06: Account-Level Cross-Margin & Leverage Model for Full Strategy 1 (`N-04`)
- **Alternatives compared:**
  - *(A)* Leave risk at per-instrument `max_gross: Qty` and enforce leverage only in strategy code.
  - *(B)* Add a deterministic fixed-point (`1e12` integer) `AccountMarginModel` inside `mm-accounting` + `mm-engine::projected_risk`.
- **Adopt (B):**
  - Define an explicit, fail-closed `AccountMarginConfig` per account (`CashOnly`, `GrossLeverageCap { max_gross_to_equity_bps, initial_margin_bps, maint_margin_bps }`, `CrossMarginLinear { initial_bps, maint_bps, net_offset_bps }`—rejecting unproven nonlinear SPAN/TIMS options models per `KNOWN_LIMITS.md`).
  - Pure integer `mm-accounting` helper computes `account_equity = cash_available + unsettled_receivable - unsettled_payable - accrued_fees - margin_loan + sum(unrealized_pnl)` from qualified marks (missing mark on any open position → fail closed).
  - `Engine::projected_risk` checks worst-case post-order gross/net notional across all positions + open OMS holds (`max(|pos + buy_holds|, |pos - sell_holds|)`) against `max_gross_to_equity_bps` and initial margin headroom; `RiskReducing` orders remain permitted under breach (`AC §6.4`).

## Recommended delivery phasing

| Phase | Scope | Unlocked strategies | Key deliverables |
| --- | --- | --- | --- |
| **Phase U1 (Pre-C10, focused usability & core gaps)** | `D-01` (`BreakReset::Carry`, OHLCV bar ports, `Session` bars, `BarRoute.bar_spec_id`, `BinaryOp`), `D-02` (recurring cutoffs, bar marks + collar, rolling snapshot), `D-03` (`Context::position_state`, dual cancel-then-submit batch), `D-04` (`mm-ingest` CSV/Parquet/DBN, `StrategySpec` registry, parallel Rayon `sweep` + overrides, configurable observer, `backtest_summary`) | **S1** (additive gross + equity sizing), **S2** (real L2/MBO + skew), **S4** (Databento NQ 15m grid), **S5** (`SPY/QQQ` 1D ratio), **S6** (`SPY` 1W/1H channel) on **real data** | Run real-data backtests on Destin's Binance/HL bars immediately + newly acquired Equity/Databento NQ/L2/MBO data; zero `v3` breakage on existing 429+29+141 tests. |
| **Phase U2 (Cross-crate multi-venue & cross-margin)** | `D-05` (multi-venue `BTreeMap<u64, VenueSimulator>`, multi-account `Actor`, `sweep_price`, per-leg eligibility, `ImmediateOrder`), `D-06` (`AccountMarginConfig` + exact integer equity & cross-margin `projected_risk`, equity short-locate sim) | **S3** (Hyperliquid maker → Binance IOC hedge) + **Full S1** (enforced 2× cross-margin on crypto perps & equities) | Paired HL+Binance L2/BBO/Trade captures + deterministic checkpoint/replay proof (`RF 0.2 §5` gate). |
| **Phase C10 (Live runtime & connectors)** | Live WS/FIX/REST capture, `mm-venues`, `mm-capture`, `mm-live`, live WAL/recovery, Linux seccomp worker, cross-arch parity | Live paper → production trading | Begins only after Phase U1/U2 real-data offline proofs pass. |

## Decisive examples and proposed golden fixtures

### Worked Example 1 (S3: Skew singularity, HL-only inventory, L2 sweep price & dual-batch hedge)
- **Setup:** `A_hl` (`HL_BTC`, tick `$0.50`, lot `0.001`), `A_bn` (`BN_BTC`, tick `$0.10`, lot `0.001`), `inv_HL = 0`, `inv_BN = 0`, `max_inv = 1.000`, `quote_size = 0.500`, `spread s = $10.00`. Binance book: Bids `0.300 @ $100,000.00`, `0.500 @ $99,999.00` (sweep VWAP for `0.500` = `$99,999.60`, worst = `$99,999.00`); Ask `1.000 @ $100,001.00`.
- **t0 (`x = 0`):** HL Bid = `floor_0.50(99,999.60 - 10.00) = $99,989.50`; HL Ask = `ceil_0.50(100,001.00 + 10.00) = $100,011.00`.
- **t1 (HL Bid fills `+0.500 @ $99,989.50`):** `A_bn` emits `Sell 0.500 IOC @ $99,999.00` → fills `0.300 @ $100,000` + `0.200 @ $99,999` (gross edge `+$5.05`, `inv_BN = -0.500`). HL skew uses **HL inventory only** (`x = 0.5`, ignoring `inv_BN`): Bid widens by `10·0.5/0.5 = +$10.00` → `$99,979.50`; Ask tightens by `10·0.5 = -$5.00` → `$100,006.00`.
- **t2 (HL Bid fills `+0.500` → `inv_HL = +1.000`, `x = 1.0`):** Singularity guard withdraws HL Bid **before** `x/(1-x)` division (Batch 1 on `A_hl`), tightens HL Ask to `$100,001.00` (Batch 2 on `A_hl`), and in the **same engine step** fires `Sell 0.500 IOC` on `A_bn` (not dropped by `A_hl`'s cancel!).
- **Invariant:** After hedge ack, `inv_HL + inv_BN == 0`, zero division-by-zero/NaN, `A_hl` and `A_bn` cash stay physically isolated, and `replay_mmj1` == full run == mid-hedge checkpoint restore.

### Worked Example 2 (S4: CME NQ 15m 200 EMA across break + EOD settlement vs trade avg entry)
- **Break continuity:** Day 1 closes 92 15m bars → 17:00 ET `Event::Break` → Day 2 closes 92 bars (`count = 184`) → Day 3 bar 16 (`count = 200`, `EMA(200) = 20,000.00` becomes `Ready`; current code wipes to `0` at bar 92!).
- **Grid & distribution:** With `mid = 20,040.00`, grid posts 4 buys `20,030 / 20,020 / 20,010 / 20,000`. Fills at `20,030` and `20,020` yield trade `avg_entry = 20,025.00`; same step cancels stale outer bid (Batch 1) and submits `Sell 2 @ 20,035.00` (`RiskReducing`, Batch 2).
- **Overnight settlement:** `SettlementCycleFinalized(20,010.00)` books `-$600` variation (`2·(-15)·$20`) and resets `PositionState.remaining_basis` to `20,010.00`, while strategy's checkpointed fill tracker preserves trade `avg_entry = 20,025.00` so distribution stays at `20,035.00`.

### Worked Example 3 (S1 cross-margin 2× cap + S5 2:1 split neutrality + S6 1W/1H isolation)
- **S1:** Account equity = `$100,000`, `K = 2`, target gross = `2.0× = $200,000` (`$60k+$40k` long, `$50k+$50k` short, net `$0`). Admitted under `GrossLeverageCap(20_000 bps)`; an additional `+$10,000` buy (`$210k > $200k`) rejects with `PlanReject::InsufficientMargin`, while a risk-reducing sell admits.
- **S5:** `SPY = $600`, `QQQ = $500` (`ratio = 1.2000`). On 2:1 `SPY` split (`SPY = $300`, `new_per_old = 2/1`), `series::adjusted` scales prior `SPY` to `$300`, keeping `ratio = 1.2000` continuous with zero false EMA crossover.
- **S6:** `SPY` Friday 16:00 ET emits both `1H` bar (`vol = 5M`, `open = $500`) and `1W` bar (`vol = 180M`, `open = $490`). With `BarRoute.bar_spec_id = Some(SPEC_1H)`, a resting `1H` buy fills strictly against `1H` (`open = $500`, `5M·bps` cap) while `SPEC_1W` updates `Output::{High,Low,Value}` → `1W EMA(10)` without contaminating execution.

### Proposed Golden Verification Fixtures (`F1`–`F10`)

| Fixture | Target | Pass & fail-closed assertions |
| --- | --- | --- |
| **F1** | `mm-ingest` offline pipeline | CSV/Parquet (Binance/HL/Equity) + Databento DBN → `MMB1` + `RefDataSnapshot` + `catalog.json`; corrupt/unordered/missing-spec input fails closed; bit-identical `canonical_payload_sha256` across re-runs. |
| **F2** | `BreakReset::Carry` + `Session` bars (S4/S5/S6) | 15m NQ `Ema(200)` survives CME break and warms at bar 200; still wipes to `Discontinuity` on unscheduled `Event::Gap`; SPY 1D/1W bars pass DST spring/fall & 13:00 ET half-day; bad session bounds fail closed. |
| **F3** | Multi-TF `SPY` 1W H/L/C on 1H (S6) | `Output::{High,Low,Value}` drive 3 `Ema(10)` nodes; `BarRoute.bar_spec_id` fills 1H orders solely on 1H bars (1W volume never leaks into 1H fills); unregistered second bar spec fails closed. |
| **F4** | `SPY/QQQ` 1D ratio + split (S5) | Synchronized cutoff computes split-adjusted `SPY/QQQ` + `EMA(10)-EMA(200)`; 2:1 split in `SPY` produces zero fake ratio jump; missing leg triggers `DeferRebalance`; `BinaryOp::Div(0)` returns `DomainError`. |
| **F5** | Recurring cutoffs + bar marks + collar (S1/S5/S6) | 500-bar 50-asset run succeeds without hitting 256-marker cap; `LatestAcceptedBar` mark tracks live closes; `price_collar_bps` crosses `BarParticipation` with nonzero `half_spread+slippage`; stale bar fails closed. |
| **F6** | Dual-batch `OrderReconciler` + NQ grid (S4) | Fill step cancels stale grid slot (Batch 1) and places distribution sell above trade `avg_entry` (Batch 2) in one step; rejected Batch 2 never rolls back Batch 1 cancel; EOD settlement preserves trade `avg_entry` across restore. |
| **F7** | Real-data S2 + `StrategySpec` + Rayon sweep | `SamplerDataset` → NNLS/XGB/LGB 10k parity → skewed `FairValueQuoter` 8-case parallel Rayon sweep == sequential sweep == permuted sweep (`A == C+B+A`) bit-for-bit on `canonical_digest()`. |
| **F8** | Cross-margin 2× leverage gate (S1) | 50-asset L/S delta-neutral portfolio at `2.0×` gross admits; `+$1` over cap rejects (`InsufficientMargin`); missing mark on open position fails closed; risk-reducing exit admits while breached. |
| **F9** | Multi-venue S3 HL maker → Binance IOC hedge | Paired HL+Binance tapes (`BTreeMap<u64, VenueSimulator>`); HL-only skew exact; `x>=1` withdraws bid without div-by-zero while hedging on Binance; HL feed loss never blocks Binance IOC hedge; partial hedge residual tracked. |
| **F10** | Full replay, checkpoint & `v3`/`v4` isolation | Mid-flight `SimCheckpoint` restore + `replay_mmj1` matches full run bit-for-bit across `F3`, `F6`, `F8`, `F9`; existing C1–C9 `v3` tests stay byte-identical; zero Python/float leaks into core crates. |

## Questions for Astra 6.3

1. **Cross-instrument DAG vs host-synchronized ratio (`N-12`):** Should `SignalGraph` stay strictly single-domain (computing `SPY/QQQ` at a synchronized host cutoff) or is there any clean, lookahead-free case for a multi-domain `Align` node inside `SignalGraph`?
2. **Rust-native S1/S5/S6 vs Python `BarStrategy` scaling (`N-03`):** Given `sandbox-exec` per-bar process spawn latency and the 2 MiB JSON cap, should we invest in rolling-window snapshots for `BarStrategy` (keeping Python research ergonomic for 50-asset multi-year runs), or invest primarily in Rust-native parameterized `StrategySpec`s and reserve `BarStrategy` for small/low-frequency prototypes?
3. **Dual-batch `OrderReconciler` atomicity (`N-11`):** Splitting `[CancelBatch, SubmitReplaceBatch]` inside one engine step solves both S4 grid refresh and S3 HL-withdraw + Binance-IOC-hedge—does committing Batch 1 before planning Batch 2 introduce any subtle OMS `ActiveReplaceLink`, `Sequence`, or `Exposure` edge case compared to keeping single-batch cancel-only?
4. **Bar valuation freshness (`N-02`):** Should `LatestAcceptedBar` valuation live inside `Engine` (auto-updating marks on committed `Schema 5` bars without `OmsInput::Policy` spam) or stay strictly external via a sequencer-generated policy stream (preserving zero-bar-parsing inside `mm-engine::orders`)?
5. **Phase U1 vs U2 boundary:** Do you agree that shipping Phase U1 (`S1-gross`, `S2`, `S4`, `S5`, `S6` + `mm-ingest`) first and gating `S3` multi-venue + `S1` cross-margin in Phase U2 is the right complexity split, or should S3's `BTreeMap<u64, VenueSimulator>` move into U1 because Destin already has Binance & Hyperliquid data on disk?

**Handoff** — Complete (Neon Round 1). Next action: wait for Astra 6.3 Round 1 completion, then proceed to Round 2 (Independent Cross-Examination) by both peers.
