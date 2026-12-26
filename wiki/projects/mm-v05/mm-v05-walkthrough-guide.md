# MM v05 Plain-English Walkthrough & Developer Guide

Status: in progress

**Applies to:** `mm_v05@4bf71ee` (Components 1–9 complete, audited, and verified; before Component 10 live connectors).

This guide explains **what every piece of `mm_v05` actually does**, how data and orders flow through the system, how to run the working examples today, and how Python and Rust divide the work—without requiring you to read nine formal design specs first.

---

## 1. The 60-Second Big Picture

`mm_v05` is split into **two halves with one hard rule**:

- **Rust is the deterministic engine room.** It owns market data files, order books, online signals, order management, risk checks, exchange fill simulation, double-entry accounting, and exact session replay. The **exact same Rust engine** runs backtests today and will run live trading in Component 10.
- **Python is the research lab.** You use Python (`Polars`, `PyArrow`, `SciPy`, `XGBoost`, `LightGBM`) to inspect recorded data, compute forward markouts without lookahead leakage, train models, run parallel parameter sweeps in Rust, and prototype slower bar/portfolio strategies. Python **never** holds exchange keys, opens sockets, signs orders, or touches OMS/accounting state.

### How one market event flows end-to-end

```mermaid
flowchart LR
    T["MMB1 Tape<br/>(recorded market data)"] --> S["mm-sim<br/>(latency + Venue/Client split)"]
    S --> B["mm-book<br/>(L3 MBO / L2 MBP book)"]
    B --> G["mm-signals DAG<br/>(Mid, EMA, Microprice, GBDT)"]
    G --> ST["Strategy<br/>(Rust or Python BarStrategy)"]
    ST -->|"Desired: QuoteLadder / TargetPosition"| R["OrderReconciler<br/>(diffs target vs open orders)"]
    R -->|"OrderBatch: Cancel/Replace/Submit"| E["mm-engine + mm-oms<br/>(risk, halts, SMP, order FSM)"]
    E -->|"Fill / Fee / Funding"| A["mm-accounting<br/>(double-entry ledger)"]
    E --> J["MMJ1 Journal<br/>(exact time-travel replay)"]
    J --> P["mm_py + Polars<br/>(datasets, markouts, training, sweeps)"]
```

Every rule in the codebase exists to guarantee three things:
1. **No lookahead:** Backtests cannot see future quotes, future fills, or future contract specs.
2. **No drift between research and production:** Models trained in Python are proven bit-for-bit against Rust before promotion; strategies run through the exact same `Engine::step()` in backtest and live.
3. **No silent money bugs:** Fixed-point integers, double-entry accounting, and fail-closed risk gates make it impossible to silently drop a fill, double-place an order, or miscount cash.

---

## 2. Repository Map (What Lives Where)

`mm_v05` has **9 pure-Rust root crates**, **1 standalone PyO3 bridge crate** (`crates/mm-py`), and **1 Python package tree** (`python/`).

### Rust Core (`mm_v05/crates/`)

