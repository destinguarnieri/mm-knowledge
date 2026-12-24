# MM v05 Instrument Identity, Security Master and Reference Data — Gemini 4 Neon, round 1

**Independent investigation** · 2026-12-22 · Complete

## Scope and common inputs

**Objective.** Design Component 3 of MM v05: **Instrument Identity, Security Master, and Reference Data (`mm-refdata`)**, establishing the canonical identity taxonomy, bitemporal security master, immutable snapshot and intraday update architecture, `InstrumentSpec` economic/precision schema, deferred options seams, bitemporal account/ownership tables, trading/settlement calendars and `BarSpec`, corporate actions and futures roll semantics, and the Component 4 (`MMB1`) + post-Component-4 offline checkpoint interface.

**Independence disclosure.** Strict Round 1 independence observed. Zero exposure to Astra 6.3's Round 1 investigation or any summary of it; no files under `wiki/projects/mm-v05/instrument-identity/` were read or listed prior to writing this document.

**Accepted dependencies & governing project contracts (not reopened here):**
- [[projects/mm-v05/mm-v05-planning-sequence|MM v05 Planning Sequence]] — Component 3 primary references (Databento, IBKR, Monte), plus the post-Component-4 offline checkpoint (one crypto instrument + one listed future).
- [[projects/mm-v05/mm-v05-architecture|MM v05 Architecture Blueprint]] — §§3.1–3.6, 4.1–4.2, 6.2, 7, 10 (Rust deterministic core, zero bare primitives, `Price(i64)` at `1e9`, `MMB1` container, content-addressed `refdata/<snapshot_sha256>/`, `clippy.toml` determinism bans, Day-1 venues: Databento + Hyperliquid + Binance data; IBKR + Hyperliquid + Binance execution). Supersedes [[projects/v2-multi-asset-foundation-principles|V2 Multi-Asset Foundation Principles]] where they conflict.
- [[projects/mm-v05/margin_and_accounting/mm-v05-margin-and-accounting|MM v05 Margin and Multi-Asset Accounting (Accepted Rev 0.4)]] — §3.1 logical identities (`LegalEntityId`, `StrategyId`, `AccountId`, `AccountSegment`, `MarginGroupId`, `PortfolioId`, SMP), §4.1 fixed-point scales & wide `mul_div` rounding boundaries, §4.2 exhaustive `(PayoffConvention, VariationModel, PremiumConvention)` matrix, §4.3 `OptionSpec` / `OptionSettlement` / combo rule, §5.1 `Unit::{Asset, Contract}`, §5.3 functional currency per `LegalEntityId` & CME 3-event daily settlement, §5.5 bitemporal corrections (`effective_ts_ns`, `observed_ts_ns`), §7 Fixtures 7–10 & 18–19, §8 open corporate-action / futures-roll checklist.
- [[projects/mm-v05/event-engine/mm-v05-event-engine|MM v05 Deterministic Event Engine, Time and Replay (Accepted Rev 0.3)]] — §2.3 Component 3 contract, §4.1 clock domains, §5.3 equal-time tie order (rank 1 scheduled calendar transitions vs. rank 2 venue status vs. rank 5 unscheduled venue halts & bitemporal `ReferenceDataUpdate` at `known_at_ns`), §5.5 admission-time calendar check, §8.1 6-axis instrument eligibility, §8.2 half-open bars & auctions, §9.1–9.4 `MMJ1` and `EngineCheckpoint` refdata/calendar pinning.

**Primary sources inspected & verification limits:**
- **QuantPyLib (`b380ac98`, local checkout `/Users/destinguarnieri/Desktop/codebase/quantpylib`):** Direct source inspection of `wrappers/hyperliquid.py`, `wrappers/binance.py`, `wrappers/databento.py`, `hft/replay_wrapper.py`, `hft/l0.py`, `standards/markets.py`, `utilities/math.py`. Static inspection only; no live venue requests executed.
- **Monte (`78067d0c9104c7aea03e1241767ebe8bc58d6885`):** Secondary deep-dive audit ([[projects/monte-deep-dive|Monte Deep Dive]]) cross-checked against public GitHub documentation references for `instrument-metadata.json` and `CONTRACT_SIZED_VENUES`. Local Monte checkout is not present in workspace; conclusions relying on Monte internals are cited as secondary deep-dive findings and qualified accordingly.
- **Official vendor/regulator documentation (online retrieval, 2026-12-22):** Databento (Symbology, `Definition` / `InstrumentDefMsg`, `SymbolMappingMsg`, `Status`, `Statistics`, Reference/Corporate Actions/Security Master APIs, `EQUS.MINI` / `XNAS.ITCH` / `XNYS.PILLAR` / `GLBX.MDP3`), Interactive Brokers TWS API (`reqContractDetails`, `ContractDetails`, `conId`, `marketRuleIds`, `reqMarketRule`, `tradingHours`/`liquidHours`/`timeZoneId`, `realExpirationDate`, `minSize`/`sizeIncrement`, `secIdList`, shortable shares/borrow rate), CME Group (MDP 3.0 `SecurityID`, Variable Tick Table Tag 6350, Globex 17:00–16:00 CT trade-date rollover, holiday schedules, CME Money Calculations), OCC (adjusted option suffixes, special settlements, delayed cash-in-lieu), SEC Regulation NMS Rule 612 (2024 half-penny `$0.005` reform upheld Oct 2025), Hyperliquid GitBook (`meta`, `spotMeta`, HIP-3 `perpDexs`, `szDecimals`, 5-sig-fig + integer exception), Binance API (`exchangeInfo` filters `PRICE_FILTER`, `LOT_SIZE`, `MIN_NOTIONAL`, `NOTIONAL`, `contractStatus`, `deliveryDate`).
- **Verification limits:** No live HTTP/TCP/TWS calls were executed against Databento, IBKR, Hyperliquid, or Binance. Exact IBKR `conId` persistence across corporate actions, IBKR `secIdList` subscription entitlements, live CME VTT edge cases, and SEC Rule 612 effective tick-tier rollouts require live/vendor qualification before trading live capital.

---

## Findings

