# Backend v2 Architecture Blueprint (QuantPyLib Core)

Status: superseded

> **Superseded on 2026-12-10** by [[projects/mm-v05/mm-v05-architecture|MM v05 Architecture Blueprint (Multi-Asset Rust Core)]] and [[projects/v2-multi-asset-foundation-principles|V2 Multi-Asset Foundation Principles]]. Following the source-level audits of [[projects/quantpylib-deep-dive|QuantPyLib]] and [[projects/monte-deep-dive|Monte]], Destin pivoted from a crypto-first QuantPyLib-dependent `backend_v2/` inside `mm_v04` to a clean-slate, asset-class-agnostic Rust-core + Python-research monorepo (`mm_v05`) covering equities, futures, options, and crypto with external repos treated strictly as references. Preserved below as historical design context.

Clean-slate infrastructure blueprint for `mm_v04/backend_v2/`, prepared December 8, 2026 ahead of private repository access to `quantpylib`. See [[projects/open-source-infrastructure|Trading infrastructure review]] for the underlying evaluation of QuantPyLib, Yenwood, Bullet XYZ, Tread.fi, LiquidityMapperFast, and Chronicle Queue.

## Why a clean slate (`backend_v2/`)

Legacy `mm_v04/backend/` carries structural constraints that fight a QuantPyLib-based stack:

- Live trading (`SystemManager`) runs inside a single-worker FastAPI web server process.
- Live runtime (`engine/`, `data_servicev2.py`, `order_manager.py`, `position_manager.py`) and backtesting (`services/backtest/bt_engine.py`, `mock_services.py`) are two separate systems that cannot share strategy or execution code.
- Custom Hyperliquid and Binance WebSocket/REST plumbing, large monolithic ORM/CRUD layers (`models.py`, `crud.py`), and unindexed gigabyte text logs (`trading_system.log`) add maintenance drag without serving tick-level capture or replay.
- Heavy live-money safety context and past strategy code bleed into research sessions when everything lives in one undifferentiated backend package.

Building `backend_v2/` side-by-side inside the `mm_v04` monorepo leaves legacy `backend/` untouched so the Research Journal, `research_mcp`, and existing v1 UI keep working while v2 starts with zero legacy coupling.

## Decided Direction (December 8, 2026)

1. **Pure infra first.** Phase 1 of `backend_v2/` owns market-data capture, replay/simulation, and execution runtime architecture. Research Journal, `research_mcp`, and v1 UI remain on `backend/` for now; a thin Control Plane API is deferred until the core infra is running.
2. **4-package `uv` workspace with scoped `AGENTS.md`.** Separate `core/`, `capture/`, `live/`, and `research/` as independent `uv` workspace packages with strict one-way dependency boundaries enforced by packaging and automated tests, plus directory-scoped `AGENTS.md` files to prevent context bleed and support clean-room research loops.
3. **Local dev first, dedicated Linux host/VPS target.** Build and verify locally on Apple Silicon macOS (verified prereqs: `cmake 4.5.1`, `ninja 1.13.2`, Xcode CLT `AppleClang 15.0.0` with C++20, Python `3.11.6`, `uv`). Design process supervision and storage for a dedicated Linux host/VPS with local NVMe and S3 archival for always-on capture and live runs.
4. **QuantPyLib consumption.** Start as a local editable sibling checkout (`../quantpylib`) during the Day-1 source audit, with a strong likelihood of maintaining a private fork if we need Yenwood-style pre-normalization raw-wire capture hooks, Hyperliquid edge-case endpoints, or venue patches.
5. **Day-1 capture scope.** **Hyperliquid + Binance (perp + spot)** across `l2book`, `bba`, and `trades`. Keep venue and market-class boundaries clean for later equities expansion (e.g., Databento) without blocking crypto Phase 1.

## Replacement Map (v1 vs. v2)

| Layer | Legacy `backend/` (frozen / retired over time) | `backend_v2/` |
| --- | --- | --- |
| Venue connectivity | `hyperliquid_client.py`, `binance_usdm_client.py`, `data_servicev2.py`, `account_ws_pool.py` | QuantPyLib `wrappers` + `Gateway` + `Feed` |
| Market-data capture | Postgres candle cache + custom fetchers | `capture/` (`mm-capture`) via `L0ArchiveSink` writing daily `.qbn` flat files + optional raw-wire tap |
| Order book & OMS | `order_manager.py`, `position_manager.py`, custom WS reconciliation | QuantPyLib `hft.orderbook` (C++/`nanobind`) + `hft.oms` |
| Live vs. replay engine | Separate `SystemManager`/`engine/` vs. `bt_engine.py`/`mock_services.py` | Promoted `core/` strategies running live in `live/` or via `ReplayRuntime` / `ReplayOrderBook` in `research/harness/`, plus `simulator` for cross-sectional bars |
| Execution forensics | `trading_system.log` + DB rows | QuantPyLib native logger -> Alloy -> `QET` compiler -> daily `.qet` traces |
| MM-owned domain code | Mixed across routes, services, and hubs | Pure causal math & promoted strategies (`core/`), public L0 recorder (`capture/`), risk/kill-switch guardrails & supervision (`live/`), clean-room harness & experiments (`research/`) |