| Crate | Plain-English job | Think of it as... |
| --- | --- | --- |
| `mm-types` | Fixed-point `Price(i64)`, `Qty(i128)`, `Money(i128)`, distinct clocks (`ExchTsNs`, `EngineTsNs`), typed IDs (`InstrumentId`, `OrderId`, `SeriesId`). | The unit system that stops you from adding apples to timestamps. |
| `mm-refdata` | Point-in-time Security Master: tick sizes, lot steps, contract multipliers, fee tiers, trading/settlement calendars, splits/rolls. | "What were the exact rules for ES or BTC on Tuesday at 10:03 AM?" |
| `mm-accounting` | Double-entry multi-currency ledger: cash, positions, average basis, realized/unrealized P&L, fees, funding, futures variation margin. | The bank vault and accountant. Every posting group must balance to zero per currency. |
| `mm-format` | Binary storage formats: **`MMB1`** (market data tapes) and **`MMJ1`** (execution replay journals), with zstd compression, CRC32C, and SHA-256 manifests. | The flight recorder and tape deck. |
| `mm-book` | Rebuilds order books from raw feeds: L3 order-by-order (`Mbo` for CME/Databento) and L2 price-level (`Mbp` for Hyperliquid/Binance), plus own-order exclusion. | Live view of what is sitting on the exchange book right now. |
| `mm-oms` | Order finite-state machine: tracks every order from local intent → pending ack → resting → partial fill → cancel/replace → closed, plus risk reservations and reconnect reconciliation. | The air-traffic controller for all open and in-flight orders. |
| `mm-engine` | Single-threaded synchronous event loop (`Engine::step()`). Glues book, OMS, ledger, timers, risk halts, and strategy hooks into one deterministic step function. | The heartbeat of the entire trading system. |
| `mm-sim` | Historical exchange simulator & sweep runner: plays `MMB1` tapes with realistic network latency, separate Venue vs. Client views, fill models (`MboL3Fifo`, `CalibratedL2`, `TopOrBarModel`), fault injection, and checkpoints. | A fake exchange that tries hard *not* to give you unrealistic fills. |
| `mm-signals` | Online zero-allocation signal DAG (12 primitives + NNLS/GBDT inference), `StrategyHost`, and `OrderReconciler`. | Your feature calculator + strategy runner + order differ. |

### Python Bridge & Research Layer

| Path | Plain-English job |
| --- | --- |
| `crates/mm-py` | Standalone PyO3 + Arrow native extension (`mm_py._native`). Excluded from root `Cargo.toml` so the 9 core Rust crates build and test with **zero** Python dependency. |
| `python/mm_py/` | Thin Python wrapper exposing the compiled Rust extension. |
| `python/research/harness/` | Reusable research library: verified `MMB1`/`MMJ1`/`RefData` Arrow/Polars readers, certified dataset publication, offline markouts & 4 lookahead horizons, strict chronological embargo splits, NNLS/XGBoost/LightGBM exporters, 10,000-vector parity promotion gate, and the OS-sandboxed Python `BarStrategy` worker. |
| `python/research/experiments/examples/` | Runnable example strategies (`strategy_1_bar_portfolio.py`, `portfolio_worker.py`, `strategy_2_fair_value_quoter.py`). Excluded from the distributed wheel so production harness code can never accidentally import notebook/experiment code. |
| `python/synthetic.py` | Self-contained end-to-end launcher that builds a temporary synthetic data catalog and runs both Strategy 1 and Strategy 2 (including all 6 model qualifications and Rust sweeps). |
| `python/tests/` | Full `F1`–`F10` end-to-end acceptance suite (`141` pytest tests). |

---

## 3. Five Concepts That Make Everything Click

### Concept 1: Integers, Clocks, and Why Floats Are Quarantined
- Prices are stored as `i64` scaled by **`1e9`** (9 decimal places). Money is `i128` scaled by **`1e12`**. Quantities use per-instrument integer scales.
- Why? Because adding `0.1 + 0.2` in floating point drifts over a million trades and breaks double-entry conservation.
- Floats (`f64`) are allowed **only** inside `mm-signals` (for EMAs, variance, linear/tree model scores) and Python research—never inside `mm-book`, `mm-oms`, `mm-accounting`, `mm-engine`, or `mm-sim`.
- Clocks are separate types (`ExchTsNs` = when the exchange matched it; `EngineTsNs` = when your strategy learned about it). You physically cannot subtract an exchange timestamp from a client timestamp by mistake.
- When `mm_py` exports `i128` columns to Arrow/Polars, it uses lossless 16-byte signed little-endian `FixedSizeBinary(16)` with checked helpers (`to_i64_checked`, `to_decimal128_checked`, `checked_total`) so huge numbers never silently wrap or lose precision.

### Concept 2: Two Views in Simulation (`Venue` vs. `Client`) and 3 Fill Models
In naive backtesters, your strategy sees a tick at `t = 10 ms` and gets filled at `t = 10 ms`. In reality, the book moved while your order was in flight.