| ID | Observation | Evidence and method | Implication |
| --- | --- | --- | --- |
| **N-I01** | **Databento numeric `instrument_id` (`u32`) is per-dataset and can remap daily; equity `raw_symbol` conventions diverge across feeds.** `XNAS.ITCH` and `EQUS.MINI` use Nasdaq symbology (`BRK.B`), whereas `XNYS.PILLAR` uses CMS space symbology (`BRK B`). Publishers remap `instrument_id` across sessions; `SymbolMappingMsg` (`rtype=22`) maps `(publisher_id, instrument_id)` to `stype_out_symbol` over `[start_ts, end_ts)`. | Primary docs: Databento Symbology, `EQUS.MINI` / `XNAS.ITCH` / `XNYS.PILLAR` docs, DBN `SymbolMappingMsg` docs (online verification). Secondary confirmation: Monte Deep Dive §8.3. | `mm-refdata` cannot use Databento `instrument_id` or `raw_symbol` as MM's canonical `InstrumentId`. Publisher bindings must be bitemporally keyed by `(DataProvider, Dataset, PublisherId, vendor_key)` and normalized onto a single canonical `InstrumentId` so multi-feed equity signals (`XNAS.ITCH` + `XNYS.PILLAR` + `EQUS.MINI`) join cleanly with IBKR execution. |
| **N-I02** | **CME Globex raw futures symbols repeat every decade (`ESZ6` = Dec 2006, Dec 2016, Dec 2026) and `GLBX.MDP3` `raw_symbol` maps to different contracts across decades.** Official settlement prices and open interest arrive in Databento's `Statistics` schema, while `Definition` (`rtype=19`) supplies `expiration`, `activation`, `min_price_increment` (`1e-9`), `unit_of_measure_qty`, `display_factor`, and `security_update_action`. | Primary docs: Databento `GLBX.MDP3` symbology, `Definition` (`InstrumentDefMsg`), and `Statistics` docs (online verification). | Keying archives, dictionaries, or specs on bare `raw_symbol` (`"ESZ6"`) causes silent cross-decade collisions. Canonical futures identity must anchor on `(Venue, ProductRoot, full 4-digit maturity YYYY-MM, expiry)`, with bitemporal `(GLBX.MDP3, raw_symbol, valid_from..valid_to)` bindings resolving `"ESZ6"` unambiguously by `effective_ts`. |
| **N-I03** | **Databento Reference API exposes two distinct time axes (`ts_record` vs. `ts_effective` / `ex_date`), listing-vs-security separation (`listing_id` vs. `security_id`), and event restatements (`event_unique_id`, `event_action`).** Corporate actions are maintained at the listing level and linked via `security_id`, FIGI, ISIN, CUSIP (`us_code`), and CIK; records can be restated post-announcement. | Primary docs: Databento Reference Data / Corporate Actions / Security Master API docs (online verification). | Validates a strict bitemporal schema `(valid_from_ns, valid_to_ns, known_at_ns)` plus `SecurityId` vs. `InstrumentId` separation, and requires explicit tombstone/restatement handling keyed by `(ca_event_id, revision)` without rewriting as-observed history. |
| **N-I04** | **IBKR separates contract identity (`conId`), listing home (`primaryExchange`), and routing destination (`exchange = "SMART"` vs. direct venue), and uses exchange-indexed price ladders (`validExchanges` <-> `marketRuleIds` -> `reqMarketRule`).** `ContractDetails` separates `realExpirationDate` from `lastTradeDateOrContractMonth`, carries `underConId`, `minSize`, `sizeIncrement`, `secIdList` (CUSIP/ISIN/SEDOL, subscription-gated), and `tradingHours`/`liquidHours` in a named `timeZoneId` (e.g., `"US/Eastern"`). | Primary docs: IBKR TWS API `reqContractDetails`, `ContractDetails`, `reqMarketRule`, `Contract` docs (online verification). | `mm-refdata` must separate `ExecutionContract` (IBKR `conId` + `primaryExchange`) from `RoutingDestination` (`SMART`, `NASDAQ`, `NYSE`, `CME`). A single flat `minTick` is insufficient; tick validation must support price-tiered ladders mapped per execution venue/rule. |
| **N-I05** | **QuantPyLib's `step_size_to_precision` corrupts non-power-of-10 ticks/lots, and its `ReplayWrapper` fetches live metadata over HTTP during replay.** `math.step_size_to_precision("0.25")` returns `2`, which `precision_to_step_size(2)` turns into `0.01` (accepting invalid `ES` prices like `5000.01`). `ReplayWrapper.init_client()` calls `await self.live_client.contract_specifications()` over HTTP. `wrappers/binance.py` skips `status != "TRADING"` and drops `MARKET_LOT_SIZE` and price bounds. | Direct source inspection of QuantPyLib `b380ac98`: `utilities/math.py:4-10`, `wrappers/binance.py:435-489`, `hft/replay_wrapper.py:70-81`. | Never reduce tick/lot steps to integer decimal precision; store exact fixed-point `TickRule` and `OrderSizeSpec`. Ban live HTTP metadata calls in replay; load only content-addressed immutable snapshots. Retain delisted/settled contracts in historical snapshots. |
| **N-I06** | **QuantPyLib's Hyperliquid metadata exhibits four concrete defects that `mm-refdata` must prevent:** (1) hardcodes `SYMBOL_QUOTE_ASSET = "USDT"` for perps (main-dex settles in `USDC`; HIP-3 dexes vary); (2) omits Hyperliquid's **5-significant-figure + integer-exception** price rule (`6 - szDecimals` alone accepts invalid `100000.1`); (3) skips `isDelisted == True` (breaking replay of delisted assets) and filters out `isCanonical == True` spot pairs (e.g., `PURR/USDC`); (4) flattens main-dex, HIP-3 (`110000 + i*10000`), and spot (`10000 + idx`) into a name-keyed map. | Direct source inspection of QuantPyLib `b380ac98`: `wrappers/hyperliquid.py:954-1025`. Cross-checked against Hyperliquid GitBook docs (`meta`, `spotMeta`, `perpDexs`, tick/lot rules) and Monte Deep Dive §8.1. | `InstrumentSpec` must model Hyperliquid's exact `SigFigAndMaxDecimals` tick rule in integer arithmetic, scope Hyperliquid bindings by `(MarketKind::{MainPerp, BuilderPerp(dex), Spot}, wire_asset_index, wire_coin)`, track true per-dex collateral `AssetId`, and preserve delisted + canonical spot instruments bitemporally. |
| **N-I07** | **Monte's Avro archives store raw venue quantities and apply `instrument-metadata.json` (`CONTRACT_SIZED_VENUES`) at read time, while QPL's QBN2 block dictionary maps `local_id -> raw_symbol` string and restricts `MARKET_CODES` to `{unknown, spot, perp}`.** Neither provides a bitemporal security master, corporate actions, calendars, or multi-publisher equity identity unification. | Direct source inspection of QuantPyLib `b380ac98`: `hft/l0.py:65, 256, 261-266, 1406-1429`. Secondary inspection: Monte Deep Dive §§2.2, 8.3; QuantPyLib Deep Dive §§1, 3, 6. | `MMB1` block dictionaries must store canonical `InstrumentId(u64)` alongside explicit `resolution_state` (`Canonical \| ProvisionalUnmapped`), `archive_qty_scale`, `publisher_id`, and `raw_venue_symbol` — enabling lossless decode, safe hot-add capture, and deterministic `mm-rebuild-mmb` without raw-ticker collisions. |
| **N-I08** | **US equity tick rules and CME futures tick/session rules are both non-trivial and time-varying.** Under SEC Reg NMS Rule 612 (amended Sept 2024, upheld by D.C. Circuit Oct 2025), tick-constrained NMS stocks `>= $1.00` can transition between `$0.01` and `$0.005` ticks periodically while sub-`$1.00` quotes use `$0.0001`. CME options/spreads use Variable Tick Tables (MDP 3.0 Tag 6350, where `MinPriceIncrement` is null), CME Globex rolls `trade_date` at `17:00 CT` (NOT `15:00 CT` settlement publication, and shifts across holidays), and US bank/settlement holidays (e.g., Columbus Day, Veterans Day) keep equity trading open while pausing T+1 bank/DTCC settlement. | Primary docs: SEC Rule 612 release & D.C. Circuit ruling summaries; CME MDP 3.0 Tag 6350 VTT & Globex session/holiday docs; Accounting Rev 0.4 Fixture 8 (online verification). | `TickRule` must be bitemporally versioned and support `Fixed`, `PriceLadder`, and `SigFigAndMaxDecimals`. `mm-refdata` must separate `TradingCalendar` from `SettlementCalendar`, precompile UTC interval tables with explicit `(scheduled_phase, trade_date, clearing_cycle)` (avoiding runtime OS `tzdata` drift), and never infer `trade_date` from UTC calendar dates or settlement publication timestamps. |
| **N-I09** | **OCC adjusted options append numeric root suffixes (`XYZ1`, `XYZ2`), deliver physical baskets plus cash-in-lieu (CIL), and can settle CIL on a delayed schedule pending an OCC Information Memo.** Meanwhile, `10^9 = 2^9 * 5^9` makes every binary treasury/grain tick fraction down to `1/512` (`1_953_125 / 10^9`) exact in `Price(i64)` at `1e9` scale. | Primary docs: OCC Equity Special Settlements & Adjustment documentation (online verification); exact arithmetic check (`10^9 / 512 = 1_953_125`, remainder `0`). | `OptionSpec` (Accounting Rev 0.4 §4.3) fits `mm-refdata` cleanly by versioning `settlement: OptionSettlement` bitemporally with `is_adjusted`, `occ_root`, `occ_memo_id`, `delayed_cil_pending`, and preserving `reference_underlying_id`. Canonical `1e9` `Price(i64)` represents CME binary fractions (`1/32`, `1/64`, `1/128`, `1/256`) losslessly with zero floating-point drift. |
| **N-I10** | **Live recorders cannot safely mint authoritative `InstrumentId`s, and raw-archive rebuilds need a different `known_at` rule than strategy replay.** When an unknown symbol appears live (e.g., a newly listed crypto perp or renamed equity), a single feed lacks cross-vendor lineage (IPO vs. rename vs. cross-listing) and multi-colo recorders would mint divergent IDs. Conversely, during `mm-rebuild-mmb`, resolving `FB` (pre-rename) and `META` (post-rename) to the same `InstrumentId` requires the snapshot's latest corrected identity map for `effective_ts`, while strategy replay must still restrict spec/corporate-action visibility to `known_at_ns <= engine_ts`. | First-principles architectural analysis anchored in Event Engine Rev 0.3 §5.3 & §7.4, Accounting Rev 0.4 §5.5, and multi-colo topology (Architecture §6.1). | Separate **physical identity resolution** (authoritative central registry minting; `mm-rebuild-mmb` resolves physical `InstrumentId` using corrected snapshot identity bindings at `effective_ts`; live recorders emit `ProvisionalUnmapped` without dropping raw wire) from **point-in-time knowledge queries** inside `mm-engine` (strictly `known_at_ns <= engine_ts`). |

---

## Proposed decisions

### N-D01 — Five-Layer Identity Taxonomy & Fungible-Contract `InstrumentId`

**Requirement.** Unambiguously separate fungible currencies/tokens, economic issuer claims, ledger-fungible traded contracts, multi-publisher market-data feeds, broker execution contracts, and routing destinations — without fragmenting `mm-accounting`'s `CustodyPosition(InstrumentId)` or colliding across ticker reuse, multi-feed equities, or crypto venue categories.