## Four-Layer Workspace Architecture & Dependency DAG

```text
                ┌───────────────┐
                │     core/     │  Pure causal math, features, sizing,
                │   (mm-core)   │  shared schemas & promoted strategy logic
                └───────▲───────┘  (NO keys, NO network, NO disk I/O, NO wall-clock)
                        │
        ┌───────────────┼───────────────┐
        │               │               │
┌───────┴───────┐ ┌─────┴───────┐ ┌─────┴───────────┐
│   capture/    │ │    live/    │ │    research/    │
│ (mm-capture)  │ │  (mm-live)  │ │  (mm-research)  │
└───────────────┘ └─────────────┘ └─────────────────┘
 Public L0 QBN     Money-sensitive  harness/ (clean contract)
 recorder + S3     OMS, risk caps,  + experiments/ (isolated)
 (NO keys/orders)  QET, systemd     (NEVER imported by live/)
```

### Enforced Dependency Rules

- `mm-core`: imports only lightweight shared libs (and later QuantPyLib pure types/interfaces); **never** imports `mm_capture`, `mm_live`, or `mm_research`.
- `mm-capture`: may import `mm_core` (+ `quantpylib` public feeds/L0); **never** imports `mm_live` or `mm_research`. Zero private keys, zero order placement.
- `mm-live`: may import `mm_core` (+ `quantpylib` live Gateway/OMS); **never** imports `mm_research`. Keeps production builds free of ML/plotting dependencies.
- `mm-research`: may import `mm_core` (+ `quantpylib` replay/simulator + ML/research libs); **never** imports `mm_live`.
- Inside `research/`: `harness/` defines the clean data + replay + cost + evaluator contract and **never** imports `experiments/`. Clean-room discovery agents read `harness/` and `core/` without anchoring on past `experiments/` (or historical wiki studies unless explicitly requested).

### Scoped `AGENTS.md` Strategy

- `backend_v2/AGENTS.md`: tiny ~20-line router pointing to layer `AGENTS.md` files and the dependency DAG.
- `backend_v2/capture/AGENTS.md`: public-feed data integrity, timestamp/gap/reconnect hygiene, zero secrets.
- `backend_v2/live/AGENTS.md`: **all** Safety First, High-Risk, live-capital authorization, dedicated-account, and kill-switch rules live here.
- `backend_v2/research/AGENTS.md`: discovery-first iteration, strict causal/OOS hygiene, and clean-room rules (ignore `experiments/` and prior wiki studies when running clean-room discovery).
- Note on workspace root: while `mm_v04/AGENTS.md` remains at repo root for legacy v1 safety, open `backend_v2/research/` directly as the workspace root for true clean-room research sessions.

## Process & Runtime Topology

Separate runtime concerns into independent processes so UI restarts, research workloads, and disk/network I/O never contend with live market capture or order management:

1. **L0 Capture Worker (`mm-capture`)**
   - Always-on async process running QuantPyLib `Gateway` + `Feed` + `L0ArchiveSink`.
   - Subscribes to Hyperliquid and Binance (perp + spot: `l2book`, `bba`, `trades`) and writes daily `.qbn` files (`QBN1`/`QBLK1` blocks with symbol dictionaries, `ts_exch_ns`/`ts_recv_ns`, and CRC32 checksums).
   - Exposes lightweight health/drop/lag/reconnect metrics; never shares a process with live trading or FastAPI.
2. **Execution / Strategy Runner (`mm-run`)**
   - Dedicated process per strategy or account group running QuantPyLib `Gateway` + `Feed` + `OMS` + native trace logger.
   - Enforces MM-owned risk/inventory guardrails and Yenwood's separated `observe state -> compute desired orders -> reconcile` loop.
   - Never hosted inside a web server process.
3. **Trace Compiler (`mm-journal` / Alloy + QET)**
   - Out-of-process consumer tailing native JSONL traces and compiling ordered, deduplicated daily `.qet` files for live-vs-replay fill investigation.
