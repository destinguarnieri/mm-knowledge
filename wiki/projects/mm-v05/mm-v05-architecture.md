# MM v05 Architecture Blueprint (Multi-Asset Rust Core)

Status: in progress

**December 23, 2026 alignment.** Reconciled §§2, 3.1–3.4, 3.6, 6.1–6.2, 7, and 10 with the four confirmed Component 1–4 companion specifications: [[projects/mm-v05/margin_and_accounting/mm-v05-margin-and-accounting|Margin & Accounting Rev 0.4]], [[projects/mm-v05/event-engine/mm-v05-event-engine|Event Engine Rev 0.3]], [[projects/mm-v05/instrument-identity/mm-v05-instrument-identity|Instrument Identity Rev 0.3]], and [[projects/mm-v05/capture-and-storage/mm-v05-capture-and-storage|Capture & Storage Rev 0.3]]. Components 5–10 remain pending; implementation, qualification, and rollout gates in §10 remain open.

**December 11 review.** See [[projects/mm-v05/mm-v05-architecture#10. Open decisions and rollout evidence|§10 for unresolved decisions]] and [[projects/mm-v05/mm-v05-architecture#11. Targeted source review|§11 for evidence from both packages]]. The blueprint records design intent. Reference behavior, proposed MM contracts and measured MM results are distinct. No rollout has been approved.

Clean-slate, asset-class-agnostic trading and research platform blueprint for a new sibling repository (`mm_v05`), drafted December 10, 2026. Built directly on [[projects/v2-multi-asset-foundation-principles|V2 Multi-Asset Foundation Principles]] and informed by source-level reference audits of [[projects/quantpylib-deep-dive|QuantPyLib]], [[projects/monte-deep-dive|Monte]], and the broader [[projects/open-source-infrastructure|Trading infrastructure review]].

**Supersedes:** [[projects/backend-v2-architecture|Backend v2 Architecture Blueprint (QuantPyLib Core)]] (December 8, 2026), which assumed a Python `backend_v2/` package inside `mm_v04` built on QuantPyLib as a core crypto-first dependency.

---

## 1. Strategic Intent & Scope

- **Equities, futures, options, and crypto on equal footing.** Futures and equities are near-term priorities alongside (or ahead of) crypto. Full options analytics and execution are intentionally deferred, but the core abstractions are designed so adding options, spreads, margin models, or FIX/DMA can use the same identity, event and accounting boundaries.
- **External repos are references, not dependencies.** QuantPyLib, Monte, Yenwood, Tread.fi, 0xArchive, Chronicle Queue, and LiquidityMapperFast serve as engineering textbooks — we harvest proven formats, invariants, and empirical venue calibrations while owning a clean-room core.
- **Fresh `mm_v05` monorepo.** Legacy `mm_v04` stays intact and frozen for its Research Journal, `research_mcp`, and v1 UI/runtime while `mm_v05` starts with zero legacy coupling, strict compile-time safety, and clean directory-scoped `AGENTS.md` boundaries.
- **Anti-overbuild posture.** Design the irreversible multi-asset, type-safety, and determinism seams cleanly on Day 1; keep Day-1 operations boring, single-host, and incremental.

---

## 2. Settled Architectural Decisions (December 10, 2026)

| Axis | Decision | Rationale |
| --- | --- | --- |
| **Repository home** | New sibling monorepo `mm_v05/` | Clean slate for Rust + Python workspace without v1 legacy drag; `mm_v04` keeps running Journal/UI untouched. |
| **Language & boundary** | **Rust core** (hot path, books, signals, engine, sim, OMS, risk, ledger, live) + **Python** (research, fitting, config/spec generation, analysis, and optional PyO3 hook for slower bar/portfolio strategies) | Deterministic signal propagation and MBO throughput in Rust; fast research discovery in Python. Python never owns sockets, signing, OMS state, or risk gates. |
| **Strategy horizons** | **Unified event core** serving sub-second microstructure (L2/L3/BBO/trades) and intraday/multi-day bar & portfolio strategies | One deterministic `step()` engine, OMS, risk, and ledger across all horizons; only the pluggable execution/fill model varies. |
| **Canonical storage** | Explicit cleartext-header 8-byte-aligned fixed-point `int64` binary (`MMB1`: `128 B` `FileHeader`/`BlockHeader`, `96 B` `BlockDictEntry`, `128 B` `RowPrefix`, `40 B` `Footer`, `BlockIndex` with external dual-clock bounds) with independent zstd frames, `CRC32C` + external trusted manifest `SHA-256` (`file_sha256` + `canonical_payload_sha256`), Arrow export, and derived Parquet | Target faster scans, dual-clock block skipping, and torn-tail recovery (see [[projects/mm-v05/capture-and-storage/mm-v05-capture-and-storage|Capture & Storage Rev 0.3]]). The proposed 5–20× speedup over Avro is unverified. Measure decompression, row-to-column conversion and Python handoff separately. |
| **Raw-wire capture** | **Always-on tiered raw wire:** multi-extent native `.dbn.zst` + whole-frame paired receipt sidecar for Databento; framed `.raw.zst` (`64 B` `RAW1`, including `RestSnapshot` + connect/disconnect markers) for public WS/broker feeds on a background writer thread, with hash-chained `.tape.mmt`, quarantine index, and cross-file commit log recovery | Normalizer bugs become non-fatal (deterministic `ExactTapeRebuild` vs. `UpgradedSnapshotRebuild` from raw wire) and yield exact CI replay fixtures; per-venue retention policy controls future OPRA-scale volume. |
| **Live data transport** | Pluggable `MarketDataSink` / `MarketDataSource` trait boundary — simple single-host file/in-process/UDS on Day 1, Core NATS (or SHM) pub/sub on Day 2 | Zero overbuild on Day 1 without painting ourselves into a single-consumer corner on Day 2. |
| **Initial venues** | **Data:** Databento (US equities & CME futures) + Hyperliquid + Binance (perp & spot). **Execution:** IBKR (equities & futures via IB Gateway/TWS API) + Hyperliquid + Binance. | Exercises multi-asset seams immediately (L3 MBO + L2 + sessions + broker API + 24/7 crypto) so crypto assumptions cannot harden into the core. |

---

## 3. Core Invariants: Seven Multi-Asset Seams + Jane Street Upgrades

The seven foundational seams from [[projects/v2-multi-asset-foundation-principles|V2 Multi-Asset Foundation Principles]] are reinforced with six battle-tested prop-shop ("WWJD") invariants to reduce invalid states and target reproducible decisions. Verify these properties under §10. WWJD is a design exercise, not a claim about any firm’s internal systems.

### 3.1 Compile-Time Domain Safety & Bitemporal Security Master (Seams 1 & 2)
**Detailed specifications:** [[projects/mm-v05/instrument-identity/mm-v05-instrument-identity|MM v05 Instrument Identity, Security Master and Reference Data (Rev 0.3)]] and [[projects/mm-v05/margin_and_accounting/mm-v05-margin-and-accounting|MM v05 Margin and Multi-Asset Accounting (Rev 0.4)]].

- **Zero bare primitives across module boundaries.** Enforce domain invariants with zero-cost Rust newtypes:
  - Quantities & values: `Price(i64)` at canonical `1e9` fixed-point scale with an explicit Phase 0 fail-loud ceiling (`Err(UnsupportedPricePrecision)` for `< 1e-9` or range overflow; binary fractions down to `1/512` exact); compact market-data archive `Qty(i64)` (using immutable `archive_qty_scale` on feed/block bindings) widened losslessly at the accounting boundary to `Qty(i128)` / `SignedQty(i128)` (pinned via `accounting_qty_scale` on `InstrumentSpec`); `Notional(i128)` and monetary arithmetic via checked wide `mul_div` (`I256`/double-width limbs, rounding only at economically specified boundaries); `Money { amount: i128, unit: AssetId }` at `1e12` scale.
  - Distinct clock types: `ExchTsNs(i64)`, `DispTsNs(i64)`, `KernTsNs(i64)`, `CaptureRecvTsNs(i64)`, `ConsumerRecvTsNs(i64)`, `EngineTsNs(i64)`, `EffectiveTsNs(i64)`, `DurationNs(i64)`, and `EngineSeq` — physically preventing exchange-clock, provider-dispatch, capture-receipt, consumer-receipt, and engine-clock arithmetic bugs.
  - Distinct IDs: `InstrumentId(u64)`, `InstrumentRole` (`Contract | ConversionPair | ReferenceIndex`), optional `SecurityId`, `AssetId`, `AccountId(u32)`, `StrategyId(u32)`, `OrderId(u64)`, `ClientOrderId(u128)`, `VenueOrderId`. New `InstrumentId`s are minted strictly via an append-only, canonical-batch-sorted `identity_registry` (no global post-publication alias redirects).
  - Exhaustive matching: ban wildcard `_ =>` catch-alls on `AssetClass`, `OrderState`, `SessionState`, `CashflowKind`, and economic convention enums so adding `Option` or a new order state causes the compiler to audit every call site.
- **Bitemporal immutable Security Master (`InstrumentSpec` vs. `VenueMarketRules` / `TradingSpec`):**
  - Never key core subsystems on bare ticker strings (`"BTC"`, `"AAPL"`, `"ESZ6"`). Every record is versioned by `(valid_from_ns, known_at_ns)` so reused tickers, delistings, and decade-repeating futures codes never collide or leak future metadata.
  - **Economic vs. trading split:** Pure economic `InstrumentSpec` (resolved without requiring an executable route) holds `role`, optional `security_id`, `asset_class` (`Equity | Future | Option | Perp | Spot | Fx`), `clearing_scope`, `quote_ccy`, `settlement_ccy`, `accounting_qty_scale`, exact rational `multiplier`, exhaustive AC §4.2 economic axes (`PayoffConvention`, `VariationModel`, `PremiumConvention`), `rounding_by_operation`, and `settlement_calendar_id`. Venue/segment trading mechanics live separately in bitemporal `VenueMarketRules(InstrumentId, TradingVenue, MarketSegment)` (`tick_rule` with exact integer variable tick ladders, `size_spec` lot/min-notional filters, `trading_calendar_id`, `listing_role`), composed at admission with route rules, `VenueCapabilities`, permissions, and fee schedule into a point-in-time `TradingSpec`.
  - Optional economic slots (`None` until active): `expiry_ns`, `real_expiration_date`, `underlying_id`, `futures_spec`, and `option_spec` (including `OptionSpec.settlement`: `Physical(Single | Basket) | Cash`; refdata cash deliverable legs use `DeliverableCash::Known(Money) | PendingMemo { occ_memo_ref }` so Phase 0 defers automatic final posting of incomplete delayed-CIL exercises while gating dependent risk until the final OCC memo arrives).
  - **Multi-process SMP startup gate:** Account, ownership, margin-group, and `SelfMatchPreventionBindings` tables are bitemporal and access-restricted. Whenever concurrent processes within a legal entity have potential matching-path overlap without verified native SMP or proven serialized crossing exclusion, startup and admission block fail-closed (`Err(UnprovenSelfMatchProtection)`).
  - **No live HTTP metadata fetches in replay:** Security Master, calendars, corporate actions, and fee schedules are loaded as content-addressed immutable binary snapshots hashed (`snapshot_sha256`) into every live and backtest run manifest. Derived Parquet mirrors live outside `snapshot_sha256` under `derived/` with `mirror_manifest.json` pinning `source_snapshot_sha256`. Snapshots are built offline from explicit vendor sources (Databento `Definition`/`Statistics` for futures/equity specs and rolls; a dedicated corporate-actions vendor feed such as Databento Reference/Corporate Actions or Polygon/Sharadar for splits, dividends, and symbol changes).

### 3.2 Unified Event Model, `MMB1` Storage & Raw-Wire Tap (Seam 3)
**Detailed specification:** [[projects/mm-v05/capture-and-storage/mm-v05-capture-and-storage|MM v05 Market Data Capture, Storage and Recovery (Rev 0.3)]].

- **Canonical `MMB1` container:** Self-describing cleartext-header, 8-byte-aligned `#[repr(C)]` record family (`128 B` `FileHeader` carrying **`colo_id`**, `128 B` cleartext `BlockHeader`, fixed `96 B` `BlockDictEntry`, uniform `128 B` `RowPrefix` + 8B-aligned payload bodies, `BlockIndex` with external dual-clock bounds, and `40 B` `Footer`) with explicit `(schema_id, schema_version)` and mandatory zeroed padding bytes:
  - Market events: `Bbo` (L1/NBBO), `Mbp` (L2 aggregated, `32 B` levels), `Mbo` (L3 order-by-order with an optional `participant_id: u64` slot — `0` for anonymous TradFi ITCH/Pillar/MDP3, interned/hashed wallet ID for attributed Hyperliquid L4 / on-chain books — plus `Mbo(action=None)` boundary-only `F_LAST`), `Trade` (with trade-condition flags for auctions/odd-lots/off-exchange and observed vs. inferred aggressor side), `Bar` (derived or native), `MarketStatus` (halts/LULD/auctions/session changes), `Discontinuity` (transport drop, sequence gap, book re-seed — anchored to receive time and venue/stream sequence rather than `ts_exch_ns = 0`).
  - Shared-envelope `MMJ1` execution journals: reuses `MMB1`'s `128 B` `FileHeader`, `BlockIndex`, and `40 B` `Footer` with dedicated `128 B` `JBLK` block headers indexing `engine_seq` steps (`OrderIntent`, `OrderUpdate`, `Fill`, `LedgerEntry`, `RiskLimitUpdate`, `OperatorCommand`, `ReferenceDataUpdate`). Live `MMJ1` writes strictly uncompressed (`codec = None`) WAL blocks carrying **inline self-contained normalized market inputs** (zero zstd overhead on pre-send `fdatasync` and no dependency on 15-min `MMB1` seals). Offline post-seal compaction may substitute eligible inline groups with `MarketPayloadRef` slices verified by `expected_expanded_group_sha256` and pinned by exact physical `file_sha256` in the journal manifest's `pinned_mmb_dependencies` (zero silent retargeting).
  - Every canonical market row carries explicit clock slots (`ts_exch_ns`, `ts_disp_ns`, `ts_recv_ns`, `ts_kern_ns`) with presence flags (never silently substituting clocks), `u64` venue sequence slots (`NONE | SCALAR | RANGE | RANGE_WITH_PREV`), and monotonic ingress/expansion sequences.
  - Each sealed `MMB1` block keeps `record_count`, `connection_epoch`, `codec`/`codec_level`, external dual-clock `min/max ts_exch_ns` and `min/max ts_recv_ns`, and separate `plain_dict_crc32c` / `plain_rows_crc32c` / `stored_crc32c` / `header_crc32c` (`CRC32C`) outside the independent zstd frame, paired with an **external trusted manifest `SHA-256`** (`file_sha256` + `canonical_payload_sha256`) and external `BlockIndex` enabling provable dual-clock block skipping without decompressing skipped payloads. Per-block `BlockDictEntry` tuples resolve `local_id -> (InstrumentId, feed_instrument_id, archive_qty_scale, ...)` via the pinned segment catalog and **forbid `InstrumentId(0)` in canonical rows** (unmapped/invalid records route to the quarantine index + receive/sequence-anchored discontinuities).
  - Explicit timer-driven + UTC boundary-driven block sealing with completion-bucket cross-boundary routing and committed manifest interval records for quiet 15-min windows (fixing QuantPyLib's event-only seal bug where quiet symbols stay unsealed in RAM across day boundaries).
- **Raw-wire capture, recovery & deterministic rebuild policy:**
  - **Databento:** Preserve multi-extent native `.dbn.zst` (v3/v4 dispatch) paired with a whole-frame receipt sidecar recording local capture receipt time, connection, and packet boundaries alongside live records; distinguish historical backfill from live capture and preserve missing clocks explicitly.
  - **WS / Broker public feeds (Hyperliquid, Binance, IBKR):** Background `nice 10` writer records `64 B` `RAW1`-framed `.raw.zst` (`ingress_seq`, `ts_recv_ns`, `conn_id`, `msg_kind`, `len`, `raw_bytes`) covering `InboundWs`, `RestSnapshot` (essential for rebuilding diff-book venues like Binance), `Connect`, and `Disconnect`. Governed by a per-venue retention/tiering policy (e.g., 14–30d NVMe -> S3 cold archival, disableable for future high-volume feeds).
  - **Cross-file commit log & rebuild modes:** Ordered persistence (`raw+receipt -> tape+quarantine+prov+mmb -> commit_log`) supports crash recovery by copying only the jointly verified clean prefix into a new object with a new-epoch gap. Hash-chained `.tape.mmt` files drive deterministic `mm-rebuild-mmb` in two explicit modes: `ExactTapeRebuild` (reproducing original snapshot/lineage) vs. `UpgradedSnapshotRebuild` (re-normalizing with newer refdata/normalizer without ever substituting into an original live journal).
  - **Secret isolation:** Private authenticated order/account frames never enter public raw-wire archives; private execution traces live in restricted journals with credentials redacted.

### 3.3 Session Calendars & Corporate-Action Separation (Seam 4)
**Detailed specification:** [[projects/mm-v05/instrument-identity/mm-v05-instrument-identity#7. Trading calendars, settlement calendars, BarSpec and observed MarketStatus|Instrument Identity Rev 0.3 §§7–8]].

- **No hardcoded 24/7 or 365-day assumptions** in staleness checks, scheduling, or annualization.
- **Precompiled UTC `SessionInterval` tables & separate calendar domains:** Runtime OS `tzdata` calls are banned in deterministic crates. Offline snapshot builds compile pinned IANA `tzdb` rules, holidays, early closes, and exchange schedules into sorted, disjoint half-open UTC nanosecond `SessionInterval` tables (with `session_id` cross-month stitching). Keep `TradingCalendar`, `SettlementCalendar` (e.g., US bank holidays keep equity trading open while advancing `T+1` settlement), `BrokerAccessCalendar`, and `FundingCalendar` strictly separate. Pluggable `TradingCalendar` + observed venue `MarketStatus` emit `SessionState` (`Pre | Auction | Open | Halted | Post | Closed`): the crypto `AlwaysOpen` calendar normally emits `Open`; equities and CME futures handle RTH/ETH, holidays, halts/LULD, and daily maintenance breaks cleanly without triggering false `StaleFeed -> cancel all` alarms.
- **Raw books, explicit adjustments & `SeriesId` type isolation:** Archives, order books, OMS, execution simulators, and `mm-accounting` always operate strictly on raw traded `InstrumentId`s, quantities, and prices. Adjusted price series and continuous futures series carry a distinct **`SeriesId`** type rejected at compile time by execution and accounting interfaces; splits, dividends, and futures contract rolls are represented as explicit adjustment and cashflow events.
- **Physical-delivery open-time flat gate:** For physically delivered futures, compute `flat_deadline` by subtracting `firm_safety_buffer` in **open trading time** (stepping backward across continuous exchange/broker exit windows and skipping breaks, maintenance, and holidays — never raw wall-clock subtraction) from `min(exchange_notice_hazard_ns, last_trade_ns, broker_closeout_cutoff_ns)`. Missing hazard or exit-window coverage blocks opening (`MissingDeliveryExitEvidence`).
- **Session-aware bar boundaries (`BarSpec`):** Define `BarSpec { clock: Utc | ExchangeSessionRth | ExchangeSessionEth | TradeDateDaily | Volume | Dollar }` in `mm-types` so crypto UTC bars, US equity RTH bars (`09:30–16:00 America/New_York`), and CME futures trade-date bars (`17:00–16:00 America/Chicago`, next clearing trade date) stay unambiguous across unified bar strategies.

### 3.4 Pure Synchronous Core & Unified Input Replay (Seam 7 + WWJD)
**Detailed specification:** [[projects/mm-v05/event-engine/mm-v05-event-engine|MM v05 Deterministic Event Engine, Time and Replay (Rev 0.3)]].

- **Single-threaded, async-free core:** `Engine::step(&mut self, input: &InputEnvelope, out: &mut EngineOutputs) -> Result<StepMeta, EngineFault>` is 100% pure and synchronous, reusing a caller-owned output buffer to avoid per-step heap allocations. Risk rejections are normal outputs (never undoing observed facts); `EngineFault` stops the affected owner without publishing ordinary executable outputs. Tokio, sockets, signing, timers, and disk I/O live strictly in thin outer adapter shells.
- **Replay everything, not just market data:** Because market updates, venue acks/fills, clocks, reference-data snapshots, risk-cap changes, and operator commands (`Pause`, `ReducePosition`, `Halt`) are all typed `EngineInput` variants recorded in the unified session journal, live, shadow-live, backtest replay, chaos DST, and bit-for-bit production bug reproduction ("time-travel debugging") all execute the exact same `step()` function.
- **Historical simulation (QuantPyLib §5):** Route each event to two views. Matching consumes exchange-time events. Strategy state advances only on delivery to the client. Model outbound submit and cancel delay separately from inbound responses and private fills. An order arriving at 9 ms must encounter a 3 ms book change even if the strategy sees it at 12 ms. Flag unreliable clocks and record the chosen approximation.
- **Packet ordering & equal-time tie order ([[projects/mm-v05/event-engine/mm-v05-event-engine#5.3 Equal-time tie order for independent simulated sources|EE §5.3]]):** Preserve row and packet boundaries, evaluating on complete instrument updates including DBN `F_LAST` boundaries. Across independent simulated sources eligible at the same instant, tie-break by: **(1)** restrictions already known to the engine (scheduled calendar transitions, permission/lease expiries, already-delivered mandatory controls), **(2)** venue-side market events and venue status changes (hard venue status subrank first), **(3)** arriving venue requests (`MarketTruthFirst` baseline; `InboundRequestFirst` sensitivity swaps ranks 2 and 3 per EE §5.4), **(4)** private deliveries, reconciliation results, risk observations, and external decision results, **(5)** public deliveries (including newly learned unscheduled venue halts and bitemporal refdata updates at their known time — never backdated), **(6)** ordinary strategy clocks, bar closes, and portfolio decisions, and **(7)** soft deadlines, then discretionary operator commands. Recorded single-lane ordering and atomic groups always take precedence over class rank.
- **Exact session reproduction (MM proposal):** Assign a session-local `EngineSeq` to every consumed input group, including timers, private responses, commands and external Python decisions. Preserve observed time and packet grouping. Replay in consumption order with external effects disabled. Compare emitted intents and state with recorded outputs. Publisher sequence detects transport gaps and cannot order independent producers.

- **3-phase packet lifecycle + zero-alloc signal DAG (harvested from Monte):**
  Allocation target applies to steady-state DAG propagation. Measure output vectors and simulation buffers separately.
  1. **Phase 1 (Market Update):** Advance `EngineTsNs` -> update `OrderBook` (with leading-trade adjustment & `CrossingEvidence` where applicable) -> propagate topological DAG via reusable bitset (`PendingSignals`, zero heap allocs) -> evaluate Actors/Strategies (`observe -> desired -> reconcile`).
  2. **Phase 2 (Pre-Reset EOP):** Run end-of-packet accumulators/aggregates/bar-closers in topological order -> flush coalesced samplers and bar-level strategy evaluations.
  3. **Phase 3 (Cleanup):** Reset impulses, publish `PreviousPacket`, refresh stateless derived expressions (no actors run, no sampler rows emit).
- **Pluggable `ExecutionModel` behind one strategy boundary:**
  - **`MboL3Fifo`:** FIFO only where product and routing rules support it. Identify the actual execution book and allocation rule. Reject unsupported configurations or label approximations. Monte §8.3 reconstructs US equity books and supplies no Databento fill model.
  - **`CalibratedL2`:** Level queue model incorporating Monte's empirical anti-phantom-fill rules — `book_lead_ns` (`RecentCancels` restoration, e.g., `5 ms` on Hyperliquid), `JoinsBehind` requote detector, and power-law cancel split (`k = 2.0`).
  - **`TopOrBarModel`:** Spread/VWAP/slippage execution models for intraday, daily, and cross-sectional portfolio strategies.

### 3.5 Strict OMS FSM & `VenueCapabilities` (Seam 5)
- **Candidate 10-state `OrderManager` FSM** (`PendingSubmit`, `Resting`, `PendingCancel`, `PendingReplace`, `PendingSubmitAndCancel`, `PendingFill`, `Filled`, `Canceled`, `Rejected`, `Expired`) with atomic batch intent application + rollback, two-phase intent logging before wire send, fill-before-ack and late-fill retention (`120 s`), and strict fill-ID deduplication.
- **Recovery boundary:** Monte §6.2 lists nine states. MM proposes PendingReplace. Decide whether parent/child links already encode the required transitions. Separate order type, time in force, post-only flags and auction instructions when defining the capability matrix. Atomic rollback applies to local batches before send. QuantPyLib §5 records pending state before sending. Monte §8.1 checks order status, fills and position after reconnect. Neither description establishes a durable restart protocol. Treat an ambiguous send as unresolved exposure until reconciled. Keep diagnostic traces separate from records required for recovery.

- **Shared `VenueCapabilities` descriptor** (Monte §8.5 pattern) consumed identically by config validation, `OrderManager`, live runner, and `mm-sim`: `client_order_ids`, `modify_support`, `rejected_modify_keeps_parent`, `modify_pipelining`, `supported_order_types` (`Limit`, `Market`, `IOC`, `FOK`, `ALO`, `Stop`, `Auction`), `supports_reduce_only`, `supports_multi_leg`, `requires_locate`, `fills_report_fees`, `cancel_all_behavior`.
- **Combo-ready `OrderIntent`:** Optional `legs` / `parent_id` fields reserved on Day 1 so calendar spreads and options combos fit later without an OMS rewrite.

### 3.6 Double-Entry Ledger, 3-Ring Risk & State Introspection (Seam 6 + WWJD)
**Detailed specification:** [[projects/mm-v05/margin_and_accounting/mm-v05-margin-and-accounting|MM v05 Margin and Multi-Asset Accounting (Rev 0.4)]] tracks the account model, instrument economics, posting rules, margin calculations, firm-wide risk, worked examples and two-reviewer sign-off. Design is confirmed; implementation and broker qualification remain open.

- **Double-entry ledger (MM design work):** Preserve physical account, source event, native units and currency. Derive balances, positions and P&L from immutable postings. Account-level activity can lack strategy attribution. Reconcile any allocations plus residuals to physical totals.
- **Economic primitives:** Separate units/contracts, multiplier, settlement currency, signed exposure, cash movements, collateral and available funds. For two contracts with a $50 point value, a one-point move is $100 before costs. Neither gross exposure nor the margin requirement is that cashflow. Specify settlement basis resets so subsequent close P&L excludes variation already posted. See §10 for required examples.
- **Account ownership:** Prefer one strategy per dedicated account or subaccount. IBKR STL is the first candidate, with linked dedicated accounts as fallback. Eligibility and API behavior remain open. A single order owner handles strategy and manual activity for each account. Multiple strategies sharing an account, virtual books and internal netting are conditional extensions.
- **Aggregate risk:** Track initial margin, maintenance and liquidation at their applicable scopes. Aggregate firm exposure and NAV across traditional and crypto venues without treating independent collateral as fungible. Resolve concurrent reservations and common-owner self-match prevention even with dedicated accounts.
- **Explicit reconciliation failures:** Unexpected venue fills, unknown order IDs, or position drift on reconnect emit `ReconciliationMismatch` -> immediately halt new risk and alert (never silently overwritten).
- **Three-ring defense-in-depth risk (`mm-risk`):**
  1. **Ring 1 — Venue/Broker Native Guards:** Hyperliquid `scheduleCancel` DMS (respecting `$1M` volume gate), IBKR protections subject to configuration and disconnect tests.
  2. **Ring 2 — In-Process Rust `RiskModel`:**
     - *Day-1 essentials (Monte-inspired):* Feed-validity gate (`seeded ∧ ¬stale ∧ ¬gapped ∧ ¬crossed`, session-aware so market close isn't treated as a stale feed), own-order-excluding `Microprice` price collar, per-instrument and global exposure caps, `Normal / ReducePosition / Stopped` drawdown latches (live always boots `Stopped`), 4-rule `SubmitRejectPolicy`, asymmetric rate-limit backoff (shorter cancel backoff than submit backoff), `#[serde(deny_unknown_fields)]` configs, and dual `flock` locks on hashed signer key + account ID.
     - *Pluggable before affected trading is enabled:* Reg T, Portfolio Margin, SPAN, short-locate/SSR checks, and options Greeks limits (`delta`/`gamma`/`vega`).
  3. **Ring 3 — Out-of-Process Watchdog (`mm-watchdog`, Phase 3+):** Ultra-simple independent process reading broker/exchange drop-copy positions and heartbeats that alerts or flattens even if a strategy process hangs or miscalculates its own PnL.
- **Full state introspection:** Every live process can emit a structured, point-in-time state snapshot (open orders, positions, ledger balances, feed validity, session state, risk headroom, latency histograms, active config + refdata hashes) for operators and future UIs without parsing text logs.

---

## 4. Monorepo Layout, Crate DAG & Python Boundary (`mm_v05/`)

### 4.1 One-Way Dependency DAG

```text
                       ┌──────────────────────┐
                       │      mm-types        │  Newtypes, clocks, IDs, enums,
                       │   (no I/O, no std    │  InstrumentSpec, VenueCapabilities,
                       │    nondeterminism)   │  EngineInput / EngineOutput
                       └──────────▲───────────┘
                                  │
        ┌──────────────┬──────────┴──────────┬──────────────┐
        │              │                     │              │
   mm-format      mm-refdata             mm-book       mm-accounting
 (MMB1, raw.zst, (bitemporal sec      (MBO/MBP/BBO,   (double-entry
  DBN, Arrow)     master, calendars)   feed validity)  ledger, recon)
        │              │                     │              │
        │              └──────────┬──────────┘              │
        │                         ▼                         │
        │                    mm-signals                     │
        │            (zero-alloc DAG, 3-phase,              │
        │             indicators, TreeEnsemble)             │
        │                         │                         │
        │              ┌──────────┴──────────┐              │
        │              ▼                     ▼              │
        │           mm-oms                mm-risk           │
        │      (10-state FSM)       (RiskModel, gates)      │
        │              └──────────┬──────────┘              │
        │                         ▼                         │
        └──────────────────►  mm-engine  ◄──────────────────┘
                   (pure synchronous step() runtime)
                         ▲                   ▲
           ┌─────────────┘                   └─────────────┐
           │                                               │
       mm-sim                                       mm-transport
 (dual-route replay,                             (Day-1 file/UDS,
  MBO/L2/Bar models)                              Day-2 Core NATS)
           ▲                                               ▲
           │                                               │
   ┌───────┴────────┐                            ┌─────────┴──────────┐
   │  python/mm_py  │                            │     mm-venues      │
   │  (PyO3 + Arrow │                            │ (Databento, HL,    │
   │   + research/) │                            │  Binance, IBKR)    │
   └────────────────┘                            └─────────▲──────────┘
                                                           │
                                                 ┌─────────┴──────────┐
                                                 │  bins/ (capture,   │
                                                 │  live, replay,     │
                                                 │  watchdog)         │
                                                 └────────────────────┘
```

### 4.2 Directory Layout & Scoped `AGENTS.md`

```text
mm_v05/
├── AGENTS.md                        # Tiny router (~20 lines) + crate DAG summary
├── Cargo.toml                       # Rust workspace (3 profiles: dev, dst, release)
├── deny.toml                        # Ban openssl-sys (rustls only), unknown registries
├── configs/                         # Strictly validated configs (deny_unknown_fields, no secrets)
├── deploy/                          # Linux systemd units, cgroup v2 CPUWeight, needrestart conf
│   └── colos/                       # Per-region host/service bundles (tok/, use1/, chi/, dev/)
├── crates/
│   ├── AGENTS.md                    # Determinism lints, newtypes, exhaustive match, expect tests
│   ├── mm-types/                    # [deterministic] core domain types & wire traits
│   ├── mm-format/                   # MMB1/MMJ1 codecs, .raw.zst wire tap, DBN/Arrow adapters
│   ├── mm-refdata/                  # [deterministic] bitemporal security master, calendars, corp actions
│   ├── mm-book/                     # [deterministic] unified MBO/MBP/BBO + feed validity + CrossingEvidence
│   ├── mm-signals/                  # [deterministic] 3-phase zero-alloc DAG, indicators, NNLS/TreeEnsemble
│   ├── mm-accounting/               # [deterministic] double-entry ledger, positions, reconciliation
│   ├── mm-oms/                      # [deterministic] candidate 10-state FSM, VenueCapabilities enforcement
│   ├── mm-risk/                     # [deterministic] RiskModel trait + Day-1 safety gates
│   ├── mm-engine/                   # [deterministic] pure step(&InputEnvelope, &mut EngineOutputs)
│   ├── mm-sim/                      # [deterministic] causal replay, MBO/L2/Bar execution models, batch runner
│   ├── mm-transport/                # MarketDataSink/Source traits (Day-1 local/UDS -> Day-2 NATS)
│   └── mm-venues/                   # Async adapters: Databento, Hyperliquid, Binance, IBKR
├── bins/
│   ├── capture/                     # mm-capture (AGENTS.md: zero secrets, fail-loud data integrity)
│   ├── live/                        # mm-live + mm-watchdog (AGENTS.md: ALL Safety First / capital rules)
│   └── replay/                      # mm-replay, mm-sample, mm-rebuild-mmb (from raw wire)
└── python/                          # uv workspace (Python >=3.11)
    ├── pyproject.toml
    ├── mm_py/                       # PyO3 extension (Arrow/Polars readers, fast replay, optional BarStrategy hook)
    └── research/
        ├── AGENTS.md                # Clean-room discovery & OOS evaluation rules
        ├── harness/                 # Clean contract: loaders, markouts, fitting, model exporters
        └── experiments/             # Isolated studies (NEVER imported by harness/ or live)
```

### 4.3 Hard Containment on the Rust / Python Boundary
- **Research & fitting in Python:** `mm_py` exposes Arrow/Polars readers over `MMB1`/`.dbn.zst`, `mm-sim` replay invocation, and strict evaluation utilities (`Microprice(exclude_own_orders=True) - Midpoint` markouts, `R²_no_change`, basis cancellation, chronological splits with lookahead embargo, NNLS / XGBoost / LightGBM / quantile fitting).
- **Zero-rewrite promotion where possible:** Fitted linear combinations, tree ensembles, and declarative signal/actor graphs export as immutable JSON/binary artifacts executed natively in Rust (`mm-signals`).
- **Contained PyO3 hook for slower bar/portfolio strategies:** Bar/swing strategies prototyped in Python may run via PyO3 callbacks during research (and optionally in early low-frequency live testing), subject to an absolute rule: **Python only emits pure `OrderIntent`s into the Rust `RiskModel` -> Rust `OrderManager` -> Rust `mm-venues` pipeline.** Python never holds credentials, opens exchange sockets, signs payloads, or bypasses risk/OMS checks.

---

### 4.4 Research and production parity

Monte §§1, 4–5, 7 and 9 connect content-addressed signal definitions, event sampling, label-only lookaheads, chronological evaluation and native inference. Keep feature validity and warmup identical through export. Share decoding and case-independent signal work across sweeps. Isolate orders, fills, inventory, risk and any feature affected by own orders. Compare each case with a standalone run.

QuantPyLib §5 runs portfolio bars outside its live OMS. MM must demonstrate one portfolio decision across asynchronous sessions using only available observations, then route resulting orders through the same risk, OMS and accounting logic as a tick strategy. A model fit alone cannot demonstrate this parity.

## 5. Venue Adapter Engineering Blueprint

These are integration targets. Treat empirical delays, gate thresholds, subscription limits and host tuning as versioned reference observations. Verify them on the selected product, feed and deployment before use.

- **Databento (`mm-venues/src/databento/`):**
  - Live TCP (`dbn` crate) + historical backfill sharing native `.dbn.zst`.
  - Covers US equities (`EQUS.MINI`, `XNAS.ITCH`, `ARCX.PILLAR`, `BATS.PITCH`, `XNYS.PILLAR`, `EDGX.PITCH`) and CME futures (`GLBX.MDP3`) across `MBO`, `MBP-10`, `MBP-1`, `Trades`, `Status`, and `Imbalance`.
  - Monte §8.3 covers US equities only. Preserve complete snapshot boundaries, priority changes and paired fill/cancel handling where verified. Validate the 20:30 New York seed and EQUS.MINI restart window per dataset. CME seeding, status, imbalance, session rules and matching need independent evidence.
- **IBKR (`mm-venues/src/ibkr/`):**
  - Target IB Gateway / TWS for equities and futures behind a modular broker adapter. Verify STL subaccount permissions, consolidated margin visibility and watchdog scope. Distinct client IDs identify connections. See [IBKR client ID documentation](https://www.interactivebrokers.com/docs/tws-api/doc/order-management/master-client-id).
  - Enforces strict startup reconciliation of open orders, executions, and positions (`reqOpenOrders`, `reqExecutions`, `reqPositions`), respects IBKR pacing limits via asymmetric rate-limit backoff, handles contract ID (`conId`) resolution through `mm-refdata`, and supports `ReconciliationMismatch` halts. Verify disconnect behavior before relying on native cancellation.
- **Hyperliquid (`mm-venues/src/hyperliquid/`):**
  - Public capture subscribes to `l2` (initial snapshot + ~540 ms diffs) + `bbo` (~100 ms) + `trades` with separate `L2StreamBook` and `bbo` reconciliation (re-applying fresher `bbo` without corrupting `WsL2Diff` removal indices) and `book_lead_ns = 5 ms` in `CalibratedL2`. Future upgrade path: node/gRPC `StreamL4Book` plugs directly into `Mbo` using the reserved `participant_id` slot for exact FIFO queue + wallet attribution without engine changes.
  - Order entry uses custom key-order-preserving EIP-712 MessagePack `Wire` serializer (golden-tested against HL SDK), strictly monotonic `NonceClock` + `SignatureGuard` `(r -> digest)` ring buffer, 128-bit `cloid`, `"f": true` fast cancels, separate batches per TIF (`Alo`/`Gtc`/`Ioc`), exact `szDecimals`/5-sig-fig validation, 50 s silence guard, `scheduleCancel` DMS (`$1M` gate aware), and consistent `vault_address` handling across *all* REST and WS endpoints.
- **Binance (`mm-venues/src/binance/`):**
  - **Strict process separation:** Spot (`mm-capture-binance-spot`) and USD-M Perp (`mm-capture-binance-usdm`) run as separate `systemd` units so a dead category never hides behind a surviving one.
  - Implements routed WS shard caps (`/public` <= 25 streams/conn, `/market` <= 190), planned 23h rolling socket rotation without canceling resting orders, diff-depth REST snapshot tapping into `.raw.zst`, and filters non-print `X: NA` / `INSURANCE_FUND` / `ADL` trades.

---

## 6. Runtime, Storage & Multi-Region Ops Topology

### 6.1 Autonomous Colo Cells & Process Isolation
- **Autonomous colo cells (never put an ocean inside a trading loop):** Each deployment region (`tok` for Hyperliquid/Binance, `use1` for US equities/IBKR, `chi` for CME futures, `dev` for local) runs self-contained capture and live processes with zero cross-region hot-path dependencies. Slower multi-asset bar/portfolio strategies can run from a single VPS (e.g., `use1`) while venue-local recorders capture clean timestamps per colo; sub-second strategies run in the same colo as the traded venue (with any cross-region reference signals arriving over an explicitly timestamped WAN link so `ts_recv_ns - ts_exch_ns` matches between live and replay).
- **Hub-and-spoke archival & private operator control:** Each colo writes locally to NVMe and ships sealed 15-min segments asynchronously to one central S3/R2 bucket partitioned by `{colo}`. Research pulls from S3 across all colos. Trading hosts expose **zero public ports**: operators, `mm-watchdog`, and the future Desktop App connect strictly over encrypted private tunnels (WireGuard VPN or SSH; e.g., self-managed WireGuard or zero-config managed WireGuard like Tailscale) to a loopback-only authenticated state/control endpoint. Portable release binaries (no `-march=native`) + `deploy/colos/<colo>/` configs make graduating from a cloud VPS to bare-metal colocation a config change rather than a rewrite.
- **Incident alerting & kill-switch discipline (institutional model — no chat-app controls):**
  - **PagerDuty only for critical alerting:** Typed, deduplicated alerts fire to **PagerDuty** by severity (`P1` wake/halt: `ReconciliationMismatch`, `DrawdownShutdown`, `WatchdogHeartbeatLost`, unexpected live crash; `P2` inspect: `StaleFeed`, recorder restart loop, S3 upload lag). Never route trading alerts or controls through consumer chat apps (Discord, Telegram, Slack bots).
  - **Bounded operator commands & manual ("cyborg") trading:** `mm-ctl` CLI (Phase 3, over SSH/WireGuard) and a dedicated **Desktop App** (Phase 4, e.g., Tauri/Electron consuming pull-based zstd-SSE state snapshots over private tunnel with constant-time auth token / mTLS) issue strictly bounded commands (`Pause`, `ReducePosition`, `Flatten`, `Halt`, `ResetHwm`, safe live parameter tweaks, and `ManualOrderIntent`). Manual/discretionary UI trades **never** bypass the engine directly to a broker or exchange: they enter as typed `OperatorCommand::ManualOrderIntent` events attributed via the exhaustive `Attribution::Manual { operator_id }` enum ([[projects/mm-v05/margin_and_accounting/mm-v05-margin-and-accounting#3.2 Explicit event attribution|AC §3.2]]) and pass through the exact same `mm-risk` collars/caps -> `mm-oms` -> `mm-accounting` ledger -> unified replay journal pipeline.
- **Zero-downtime strategy rollout & upgrades:**
  - Run strategies in separate processes with dedicated accounts where feasible. Adding a strategy should leave existing runners uninterrupted. Account-level isolation still requires coordination wherever margin, ownership controls or firm limits overlap.
  - Every new strategy follows a 4-stage launch gate: `--dry-run` (config/refdata validation) -> `--shadow-live` (real feeds, simulated fills, zero orders) -> `--live` booting `Stopped` (reconciles state, zero orders) -> operator enables `Normal` at small size.
  - Binary deployments never auto-restart live strategies; upgrades stage binaries and swap during natural flat/market-close windows.
- **Fail-loud public recorders (`mm-capture`):** Strictly one unit per `(colo, venue, category)` (Monte's collision-prevention rule); exit non-zero on socket close, checksum mismatch, or session-aware silence timeout so `systemd` restarts cleanly and gaps are explicit in segment boundaries and `Discontinuity` records.
- **Hot-path I/O hygiene (harvested from Monte):** `TCP_NODELAY`, `16 KiB` TLS/WS read buffer (avoiding 128 KiB memset overhead), `ReadStamped` pre-decrypt receive timestamps + `TCP_QUICKACK` re-arming on `Poll::Pending`, `hold_with` deferred encoding onto a bounded channel consumed by a `nice 10` background writer thread.
- **Live strategy runners (`mm-live`):** For dedicated accounts, one process per strategy/account (`Restart=no` so crashes are inspected before resuming), booting in `Stopped`, locking both hashed signer key and account ID via `O_NOFOLLOW` `flock`. Never hosted inside a web server.
- **Day-1 -> Day-2 Transport Evolution:** Day 1 writes local `MMB1` + `.raw.zst` files (and optional UDS stream for single-consumer live). Day 2 drops Core NATS into `mm-transport` (`GOMAXPROCS=2`, loopback `SO_BUSY_POLL=0`, 1 s `PING` responder, least-privilege per-unit ACLs) to fan out to multiple strategies and a pull-based zstd-SSE `LiveViewer`.

### 6.2 Local NVMe & Archival Layout (Partitioned by `{colo}`)

```text
/data/mm/{colo}/
├── raw/<venue>/[<category>/]YYYY/MM/DD/...                      # .dbn.zst (+ sidecar) or .raw.zst (WS/broker)
├── mmb/<venue>/<asset_class>/<stream>/YYYY/MM/DD/<s_e>.mmb.zst  # 15-min UTC-aligned canonical L0 (colo_id in header)
├── journal/<strategy_or_account>/YYYY/MM/DD/<s_e>.mmj.zst       # Unified input + execution journals (uncompressed WAL live)
├── manifests/                                                   # External trusted SHA-256 manifests & cross-file commit logs
├── refdata/<snapshot_sha256>/                                   # Immutable bitemporal sec master/calendars/fees (binary)
└── derived/                                                     # Rebuildable Parquet bars, mirrors, samples, hourly stats
```

- **No tick data in Postgres.** Flat append-only binary files on NVMe synced to `s3://<bucket>/{colo}/...` (`rclone` / atomic spool) so distinct regions never overwrite each other's keys or silently mix receive-clock distributions in backtests. Any `MMB1` segments (and their dependencies) referenced by compacted `MMJ1` journals via `pinned_mmb_dependencies` are **locked under the journal retention class** and must never expire under shorter market-data TTLs.
- **Linux VPS baseline:** `chrony` NTP, `/etc/needrestart/conf.d/mm.conf` excluding `mm-*`, cgroup v2 `CPUWeight` (`1000` live/recorders/NATS vs. `20` compactor/timers/`user.slice`), and three-account privilege separation (`0600 root:root` secret env files read by systemd PID 1 before privilege drop).

---

## 7. Determinism, Testing & CI Invariants

- **Workspace-enforced `clippy.toml` on all `[deterministic]` crates:**
  - `deny`: `std::time::SystemTime::now`, `std::time::Instant::now` (must use injected `EngineTsNs` clock).
  - `deny`: platform `f64::*` / `f32::*` transcendentals (`exp`, `ln`, `powf`, `sqrt`, etc. — force pure-Rust `libm::*`).
  - `deny`: `std::collections::HashMap` / `HashSet` (force `BTreeMap` / `BTreeSet` for deterministic iteration).
  - `deny`: `await_holding_lock`; never enable `-ffast-math` or non-portable `-march=native` in shared builds.
- **Three Cargo profiles:** `dev` (deps at `opt-level = 2`, hot crates at `opt-level = 1` with overflow checks), `dst` (release-speed + `debug-assertions` + `overflow-checks` for multi-seed chaos testing), `release`.
- **Golden Expect Tests:** Committed human-readable snapshot diffs for order-book updates, `CrossingEvidence`, OMS transitions, ledger cashflows, corporate actions, and simulator fills.
- **Live-Bot Deterministic Simulation Testing (DST):** Runs the real `mm-engine` + live driver on simulated clocks across 20+ seeds injecting packet drops, crosses, recorder restarts, slow/rejected venue replies, fill-before-ack, reconnects, and crashes. Asserts exact position/ledger parity (`<= 1e-9` less in-flight fills), zero resting orders after shutdown, and byte-for-byte rerun identity. Distinguish clean shutdown from a partition where external state is unknown. Require evidence after reconnect before declaring orders cleared.
- **Mechanical & replay equivalence CI invariants ([[projects/mm-v05/event-engine/mm-v05-event-engine#10. Sweep isolation, determinism and performance|EE §10]], §14):**
  - **Prefix consistency:** Extending a historical run's end boundary must not alter earlier signals, fills, or ledger postings.
  - **Sweep isolation:** `Result(A alone) == Result(A with B) == Result(A with C, B)` across signals, orders, fills, risk decisions, and ledger outcomes.
  - **Checkpoint equivalence:** Restoring from any verified checkpoint and continuing must match an uninterrupted run in emitted outputs and state hashes.
  - **Static checks:** `#[serde(deny_unknown_fields)]` on all configs, no `#[derive(Debug)]` on secret-bearing structs, `cargo deny` banning `openssl-sys`, no wildcard `_ =>` on core domain enums, and Python AST check preventing `Midpoint` or own-order-polluted `Microprice` in markout code.

---

## 8. Explicitly Deferred (interfaces still need validation)

Kept out of Phases 0–3 while their seams remain reserved:

- **Options analytics & lifecycle:** IV surfaces, Greeks engines, assignment/exercise workflows, and exchange-native combo routing (slots reserved on `InstrumentSpec`, `OrderIntent`, `RiskModel`, `LedgerEntry`).
- **Distributed multi-host ops:** NATS clusters, Postgres segment catalogs, standalone compaction daemons, multi-colo replication (add in Day 2 when multiple consumers require fanout).
- **Kernel bypass & lock-free multi-threaded core:** Treat 1M+ events/sec as a benchmark target. Report the workload and latency distribution.
- **Web UI / Control Plane / Journal migration:** Legacy `mm_v04` continues serving Research Journal and `research_mcp`; build a thin pull-based zstd-SSE `LiveViewer` and control plane only after core infra is live-proven.
- **Direct FIX / DMA adapters:** IBKR IB Gateway covers early equities and futures; FIX slots into `mm-venues` later behind the same `VenueCapabilities` contract.

---

## 9. Phased Delivery Roadmap

The [[projects/mm-v05/mm-v05-planning-sequence#Checkpoint after component 4|planning sequence]] calls for an offline test of components 1–4 before the order book roundtable. Component numbers refer to design order and are independent of the delivery phases below.

- **Phase 0 — Repo Bootstrap & Deterministic Core Skeleton (`mm_v05/`):**
  Initialize Cargo + `uv` workspaces, crate DAG, `clippy.toml` determinism bans, `deny.toml`, scoped `AGENTS.md` files, `mm-types` newtypes, `mm-refdata` bitemporal snapshots, `mm-accounting` double-entry ledger, and `mm-format` (`MMB1` + `.raw.zst` + torn-tail recovery) with golden expect tests.
- **Phase 1 — Public Capture & Historical Ingestion (Zero Capital Risk):**
  Ship fail-loud `mm-capture` units for Hyperliquid (`l2`+`bbo`+`trades`) and Binance (separate spot + USD-M perp) writing `.raw.zst` + `MMB1`, plus Databento `.dbn.zst` historical backfill and live adapter (US equities + CME futures `MBO`/`MBP`/`Status`). Verify disconnect/crash recovery and deterministic `mm-rebuild-mmb` regeneration from raw wire on local macOS and Linux VPS.
- **Phase 2 — Unified Engine, Multi-Horizon Simulator & Python Research Bridge:**
  Proposed first proof: demonstrate a crypto instrument and a listed future through a minimal risk check, OMS, simulated fill, ledger and Python readback. Then implement `mm-book` (MBO L3 + MBP L2 + `CrossingEvidence` + session-aware feed validity), `mm-signals` (3-phase zero-alloc DAG + bar/microstructure nodes), `mm-sim` (`MboL3Fifo`, `CalibratedL2`, and `TopOrBarModel`), and `mm_py` PyO3/Arrow bridge + clean-room `research/harness/`. Prove both a calibrated L2/L3 microstructure replay and a multi-asset bar/futures/equities strategy through the exact same `mm-engine`.
- **Phase 3 — Live Execution, 3-Ring Risk & Chaos DST:**
  Extend the Phase 2 OMS and risk paths to live operation. Wire `mm-live` (unified input/execution journal, full state introspection, dual `flock`, `Stopped` boot), and execution adapters for **IBKR** (equities/futures paper -> live), **Hyperliquid**, and **Binance**. Pass multi-seed DST chaos suite and bit-for-bit journal reproduction before any live capital authorization; deploy independent `mm-watchdog`.
- **Phase 4 — Day-2 Pub/Sub Fanout, Desktop Console & Options Expansion:**
  Drop Core NATS into `mm-transport`, build the private-tunnel **Desktop App** (pull-based zstd-SSE live state snapshots + bounded kill-switch/control panel + markout/order views), bridge or migrate Research Journal workflows, and activate options/margin/FIX plugins inside the reserved seams.

## 10. Open decisions and rollout evidence

Unchecked items remain open. Close each with a decision and a reproducible example, fixture or measurement. Apply venue-specific checks before enabling that venue. Deferred products need representative design examples now and full certification only when enabled.

### Before freezing Phase 0 types and formats

- [ ] **Identity and economics.** Distinguish economic instrument, listing, data publisher, broker contract and routing destination. Specify as-of corrections, unit scales, checked arithmetic, negative prices, variable ticks, rounding and residuals. Demonstrate spot, linear and inverse payoffs or reject unsupported types explicitly. See [[projects/mm-v05/instrument-identity/mm-v05-instrument-identity#10. Worked fixtures|Instrument Identity Fixtures 1–16]] and [[projects/mm-v05/instrument-identity/mm-v05-instrument-identity#11. Implementation and evidence checklist|§11]].
- [ ] **Accounting.** Specify balanced posting groups by currency, quantity changes, idempotent event keys, revisions and reversals, realized basis, FX marks, unsettled versus available cash and collateral. Reconcile worked examples for equity split/dividend/borrow, futures daily settlement then close and roll, perp funding, spot fees in a third currency, late fees and a busted fill. Show both account and strategy totals. See [[projects/mm-v05/margin_and_accounting/mm-v05-margin-and-accounting#7. Worked fixtures|Margin & Accounting Fixtures 1–19]] and [[projects/mm-v05/margin_and_accounting/mm-v05-margin-and-accounting#8. Remaining lifecycle & implementation checklist|§8]].
- [ ] **Future options.** Walk one adjusted deliverable, a partial spread fill and exercise/assignment into underlying and cash through the proposed identifiers and ledger. Reserve expiry, settlement style, leg ratios and lifecycle links where necessary. Defer analytics and execution. See [[projects/mm-v05/instrument-identity/mm-v05-instrument-identity#8.3 Deferred options lifecycle seams and multi-leg combos|Instrument Identity §8.3]] & [[projects/mm-v05/instrument-identity/mm-v05-instrument-identity#10. Worked fixtures|Fixtures 1–16]] and [[projects/mm-v05/margin_and_accounting/mm-v05-margin-and-accounting#7. Worked fixtures|Margin & Accounting Fixtures]].
- [ ] **Storage.** Freeze byte order, explicit padding, nulls, scale, schema evolution, checksum coverage, block index and restart rules. Prove cross-language fixtures, damaged tails, quiet rollover, bounded queues and deterministic raw rebuild. Benchmark versus DBN/Avro on the same data with memory and copies reported. See [[projects/mm-v05/capture-and-storage/mm-v05-capture-and-storage#10. Worked fixtures|Capture & Storage Fixtures 1–8]] and [[projects/mm-v05/capture-and-storage/mm-v05-capture-and-storage#11. Implementation and evidence checklist|§11 verification/benchmark gates]].

### Before trusting capture or research results

- [ ] **Feed integrity.** Define per-feed recovery after a skipped delta, snapshot race, reconnect or writer overflow. Require continuity evidence or a fresh seed before resuming an incremental book. A timed hold alone cannot restore a missing delta (Monte §3.2). Test silent feeds, synthetic snapshots, holidays, halts, DST and auctions.
- [ ] **Causality.** Freeze ties among packets, exchange arrivals, fills, commands and timers, late data bounds and fallback clocks. Test timestamp regressions, crossed window boundaries, partial packets and the 3/9/12 ms case. Compare historical simulation with exact session reproduction separately. See [[projects/mm-v05/event-engine/mm-v05-event-engine#12. Worked fixtures|Event Engine Fixtures 1–28]] and [[projects/mm-v05/event-engine/mm-v05-event-engine#13. Implementation and evidence checklist|§13]].
- [ ] **Fill fidelity.** Validate matching and priority per product, venue and order type, including hidden liquidity assumptions and broker routing. Calibrate latency and L2 queue rules by feed version and capture location. Test trade/book double counting and prohibit same-bar lookahead.
- [ ] **Research reproducibility.** Pin dataset coverage, point-in-time universe, code/config/model hashes, calendar, refdata, fees, seeds, warmup and scoring window. Define missing/stale asset policy, portfolio decision cutoffs, labels, embargo and retained diagnostics. Compare Python and Rust outputs, single and batch cases, and bar and tick paths through a minimal OMS and ledger.

### Before order entry and live rollout

- [ ] **Ownership.** Verify account ownership, lock scope and failover. Race independent accounts against a common cap, including manual and pending orders. Test cross-account self-match controls, foreign orders and watchdog authority. Require additional coordination before enabling shared-account execution.
- [ ] **Crash recovery.** Define what must be durable before send, restart checkpoints, deduplication horizon, replacement lineage, unknown outcomes and safe retry evidence per venue. Inject failure before send, after acceptance before ack, after partial fill and during journal write. Reconcile orders, fills, balances and positions before enabling new risk.
- [ ] **Venue readiness.** Verify supported order/TIF combinations, margin, short eligibility, fees, precision, session restrictions, disconnect protection and fallback when unavailable. Test IBKR cross-client visibility and cancellation, Hyperliquid account/vault scope and Binance spot versus futures independently.
- [ ] **Operational proof.** Define behavior for full disk, failed journaling, delayed data, lost heartbeat, stalled Python callbacks and unavailable broker. Verify operator authentication, command deduplication, independent watchdog, alert delivery, recovery and rollback. Specify clock drift budgets, retention, cross-host writer identity, archive restore and binary/config compatibility. Run seeded fault tests, shadow and paper checks with explicit evidence of outstanding orders during outages. Live capital requires separate authorization.

## 11. Targeted source review

December 11, 2026. Paths below are relative to QuantPyLib `b380ac98` under `quantpylib/` and [Monte at 78067d0c](https://github.com/monad-xyz/monte/tree/78067d0c9104c7aea03e1241767ebe8bc58d6885) under `crates/` unless noted. Static inspection plus one isolated Python iterator probe. No venue calls, package integration tests or performance benchmarks. The findings refine §§3–5 without closing the MM acceptance checks.

### Replay and execution

1. **QuantPyLib route divergence.** `hft/replay.py:604–765,927–955` forks a reader, defaults to 1,000 records of exchange lookahead and zero for clients, and merges by delivery time, route (exchange first), source ID and source ordinal. Runtime callbacks use time and insertion ordinal (`399–408`), so the route key alone cannot settle ties with timers. `hft/replay_wrapper.py:394–396,463–465,742–779` separates submit, cancel, response and private delivery delays.
   - **Reproduced:** feed `[10,9,11]` to `NearlyOrderedToOrderedIterator` in `hft/replay_stream.py` using the identity key. Lookahead 0 emits `[10,11]` with one late drop. Lookahead 1,000 emits `[9,10,11]`. Even 1,000 loses the trailing zero after `1…1001`. The two views can permanently disagree. Preserve the raw event, report route-specific loss and invalidate affected intervals unless explicitly repaired. Bound memory for skew between readers separately from the sort buffer.
2. **Monte also separates matching from observation.** `runtime/src/strategy_simulation/lookahead.rs:80–108,354–390` advances venue packets through strategy time while public delivery proceeds separately. `simulator/src/venue_time.rs:38–119` restricts eligible instruments, floors regressing timestamps per instrument and tie-breaks by input order. Missing stamps can inherit the previous time. Preserve the original stamps and count adjustments. A clamped time is an approximation. `engine/src/event_loop.rs:220–265,313–327` confirms the replay/live clock distinction in §3.4.
3. **Queue attribution.** QuantPyLib defaults to BackCancelQueue. The earlier FrontCancelQueue double-decrement example concerns a selectable policy (`hft/replay_orderbook.py:51–82,186–193,281–307,404–408`). Monte `simulator/src/simulator/level_queue.rs:35–75,163–207,262–340` tracks joins behind and restores recent reductions before charging a lagging print. Test a disappearing level followed by the same trade, a canceled join behind us and a genuine unrelated cancellation. Databento MBO has no Monte queue model. See [Databento event boundaries](https://databento.com/docs/datasets/glbx-mdp3) and [CME allocation examples](https://www.cmegroup.com/notices/ser/2020/01/SER-8509R.pdf).

### Ownership and restart

4. **Partial sends matter.** Monte `execution/src/order.rs:8–25`, `execution/src/manager.rs:309–356` and `strategy/src/runner.rs:589–647` track linked replacements. If only the cancel leg went out, the parent remains pending cancel and the unsent child is reverted. Model each leg as proven unsent, unresolved or confirmed. A local batch rollback cannot undo a venue effect.
5. **Durability remains open.** QuantPyLib `hft/oms.py:881–900` conditionally updates local state before submission. `standards/portfolio.py:1279–1315` logs optionally. `hft/qet_compiler.py:247–301` can advance over sequence gaps. Monte `post_trade/src/async_sink.rs:72–100` counts dropped records. Its Hyperliquid reconnect uses surviving open-order state to bound fill lookup, then checks position (`venues/src/hyperliquid/live/recovery.rs:132–191`). No durable pre-send barrier was established in these paths. Specify which input prefix and intent IDs survive process and host loss. A flat net position cannot rule out two offsetting missed fills.
6. **Lock coverage varies.** Monte `runtime/src/hyperliquid.rs:82–86` claims signer and account. `runtime/src/binance.rs:95–124` can proceed with only an API key lock when the USD-M account UID is unavailable. MM should refuse an unverified account identity before enabling risk. Decide which wallets share collateral and who owns their combined budget. A host-local lock cannot arbitrate failover across hosts.

### Storage and research

7. **QBN2 and Python copies.** `hft/l0.py:387–465,514–515,1495–1513,2123–2126` supports reverse frame recovery, but compresses timestamp bounds with the payload. The inspected Python book decoder requests a copy. For MMB1 compare an outside block index with sequential scans. Measure decode, column assembly and zero-copy transfer of prepared arrays separately.
8. **Sweep isolation.** Monte merges identical keyed signals, rejects conflicting definitions and takes the widest requested depth. Each case runner sees shared snapshots (`runtime/src/strategy_simulation/run.rs:736–778`, `handler.rs:831–864`). Live enables own-order subtraction while simulation defaults to feeds excluding simulated orders (`runtime/src/lib.rs:384–387`, `strategy/src/runtime.rs:239`, `runtime/src/strategy_simulation/run.rs:583–602`). Test a shallow case alone and beside a deeper one. Vary case order and inventory. Verify no double subtraction or sibling influence.
9. **Model and portfolio parity.** Monte’s repo-root `src/monte/fitting/xgboost.py:115–166,293–338` slices iterations and applies DART weights. `signals/src/signals/tree_ensemble.rs:162–195` compares f32 inputs with strict less-than and accumulates leaves in f64. Test threshold equality, missing values and early stopping against Python. QuantPyLib `simulator/alpha.py:514–579` computes new positions but skips its fee call when capital return is zero, including initialization. Add a flat-price rebalance fixture where fills still incur fees. Monte’s `strategy/src/state.rs:162–184` marks quote P&L against a launch value. Neither path supplies the multi-currency settlement ledger in §3.6.