**Alternatives compared:**
1. **Option A (Feed/venue-listing-level `InstrumentId`):** Mint a separate `InstrumentId` per `(security, data_feed)` (e.g., `AAPL@XNAS.ITCH`, `AAPL@XNYS.PILLAR`, `AAPL@IBKR_SMART`).
   - *Reject:* Breaks Accounting Rev 0.4 §5.1. Buying 100 `AAPL` via IBKR `SMART` (filled on ARCA) and selling 100 via `SMART` (filled on NASDAQ) must net to `0` shares in `CustodyPosition`, not `+100 AAPL@ARCX` and `-100 AAPL@XNAS`. Also forces downstream strategy/risk/ledger code to maintain ad-hoc equivalence maps.
2. **Option B (Issuer/underlying-level `InstrumentId`):** One `InstrumentId` for `BTC` across Hyperliquid perp, Binance perp, and Binance spot, or one `InstrumentId` for `SHOP` across NYSE (USD) and TSX (CAD).
   - *Reject:* Conflates economically non-fungible contracts with different payoff conventions, settlement currencies, margin rules, funding mechanics, and clearing depositories.
3. **Option C (Adopted — Five distinct identity types, with `InstrumentId` at the clearing-fungible contract level):**
   - **`AssetId(u64)`:** Fungible currency or token (`USD`, `EUR`, `USDC`, `USDT`, `USDH`, `BTC`, `ETH`, `BNB`). Maps directly to `Unit::Asset(AssetId)` in Accounting Rev 0.4 §5.1.
   - **`SecurityId(u64)`:** Canonical economic claim/issuer-level anchor (e.g., Apple Inc. Common Stock, linked bitemporally to composite/share-class FIGI, CUSIP, ISIN, CIK, Databento `security_id`). Links cross-listings (`SHOP` NYSE USD vs. TSX CAD), corporate-action lineages, and derivative underlyings.
   - **`InstrumentId(u64)`:** Canonical **clearing/settlement-fungible contract** — the sole contract key of `mm-accounting` (`Unit::Contract`), `mm-risk`, `mm-oms`, and `InstrumentSpec`:
     - US NMS equity (`AAPL` DTCC-cleared USD): **one** `InstrumentId` shared across `EQUS.MINI`, `XNAS.ITCH`, `XNYS.PILLAR`, `ARCX.PILLAR`, `BATS.PITCH`, `EDGX.PITCH`, and IBKR execution.
     - Cross-border dual listing (`SHOP` TSX CAD): distinct `InstrumentId` (different depository & settlement currency), sharing `SecurityId` with `SHOP` NYSE USD.
     - Listed future (`CME ES Dec 2026`): one `InstrumentId` per `(clearing_venue, root, maturity_yyyymm, expiry)`; Dec 2016 `ESZ6` and Dec 2026 `ESZ6` are distinct `InstrumentId`s.
     - Listed option (`OCC XYZ1 2026-06-19 50C`): one `InstrumentId` per distinct OCC contract series/deliverable.
     - Crypto perp/spot: one `InstrumentId` per `(venue, market_kind, contract_lineage)` — e.g., `Hyperliquid MainPerp BTC/USDC`, `Hyperliquid BuilderPerp(xyz) BTC/USDH`, `Hyperliquid Spot PURR/USDC`, `Binance Spot BTC/USDT`, `Binance UsdmPerp BTCUSDT`, `Binance UsdmDelivery BTCUSDT_261225` are all distinct `InstrumentId`s (optionally grouped by `underlying_asset_id: AssetId(BTC)` or `ProductGroupId` for research/risk aggregation).
   - **`PublisherBinding` (`(DataProvider, Dataset, PublisherId, vendor_key) -> (InstrumentId, FeedVenueId)`):** Maps each market-data stream's native identifier (Databento daily `u32` `instrument_id` + `raw_symbol`, Hyperliquid `coin`, Binance `(category, symbol)`) onto `(InstrumentId, FeedVenueId)`. Inside `mm-book`, per-exchange books are keyed by `(InstrumentId, FeedVenueId)` (or `BookKey(StreamId, InstrumentId)`), so `XNAS.ITCH` and `XNYS.PILLAR` maintain independent L3 books that both resolve to `InstrumentId(AAPL)`!
   - **`ExecutionBinding` & `RoutingDestination` (`(InstrumentId, ExecutionVenue) -> ExecutionContract + Vec<RoutingDestination>`):** Maps a canonical `InstrumentId` to broker/exchange execution descriptors:
     - IBKR: `con_id: i32`, `sec_type`, `symbol` (e.g., `"BRK B"`), `local_symbol`, `trading_class`, `currency`, `primary_exchange` (`"NYSE"`, `"NASDAQ"`), plus selectable `RoutingDestination`s (`SMART`, `NYSE`, `NASDAQ`, `ARCA`, `IEX`, `CME`).
     - Hyperliquid: `HlMarketKind::{MainPerp, BuilderPerp { dex_name, dex_index }, Spot { spot_index }}`, `wire_asset_index: u32` (`k`, `100000 + dex_index*10000 + k`, or `10000 + spot_index`), `wire_coin: String`.
     - Binance: `BinanceCategory::{Spot, UsdmPerp, UsdmDelivery}`, `wire_symbol: String`.

---

### N-D02 — Deterministic `InstrumentId(u64)` Minting & Stability Policy

**Requirement.** `InstrumentId(u64)` must be compact (`u64`), never collide across decades/venues/millions of options, remain invariant across ticker renames and vendor changes, and guarantee deterministic rebuilds across colos.

**Alternatives compared:**
1. **Option A (Bit-packed structured `u64`):** Encode venue + asset class + local ID in bitfields.
   - *Reject:* Brittle bit exhaustion (especially for options), bakes mutable attributes (e.g., primary listing exchange) into the immutable key.
2. **Option B (Stateless 64-bit hash of vendor symbol/birth key):** `hash64(venue, symbol, ...)`.
   - *Reject as sole authority:* Vendor anchors can change or be corrected (changing the hash for the same economic security), birthday-paradox collision probability becomes non-negligible at $10^7$–$10^8$ historical option series without a central collision table, and live recorders lack lineage to distinguish IPOs from ticker renames.
3. **Option C (Adopted — Authoritative Append-Only Registry-Minted Monotonic `u64` with Canonical Birth Keys & Alias Table):**
   - `InstrumentId(0)` is permanently reserved as `INVALID / UNRESOLVED` sentinel (rejected by `mm-engine`, `mm-oms`, `mm-accounting`).
   - Authoritative `InstrumentId`s (`1..`) are minted **exclusively** by the central `mm-refdata` registry builder (`identity_registry`), never by live recorders or venue adapters.
   - Each minted ID is permanently bound in an append-only ledger to a typed `CanonicalBirthKey` (e.g., `UsEquity { security_id, depository: DTCC, settle_ccy: USD }`, `Future { clearing_venue, root, maturity_yyyymm, expiry_date }`, `Option { clearing_venue, occ_root, expiry_date, strike, right, deliverable_version }`, `CryptoPerp { venue, dex_scope, base_symbol, quote_asset, listing_epoch_ns }`, `CryptoSpot { venue, base_asset, quote_asset, listing_epoch_ns }`) plus an audit trail of external anchors (FIGI, CUSIP, IBKR `conId`, Databento `security_id`).
   - **Stability rule:** Ticker renames (`FB -> META`), CUSIP/ISIN cosmetic updates, primary exchange migrations, and vendor switches **never** mint a new `InstrumentId`; they append new bitemporal rows to `PublisherBinding` / `ExecutionBinding` / `SecurityRecord` pointing to the existing `InstrumentId`.
   - **Dedup & merge rule:** If two provisional/unlinked records are later discovered to be the same contract before live capital touched both, an explicit `InstrumentAlias` redirect is recorded offline; once an `InstrumentId` has committed `MMJ1` ledger postings, it is immutable and any structural replacement (e.g., merger into new issuer) uses an explicit `CorporateActionEvent` transfer in `mm-accounting`.
   - **Test/fixture ergonomics:** Deterministic offline snapshot builds run against the versioned `identity_registry` file (committed in refdata repo / S3), guaranteeing identical `u64` IDs across macOS, Linux, and all colos.

---

### N-D03 — Bitemporal Query Semantics, Knowledge Provenance & Immutable Snapshot + Delta Architecture

**Requirement.** Satisfy Event Engine Rev 0.3 §2.3 & §5.3 (zero future metadata leakage in replay; intraday updates enter at `known_at_ns` rank 5) and Accounting Rev 0.4 §5.5 (as-observed history never rewritten; corrected replay uses updated truth for `effective_ts`).

**Alternatives compared:**
1. **Option A (Unitemporal `[valid_from, valid_to)` snapshots overwritten on correction):**
   - *Reject:* A vendor restatement silently alters historical replay decisions and destroys bit-for-bit reproduction of prior runs.
2. **Option B (Live database / Postgres queries from engine or replay):**
   - *Reject:* Violates Architecture §3.1 ("no live HTTP/DB fetches in replay") and breaks offline determinism and snapshot hashing.
