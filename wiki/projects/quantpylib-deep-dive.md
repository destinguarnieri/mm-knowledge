# QuantPyLib Deep Dive (`hangukquant/quantpylib`)

Status: in progress

**December 11 source check.** Reviewed the pinned revision for the [[projects/mm-v05/mm-v05-architecture#11. Targeted source review|MM v05 source review]]. The late-record example in §5 was reproduced with the isolated Python iterator. Other findings come from source inspection. Paths below start at `quantpylib/`.

Full technical source audit of `hangukquant/quantpylib` pinned to commit `b380ac98` (`main`, December 10, 2026; proprietary license — private reference checkout only). Companion to [[projects/open-source-infrastructure|Trading infrastructure review]] and [[projects/monte-deep-dive|Monte Deep Dive]].

**How MM uses this document.** QuantPyLib is evaluated here strictly as an **engineering reference** (not a pre-selected core dependency) for designing a clean, asset-class-agnostic trading system across equities, futures, options, and crypto. Local checkout lives at sibling `../quantpylib` with `origin` push URL set to `DISABLED`.

---

## 1. Executive Summary

QuantPyLib is materially ahead of its public documentation in several low-level infrastructure patterns, while remaining fundamentally crypto-perp-centric under the hood:

- **QBN2 & C++20 ABI parity:** Upgraded from `QBN1` to 8-byte-aligned `QBN2` (schemas `23`/`24`/`25`) with fixed-point `int64` (`1e9` scale) prices/sizes, kernel RX timestamp provenance (`ts_kern_ns`), `IS_DISCONTINUITY` flags, per-block independent `.qbn.zst` zstd frames, and cross-language binary interop against HangukQuant's external C++20 repo (`quantcplib`).
- **Unified live-vs-replay strategy boundary:** `ReplayNode` + `ReplayRuntime` + `ReplayExchange` + `ReplayWrapper` sit behind the exact same `Gateway`, `Feed`, and `OMS` interfaces used in live trading (`examples/example_market_making.py`).
- **Standalone binary execution traces (`QET1`):** `compile_qet()` compiles JSONL traces emitted by `_cplogger` directly into self-describing binary `.qet` files without requiring Grafana Alloy or Loki.
- **Crypto-first scope limits:** `QBN2`'s `MARKET_CODES` only encodes `{unknown, spot, perp}`; `Databento` is an isolated TCP live-stream helper not wired into `Gateway` or `L0`; `Binance` WebSockets/execution are USD-M perpetuals only; and there is no security master, session/auction calendar, corporate-action, futures-roll, options-chain, or FIX/broker execution layer.

### Key Architectural Tradeoffs & Gaps Observed in Source

| # | Area | Source-Verified Observation |
| --- | --- | --- |
| 1 | **Multi-asset & equities/futures/options** | `QBN2` `MARKET_CODES` only defines `{unknown: 0, spot: 1, perp: 2}` (`l0.py:65`). `wrappers/databento.py` is standalone (`AsyncDBNManager`), not in `Exchange`, `Gateway`, or `L0`. No sessions, halts/LULD, corporate actions, rolls, option chains, or broker/FIX routing. |
| 2 | **Binance Spot** | `wrappers/binance.py` is **USD-M perpetuals only** for all WebSockets and execution; `self.spot` has only 2 REST endpoints (`exchange_info`, `ticker_price`). |
| 3 | **Monolithic packaging & pins** | `pyproject.toml` puts all venues + ML/plotting (`matplotlib`, `seaborn`, `scikit-learn`, `statsmodels`, `yfinance`, `starknet-py`, `web3==7.16.0`, `numpy==1.26.4`, `numba==0.59.1`) in core `dependencies`. |
| 4 | **Native build flags & `<format>`** | `extern/quantcplib/instrument/logger/logger.h:10` includes C++20 `<format>` (can trip older AppleClang libc++); `cmake/QuantpylibNative.cmake` applies `-march=native -ffast-math -flto` globally on Clang/GCC. |
| 5 | **`ReplayExchange` & `ReplayNode` limits** | `ReplayExchange` rejects **market, IOC, FOK, `reduce_only`, and conditional orders** (`NotImplementedError`); `ReplayNode` forbids mixing two `market_class` values (e.g. `spot` + `perp`) on the same venue in one replay. |
| 6 | **Disconnect & gap visibility** | Live wrappers (`AsyncWsManager`, Hyperliquid, Binance) **never emit `IS_DISCONTINUITY`** on reconnect and expose **no raw-wire hook**; `OrderbookMaterializerSink` does not validate mid-stream sequence continuity on live deltas. |
| 7 | **Hyperliquid `vault_address` inconsistency** | WS streams, fills, and spot balances use `vault_address or account_address`, but several REST info calls (`orders_open`, `order_status`, `historical_orders`, `account_rate_limits`) hardcode `self.key`. |

---

## 2. Repo Map, Build System & Native C++20 Layer

`quantpylib` builds via `scikit-build-core>=0.10`, `CMake >= 3.20`, `Ninja`, `Cython >= 3.0`, and `nanobind >= 2.0` (`CMAKE_CXX_STANDARD 20`). Vendored C++20 headers live under `quantpylib/extern/`.

| Extension | Language | Source | Purpose |
| --- | --- | --- | --- |
| `_cpmodels` | C++20 (`nanobind`) | `standards/cpmodels/bindings.cpp`, `extern/quantpylib/standards/models/models.hpp` | Fixed-point `int64` (`1e9` scale) `BookUpdate` (88-byte header), `BBAUpdate`, `TradeUpdate` with zero-copy NumPy `data` views and direct QBN byte serialization. |
| `_cporderbook` | C++20 (`nanobind`) | `hft/cporderbook/bindings.cpp`, `extern/quantpylib/hft/orderbook/orderbook.hpp` | `OrderBookVec` (fast MBP L2 + MBO) and `OrderBookMap` (FIFO L3 book with `add_order`, `modify_order`, `cancel_order`, `match_order`, `sweep_level`). |
| `_cplogger` | C++20 (`nanobind`) | `logger/cplogger/bindings.cpp`, `extern/quantcplib/instrument/logger/logger.h` | `METH_FASTCALL` async logger with 32 MiB per-thread buffers (`kLogBufferSize = 1 << 25`), core pinning on Linux/Windows (`utilities/thread.h`), KV and JSON formats. |
| `cfeatures`, `lob`, `bars`, `cringbuffer` | Cython | `CMakeLists.txt:37-40` | Legacy `LOB`, tick/volume/dollar bars, ring buffer, and rolling HFT features. |
| Everything else | Python | `wrappers/`, `gateway/`, `hft/`, `simulator/`, `utilities/` | Exchange REST/WS clients, `AsyncWsManager`, `Gateway`, `Feed`, `L0ArchiveSink`, `OMS`, `ReplayNode`, `ReplayOrderBook`, `QET`, `BaseAlpha`. |

### Build & Packaging Observations

1. **C++20 `<format>`:** `logger.h:10` includes `<format>`, which requires a modern libc++/libstdc++ toolchain.
2. **Global aggressive flags:** `cmake/QuantpylibNative.cmake:20-31` sets `-O3 -march=native -ffast-math -funroll-loops -fomit-frame-pointer -flto` on Clang/GCC. `-ffast-math` relaxes IEEE-754 `NaN`/`Inf` guarantees in numerical extensions; `-march=native` sacrifices cross-CPU wheel portability (acknowledged in `knowledge_base/dependencies.md`).
3. **Flat dependency graph:** All exchange SDKs, web3/starknet stacks, plotting, and ML libraries sit in core `dependencies` with exact pins (`numpy==1.26.4`, `numba==0.59.1`, `scipy==1.13.1`, `pandas==2.2.3`, `web3==7.16.0`), constraining the Python version and coupling live/capture runtime environments to research packages. Only `zstandard` (`[compression]`), `asterdex`, `tests`, `docs`, and `benchmarks` are optional extras.
4. **External C++20 runtime (`quantcplib`):** `quantpylib/tests/interop/README.md` shows HangukQuant maintains an external C++20 repository sharing wire-compatible `QBN2` and `QET1` schemas. Only `models.hpp`, `orderbook.hpp`, and `logger.h` are vendored into `quantpylib/extern/`; native provider parsing remains unimplemented (`knowledge_base/deliverables.md`).

---

## 3. L0 Capture Architecture (`hft/l0.py`, `hft/feed.py`, `hft/materializers.py`)

### QBN2 Binary Format & Sink Design

- **Native event ABI (`standards/models.py`, `models.hpp`):** Fixed-point `int64` (`PRICE_SCALE = SIZE_SCALE = 1_000_000_000`, 9 fractional digits). Every record carries four timestamps (`ts_exch_ns`, `ts_disp_ns`, `ts_recv_ns`, `ts_kern_ns` — `ts_kern_ns` is currently `0` in Python wrappers), a bitmask `flags` (snapshot, timestamp provenance, sort order, side/size presence, `IS_DUMMY`, `IS_DISCONTINUITY`, kernel TS flags), and 3 sequence slots (`seq0`, `seq1`, `seq2`) typed by `seq_type` (`NONE`, `SCALAR`, `RANGE`, `RANGE_WITH_PREV`, `SCALAR_WITH_PREV`).
- **QBN2 container (`hft/l0.py:60-138`):** Magic `QBN2` / block magic `QBLK2`, schema IDs `23` (`l2book`), `24` (`bba`), `25` (`trades`). **8-byte aligned** file headers, block offsets, payloads, and records (mmap-friendly). Each block stores `record_count`, `min/max_ts_exch_ns`, `min/max_ts_recv_ns`, a per-block `local_id -> symbol` dictionary, and a CRC32 checksum.
- **Independent zstd frames:** `compression="zstd"` (`.qbn.zst`) compresses the file header and each sealed block as standalone zstd frames, so `zstd -d` recovers the byte-identical `.qbn` file and reopen recovers from torn tails via reverse magic scanning (`find_zstd_append_offset`) without full decompression.
- **Read and copy costs** (`hft/l0.py:387–465,514–515,1495–1513,2123–2126`). The writer compresses the block header, including time bounds, with the dictionary and payload. Reverse scanning helps recover a torn tail. A reader still needs to decompress the header or consult an external index to select compressed blocks by time. The Python book decoder explicitly requests `copy=True`. Native NumPy views in §2 do not establish zero-copy archive-to-Arrow conversion.
- **Queued writer (`hft/l0.py:950-1118`):** `L0ArchiveSink` decouples disk I/O onto a background worker thread behind `queue.Queue(maxsize=10_000)` with `FAIL` (raise) or `DROP_NEW` (count drops) backpressure. Defaults: `max_payload_bytes=32 MiB`, `max_block_seconds=60.0`, `fsync=False`, `validate_existing=True`, `writer_idle_seconds=180.0`, `writer_retire_interval_records=1000`.
- **Feed fanout (`hft/feed.py`):** `Feed` subscribes via `Gateway` (`standardize_schema=2`), stores the latest event per `FeedId`, fans out to `FeedSink` instances (e.g., `L0ArchiveSink`, `OrderbookMaterializerSink`), and invokes `on_msg`. Bar feeds (`add_bars_feed`, `add_sampling_bars_feed`) are intentionally disabled (`NotImplementedError`) in favor of explicit derived-materializer `FeedSink`s.

### Notable Failure Modes & Design Gaps

1. **Event-driven (non-timer) block sealing:** `L0Writer.write()` (`l0.py:1229-1233`) checks `_block_age_exceeded()` only when the *next* event arrives on that writer. Quiet feeds can hold unsealed records in RAM indefinitely until another event arrives or `flush()`/`close()` runs.
2. **Crypto-only `MARKET_CODES`:** `MARKET_CODES = {"unknown": 0, "spot": 1, "perp": 2}` (`l0.py:65`). `FeedCls.FUTURES` / `OPTIONS` (or equities) raise `KeyError` in `encode_file_header`.
3. **Unused `IS_DISCONTINUITY`:** QBN2 validates and stores `IS_DISCONTINUITY` records (`l0.py:2075`), but no live wrapper emits them on WebSocket disconnect/reconnect.
4. **Approximate cross-feed ordering:** `DailyCaptureFileSystemPolicy` writes separate daily files (`root/<venue>/<market_class>/<feed_type>/YYYY-MM-DD.qbn(.zst)`), stamping wall-clock `ts_recv_ns = time.time_ns()` inside each wrapper's Python handler *after* JSON decode/routing, with no shared monotonic process sequence counter across feeds.
5. **`OrderbookMaterializerSink` gap blindness:** `materializers.py:181-192` applies incoming `BookUpdate`s unconditionally before initial REST snapshot reconciliation completes and never checks `_continues()` on live incremental updates (relying only on optional periodic `reconcile_interval_sec`).

---

## 4. Venue Wrappers & WebSocket Lifecycle

### Shared WebSocket Base (`utilities/subscriptions_manager.py`)

`AsyncWsManager` (base for Hyperliquid, Binance, Bybit, Lighter, Paradex, WooX, Polymarket, QFEX) centralizes connection pooling, resubscription, backoff reconnects, and periodic metrics snapshots. All transport I/O passes through four choke points:
- Connect: `provider_on_connect` / `CONNECTED_EVENT` (L549–559)
- Inbound raw frame (pre-decode): `raw = await state.websocket.recv()` (L584–588)
- Outbound raw frame (pre-send): `await state.websocket.send(payload)` (L778)
- Disconnect: `close_transport` / `DISCONNECTED_EVENT` (L717–724)

It exposes `on_reconnect`, but has **no** pre-decode raw-wire capture hook, **no** `on_disconnect` hook, and defaults `receive_timeout = None` (no silence watchdog unless configured per venue).

### Hyperliquid (`wrappers/hyperliquid.py`, 4,928 lines)

- **Auth & signing:** Main wallet, API/agent wallet (`key=main_address, secret=agent_key`), and `vault_address`; fast `coincurve` secp256k1 signing (`sign_l1_action_fast`); 50-slot `RingBuffer` nonce guard (`get_nonce`).
- **HIP-3 & Unified/Portfolio Margin:** Supports `perp_dexs` (asset index offsets `110000 + i * 10000`, `hip3_only`), spot + perp symbol mapping (`@1..` <-> `BASE/USDC`), and `_resolve_abstraction()` reading USDC collateral from `spot_balances` under `unifiedAccount` / `portfolioMargin`.
- **Market data (Schema 2):** `l2Book` (full 20-level snapshots, `seq_type=NONE`, drops `WsLevel.n` order count, uses stdlib `json.loads`), `bbo` (native `BBAUpdate`, truncating >9 decimals via `_truncate_scaled_decimal`), and `trades` (`seq_type=SCALAR`, `seq0=int(msg["tid"])`, drops `hash`/`users`; per `knowledge_base/liveness/hyperliquid.behavior.md`, `tid` is non-monotonic — dedup key only). No L4 (`StreamL4Book`) support.
- **Private state & quirk:** Separate public (`aws_manager`) and private (`_state_manager`) WS managers; `account_fills_get` paginates `userFillsByTime` and raises at HL's 10,000-fill retention cap. **Quirk:** WS streams, `order_fills`, `order_fills_by_time`, and `spot_balances` use `vault_address or account_address`, whereas `orders_open` (L2547), `orders_open_frontend` (L2559), `account_rate_limits` (L2614), `order_status` (L2629), and `historical_orders` (L2695) hardcode `self.key`.

### Binance (`wrappers/binance.py`, 1,989 lines)

- **USD-M Perpetuals only for WS & execution:** All market-data streams, private user streams (`ORDER_TRADE_UPDATE`, `ACCOUNT_UPDATE`), and order/position/balance endpoints target `fapi.binance.com` / `fstream.binance.com`. `self.spot` (`Spot`, L1769–1809) only implements REST `exchange_info()` and `ticker_price()` (PR #361).
- **USD-M WS engineering:** Implements Binance's post-2026-04-23 routed WS split (`/public` capped at **25 streams/conn** to avoid shard kills, `/market` at **190 streams/conn**, `/private` with 30-min listenKey keepalive), uses `orjson.loads`, and supports diff depth (`RANGE_WITH_PREV`: `U`, `u`, `pu`), partial depth (`5|10|20`), `speed_ms=0`, `@aggTrade` (`RANGE`), and `@bookTicker` (omits `u`, sets `seq_type=NONE`).
- **Operational notes:** `init_client()` always calls `python-binance` `AsyncClient.create()` even for public-only use; no planned 23h socket rotation; `l2_book_mirror` lacks REST snapshot throttling.

### Databento (`wrappers/databento.py`, 327 lines)

- Thin standalone `AsyncDBNManager` wrapping `databento.live.protocol.DatabentoLiveProtocol` over raw TCP (`*.lsg.databento.com:13000`). Not registered in `Exchange` or `Gateway`, does not normalize to schema-2 structs, and does not write to `L0ArchiveSink`.

---

## 5. OMS, Replay Engine, QET & Bar Simulator

### Live-vs-Replay Parity (`hft/oms.py`, `hft/replay*.py`)

Verified in `examples/example_market_making.py`: a strategy operates against a `node` exposing `(gateway, feed, oms, runtime)` and executes unchanged across `LiveNode` (`AsyncioRuntime`) and `BacktestNode` (`ReplayNode` + `ReplayRuntime`).

- **Deterministic async runtime (`ReplayRuntime`):** Nanosecond event heap implementing `now_ns`, `sleep_ns`, `create_task`, `gather`, `every`, and `call_at_ns`. Raises `ReplayError` if strategy code awaits an untracked asyncio primitive — catching wall-clock/nondeterminism leaks at runtime.
- **Dual-route causal replay (`QBNReplay`):** Splits every QBN record into `EXCHANGE_ROUTE` (ordered by `ts_exch_ns`, `lookahead=1000` -> mutates authoritative `ReplayExchange`) and `CLIENT_ROUTE` (ordered by `ts_recv_ns`, `lookahead=0` -> delivers to strategy `Feed`). `ReplayWrapper` separately models `order_outbound_latency_ns`, `cancel_outbound_latency_ns`, `response_inbound_latency_ns`, and `private_socket_rx_latency`.
  - **Tie order** (`hft/replay.py:399–408,604–765,927–955`). The merge compares delivery time, route (exchange first), source ID and source ordinal. Runtime callbacks compare time and insertion ordinal, so the route rule alone cannot predict a timer tie. The routes share a forked reader. Lag between branches can retain records beyond the sorting window.
  - **Reproduced late drops** (`hft/replay_stream.py`, `NearlyOrderedToOrderedIterator`, identity key). For timestamps `[10,9,11]`, client lookahead 0 emitted `[10,11]` and counted one drop. Exchange lookahead 1,000 emitted `[9,10,11]`. With `1…1001` followed by `0`, even lookahead 1,000 dropped the zero. Each route counts late records separately. The example isolates the iterator, using identical keys to show how one route can lose an event permanently.
  - **MM implication.** Preserve original records and identify affected intervals by route. Define a repair or rejection policy before trusting fills. The four delay paths are separate in `hft/replay_wrapper.py:394–396,463–465,742–779`.
- **Pending state before send** (`hft/oms.py:835–858,881–900`). When the exchange has a local orders page, the submit and cancel paths upsert `CREATE_PENDING` or `CANCEL_PENDING` with timestamps before invoking the executor. `standards/portfolio.py:1279–1315` updates local state and optionally logs it. These paths establish ordering but provide no demonstrated durable pre-send barrier.

### Replay Limitations Observed in Source

1. **Limit GTC/ALO only (`replay_exchange.py:15-40`):** `_validate_order_specs()` raises `NotImplementedError` for `ORDER_TYPE_MARKET`, `IOC`, `FOK`, `reduce_only=True`, `price_rule`, TP/SL, trigger orders, and order expiry.
2. **Single `market_class` per venue (`replay.py:835-840`):** `ReplayNode` raises `ReplayError` if two QBN inputs share a `venue` with different `market_class` values (e.g., `spot` + `perp` on the same exchange).
3. **`ReplayOrderBook` (`hft/replay_orderbook.py`):** Projects public L2 + owned private orders onto C++ `OrderBookMap` (FIFO L3) using pluggable `impact_policy` (`BorrowedImpact` vs. `AdditiveImpact`) and `queue_policy` (`FrontCancelQueue` vs. `BackCancelQueue`). Pure Python per-tick loop over `BookUpdate.data`; no funding, margin, or liquidation accounting (only positions, fills, and linear `maker_fee_bps` / `taker_fee_bps`).
4. **Live-client metadata coupling:** `ReplayWrapper.init_client()` calls a `live_client` over HTTP to fetch `contract_specifications()` unless pre-populated offline.

### QET Event Journal (`hft/qet.py`, `hft/qet_compiler.py`)

- Self-describing binary journal (`QET1`, schemas 8–13: orders, fills, position deltas, recovery snapshots) keyed by `(sid, seqno)` for deduplication and bounded reordering (`buffer_size=48`).
- **Recovery limit** (`hft/qet_compiler.py:247–301`). Once the reorder buffer fills, compilation can advance past a missing sequence. Older arrivals can then be treated as duplicates. Preserve QET for forensics and require separate proof of complete intent recovery after restart.
- Ships both a standalone offline compiler (`compile_qet(log_filename, output_qet)` — no Alloy/Loki needed) and a `qet-compiler` HTTP daemon accepting Snappy-compressed Loki protobuf pushes from Grafana Alloy into UTC-daily `.qet` files.
- Known limitation (`knowledge_base/deliverables/native_logger.md`): `_cplogger` singleton is header-only inside the Python extension and not yet shared across separate native C++/Cython modules.

### Cross-Sectional Bar Simulator (`simulator/alpha.py`, `models.py`)

Vectorized pandas/NumPy portfolio simulator (`BaseAlpha`) supporting `MINUTE`/`HOURLY`/`DAILY`, funding rates, vol targeting, positional inertia, linear execution/commission/swap costs, factor analysis, and 4 Monte Carlo permutation tests (`timer_p`, `picker_p`, `trader_p1`, `trader_p2`). Architecturally separate from `hft/OMS` (strategies written here do not run live through `OMS`).

**Fee edge case** (`simulator/alpha.py:514–579`). The loop computes positions but substitutes zero execution, commission and swap fees whenever the latest capital return is zero. The initial return is zero too. Test an opening trade and a flat-price rebalance with nonzero costs. Account for fees from their underlying activity independently of portfolio return.

---

## 6. Cross-Check Against Monte & Multi-Asset Reference Harvest

Comparing QuantPyLib's source directly alongside [[projects/monte-deep-dive|Monte Deep Dive]] highlights what to learn from each and what neither solves for equities, futures, and options:

### Patterns Worth Studying from QuantPyLib
1. **8-byte-aligned fixed-point `int64` binary records (`QBN2`) + independent zstd frames:** Clean, mmap-ready, crash-recoverable archive format with per-block dictionaries and CRC32 checks. See §3 for compressed range selection and recovery limits.
2. **Self-describing binary execution journal (`QET1`):** Out-of-process trace compilation keyed by `(sid, seqno)` with both standalone local compilation and optional streaming ingestion — a strong blueprint for live-vs-replay fill forensics.
3. **Unified MBP + MBO C++20 `OrderBook` (`OrderBookVec` / `OrderBookMap`):** Supporting both aggregated L2 and order-by-order L3 primitives in one native structure is directly relevant for equity/futures MBO (e.g., Databento) alongside L2 venues.
4. **Dual-route causal replay + strict `ReplayRuntime`:** Splitting every captured event into exchange-time truth (`ts_exch_ns`) vs. client-time observation (`ts_recv_ns`), enforcing runtime clock discipline by failing loudly on untracked awaits, and plugging replay directly behind the live `Gateway`/`Feed`/`OMS` boundary.
5. **Local pending state before transmission.** Keep submission and cancellation distinct from acknowledgement. See §5 for restart limits.

### Pitfalls Exposed by Cross-Checking QuantPyLib × Monte
1. **Book-first queue attribution** (`hft/replay_exchange.py:124–140`, `hft/replay_orderbook.py:51–82,186–193,281–307,404–408`). The default is `BackCancelQueue`. The double-decrement concern applies to the selectable `FrontCancelQueue` policy when an L2 reduction already includes a later print. Charging both against the queue ahead can create phantom fills. Compare Monte §7.1 restoration with fixtures for a lagging print, a canceled join behind us and an unrelated cancellation. This is a source-derived risk, not a measured fill error rate.
2. **Silent reconnects & gap blindness:** Neither QPL's `AsyncWsManager` (no silence timeout, no `IS_DISCONTINUITY` emission) nor `OrderbookMaterializerSink` (no live `_continues()` sequence check) enforces Monte's `seeded ∧ ¬stale ∧ ¬gapped ∧ ¬crossed` validity gate.
3. **Event-driven-only flushing:** Checking block age only on the next arriving event risks leaving quiet symbols unsealed across day boundaries; timers/rollover seals should be explicit.
4. **Monolithic dependency graphs & unsafe compiler flags:** Coupling venue SDKs + ML/plotting in one dependency list and compiling financial math with `-ffast-math` / `-march=native` should be avoided in any clean-room design.

### Multi-Asset Gaps Neither QuantPyLib Nor Monte Solves
Both repos are fundamentally built around 24/7 single-leg crypto order books. A true multi-asset system covering **equities, futures, options, and crypto** on equal footing must design these layers natively rather than inheriting them from either reference:
- **Security Master & Instrument Model:** Contract multipliers, variable tick ladders (equities sub-penny/penny, options nickel/dime, futures ticks), expirations, underlying links, option chains (strike, put/call, exercise style), corporate actions (splits, dividends, symbol changes), and futures rolls.
- **Market Sessions & Microstructure State:** Pre-market/RTH/post-market calendars, open/close auctions and imbalances, LULD bands and trading halts, exchange holidays/timezones.
- **Broker / DMA / Clearing Execution:** FIX and broker APIs (not just direct exchange WebSockets), multi-leg/combo orders (spreads, straddles, calendar rolls), short locates and SSR, margin models (Reg T, portfolio margin, SPAN), assignment/exercise/expiration handling, and multi-tier fee/rebate/regulatory (SEC/TAF/OCC) schedules.
- **High-Throughput L3/NBBO/OPRA Data & Simulation:** Order-by-order MBO replay (Databento ITCH/Pillar/CME MDP3), NBBO/consolidated feeds, and options quote-rate volume without Python per-tick bottlenecks.