`mm-sim` runs **two separate clocks and books**:
1. **Venue view** advances at exchange time (`ExchTsNs`)—that is where your orders actually match.
2. **Client view** advances only after simulated network delay (`EngineTsNs`)—that is what your strategy sees.

Depending on the strategy and data feed, you pick one of three fill models behind the exact same strategy API:
- **`MboL3Fifo`:** Exact order-by-order queue position (for CME futures / Databento MBO feeds).
- **`CalibratedL2`:** Aggregated price-level queue model (for Hyperliquid / Binance L2 feeds) with anti-phantom-fill rules (`book_lead_ns` cancel restoration, power-law cancel splitting, requote detection).
- **`TopOrBarModel` (`BarParticipation`):** Volume-capped bar/top-of-book fills for slower multi-asset bar & portfolio strategies.

Every simulation also writes an **`MMJ1` journal** recording every single input in exact order. Replaying that journal (`replay_mmj1`) reproduces the exact same orders, fills, ledger postings, and final state hash—bit-for-bit, with zero Python running.

### Concept 3: The Signal DAG (`mm-signals`)
Instead of computing indicators ad-hoc inside your strategy loop, you declare them once up front as a **Directed Acyclic Graph (DAG)** and call `freeze()`:

- **Built-in Phase 0 online primitives (12 total):**
  - *Book & trade:* `Midpoint`, `Spread`, `TopImbalance`, `Microprice` (excludes your own resting orders so you don't fool your own fair value!), `SignedTradeFlow`, `PreviousPacket`
  - *Rolling stats:* `Ema`, `EwmaVar`, `SessionBar`
  - *Math & models:* `BinaryOp` (`+`, `-`, `*`, `/`), `LinearCombination` (NNLS), `TreeEnsemble` (XGBoost / LightGBM)
- **Content-addressed handles (`OnlineId<T>`):** Freezing locks topological execution order and hashes each node's inputs, parameters, and `Feature.lineage` SHA-256. You cannot accidentally load an XGBoost model trained on `EMA(10)` into a graph wired to `EMA(20)`—`freeze()` refuses to start (`FreezeError::InvalidModel`).
- **3-Phase Packet Lifecycle (0 steady-state heap allocations):**
  1. **Phase 1 (Update):** Book updates → affected DAG nodes recompute → strategies decide.
  2. **Phase 2 (End-of-Packet):** Bar closes and samplers run.
  3. **Phase 3 (Cleanup):** Single-packet impulses reset and `PreviousPacket` snapshots update (no strategies run).
  - Measured on Apple M1 Max (`--release`, 256-node DAG, 250,000 packets): **`0` allocations**, `~109,000 packets/sec`, `~9.9 µs` p99.

### Concept 4: Declarative Strategies & `OrderReconciler`
Think of **`OrderReconciler`** as **React diffing for open orders**. Your strategy never manually tracks order IDs, pending cancels, or replace chains. On every wake-up (`on_packet`, `on_timer`, or `on_portfolio_cutoff`), your strategy reads its signal handles + current inventory and returns one of four **`Desired`** goals:

- `Desired::QuoteLadder(Vec<Quote>)` — market making: each quote has a fixed `SlotId` (e.g. `Slot(0)` = bid, `Slot(1)` = ask).
- `Desired::TargetPosition(Vec<Target>)` — directional/portfolio: e.g. "I want net `+10` contracts of Asset A."
- `Desired::Hold` — leave working orders alone.
- `Desired::Withdraw` — cancel everything.

`OrderReconciler` diffs your `Desired` goal against what is currently open in `mm-oms`:
- **Unchanged resting quote?** Does nothing (preserves your queue priority!).
- **Price/size moved?** Automatically chooses `NativeModify`, `CancelReplace`, or `Cancel`-only based on that exchange's `ModifySupport`.
- **Order already in flight (pending ack, pending cancel, mid-replace, or ambiguous)?** Waits instead of pipelining a duplicate order.
- **Prices/sizes** are conservatively rounded to the exchange's tick grid (`Floor` buys, `Ceiling` sells) and lot step.
- **Final safety veto:** `OrderReconciler` only emits a proposed `OrderBatch`. `mm-engine` and `mm-oms` re-check gross exposure, halts, self-trade prevention, session hours, and delivery deadlines before anything leaves the engine.

### Concept 5: Leak-Free Research & The 10,000-Vector Model Promotion Gate
Component 9 connects Python research to Rust execution with strict guardrails:

1. **Certified datasets only via sealed replay:** Live in-memory sampling is diagnostic (`certified=False`). To get a `certified=True` `SamplerDataset`, `mm_py.samples(...)` runs a verified single-pass `replay_mmj1` against the sealed journal's final state digest and publishes atomically.
2. **Offline-only labels (`LabelId`):** Forward markouts live strictly in Python (`research/harness/labels.py`) and cannot be imported or wired into the online Rust graph. Markouts always use **current public midpoint → future own-excluding microprice** (never future midpoint, never `exclude_own_orders=False`) across 4 lookahead horizons (`Time`, `TradeCount`, `BboChange`, `BarLookahead`), censoring gaps and stale books.
3. **Strict `< B` chronological embargo:** At every train/val and val/test boundary `B`, an earlier row survives **only if all three** hold: `t + H_max < B`, `label_end_ts < B`, and `availability_ts < B`. Any overlap raises `EmbargoViolation`.
4. **10,000-vector parity gate (`parity.py::promote`):** Before Rust will load any NNLS, XGBoost (raw UBJSON), or LightGBM model, the harness tests **≥10,000 distinct vectors strictly outside the final test set** (validation rows + adversarial threshold probes + path-constrained probes achieving **100% reachable branch coverage**) and requires:
   - **100% leaf & root-to-leaf branch match** between the trainer, raw tree dump, and actual Rust `evaluate_traced` execution (for trees);
   - **`0 ULP` exact bit match** between Rust and an independent Python ordered-binary64 oracle;
   - **Native margin within analytical Higham rounding bound**;
   - **Zero discrete decision flips** (even a tiny rounding difference blocks promotion if it changes a single tick or lot!);
   - **Compiled `release_target` match** (arch + OS + build profile) checked at load time.

---

## 4. How to Run Everything Right Now

All commands below were verified on this Mac (`aarch64-macos`, Rust `1.100.1`, CPython `3.13.1`, `uv`).

### A. Run the pure-Rust core tests (zero Python needed)
```sh
cd /Users/destinguarnieri/Desktop/codebase/mm_v05

# All 429 unit + integration tests in dev mode and DST (optimized + debug-assertions) mode
cargo test --workspace
cargo test --profile dst --workspace

# Run the 256-node zero-allocation release benchmark alone (~2.3s)
cargo test --release -p mm-signals --test probe_256_node_alloc -- --ignored --nocapture
```

### B. Run the standalone `crates/mm-py` Rust bridge tests
```sh
cd /Users/destinguarnieri/Desktop/codebase/mm_v05
cargo test --manifest-path crates/mm-py/Cargo.toml --locked
```

### C. Run the end-to-end Python demo (both Strategy 1 & Strategy 2!)
```sh
cd /Users/destinguarnieri/Desktop/codebase/mm_v05/python

# Sync environment (if you edited Rust code, add --reinstall-package mm-py)
uv sync --locked

# Run the full self-contained demo: Strategy 1 (bar portfolio) + Strategy 2 (6 model quals + Rust sweeps)
uv run --locked python synthetic.py

# Run all 141 Python F1–F10 tests (~2.5 min)
uv run --locked pytest

# Verify locked release wheel builds and imports cleanly outside the repo without experiments/
uv run --locked sh check_wheel.sh
```

---

## 5. Walking Through the Working Strategy Workflows

### Workflow A: Python Bar / Portfolio Strategy (Strategy 1)
When your strategy runs on bars (1m / 1h / daily), you don't have to write the portfolio logic in Rust. You write a normal Python function (`decide(request, snapshot, history)`) that runs inside an **OS-sandboxed child worker** (`sandbox-exec` on macOS, blocking sockets, subprocesses, and filesystem reads outside the runtime/strategy file):

1. **The pure strategy logic** lives in [portfolio_worker.py](file:///Users/destinguarnieri/Desktop/codebase/mm_v05/python/research/experiments/examples/portfolio_worker.py):
   - Receives current marks/positions from Rust + a pinned historical bar prefix.
   - Ranks eligible assets by volume (top 50), computes `EMA(10) - EMA(200)`, picks long top `K` / short bottom `K`, weights by inverse volatility to 2× gross exposure, and returns plain integer targets:
     ```python
     return {"TargetPosition": [[inst_a, +10], [inst_b, -10]]}
     ```
2. **The driver script** lives in [strategy_1_bar_portfolio.py](file:///Users/destinguarnieri/Desktop/codebase/mm_v05/python/research/experiments/examples/strategy_1_bar_portfolio.py):
   - Opens the verified `MMB1` bar tape into Polars (`open_tape("bars")`), wires `BarStrategy(portfolio_worker.py, history=...)`, and calls `simulate({"key": "0", "recipe": "portfolio"}, worker=worker)`.
   - Rust pauses at each bar cutoff, sends the snapshot to the sandboxed worker, receives the integer targets, runs `OrderReconciler → BarParticipation → mm-oms → mm-accounting`, records everything to an `MMJ1` v4 journal, and returns typed Polars tables (`result.tables["orders"]`, `["fills"]`, `["positions"]`, `["postings"]`, `["pnl"]`).
   - Later, `replay(...)` reproduces the entire run in pure Rust without launching Python at all.

### Workflow B: Sub-Second Fair-Value Quoting Strategy (Strategy 2)
For sub-second strategies, **Python trains and proves the model; Rust executes the strategy natively**:

Look at [strategy_2_fair_value_quoter.py](file:///Users/destinguarnieri/Desktop/codebase/mm_v05/python/research/experiments/examples/strategy_2_fair_value_quoter.py):
1. **`samples(...)`** replays a sealed `MMJ1` journal in Rust to publish a certified `SamplerDataset` (`certified=True`) of online features (`Microprice` offset, etc.).
2. **`markouts(data, TimeLookahead(1), key=key)`** computes offline own-excluding `Microprice` forward markouts in Rust/Python.
3. **`Split(windows, [h], validation=..., test=..., embargo_ns=...)`** constructs a strictly leak-free train/validation/test split (`< B` on anchor+horizon, label end, and availability).
4. **`fit("nnls" | XGB | LGB, ...)` + `promote(fit, x, split, discrete=decision, target=release_target())`** trains all three model families and proves each one on 10,000+ vectors against Rust (`evaluate_traced`). Only the validation winner ever touches the final test set (`s.final(...)`).
5. **`sweep([...])`** binds the approved `ModelArtifactManifest` (`model_sha256` + `graph_sha256` + `release_target`) back into the Rust `StrategyHost` and runs native Rust `QuoteLadder` sweeps in parallel under `CalibratedL2` and `MboL3Fifo`, returning Polars tables and canonical digests.

### Workflow C: Writing a Custom Pure-Rust Strategy
When you want custom sub-second execution logic beyond the built-in quote-ladder driver:
- Implement `mm_signals::host::Strategy` on a Rust struct (see the working actors in [checkpoint_components_1_to_8.rs](file:///Users/destinguarnieri/Desktop/codebase/mm_v05/crates/mm-signals/tests/checkpoint_components_1_to_8.rs) for full CME `ES` + Hyperliquid Perp + US equity bar examples).
- Register your signal nodes with `mm_signals::graph::Builder`, freeze the graph, read your `OnlineId<T>` handles inside `on_packet` / `on_timer` / `on_portfolio_cutoff`, and return `DesiredDecision` (`QuoteLadder`, `TargetPosition`, `Hold`, or `Withdraw`).

---

## 6. What Works Today vs. What Is Next

| Area | Status | Notes |
| --- | --- | --- |
| **9 deterministic Rust core crates (C1–C8)** | Ready | `429/429` tests passing (`dev` & `dst`), `0` allocs on 256-node release probe, `0` warnings. |
| **Python bridge, harness, 10k parity gate & sandboxed `BarStrategy` (C9)** | Ready | `29/29` `mm-py` Rust tests + `141/141` Python F1–F10 tests passing on macOS arm64 / CPython 3.13. |
| **Post-C9 Usability Gate (Right Now)** | Next | Enroll real historical data (crypto + equities/futures), run Strategies 1 & 2 on real data, collect ergonomics/API fixes before live work. |
| **Strategy 1 Cross-Margin** | Deferred post-C9 | Today's Strategy 1 runs cleanly under additive gross-risk caps (`KNOWN_LIMITS.md`); portfolio cross-margin offset is a separate upgrade. |
| **Strategy 3 (Hyperliquid Maker → Binance IOC Hedge)** | Deferred post-C9 / Phase 2 | Today's `mm-sim` models one execution venue per run (`D-02 A`). Strategy 3 needs a multi-venue `BTreeMap<VenueId, VenueSimulator>` upgrade + paired Hyperliquid/Binance captures. |
| **Component 10 (Live Capture, Venues & Runtime)** | After usability gate | Live market-data capture, Hyperliquid / Binance / IBKR / Databento adapters, live WAL/recovery, operator controls & monitoring. |

For the complete list of accepted Phase 0 limits (such as Linux worker seccomp qualification and cross-arch x86_64/arm64 release parity), see [KNOWN_LIMITS.md](file:///Users/destinguarnieri/Desktop/codebase/mm_v05/KNOWN_LIMITS.md).

---

## 7. Quick Jargon Cheat Sheet

| Term | Plain-English meaning |
| --- | --- |
| **`MMB1`** | Our compressed binary market-data tape format (L3 MBO, L2 MBP, BBO, trades, bars, status, gaps). |
| **`MMJ1`** | Our execution journal recording every engine input in exact order so any run can be replayed bit-for-bit. |
| **`RefData` / `PIT`** | Point-in-time Security Master (contract rules, tick/lot sizes, splits, calendars) queried strictly *as known at that moment*. |
| **`Kahn freeze`** | Locking the signal DAG into topological execution order before a run starts, verifying every `Feature.lineage` hash. |
| **`Feature.lineage`** | SHA-256 binding a model input to its exact parent signal node, output channel (`Value`/`Offset`/`StdDev`), unit, and anchor. |
| **`Ord` / `v3` vs. `v4`** | Ordinary pure-Rust runs stay byte-identical `v3` checkpoints/journals; runs using Python `BarStrategy` opt into `v4` at genesis. |
| **`CalibratedL2` / `book_lead_ns`** | L2 queue simulator that models exchange book updates arriving slightly before your cancel/fill awareness (e.g. 5 ms on Hyperliquid) to kill phantom fills. |
| **`SamplerDataset`** | Certified (`certified=True`) Parquet/Arrow table of online features built solely by replaying a sealed `MMJ1` journal. |
| **`Embargo (< B)`** | Purging any training row whose forward label window touches or crosses the validation/test boundary `B`. |
| **`Higham bound`** | Analytical floating-point rounding ceiling used to verify XGBoost (`f32`) / LightGBM (`f64`) native sums against Rust's ordered `f64` sum. |
| **`dst` profile** | Cargo build profile (`--profile dst`) with release-speed optimizations AND debug/overflow assertions turned on. |

---

## Related Links

- [[projects/mm-v05/mm-v05-planning-sequence|MM v05 Planning Sequence & Post-C9 Usability Checklist]]
- [[projects/mm-v05/components-1-8-checkpoint-report|Components 1–8 Offline Checkpoint Report]]
- [[projects/mm-v05/research-framework/mm-v05-research-framework|Component 9 Specification (Confirmed Rev 0.2)]]
- [[projects/mm-v05/mm-v05-architecture|MM v05 Architecture Blueprint]]