4. **Research & Replay (`mm-replay` / `mm-sim`)**
   - On-demand CLI and Python library in `research/harness/` running the exact same promoted `core/` strategy code over captured `.qbn` archives via `ReplayRuntime` + `ReplayOrderBook` (configurable impact and cancel-queue policies) and bar-level cross-sectional studies via QuantPyLib `simulator`.
   - Uses shared `core/` derived-feature builders (such as LiquidityMapperFast-style 1-second cross-venue flow) so live consumers and `.qbn` replay execute identical math.
5. **Thin Control Plane API (Deferred)**
   - Added later only when frontend Monitoring/Terminal (or a Tauri/Electron desktop wrapper) needs visibility or bounded lifecycle commands; reads telemetry/state rather than owning the live loop.

## Monorepo Layout (`mm_v04/backend_v2/`)

```text
backend_v2/
├── AGENTS.md                       # Tiny router (~20 lines)
├── pyproject.toml                  # uv workspace root (Python >=3.11, ruff, mypy --strict, pytest)
├── uv.lock
├── configs/                        # Declarative capture, venue, and risk configs (no secrets)
├── deploy/
│   ├── Dockerfile                  # Multi-stage Linux build (C++20 compiler, CMake, Ninja)
│   └── systemd/                    # Linux host/VPS units (mm-capture, mm-run@, s3-sync timer)
├── core/                           # uv workspace member: mm-core
│   ├── pyproject.toml
│   └── src/mm_core/
│       ├── types/                  # Venue, market class, feed type, order intent, risk/event schemas
│       ├── math/                   # Pure synchronous causal indicators, sizing, portfolio math
│       ├── features/               # Deterministic streaming feature builders (1s flow, imbalance)
│       └── strategies/             # Promoted strategies (Yenwood state -> desired -> reconcile)
├── capture/                        # uv workspace member: mm-capture
│   ├── AGENTS.md
│   ├── pyproject.toml
│   └── src/mm_capture/
│       ├── config.py               # Capture universe & QBN storage policy config
│       ├── runner.py               # L0ArchiveSink lifecycle & reconnect/drop telemetry
│       ├── archival.py             # Sealed daily .qbn S3 archival & retention planner
│       └── cli.py                  # Entrypoint: mm-capture
├── live/                           # uv workspace member: mm-live
│   ├── AGENTS.md
│   ├── pyproject.toml
│   └── src/mm_live/
│       ├── risk.py                 # Hard position/notional/drawdown caps & kill-switch guardrails
│       ├── reconcile.py            # Live order intent reconciler wrapping QuantPyLib OMS
│       ├── runner.py               # Isolated per-strategy/account live runtime + QET trace hook
│       └── cli.py                  # Entrypoint: mm-run
├── research/                       # uv workspace member: mm-research
│   ├── AGENTS.md
│   ├── pyproject.toml
│   ├── src/mm_research/
│   │   ├── harness/                # Clean contract: QBN loader, ReplayOrderBook runner, cost/evaluator, bar sim
│   │   └── cli.py                  # Entrypoints: mm-replay, mm-sim
│   └── experiments/                # Isolated per-study prototypes (never imported by harness/ or live/)
└── tests/                          # Workspace-level import boundary, core math, risk, and config tests
```

## Storage & Linux VPS Layout

### Local NVMe directory tree

```text
/var/lib/mm/
├── qbn/<venue>/<market_class>/<feed_type>/YYYY-MM-DD.qbn   # L0 normalized market data
├── qet/<strategy_or_account>/YYYY-MM-DD.qet                # Compiled execution traces
├── raw/<venue>/YYYY-MM-DD/...                              # Optional Yenwood pre-normalization captures
└── derived/...                                             # Rebuildable Parquet/1s-flow/bar caches
```

### Data & host rules

- **No tick data in Postgres.** Market data and execution traces stay in append-only binary flat files (`.qbn`, `.qet`). If a future Control Plane uses Postgres, restrict it to low-frequency metadata (accounts, config revisions, run index, journal links).
- **S3 archival sync.** Sync only closed/sealed daily `.qbn` and `.qet` files (prior completed UTC dates with checksum verification) to S3; keep a rolling hot window on local NVMe sized to active research needs.
- **Host clock & tooling.** Run `chrony`/NTP on the Linux host so `ts_exch_ns` vs. `ts_recv_ns` latency telemetry stays meaningful; provision GCC 14+ (or modern Clang), `cmake`, and `ninja` for native QuantPyLib C++20 builds.

