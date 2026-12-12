# Monte Deep Dive (`monad-xyz/monte`)

Status: in progress

**December 11 source check.** Reviewed the pinned revision by inspection for the [[projects/mm-v05/mm-v05-architecture#11. Targeted source review|MM v05 source review]]. Paths in the follow-up notes start at `crates/` unless stated otherwise. No integration tests or benchmarks were run. The original `backend_v2` recommendations in §10 are historical.

Full technical audit of [`monad-xyz/monte`](https://github.com/monad-xyz/monte) pinned to commit `78067d0c9104c7aea03e1241767ebe8bc58d6885` (December 10, 2026; Apache 2.0), led by Monad co-founder Keone Hon (ex-Jump Trading). Companion to [[projects/open-source-infrastructure#Monte — Monad’s Rust/Python market-data, simulation and execution stack|Trading infrastructure review]] and [[projects/backend-v2-architecture|Backend v2 Architecture Blueprint]].

**How MM uses this document.** Monte is an engineering reference for [[projects/mm-v05/mm-v05-architecture|MM v05]]. The review covers recording, market data, execution, simulation, research and operator tooling. The earlier `backend_v2` plan has been superseded.

---

## 1. Architecture, Crate Graph & Engineering Discipline

### 1.1 Workspace & One-Way Dependency DAG (`crates/README.md`)

Monte is an 18-crate Rust workspace paired with a stdlib-only core Python package (`src/monte/`). **Rust runs every performance-critical path** (recorders, backfills, feeds, signals, actors, risk, OMS, simulator, live bot, LiveViewer); **Python constructs immutable JSON configs, orchestrates binaries, fits models, and runs post-trade analysis.**

```text
core, config, feed
  -> signals, engine, actors, execution, post_trade
    -> strategy, simulator
      -> venues, market_data
        -> market_data_recorder, market_data_backfill, live_viewer, signal_sampling
          -> runtime
```

- **Deterministic object identity:** Every Python config object serializes to canonical sorted JSON and hashes to `{Type}:{sha256[:16]}`. Nested signals reference dependencies by ID. Rust validates configs strictly (`#[serde(deny_unknown_fields)]` across all config structs so typos like `max_short_postion` fail `--dry-run` instead of silently disabling risk gates), rejecting duplicate IDs, missing refs, and cycles.
- **Single-book architecture:** Recorders maintain the authoritative venue book; each consumer (`monte_bot`, `live_viewer`) reconstructs its own via `MarketDataEngine`. Nothing downstream of `MarketDataEngine` keeps a book.
- **Toolchain & allocator (`Cargo.toml`, `rust-toolchain.toml`):** Rust `1.95.0`, edition `2024`, resolver `3`, `tikv-jemallocator = "0.6"`. Critical signing crates are pinned to exact reviewed versions (`goldilocks-crypto = "=0.1.2"`, `poseidon-hash = "=0.1.4"`, `ed25519-dalek = "=2.2.0"`, plus `zeroize` and `subtle`). `deny.toml` bans `openssl-sys` (enforcing `rustls-tls`), unknown registries, and unknown git deps; daily `cargo deny check advisories bans sources` runs in CI.

### 1.2 Three-Tier Cargo Profiles & Determinism Lints

- **Dev profile optimization (`Cargo.toml`):** `[profile.dev]` uses `debug = "line-tables-only"`, builds all third-party deps at `opt-level = 2, debug = false` (Avro/zstd/serde/crypto stay fast and build size drops from ~12 GB), builds 8 small hot-loop replay/sim crates (`core`, `feed`, `engine`, `signals`, `actors`, `simulator`, `strategy`, `signal-sampling`) at `opt-level = 1` with `debug_assert!` and overflow checks active, and leaves heavy crates (`venues`, `market_data`, `runtime`) at `opt-level = 0` for fast incremental builds.
- **DST profile (`[profile.dst]`):** Inherits `release` with `incremental = true`, `codegen-units = 256`, `debug-assertions = true`, `overflow-checks = true` — 6–8× faster than `dev` with 2.4–5 s incremental rebuilds for multi-seed Deterministic Simulation Testing. Never shipped to production.
- **Hard-enforced Clippy determinism (`crates/{engine,signals,actors,strategy,simulator}/clippy.toml`):** Every deterministic crate shares a 60-line `clippy.toml` that hard-bans (`disallowed_methods/types = deny`):
  1. `std::time::SystemTime::now` (must use simulated/event timestamps or `monte_core::clock`).
  2. All 50 platform `f64::*` / `f32::*` transcendentals (`exp`, `ln`, `powf`, `sin`, `cos`, `atan2`, etc.) because OS `libm` rounds differently across platforms — forces pure-Rust `libm::*`.
  3. `std::collections::HashMap` and `HashSet` — forces `BTreeMap` / `BTreeSet` for deterministic iteration order.
  4. Workspace-wide `await_holding_lock = deny`.
- **Mechanical CI invariants (`scripts/check_repo_invariants.py`):**
  - Blocks `#[derive(Debug)]` on any non-test Rust struct containing secret field names (`private_key`, `api_secret`, `secret_key`, `signing_key`, `passphrase`).
  - Python AST check forbids markout code from calling `Midpoint(...)` or calling `Microprice(...)` without `exclude_own_orders=True`.
  - Enforces exact parity of `RENAMED_VENUES` between Rust (`crates/core/src/lib.rs`) and Python (`src/monte/market_data/venue_names.py`).
  - Caps production `.rs` (excluding inline `#[cfg(test)]`) and `.py` files at `MAX_PROD_LOC = 1000` with ratcheted legacy ceilings.
- **Private separation without forking (`docs/core-workflow/extension-repo.md`, `control-repo-example/`):**
  - **Extension repo:** Private standalone Rust crate adding custom `Signal`s to `SignalRegistry::with_builtins()` via thin `signal_sampling`/`strategy_simulation`/`monte_bot` wrappers; stamps both upstream and extension git commits on startup; builds cleanly through `build-release.sh --extension-manifest`.
  - **Control repo (`$MONTE_CONTROL_REPO`):** Private code-free Git repo holding `deploy/colos.csv`, host/service JSONs, and 5-digit monotonic `prod/strategies/NNNNN_<name>/` directories. Deployment scripts default to dry-run (`--execute` required), refuse placeholder RFC 5737 IPs, and reject any uncommitted, untracked, or git-ignored config files on `--execute`.

---

## 2. Market-Data Recording, Avro Storage & Live Stream

### 2.1 Recorder Taxonomy & Process-Per-Connection Rule (`docs/architecture/recording.md`)

| Kind | Venues | Writer | Can Re-fetch? | Book Image Cadence |
| --- | --- | --- | --- | --- |
| WS full snapshot/msg | Hyperliquid (`l2`+`bbo`+`trades`), Upbit (`orderbook` 30), legacy Binance `partial` | `RotatingAvroWriter` | No | Every book msg (~540 ms HL, ~100 ms Upbit) |
| WS sequenced/merged/checksummed | Binance diff (`depth@100ms`+REST), Bitget (`books50`), Bybit (4-depth merge), CDC (`book.50`), Gate (`obu`), Kraken (`book` 1000+CRC32), KuCoin (`obu`) | `RotatingAvroWriter` | No | Start/gap + synthetic image every UTC minute (`IMAGE_INTERVAL_NS = 60 s`, tick `100 ms`) |
| WS subscribe-only snapshot | Coinbase (`level2`), OKX (`books` 400), Lighter (`order_book`) | `RotatingAvroWriter` | No | Subscribe only (no periodic images) |
| WS custom writer | HelloTrade (`orderbook` ~20 lvls) | Own writer | No | Every book msg (~100 ms) |
| Market-data API | Databento (`MBP-1`, `CMBP-1`, `MBP-10`, `MBO`) | `RotatingAvroWriter` + `databento_backfill` | Yes (historical API) | Every msg (`MBP`/`CMBP`); start + 1 min (`MBO`) |
| On-chain order-by-order | Crystal, KURU2, Perpl (Kuru v1 retired) | `OnchainVenue` engine | Yes (chain logs) | Start + market join + every UTC minute |
| On-chain CLMM pool | UNIV3, UNIV4 | `OnchainVenue` engine | Yes (chain logs) | Pool state every UTC minute (501 levels/side drawn) |

- **Fail-loud disconnect rule:** Every WS recorder exits with an error on any socket close, Close frame, or silence (`DEFAULT_SILENCE_LIMIT = 60 s`) so `systemd` restarts it (~5 s) and every gap appears explicitly in segment filenames.
- **One unit per category:** Binance, Bitget, Bybit, Gate, KuCoin, and OKX run separate systemd units per category (`<VENUE>_CATEGORY`). *Battle scar:* running spot and perp in one process let a dead category go unrecorded while the surviving category kept the process alive.
- **Signals:** `ShutdownSignal` registers `SIGINT` + `SIGTERM` before connecting; systemd stops recorders via `SIGINT` with a 60 s grace period.

### 2.2 Avro Storage, Segment Locking & Crash Recovery (`avro_files.rs`, `rotating_writer.rs`, `process_lock.rs`)

- **Path layout:** `<MARKET_DATA_ROOT>/<venue>/[<category>/]<stream>/<market_dir>/YYYY/MM/DD/<start_ns>_<end_ns>.avro`, where `MARKET_DATA_ROOT` is `/data/market_data/{colo}`.
- **UTC-aligned windows:** `SEGMENT_SECONDS = 900` (`:00`, `:15`, `:30`, `:45`). First window starts at `recording_start_ns`; final window caps at `segment_end_ns.min(now_ns)` so a segment never claims coverage it lacks. File discovery applies `FILE_SEARCH_SLACK_NS = 1 s` on each side for legacy archives.
- **Avro OCF tuning (`avro_files.rs`):**
  - `AVRO_BLOCK_SIZE = 1_000_000` (1 MB vs `apache-avro` default 16 KB). *Benchmark:* on 6 large exchange segments at `zstd` level 19, 1 MB blocks used **0.670×** the bytes of 16 KB blocks (vs 0.699× for 256 KB) in **2/3 the CPU time**. Tradeoff: 1 MB upfront per market writer, and `kill -9`/power loss drops unflushed rows.
  - Enums prepend `"Reserved0"` at index 0 (`["Reserved0", "Buy", "Sell"]`) to catch zero-initialized fields.
  - Every OCF header embeds `window_start_ns`, `window_end_ns`, and the venue-resolved `market_definition` JSON (zero checked-in market configs; 12 CEX/DEX recorders hot-reload `MARKET_DATA_RECORDED_INSTRUMENTS` every 60 s on `(mtime, len)`).
  - Archives and live envelopes store **raw decoded venue quantities**; base-unit conversion happens at read time via `crates/market_data/config/instrument-metadata.json` (`CONTRACT_SIZED_VENUES` = Gate USDT perps, KuCoin linear perps, OKX swaps; missing/mismatched multiplier fails startup, replay, and live consumption).
- **Hardened OS directory locks (`archive_lock.rs`, `process_lock.rs`):** Exclusive `.writer.lock` per venue (or exclusive category + shared venue lock, category first). Opens dir with `O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC`, verifies owner is `euid`/root and not group/world writable (`0o022`), opens lock with `O_NOFOLLOW | O_NONBLOCK` mode `0600`, verifies `S_IFREG`, `st_uid == euid`, `st_nlink == 1` (blocks symlink, FIFO, and hardlink attacks).
- **Crash recovery & spool hygiene (`rotating_writer.rs`, `avro_files.rs`):**
  - On startup, scans for unfinalized `<start_ns>.avro` files; deletes 0-row/torn-header files, rescues readable prefix before any torn tail block via `.avro.recovering` + `sync_all()` + atomic rename, finalizes to `<start_ns>_<last_readable_ts>.avro`, and announces to `MARKET_DATA_SEGMENT_SPOOL` (required at startup; `none` opts out). If spool write fails after rename, rolls the file back to `<start_ns>.avro`.
  - *Spool collision battle scar:* Event filenames include an `AtomicU64` sequence (`segment-<start>-<stop>-<pid>-<nanos>-<seq>.json`) written with `O_CREAT | O_EXCL` + `sync_all()` + rename. Previously, multiple market threads closing the same 15-min boundary in the same nanosecond truncated each other’s `.tmp` file.

### 2.3 WebSocket Hot Path & Background Writer (`recorder_websocket.rs`, `background_avro_writer.rs`)

- **Socket tuning:** `TCP_NODELAY = true`, `SO_BUSY_POLL = 50 µs` (Linux), `WebSocketConfig::read_buffer_size(16 KiB)`.
  - *16 KiB buffer battle scar:* `tungstenite` defaults to 128 KiB and zeroes the entire buffer before every read even though TLS records are ≤16 KiB; that `memset` was **~50% of all instructions** on the feed thread.
- **`ReadStamped<S>` (`AsyncRead` beneath TLS):**
  - Stamps `last_read_ns` (`AtomicI64`) immediately on raw bytes read, *before* TLS decrypt, WS framing, or JSON parse, so full processing cost appears in `published_ts_ns - received_ts_ns`.
  - Re-arms `TCP_QUICKACK` only on `Poll::Pending && unacked` (off the hot path). *Battle scar:* publish-only/receive-only WS recorders send almost nothing to exchanges, triggering Linux delayed-ACK which caused Nagle-enabled venues to batch ~30 small messages up to **1 ms late**. Linux clears `TCP_QUICKACK` after each ACK, so re-arming on every drain is mandatory.
- **`ReadyFrames` + `LiveBatcher` + `BackgroundAvroWriter::hold_with`:**
  - After `ws.next().await` yields the first frame, `ReadyFrames` sets `buffered_only = true` (zero syscalls on `poll_read`) and drains up to `MAX_READY_FRAMES = 256` decrypted frames from the same socket read, all sharing `last_read_ns`.
  - `LiveBatcher` groups frames per market into one envelope with one `publisher_sequence` (also stamped on archive rows) and inserts `RowBoundary` markers between consecutive rows’ `BookDelta`s so live consumers fold deltas identically to replay.
  - Archive rows are deferred via `hold_with(ts, closure)` and only serialized and queued onto the `mpsc::sync_channel(65_536)` background writer **after** `LiveBatcher::flush()` writes to NATS, so neither Avro `Value` construction nor waking the writer thread delays live quotes. Measured overhead: **~3 µs median**, **lower p99**.
  - Writer threads call `leave_feed_cpu()` and lower priority to `nice 10` (deliberately not `SCHED_IDLE`, which can starve the 65,536 queue and stall the feed thread).

### 2.4 Core NATS Live Bus & Zero-Handoff Publishing (`live_publish/`, `live_consume/`)

- **Subjects:** `md.<venue>.<symbol>.<channel>` (`default` or `proposed`); `md.<venue>.instruments` emits a 2-second heartbeat list so LiveViewer discovery doesn’t read MB/s of book streams.
- **Direct hot-path write (`NatsPublisher`):** Serializes directly into `Vec<u8>` via pre-serialized `LiveEnvelopeHeader` + hand-written `write_updates` (~2× faster than `serde_json::Serializer`, ~10× faster than `serde_json::Value`; omits absent optional fields which saved ~20% of on-chain bytes) and appends `published_ts_ns` at exact `send(MSG_DONTWAIT | MSG_NOSIGNAL)` time.
- **Best-effort backlog:** Partial writes spill into an `8 MiB` byte-bounded backlog (`MARKET_DATA_NATS_BACKLOG_BYTES`); overflow or disconnect drops whole envelopes *after* numbering them so consumers see a `publisher_sequence` hole.
- **Hand-written canonical consumer parser (`live_consume/canonical.rs`):** Zero-copy single-pass byte parser with exact `POW10` float table matching `serde_json`, falling back to one-pass `serde_json` and logging unexpected fallbacks. Consumer busy-poll spins with `recv(MSG_PEEK | MSG_DONTWAIT)` + `1 µs` timeout; sleeping mode multiplexes NATS fd + order-entry `eventfd` via `ppoll`.
- **Three NATS production battle scars:**
  1. **Hourly PING disconnects:** `nats-server` sends periodic `PING`s even to active publish-only clients and disconnects after 2 unanswered pings (~2 hours), causing `publisher_sequence` gaps. Fixed by polling `answer_server_skipping_denials` every 1 s on the background reconnect thread.
  2. **`GOMAXPROCS=2` burst fix (`nats-server.md`):** `nats-server`’s Go `writeLoop` defers flushing up to 64 KB while any publisher on another core is mid-parse. On an 8-core EPYC, default `GOMAXPROCS` caused **24 ms p99** prod bursts (1.65–2.3 ms in synthetic 200-trade bursts); setting `GOMAXPROCS=2` cut synthetic p90 from 578 µs -> **181–203 µs** and p99 to **0.32–0.99 ms** (prod p99 **<1 ms**; loopback pub->sub baseline is ~52 µs p50 / ~100 µs p99; prod 84-subject traffic ~0.95 MB/s).
  3. **Loopback `SO_BUSY_POLL=0` (`live_consume.rs`):** Explicitly clears `SO_BUSY_POLL` on loopback sockets; if the host enables global `net.core.busy_poll`, loopback inherits it despite having no NIC RX queue, spinning in kernel `do_poll` and starving co-pinned order-entry workers.

### 2.5 On-Chain `OnchainVenue` Engine, Proposed Channel & Segment Compaction

- **Shared `Engine<V: OnchainVenue>` (`crates/market_data/src/onchain/`):** Drives KURU2, Crystal, Perpl, UNIV3, and UNIV4. Finalized blocks (`monadNewHeads`, ~566–650 ms after proposal, 250 ms RPC fallback) write immutable 15-min windows via `.partial -> sync_all -> hard_link` (refuses overwrite; verifies row identity if target exists) + 1-min full book snapshots on a nice-10 `WindowWriter` thread.
- **Checkpointless resume:** Derives `published_through` per market from segment filenames, seeds from newest archived snapshot or on-chain queue walk (`Crystal`, `Perpl`, `UNIV3/4`), and tracks markets ahead of the oldest resume point in `HeldMarkets`. Refuses mid-window end boundaries or pre-`snapshotBlockNumber` archives. Window-boundary verification (`VERIFY_DEADLINE = 10 s`, skips blocks >10 min old) checks live state against RPC (`Crystal` and `UNIV3/4` auto-repair; `KURU2` logs only).
- **Speculative `.proposed` channel (`onchain/speculative.rs`, `proposed_logs.rs`):**
  - ~550 ms faster than finalized (p50 proposal receipts **21 ms**, p99 **49 ms**).
  - *Critical RPC battle scar:* Never call `eth_getLogs` on proposed blocks — load-balanced nodes that haven’t executed the proposal silently return `[]` (**6–17% of proposed blocks** on mainnet!). Instead calls `eth_getBlockReceipts(block_hash)` (returns `null` if unexecuted), retrying every 25 ms up to 300 ms, OR-ing receipt `logsBloom`s to assert exact equality with `header.logsBloom`, and filtering locally.
  - Compares speculative `MarketDataUpdate`s against finalized updates on finalization; mismatches or abandoned proposals (~once every 2.4 days) trigger `sink.new_session()` + full book snapshots. Trade prints from abandoned blocks cannot be retracted.
- **Off-recorder segment compaction (`segment_compaction.rs`):** Recorders write at `zstd` level 3 to `/data/monte-compaction-spool`; `monte-segment-compactor` (`Nice=19`, `CPUWeight=20`, `IOSchedulingClass=idle`, 2 workers) recompresses OCF blocks **byte-for-byte without decoding rows** to `ARCHIVE_ZSTD_LEVEL=9`, verifies round-trip decompression + full `apache_avro::Reader` pass, atomically replaces the file, and forwards the spool event to `/data/monte-segment-spool`. Benchmark (118 segments, 402 MB @ L3): L9 = 370 MB in 57 s vs L19 = 325 MB in 405 s.
- **Segment pipeline & multi-colo rule (`segment-pipeline.md`, `segment-index.md`):** `Recorder -> [Compactor] -> Segment Spool -> monte-spool-ingest.timer -> Postgres market_data_segments -> monte-catalog-upload.timer (rclone) -> S3 {colo}/market-data/v1/ -> daily manifest export`. Recorders never touch Postgres. **Strict rule: 1 prod host per colo** (two hosts in one colo overwrite each other’s S3 keys). `finalize_market_data_files` must always use `--unfinalized-only` on registered archives.

---

## 3. Timestamps, Feed Validity & Automatic Book Corrections

### 3.1 Three-Clock Hierarchy (`docs/concepts/timestamps.md`)

1. **`receivedTimestampNs`:** Recorder receive time — drives replay ordering and `MarketUpdateHeader::timestamp_ns`. Exceptions: **Databento** uses `tsRecvNs` (Databento’s gateway clock, not host clock); **HelloTrade** stores receive time in `timestampNs`.
2. **`timestampNs`:** Venue matching-engine time (`venue_timestamp_ns`), or whole-second block time on-chain (`venue_timestamp_ns = None`).
3. **`eventTimestampNs` (optional):** Venue publish time where distinct from match time (ignored by replay).

- **Live vs. replay clock asymmetry:** Replay uses segment timestamps and groups same-timestamp packets. Live `monte_bot` stamps `now_ns` from when `monte_bot` received the packet off NATS (monotonic, ungrouped per read). `TimeClock` ticks fire on wall clock only when no packet is pending.
  - `engine/src/event_loop.rs:220–265,313–327` confirms the replay tie order in §4.1. A live packet does not itself fire clocks. To reproduce live decisions, MM needs the actual engine input sequence and observed timing, including private responses and operator commands.
- **On-chain receive-time restamping (`replay/receive_time.rs`):** Follow mode stamps strictly increasing `receivedTimestampNs`; backfills leave it `null`. Segments stay named/filtered by deterministic block time; replay splits multi-block same-second packets (`split_by_receipt`), restamps to `received_ns.max(floor_ns)`, and defers boundary-crossing packets to the next window. Live on-chain staleness checks `event_ts_ns` (block time) so a lagging RPC node shows stale.

### 3.2 Feed Validity Gate (`docs/architecture/feed-validity.md`, `runtime/src/bot/feed_silence.rs`)

`MarketDataEngine::feed_is_valid` requires **seeded ∧ ¬stale ∧ ¬gapped ∧ ¬crossed**. While *any* configured feed is invalid, no Actor runs, PnL still marks, strategy keeps its mode, and racing order events trigger cancel-all instead of waking Actors.

| Failure | Scope | Trigger | Recovery | Open Orders |
| --- | --- | --- | --- | --- |
| **Unseeded** | Live & Replay | Startup or empty snapshot (0 bids & 0 asks) | Snapshot, or `LEVEL_UPDATES_TO_SEED = 30` deltas (Coinbase, OKX, Lighter, Bybit only) | Left alone |
| **Stale (Age)** | Live / Shadow | `age_ns > 30 s` (`STALE_FEED_AGE_NS`) | `age_ns < 2 s` (`FRESH_FEED_AGE_NS` hysteresis) | Cancelled (`StaleFeed`) |
| **Stale (Silent)** | Live / Shadow | No advancing envelope for **30 s** off-chain / **90 s** on-chain | Data arrives `< 2 s` old | Cancelled (`StaleFeed`) |
| **Crossed** | Live & Replay | `best_bid > best_ask` (locked `==` allowed live) | Book uncrosses | Cancelled (`CrossedBook`) |
| **Gapped** | Live / Shadow | `publisher_sequence` skip or new session starting `> 0` | Fixed **10 s** hold (`FEED_GAP_HOLD_NS`) — no book resync | Cancelled (`FeedGap`) |

- **Subtle silence bug prevented (`feed_silence.rs`):** Synthetic minute book images repeat the last venue update’s receive timestamp; `FeedSilence` refuses to reset silence unless `ts > last_packet_ts_ns` so synthetic images cannot mask a frozen exchange feed.
- **Post-seed snapshots:** Live strategies ignore subsequent recorder snapshots *except* the first after a `publisher_session_id` change (re-seeds without cancelling). LiveViewer applies every snapshot (bounding desync ≤60 s).
- **Depth cap (`feed/src/lib.rs`):** Deep level venues (Binance, Bitget, Bybit, CDC, Coinbase, Gate, Kraken, KuCoin, Lighter, OKX, UNIV3/4) cap retained book depth at `200 bps` from mid (minimum `20` levels/side). Shallow snapshot venues (Hyperliquid, HelloTrade, Upbit) and Databento are uncapped.

### 3.3 Automatic Book Corrections (`docs/analysis/leading-trades.md`, `market-data.md`)

- **Leading-trade book adjustment (`SourceExchange::trades_lead_the_book`):**
  - **Enabled (`true`):** Binance (62% exact + 36% partial lead, p50 82 ms), Bitget (100%), Bybit (96%, p50 8 ms), CDC (82–88%, p50 4 ms), HelloTrade (100%, p50 43–48 ms), Kraken (100%, p50 0.1–0.2 ms), Lighter (90%, p50 0.06 ms), OKX (96%, p50 59 ms).
  - **Disabled (`false`):** **Hyperliquid** (27% lead vs 39% already-zero; block image leads trades by ~0.1 ms), Coinbase (50% already-zero), Gate (book leads in bursts), KuCoin (~10% trades lag), Upbit (53.8% book-first), Databento, and L3/CLMM venues.
  - When enabled, reduces level at trade price and clears strictly printed-through levels before the trade callback, emitting a synthetic book callback (`is_synthetic = true`). Non-print trades (Lighter deleveraging, Binance USD-M `X: NA` ~8/min/symbol, `INSURANCE_FUND`, `ADL`) are dropped in the normalizer.
- **Stale order/level removal (`CrossingEvidence`):** Identical across Engine, Simulator, and recorders’ internal books (so minute snapshots never resurrect dead orders). Trades at `P` (maker resting price for maker fills) and resting adds at `P` remove strictly crossed opposite orders/levels (`bid > P`, `ask < P`). Self-crossing multi-level batches are left crossed so the `Crossed` validity gate catches them.

---

## 4. Core Engine, 3-Phase Packet Lifecycle & Full Signal Catalog

### 4.1 `VenueEventLoop`, 3-Phase Lifecycle & Zero-Alloc DAG (`crates/engine/`, `crates/signals/`)

Around packet timestamp `t`, replay delivers: (1) all clock events and handler deadlines `< t` (clock before deadline on exact ties), (2) all consecutive packets at `t`, (3) clock events and deadlines at `== t`.

Every packet executes three strict phases:
1. **Phase 1 — Market Updates:** Advance `now_ns` -> mutate `Feed` (plus synthetic book cycle on leading-trade venues) -> dispatch feed callbacks in topological order -> propagate derived dependencies. Consumers observe settled Phase 1 state (`StrategyEngine` flattens cycles and evaluates Actors once; `SignalSampling` updates lookaheads and `ImpulseSampler` / `intra_packet` samplers).
2. **Phase 2 — Pre-Reset End of Packet (EOP):** Run `before_end_of_packet_subscribers` (`Accumulator`, `PreviousPacket` capture, `Aggregate`). *DAG invariant:* before running EOP subscriber at topological index `i`, flushes only pending dependencies `<= i` so it sees settled upstream EOP changes without prematurely firing downstream nodes whose other EOP parents haven’t run. Actors with dirty valuations run; coalesced `BookSampler`/`TradeSampler`/`EOPSignalSampler` rows write.
3. **Phase 3 — After-Packet Cleanup:** Impulses reset (`0.0` or invalid), `PreviousPacket` publishes prior packet’s captured value, `MarketDataCounter(packets)` resets flag. Stateless derived signals (`Expression`, `Cond`, `LinearCombination`, `TreeEnsemble`) recompute; stateful EMA-family signals ignore Phase 3. **No Actors run and no sampler rows write.**

- **Zero-allocation DAG (`crates/signals/src/pending.rs`):** Dependencies resolve to `usize` indices once at startup. Two reusable bitsets (`PendingSignals { words: Vec<u64> }`) pop the lowest topological index via `trailing_zeros()` with zero heap allocations per packet. `SignalContext::propagation_id()` lets EMA signals deduplicate combined value+validity callbacks; `book_pricing_cache` shares book walks across price signals on the same update.

### 4.2 Complete Catalog of Built-In Rust Signals (27)

| Category | Signal | Formula / Semantics & Validity Notes |
| --- | --- | --- |
| **Price & Depth** | `Midpoint(inst)` | `(bid + ask)/2`. Invalid if empty or crossed; locked valid. |
| | `Microprice(inst, exclude_own_orders=false)` | `(bid*ask_qty + ask*bid_qty)/(bid_qty + ask_qty)`. `exclude_own_orders=true` subtracts own `Resting`/`PendingCancel` GTC orders per level (skips emptied levels; invalid if top 16 levels all ours). **Canonical markout mark.** |
| | `PriceForSize(inst, target_qty, metric, invalid_if_out_of_size, max_depth_bps)` | VWAP for `target_qty` base (`bid`/`ask`/`mean`); prices AMM curves along `CurveRange`. `max_depth_bps` measured from consumed side’s best. |
| | `PriceForNotional(inst, target_notional, ...)` | VWAP walking `price * qty` for `target_notional` quote units. |
| | `PriceForRestingQuantity(inst, max_depth_bps, metric, levels=1, max_size)` | Sums inside `levels` qty on one side, walks opposite side for that qty. Required `max_depth_bps` measured from resting side’s VWAP. |
| | `BookField(inst, side, field, level=0)` | `price`, `quantity`, or AMM `near_price`/`far_price` at `level`. |
| | `PassiveOFIImpulse(inst, band_bps=15, unit, component, passive_only=true, decay_bps, levels, power=1.0)` | **Impulse.** Cont-Kukanov-Stoikov BBO (`band_bps=0`), mid-band with optional `exp(-dist/decay)`, or top-`N` levels with harmonic weight `1/(1+rank)`. `unit`: `notional`, `base`, or symmetric bounded `normalized` (`ΔOFI / max(prev_depth, new_depth)` ∈ `[-1,1]`). `component`: `net`, `add`, `cancel`, `queue_add/cancel`, `reprice_add/cancel`. `power`: `sign(x)*|x|^p`. `passive_only=true` deducts unmatched trade OFI consistently across leading-trade and non-leading-trade venues; ignores snapshots by resyncing. |
| **Trade & Meta** | `TradeAttrImpulse(inst, attr)` | **Impulse.** Per-trade `side` (`±1`), `price`, `quantity`, `signed_quantity`. |
| | `TradePacketAccumulatorImpulse(inst, attr)` | **Impulse.** Per-packet `count`, `quantity`, `signed_quantity`, `average_price`, `notional`, `buy/sell_notional` (reset `0`), `min/max_price` (reset invalid). |
| | `BlockchainAttr(inst, attr)` | `BlockNumber`, `TransactionIndex`, `LogIndex`, `TransactionHash` (invalid off-chain). |
| | `MarketDataCounter(inst, mode)` | `updates` or `packets` count; ignores synthetic book callbacks. |
| **Time & State** | `TimeClock(interval_seconds)` | Pulses `1.0` on exact epoch grid, resets `0.0` in cleanup. |
| | `Now()` | Integer `now_ns` (note: `Expression` casts to `f64`, rounding epoch ns to 256 ns). |
| | `Hold(input, update)` | Latches `input` whenever `update` is valid, finite, nonzero. |
| | `PreviousPacket(input)` | Captures pre-cleanup value in Phase 2, publishes in Phase 3 for packet `N+1`. |
| | `Accumulator(input, snap, reset=None)` | Pre-reset EOP running sum; resets to `0.0` if `reset != 0`. |
| | `Aggregate(input, mode, sample=None, start_ns=None)` | Non-resetting `sum`/`delta`/`min`/`max`/`mean`/`first`/`last`/`count` (used for hourly stats). |
| **Smoothing** | `EMA(input, clock, length)` | `alpha = 2 / (max(length, 2) + 1)` on nonzero `clock`; seeds on first valid. |
| | `WeightedEMA(input, weight, clock, length)` | Ratio of EMA(`input*weight`) / EMA(`weight`). |
| | `VolumeClockedEMA(input, weight, half_life, bias_corrected=false)` | `alpha = 1 - 2^(-weight/half_life)` when `weight > 0`; `bias_corrected=true` divides by EMA(`1.0`) to prevent early pinning. |
| | `BollingerBand(input, clock, length, num_std, output)` | Exponential mean/variance; outputs `middle`/`upper`/`lower`/`percent_b`. |
| **Math & Flow** | `Expression(expr, signals)` | Positional `s0, s1...`, arithmetic/comparisons, `min/max/exp/abs/clamp/ln/sqrt/pow/sign`, lazy `if(c, t, f)`. |
| | `LinearCombination(weights, signals)` | `sum(w_i * s_i)`; invalid if any dep invalid. |
| | `TreeEnsemble(signals, trees, base_margin, link, allow_missing)` | Exact XGBoost inference: `f32` split `<`, `f32` leaves summed in `f64`, `link` ∈ `{identity, logistic, exp}`, optional missing-to-`default_left`. |
| | `Cond(cond, if_true, if_false)` | Lazy validity; standard regime gate is `Cond(cond, sig, Invalid())`. |
| | `Constant(value)` / `Invalid()` | Always valid literal / always invalid sentinel. |

### 4.3 Python `FitSignal`s (13) & `signal_families` (7)

`FitSignal` attaches `price_centered: bool` (vs `zero_centered`) and deterministic column names; default book-walk limit is `BOOK_WALK_MAX_DEPTH_BPS = 25` (`_d25`, `invalid_if_out_of_size = False`). Includes `SpreadFilteredMidpointFitSignal` (`<= 1%` relative spread gate), `StaticRatioRelativePriceFitSignal` (`trade_ema + ratio*(ref_pfn - ref_ema)`), `AutoRatioRelativePriceFitSignal` (latched ratio via `Hold`), `EventWeightedEMATradePriceFitSignal`, `VolumeClockedEMATradePriceFitSignal`, `CumulativeTradeVolumeFitSignal`, `TopOfBookImbalanceFitSignal`, and `TradeFlowImbalanceFitSignal` (bias-corrected volume-clocked EMA of trade side).

---

## 5. Sub-Second Fair-Value Modeling Methodology (`skills/building-a-fair-value/SKILL.md`, `signal-research-best-practices.md`)

- **Event-driven sampling (not uniform clocks):** Uniform clocks overweight quiet regimes. Starter pattern: `TradeSampler(instrument, min_quantity=...)` near upper-quartile reference trade size, or `BookSampler(bbo_price_only / bbo_quantity_only)`. All 6 samplers: `BookSampler`, `TradeSampler`, `ClockSampler`, `EOPSignalSampler`, `ImpulseSampler`, `EndSampler`.
- **Six lookaheads (labels only):** `TimeLookahead` (starter: `1s, 2s, 4s, 8s`), `TradeCountLookahead`, `BBOPriceChangeLookahead`, `BBOQuantityChangeLookahead` (starter: `16, 32, 64`), `VolumeLookahead`, `SignalLookahead`. Keep the shortest horizon that scores best.
- **Uncontaminated target baseline:** Predict `10000 * (Microprice(t + h, exclude_own_orders=True) - Midpoint(t)) / Midpoint(t)` on the **most liquid/leading venue**, then translate to the traded instrument. **Never regress book flow against `Microprice(t + h) - Microprice(t)`**: `Microprice(t)` already embeds BBO qty imbalance, injecting mechanical mean reversion that hides real price discovery.
- **Canceling persistent cross-venue basis:** USDT/USDC or perp/spot basis dwarfs 1-second price moves (whole dollars on ETH vs cents per second), causing zero-intercept fits to chase constant offsets (good correlation, **negative R² vs no-change**). Fix: use `StaticRatioRelativePriceFitSignal` (`ratio=1`, ref PFN `$10k/$50k`, EMA lengths `2/20/100`) so reference feeds enter purely as `(ref_price - ref_ema)`.
- **Zero-intercept NNLS (`src/monte/fitting/regression.py`):** Centers price-centered features against target baseline (never sample mean), scales by column std, solves `scipy.optimize.nnls(X_scaled, y)` with `intercept = 0.0`, unscales weights, and flattens repeated baselines into one `LinearCombination`. Non-negativity prevents opposing collinear weights from exploding in-sample and naturally zeroes out ~50+ weak candidates.
- **XGBoost export (`src/monte/fitting/xgboost.py`):** Converts `gbtree` and `dart` (multiplying leaves by `weight_drop`) across `identity`, `logistic`, and `exp` objectives directly into Rust `TreeEnsemble`, slicing to `best_iteration + 1` and pruning unused features.
  - **Parity checks.** Repo-root `src/monte/fitting/xgboost.py:115–166,293–338` handles iteration slicing and DART weights. `signals/src/signals/tree_ensemble.rs:162–195` casts features to f32, compares with strict less-than, routes allowed missing values by `default_left` and accumulates leaves in f64. Compare Python and Rust at exact thresholds, on either side after rounding, with missing inputs and at the selected early-stopping iteration.
- **Evaluation gates:**
  - Score against no-change: `R²_no_change = 1 - SSE / sum(y^2)` (confirm mean error ≈ 0).
  - Minimum `>= 100,000` real rows across multiple UTC days (report both row count `n` and non-overlapping windows `N`); never evaluate alpha on synthetic CI fixtures.
  - Strict chronological splits with **embargo ≥ longest lookahead**.
  - Separate contemporaneous R² from forward OOS R²; check sign stability across splits, tail ratio (`max / p99`), missing rate (drop `> 5%`), and **incremental OOS R² lift** over simple baselines. Put regime guards inside the Signal DAG (`Cond(..., Invalid())`), never pandas drops.

---

## 6. Actors, StrategyEngine, Risk Controls, OMS & Post-Trade

### 6.1 Actors (`crates/actors/src/`)

- **Shared edge & inventory skew:**
  - `iterations = |instrument_position| / quantity`.
  - `Quoter`: `p = min(iterations / iterations_widen, 1)`; `widen = prop_skew_entry_widen` if `iterations >= iterations_widen` else `0`; `entry = +(prop_skew_entry * p + widen)`; `exit = -(prop_skew_exit * p)`.
  - `bid_edge_bps = baseline_edge_bps * (1 + skew_bid + skew_global_bid)`; `bid_price = round_down_to_tick(FV * (1 - bid_edge_bps/10_000))` (ask symmetric, `round_up_to_tick`).
  - Hard side stop at `iterations_max` or `global_iterations_max` (via `GlobalPositionProjector` linear weighted projection) cancels entry-side quotes while keeping exit side at full exit skew.
- **`Quoter`:** Asymmetric hysteresis band (`cancel_outward = submit_edge*(1 - prop_maintain)`, `cancel_inward = submit_edge*(1 + prop_improve)`), four `price_change_mode`s (`cancel_and_submit`, `cancel_then_submit`, `submit_then_cancel`, `modify`), multi-level ladders (hysteresis on innermost level, `num_levels` or `num_levels - 1` active to avoid outer churn), and optional `bid_valuation` / `ask_valuation` overrides (`valuation` remains master for validity & post-trade mark).
- **`Aggressor`:** Fires IOC when crossing BBO; caps entry by `iterations_max` AND `iterations_max_with_inflights`; anti-double-fire requires any new in-flight buy IOC to cross an ask strictly above `in_flight_ioc.buy_limit` (sell strictly below `sell_limit`).

### 6.2 `StrategyEngine`, Risk Gating & `OrderManager` (`crates/strategy/`, `crates/execution/`)

- **7 `StrategyMode` states:** `Normal`, `ReducePosition` (auto-transitions to `Stopped` once flat/unreduceable AND `has_open_orders == false`), `Stopped` (live default), plus automatic `NormalPaused` / `ReducePositionPaused` (invalid PnL mark; requires `pnl_mark_resume_delay_seconds = 10 s` continuous validity before resuming) and `NormalOutsideTradingHours` / `ReducePositionOutsideTradingHours` (IANA timezone with DST).
- **PnL monitor:** `PnL = RealizedQuotePnL + sum(Pos * Mark) - sum(StartPos * LaunchMark)`; `Drawdown = HWM - PnL`; `>= drawdown_reduce` -> `ReducePosition` (never auto-recovers); `>= drawdown_shutdown` -> `Stopped` (manual reset).
  - **Accounting scope** (`strategy/src/state.rs:162–184`). The mark uses quote P&L plus current position value less launch position value. This is a strategy monitor. MM still needs balanced postings for settlement, FX, corporate actions and account-level adjustments.
- **5-layer intent gating pipeline:**
  1. Mode gate (blocks non-cancels in paused/outside/stopped; blocks risk-increasing intents in `ReducePosition`).
  2. **Own-book `Microprice` price collar (`max_order_price_deviation_bps`):** Excludes own resting orders; rejects crossing submits and converts blocked modifies into cancels.
  3. **Short-exposure cap (`max_short_position`):** `max(0, WorkingSellQty - Position) <= cap` across *all* actors and open sell states; counts in-flight modifies once as `max(parent, child)`.
  4. **4-rule `SubmitRejectPolicy` (never kills process):** (a) `5 s` cooldown on exact identical order params; (b) `3` rejects on `(actor, instrument, side)` in `10 s` -> `30 s` side block (Quoter cancels stale side orders); (c) consecutive run limits per side & kind (reset only by accepted submit): **`3` LocalCheck, `50` Expected, `25` Unexpected, `10` UnknownOutcome** -> `Stopped`; (d) **`6` non-Expected rejects** on `(actor, instrument)` in `10 s` -> `Stopped`.
  5. **Cancel-reject & rate-limit backoff (live):** `3` cancel rejects on an order -> graceful shutdown; `6` -> immediate stop (`order_already_filled` enters `PendingFill` up to `60 s` before `fill_unconfirmed` shutdown). Venue-wide `RateLimitBackoff` mutes submits `1, 2, 4, 8, 16 s` and cancels `250 ms, 500 ms, 1, 2, 4 s` (shorter so exposure can unwind), then `Stopped` if exhausted.
- **`OrderManager` 9-state machine (`crates/execution/src/`):**
  - Open: `PendingSubmit`, `Resting`, `PendingCancel`, `PendingSubmitAndCancel`, `PendingFill`; Terminal: `Filled`, `Canceled`, `Rejected`, `Expired`.
  - Atomic `apply_intents` with `undo_log` rollback; `revert_unsent_requests` tracks `reverted_order_ids` so unexpected venue events for "unsent" orders fail loudly as `UnknownOrder`.
  - **Split replacement failure** (`execution/src/order.rs:8–25`, `execution/src/manager.rs:309–356`, `strategy/src/runner.rs:589–647`). Monte links parent and child orders. If the cancel leg was sent but the new order was not, rollback keeps the parent pending cancel and removes only the unsent child. Track evidence per leg before deciding what can be reverted.
  - Terminal unfilled orders stay retained for `120 s` (market time) to catch late fills; handles fill-before-ack, fill-after-cancel/expire (within `max(EPSILON, qty * 1e-12)`), `fill_ids` deduplication, and fill-price limit validation (`1e-5` passive / `2e-3` aggressive slack).

### 6.3 Post-Trade Pipeline & 12-Point Tick-to-Trade Latency Chain (`crates/post_trade/`)

- Live `AsyncPostTradeSink` writes `<session>-post_trade.jsonl`, `-actions.csv`, and `-responses.csv` via bounded `sync_channel` + non-blocking `try_send` (with atomic drop/error counters) on a dedicated writer thread. Stale responses are logged without mutating order state.
- **12-point live latency chain (epoch ns):** `source_event_ts` -> `feed_receive_ts` -> `packet_publish_ts` -> `packet_receive_ts` -> `decision_ts` -> `action_enqueue_ts` -> `send_start_ts` -> `send_done_ts` -> `receipt_poll_start_ts` -> `answer_observed_ts` -> `venue_ts` -> `response_apply_ts`. Status lines also emit log-scale histogram quantiles (`<= 12.5%` error) for `envelope_*`, `delivery_*`, and `busy_*` plus `> 1 ms` and `> 10 ms` counts.

---

## 7. Queue-Accurate Simulator & Empirical Venue Measurements (`crates/simulator/`, `level-venue-measurements.md`)

`OrderBookExchangeSimulator` implements **three `QueueModel` variants**: `OrderByOrder` (L3: Kuru, KURU2, Perpl, Crystal), `Levels` (L2: Binance, Bitget, Bybit, Coinbase, Gate, HelloTrade, Hyperliquid, Kraken, Lighter, OKX), and `Clmm` (UNIV3/4: IOC walks drawn tick curves; resting range orders fill pro-rata/on crossing). CDC, KuCoin, Upbit, and Databento return `None` (not simulatable).

### 7.1 L2 Level-Venue Queue Model (`crates/simulator/src/simulator/level_queue.rs`)

- **Join & trade consumption:** Joins behind visible `level_quantity` (or `OutOfView` if deeper than image edge; out-of-view orders keep `ahead` intact). Trades consume `ahead` first; excess fills order; trade-throughs fill best-price-first capped by trade volume so no print invents liquidity.
- **Two critical L2 anti-phantom-fill mechanisms:**
  1. **`JoinsBehind` requote detector:** Remembers the latest `REMEMBERED_JOINS = 8` positive level rises behind our order. When the level later drops by `canceled`, if `|join - canceled| <= 0.01 * join`, treats it as that maker pulling from *behind* (`ahead` unchanged). *Origin:* on Lighter MON (2026-11-25), a 246k MON order bounced 4× in 5 s; without this, 3 back exits falsely cut `ahead` from 114k to 64k and triggered a phantom fill.
  2. **Power-law cancel split:** Remaining unexplained drops allocate `share = (ahead / level_quantity)^k` (default `k = 2.0`), clamped to `[canceled - behind, min(canceled, ahead)]`. At `k = 2`, front 10% absorbs 1% of cancels; front 50% absorbs 25%.
- **Book-first restoration (`book_lead_ns > 0`):** Unexplained drops are saved in `RecentCancels`; if a trade arrives at that price within `book_lead_ns`, restores `recent_cancels.ahead * traded / recent_cancels.canceled` to `ahead` and applies the trade to the front of queue (without double-subtracting from `LevelBook`).
  - `simulator/src/simulator/level_queue.rs:35–75,163–207,262–340` ties restoration to a time window and tracks joins behind separately. Test both a lagging print and an independent cancellation. The model selector returns `None` for Databento MBO.
- **Lighter crossing rule (`crossing_spares_canceling = true`):** Skips book-cross fills on orders whose cancel/modify is in flight (Lighter post-only makers have 0 ms speed bump vs 300 ms Standard non-post-only). *Empirical impact:* before this rule on Lighter MON, **78% of simulated Quoter fills** were trade-less book crosses at **-8 bps markout** vs **+5 bps** on trade-explained fills.

### 7.2 Empirical Venue Calibration Table (`level-venue-measurements.md`)

| Venue | Book Feed | Causality | `book_lead_ns` | Venue->Receive Trade Delay (p50 / p90 / p99 ms) | Key Empirical Notes |
| --- | --- | --- | --- | --- | --- |
| **Hyperliquid** | 20-lvl images | **Book first** | **`5 ms`** | **330 / 420 / 587** (BTC) | 205/205 BTC trades arrive ~0.1 ms after block image. Live-calibrated `tok` colo sim: `clock="venue"`, req `225 ms`, resp `230 ms`. |
| **Binance** | 100 ms diff | Trades first | `0` | 127 / 133 / 140 (BTC perp) | 2.93M ETH perp trades: 0 arrived after later-stamped diff (0.22% same-ms). |
| **Bitget** | 20 ms `books50` | Trades first | `0` | 57 / 87 / 121 (BTC perp) | 100% `T >= last_book_ts`; 0 crossed across 7,030 pkts. |
| **Bybit** | 4-depth merge | Trades first | `0` | 113 / 121 / 214 (BTC perp) | 96% trades first; changes within 31 ms. |
| **OKX** | 100 ms `books` | Trades first | `0` | 93 / 94 / 201 (BTC perp) | 92–100% trades first; ~100 ms book cadence. |
| **Kraken** | 1000-lvl changes | Trades first | `0` | Refused (`-10 ms` drift) | 439/439 trades first, median ≤0.2 ms. |
| **Lighter** | Changes | Trades first | `0` (`spares_canceling`) | Refused (p99 3.4 s stale) | Tier speed bumps: Premium +140 ms IOC; Standard/Plus +300 ms cancel & IOC. |
| **HelloTrade** | ~100 ms images | Trades first | `0` | On-chain/N/A | 8,233 BTC trades 50 ms median before image; `1e-8` BTC dust prints 2×/min. |
| **Coinbase** | Changes | **Book first** | **`100 ms`** | Refused (clamps to recv) | 436/598 BTC trades after book: 14 ms median, <90 ms p99. |
| **Gate** | 20 ms `obu` | **Mixed (bursts)** | **`200 ms`** | Refused | Trade bursts lag up to 90 ms spot / 645 ms perp; 28–49% arrive after OBU. |

- **`SimulatorClock::Venue`:** Supported only on **Hyperliquid, Binance perps, Bitget, Bybit, and OKX** (monotonic clamped venue timestamps; loads full range in RAM).
  - **Two views of time** (`runtime/src/strategy_simulation/lookahead.rs:80–108,354–390`, `simulator/src/venue_time.rs:38–119`). Matching consumes venue events through strategy time even when the public feed has yet to deliver them. Within an instrument, a regressing timestamp is raised to the previous one. Missing timestamps can inherit that floor. Input order breaks ties. Preserve original timestamps and count adjustments when assessing fidelity.
- **Batch & streaming memory (`profiling.md`):** `StrategySimulationBatch` runs one shared `VenueEventLoop` + `MarketDataEngine` (decoding and evaluating the signal union once) across isolated per-case runtimes/simulators. Standard replay streams in 1-minute windows (`CONTINUOUS_REPLAY_WINDOW_NS`, 2 windows prefetched per feed thread; 15-min segments decoded once), but off-chain interleaved segments make window size observable on timestamp regressions, and negative `fill_delta_vs_md_ms` or `SimulatorClock::Venue` force full-range RAM load.
  - **Sweep isolation** (`runtime/src/strategy_simulation/run.rs:725–778`, `handler.rs:831–864`). The batch takes the widest requested depth per instrument, coalesces identical keyed signals and rejects conflicting definitions. Runners receive shared snapshots. Compare shallow cases alone and alongside deeper cases, then reorder cases and vary inventory to detect unintended interactions.
  - **Own-order visibility** (`runtime/src/lib.rs:384–387`, `strategy/src/runtime.rs:239`, `runtime/src/strategy_simulation/run.rs:583–602`). Live enables own-order exclusion where requested because the feed can contain those orders. Historical simulation leaves the visibility flag off because the archive excludes the simulated orders. Subtracting them again would distort depth.

---

## 8. Venue Adapters Deep Dive

### 8.1 Hyperliquid (`crates/venues/src/hyperliquid/`, `crates/market_data/src/hyperliquid*`)

- **Naming & scope:** Main-dex perp `HYPERLIQUID.<BASE><COLLAT>P`; builder-dex / HIP-3 perp `HYPERLIQUID.<DEX>.<BASE><COLLAT>P` (split on **first dot only** so identical tickers on different dexes never collide); spot `HYPERLIQUID.<BASE><QUOTE>`. Recorder covers all three; **order entry trades main-dex perps only** (cross margin, refuses spot, builder-dex, delisted assets, and vaults/subaccounts — `vaultAddress` is always `null`).
- **Market data (`l2` + `bbo` + `trades`, upgraded from ~5.4 s `l2Book` on 2026-12-09):**
  - `l2` sends initial 20-level snapshot (`s`) + ~536–543 ms diffs (uncompressed `u` or base64 raw DEFLATE `c`, capped at `1 MiB` decompressed). 20 levels cover ~2 bps BTC, ~8 bps ETH, ~15–19 bps MON (`caps_book_depth = false`).
  - `L2StreamBook` stays **strictly separate** from `bbo` (~80–130 ms per-block) overlays so index-based removals (`WsL2Diff.r`) always index the exact prior `l2` state (out-of-bounds removal exits recorder for clean re-seed). Diffs omit `numOrders` -> written as sentinel `-1` (`order_count: None`).
  - Shared `HyperliquidBookState` reconciles independent `l2` and `bbo` timestamps: stale `bbo` (`venue_ts < last_book_ts`) drops (still emitting empty envelope to protect `publisher_sequence`); stale `L2Book` applies deeper levels while re-applying fresher `bbo` on top.
  - **Liquidations are invisible on public `trades`:** market liquidations print as normal trades; HLP backstop liquidations and ADL never print (all-zero `hash` marks a TWAP slice).
- **Order entry engineering:**
  - **Custom `Wire` enum for EIP-712 MessagePack:** Hyperliquid verifies signatures over MessagePack where **map key order matters** (`serde_json::Value` alphabetizes keys). `Wire` encodes exact key order to both shortest-form MessagePack and JSON; golden tests pin hex, `connectionId`, and `(r, s, v)` byte-for-byte against Hyperliquid Python SDK `0.24.0`.
  - **Dual nonce hygiene (`signing.rs`):** Strictly monotonic ms `NonceClock` (Hyperliquid retains each signer’s 100 highest nonces; never re-approve a replaced API wallet or pruned nonces enable replay) + RFC 6979 `k256` + **`SignatureGuard` 200,000-entry `(r -> digest)` ring buffer** that fatally halts the venue before sending if an `r` is ever reused.
  - **Cloids, fast cancels, TIF batching & pipelined modifies:**
    - 128-bit `cloid = (session_start_ns << 64) | seq`.
    - `cancelByCloid` sets **`"f": true`** for fast-cancel mempool priority. Pre-ack cancels send immediately by cloid (80/80 landed after placement on testnet); `ORDER_GONE` during `cancel_early` defers and resends on ack.
    - Flushes emit 1 `cancelByCloid`, 1 `batchModify`, and **separate `order` actions per TIF (`Alo`, `Gtc`, `Ioc`)** because Hyperliquid prioritizes ALO-only batches. `MAX_POSTS_IN_FLIGHT = 64` (under 100/conn limit).
    - **Pipelined unordered `batchModify`:** Chains onto unanswered prior placements/modifies; handles out-of-order overtaking via rollback (`CancelRejected(BatchRolledBack)` + `Rejected(ReplacedOrderGone)`). Crossing post-only modify already cancels the parent (`rejected_modify_keeps_parent: false`). *Observed quirk:* plain cancels reach Hyperliquid measurably later than modifies.
  - **Precision, DMS & recovery:** Exact lots of `10^-szDecimals`, `<= 6 - szDecimals` price decimals AND `<= 5` sig figs (unless integer), `MIN_ORDER_NOTIONAL = 10 USDC`, never silently rounded. Dead-Man Switch (`scheduleCancel`, 30 s horizon refreshed every 15 s) auto-disables with warning if account is below `$1M` volume gate. Heartbeat ping 15 s, silence 50 s (HL drops idle at 60 s). Reconnect recovery cancels all by cloid, polls `orderStatus` + paginated `userFillsByTime`, verifies `clearinghouseState.szi == startup_pos + net_fills` (fatal on mismatch or self-liquidation `liquidatedUser == self.account`), and re-arms DMS.
    - **Reconnect versus restart** (`venues/src/hyperliquid/live/recovery.rs:132–191`). The oldest surviving open order bounds the fill query. The worker reconciles order status, fills and position. A fresh process may have lost that starting set, and two missed offsetting fills can leave net position unchanged. The droppable post-trade sink (`post_trade/src/async_sink.rs:72–100`) cannot establish durable pre-send recovery.

### 8.2 CEXs & Lighter Summary

- **Binance:** Spot WS API v3 (inline UDS, listenKeys retired) + USD-M WS-FAPI v1 + `listenKey`. **Planned 23 h socket rotation** opens new sockets before draining old (<= 5 s) without canceling resting orders. Spot `order.cancelReplace` / USD-M `order.modify` (`rejected_modify_keeps_parent: false`). Filters ~8/min `X: NA` zero trades.
- **Bybit:** Dual WS (Trade + Private) + 4-depth merged book (`orderbook.{1,50,200,1000}`, excludes retail `rpi`). Trade WS `retCode: 0` is only gateway receipt — crossing post-only still returns `0` and rejects on Private WS.
- **OKX:** Private WS v5, in-place `batch-amend-orders` (`cxlOnFail: false`, keeps parent), 30 s/15 s `cancel-all-after` DMS, contract-sized swaps (`ctVal`), no periodic book images.
- **Coinbase:** REST + `user` WS (CDP JWT Ed25519/ES256), `client_order_ids: false` (no pre-ack cancel), cumulative fill deltas computed locally, wire trade `side` is maker side (inverted). Not yet verified live.
- **Kraken:** WS v2 (`add_order`/`cancel_order` ~25 ms vs ~33 ms REST), `fee_preference: "quote"`, raw-JSON-text **CRC32 checksum** on top 10 asks/bids (3 consecutive mismatches exit recorder).
- **Lighter:** zk-rollup Schnorr over ECgFp5 + Poseidon2 matching Go signer byte-for-byte, hardened post-Nov 2026 signer leak with `SHA3-512(domain, key, msg, 32B OS rand)` + `k`-reuse tripwire; Volume Quota (1/$1–$2 traded; single cancel free); Premium/Standard/Plus speed bumps (140/300 ms); book nonce continuity check.
- **Data-only CEXs:** Bitget (`books50` 20 ms), Gate (`obu` 20 ms, contract-sized futures, JSON over SBE), CDC (`book.50` 10 ms, 1 s connect delay), KuCoin (UTA WS V2 direct push, `XBT -> BTC`, contract-sized), Upbit (top-30 snapshots, `QUOTE-BASE`, stale-snapshot timestamp filter).

### 8.3 US Equities via Databento (`crates/venues/src/databento.rs`, `crates/market_data/src/databento*`)

- **Coverage:** Strictly US equity share-denominated datasets (futures/options refused): **13 `(dataset, schema)` subscriptions across 7 venues** — `EQUS.MINI` (`mbp-1`), `XNAS.BASIC` (`cmbp-1`, trades filtered to publisher 81 only), `XNAS.ITCH`, `ARCX.PILLAR`, `BATS.PITCH`, `XNYS.PILLAR` (CMS space symbology `BRK B`), `EDGX.PITCH` (preserves RPO flag) on `mbp-10` and `mbo`, plus historical-only `IEXG.TOPS` (`mbp-1`, live discontinued 2025-02-01). `TBBO`/`BBO`/`OHLCV`/`Imbalance`/`Statistics`/`Status` are not recorded.
- **MBO & trade inference:** `MboBookState` (shared live/backfill/replay) tracks `F_SNAPSHOT -> F_LAST`, `Clear`, `Add/Modify/Cancel`, ignores duplicate `Action::Fill` (paired with `Cancel`), maintains `insertion_seq` (preserved on size reductions, refreshed on increases/price/side changes), and emits 1-min snapshots only when complete. `DatabentoTradeSideInferer` infers unknown (`N`) sides via BBO -> tick rule -> mid.
- **Operational quirks:** Uses `tsRecvNs` (Databento gateway clock). `EQUS.MINI` sleeps through its **Sunday 09:30 – Monday 06:00 UTC** unmapped restart window. `databento_backfill` fetches 3 h chunks and seeds MBO from the most recent **`20:30 America/New_York`** (guaranteed inside every exchange’s daily maintenance close, DST-safe).
- **Four gaps before live US equity execution:** (1) no FIX/broker/DMA order-entry adapter, (2) `QueueModel::for_instrument` returns `None` (cannot simulate orders on Databento instruments), (3) no maker/taker/SEC/TAF fee tables, (4) no market-hours/auction/halt/LULD (`Status`/`Imbalance` unrecorded), locate/SSR, Reg NMS, or corporate-action handling.

### 8.4 On-Chain Monad Venues & `contracts/MonteClmmExecutor.sol`

- **KURU2 & `kuru-relay`:** 62 client-managed order slots/market (`replaceBySlotPacked`); maker fills arrive via `KURU2` NATS stream. Relay splits Owner key (off-host) from EIP-7702 Trading keys (1 intent in flight/key to prevent sponsor nonce overtaking; multi-key via `KURU2_ADDITIONAL_TRADING_KEYS`). Lost replies are never resent (`lost_intent.rs` waits `deadline + 2 s`, checks finalized `lastSeenOrderNonce`, scans 300 blocks). Independent `kuru2-reconcile` RPC thread polls all 62 slots + balance.
- **Crystal / Perpl / HelloTrade:** Crystal auto-repairs on-chain FIFO books at window boundaries; Perpl synthesizes `OrderExpired` at expiry blocks (`tx_idx = log_idx = i64::MAX`) and supports gasless Ed25519 forwarding; HelloTrade is off-chain WS EIP-712 with no reconnect (disconnect = fatal + cancel-all) and `fills_report_fees: false`.
- **Uniswap v3/v4 (`MonteClmmExecutor.sol`, 808 LOC Solidity `^0.8.24`):** Pre-funded owner-only custody isolates trading inventory from EOA gas `MON`. Post-only LP range orders check `slot0().tick` atomically and emit `LimitRejected` on confirmed receipt instead of reverting (clean reject classification; crossing replace keeps parent resting). `v4ReplaceLimit`/`v4CancelAll` flash-net deltas inside one `unlock()`. Worker watches `Swap` logs and auto-burns filled ranges once tick crosses past the far edge; accrued LP fees report as negative `fee_quote`.

### 8.5 `VenueCapabilities` Matrix (`crates/core/src/venue_capabilities.rs`)

Shared identically by config validation, `OrderManager`, `StrategyRuntime`, and `ExchangeSimulator`:

| Venue | `client_order_ids` | `modify` | `rejected_modify_keeps_parent` | `modify_pipelining` | `requires_post_only` | `fills_report_fees` | `cancel_all` |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `HYPERLIQUID` | `true` | `Supported` | `false` | `Unordered` | `false` | `true` | `false` |
| `BINANCE` | `true` | `Supported` | `false` | `None` | `false` | `true` | `true` |
| `BYBIT` | `true` | `Unsupported` | `true` | `None` | `false` | `true` | `true` |
| `OKX` | `true` | `Supported` | `true` | `None` | `false` | `true` | `false` |
| `COINBASE` | `false` | `Unsupported` | `true` | `None` | `false` | `true` | `false` |
| `KRAKEN` | `true` | `Unsupported` | `true` | `None` | `false` | `true` | `false` |
| `LIGHTER` | `true` | `Unsupported` | `true` | `None` | `false` | `true` | `true` |
| `HELLOTRADE` | `true` | `Unsupported` | `true` | `None` | `false` | `false` | `true` |
| `KURU2` | `false` | `PostOnlyOnly` | `false` | `None` | `false` | `true` | `false` |
| `CRYSTAL` / `PERPL` | `true` / `false` | `Supported` | `true` | `None` | `true` | `true` | `false` |
| `UNIV3` / `UNIV4` | `true` | `Supported` | `true` | `None` | `true` | `true` | `true` |

---

## 9. Production Ops, Security, UI Tooling & Testing

### 9.1 Security, Key Locking & Release Shipping (`SECURITY.md`, `wallet_lock.rs`, `nats_auth_rollout.py`, `release_ship.py`)

- **Three-account host model:** `monte:monte` (`/usr/sbin/nologin`) runs processes and owns `/srv/monte` & `/data/market_data`; operators (`monte` + `systemd-journal`, no `sudo`) get `0640` read-only configs/logs; `root` installs systemd units and holds `/etc/monte/monte.env` + per-unit `/etc/monte/nats-<unit>.env` at `0600 root:root` (read by systemd PID 1 before privilege drop, unreadable on disk by compromised `monte` processes).
- **Wallet and account locks** (`/run/monte-wallets`, `0700`). The intended pair of exclusive locks protects signer nonces and isolates account balances. Hyperliquid claims both (`runtime/src/hyperliquid.rs:82–86`). Binance locks the API key and scopes account locks by category. USD-M can proceed with a warning and only the key lock if the Spot UID lookup fails (`runtime/src/binance.rs:95–124`). Two different keys could then share a balance. MM must resolve account identity, shared collateral and cross-host ownership before enabling risk.
- **Per-unit least-privilege NATS ACLs & zero-downtime rollout:** Fresh hosts bootstrap with a locked dummy user (deny-all). Recorders can only publish `md.<venue>.>`; strategies subscribe `md.>` + own `.control` and publish own `.status`/`.log`. `nats-auth.py` rolls out in 3 zero-downtime stages (`prepare` -> `verify` `/connz?auth=1` -> `enforce` via `systemctl reload nats-server` SIGHUP + raw unauth TCP probe).
- **Safe binary shipping (`build-release.sh`, `release_ship.py`):** Refuses `root` builds (prevents root-owned `.fingerprint` poisoning), wraps script in `main()` so `git pull` never mutates executing shell text, verifies `SHA256SUMS` + `ldd` + `git merge-base --is-ancestor`, atomically swaps binaries into `target/release/`, and **never auto-restarts** running strategies.

### 9.2 Linux Host Tuning & Live Strategy Lifecycle (`host-tuning.md`, `prod-strategy-architecture.md`)

- **`needrestart` exclusion:** `/etc/needrestart/conf.d/monte.conf` (`$nrconf{override_rc}->{qr(^monte-)} = 0;`) prevents Ubuntu’s 06:00–07:00 UTC unattended upgrades from auto-restarting live units after rebuilds.
- **Two-tier cgroup v2 `CPUWeight`:** `1000` for strategies (prefix drop-in `monte-strategy-.service.d`), `nats-server`, and recorders; `20` for compactor, LiveViewer, timers, AND **`user.slice`** (otherwise an SSH cargo build gets 50% of the host as a sibling of `system.slice`).
- **CPU isolation (`cpu_isolation.py`):** Restricts `system.slice`, `user.slice`, and `init.scope` to shared cores (keeping CPU 0 shared for IRQs, leaving SMT siblings of spinning cores unowned) and moves busy-polling units (`MARKET_DATA_BUSY_POLL=1`, `MARKET_DATA_PIN_CPU=N` -> wire-to-receive **15–20 µs**, receive-to-publish **4–7 µs**) into sibling `monte-isolated.slice` (avoiding `sched_setaffinity` `EINVAL` from inherited `system.slice` cpuset).
- **Live strategy startup & control:** `Restart=no` on strategy units (crashed live strategies stay down for inspection). 5-step launch (`--dry-run` -> `--shadow-live --max-messages 0` -> `--shadow-live` -> `--live --max-messages 0` -> `--live` starting in `Stopped`). Cancels own resting orders (3 retries, refuses foreign-market orders), seeds spot inventory via `base_balance - target_base_quantity`, and exposes exactly 3 NATS control commands: `set_mode`, `set_drawdown_params` (in-memory only), `reset_high_water_mark`.

### 9.3 LiveViewer, Signal Viewer & Data Dashboard

- **`LiveViewer` (`crates/live_viewer/`, `MemoryMax=2G`, loopback-only by default):**
  - **Lazy subscriptions + grace guard:** Runs `MarketDataEngine` only for actively viewed ladders; `LadderInterest` keeps subscriptions alive 10 s across SSE reconnects.
  - **Pull-based versioned cache + continuous zstd SSE:** Serializes state once per version into `Arc<str>` at 5 Hz max (slow clients skip frames instead of queueing). Negotiates RFC 9659 continuous `zstd` (`window_log = 23` = 8 MB) over SSE, cutting bandwidth **5× vs gzip** on 22 busy books (`13 KB/s` vs `67 KB/s`, because gzip’s 32 KB window loses cross-snapshot matches).
  - **Bounded adaptive-coarsening charts (`strategy_history.rs`):** Caps at 5,000 points/strategy starting at 5 s; on overflow drops every other point and doubles interval (`5 s -> 10 s -> 20 s...`).
  - **Operator ergonomics & HTTP hardening:** Live net-of-fee Microprice markout columns (`MO fill`, `1s..16s`), unread error badges that **exclude benign fill races** (`order_already_filled`, `replaced_order_gone`), dedicated fixed inside-spread trade row, constant-time `X-Control-Token` (`subtle`, never embedded in HTML when explicitly set), strict `Host` (`421`) and `Origin` (`403`) checks against DNS rebinding/CSRF.
- **`Signal Viewer` (`signal_viewer_sim.py`):** Steps through real Rust `signal_sampling --trace-json` + simulation CSV overlays packet-by-packet; `--around-fill N --before 1s --after 250ms` preserves original `init_time` so stateful signals warm up identically.
- **`Data Dashboard` & `hourly_market_stats`:** Postgres-backed coverage (merges contiguous segments in SQL) and 20-column hourly spread/volume stats (`$100` to `$100k` depth spreads), run on one research host (~1 hr, up to 17 GB RAM/day).

### 9.4 Testing & Profiling Discipline (`docs/core-workflow/testing.md`, `profiling.md`)

- **Live-Bot Deterministic Simulation Testing (DST, `crates/runtime/src/bot/simulation_test/`):** Runs the *real* `drive_live` loop on a thread-local simulated clock injecting packet drops/garbles/crosses, recorder restarts, NATS disconnects, slow/rejected venue replies, operator controls, and `SIGKILL` crashes across 21 seeds with `CHECK_DETERMINISM=1`. Asserts: (1) position == venue within `1e-9` less in-flight fills, (2) 0 resting orders after shutdown, (3) byte-for-byte identity across reruns.
- **Fixture & optimization rules:** Commit new baseline sampling fixtures in a *preceding* commit before changing signals/parsers; pin 5 simulation artifacts per case with accounting identities and `PNL_REGRESSION_FLOOR = -1000.0`; gate performance work on both compile-time `--features profiling` counters and noise-free Linux `valgrind --tool=callgrind` instruction counts (`Ir`) with identical fixture outputs.

---

## 10. Harvest List for Money Machine (`backend_v2/`)

These recommendations were written for [[projects/backend-v2-architecture|backend_v2]]. See §§3, 6–9 above for qualifications and [[projects/mm-v05/mm-v05-architecture#10. Open decisions and rollout evidence|the v05 rollout checklist]] for current open decisions.

### Adopt Directly (High-Value Operational & Research Patterns)
1. **Recorder hygiene in `mm-capture`:** Split Binance spot and perp into separate systemd units; fail loud on WS disconnects instead of silently reconnecting; stamp monotonic per-instrument sequence numbers (and guard synthetic/keepalive timestamps from resetting silence timers); separate `user.slice` `CPUWeight=20` and add `/etc/needrestart/conf.d/` exclusion on Linux VPS hosts.
2. **Feed-validity & safety gates in `mm-live`:** Enforce `seeded ∧ ¬stale ∧ ¬gapped ∧ ¬crossed` with cancel-all on invalidation; start live strategies in `Stopped`; lock both API key (hashed) and account ID via `flock`; enforce `deny_unknown_fields` on all risk configs; implement a 4-rule `SubmitRejectPolicy` + shorter cancel backoff than submit backoff on rate limits.
3. **Hyperliquid adapter audit checklist:** Verify QuantPyLib’s Hyperliquid wrapper against Monte’s real-world findings: `l2` + `bbo` separation (vs old slow `l2Book`), invisible liquidations on public `trades`, `cancelByCloid` `"f": true`, ALO-only batch splitting, 5-sig-fig price rules, DMS `scheduleCancel` (`$1M` gate), 50 s silence limit, and post-reconnect `clearinghouseState.szi` reconciliation.
4. **L2 queue calibration in `mm-research`:** When calibrating `ReplayOrderBook` on Hyperliquid, remember that Hyperliquid’s block image leads its trades by ~0.1 ms (`book_lead_ns = 5 ms`) and check whether QuantPyLib’s cancel-queue policy needs a `JoinsBehind` requote filter or power-law split to avoid phantom fills.
5. **Sub-second fair-value workflow in `mm-research`:** Adopt `Microprice(t+h, exclude_own_orders=True) - Midpoint(t)` as the canonical markout/target, `R²_no_change`, `StaticRatioRelativePriceFitSignal` basis cancellation, zero-intercept NNLS vs pruned XGBoost, and chronological splits with lookahead embargo.
6. **Future UI/Control Plane patterns:** Pull-based versioned snapshot caching + continuous zstd SSE, 5,000-point adaptive-coarsening live charts, benign fill-race error-badge filtering, live Microprice markout columns, and `--around-fill` trace replay with preserved warmup.

### Intentionally Leave Behind / Known Monte Gaps to Avoid Copying
- **No raw-wire capture:** Monte normalizes before Avro; keep MM’s optional Yenwood Step 1 raw-wire tap option open during the QuantPyLib audit.
- **No live gap resync & NATS live-clock drift:** Core NATS drops envelopes on 8 MiB overflow without resyncing books, and live `now_ns` absorbs NATS transit jitter; verify how QuantPyLib’s direct `Gateway` + `QET` avoids this.
- **No equity execution & non-simulatable Databento:** Databento feeds are useful as a reference for Phase 4 data ingestion (`20:30 America/New_York` MBO seed, `EQUS.MINI` Sunday window), not for equity OMS or simulation.
- **Full Rust DAG + NATS + Postgres + compactor ops surface:** Unnecessary complexity for Phase 1 `mm-capture` if QuantPyLib’s `L0ArchiveSink` (`.qbn`) + `QET` covers MM cleanly; revisit NATS fanout only once multiple live strategies + UI need shared single-connection feeds.
