# V2 Multi-Asset Foundation Principles

Status: draft

First-principles architectural invariants for Money Machine's next-generation trading infrastructure, captured December 10, 2026 after auditing [[projects/quantpylib-deep-dive|QuantPyLib]] and [[projects/monte-deep-dive|Monte]] alongside [[projects/open-source-infrastructure|Trading infrastructure review]].

**Context & Intent.**
- **Equities, futures, options, and crypto on equal footing.** Futures and equities are near-term priorities alongside (or ahead of) crypto; options are not Day-1 execution scope, but must fit cleanly later without a v3 rewrite.
- **References first, not mandatory cores.** External repositories (QuantPyLib, Monte, Yenwood, Tread.fi, 0xArchive, Chronicle Queue, LiquidityMapperFast) are studied primarily to learn how to engineer a strong system — MM may adopt selected patterns, formats, or components, or build clean-room modules where warranted.
- **Supersedes the crypto/QPL-core framing** in the earlier [[projects/backend-v2-architecture|Backend v2 Architecture Blueprint]] draft; now realized in [[projects/mm-v05/mm-v05-architecture|MM v05 Architecture Blueprint (Multi-Asset Rust Core)]].

---

## The Seven Irreversible Seams (Design Right on Day 1)

These abstractions are inexpensive to get right up front and extremely expensive to retrofit once strategies, archives, and live runners depend on them.

### 1. Opaque `InstrumentId` + Time-Versioned `InstrumentSpec` (Never Bare Ticker Strings)
- Every core subsystem (capture, replay, signals, OMS, risk, accounting) keys off an immutable canonical `InstrumentId` (e.g., `uint32`/`uint64` or canonical typed key) mapped via a time-versioned `InstrumentSpec` (Security Master), never raw ticker strings like `"BTC"` or `"AAPL"`.
- **Universal fields:** `asset_class` (`equity | future | option | perp | spot | fx`), `venue`, `quote_ccy`, `settlement_ccy`, `multiplier` (`1` equities/spot, `50` ES, `100` equity options), `tick_rule` (supports variable tick ladders, not just fixed decimals), `lot_size`, `min_notional`.
- **Optional fields (`None` until needed):** `expiry_ns`, `underlying_id`, `option_spec` (strike, right, exercise style).
- **Why Day 1:** Prevents symbol collisions across venues, spot vs. perp, futures contract rolls (`ESZ6` vs. `ESH7`), and option chains without touching core structs or binary file formats.