## Safety & Engineering Invariants

- **Deterministic decision core (Yenwood Steps 3 & 6).** `mm-core` reads timestamps exclusively from event records — never wall-clock time — so live and replayed sessions match.
- **MM-owned risk layer.** Position/notional caps, drawdown/loss halts, stale-feed pulls, and explicit flatten/kill-switch paths live in `mm-live` outside individual strategy logic.
- **Dedicated account isolation.** Keep dedicated accounts/vaults per live strategy and separate startup, exchange state synchronization, and explicit flattening.
- **Live-capital authorization.** Secrets remain outside git and config files; no live trading startup, order/position mutation, or cloud deployment without explicit authorization.

## Day-1 Source Audit Checklist (Once `quantpylib` Access Arrives)

Public-doc claims to verify directly against the cloned source before writing live QuantPyLib adapters:

1. **Build & dependency compatibility**
   - Clone to sibling `../quantpylib` and install into the `backend_v2` `uv` workspace (`Python 3.11`, `AppleClang 15`, `cmake 4.5.1`, `ninja 1.13.2`).
   - Record any C++20 stdlib gaps (whether Homebrew `llvm` is needed) or `cmake 4.x` policy flags, and audit `pyproject.toml` dependencies/extras.
2. **L0 capture contract (`quantpylib.hft.l0` + `Feed`)**
   - Verify `L0ArchiveSink` queue overflow policy, block-seal thresholds (`max_payload_bytes`, `max_block_seconds`), fsync semantics, and interrupted-tail recovery.
   - Verify whether Binance spot + perp and Hyperliquid spot + perp map cleanly into `DailyCaptureFileSystemPolicy` (`venue/market_class/feed_type/YYYY-MM-DD.qbn`) without ticker collisions.
   - Check whether all MM-needed fields survive normalization and whether cross-feed arrival order is recoverable.
3. **Venue wrappers (`hyperliquid`, `binance`, `databento`)**
   - Inspect Hyperliquid auth (main wallet, API/agent wallet, vault address), HIP-3 support, rate-limit handling, WS reconnect/resubscription, and private order/fill stream coverage.
   - Inspect where a Yenwood Step 1 raw-wire message + connect/disconnect tap could hook in cleanly -> use this to finalize the **private fork vs. upstream** decision.
4. **Replay, OMS & native types (`hft.oms`, `hft.replay`, `ReplayOrderBook`, `QET`)**
   - Inspect QuantPyLib's native Mode-2 / C++ `nanobind` market-data and execution structs so `backend_v2/` builds directly on its real types/interfaces instead of inventing parallel wrapper schemas.
   - Trace the exact strategy contract shared between live `OMS` and `ReplayRuntime`.
   - Inspect `ReplayOrderBook` impact (`BorrowedImpact`, `AdditiveImpact`) and queue (`BackCancelQueue`, `FrontCancelQueue`) implementations.
   - Check `QET` native logger + compiler packaging and whether local dev can compile `.qet` without full Grafana Alloy setup.

## Phased Rollout

- **Phase 0 — Source Audit & Purpose-Built Scaffold:** Wait for `quantpylib` access, clone `../quantpylib`, execute the Day-1 checklist, finalize fork vs. upstream, and then scaffold `backend_v2/` purposefully around QuantPyLib's real interfaces (no pre-built speculative schemas or stubs).
- **Phase 1 — L0 Capture (Zero Capital Risk):** Connect `mm-capture` to QuantPyLib `Feed` + `L0ArchiveSink` for Hyperliquid + Binance (perp + spot: `l2book`, `bba`, `trades`); verify burst + forced-disconnect recovery (drops, sequence gaps, CRC, live vs. replayed 1-second flow parity); validate `systemd` + NVMe + S3 sync on Linux VPS.
- **Phase 2 — Tick Replay & Research Harness:** Wire `mm-research` (`harness/`) over captured `.qbn` files, trace a resting Hyperliquid order through `ReplayOrderBook` queue/impact models, and evaluate `simulator` for cross-sectional bar research.
- **Phase 3 — Execution Runner, Guardrails & QET Forensics:** Connect `mm-live` (`mm-run`) to QuantPyLib `Gateway` + `OMS` + `QET` trace compilation behind `mm_live.risk` guardrails; verify end-to-end live-vs-replay parity before any live capital authorization.
- **Phase 4 — Equities & Control Plane (Later):** Add Databento/equities venue adapters and a thin Control Plane API / Tauri or Electron desktop wrapper once the core crypto infra is proven.