3. **Option C (Adopted — Strict Bitemporal Assertion Tables + Content-Addressed Immutable Snapshot + Sequenced `ReferenceDataUpdate` Overlay):**
   - Every versioned row carries:
     ```rust
     pub struct BitemporalKey {
         pub valid_from_ns: EffectiveTsNs, // inclusive
         pub valid_to_ns: EffectiveTsNs,   // exclusive; i64::MAX for open-ended
         pub known_at_ns: KnownTsNs,       // when this assertion became knowable
         pub assertion_seq: u64,           // monotonic tie-breaker within snapshot/overlay
         pub provenance: KnowledgeProvenance, // LiveObserved | VendorTsRecord | BackfillEstimated | OperatorOverride
         pub state: AssertionState,        // Active | Tombstone
     }
     ```
   - **Exact query rule `resolve(key, effective_ts, as_of_known_ts)`:**
     1. Select rows matching `key` with `known_at_ns <= as_of_known_ts` and `valid_from_ns <= effective_ts < valid_to_ns`.
     2. Choose the single row maximizing `(known_at_ns, assertion_seq)`.
     3. Return `None` if no row matches or if the winning row has `state == Tombstone`.
     4. **Snapshot build invariant:** For every distinct `known_at_ns` present in a table, active intervals for the same key at that cutoff must not overlap; build fails loud on overlap without a strictly higher `(known_at_ns, assertion_seq)` superseding row.
   - **Dual query contexts:**
     - **Engine / strategy / live / historical simulation:** Queries strictly at `(effective_ts = engine_ts, as_of_known_ts = engine_ts)`. Future restatements are invisible until `engine_ts` reaches their `known_at_ns`, at which point historical simulation injects `EngineInput::ReferenceDataUpdate` at `known_at_ns` (Event Engine §5.3 rank 5).
     - **Accounting corrected replay (Rev 0.4 §5.5) & `MMB1` physical identity rebuild:** Queries at `(effective_ts = event.effective_ts_ns, as_of_known_ts = target_as_of_cutoff_ns)`.
   - **Content-addressed snapshot bundle (`/data/mm/{colo}/refdata/<snapshot_sha256>/`):**
     - `manifest.json` (canonical sorted JSON; `snapshot_sha256` = SHA-256 over canonical manifest including every table's SHA-256, `schema_version`, `coverage_start_ns`, `coverage_end_ns`, `source_digests`, and `backfill_estimated_warning_count`).
     - Tables stored in deterministic sorted binary format (e.g., canonical little-endian/rkyv-or-fixed-struct binary index for instant zero-copy Rust `mm-refdata` loading + deterministic Parquet mirror for Python research `mm_py` inspection, both hashed in `manifest.json`).
   - **Live intraday updates (`ReferenceDataUpdate`):**
     - Runtime `RefDataStore` layers a deterministic, checkpointable `overlay: BTreeMap<...>` on top of the immutable `base_snapshot`.
     - Every live intraday update enters `Engine::step()` as `EngineInput::ReferenceDataUpdate { effective_ts_ns, known_at_ns, provenance, payload_hash, delta }` and is written inline to `MMJ1` (and persisted in `EngineCheckpoint`).
     - **Economic-mutation safety latch:** Intraday mutations to `multiplier`, `payoff_convention`, `variation_model`, `premium_convention`, `settlement_ccy`, or `archive_qty_scale` on any instrument with non-zero position or working orders immediately emit `Alert::RefDataEconomicMutation` and halt new risk on that instrument pending reconciliation (never silently recomputing live PnL mid-flight).

---

### N-D04 — `InstrumentSpec`, Exact `TickRule`, `OrderSizeSpec`, Deferred Options & Account/Ownership Tables

**Requirement.** Honor Accounting Rev 0.4 §§3.1, 4.1–4.3 identically; support negative prices, variable tick ladders, Hyperliquid 5-sig-fig rules, CME VTT, Reg NMS Rule 612, Binance `LOT_SIZE`/`MARKET_LOT_SIZE`/`MIN_NOTIONAL`, OCC adjusted options, CME spreads, and bitemporal account/ownership tables.

**Alternatives compared (Precision & Tick Rules):**
1. **Option A (Decimal precision integers `price_precision: u8`, `qty_precision: u8`, as in QuantPyLib):**
   - *Reject:* Proven defective in `N-I05` and `N-I06` (breaks `0.25` CME ES, `0.005` SEC Rule 612, Hyperliquid 5-sig-fig, and variable price ladders).
2. **Option B (Per-instrument `price_scale` exponent instead of canonical `1e9` `Price(i64)`):**
   - *Reject for Phase 0:* Breaks Architecture §3.1, Accounting Rev 0.4 §4.1, and DBN/QBN2 `1e9` alignment, complicating cross-instrument book/signal/archive layouts. Instead, enforce `Price(i64)` at canonical `1e9` scale (which represents binary fractions down to `1/512` and decimal ticks down to `1e-9` losslessly) and fail loud (`Err(UnsupportedPricePrecision)`) if any instrument requires `< 1e-9` tick or exceeds `±9.22e9` whole units.
3. **Option C (Adopted — Canonical `1e9` `Price(i64)`, explicit `archive_qty_scale` -> `i128` accounting widening, exact `TickRule` enum, and exhaustive economic validation):**

```rust
pub struct InstrumentSpec {
    pub instrument_id: InstrumentId,
    pub security_id: Option<SecurityId>,
    pub asset_class: AssetClass,                     // Equity | Future | Option | Perp | Spot | Fx
    pub primary_venue: Venue,
    pub quote_ccy: AssetId,
    pub settlement_ccy: AssetId,
    pub base_asset: Option<AssetId>,                 // Some for Spot / FX; optional underlying ref for crypto perps
    pub payoff_convention: PayoffConvention,         // Accounting Rev 0.4 §4.2
    pub variation_model: VariationModel,             // Accounting Rev 0.4 §4.2
    pub premium_convention: PremiumConvention,       // Accounting Rev 0.4 §4.2
    pub multiplier: Rational128,                     // Exact num/den (den > 0, gcd == 1)
    pub archive_qty_scale: i8,                       // 0..=9; lossless power-of-10 for compact MMB1 Qty(i64)
    pub accounting_qty_scale: i8,                    // Scale for widened accounting Qty(i128)
    pub monetary_rounding: MonetaryRoundingRule,     // (RoundingMode, quantum in 1e12 Money units)
    pub allows_negative_price: bool,                 // true for eligible futures/spreads; false for equities/spot
    pub tick_rule: TickRule,                         // Fixed | PriceLadder | SigFigAndMaxDecimals
    pub size_spec: OrderSizeSpec,                    // lot_step, min/max_qty, market_lot_step, min_notional, reduce_only_exempt
    pub trading_calendar_id: CalendarId,
    pub settlement_calendar_id: CalendarId,
    pub settlement_lag_days: u8,                     // 0 (crypto/futures variation), 1 (US equities/options T+1), 2 (FX T+2)
    pub listing_status: ListingStatus,               // Pending | Active | Halted | Delisted | Expired
    pub expiry_ns: Option<EffectiveTsNs>,            // Last trading / expiration instant
    pub real_expiration_date: Option<NaiveDate>,     // Distinct for AM-settled options (IBKR realExpirationDate)
    pub futures_spec: Option<FuturesSpec>,           // root, settlement_type (Cash|Physical), first_notice_date, delivery_restriction_cutoff_ns
    pub option_spec: Option<OptionSpec>,             // Exact Accounting Rev 0.4 §4.3 shape + occ_root, occ_memo_id, delayed_cil_pending
    pub combo_spec: Option<ComboSpec>,               // Exchange-listed spreads (e.g. CME MLEG); accounting still books physical legs
}

pub enum TickRule {
    Fixed { tick_size: Price, origin: Price },
    PriceLadder { tiers: Vec<TickTier> },            // Sorted non-overlapping [min_price, next_min_price), verified at build
    SigFigAndMaxDecimals {
        max_sig_figs: u8,                            // 5 on Hyperliquid
        max_decimals: u8,                            // 6 - sz_decimals (perp) or 8 - sz_decimals (spot)
        allow_all_integers: bool,                    // true on Hyperliquid
    },
}
```

**Load-time invariants (enforced at snapshot build and `RefDataStore::load`):**
1. Exhaustively validate `(payoff_convention, variation_model, premium_convention)` against Accounting Rev 0.4 §4.2 (reject invalid tuples with `InvalidInstrumentEconomics` and unimplemented deferred tuples with `UnsupportedInstrumentEconomics`).
2. Validate `TickRule`: positive tick sizes, strictly increasing `PriceLadder` tier boundaries aligned across adjacent tiers, zero float arithmetic in `is_valid_price(p)` and directional `round_price(p, Floor | Ceiling)`.
3. Validate `archive_qty_scale`: `lot_step` and `min_qty` must be exact integer multiples of `10^-archive_qty_scale`, and maximum plausible order/book level quantity must fit safely in `i64` without overflow.
4. For `OptionSpec`: enforce `asset_class == Option`, `payoff_convention == Option`, `expiry_ns.is_some()`, non-empty `DeliverableSpec::Basket` when `Physical`, and valid `reference_underlying_id`.
5. For `ComboSpec`: enforce `>= 2` legs, all leg `InstrumentId`s exist in the snapshot, and document that OMS/book may quote the combo while `mm-accounting` **always** posts individual leg fills (Rev 0.4 §4.3).

**Bitemporal Account & Ownership Tables (Accounting Rev 0.4 §§3.1–3.3):**
Every table below is versioned with `BitemporalKey` inside the same `refdata` snapshot:
- `ExternalAccountBindings`: `(Venue, Environment, external_account_key) -> AccountId`.
- `LegalEntities`: `LegalEntityId -> { functional_ccy: AssetId, jurisdiction }` (single `functional_ccy` per entity per Rev 0.4 §5.3).
- `Accounts`: `AccountId -> { legal_entity_id, venue, environment, segments: Vec<AccountSegment>, owner: AccountOwner::{Dedicated(StrategyId) | Shared}, status }`.
- `MarginGroupMemberships`: `(MarginGroupId, MarginGroupPurpose::{InitialMargin | MaintenanceMargin | Liquidation}, AccountId, AccountSegment) -> { source, rule_version }`.
- `PortfolioMemberships`: `(PortfolioId, Member::{Strategy(StrategyId) | Account(AccountId)})` — tagged `analytical_only: true` (never grants collateral offset).
- `SelfMatchPreventionBindings`: `(LegalEntityId, Venue, Option<ProductRootId>) -> { smp_id, smp_mode }` (supports CME Globex SMP across separate `AccountId`s under one `LegalEntityId`).

---

### N-D05 — Precompiled UTC Trading/Settlement Calendars, `BarSpec` & Unscheduled `MarketStatus`

**Requirement.** Match Event Engine Rev 0.3 §5.3 (rank 1/2 scheduled transitions vs. rank 5 unscheduled halts), §8.1 (6 eligibility axes), §8.2 (half-open bars & auctions), and Accounting Fixture 8 (CME `trade_date` rollover & post-15:00 CT fills) with zero runtime `tzdata` nondeterminism.

**Alternatives compared:**
1. **Option A (Runtime IANA `tzdata` + algorithmic recurrence rules in Rust):**
   - *Reject:* Host OS `tzdata` differs across Linux/macOS versions; historical rule changes (CME 2021 halt removal, Juneteenth 2022) and ad-hoc closures (National Days of Mourning, weather halts) require exception tables anyway; DST fall-back hours are notoriously error-prone when mapping local time to UTC.
2. **Option B (Adopted — Bitemporal Precompiled UTC `SessionInterval` Tables + Separate `SettlementCalendar` + Runtime `MarketStatus` Composition):**
   - The offline snapshot builder compiles IANA rules + exchange holiday/early-close/ad-hoc schedules over `[coverage_start_ns, coverage_end_ns]` into sorted, non-overlapping UTC nanosecond intervals per `CalendarId`:
     ```rust
     pub struct SessionInterval {
         pub start_utc_ns: EffectiveTsNs,          // inclusive
         pub end_utc_ns: EffectiveTsNs,            // exclusive
         pub scheduled_phase: ScheduledPhase,      // Closed | PreOpen | OpenAuction | ContinuousRth | CloseAuction | ContinuousEth | AlwaysOpen
         pub trade_date: NaiveDate,                // Authoritative clearing trade date!
         pub clearing_cycle: ClearingCycleId,      // Links directly to Accounting Rev 0.4 §5.3
         pub is_early_close: bool,
     }
     ```
   - **Ad-hoc holiday announcements are bitemporal:** A sudden closure announced on `T_announce` for date `D` carries `known_at_ns = T_announce`, so replays before `T_announce` see the original schedule while replays after `T_announce` see the closure.
   - **`TradingCalendar` vs. `SettlementCalendar`:** Separated explicitly so US equity bank holidays (e.g., Columbus Day / Veterans Day) leave `TradingCalendar` in `ContinuousRth` while `SettlementCalendar` advances `T+1` `settle_date` past the bank holiday.
   - **Composition with unscheduled `MarketStatus`:**
     - `mm-refdata` supplies scheduled transitions as deterministic `CalendarTransition` timers (scheduled into Event Engine §5.3 rank 1 for the engine and rank 2 for the venue).
     - Live/historical venue status records (Databento `StatusMsg`, IBKR halt notices, Binance `contractStatus = TRADING_HALT`) enter as unscheduled `MarketStatus` events (venue rank 2 hard status subrank; engine rank 5 upon observation, or rank 4 if carried by a definitive private reject per Event Engine Fixture 8).
     - Effective `SessionState` combines both: `Closed` (scheduled) always dominates; `Halted` (unscheduled) overrides `Open`/`Pre`/`Post`/`Auction`; `is_short_sell_restricted` (SSR) is tracked as an explicit orthogonal flag for `mm-risk`.
   - **Session-aware `BarSpec`:**
     - Half-open `[start_ns, end_ns)` windows anchored to `SessionInterval` boundaries for `SessionRth` / `SessionEth` / `TradeDateDaily` (automatically terminating cleanly at `13:00 ET` on early closes and never synthesizing bars during `Closed` maintenance), or epoch-aligned UTC grids for `UtcFixed` (crypto).
     - Carries explicit `AuctionInclusionPolicy::{ExcludeAuctions | SeparateAuctionRecord | IncludeInSessionBar}` and `TradeConditionMask` (aligning with Event Engine §8.2 & Fixture 17).

---

### N-D06 — Bitemporal Corporate Actions, Futures Rolls, Short-Borrow & Raw-vs-Adjusted Separation

**Requirement.** Keep archives, books, OMS, simulator, and ledger 100% raw; represent splits, dividends, symbol/ID changes, spinoffs, OCC adjustments, short-borrow metadata, and futures rolls deterministically without lookahead; close Accounting Rev 0.4 §8 open seams.

**Alternatives compared (Price Adjustment & Continuous Futures):**
1. **Option A (Store pre-adjusted historical prices / back-adjusted continuous bars in `MMB1`):**
   - *Reject:* Violates Architecture §3.3 and breaks exact tick/fill simulation, notional sizing, and Reg NMS `$1.00` rules; leaks future splits and future roll gaps backward in time.
2. **Option B (Adopted — Raw Canonical Storage + Explicit Bitemporal `CorporateActionEvent`s + PIT Read-Time `AdjustmentProjection` & Non-Leaky `ContinuousSeriesSpec`):**
   - **Corporate actions:** Bitemporal `(ca_event_id, revision)` table covering `Split` (forward/reverse + cash-in-lieu), `CashDividend` (`ex_date`, `record_date`, `pay_date`, gross amount, currency, default withholding bps), `SymbolChange`, `IdentifierChange`, `Spinoff` (parent/child ratio + FMV basis allocation rule), `MergerAcquisition`, and `OptionAdjustment` (OCC memo ID, new `OptionSettlement`, `delayed_cil_pending`).
   - **Causal PIT adjustment projection (research/signal layer):** When a signal requests split/dividend-adjusted history at decision time `as_of_ts`, factors are composed **strictly from events with `known_at_ns <= as_of_ts` and `ex_date <= trade_date(as_of_ts)`**, anchored so `factor(as_of_ts) == 1.0` (past prices scale smoothly to today's raw scale; zero leakage of future splits into today's tick or price-level features).
   - **Short-locate / borrow reference table:** Bitemporal `ShortBorrowInfo` (`availability`, `indicative_fee_rate_bps_annual`, `shortable_shares`, `day_count_basis = 360`, `ssr_active`) — feeds pre-trade risk gates and historical short-cost simulation while observed broker charges post separately as `Attribution::AccountLevel(BorrowFee)` in `mm-accounting`.
   - **Futures rolls & physical-delivery safety gate:**
     - `FuturesSpec` carries `settlement_type: CashSettled | PhysicalDelivery`, `first_notice_date`, `last_trade_date`, and `delivery_restriction_cutoff_ns` (house/broker cutoff strictly before FND, e.g., `FND - 3 business days`). At `engine_ts >= delivery_restriction_cutoff_ns`, `mm-risk` automatically blocks new risk-increasing orders on physically delivered contracts and flags `RollOrCloseRequired` (closing Accounting Rev 0.4 §8).
     - `ContinuousSeriesSpec` defines deterministic, **strictly causal** roll schedules (`CalendarDaysBeforeExpiry`, `CalendarDaysBeforeFnd`, or `PriorDayVolumeCross` / `PriorDayOpenInterestCross` using strictly completed `trade_date - 1` Databento `Statistics` known before open of `trade_date`, never same-day volume!). Strategies trade raw `InstrumentId`s via explicit close + open legs (or native spread combos booked as individual legs in `mm-accounting`).

---

### N-D07 — Component 4 (`MMB1`) Dictionary Seam, Recorder Hot-Add & Post-Component-4 Checkpoint

**Requirement.** Enable self-describing `MMB1` blocks, crash-safe/lossless hot-add capture, byte-identical `mm-rebuild-mmb` from `.raw.zst`/`.dbn.zst`, and exact point-in-time resolution for the post-Component-4 offline checkpoint.

**Alternatives compared (Hot-Add Unknown Symbols in Live Capture):**
1. **Option A (Drop unknown-symbol packets or crash `mm-capture` on unknown symbol):**
   - *Reject:* A surprise new listing on Hyperliquid/Binance or intraday option creation on Databento would either lose data or induce a crash loop on unrelated active symbols.
2. **Option B (Allow `mm-capture` to mint permanent `InstrumentId`s locally):**
   - *Reject:* Proven unsafe in `N-I10` (divergent IDs across colos; no cross-vendor lineage for renames vs. IPOs).
3. **Option C (Adopted — `Canonical | ProvisionalUnmapped` Block Dictionary Entries + Central Minting + Deterministic `mm-rebuild-mmb`):**
   - `MMB1` file header pins `refdata_snapshot_sha256: [u8; 32]`, `colo_id`, and `stream_provenance`.
   - Each sealed `MMB1` block carries a dictionary of `(local_id: u32, instrument_id: InstrumentId, resolution_state: u8, archive_qty_scale: i8, publisher_id: u16, raw_venue_symbol: String)`.
   - Known symbols write `resolution_state = Canonical (0)` and their authoritative `InstrumentId(u64)`.
   - Unknown intraday hot-added symbols write raw bytes unconditionally to `.raw.zst`/`.dbn.zst` AND write `MMB1` records under a block-local `local_id` with `resolution_state = ProvisionalUnmapped (1)` and `instrument_id = InstrumentId(0)` (preserving `raw_venue_symbol` and `publisher_id`), while raising a non-fatal alert for the refdata pipeline.
   - `mm-engine` refuses to admit trading/book state for any `ProvisionalUnmapped` entry until an authoritative `InstrumentId` + `InstrumentSpec` is loaded (via signed `ReferenceDataUpdate` or snapshot rebuild).
   - **`mm-rebuild-mmb` contract:** Given `(raw_files, refdata_snapshot_sha256, normalizer_version)`, resolves every raw record's physical identity using the snapshot's corrected `PublisherBinding` for `effective_ts = record_ts` (`as_of_known_ts = snapshot_cutoff`), verifies lossless `archive_qty_scale`, and outputs **byte-identical canonical `MMB1`** blocks (including promoting previously `ProvisionalUnmapped` symbols once catalogued).
   - **Post-Component-4 offline checkpoint fixture:** Pins one immutable test snapshot containing:
     1. **Crypto instrument:** Hyperliquid `BTC-USDC-PERP` (`LinearDerivative`, `ContinuousMarkToEntry`, `AlwaysOpen`, `SigFigAndMaxDecimals(5, 1)`, `archive_qty_scale = 5`, `multiplier = 1/1`, `AccountId(1)`).
     2. **Listed future:** CME `ESZ6` Dec 2026 (`LinearDerivative`, `DailySettlementReset`, CME Globex `17:00–16:00 CT` calendar with `15:00 CT` settlement publication, `TickRule::Fixed(0.25)`, `archive_qty_scale = 0`, `multiplier = 50/1`, `AccountId(2)`).
     Both belong to `LegalEntityId(1)` (`functional_ccy = USD`), validating end-to-end `mm-refdata` -> `MMB1` write/read -> `mm-engine` replay + timer + scripted fill -> `mm-accounting` postings -> checkpoint restore identity.

---

## Decisive examples

### N-X01 — Multi-Publisher US Equity Unification & Ticker Rename (`BRK.B` / `BRK B` and `FB -> META`)

- **Starting state & units:**
  - `LegalEntityId(1)` (`functional_ccy = USD`), `AccountId(10)` (IBKR STL, Securities segment).
  - Canonical `InstrumentId(5001)` (`SecurityId(9001)`, CUSIP `084670702`, composite FIGI `BBG000DWG505`, `CashSecurity`, `USD`, `multiplier = 1/1`, DTCC-cleared).
  - Publisher bindings active on `2026-12-22`:
    - `(Databento, EQUS.MINI, pub=100, raw="BRK.B", vendor_id=1421) -> (InstrumentId(5001), FeedVenue::EqusMini)`
    - `(Databento, XNAS.ITCH, pub=2, raw="BRK.B", vendor_id=8812) -> (InstrumentId(5001), FeedVenue::Xnas)`
    - `(Databento, XNYS.PILLAR, pub=1, raw="BRK B", vendor_id=3109) -> (InstrumentId(5001), FeedVenue::Xnys)`
  - Execution binding: `(InstrumentId(5001), IBKR) -> { conId: 756733 [illustrative], symbol: "BRK B", primaryExchange: "NYSE", routes: [SMART, NYSE, NASDAQ, ARCA] }`.
  - Rename variant: `InstrumentId(5002)` (`SecurityId(9002)`, `FB` through `2022-06-08T23:59:59Z`, renamed to `META` effective `2022-06-09T00:00:00Z`, `known_at = 2022-05-27T12:00:00Z`).
- **Ordered inputs:**
  1. `09:30:01 ET`: `XNYS.PILLAR` MBO quote for `vendor_id=3109` (`"BRK B"`) bid `450.00` / ask `450.05`.
  2. `09:30:01.001 ET`: `XNAS.ITCH` MBO quote for `vendor_id=8812` (`"BRK.B"`) bid `450.01` / ask `450.04`.
  3. `09:30:02 ET`: Strategy buys `100` shares of `InstrumentId(5001)` via IBKR `SMART`; broker fills on `ARCA` @ `450.04`.
  4. `09:35:00 ET`: Strategy sells `100` shares of `InstrumentId(5001)` via IBKR `SMART`; broker fills on `NASDAQ` @ `450.14`.
  5. Rename check: On `2022-06-08`, account holds `+50 InstrumentId(5002)` (bought under `"FB"` @ `195.00`); on `2022-06-09`, sells `50` under `"META"` @ `190.00`.
- **Expected behavior:**
  - `mm-book` maintains two distinct exchange books `(5001, Xnys)` and `(5001, Xnas)` without collision; cross-feed signal joins directly on `InstrumentId(5001)`.
  - Both fills post to `CustodyPosition(InstrumentId(5001))`: net `qty = 0`, `RealizedTradingPnL = -$10.00` (`+$10.00` gain before fees).
  - Rename check: `"FB"` on Jun 8 and `"META"` on Jun 9 resolve to the same `InstrumentId(5002)`; selling `50` closes the position cleanly (`qty = 0`, realized `-$250.00`) without fabricating a short `-50 META` against `+50 FB`.
- **Failure case (alternative design):** Feed-level `InstrumentId` leaves `+100 BRK_B@ARCA` and `-100 BRK_B@XNAS`; ticker-keyed `InstrumentId` fails to match `"BRK B"` with `"BRK.B"` and leaves `+50 FB` + `-50 META` unnetted on rename.
- **Testable invariant:** `forall f1, f2 in {XNYS, XNAS, EQUS, IBKR_SMART}: resolve_instrument(f1, t) == resolve_instrument(f2, t) == InstrumentId(5001)` while `book_key(XNYS) != book_key(XNAS)`; across ticker rename, `InstrumentId` and `remaining_basis` are unchanged.

### N-X02 — Decade-Repeating CME Futures Code (`ESZ6` 2016 vs. 2026)

- **Starting state & units:**
  - `InstrumentId(10042)` = `(CME, FUT, ES, 2016-12, expiry=2016-12-16T14:30:00Z)`.
  - `InstrumentId(20089)` = `(CME, FUT, ES, 2026-12, expiry=2026-12-18T14:30:00Z)`.
  - Bitemporal `GLBX.MDP3` bindings:
    - `raw_symbol="ESZ6"`, `valid = [2015-09-18, 2016-12-16T14:30:00Z) -> InstrumentId(10042)`
    - `raw_symbol="ESZ6"`, `valid = [2025-09-19, 2026-12-18T14:30:00Z) -> InstrumentId(20089)`
- **Ordered inputs:**
  1. `mm-rebuild-mmb` processes a `2016-11-15` `GLBX.MDP3` `.dbn.zst` file containing `raw_symbol="ESZ6"` (price `2175.00`).
  2. `mm-rebuild-mmb` processes a `2026-11-15` `GLBX.MDP3` `.dbn.zst` file containing `raw_symbol="ESZ6"` (price `6125.00`).
  3. A lookup attempts to resolve `(GLBX.MDP3, raw_symbol="ESZ6")` without an `effective_ts`.
- **Expected behavior:**
  - `2016-11-15` `MMB1` dictionary writes `InstrumentId(10042)`; `2026-11-15` `MMB1` dictionary writes `InstrumentId(20089)`.
  - Untimed symbol lookup is unrepresentable in the Rust API (`effective_ts` and `as_of_known_ts` are mandatory parameters).
- **Failure case (QPL QBN2 `local_id -> raw_symbol` string):** Both files decode to string `"ESZ6"`; multi-year queries merge 2016 and 2026 ticks under one series with a `$3,950` phantom jump.
- **Testable invariant:** `resolve_publisher(GLBX.MDP3, "ESZ6", 2016-11-15) != resolve_publisher(GLBX.MDP3, "ESZ6", 2026-11-15)`, and no `MMB1` block ever carries two distinct contracts under the same `InstrumentId`.

### N-X03 — Bitemporal Corporate-Action Restatement Without Replay Lookahead

- **Starting state & units:** Account holds `+1,000` shares of `InstrumentId(5010)` (`USD`).
- **Ordered assertions & timeline:**
  1. `T1` (`2026-03-01T12:00Z`): Vendor announces cash dividend `CA-77 rev=0`: `$1.00/share`, `ex_date = T3 (2026-03-10)`, `pay_date = T5 (2026-03-20)`, `known_at = T1`.
  2. `T2` (`2026-03-09T15:55Z`, before ex-date): Strategy queries expected dividend yield at `(effective = T3, as_of_known = T2)` to decide whether to hold through `ex_date`.
  3. `T3` (`2026-03-10T09:30Z`): `ex_date` open; `mm-accounting` posts `Dr DividendReceivable +$1,000 / Cr DividendIncome -$1,000` (ignoring withholding for clarity).
  4. `T4` (`2026-03-12T14:00Z`): Vendor issues restatement `CA-77 rev=1`: `$1.25/share`, `ex_date = T3`, `pay_date = T5`, `known_at = T4`.
- **Expected behavior:**
  - **As-observed historical simulation** running across `T1..T5`:
    - At `T2`, `resolve(CA-77, T3, as_of=T2)` returns `$1.00/share` (even though `rev=1` exists in the snapshot!). Decision at `T2` is identical whether the snapshot was built on `2026-03-09` or `2026-03-25`.
    - At `T4`, simulator injects `EngineInput::ReferenceDataUpdate(CA-77 rev=1)` at rank 5 (`known_at = T4`); accounting posts the `+$250` adjustment at `T4` (without rewinding `T2` strategy state, matching Event Engine §9.5).
  - **As-corrected economic query** at `(effective = T3, as_of_known = T4)` returns `$1.25/share`.
- **Failure case (unitemporal overwrite):** Overwriting `CA-77` in place causes the `T2` backtest to observe `$1.25` three days before the restatement existed — silently leaking future information and breaking prefix consistency.
- **Testable invariant:** `Sim(snapshot_built_at_T3, end=T3) == Prefix(Sim(snapshot_built_at_T5, end=T5), T3)` bit-for-bit on all decisions and postings through `T3`.

### N-X04 — Exact Integer `TickRule` Validation Across Hyperliquid, CME, and US Equities

- **Starting state & units:** Prices in `Price(i64)` at `1e9` scale (`raw = price * 10^9`):
  - **HL `BTC-USDC-PERP`:** `SigFigAndMaxDecimals { max_sig_figs: 5, max_decimals: 1 /* 6 - szDecimals(5) */, allow_all_integers: true }`.
  - **CME `ESZ6`:** `Fixed { tick_size: 250_000_000 /* 0.25 */, origin: 0 }`.
  - **CME `CL` (WTI Crude):** `Fixed { tick_size: 10_000_000 /* 0.01 */, origin: 0 }`, `allows_negative_price = true`.
  - **US Equity `TICKX` (SEC Rule 612 half-penny designated):** `PriceLadder([tier(0.0000, 0.0001), tier(1.0000, 0.0050)])`, `allows_negative_price = false`.
- **Ordered test inputs & expected outputs:**

| Instrument | Input price | Exact raw (`1e9`) | Expected `is_valid` | `round_down` (Bid) | `round_up` (Ask) | Why naive model fails |
| --- | ---: | ---: | --- | ---: | ---: | --- |
| HL `BTC-PERP` | `100000.1` | `100_000_100_000_000` | `false` (7 sig figs > 5) | `100000.0` | `100001.0` | QPL `6 - szDecimals = 1` accepts `100000.1` -> HL rejects live order |
| HL `BTC-PERP` | `100001.0` | `100_001_000_000_000` | `true` (integer exception) | `100001.0` | `100001.0` | Naive 5-sig-fig check without integer exception rejects `100001` |
| HL `BTC-PERP` | `9999.9` | `9_999_900_000_000` | `true` (5 sig figs, 1 dec) | `9999.9` | `9999.9` | Valid boundary below `10,000` |
| CME `ESZ6` | `5000.01` | `5_000_010_000_000` | `false` | `5000.00` | `5000.25` | QPL `step_size_to_precision(0.25) = 2` -> `0.01` accepts `5000.01` |
| CME `CL` | `-37.63` | `-37_630_000_000` | `true` | `-37.63` | `-37.63` | `price > 0` check rejects valid negative WTI price |
| US `TICKX` | `0.9999` | `999_900_000` | `true` (sub-`$1` tier) | `0.9999` | `0.9999` | Flat `$0.01` / `$0.005` rejects sub-penny quotes |
| US `TICKX` | `1.0050` | `1_005_000_000` | `true` (Rule 612 `$0.005`) | `1.0050` | `1.0050` | Hardcoded `$0.01` rejects valid Rule 612 half-penny quote |
| US `TICKX` | `1.0025` | `1_002_500_000` | `false` | `1.0000` | `1.0050` | Tier transition must align across `$1.00` boundary |

- **Testable invariant:** For every `TickRule` and price `p` in domain: `is_valid(round_down(p)) && is_valid(round_up(p)) && round_down(p) <= p <= round_up(p)`, and `is_valid(p) => round_down(p) == p == round_up(p)`, computed with zero floating-point operations.

### N-X05 — CME Globex Trade-Date Rollover, Holiday Shift & Unscheduled Halt Knowledge Constraint

- **Starting state & units:** CME `ESZ6` (`multiplier = 50/1`, `DailySettlementReset`), precompiled UTC calendar for America/Chicago (CST, UTC-6 in Dec 2026) with Tuesday `2026-12-08` normal session and Monday `2026-05-25` Memorial Day holiday schedule.
- **Ordered inputs:**
  1. `Tue 14:30:00 CT`: Buy `1 ESZ6 @ 100.00`.
  2. `Tue 14:40:00.000 CT` (venue time): Unscheduled CME velocity-logic pause (`MarketStatus::Halted`) effective at venue; public `StatusMsg` delivered to engine at `14:40:00.004 CT`. Engine submits an order at `14:40:00.002 CT`.
  3. `Tue 15:00:00 CT`: `SettlementPricePublished(ESZ6, trade_date=2026-12-08, price=103.00)`.
  4. `Tue 15:30:00 CT`: Buy `1 ESZ6 @ 105.00` (in `ContinuousEth` post-RTH).
  5. `Tue 16:00:00 CT`: Scheduled maintenance transition (`ContinuousEth -> Closed`).
  6. `Tue 17:00:00 CT`: Scheduled evening open (`Closed -> ContinuousEth`).
  7. Holiday check: `Sun 2026-05-24 17:05:00 CT` fill and `Mon 2026-05-25 10:00:00 CT` fill (Memorial Day early halt at `12:00 CT`, reopen `17:00 CT`).
- **Expected behavior:**
  - Step 2: Venue (rank 2 hard status) rejects the order arriving at `14:40:00.002`; engine learns the halt only at `14:40:00.004` (rank 5) — zero backdating (Event Engine Fixture 8).
  - Steps 1, 3, 4: All map to `trade_date = 2026-12-08`; `SettlementCycleFinalized` yields variation `+$50` and carried `settlement_basis = 103.00` (Accounting Fixture 8).
  - Step 5: Scheduled `16:00:00 CT` `Closed` transition fires at rank 1 (engine) and rank 2 (venue) — engine does NOT trigger a false `StaleFeed` alarm during `16:00–17:00 CT` maintenance.
  - Step 6: `17:00:00 CT` transitions `trade_date` to `2026-12-09`.
  - Step 7: Both Sunday evening and Monday morning Memorial Day fills map to `trade_date = 2026-05-26` (Tuesday) directly from the precompiled `SessionInterval` table.
- **Failure case:** Rolling `trade_date` at `15:00 CT` settlement publication (or `00:00 UTC`) misassigns the `15:30 CT` fill to Wednesday, giving carried basis `104.00` instead of `103.00` and breaking Accounting Fixture 8; computing `trade_date` by naive `date + 1 day` after `17:00 CT` misassigns Memorial Day trades to a nonexistent Monday clearing cycle.
- **Testable invariant:** `calendar.session_at(Tue 15:30 CT).trade_date == 2026-12-08`, `calendar.session_at(Tue 17:00 CT).trade_date == 2026-12-09`, `calendar.session_at(Sun 2026-05-24 17:05 CT).trade_date == 2026-05-26`, and `scheduled_phase(Tue 16:30 CT) == Closed` suppresses `StaleFeed`.

### N-X06 — OCC Adjusted Option Lifecycle (`XYZ1 50C`) & Futures Physical-Delivery Gate (`CL` vs. `ES`)

- **Starting state & units:**
  - Option `InstrumentId(7001)` (`XYZ 2026-06-19 50C`, `Option + None + Upfront`, `reference_underlying_id = InstrumentId(5050) [XYZ]`, `settlement = Physical(Single(5050, 100))`, `is_adjusted = false`). Account holds `+1` contract (paid `$800` premium).
  - Futures `InstrumentId(20100)` (`CL` WTI Crude, `PhysicalDelivery`, `first_notice_date = 2026-11-23`, `delivery_restriction_cutoff_ns = 2026-11-18T17:00:00Z`) vs. `InstrumentId(20089)` (`ESZ6`, `CashSettled`, `first_notice_date = None`).
- **Ordered inputs:**
  1. `T_adj`: OCC issues adjustment memo `OCC-54321` for `XYZ` spinoff of `SPIN` (`InstrumentId(5051)`): `InstrumentId(7001)` updates bitemporally at `known_at = T_adj` to `occ_root = "XYZ1"`, `is_adjusted = true`, `settlement = Physical(Basket([Instrument(5050, 100), Instrument(5051, 25), Cash($125.50 USD)]))` (with `delayed_cil_pending = true` initially if fractional CIL is not yet priced, updated once final OCC memo sets `$125.50`), keeping `reference_underlying_id = InstrumentId(5050)`.
  2. `T_ex`: Holder exercises `+1 InstrumentId(7001)`.
  3. `2026-11-18T17:00:00Z`: Strategy holding `+1 CL` attempts to buy `+1` more `CL` (risk-increasing) and also attempts to sell `1 CL` (risk-reducing).
- **Expected behavior:**
  - Step 1: `InstrumentId(7001)` stays continuous across the OCC adjustment; pre-`T_adj` replay still sees `Single(100 XYZ)` (`is_adjusted = false`).
  - Step 2: `mm-accounting` reads `InstrumentSpec.option_spec.settlement` at `T_ex` and emits the exact single atomic `PostingGroup` of Accounting Fixture 10 (`+100 XYZ`, `+25 SPIN`, `+$125.50` receivable, `-$5,000.00` strike payable, `$5,674.50` basis allocated deterministically across `XYZ` and `SPIN`).
  - Step 3: At `delivery_restriction_cutoff_ns`, `mm-risk` rejects buying `+1 CL` (`DeliveryRestrictionActive`), allows selling `1 CL` (`RiskReducing`), and leaves cash-settled `ESZ6` unaffected.
- **Failure case:** Modeling options with only `(underlying_id, multiplier)` cannot represent the `100 XYZ + 25 SPIN + $125.50` basket or delayed CIL; omitting `first_notice_date` / `delivery_restriction_cutoff_ns` allows a strategy to hold physically delivered `CL` into physical oil delivery notice.
- **Testable invariant:** `option_spec(7001, T_adj - 1).is_adjusted == false && option_spec(7001, T_adj).is_adjusted == true`; exercise postings sum to `0` per unit across `{7001, 5050, 5051, USD}`; `is_risk_increasing_allowed(CL, delivery_restriction_cutoff_ns) == false`.

### N-X07 — Live Capture Hot-Add Unknown Listing & Deterministic `mm-rebuild-mmb`

- **Starting state & units:** `mm-capture-hyperliquid` running on `tok` with pinned `refdata_snapshot = S1` (contains `BTC-USDC-PERP -> InstrumentId(30001)`).
- **Ordered inputs:**
  1. `12:00:00Z`: Hyperliquid lists new perp `"NEWCOIN"` (`szDecimals = 2`, `asset_index = 185`). Public `l2` and `trades` frames for `"NEWCOIN"` arrive on WS alongside `"BTC"`.
  2. `12:00:01Z`: Live `mm-engine` consumes the `MMB1`/live stream while still on snapshot `S1`.
  3. `13:00:00Z`: Offline `mm-refdata` builder ingests updated HL `meta`, mints authoritative `InstrumentId(30051)` in `identity_registry`, and publishes immutable snapshot `S2`.
  4. `13:05:00Z`: Operator runs `mm-rebuild-mmb` on the `12:00–12:15Z` `.raw.zst` archive with snapshot `S2` twice.
- **Expected behavior:**
  - Step 1: `.raw.zst` captures every `"NEWCOIN"` frame verbatim. `MMB1` writes `"BTC"` with `(local_id=0, InstrumentId(30001), Canonical)` and `"NEWCOIN"` with `(local_id=1, InstrumentId(0), ProvisionalUnmapped, raw="NEWCOIN")` plus alert `UnmappedVenueSymbol`. Zero crash, zero lost `"BTC"` or `"NEWCOIN"` ticks.
  - Step 2: `mm-engine` trades `"BTC"` normally and refuses to admit `"NEWCOIN"` (`ProvisionalUnmapped`, no `InstrumentSpec`).
  - Step 4: Both `mm-rebuild-mmb` runs resolve `"NEWCOIN"` to `InstrumentId(30051)` (`Canonical`, `archive_qty_scale = 2`) and produce byte-identical `MMB1` files (identical SHA-256).
- **Failure case:** Local recorder minting on `tok` and `use1` assigns conflicting `InstrumentId`s to `"NEWCOIN"`; crashing on unknown symbol creates a 1-hour `"BTC"` outage.
- **Testable invariant:** `sha256(rebuild(raw, S2, run1)) == sha256(rebuild(raw, S2, run2))`, zero `ProvisionalUnmapped` entries remain after rebuild on `S2`, and `mm-engine` never emits an `OrderIntent` for `InstrumentId(0)`.

---

## Questions for the other peer

1. **Registry-minted monotonic `u64` vs. deterministic hash-based `InstrumentId(u64)` (`N-D02`):** Do you see any operational friction in requiring a central append-only `identity_registry` for all authoritative `InstrumentId` minting (including tests and offline backfills), or would you prefer a hybrid where crypto/futures keys hash deterministically and only equities/options use a registry? What failure mode makes one strictly better?
2. **US equity `InstrumentId` granularity (`N-D01`):** Do you agree that `InstrumentId` should represent the DTCC/clearing-fungible contract (one `InstrumentId` for `AAPL` across `XNAS.ITCH`, `XNYS.PILLAR`, `EQUS.MINI`, and IBKR `SMART`, with books keyed by `(InstrumentId, FeedVenueId)`), or do you see any book/OMS/fee-schedule reason to split `InstrumentId` per exchange listing and map to a separate `ClearingContractId` in `mm-accounting`?
3. **Price scale ceiling (`N-D04`):** Is uniform `Price(i64)` at `1e9` scale (explicitly rejecting sub-`1e-9` micro-priced crypto tokens unless contract-scaled like `1000PEPE`) sufficient for all near- and medium-term assets, or do we need a per-instrument `price_scale` exponent in `InstrumentSpec` from Day 1?
4. **Intraday `ReferenceDataUpdate` scope & snapshot compaction (`N-D03`):** When a live intraday `ReferenceDataUpdate` mutates a non-economic execution parameter (e.g., Binance `PRICE_FILTER.tickSize` or `LOT_SIZE.stepSize` changes intraday, or Hyperliquid changes `maxLeverage`), should existing resting orders that violate the new rule be immediately cancelled by the engine, or left for venue-side handling while only new/modified intents validate against the updated spec?
5. **Precompiled UTC `SessionInterval` horizon (`N-D05`):** How far forward should a snapshot precompile UTC session intervals (e.g., 1–2 years beyond `built_at_ns`), and how should `mm-refdata` behave if a long-horizon backtest or live session approaches the end of precompiled calendar coverage (hard fail vs. explicit degraded rule fallback)?
6. **`MMB1` dictionary representation of `ProvisionalUnmapped` (`N-D07`):** Should `mm-capture` write `ProvisionalUnmapped` records into `MMB1` (so raw and `MMB1` record counts match and research can inspect before rebuild), or should `MMB1` strictly forbid `InstrumentId(0)` and hold unknown symbols solely in `.raw.zst` until `mm-rebuild-mmb` runs?

**Handoff** — Complete. Next action: parallel Round 2 cross-examination by Gemini 4 Neon and Astra 6.3 once both Round 1 investigations are complete.