### 2. Separate `Price`, `Quantity` (Units/Contracts), and `Notional` (`Price × Qty × Multiplier`) — Fixed-Point on the Wire/Book
- Keep `price`, `quantity` (shares/contracts/coins), and `notional = price × qty × multiplier` explicitly distinct across sizing, PnL, and risk. Never assume `multiplier == 1`.
- Use **fixed-point `int64`** (e.g., `1e9` scale, as in QuantPyLib's `QBN2`) for prices and quantities on the wire, in archives, and inside order books: exact tick arithmetic, hashable price-level keys, and cross-platform determinism (avoiding OS `libm` / `f64` drift noted in Monte).

### 3. Extensible Event & Archive Schema (L1/L2/L3 + Trades + Market Status)
- Do not hardcode crypto-only market classes (`{spot, perp}`) or L2-only book schemas into the binary archive container.
- Use a self-describing, 8-byte-aligned, CRC-protected block format with per-block symbol dictionaries and independent compressed frames (studying QPL's `QBN2` + `.qbn.zst` and Monte's Avro + spool hygiene) supporting:
  - `BBO` (L1 / NBBO)
  - `MBP` (L2 aggregated depth)
  - `MBO` (L3 order-by-order — required for Databento equities and CME futures)
  - `Trade` (with trade-condition flags for auctions, odd-lots, off-exchange prints, and observed vs. inferred aggressor side)
  - **`MarketStatus` / `Discontinuity`** (halts/LULD, open/close auctions, session transitions, transport drops, sequence gaps)
- Stamp four timestamps (`ts_exch_ns`, `ts_disp_ns`, `ts_recv_ns`, `ts_kern_ns`) plus venue sequence metadata and a monotonic publisher/capture sequence so cross-feed order and gaps are explicit.

### 4. Session Calendars & Corporate-Action Separation as First-Class Context
- Never hardcode `24/7` or `365 days` into staleness checks, annualization, or scheduling.
- Expose `SessionState` (`OPEN | PRE | POST | AUCTION | HALTED | CLOSED`) via a pluggable `TradingCalendar`: crypto returns `ALWAYS_OPEN`, while equities and futures handle market close, overnight sessions, holidays, and CME maintenance breaks without false "stale feed -> cancel all" alarms.
- Keep **raw traded prices** in the archive, book, and execution simulator, and represent **splits, dividends, and futures rolls** as explicit adjustment/cashflow events so signals see clean continuous series while simulated fills execute at real historical prices and ticks.

### 5. Execution Behind `VenueCapabilities` + Strict OMS Finite-State Machine
- Model every execution venue (direct exchange WS, CME iLink, IBKR/Alpaca/broker APIs, FIX DMA) behind a normalized async transport plus an explicit **`VenueCapabilities` descriptor** (harvested from Monte §8.5): `client_order_ids`, `supports_modify`, `rejected_modify_keeps_parent`, `supports_post_only`, `supports_ioc_fok`, `supports_multi_leg`, `requires_locate`, `cancel_all_behavior`.
- Core `OrderManager` owns a strict finite-state machine (`PendingSubmit -> Working -> PendingCancel / PendingReplace -> Filled / Canceled / Rejected / Expired`), records outbound intent *before* wire send (Yenwood Step 4), enforces idempotent fill/position reconciliation, and emits binary execution traces (QPL `QET1` style) for live-vs-replay forensics.
- Reserve optional `legs` / `parent_id` fields on `OrderIntent` so multi-leg futures spreads and options combos fit later without rewriting the OMS.

### 6. Cashflow-Based Accounting + Pluggable `RiskModel` Interface
- Track positions as `(account_id, instrument_id, qty, avg_entry, realized_pnl, currency)` with multiplier-aware notional and multi-currency balances.
- Model PnL as `mark-to-market + realized + explicit typed cashflows` (maker/taker fees & rebates, regulatory/exchange/clearing fees, funding, stock borrow/locate, dividends, futures variation settlement).
- Place pre-trade and live-runtime risk controls behind a **`RiskModel` interface**:
  - **Day-1 essentials (Monte-inspired):** feed-validity gate (`seeded ∧ ¬stale ∧ ¬gapped ∧ ¬crossed`), own-order-excluding price collar, per-instrument & global exposure caps, drawdown reduce/shutdown latches, `deny_unknown_fields` strict config validation, dual-lock (`flock`) on signer + account ID, and 4-rule reject / asymmetric rate-limit backoff.
  - **Plugged in later without core changes:** Reg T, Portfolio Margin, SPAN, short-locate checks, and options Greeks limits (delta/gamma/vega).

### 7. Deterministic Event Core Serving *Both* Microstructure/Tick and Multi-Asset Bar/Portfolio Horizons
- A broad shop runs both microstructure/intraday strategies (futures/equities/crypto books) and slower cross-sectional/swing portfolios (hourly/daily equities & futures).
- Keep the decision core 100% deterministic (event-clock only, `observe -> desired -> reconcile` per Yenwood Step 11, zero wall-clock or OS `libm` nondeterminism) so identical strategy code runs across live, shadow-live, and replay.
- Make the **fill / queue simulator pluggable** behind the same strategy, accounting, and risk engine:
  - **MBO / L3 FIFO** for order-by-order equities and futures.
  - **Calibrated L2** incorporating Monte's `book_lead_ns` restoration, `JoinsBehind` requote filter, and power-law cancel split (`k = 2`) to eliminate phantom fills.
  - **Bar / VWAP / slippage models** for multi-day cross-sectional portfolio research.

---

## Safely Deferred (No v3 Rewrite Risk)

These subsystems do **not** need to be built early so long as the seven seams above stay clean:

- **Options analytics & lifecycle:** Implied vol surfaces, Greeks engines, exercise/assignment workflows, and exchange-native combo routing (slots already reserved on `InstrumentSpec`, `OrderIntent`, and `RiskModel`).
- **Distributed multi-host ops:** Core NATS clusters, Postgres segment catalogs, and dedicated compaction daemons — start with single-host append-only binary files behind clean queue/sink interfaces (Yenwood Step 9 / Chronicle Queue pattern) and scale transport only when multiple live strategies or UI consumers need shared fanout.
- **Premature language lock-in:** Decide intentionally where Python ends (research, config, fitting, orchestration) and Rust or C++20 begins (hot-path capture, order book, replay/simulation) after finishing the remaining reference reviews.
