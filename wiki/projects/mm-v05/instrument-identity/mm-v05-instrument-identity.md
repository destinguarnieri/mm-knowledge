# MM v05 Instrument Identity, Security Master and Reference Data

Status: confirmed

## Review state

| Field | Current value |
| --- | --- |
| Revision | **0.3** (2026-12-22, mutually accepted by Astra 6.3 and Gemini 4 Neon) |
| Phase | Accepted |
| Founder confirmation | Confirmed by Destin on 2026-12-23 for Phase 0 / Components 1–4 checkpoint execution |
| Equal peers | Astra 6.3 and Gemini 4 Neon |
| Last completed action | Gemini 4 Neon audited and accepted Rev 0.3 as written in [[projects/mm-v05/instrument-identity/neon-round-4|Neon R4]] (zero normative edits to §§1–12; accepted pre-signoff SHA-256 `638949988293efc51e7bfdf2ac92d989807c599908d5f092f706002f4ee9af3d`) |
| Open decisions | None for design sign-off |
| Next action | Design review complete; §11 implementation/qualification gates and §12 blueprint alignment remain open |

This companion to [[projects/mm-v05/mm-v05-architecture|MM v05 Architecture Blueprint]] §§3.1, 3.3, 5 and 10 specifies the instrument identity taxonomy, append-only registry, bitemporal security master, immutable snapshots, intraday update contract, economic and trading projections, account/ownership tables, precompiled calendars, corporate actions, futures rolls, and `MMB1` dictionary seam for `mm_v05`. It is Component 3 of the [[projects/mm-v05/mm-v05-planning-sequence|planning sequence]] and builds on accepted [[projects/mm-v05/margin_and_accounting/mm-v05-margin-and-accounting|Margin and Accounting Rev 0.4]] (AC) and [[projects/mm-v05/event-engine/mm-v05-event-engine|Event Engine Rev 0.3]] (EE).

Revision 0.1 was consolidated from [[projects/mm-v05/instrument-identity/astra-round-1|Astra R1]], [[projects/mm-v05/instrument-identity/neon-round-1|Neon R1]], [[projects/mm-v05/instrument-identity/astra-round-2|Astra R2]] and [[projects/mm-v05/instrument-identity/neon-round-2|Neon R2]]. Revision 0.2 incorporates [[projects/mm-v05/instrument-identity/neon-round-3|Neon R3]] resolutions of all six open register items (`R02`, `R05`, `R06`, `R11`, `R14`, `R15`), peer audit of converged items, and fixture/invariant corrections. Revision 0.3 incorporates [[projects/mm-v05/instrument-identity/astra-round-3|Astra R3]]. The register distinguishes shared prior decisions from current amendments. Only §13.2 records acceptance. Implementation and qualification remain separate (§11).

---

## 1. Why this specification exists

Reference data must answer two distinct questions without conflating them:

1. **What did this recorded row physically denote?** (Decoding, storage, rebuild and audit.)
2. **What could this observer know and legally trade at this decision?** (Causal simulation, live risk and exact replay.)

Using a single mutable ticker map or end-of-day composite record for both produces repeatable, economically wrong results: silent cross-decade futures collisions, unnetted multi-venue equity custody, phantom fills on invalid tick grids, lookahead leakage from restated corporate actions, and misassigned futures clearing cycles.

### 1.1 Reference findings this specification must prevent

| # | Finding | Source | Evidence level | Answered in |
| --- | --- | --- | --- | --- |
| R1 | Publishers remap numeric `instrument_id` daily; US equity raw symbols diverge (`BRK.B` Nasdaq on `EQUS.MINI`/`XNAS.ITCH`, `BRK B` CMS on `XNYS.PILLAR`, even `BRKB` in USNYSE `nasdaq_symbol`) | Databento Symbology & Security Master docs | Primary docs | §3.1, §3.3, Fixture 2 |
| R2 | CME Globex single-digit year codes (`ESZ6`) repeat every decade; `Definition` separates raw ID, date-precision expiry, display factor and multiplier; `GLBX.MDP3` spread legs can arrive via later `Modify` records; group status can reach inactive contracts | Databento `GLBX.MDP3` & `Definition` docs | Primary docs | §3.2, §3.3, §7.2–7.3, Fixture 2 |
| R3 | DBN `TsSymbolMap` looks up by record index timestamp and converts older date mappings at UTC midnight; Databento `Statistics` `ts_ref` can precede publication (`D` arriving on `D+1`) | DBN `684d16c4` `symbol_map.rs:387–442, 626–628`; Databento `Statistics` docs | Static inspection + primary docs | §3.3, §8.4, Fixture 13 |
| R4 | Databento Reference `corporate_actions.get_range` defaults to `pit=False` (latest per `event_unique_id` only); null selected index excludes rows; actions are listing-level and can duplicate across listings | Databento Reference / Corporate Actions API docs | Primary docs | §4.2, §8.2, Fixture 6 |
| R5 | Monte's Databento recorder falls back to the sole configured market on a mapping miss | Monte `78067d0c` `venues/src/databento.rs:338–380`, `market_data/src/databento.rs:383–396` | Static inspection (constructed risk) | §3.3, §9.2, Fixture 14 |
| R6 | IBKR separates `conId`, `primaryExchange` and routing `exchange` (`SMART`); `reqContractDetails` streams multiple candidates until `contractDetailsEnd`; `validExchanges` pairs positionally with `marketRuleIds` → `reqMarketRule`; `minTick` can be only the smallest band; current `tradingHours` do not reconstruct historical holidays | IBKR TWS API docs (`Contract`, `reqContractDetails`, `ContractDetails`, `reqMarketRule`) | Primary docs | §3.3, §5.1, §7.1, Fixtures 2, 7 |
| R7 | Hyperliquid uses distinct wire asset indices for default perps (`k`), HIP-3 builder perps (`100000 + 10000*dex + k`) and spot (`10000 + pair.index`); QPL uses array position `k + 10000` despite comments showing `@172: 10165`; HL non-integer prices require `<= 5` sig figs and `<= 6 − szDecimals` (perp) or `<= 8 − szDecimals` (spot) decimals while integers are exempt; main perps use USDT oracle with USDC margin/P&L | HL GitBook (`asset-ids`, `perpDexs`, `spotMeta`, `tick-and-lot-size`, `contract-specifications`); QPL `b380ac98` `wrappers/hyperliquid.py:948–1025, 3364–3368, 3414–3429` | Primary docs + static inspection (qualified: QPL `validated_price` checks sig figs/int exception at order wire; metadata lacks full tick rule) | §3.3, §5.2–5.3, Fixtures 3, 7 |
| R8 | Binance Spot (`exchangeInfo`) separates `PRICE_FILTER`, `LOT_SIZE`, `MARKET_LOT_SIZE` and notional filters; USDⓈ-M warns against using display precision as tick/step; QPL skips non-`TRADING` symbols and drops `MARKET_LOT_SIZE` | Binance Spot `2ec5e9ca` docs; Binance Python connector `4a34b44f`; QPL `b380ac98` `wrappers/binance.py:435–489` | Primary docs + static inspection | §3.3, §5.3, Fixture 7 |
| R9 | QPL `step_size_to_precision("0.25")` returns `2` (`0.01`), corrupting non-power-of-10 ticks; `ReplayWrapper.init_client()` can fetch live HTTP metadata during replay when a live client is supplied | QPL `b380ac98` `utilities/math.py:4–10`, `hft/replay_wrapper.py:69–82` | Static inspection | §4.2, §5.3, Fixture 7 |
| R10 | QPL QBN2 block dictionaries key on raw ticker strings and limit `MARKET_CODES` to `{unknown, spot, perp}`; Monte Avro applies `instrument-metadata.json` (`CONTRACT_SIZED_VENUES`) at read time without a bitemporal security master | QPL `b380ac98` `hft/l0.py:65, 256–266, 1406–1429`; [[projects/monte-deep-dive|Monte Deep Dive]] §§2.2, 8.3 | Static inspection + secondary audit | §9.1–9.3, Fixtures 14, 16 |
| R11 | US equity ticks can vary across time/tiers (SEC Rule 612 `$0.005` half-penny reform, sub-`$1` `$0.0001`); CME options/spreads use Variable Tick Tables (Tag 6350); CME Globex rolls `trade_date` at `17:00 CT` (not `15:00 CT` settlement publication) and shifts across holidays; US bank holidays diverge from equity trading holidays | SEC Rule 612 summaries; CME MDP 3.0 & Globex docs; NYSE hours/calendars; Databento `ES.v.0` status example | Primary docs + secondary summaries | §5.3, §7.1–7.2, Fixtures 7, 9, 10 |
| R12 | OCC adjusted options change deliverables (baskets + cash-in-lieu, sometimes delayed pending an OCC memo) while a newly listed standard series can coexist at the same expiry and strike | OIC adjustment FAQ; OCC Equity Special Settlements docs | Primary docs (OCC special-settlements page returned 403 to Astra; verified by Neon online) | §8.3, Fixture 12 |

---

## 2. Scope, governing inputs and deferred interfaces

### 2.1 Settled inputs (not reopened here)

- **Architecture Blueprint §§3.1, 3.3, 7:** Zero bare primitives across module boundaries; immutable content-addressed `refdata/<snapshot_sha256>/` hashed into every run manifest; zero live HTTP/DB metadata fetches in replay; raw traded prices in archives, books, OMS and ledger; determinism enforced by `clippy.toml`. MM v05 documents supersede [[projects/v2-multi-asset-foundation-principles|V2 Multi-Asset Foundation Principles]].
- **Accounting Rev 0.4:** Logical identities and `(Venue, Environment, ExternalAccountKey)` mapping (§3.1); exhaustive `Attribution` (§3.2); fixed-point scales (`Price(i64)` `1e9`, compact archive `Qty(i64)` widened to accounting `Qty(i128)`, `Money(i128, AssetId)` `1e12`, exact rational `ContractMultiplier`, wide checked `mul_div` rounding only at economic boundaries) (§4.1); exhaustive 45-tuple `(PayoffConvention, VariationModel, PremiumConvention)` matrix (§4.2); `OptionSpec` / `OptionSettlement` and individual-leg combo booking (§4.3); single `functional_ccy` per `LegalEntityId` and CME 3-event daily settlement (§5.3); bitemporal `effective_ts_ns`/`observed_ts_ns` corrections without rewriting as-observed history (§5.5); reservation/risk-reduction rules (§§6.3–6.4).
- **Event Engine Rev 0.3:** Bitemporal effective vs. known time (§2.3); clock domains (`ExchTsNs`, `DispTsNs`, `KernTsNs`, `CaptureRecvTsNs`, `ConsumerRecvTsNs`, `EngineTsNs`) (§4.1); equal-time defaults for independent simulated inputs (recorded order, lane constraints and atomic groups take precedence throughout this spec, live uses actual consumption order) — rank 1 scheduled calendar transitions/known restrictions, rank 2 venue status & venue market events, rank 4 private responses, rank 5 public deliveries including newly observed unscheduled halts and `ReferenceDataUpdate` at `known_at_ns`, rank 6 timers/bars (§5.3); admission-time calendar check (§5.5); 6-axis instrument eligibility (§8.1); half-open bars & auctions (§8.2); `StrictCutoff` contamination checks (§8.3); inline `MMJ1` & checkpoint parity (§§9.2–9.5).

### 2.2 What this specification owns

The canonical identity taxonomy (`AssetId`, `SecurityId`, `InstrumentId`, feed/execution/routing bindings); deterministic registry minting and false-merge quarantine; bitemporal query semantics, snapshot format, manifest pinning and live `ReferenceDataUpdate` lifecycle; pure economic `InstrumentSpec` vs. venue/route trading projections; exact integer `TickRule` and size/filter validation; bitemporal account/ownership/margin-group/SMP tables; precompiled UTC trading/settlement/broker/funding calendars, `BarSpec` and `MarketStatus` composition; bitemporal corporate actions, options adjustment seams, short-locate/borrow reference tables and futures roll/delivery gates; the `MMB1` dictionary, hot-add quarantine and rebuild interface; and the post-Component-4 offline checkpoint contract.

### 2.3 Deferred to later components (interfaces fixed here, internals elsewhere)

| Component | What this spec supplies or requires |
| --- | --- |
| 4 · Capture and storage | Per-block `MMB1` dictionary schema and immutable encoding scale per entry; raw quarantine indexing and receive/sequence-anchored discontinuities; `ExactTapeRebuild` vs. `UpgradedSnapshotRebuild` contracts (§9). Component 4 owns physical byte layout, compression framing, checksums and torn-tail recovery. |
| 5 · Book reconstruction | Per-stream `BookKey` isolation (direct vs. aggregate feeds), completeness gating on multi-message spread definitions, and invalidation/reseed on mapping or spec changes (§3.1, §4.3, §9.2). |
| 6 · OMS | `TradingSpec` validation at admission and release, original-order-lineage retention for late fills/cancels, and working-order reconciliation policy on intraday rule changes (§4.3, §5.1, §6). |
| 7 · Fill modeling | Raw unadjusted prices/ticks, venue-specific `TickRule`/filters, and `MarketStatus` hard restrictions; combo leg execution attribution (§5.3, §7.3, §8.3). |
| 8–9 · Signals & research | Isolated `SeriesId` transformations, causal PIT `AdjustmentProjection`, and non-leaky `ContinuousSeriesSpec` rolls (§8.1, §8.4). |
| 10 · Live runtime | Out-of-core snapshot staging, `ReferenceDataUpdate` delivery and durability, calendar horizon refresh alerts, and multi-process SMP startup enforcement (§4.2–4.3, §6, §7.1). |

---

## 3. Identity taxonomy, registry minting and vendor qualification

### 3.1 Identity layers and roles

**Converged (`R01`).** Separate monetary/fungible units, issuer/share-class anchors, clearing-fungible traded contracts, market-data sources, broker execution contracts and routing destinations. Never key core subsystems on bare ticker strings or vendor integer IDs.

| Entity | Cardinality & semantic boundary | Role in `mm_v05` |
| --- | --- | --- |
| `AssetId(u64)` | One fungible monetary unit or token with issuer/network/currency evidence (`USD`, `EUR`, `USDC`, `USDT`, `USDH`, `BTC`, `ETH`, `BNB`). | AC `Unit::Asset`. Distinct stablecoins/currencies remain distinct unless interchangeability is proven; restricted custody is tracked separately. |
| `SecurityId(u64)` *(optional anchor)* | Economic share-class / issuer security claim (e.g., linked to Databento `security_id`, composite/share-class FIGI, ISIN, CUSIP, CIK). Issuer remains separate. | Links cross-border non-fungible listings (e.g., hypothetical `SHOP` NYSE USD/DTCC vs. TSX CAD/CDS) and deduplicates listing-level corporate actions. **Never grants custody netting.** |
| `InstrumentId(u64)` | **Clearing/settlement-fungible contract** (one depository + settlement currency + obligation), or explicitly typed conversion pair / reference index. `0` is permanently reserved invalid. | AC `Unit::Contract` for bookable `Contract` role; sole contract key of ledger, OMS and risk. One `InstrumentId` covers a DTCC-cleared US equity across `EQUS.MINI`, `XNAS.ITCH`, `XNYS.PILLAR` and IBKR execution. Separate maturities (`ESZ6` 2016 vs. 2026), separate OCC deliverable series, and distinct venue-issued perps (HL main-dex vs. HIP-3 builder-dex vs. Binance USD-M) are distinct `InstrumentId`s. Execution-only spread IDs identify the quoted leg relationship (§5.1). |
| `InstrumentRole` | Exhaustive enum: `Contract \| ConversionPair \| ReferenceIndex`. | Compile-time / load-time role check: `ConversionPair` (spot/FX) posts `Unit::Asset` only (never `Unit::Contract`); `ReferenceIndex` (e.g., `SPX` for AC §4.3 `reference_underlying_id` / cash fixing) is excluded from custody and order entry. |
| `VenueMarketRules` (`(InstrumentId, TradingVenue, MarketSegment)`) | Composite dated venue/listing key (`PrimaryListing`, `SecondaryListing`, `UtpTradingVenue`, optional `vendor_listing_id`, `native_quote_ccy`, `unit_conversion`, `lifecycle_status`, tick/lot/notional rules, venue calendar). | Separates venue- and segment-specific trading constraints, display/quote conversions and listing lifecycle from economic `InstrumentSpec` (§5.1) without mandatory surrogate `ListingId`s for every UTP venue or crypto perp. |
| `FeedInstrumentId` / `PublisherBinding` | Versioned binding of `(provider, environment, dataset, publisher_id, schema, native_namespace, native_key, symbology_type, scope: DirectVenue \| CompositeFeed)` → `InstrumentId` + venue/segment or composite scope. | Key for market-data decoding. `mm-book` keys books by `(FeedInstrumentId, reconstruction_stream, epoch)` (never `(InstrumentId, venue)` alone, which collides across dual publishers or reconnect epochs). Aggregate feeds (`EQUS.MINI`) never merge silently into direct venue books (`XNAS.ITCH`). |
| `ExecutionContractId` | Versioned binding of `(broker_or_venue, environment, native_descriptor, qualified_listing_scope)` → `InstrumentId`. | One `InstrumentId` may have multiple execution bindings; each must resolve uniquely over its valid interval. |
| `RouteId` | `(ExecutionContractId, requested_destination, allowed_market_set, route_rules, supported_instructions, account_permissions)`. | Models `SMART` as a routing policy rather than a book; actual execution venue is preserved on fills; `SMART` eligibility never implies passive queue priority on a displayed feed. |

**Composite key (`R02`) — `VenueMarketRules(InstrumentId, TradingVenue, MarketSegment)`:**
- Key venue/listing rules bitemporally by the typed composite key **`(InstrumentId, TradingVenue, MarketSegment)`**, where `MarketSegment` defaults to `MarketSegment::Default` (the primary order-book segment for single-segment UTP US equity venues and crypto venues) and carries an explicit segment MIC or exchange segment code whenever one venue operates multiple segments (e.g., distinct regular/block or main/secondary segments).
- Each record carries `listing_role: PrimaryListing | SecondaryListing | UtpTradingVenue`, optional `vendor_listing_id: Option<VendorListingRef>` (preserving Databento `listing_id` verbatim), `native_quote_ccy`, `unit_conversion: Option<Rational128>`, `valid_price_domain`, `lifecycle_status`, `trading_calendar_id`, `tick_rule`, `size_spec`, and `order_kind_filters` (§5.1). Preserve all dated, source-scoped listing IDs as evidence even when several vendors describe one listing. Neither vendor IDs nor `Default` resolve an ambiguous segment.
- Different quote units alone do not establish custody equivalence. Require proven fungibility and the same settlement obligation. A fixed `unit_conversion` expresses exact contractual units only. A floating cross-currency conversion requires a qualified, dated FX rule and input (AC §4.1). Without them, block dependent valuation and admission while preserving native evidence. Distinct settlement currencies require separate instruments.
- *Escalation trigger for a future surrogate `ListingId(u64)`:* Avoid a separate surrogate listing registry in Phase 0; introduce a surrogate `ListingId(u64)` only if an enabled venue operates two concurrent listings of the same `InstrumentId` within the same `(TradingVenue, MarketSegment)` carrying distinct lifecycles or trading rules that segment identity cannot separate. Until then, quarantine colliding bindings and block ambiguous routes, including concurrent quote lines with incompatible terms.

### 3.2 Deterministic registry minting, renames and false merges

**Converged (`R03`).**

- **Single append-only registry (`identity_registry`):** Authoritative `InstrumentId`s (`1..`) are minted exclusively by the serialized offline registry authority — never by live recorders, stateless 64-bit hashes, or bit-packing. `InstrumentId(0)` is permanently invalid.
- **Genesis, parent and batch determinism:** The registry pins a genesis digest, parent digest, permanent high-water mark (HWM) and immutable issuance log (including retired IDs). Each reviewed creation record carries a typed, length-delimited `CanonicalBirthKey` and primary evidence:
  - Equity / cash security: `(authority_issue_incarnation, depository, settlement_ccy)`
  - Future: `(clearing_venue, product_root, full_maturity_yyyymm, expiry_or_series_discriminator)`
  - Option: `(clearing_venue, option_class_or_occ_root, expiry_date, right, strike, deliverable_incarnation_at_issuance, issuance_epoch)`
  - Exchange-listed spread: `(venue, spread_series_incarnation, ordered_signed_leg_definitions_at_issuance, quote_convention_at_issuance)` after resolving all legs
  - Crypto perp: `(venue, network, dex_scope, contract_incarnation)`
  - Spot / FX conversion pair: `(venue, network, ordered_base_asset, quote_asset, settlement_terms)`
  - Reference index: `(authority, index_code, calculation_scope)`
- **Batch minting rule:** Verify parent digest; reuse exact prior accessions; reject contradictory evidence; sort distinct new birth keys by canonical byte order; assign checked sequential `u64` IDs strictly above the permanent HWM. All `N!` input permutations in a batch yield identical IDs, and historical backfills append after the HWM without renumbering history (Fixture 1). Reject forks, duplicate IDs and exhaustion. Isolated synthetic logs are permitted for unit tests.
- **Renames, delistings and reuse:** A verified ticker rename (`FB → META`) keeps the same `InstrumentId` and ends/starts alias bindings on adjacent half-open intervals with zero gap. A delisting or expiry ends trading eligibility while preserving decoding, settlement and correction access forever. Ticker reuse by a distinct issue mints a new `InstrumentId`.
- **False-merge / false-split repair (converged and confirmed in R3):** Deduplication is permitted *before* publication. Once an `InstrumentId` is published (even if untraded, since it may appear in sealed `MMB1` dictionaries or research checkpoints), global unversioned alias redirects are prohibited (a global `B → A` redirect corrupts later intervals if `B` denoted a distinct obligation after a false duplicate period). Instead: quarantine affected bindings, append reviewed bitemporal interval corrections under a new snapshot root, and explicitly reconcile any booked positions via AC §5.5 (never silently reinterpreting old dictionaries or fabricating a corporate action). A scoped, versioned lookup alias is permitted only with proven equivalence over its declared interval and preserved historical reads.

### 3.3 Per-venue qualification rules

**Converged (`R04`).**

- **Databento:** Resolve each DBN record using its dataset's metadata or sequenced live `SymbolMappingMsg` on the record's appropriate index clock, mapping epoch and bounds (R3). Validate publisher scope and ID; preserve raw spelling and symbology type; never fall back to a sole configured market on a mapping miss (R5). Join multi-feed US equities (`EQUS.MINI`, `XNAS.ITCH`, `XNYS.PILLAR`) **only** on active dated agreement across share-class anchor (CUSIP/ISIN and/or Share-Class/US-Composite FIGI plus Databento `security_id`), security type/class, primary listing market, settlement currency/depository, and symbology-typed raw symbol (`CMS` `"BRK B"`, `Nasdaq` `"BRK.B"`). Reject punctuation-only normalization (`BRK.B` vs. `BRK B` vs. `BRKB`) or any conflicting anchor (Fixture 2). Gate multi-message `GLBX.MDP3` spread definitions as `DefinitionIncomplete` until all legs resolve (R2).
- **IBKR:** Record search request, environment, API version and all `reqContractDetails` responses through the matching `contractDetailsEnd`. Require exactly **one** qualifying contract matching `secType`, currency, primary listing, `localSymbol`, `tradingClass`, full maturity/expiry, multiplier, underlying and right/strike, corroborated by `secIdList` or reviewed accession. Persist `conId`, descriptor and approved exchanges. Pair `validExchanges` with `marketRuleIds` **positionally before any sorting**, fetch each required `reqMarketRule` ladder, and preserve raw `tradingHours`/`liquidHours` and `timeZoneId`. Ambiguity, missing end callback, or incompatible units block the route.
- **Hyperliquid:** Snapshot network, full `perpDexs`, per-DEX `meta` and `spotMeta` unfiltered (preserving delisted entries, default slot and canonical spot pairs). Wire asset indices follow documented formulas: default perps `k` (original universe index), HIP-3 builder perps `100000 + 10000 * dex_index + index_in_meta` with exact `dex:coin`, spot `10000 + pair.index` (explicit `pair.index`, never array position `k` — R7, Fixture 3). Pin oracle denomination, collateral asset, payout asset and contractual conversion separately (main perps: USDT oracle, USDC margin/P&L).
- **Binance:** Store Spot (`/api/v3/exchangeInfo`) and USDⓈ-M (`/fapi/v1/exchangeInfo`) under separate market and network namespaces even for identical symbols (`BTCUSDT`). Preserve contract type, margin/settlement assets, lifecycle status and active filter sets scoped to endpoint, symbol, order kind and time. Unknown material filters block affected order submissions while permitting independently proven capture.

---

## 4. Bitemporal security master, snapshots and live updates

### 4.1 Knowledge-first bitemporal semantics and consumed prefix

**Converged (`R05`, reference semantics).** Every versioned relation uses a typed business key (including source scope where applicable). Multi-valued relations carry explicit member keys and completeness declarations. The observable contract is defined by **knowledge-first complete replacement timelines per changed key** bounded by an observer's consumed commit prefix:

```text
Evidence = { source, schema, raw_locator, raw_digest, source_key, revision, action,
             published_ts?, changed_ts?, captured_ts?, clock_provenance, authority_policy }

Commit   = { parent_digest, commit_id, known_at_ns, visibility_ordinal,
             knowledge_provenance: LiveObserved | VendorTsRecord | BackfillEstimated | OperatorOverride,
             override_authority?, affected_keys_with_timelines, content_digest }

Span<T>  = { valid_from_ns: EffectiveTsNs, valid_to_ns: EffectiveTsNs, // [start, end)
             payload: Active(T) | Withdrawn(WithdrawalReason), evidence: Vec<Evidence> }

View     = { observer, pinned_root, consumed_commit_prefix, clock_policy }

resolve(view, key, effective_ts, known_at_ts):
    c = last commit touching `key` in `view.consumed_commit_prefix`
        with c.known_at_ns <= known_at_ts   // ties ordered by visibility_ordinal
    if absent -> Missing
    locate span s in c.timeline(key) where s.valid_from_ns <= effective_ts < s.valid_to_ns
    if s is Active(val) -> Resolved { value: val, commit_version: c.id, span_bounds, evidence: s.evidence }
    if s is Withdrawn(r) -> Withdrawn { reason: r, commit_version: c.id, span_bounds, evidence: s.evidence }
    if gap -> Missing   // NEVER fall through to an older commit!
    if overlap or unresolved conflict -> Unusable(reason)
```

**Mandatory invariants:**
1. **Knowledge selection precedes effective filtering:** A replacement timeline with a moved boundary or gap **never** falls through to an older commit, and point lookups always return the exact corrected `span_bounds` (Fixture 4).
2. **Caller chooses `effective_ts`, view bounds `known_at_ts`:** Strategies at `T2` may query a future announced event at `effective_ts = T3` (e.g., an upcoming ex-date dividend or scheduled tick change) while `known_at_ts` and `consumed_commit_prefix` stay strictly capped at the current consumed engine group — including breaking ties among equal-time queued updates (`visibility_ordinal`) and enforcing EE §8.3 `StrictCutoff` contamination checks (Fixtures 4, 5).
3. **No future leakage through metadata:** Unrestricted key enumeration, future row counts, future IDs, future end dates or full-snapshot digests are never exposed to strategy features. Apply the same view cut transitively across joins, universes, calendars and policies.
4. **No backdated knowledge:** `known_at_ns` uses the observer's non-decreasing mapped availability (preserving raw publication, receipt, validation and service times separately). Downloads are never backdated to ex-date, `ts_record` or activation without prior-evidence proof; `BackfillEstimated` carries explicit non-qualified research labeling.
5. **Authority & revision discipline:** Deduplicate `(source_key, revision, canonical_payload)`; preserve older revisions as evidence; quarantine conflicting bytes at the same revision (`ReconciliationMismatch`); stage predecessor-dependent deltas with bounded storage and explicit overflow handling; apply field-specific authority (exchange for trading terms, clearing notice for obligations, broker for route constraints, company/agent for corporate actions) with no silent last-writer override. Validate cross-key referential integrity at the union of changed boundaries before atomic commit.

**Complete timelines (`R05`) — High-cardinality key partitioning and gated future patch optimization:**
- **Phase 0 baseline:** Knowledge-first complete replacement timelines per changed key are the required reference semantics and Phase 0 storage baseline. Partition high-cardinality time-series tables by composite business key — `(CalendarId, utc_year_month)` for compiled `SessionInterval` tables and `(InstrumentId, trade_date)` (or `(InstrumentId, utc_year_month)`) for daily `ShortBorrowInfo` — to limit replacement scope. Preserve source and member keys within each partition.
- **Partition continuity.** Clip storage spans at bucket boundaries and carry the original logical interval bounds on each fragment. For calendars these are the bounds of one uniform phase within a stable `session_id`. Publish complete replacements for every bucket affected by the old **or** new extent in one commit, removing obsolete fragments even when a bucket becomes empty. Validate the complete logical interval at commit time.
- Apply the resolver above per storage key under **one** observer cut, then project the logical result before returning to callers. Join only contiguous clips of the same logical span with identical bounds, payload (including phase, permissions, trade date and cycle) and evidence. Return logical `span_bounds` and evidence from either side. For a stitched result `commit_version` is the latest visible replacement among its constituent bucket timelines in commit order. Keep each storage key's own commit ID for audit. Reject inconsistent or incomplete stitching. Never bridge a gap, withdrawal or actual phase boundary, even with equal `session_id` (Fixture 4).
- **Gated future optimization (deferred past Phase 0):** Validated atomic interval patches (with explicit removal/withdrawal coverage, predecessor proof, and retained historical roots / replayable deltas) may be introduced later *only* if measured snapshot build or storage overhead proves a concrete bottleneck AND automated equivalence tests prove identical `(value, withdrawal_reason, span_bounds, commit_version, span_evidence)` across all historical `(known_at_ns, visibility_ordinal)` cuts (including Fixture 4's 808-cut matrix, and rewriting affected spans whenever supporting `span_evidence` changes even if the value is unchanged).

### 4.2 Immutable snapshots, hashing and manifests

**Converged (`R06`, core contract).**

- The offline builder preserves entitled raw source bytes, query parameters (explicit `pit=True` full history for Databento Reference, paging by record change with overlap + dedup + missing-index audit — R4), acquisition clocks, coverage, gaps, correction lineage and decoder versions. Private account tables stay access-restricted.
- Normalized tables are validated and frozen into a content-addressed snapshot directory `/data/mm/{colo}/refdata/<snapshot_sha256>/`.
- `snapshot_sha256` hashes canonical versioned bytes (fixed field order, explicit type tags, integer widths and little-endian byte order, length-prefixed strings, null tags, reduced rationals, sorted keys; zero local paths or build wall-clock noise) binding registry lineage, schema/compiler versions, source digests, authority/clock policies, pinned IANA tzdb, expanded calendars, actions, fees and capabilities.
- Every live, shadow and simulation run manifest pins the starting `snapshot_sha256`, observer scope, binary/config digests, numerical policy, input segments and modeled clocks. Replay never performs HTTP/DB lookups or resolves mutable `"latest"` pointers (R9).

**Converged (`R06`) — Parquet research mirrors outside `snapshot_sha256`:**
- `snapshot_sha256` hashes **only** the canonical deterministic binary container (never Arrow/Parquet bytes), ensuring Arrow/Parquet writer or library upgrades never churn canonical `refdata` digests or invalidate Rust run manifests.
- Research Parquet mirrors are rebuildable derived projections under Architecture §6.2 `derived/` (e.g., `derived/refdata-parquet/<snapshot_sha256>/`), carrying a separate `mirror_manifest.json` that pins `source_snapshot_sha256`, exporter version, and per-file Parquet hashes and is verified against the canonical binary snapshot at export time.

### 4.3 Live `ReferenceDataUpdate`, economic-mutation latch and working-order policy

**Converged (`R07`).**

- **Sequenced delivery:** Live adapters stage verified immutable commits outside the core and deliver `EngineInput::ReferenceDataUpdate { parent_root, commit_id, affected_scope, known_at_ns, payload }` in one sequenced envelope (EE §5.3 rank 5; inline in `MMJ1` or backed by a verified durable content-addressed dependency before advancing the prefix per EE §9.2). Verify parent digest, content digest, scope and transition invariants atomically; on missing predecessor or integrity failure, preserve evidence and halt affected admissions. Replay requires the starting `snapshot_sha256` **plus** the exact sequenced updates.
- **Activation vs. discovery:** A previously announced change activates at its effective boundary (rank 1 engine / rank 2 venue). A late notice changes venue truth earlier only with independent venue evidence; client state changes only upon delivery (rank 5, or rank 4 on definitive private reject — Fixture 5).
- **Economic-mutation safety latch:** Any unexplained intraday mutation to `multiplier`, `payoff_convention`, `variation_model`, `premium_convention`, `settlement_ccy`, `accounting_qty_scale`, option deliverables, unit conversions or rounding on an instrument with open positions, working/ambiguous orders, unsettled obligations, open historical basis or dependent risk scopes immediately emits `Alert::RefDataEconomicMutation`, fences new exposure on affected scopes, preserves original bindings for late fills/cancels, and requires reconciliation + authorized release. A proven scheduled conversion follows its explicit lifecycle transition; a verified archive encoding-scale change (`100 → 1,000` atoms/unit with exact accounting conversion) versions the dictionary without triggering an unexplained economic halt.
- **Working-order transition policy on non-economic rule changes (resolving `N-Q4`):**
  1. Recheck new, modified and pending-unreleased requests against updated rules; suppress proven-unsent violations with sequenced evidence (`SendSuppressed`, EE §9.2). Never suppress an already handed-off request.
  2. For resting orders violating a new tick/lot/filter rule: retain **only** under verified venue grandfathering and current risk approval; otherwise issue authenticated cancellation where supported, reconcile any venue purge/fill, and gate conflicting new exposure. **Never** silently reprice a resting order or infer terminal cancellation from a metadata change (Fixture 5).
  3. Recompute leverage, permissions and portfolio headroom separately; apply AC §§6.3–6.4 to any required risk reduction.
- **Past-obligation corrections:** Classify reference corrections by economic dependency under AC §5.5 and EE §9.5. Independent functional-currency changes require full reversal and repost. For dependent corrections, recompute dependency closure from the latest verified ledger checkpoint strictly preceding the earliest affected event, append deltas at current `engine_seq`, keep as-observed history intact. Checkpoint state (`EngineCheckpoint`) pins starting root, applied commit chain/root, consumed `visibility_ordinal`, staged revisions, active latches and current version bindings.

---

## 5. Economic specifications, trading projections and exact arithmetic

### 5.1 Separating economic terms from venue and route trading rules

**Converged (`R08`).** Pure economic lookup (`InstrumentSpec`) must succeed without an executable route (supporting valuation, settlement, delisted reconciliation and multi-venue research). Trading admission requires a composed, versioned `TradingSpec` resolving every applicable venue, broker and route constraint (solving IBKR per-exchange `marketRuleIds` and multi-venue US equity calendars — R6).

Reference-only indices resolve through their registry identity, feed bindings and fixing rules, without a fictitious AC payoff tuple. Likewise an execution-only combo binds its `ComboSpec` to its quoted market and qualified leg specs. Use the existing `Contract` role for the quoted spread ID with `ComboSpec` marking it execution-only. For combos, only legs enter the AC matrix and custody. The route projection below shows one market. Resolve the complete applicable set for a multi-market route under its documented policy (§5.3).

```rust
pub struct InstrumentSpec {
    pub instrument_id: InstrumentId,
    pub role: InstrumentRole,                        // Contract | ConversionPair | ReferenceIndex
    pub security_id: Option<SecurityId>,
    pub asset_class: AssetClass,                     // Equity | Future | Option | Perp | Spot | Fx
    pub clearing_scope: ClearingScope,               // Depository / clearinghouse / venue-network-dex
    pub base_asset: Option<AssetId>,                 // Spot/FX base or derivative underlying asset
    pub quote_ccy: AssetId,
    pub settlement_ccy: AssetId,
    pub oracle_ccy: Option<AssetId>,                 // Distinct when oracle != settlement (e.g., HL USDT oracle / USDC margin)
    pub quantity_unit: QuantityUnit,
    pub accounting_qty_scale: i8,                    // Pinned for widened accounting Qty(i128); archive scale lives on feed binding
    pub price_unit: PriceUnit,
    pub multiplier: Rational128,                     // Exact reduced num/den (den > 0)
    pub payoff_convention: PayoffConvention,         // AC §4.2
    pub variation_model: VariationModel,             // AC §4.2
    pub premium_convention: PremiumConvention,       // AC §4.2
    pub rounding_by_operation: RoundingPolicySet,    // Explicit (RoundingMode, quantum, unit) per operation
    pub settlement_calendar_id: CalendarId,
    pub settlement_lag_days: u8,                     // 0 crypto/futures variation, 1 US equities/options T+1, 2 FX T+2
    pub allows_negative_price: bool,
    pub allows_zero_price: bool,
    pub lifecycle_status: LifecycleStatus,           // Pending | Active | Halted | Delisted | Expired
    pub underlying_id: Option<InstrumentId>,
    pub expiry_ns: Option<EffectiveTsNs>,
    pub real_expiration_date: Option<NaiveDate>,     // Distinct for AM-settled options
    pub futures_spec: Option<FuturesSpec>,
    pub option_spec: Option<OptionSpec>,             // AC §4.3 + occ_root, occ_memo_id, adjustment metadata; refdata cash legs use DeliverableCash (§8.3)
}

// Venue/segment-level market rules, keyed bitemporally by (InstrumentId, TradingVenue, MarketSegment) (R02)
pub struct VenueMarketRules {
    pub instrument_id: InstrumentId,
    pub venue: TradingVenue,
    pub market_segment: MarketSegment,               // Default (primary book) or explicit segment MIC / exchange segment
    pub listing_role: ListingRole,                   // PrimaryListing | SecondaryListing | UtpTradingVenue
    pub vendor_listing_id: Option<VendorListingRef>, // Preserves Databento listing_id / exchange segment ref
    pub native_quote_ccy: AssetId,
    pub valid_price_domain: PriceDomain,             // Sign/zero/min/max domain for this venue/segment
    pub trading_calendar_id: CalendarId,
    pub tick_rule: TickRule,
    pub size_spec: OrderSizeSpec,                    // lot_step, min/max_qty, market_lot_step, min_notional, reduce_only_exempt
    pub order_kind_filters: OrderFilterSet,          // Endpoint/order-type/reference-price filters (Binance, IBKR)
    pub unit_conversion: Option<Rational128>,        // Display/quote unit conversion if native quote != canonical unit
    pub lifecycle_status: LifecycleStatus,           // Listing/venue-specific lifecycle distinct from economic InstrumentSpec
}

// Resolved point-in-time admission projection
pub struct TradingSpec {
    pub instrument: InstrumentSpec,                // Outright case. For a combo resolve ComboSpec and each leg's InstrumentSpec.
    pub market_rules: VenueMarketRules,
    pub execution_contract: ExecutionContract,
    pub route_rules: RouteRules,                     // Route-specific tick ladder (IBKR marketRuleId), lot/hours, SMART policy
    pub venue_capabilities: VenueCapabilities,
    pub account_permissions: AccountPermissions,
    pub fee_schedule: FeeScheduleRef,
    pub provenance: VersionBundle,
}
```

### 5.2 Fixed-point scales, checked math and economic validation matrix

**Converged (`R09`).**

- **Canonical `Price(i64)` at `1e9` scale (Phase 0 ceiling):** Signed `i64` at `10^9` atoms per unit represents all decimal ticks down to `1e-9` and all binary fractions down to `1/512` (`10^9 / 512 = 1_953_125`, exact) across `±9.22 × 10^9` whole units. Check exact integrality and range on every decoded price, tier origin, bound and increment. Explicitly reject `< 1e-9` precision (e.g., `1/1024`, `1.5e-9`) or range overflow with `Err(UnsupportedPricePrecision)` while preserving raw evidence. Never rescale an unsupported asset silently; a scaled venue contract (e.g., `1000PEPE`) carries its own exchange terms.
- **Separated archive vs. accounting quantity scales:** Both `i8` scale fields denote nonnegative decimal exponents. Convert other source factors exactly or reject the encoding. The corresponding factor is `10^exponent` atoms per unit, checked for representability. The immutable `archive_qty_scale` per feed/block dictionary entry (§9.1) encodes compact `Qty(i64)` in `MMB1` with proven lossless widening into pinned `accounting_qty_scale` `Qty/SignedQty(i128)` (no universal 9-decimal cap on accounting `Qty(i128)`).
- **Wide checked arithmetic:** Linear consideration in `Money(i128, AssetId)` (`1e12` scale) computes `mul_div(q_atoms × price_atoms × mult.num × 10^12, 10^accounting_qty_scale × 10^9 × mult.den)` via wide intermediate integer math (`I256` / double-width limbs), rounding strictly at the economically specified boundary per `rounding_by_operation` (AC §4.1). Signed variation uses checked wide price differences; never take an implicit absolute value of price.
- **Exhaustive 45-tuple AC §4.2 load-time validation:**
  - **Supported:** `(Spot, None, NotApplicable)`, `(CashSecurity, None, NotApplicable)`, `(LinearDerivative, DailySettlementReset, NotApplicable)`, `(LinearDerivative, ContinuousMarkToEntry, NotApplicable)`, `(Option, None, Upfront)` *(fixtures/accounting seams; execution deferred)*.
  - **Explicitly deferred (`Err(UnsupportedInstrumentEconomics)`):** `(InverseDerivative, ContinuousMarkToEntry, NotApplicable)`, `(InverseDerivative, DailySettlementReset, NotApplicable)`, `(Option, DailySettlementReset, FuturesStyle)`.
  - **Invalid by construction (`Err(InvalidInstrumentEconomics)`):** All remaining 37 tuples. Also validate `role` consistency, `OptionSpec` (`Physical(Single)` and non-empty `Physical(Basket)` both valid, `Cash` with `reference_price_rule`, valid `reference_underlying_id`, `expiry_ns.is_some()`), and `ComboSpec` (`>= 2` resolved legs present in snapshot, validated separately from the matrix). Unsupported instruments may retain raw source evidence without becoming bookable.

### 5.3 Exact integer `TickRule` and filter validation

**Converged (`R10`).** Zero floating-point arithmetic in `is_valid_price`, directional `round_price(p, Floor | Ceiling)`, or size/notional checks. Never auto-round inbound market data or submitted orders; reported averages and special off-grid prints are not constrained by order-entry ticks.

```rust
pub enum TickRule {
    Fixed { tick_size: Price, origin: Price },
    PriceLadder { tiers: Vec<TickTier> },            // Sorted disjoint half-open [min_price, next_min_price), explicit origin + positive step per tier
    SigFigAndMaxDecimals {
        max_sig_figs: u8,                            // 5 on Hyperliquid
        max_decimals: u8,                            // 6 - sz_decimals (perp), 8 - sz_decimals (spot)
        allow_all_integers: bool,                    // true on Hyperliquid
    },
}
```

- **Ladder validation & cross-band search:** Check Euclidean remainder `(p - origin) % step == 0` within the tier containing `p`. For directional quote rounding (`Floor` for bids, `Ceiling` for asks), search adjacent tiers when rounding crosses a band boundary (e.g., ask `0.9995` in `< 1.00` tier rounds up to the first legal price in `>= 1.00` tier, honoring that tier's origin — Fixture 7). Validate jointly against all applicable venue and route grids (`SMART` uses its documented broker policy rather than blindly intersecting every downstream exchange). Return an explicit error if no legal price exists within the domain.
- **Hyperliquid integer + sig-fig joint rounding:** Strip redundant fractional zeros; require lot multiples of `10^-szDecimals`; validate non-integers against both `<= 5` significant digits and `<= max_decimals`, while accepting all integers when `allow_all_integers == true`. Directional rounding searches the integer grid and 5-sig-fig decimal grid **jointly** (`100000.1` rounds down to `100000.0` and up to `100001.0`, never `100010.0` — Fixture 7).
- **Binance filters:** Enforce endpoint- and order-type-specific `PRICE_FILTER`, `LOT_SIZE`, `MARKET_LOT_SIZE`, notional filters and reference-price windows. Unknown required reference prices, stale filter bands, or unrecognized material filters fail admission explicitly.

---

## 6. Account, ownership, margin-group and self-match tables

**Converged core with Rev 0.3 matching scope (`R11`).** All tables below are bitemporal, governed by the same consumed view cut (§4.1), and access-restricted on private hosts (never leaked into public raw archives or unentitled snapshots):

- **`ExternalAccountBindings`:** `(Venue, Environment, external_account_key) → AccountId`. Paper/testnet strings never collide with live accounts.
- **`LegalEntities` & `LegalEntityId` lock:** `LegalEntityId → { functional_ccy: AssetId, jurisdiction }` (single `functional_ccy` per entity for Phase 0 per AC §5.3). Reassignment of `AccountId → LegalEntityId` is prohibited while any nonzero cash or asset balance, open position, working/ambiguous order, unsettled obligation (`T+1`/`T+2`, unsettled variation, pending dividend/CIL) or late-fill retention window remains active (distinct from `active_owner` reassignment below).
- **`Accounts` & ownership fencing:** `AccountId → { legal_entity_id, venue, environment, segments: Vec<AccountSegment>, active_owner, approved_strategies, status }`. Separate physical account/vault/subaccount from signer key, API key and TWS client ID. Require one verified active owner before admitting new risk; ownership reassignment (`active_owner: StrategyId`) requires fencing the prior owner and reconciling open orders, fills, positions and balances before enabling the successor (AC §3.3).
- **`MarginGroupMemberships`:** `(AccountId, AccountSegment, MarginGroupPurpose::{InitialMargin | MaintenanceMargin | Liquidation}, rule_scope) → { MarginGroupId, source, version, coverage_semantics }`. Distinguish unified coverage from sub-segments and inclusive master balances from additive balances (Fixture 8: two `$50k` children inside one `$100k` master contribute `$100k` NAV, never `$200k`).
- **`PortfolioMemberships`:** Strictly analytical (`analytical_only = true`); never grants collateral offsets.
- **Attribution lineage:** Every order-related fill, cancel and adjustment binds to the original order's `AccountId` and AC §3.2 `Attribution`; a later strategy reassignment never relabels a delayed fill (Fixture 8). Unknown physical broker activity posts under `Attribution::UnresolvedForeign` and halts affected new risk.
- **`SelfMatchPreventionBindings` & multi-process unproven-SMP startup/admission gate (`R11`):** Map `(LegalEntityId, Venue, MatchingDomain, Option<ProductRootId>) → { smp_id, smp_mode, eligible_accounts_and_routes, proof_of_coverage }`. Separate `AccountId`s or an unverified entity-level SMP ID never prove protection (AC §3.3).
  - **Overlap follows possible matches.** Within a legal entity (and across accounts in any broader required common-control group), expand each authorization through all reachable venues, segments, routes including `SMART`, products, spread legs and venue-supported implied or cross-product matching paths. Include pending, resting and ambiguous orders until reconciled terminal, even after a scope shrinks or a process stops. Distinct order IDs, roots, spread names or local domain labels cannot prove disjointness. Permit independent scopes such as ES-only and NQ-only when there is evidence of no common matching path. Treat unknown reachability as potential overlap.
  - **Multi-process enforcement.** Validate a single authoritative set of concurrent grants before startup and serialize conflicting grant changes (a fixed approved allocation suffices for Mode A). Recheck on any relevant update or activation, at admission and at EE §9.2 release. Fence stale grants before enabling replacements. For potential overlap require verified native SMP covering the actual accounts, instructions and matching paths, or proven serialized crossing exclusion across them. A margin arbiter alone proves no such exclusion. If coverage or grant validity is unproven, block affected concurrent trading (`Err(UnprovenSelfMatchProtection)`), preserve cancels and reconcile outstanding exposure. In one owner, exclude unprotected crosses against all executable orders. Qualify external manual access separately (§11, AC §9).

---

## 7. Trading calendars, settlement calendars, `BarSpec` and observed `MarketStatus`

### 7.1 Precompiled UTC interval tables and coverage horizon

**Coverage policy retained (`R12`).** Runtime OS `tzdata` calls are prohibited in deterministic crates. The offline snapshot builder compiles dated rules, pinned IANA `tzdb` version, holidays, early closes and exchange notices into sorted, disjoint half-open UTC nanosecond intervals per `CalendarId` (partitioned by `(CalendarId, utc_year_month)` with transparent cross-boundary stitching of uniform spans per §4.1 so sessions crossing `00:00 UTC` on month-end never split logically):

```rust
pub struct SessionInterval {
    pub session_id: SessionId,                // Stable across UTC partition-bucket splits (§4.1)
    pub start_utc_ns: EffectiveTsNs,          // inclusive logical phase start before storage clipping
    pub end_utc_ns: EffectiveTsNs,            // exclusive logical phase end before storage clipping
    pub scheduled_phase: ScheduledPhase,      // Closed | PreOpen | OpenAuction | ContinuousRth | CloseAuction | ContinuousEth | AlwaysOpen
    pub trade_date: NaiveDate,                // Authoritative clearing trade date
    pub clearing_cycle: ClearingCycleId,      // Links to AC §5.3
    pub is_early_close: bool,
    pub permissions: SessionPermissions,
    pub source_version: VersionRef,
}
```

- **Four distinct calendar domains:** Keep `TradingCalendar`, `SettlementCalendar`, `BrokerAccessCalendar` and `FundingCalendar` separate. US bank holidays (e.g., Columbus Day, Veterans Day) keep equity `TradingCalendar` open while advancing `SettlementCalendar` `T+1` dates. Ambiguous DST folds or nonexistent local times fail build without explicit resolution. For ad-hoc closures preserve announcement time separately from observer availability (§4.1). An announcement at 10 received at 14 cannot gate that observer at 10.
- **Venue templates:**
  - *Crypto `AlwaysOpen`:* Continuous trading subject to scheduled maintenance, lifecycle and observed status; UTC bar boundaries confer no clearing authority.
  - *US equities:* Pre, auction, core (`09:30–16:00 America/New_York`), post and early-close/holiday intervals per market; route eligibility intersects exchange, broker and instruction calendars (Fixture 9).
  - *CME Globex (e.g., ES):* `17:00 America/Chicago` open rolls `trade_date` to the next designated clearing trade date `D` through `16:00 CT` of `D` (with `16:00–17:00 CT` maintenance and explicit holiday/expiry overrides). Official `15:00 CT` settlement publication does **not** roll `trade_date` or close the cycle (AC Fixture 8, Fixture 10).
- **Coverage horizon & fail-closed exhaustion:** Compile the full historical run range plus warmup, lookbacks, drain, settlement (`T+1`/`T+2`) and lifecycle dependencies. For live snapshots, target **24 months forward** where supported, emit a refresh alert when remaining certified coverage falls below `longest_forward_dependency + 30 days`, and install extensions via sequenced `ReferenceDataUpdate`. Distinguish projected schedules from verified coverage. Preflight every required dependency horizon: reject strict historical runs with missing coverage; in live operation, block affected admissions **before** an order can outlive certified coverage while keeping cancels, fills and unresolved obligations active. Never silently fall back to algorithmic recurrence beyond compiled coverage.

### 7.2 Sparse-evidence fail-closed gate

**Converged (`R13`).** Authoritative holiday `trade_date` requires dated exchange/clearinghouse product-group schedules corroborated post-trade by clearing reports. When only historical `StatusMsg` and date-precision `expiration` exist (no dated clearing schedule or intraday expiry time), the following **must** return `Unavailable` (fail-closed):

- Authoritative holiday `trade_date` and `DailySettlementReset` cycle assignment.
- Opening any physically delivered (or `settlement_kind == Unknown`) future.
- All intraday trading on the expiration date itself (e.g., ES expires `08:30 CT`, not `16:00 CT`).
- Scheduled rank-1/2 transitions, session-anchored `BarSpec`, and scheduled-break `StaleFeed` suppression.

Lossless capture, decoding, observed-status tracking and explicitly non-qualified UTC-bar research strictly before `expiry_date − safety_margin` remain permitted.

### 7.3 Observed `MarketStatus` composition and 6-axis eligibility

**Converged.** Scheduled calendar transitions fire deterministically at EE §5.3 rank 1 (engine) and rank 2 (venue). Unscheduled `MarketStatus(scope, reason, sequence, effective, observed, trading, quoting, auction, bands, ssr, provenance)` enters venue truth at rank 2 (hard status subrank ahead of venue tie policies) and reaches the engine at rank 5 upon public delivery (or rank 4 on definitive private reject — EE Fixture 8, Fixture 10).

- Scheduled `Closed` dominates; unscheduled `Halted` overrides `Open`/`Pre`/`Post`/`Auction`; independent restrictions remain active until each explicitly clears; `SSR` is tracked orthogonally.
- Scheduled closure suppresses expected market-trade silence without masking independent transport drops; a new session never clears a prior book gap.
- Project EE §8.1's six independent axes (`complete`, `fresh`, `valuation_eligible`, `signal_eligible`, `tradable`, `portfolio_risk_computable`) separately with `SessionState`, `MarkQuality` and `UnavailableInstrumentPolicy`.

### 7.4 Session-aware `BarSpec`

**Converged.** `BarSpec` binds `clock: Utc | ExchangeSessionRth | ExchangeSessionEth | TradeDateDaily | Volume | Dollar`, calendar/trade-date version, origin, interval/threshold and units, source stream, trade-condition mask, `AuctionInclusionPolicy::{ExcludeAuctions | SeparateAuctionRecord | IncludeInSessionBar}`, break/partial/empty policies, completion, lateness and EE §8.3 cutoff.

- Time bars use half-open `[start, end)`, split at breaks, retain labeled partials, emit explicit empty status without fabricated OHLC, and close on timers even during silence.
- Event bars (`Volume`, `Dollar`) consume whole qualifying prints, include the crossing print once and reset to zero (with explicit break carry/reset policy); `Dollar` requires an explicit nonnegative value convention and currency.
- Membership follows event time; decision eligibility follows consumed state; late prints may revise offline analytics only. Closing auctions remain separately identifiable from continuous close prints (EE Fixture 17, Fixture 9).

---

## 8. Corporate actions, options lifecycle, short borrow and futures rolls

### 8.1 Raw execution history vs. isolated research series (`SeriesId`)

**Converged.** Capture, `MMB1`, books, OMS, simulator and `mm-accounting` operate **strictly on raw traded `InstrumentId`s, quantities and prices**. Adjusted price series and continuous futures series carry a distinct `SeriesId` type rejected at compile time by execution and accounting interfaces.

- **Causal PIT `AdjustmentProjection`:** For raw observation time `t` and decision anchor `a` at the observer's consumed cut, compose accepted deduplicated adjustment events visible at that cut with effective boundary `e` satisfying `t < e <= a`, anchored so `factor(a) == 1.0`. A split announced yesterday effective at `09:30` today leaves yesterday's `100` unchanged at `09:00` and projects it to `50` at `09:30` (never relying on `ex_date` alone). A later restatement may update a current signal's historical window, never a prior decision's inputs.

### 8.2 Equities corporate actions and short-locate / borrow

**Converged.**

- **Action schema & deduplication:** Bitemporal records keyed by stable `ca_event_id` and component, with `revision` as lineage metadata (§4.1), storing vendor event/record IDs, revision semantics, cancellation, scope, old/new IDs and aliases, announcement, effective instant, `ex_date`/`record_date`/`pay_date`, eligibility rule, rational split ratios, gross amounts/currency, tax jurisdiction/rate evidence, basis allocation and cash-in-lieu (CIL) terms. Reconcile duplicate listing-level vendor records into one economic entitlement per `(AccountId, InstrumentId, ca_event_id, component)` (Fixture 6).
- **Splits:** Scale custody exactly by `new/old`; preserve aggregate basis until fractional disposal; track unpaid fractions explicitly until CIL settles (never dropping fractional basis — Fixture 11). Cancel/reconcile resting orders and reseed invalidated books.
- **Dividends:** Recognize gross receivable on `ex_date` under the applicable settlement/due-bill rule, confirm record-date population, settle net cash + withholding tax at `pay_date` (shorts owe payments), and reconcile estimated amounts to actuals. Independent functional-currency restatements use reversal/repost; eligibility-changing busts use AC §5.5 dependent replay (Fixture 6).
- **Short borrow & locates:** Separate bitemporal `ShortBorrowInfo` (indicative rate, currency, day-count basis, availability, SSR observation) from `ShortLocate` (account, route, lender, proof ID, approved quantity, expiry, recall status). Open/used locate quantity is reserved risk state; actual borrow charges post as `Attribution::AccountLevel(BorrowFee)`. An indicative rate quote never authorizes a short sale.

### 8.3 Deferred options lifecycle seams and multi-leg combos

**Converged on identity, combos and delayed-CIL deferral (`R14`, Option A).**

- **Same `InstrumentId` vs. new `InstrumentId` rule (resolving `A-Q04`):**
  - Keep the **same `InstrumentId`** (appending a new bitemporal terms version) **iff** every existing open contract continues one-for-one as one continuous clearing obligation with no multi-ID merge (e.g., OCC spinoff adjustment `7001: XYZ 50C → XYZ1 50C` with basket deliverable; bitemporal `InstrumentSpec` versions also capture one-for-one strike changes in `OptionSpec.strike`). Close `7001`'s old `"XYZ 50C"` alias span at `T_adj` and open `"XYZ1 50C"` at `T_adj`.
  - Mint a **new `InstrumentId`** (`7002`) whenever a coexisting non-fungible contract is listed (e.g., newly issued standard `XYZ 50C` at identical expiry and strike — long `1` of `7001` and short `1` of `7002` must **never** net), or a symbol is recycled for a distinct issue. For a non-one-for-one split or merger, transfer units and basis explicitly via `CorporateActionEvent` to verified successor IDs. Reuse an existing fungible successor and mint only genuinely new obligations.
- **Assignment, AM settlement & combos:** Support `OptionSettlement::Physical(Single | Basket)` and `OptionSettlement::Cash` (AC §4.3), including standard single-deliverable exercise/covered assignment, partially covered/naked short assignment crossing zero (AC §5.4), `T+1` morning delayed OCC assignment notices (`effective_ts = T`, `observed_ts = T+1` → AC §5.5 dependent recomputation), and AM-settled index fixing lag (`real_expiration_date` + `SettlementFixingPending` between Thursday last-trade and Friday official SOQ fixing). Native exchange spreads (`ComboSpec`, e.g., CME `MLEG`) carry ordered signed leg ratios and quote conventions, while `mm-accounting` **always** posts individual physical leg fills linked by `(parent_order_id, combo_exec_id, leg_index)` — never synthetic combo custody.
- **Unknown / delayed OCC cash-in-lieu (CIL) at exercise (`R14`, Option A settled for Phase 0):**
  - `mm-refdata` represents cash deliverable legs honestly as `DeliverableCash::Known(Money) | PendingMemo { occ_memo_ref }` rather than coercing an unknown CIL to `Money(0)` or leaking a future final amount beside a pending flag. Only `DeliverableCash::Known(Money)` projects into AC §4.3 `DeliverableLeg::Cash(Money)` for automatic atomic posting.
  - Because accepted AC Rev 0.4 §4.3/§5.3 defines only complete atomic exercise postings and Phase 0 defers options execution, **defer automatic final posting of an incomplete delayed-CIL exercise in Phase 0**: preserve raw broker exercise/delivery evidence, record known security legs and the unresolved cash claim in durable unresolved-obligation / reconciliation state, **gate dependent risk** on affected instruments and account (preventing unverified disposal or spending against unfinalized deliverables), and apply the single verified atomic exercise posting once the final OCC memo arrives (using AC §5.5 dependent recomputation if an authorized manual/external disposal intervened).
  - *Escalation trigger before enabling live options:* Before permitting live trading on adjusted options subject to delayed CIL, an explicit Accounting specification amendment (AC Rev 0.5+) must decide whether to add provisional-basis booking (`PendingCashInLieu` + AC §5.5 recomputation) or retain reconciled hold-until-memo handling.

### 8.4 Futures rolls and physical-delivery gates

**Prior-session statistics and delivery controls (`R15`).**

- **Physical-delivery flat gate:** `FuturesSpec` carries `product_root`, `full_maturity`, `last_trade_ns`, `settlement_kind: CashSettled | PhysicalDelivery`, `first_notice_ns` (side-specific where applicable), `delivery_window`, `broker_closeout_cutoff_ns` and `clearing_calendar_id`. For physically delivered futures, compute `flat_deadline` by subtracting `firm_safety_buffer` in **open trading time** (stepping backward across continuous exit windows common to the exchange and qualified broker route and skipping scheduled breaks, maintenance and holidays — never raw wall-clock subtraction that could land inside a closed interval) from `min(exchange_notice_hazard_ns, last_trade_ns, broker_closeout_cutoff_ns)`. Missing hazard, closeout or exit-window coverage blocks opening (`MissingDeliveryExitEvidence`). Stop new risk-increasing entries earlier (`no_new_risk_after_ns < flat_deadline`), apply AC §6.4 even to nominal closing sells (preventing two concurrent sells from flipping short), never infer flat from a timer, and escalate until reconciled flat including working exposure. Recheck the exit plan when access changes or a halt interrupts the buffer. Never push the hazard later because trading was unavailable. Cash-settled futures declare physical delivery fields inapplicable and enforce their own expiry/settlement controls.
- **Causal roll schedules (`ContinuousSeriesSpec`):** Record `old_id`, `new_id`, rule (`CalendarDaysBeforeExpiry`, `CalendarDaysBeforeFnd`, `PriorSessionVolumeCross`, `PriorSessionOpenInterestCross`), evidence window, cutoff, explicit `stats_eligibility: FinalStatisticsOnly | PreliminaryOrFinal` (R3), deterministic tie-breaking (e.g., tie stays in `old_id`) and missing-data policy (`HoldPrior | Escalate`), decision time, activation time and raw price pair. Volume/OI rolls consume **strictly prior completed session statistics** matching `stats_eligibility` consumed by the decision's sequenced cutoff under EE §8.3. Resolve the current revision at that cut for each leg in the same prior session. Treat withdrawn or ineligible results as missing. Never use the still-forming session or rewrite an earlier roll decision. Back-adjustment (additive `new − old` or positive-domain ratio) lives strictly on `SeriesId` and never generates fills or variation. Broker-legged rolls must evaluate worst-case `buy-new-first` gross exposure spikes and preserve unhedged `old_id` physical-notice urgency until the old leg actually fills; native CME `MLEG` spreads book physical outright leg fills linked by `(parent_order_id, combo_exec_id, leg_index)` and pair all expected legs before clearing reconciliation state (Fixture 13).

---

## 9. Interface with Component 4 (`MMB1`, hot-add and rebuild)

### 9.1 Self-describing `MMB1` block dictionaries

**Converged (`R16`).** `InstrumentId(0)` is **forbidden** in canonical normalized `MMB1` market rows. Bind registry lineage and the source descriptor in the block or verified segment. Every sealed `MMB1` block carries a per-block dictionary interned in captured first-occurrence order by the full tuple:

```text
local_id: u32 -> (
    instrument_id: InstrumentId,         // Always non-zero canonical ID
    feed_instrument_id: FeedInstrumentId,
    mapping_version: VersionRef,
    encoding_version: u16,
    quantity_unit: QuantityUnit,
    archive_qty_scale: i8,               // Immutable per entry; never inferred from "current" spec
    definition_digest: [u8; 32],
)
```

- Multiple dictionary entries in one block may map to the same `InstrumentId` (e.g., across a mapping or encoding-scale transition). A scale or mapping change creates a new local entry or seals a new block at a safe boundary; an incompatible change mid-event invalidates event assembly.
- Retain native locator, publisher, mapping epoch, venue/capture sequences, row ordinal, all raw clock fields with presence flags and `colo_id`, transport frame, completion flag (`F_LAST`) and explicit packet/group identity.
- Component 4 must cover dictionary, payload and index under integrity checksums, expose `(min/max ts_exch_ns, min/max ts_recv_ns, exch_ts_presence_mask, discontinuity_count)` outside compressed payloads (EE §7.4), reject corrupt dictionaries, recover only verified contiguous prefixes, and handle incomplete cross-block groups explicitly.

### 9.2 Unknown symbols, hot-add and recorder-ahead-of-consumer

**Converged (`R17`).**

- **Raw preservation & quarantine:** Always write raw bytes (`.raw.zst` / `.dbn.zst` + local timing/framing sidecar) before normalization. On an unknown symbol/ID, index the source row in a quarantine index by `(raw_digest, frame, stream, epoch, sequence, row_ordinal, quarantine_reason)` and emit a receive/sequence-anchored `Discontinuity` outside the canonical instrument dictionary. Invalidate dependent groups; unrelated symbols continue only if stream independence and continuity are proven. Never crash-loop unrelated capture or fabricate `InstrumentId(0)` market rows.
- **Verified hot-add:** Installs the new mapping and definition atomically, publishes `ReferenceDataUpdate` to each consumer on its own clock, and requires continuity evidence or a fresh book seed before admitting the instrument.
- **Recorder ahead of consumer (resolving `A-Q03`):** If the recorder installs mapping `v2` for `InstrumentId(B)` at `t = 10` and writes a valid packet at `t = 11`, a consumer whose `consumed_commit_prefix` does not receive `v2` until `t = 14` **must not** observe `InstrumentId(B)` at `t = 12` or buffer the `t = 11` packet for retroactive execution at `t = 14`. The consumer admission gate suppresses decoded exposure, journals an opaque `MappingNotYetKnownToConsumer` discontinuity anchored on `(stream, recv_ts, stream_seq)`, installs `v2` at `t = 14`, and resumes only on verified continuity or a fresh seed at `t = 15`. A second consumer that already holds `v2` at `t = 12` may consume the packet normally. Live normalized market inputs stay inline in `MMJ1` per EE §9.2.

### 9.3 Two rebuild modes (`mm-rebuild-mmb`)

**Converged (`R17`).** Separate two operations that carry different semantics and manifests:

1. **`ExactTapeRebuild` (original reconstruction):** Replays pinned raw archives (`.raw.zst` / native `.dbn.zst` + local timing/framing sidecar + recorder-disposition tape recording `(raw_locator, recv_ts, capture_seq, active_refdata_root, active_commit_ordinal, disposition, normalized_output_range?)`, seal triggers including quiet timers, decoder version and gap decisions). Require the referenced roots and update payloads or report unavailable. Verify complete source accounting and identical dictionaries, dispositions, normalized payloads and packet boundaries (compressed byte equality additionally requires pinned framing, padding and codec settings). Never substitutes for `MMJ1` live consumer order.
2. **`UpgradedSnapshotRebuild` (corrected normalization):** Rebuilds pinned raw archives against a newer verified snapshot (`S2`) that proves dated mapping and encoding-scale coverage for the earlier interval (e.g., promoting previously quarantined hot-added symbols). Emits a **distinct manifest** linking `repaired_from_manifest_sha256` and `S2`'s `snapshot_sha256`, preserving the original `S1` archive intact. Never replaces the original session journal; historical simulations on the repaired archive still enforce per-observer availability cuts.

---

## 10. Worked fixtures

All fixtures below are proposed acceptance tests with synthetic IDs, rules, times and money unless explicitly attributed. Fixtures 1–15 cover Component 3 unit/contract invariants; Fixture 16 defines the post-Component-4 offline integration checkpoint.

### 10.1 Identity, minting and venue bindings

#### Fixture 1 — Deterministic batch minting, backfill, rename and ticker reuse (`A-X01`)
- **Initial state:** Empty `identity_registry`.
- **Ordered inputs:** Batch 1 admits CME ES maturities `2016-12` and `2026-12` plus equity Issue 1 (ticker `Q`) and Issue 2 (ticker `S`). Batch 2 backfills ES `1999-12`. Later, Issue 1 renames `Q → R` on adjacent half-open intervals `[t0, t1)` / `[t1, ∞)`; after gap `[t1, t2)`, Issue 2 takes ticker `Q` at `[t2, ∞)`.
- **Expected:** All `24` (`4!`) input permutations of Batch 1 assign identical IDs `{1, 2, 3, 4}`. Batch 2 assigns `5` without renumbering `{1..4}`. Issue 1 keeps its `InstrumentId` across `Q → R`; between `t1` and `t2`, lookup of `Q` returns `Missing`; at `t2`, `Q` resolves to Issue 2. Undated `"ESZ6"` fails lookup.

#### Fixture 2 — Multi-publisher US equity join (`BRK.B`/`BRK B`/`BRKB`), IBKR qualification, cross-border non-fungibility and decade ES collision (`A-X02`, `N-X01`, `N-X02`)
- **Initial state:** Canonical `InstrumentId(5001)` (`SecurityId(9001)`, CUSIP `084670702`, DTCC `USD`). Simultaneous bindings: `EQUS.MINI` (`"BRK.B"`), `XNAS.ITCH` (`"BRK.B"`), `XNYS.PILLAR` (`"BRK B"`, with `nasdaq_symbol = "BRKB"`), all corroborated by active dated share-class anchor + primary listing `XNYS` + `USD`/DTCC. Separate `SHOP` NYSE (`USD`/DTCC, `5003`) and TSX (`CAD`/CDS, `5004`) share `SecurityId(9003)`. Separate `ESZ6` `2016-12` (`10042`) and `2026-12` (`20089`).
- **Ordered inputs:** (1) Quotes arrive on `XNYS.PILLAR` and `XNAS.ITCH`; (2) IBKR `reqContractDetails` returns 2 candidates before `contractDetailsEnd`, only 1 matching all terms; (3) Buy `100` `5001` via `SMART` (filled `ARCA` @ `450.04`), sell `100` via `SMART` (filled `NASDAQ` @ `450.14`); (4) Punctuation-only join candidate with conflicting class anchor arrives; (5) `mm-rebuild-mmb` processes `2016-11-15` and `2026-11-15` `GLBX.MDP3` `"ESZ6"` files.
- **Expected:** Three distinct `FeedInstrumentId` books (aggregate never added to direct depth); one custody position netting to `0` shares and `RealizedTradingPnL = -$10.00` (`+$10` gain); conflicting-class candidate quarantined; if 2 IBKR candidates survive, route stays blocked; `5003` and `5004` never net; `2016` and `2026` `"ESZ6"` resolve to `10042` and `20089` respectively. Also verify `FB → META` rename closes `+50 @ 195` against `-50 @ 190` cleanly (`qty = 0`, realized `-$250`, ledger debit `+250`) with adjacent half-open spans (no gap).
- **Segment control.** For one fungible instrument on one venue, regular and block segments have separate rules. An unqualified segment fails. Two simultaneous, indistinguishable quote lines within the regular segment block that binding pending disambiguation. A missing required FX input cannot default to parity.

#### Fixture 3 — Hyperliquid wire indices and Binance market namespaces (`A-X03`)
- **Initial state:** Synthetic HL network with default perp index `0`, builder DEX `1` perp index `0`, and spot pair at array position `0` declaring `pair.index = 7`. Separately Binance lists `BTCUSDT` on both Spot and USDⓈ-M.
- **Expected:** HL wire indices resolve to `0`, `110000`, and `10007` (catching array-position bug `10000`). Binance Spot posts `Unit::Asset` (`BTC`/`USDT`) while USDⓈ-M posts `Unit::Contract` under a distinct `InstrumentId`.

### 10.2 Bitemporal cuts, restatements and intraday rule changes

#### Fixture 4 — Six bitemporal cuts: moved boundary, withdrawal and same-time ordinal (`A-X04`, Astra R2 808-cut test)
- **Timeline (ms):** Start with `A` on `[0, 100)` at `(known=1, ord=1)`. At `(10, 3)` split to `A` on `[0, 20)` and `B` on `[20, 100)`. At `(30, 7)` move split to `25`: `A` on `[0, 25)` and `B` on `[25, 100)`. At `(31, 9)` withdraw `[40, 100)`: `A` on `[0, 25)`, `B` on `[25, 40)`, `Withdrawn` on `[40, 100)`.
- **Required outcomes (including exact returned `span_bounds`):**

| Effective | Consumed cut `(known, ord)` | Expected value | Expected `span_bounds` | Failure caught |
| ---: | --- | --- | --- | --- |
| 20 | `(10, 2)` | `A` | `[0, 100)` | Timestamp-only lookup leaks `B` one group early |
| 20 | `(10, 3)` | `B` | `[20, 100)` | Same-time ordinal transition missed |
| 24 | `(30, 6)` | `B` | `[20, 100)` | Timestamp-only lookup leaks `A` early |
| 24 | `(30, 7)` | `A` | `[0, 25)` | Missing boundary restoration leaves stale `B` |
| 30 | `(31, 9)` | `B` | `[25, 40)` | Naive row patch returns stale `[20, 100)` bounds |
| 40 | `(31, 9)` | `Withdrawn` | `[40, 100)` | Effective-first fallthrough resurrects `B` |

**Partition control (UTC, synthetic).** At cut `(10, 2)` one continuous interval spans Mar 31 22:00 to Apr 1 02:00. Both sides of midnight return those full bounds and the same evidence. An unrelated April replacement at `(10, 3)` advances the stitched version on both sides without changing the evidence. At `(10, 4)` shorten the interval to end **at** midnight and start a restricted phase with the same `session_id` there. The last March nanosecond now reports the shortened bounds. Midnight returns only the restricted phase. An April-only edit leaving old March bounds fails validation. A withdrawal of the April portion leaves no April continuation. Earlier cuts are unchanged.

#### Fixture 5 — Intraday tick change tying a strategy timer & resting-order race (`A-X05`, `N-Q4`)
- **Inputs:** Tick changes `.01 → .05` effective `100 ms`, learned at `104 ms`. A resting bid for `10` at `10.02` is open; at `101 ms` strategy submits a new `10.02` order (arrives venue `102 ms`). No definitive private rule notice arrives earlier. At `104 ms` the independent simulated public `ReferenceDataUpdate` (rank 5) ties a strategy timer (rank 6).
- **Expected:** With independent venue evidence, venue rejects the `101 ms` order at `102 ms`. At `104 ms` rank 5 installs `.05` before rank 6 timer runs; any pending unreleased `10.02` order is rechecked and suppressed (`SendSuppressed`). The resting `10.02` order is **not** silently repriced; absent verified grandfathering, engine issues cancel; if `4` fill before cancel confirmation, ledger books `4` once and reserves `6` until confirmed terminal. Variant: if announced at `90 ms`, gate from `100 ms` even during timer backlog.

#### Fixture 6 — Bitemporal dividend restatement and duplicate listing records (`N-X03`, `A-X11`)
- **Inputs (strictly ordered `T1 < T2 < T3 < T_sell < T5 < T6`):** Account holds `100` eligible shares (`USD`). At `T1`, two listing feeds both report `CA-77 rev=0` (`$1.00/share`, `ex_date = T3` [NYSE open `2026-03-10T13:30:00Z` / `09:30 EDT`], `pay_date = T5`). At `T2`, strategy queries `(effective = T3, known = T2)` and `(effective = T2, known = T2)`. At `T_sell` (after `T3`, before `T5`), account sells all `100` shares. At `T5`, dividend pays with `15%` withholding. At `T6` (post-pay), `CA-77 rev=1` revises gross amount to `$1.20/share` with unchanged population and tax rate.
- **Expected:** Duplicate listing records deduplicate to **one** `$100` receivable at `T3` (`Dr UnsettledReceivable +100 / Cr DividendIncome -100`), settling to `$85` cash + `$15` withholding tax at `T5`. Query at `T2` sees `$1.00` for `effective = T3` (and `Missing` for `effective = T2`), yielding identical decision prefixes through `T5` whether the snapshot was built before or after `T6`. Assume USD functional currency, independent amount-only corrections and confirmed payment adjustments. Full reversal and repost at `T6` net to `+$17` cash + `+$3` tax against `Cr DividendIncome -20` (`+$20` gross income) after confirmation without rewinding `T2` decisions.
- **Variants:** (a) Pre-pay revision at `T4` (`T3 < T4 < T5`) nets to a receivable increase of `+$20` (`Cr DividendIncome -20`) at `T4` and pays `$102` cash + `$18` tax once against `-$120` receivable at `T5`; (b) a trade bust altering `T3` share eligibility triggers AC §5.5 dependent replay from before the affected acquisition.

### 10.3 Precision, accounts, calendars and lifecycle

#### Fixture 7 — Exact integer `TickRule`, two-route IBKR rules, Binance filters and wide math (`A-X06`, `N-X04`, Astra R2)
- **Test cases:**
  1. Synthetic ladder: `[0, 1)` step `.001` origin `0`; `[1, ∞)` step `.05` origin `0`. Ask target `.9995` rounds up across band to `1.00`; `1.01` is invalid. Variant with upper-band origin `1.01`: ask `.9995` rounds up to `1.01`.
  2. HL `BTC-PERP` (`szDecimals = 5`, `max_sig_figs = 5`, `max_decimals = 1`, `allow_all_integers = true`): `100000.1` is **invalid**, rounds down to `100000.0` and up to `100001.0` (not `100010.0`); `100001.0` and `123456.0` are **valid**; `9999.9` is **valid**. With `szDecimals = 3`: `12345.6` invalid, `.0001` invalid, size `1.001` valid, `1.0001` invalid.
  3. CME `ES` (`0.25`): `5000.01` invalid (`5000.00` / `5000.25`). CME `CL` (`0.01`, `allows_negative_price = true`): `-37.63` valid; long `2` from `-5` to `-3` at synthetic `$50/pt` gains `+$200`. Synthetic US equity Rule 612 tier assignment (`< $1`: `.0001`; `>= $1`: `.005`): `0.9999` and `1.0050` valid; `1.0025` invalid (`1.0000` / `1.0050`).
  4. Two-route IBKR contract: Route A (`.01`, lot `1`) and Route B (`.05`, lot `5`). Order `1 @ 10.02` passes Route A only; `5 @ 10.05` passes both; when Route A closes early, only Route B accepts `5 @ 10.05`.
  5. Binance filter & precision checks: synthetic Binance lot `.01`, minimum notional `10` quote at price `100` → qty `.09` (`9 < 10`) fails, qty `.10` (`10 >= 10`) passes. `1/1024` and `1.5e-9` fail with `UnsupportedPricePrecision`; `1e-9 × 1e-6 × 1000` yields exactly `1` `Money` atom (`1e-12`).

#### Fixture 8 — Account hierarchy, inclusive master, multi-process SMP and late fill attribution (`A-X07`, Neon R2)
- **Inputs:** Two accounts `A`, `B` under one `LegalEntityId`, separate `InitialMargin` groups, shared `MaintenanceMargin` / `Liquidation` group, `$50k` each inside a `$100k` inclusive master. Separate live strategy processes own `A` and `B` on the same `(Venue, MatchingDomain)` without proven SMP. Reassign `A`'s owner after flat+reconciled fence, then receive a late fill from prior owner's order.
- **Expected:** Firm NAV `= $100k` (not `$200k`). Overlapping unproven-SMP trading is blocked at startup/admission (and any crossing order is blocked). Late fill books once to `A` under the original order's `Attribution`. Reusing `A`'s external account string in paper never resolves live `AccountId(A)`. The `LegalEntityId` remains locked through the late-fill window.
- **Scope controls.** Permit proven disjoint ES-only and NQ-only grants. In a synthetic venue, A can rest a sell in outright X and B can buy spread X–Y via implied matching against X and Y. Even with different product labels, block B without coverage of that path. A direct-only SMP proof fails. Verified full-path protection passes this gate. A route expansion creating the overlap fences pending release. Removing X from A's grant while its sell may still execute does not unblock B.

#### Fixture 9 — NYSE DST, early close, closing auction lag and calendar exhaustion (`A-X08`, Astra R2)
- **Inputs:** NYSE core opens `2026-03-06` and `2026-03-09` (`09:30` local); Thanksgiving `2026-11-26` closed; `2026-11-27` early close (`13:00 ET`), continuous close `100`, closing auction `103` arriving `8 ms` late. Separately, a Friday order falls inside trading coverage while its `T+1` settlement falls beyond compiled `SettlementCalendar` coverage.
- **Expected:** Opens compile to `14:30 UTC` then `13:30 UTC`; `2026-11-27` closes `18:00 UTC`; continuous close remains `100` separately from auction `103` (zero-grace auction strategy waits/skips per EE Fixture 17). Friday order is blocked at preflight because `T+1` settlement coverage is absent (`CalendarCoverageExhausted`).

#### Fixture 10 — CME Globex trade-date rollover, holiday shift, unscheduled halt and sparse-evidence gate (`A-X09`, `N-X05`, `A-Q05`)
- **Inputs:** On `D = 2026-12-08`, buy `1 ES @ 100` at `14:30 CT`; unscheduled velocity pause effective `14:40:00.000 CT` (public `StatusMsg` delivered `14:40:00.004 CT`, order submitted `14:40:00.002 CT`, reaching venue at `.003`, no authoritative private status before `.004`), verified resume + valid book restored before `15:30 CT`; `SettlementPricePublished(D, 103)` at `15:00 CT`; buy `1 ES @ 105` at `15:30 CT`; scheduled `16:00 CT` maintenance; `17:00 CT` evening open; finalize `D`. Synthetic holiday controls: **Dec 24–25, 2024** break (Wed Dec 25 `17:00 CT` / `23:00 UTC` → `trade_date = Thu 2024-12-26`, matching `A-I11`/`A-X09`) and **May 24–26, 2026** Memorial Day (`Sun 2026-05-24 17:05 CT` → `trade_date = Tue 2026-05-26`). Sparse-evidence variant: only `StatusMsg` + date-precision `expiration` provided.
- **Expected:** Venue rejects `14:40:00.002` order; engine learns halt at `14:40:00.004` (no backdating). Both fills belong to `D`: variation `+$50`, carried `qty = 2`, `basis = 103`. `16:00 CT` maintenance suppresses only expected trade silence. A definitive private halt delivered at `.0035` in a separate variant gates the engine then (EE Fixture 8). `17:00 CT` rolls `trade_date` to `D+1`. Under sparse evidence, holiday `trade_date`, cycle assignment, physical or unknown-delivery entry, expiry-day intraday trading, scheduled transitions, session bars and scheduled-break silence suppression all return `Unavailable`. Raw capture and observed status continue.

#### Fixture 11 — Equity reverse split with fractional CIL (`A-X10`)
- **Inputs:** (1) `105` shares (`$1,050` basis) undergo `1-for-5`; (2) `101` shares (`$1,010` basis) undergo `1-for-5`, later receiving `$12` cash-in-lieu for the `0.2` fraction; (3) Forward control `2-for-1` on `105` shares.
- **Expected:** (1) `21` shares, `$1,050` basis; (2) `20` shares at `$1,000` basis + `0.2` pending fraction at `$10` basis → `$12` CIL realizes `+$2` gain (`Cr RealizedTradingPnL -2`); (3) `210` shares, `$1,050` basis. Raw historical prints remain unchanged.

#### Fixture 12 — Options adjustment continuity, coexisting standard series, delayed CIL, assignment and AM fixing (`A-X12`, `N-X06`, Neon R2/R3)
- **Inputs:**
  1. Long `1` of `InstrumentId(7001)` (`XYZ 50C`, synthetic expiry, `$800` premium) adjusted 1-for-1 to `XYZ1 50C` (`100 XYZ + 25 SPIN + $125.50 USD`, strike cash `$5,000`, FMV weights `4:1`); newly issued standard `XYZ 50C` mints `InstrumentId(7002)`. Account holds `+1 7001` and `-1 7002` and exercises `7001`.
  2. Delayed-CIL variant (`R14` Option A): `XYZ1 50C` cash leg is `DeliverableCash::PendingMemo { occ_memo_ref }` at exercise `T`, then finalized at `$125.50` upon OCC memo arrival at `T+k`.
  3. Standard single-deliverable & assignment controls: (a) long standard `100 XYZ 50C` (`$800` premium, `$5,000` strike cash) exercised; (b) fully covered short `100 XYZ 50C` (`+100` shares at `$4,000` basis, `$800` premium received) assigned; (c) partially covered short assignment crossing zero: account holds `+40` shares (`$1,600` basis) and `-1` standard `50C` (`$800` premium received) assigned at `T`, noticed `T+1` morning.
  4. Cash-settled AM-settled index call (`fixing 107`, `strike 100`, `mult 100`, `premium $200`, `last_trade` Thu close, SOQ Fri open).
- **Expected:**
  1. `7001` and `7002` never net; exercising `7001` leaves `-1 7002` untouched, extinguishes `7001` (`Cr PositionCostBasis(7001) -$800.00`), delivers `+100 XYZ` (`Dr PositionCostBasis(XYZ) +$4,539.60`) + `+25 SPIN` (`Dr PositionCostBasis(SPIN) +$1,134.90`) + `Dr UnsettledReceivable +$125.50` + `Cr UnsettledPayable -$5,000.00` (`USD` sum: `+4,539.60 + 1,134.90 + 125.50 - 5,000.00 - 800.00 = 0.00`). Balance each custody change against `ExternalCounterpartyUnits` separately (`+1` option, `−100` XYZ, `−25` SPIN).
  2. At `T`, Phase 0 defers automatic final posting: raw broker evidence, known security legs and unresolved cash claim are preserved durably, dependent risk is gated, and zero premature `$125.50` receivable or unapproved provisional basis is posted; upon OCC memo arrival at `T+k`, the single verified exercise group posts cleanly via AC §5.5.
  3. (a) Standard single exercise allocates `$5,800.00` basis to `+100 XYZ`; (b) covered short assignment leaves `0` shares and realizes `+$1,800.00` (`$5,000 + $800 - $4,000`); (c) partially covered assignment decomposes across zero (AC §5.4): closes `+40` at `$2,320` (`+$720` realized) and opens `-60` short at `-$3,480` basis (`40%`/`60%` of `$5,800` effective proceeds; USD sum: `+5,000 + 800 - 1,600 - 720 - 3,480 = 0`), applied via AC §5.5 / EE §9.5 without rewinding `T` decisions.
  4. Between Thu close and Fri fixing, status is `SettlementFixingPending`; at fixing `107`, extinguish the contract and book `+$700` settlement receivable against `−$200` option basis and `−$500` realized P&L, zero index units. Cash becomes available on settlement.

#### Fixture 13 — Prior-session futures roll, broker-legged vs. native `MLEG` spread and open-time physical exit (`A-X13`, Neon R2)
- **Inputs:** Long `+2` old future. At session D close `16:00` the `PriorSessionVolumeCross` decision for D+1 lacks final statistics (`FinalStatisticsOnly`, `HoldPrior`). Final D volumes old `80`, new `120` arrive and are consumed at `16:05`. Next decision `16:55`, activation `17:00` at D+1 open. Common raw prices `100` (old) / `103` (new). Test (a) broker-legged spread where `buy 1 new` fills before `sell 1 old` (leaving `+2 old, +1 new`), (b) broker-legged where `sell 1 old` fills first (`+1 old, 0 new`), and (c) native CME `MLEG` spread emitting two leg fills under one `(parent_order_id, combo_exec_id)`. Separate physical-exit test with earlier entry stop, last trade after `15:00`, broker cutoff `14:00`, notice hazard `15:00`, `30 min` buffer in **open trading time** (with a control where a scheduled break spans `13:30–14:00`, pushing `flat_deadline` earlier to `13:00`).
- **Expected:** Hold at `16:00`, select new at `16:55`, switch `SeriesId` at `17:00` (adding `+3` only to earlier research prices, zero fills/variation). Broker-legged `buy-new-first` checks gross exposure spike (`+3`) and preserves `+2 old` physical notice hazard; sell-first retains outstanding leg risk. Each completed pair transfers one contract, so two pairs leave `0 old, +2 new`. `MLEG` books physical fills, keeps reconciliation open until both distinct legs arrive under one parent and execution, and posts zero synthetic units. Physical product blocks entries at `no_new_risk_after_ns`, requires verified flat by `13:30` (`13:00` with break), and blocks a second concurrent sell against `+1` that could flip short (AC §6.4).

### 10.4 Capture, hot-add, rebuild and post-Component-4 checkpoint

#### Fixture 14 — Unknown ID quarantine, encoding scale change, recorder-ahead-of-consumer and dual rebuild (`A-X14`, `N-X07`, Astra R2, Neon R2)
- **Inputs:** Recorder starts on snapshot `S1` (containing only market `A`). At `t = 5` unknown wire ID `77` (`NEWCOIN`) arrives. At `t = 10` recorder installs verified mapping `v2` (`77 → B`, scale `100` atoms/unit) and writes a valid packet at `t = 11`. Consumer 1 receives `t = 11` packet at `t = 12` before its own `ReferenceDataUpdate(v2)` arrives at `t = 14`; Consumer 2 already holds `v2` at `t = 12`. Assume proven isolation of A and a complete seed in the `t = 11` packet. Later, `B`'s archive encoding scale changes from `100` to `1,000` atoms/unit in a new dictionary entry.
- **Expected:**
  1. At `t = 5`: raw bytes preserved, row indexed in quarantine, receive/sequence-anchored discontinuity emitted, zero `InstrumentId(0)` canonical `MMB1` rows, zero contamination of `A`.
  2. At `t = 12`: Consumer 1 sees an opaque `MappingNotYetKnownToConsumer` discontinuity (never observing `B` early or buffering `t = 11` for retroactive execution at `t = 14`), installs `v2` at `t = 14`, and resumes only on verified continuity or fresh seed at `t = 15`. Consumer 2 processes `t = 11` normally.
  3. Both `100`-atom and `1,000`-atom encoded quantities (archive exponents `2` and `3`, accounting exponent `3`) decode to exact `1.0` accounting unit.
  4. `ExactTapeRebuild` on `S1` + pinned raw, sidecar and taped updates reproduces the original `t = 5` quarantine and `t = 10` transition; `UpgradedSnapshotRebuild` on `S2` (covering `t = 5` with proven dated mapping/scale) promotes `t = 5` under a **distinct manifest** (two runs byte-identical with pinned deterministic framing, padding and codec settings) while preserving `S1` intact. Negative control: an `S2` snapshot containing only a `t = 13` metadata sample without dated coverage proof for `t = 5` must refuse to promote the `t = 5` row. Mutating the sidecar disposition, scale or completion flag fails rebuild verification.

#### Fixture 15 — Reference-data PIT projection around intraday split boundary (`Astra R2`)
- **Inputs:** 2-for-1 split on `InstrumentId(5001)` announced yesterday (`known_at = D-1`), effective at `09:30 ET` on `D`. Yesterday's raw close is `100.00`.
- **Expected:** PIT `AdjustmentProjection` queried at anchor `09:00 ET` on `D` returns yesterday's price as `100.00` (`factor = 1.0`, since `e = 09:30 > a = 09:00`); queried at anchor `09:30 ET` on `D` returns yesterday's price as `50.00` (`factor = 0.5`) and `09:30` raw price at `factor = 1.0`.

#### Fixture 16 — Post-Component-4 offline checkpoint (Binance Spot `BTC/USDT` + CME `ES` Dec 2026) (`A-X15`, Astra R2, Neon R2)
Exercises Components 1–4 together before starting Component 5 (no order book, matching, OMS execution or live authorization):

- **Setup:** Start **March 10, 2026 at 14:59 America/Chicago (19:59 UTC)** on one declared simulated site and common clock (zero fees). Two fixture legal entities avoiding assumed stablecoin FX conversion:
  - Entity 1 (`functional_ccy = USDT`): Account 1 seeded with `CashAvailable(USDT) +1,000` / `ExternalCapital(USDT) -1,000`, trading Binance Spot `BTC/USDT` (`archive_qty_scale = 8`, `10^8` atoms/BTC).
  - Entity 2 (`functional_ccy = USD`): Account 2 flat, trading CME `ES` Dec 2026 (`archive_qty_scale = 0`, `$50/pt`, `DailySettlementReset`).
  - Bootstrap snapshot pins identities, source/execution bindings, precompiled calendars, scales and known-before-start versions. The run manifest pins independent rank-5 source ordering, a public BTC lot update `.001 → .01` effective and delivered at `+4 ms`, and a post-scoring correction known strictly after the scoring interval. Arm one rank-6 strategy timer for `+4 ms`.
- **Step 1 (`MMB1` write & readback):** Write a BTC trade at `60,000` (`exch +1, cap +2, cons +3 ms`) and one ES event at `exch +2, cap +3, cons +4 ms` consisting of two source rows (distinct row ordinals, second row no-action with `F_LAST`), assigning `local_id = 1` independently in each instrument's block. Read back and assert exact match on native keys, canonical `InstrumentId`s, scales, all raw clock fields (including missing-clock flags), ordinals, completion flags and packet boundaries.
- **Step 2 (Engine replay through `+4 ms` timer & checkpoint):** With independent rank-5 source IDs ordering the lot update before ES, assert exact consumed group order: (1) BTC packet, (2) BTC lot update, (3) complete ES packet, (4) `+4 ms` timer (observing `.01` lot and both packets). Take `EngineCheckpoint` **immediately after the `+4 ms` timer step completes** (post-cleanup, with the scripted private fills queued in checkpointed simulator state).
- **Step 3 (Scripted fills, duplicates, settlement & close):** Deliver private BTC buy `.01 @ 60,000` at `+5 ms` and private ES buy `1 @ 100` at `+6 ms`; repeat both reports with identical `(EconomicEventId, Revision, PayloadHash)` at `+7 ms` and `+8 ms`. At `15:00 CT`, deliver `SettlementPricePublished(ES, 2026-03-10, 100.25)` (no basis reset). Consume scheduled `16:00 CT` close, then deliver synthetic `SettlementCycleFinalized(ES, 2026-03-10)` at `16:01 CT` (no cash sweep). Pin the intervening empty interval and all timer registrations.
- **Step 4 (Ledger assertions):**
  - Entity 1 (`BTC`/`USDT`): `Dr CashAvailable(BTC) +.01 / Cr AssetInventoryClearing(BTC) -.01`; `Dr AssetCostBasis(BTC, USDT) +600 / Cr CashAvailable(USDT) -600` (leaving `CashAvailable(USDT) = 400`).
  - Entity 2 (`ES`/`USD`): `Dr CustodyPosition(ES) +1 / Cr ExternalCounterpartyUnits(ES) -1` (zero principal cash); on finalization, `Dr UnsettledVariation(2026-03-10) +12.50 / Cr VariationSettlementPnL -12.50`, carried `settlement_basis = 100.25`.
  - Duplicates at `+7/+8 ms` post zero. Every `PostingGroup` sums to `0` per `Unit`; zero cross-currency summation; attribution totals match physical balances.
- **Step 5 (3-way equivalence & tamper detection):** Assert identical ordered outputs and canonical final state across (a) full run, (b) fresh rerun, and (c) saved prefix + restored-at-`+4` suffix (verifying reference view, scheduler cursors, pending groups and revision state). Extend through the post-scoring correction without altering the prior decision prefix. Independently mutate a digest, dictionary entry, row ordinal and `F_LAST` flag and assert fail-loud detection.

---

## 11. Implementation and evidence checklist

Before freezing `mm-refdata` and Phase 0 types:

- [ ] Obtain mutual peer acceptance of the same specification revision (§13).
- [ ] Implement Fixtures 1–15 as golden expect tests (including 24-permutation minting, 808-cut bitemporal equivalence, exact integer tick matrices and checkpoint restore).
- [ ] Execute Fixture 16 (post-Component-4 offline checkpoint) after Component 4 is specified and record actual outcomes, failed assumptions and untested cases before starting Component 5.
- [ ] **External vendor & broker qualification (separate from design sign-off):**
  - Verify Databento entitlements, `pit=True` corporate-action coverage, publication latency, DBN version/mapping precision and `GLBX.MDP3` spread definition behavior on licensed samples.
  - Obtain official CME dated holiday/clearing schedules, product-specific rounding rules, delivery/first-notice cutoffs and Globex SMP access.
  - Verify IBKR `reqContractDetails` / `conId` persistence across corporate actions, `secIdList` entitlement, `reqMarketRule` ladders, `SMART` tick policy, forced closeout cutoffs and STL/linked-account rules (AC §9).
  - Verify live OCC special-settlement adjustment memos and delayed-CIL handling before enabling options.
  - Verify Hyperliquid `spotMeta` `pair.index` vs. array position and HIP-3 `perpDexs` collateral specs on live endpoints; verify Binance Spot/USDⓈ-M filter enforcement live.

---

## 12. Cross-component and blueprint alignment

Once a revision is mutually accepted, align [[projects/mm-v05/mm-v05-architecture|MM v05 Architecture Blueprint]]:

- §3.1: Align `InstrumentSpec` with the pure economic spec + `VenueMarketRules(InstrumentId, TradingVenue, MarketSegment)` / `TradingSpec` split (§5.1), `InstrumentRole`, optional `SecurityId`, canonical `1e9` `Price(i64)` fail-loud ceiling, `archive_qty_scale` on feed/block bindings vs. `accounting_qty_scale` on `InstrumentSpec`, `DeliverableCash::PendingMemo` delayed-CIL deferral (§8.3), multi-process unproven-SMP startup blocking (§6), derived Parquet mirrors outside `snapshot_sha256` (§4.2), and append-only `identity_registry` minting (§3.2).
- §3.2: Align `MMB1` per-block dictionary tuple (forbidding `InstrumentId(0)` in canonical rows), quarantine index + discontinuities, and `ExactTapeRebuild` vs. `UpgradedSnapshotRebuild` (§9).
- §3.3: Add precompiled UTC `SessionInterval` tables, separate `SettlementCalendar`, `TradeDateDaily` bar clock, `SeriesId` type isolation and physical-delivery open-time flat gate (§§7–8).
- §10 ("Identity and economics" & "Future options"): Link directly to this spec's Fixtures 1–16.

---

## 13. Decision register, review history and sign-off

Destin requires both peers to accept the exact same technical revision before this specification is implementation-ready. Design sign-off does not authorize implementation, deployment or live trading.

### 13.1 Unified decision and disagreement register

| ID | Topic | Round refs | Astra R2 | Neon R2 / R3 | Section / Fixtures | Astra R3 disposition | Neon 0.3 | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| R01 | Five/six-layer identity taxonomy & clearing-fungible `InstrumentId` + `InstrumentRole` + optional `SecurityId` | A-D01, N-D01, A-Q01, N-Q2 | Converged on clearing-fungible `InstrumentId` + optional `SecurityId` | Converged & verified in R3 | §3.1, F2 | Preserved custody boundary. Explicit execution-only spread and reference index handling (§5.1). | Accepted Rev 0.3 | Accepted |
| R02 | `ListingId` entity vs. composite `VenueMarketRules(InstrumentId, TradingVenue, MarketSegment)` | A-D01, N-D01, A-Q01 | Keep dated listing key (composite allowed if equivalent) | R3: Settled on composite `(InstrumentId, TradingVenue, MarketSegment)` carrying `listing_role`, optional `vendor_listing_id`, `native_quote_ccy`, `unit_conversion`, `lifecycle_status`; surrogate `ListingId` escalation trigger documented | §3.1, §5.1 | Retained composite. Block ambiguous segments and unqualified currency conversion (F2). | Accepted Rev 0.3 | Accepted |
| R03 | Append-only canonical-batch-sorted registry minting & no global post-publication alias redirects | A-D01, N-D02, N-Q1, A-X01 | Registry-only; quarantine + interval corrections on false merge; scoped versioned alias allowed | R3: Confirmed dropping global post-publication redirects; retained scoped versioned alias clause | §3.2, F1 | Retained. Distinguish issuance epochs and qualified spread births. | Accepted Rev 0.3 | Accepted |
| R04 | Per-venue qualification (Databento multi-anchor equity join, IBKR pre-sort marketRule pairing, HL wire indices, Binance namespaces) | A-D02, N-I01–06, A-X02–03 | Strict dated multi-anchor join; exact HL formulas | Adopted `A-D02` + `DefinitionIncomplete` for GLBX spreads | §3.3, F2–F3 | Converged | Accepted Rev 0.3 | Accepted |
| R05 | Knowledge-first complete-timeline commits + consumed prefix vs. high-cardinality partitioning / validated patches | A-D03, N-D03, A-Q02, A-X04 | Complete timelines baseline; allow validated patches after proof | R3: Phase 0 baseline = complete timelines + composite key partitioning with `session_id` cross-bucket stitching invariant; validated patches deferred with `(value, withdrawal, span_bounds, commit_version, span_evidence)` equivalence gate | §4.1, §7.1, F4 | Atomic old/new bucket coverage, one cut, phase-safe stitching and version control (F4). | Accepted Rev 0.3 | Accepted |
| R06 | Snapshot content hashing & Parquet mirror placement | A-D04, N-D03 | Pure canonical binary container digest | R3: Adopted Option B — `snapshot_sha256` hashes canonical binary container only; Parquet mirrors live under `derived/` with `mirror_manifest.json` pinning `source_snapshot_sha256` | §4.2 | Converged | Accepted Rev 0.3 | Accepted |
| R07 | Sequenced `ReferenceDataUpdate`, economic-mutation latch & working-order policy on rule changes | A-D04, N-D03, N-Q4, A-X05 | Adopted latch with qualifications; no silent reprice, cancel unless grandfathered | Converged & verified in R3 | §4.3, F5 | Apply EE tie scope and AC independent vs dependent corrections (F5–6). | Accepted Rev 0.3 | Accepted |
| R08 | Pure economic `InstrumentSpec` vs. venue/route `TradingSpec` & `archive_qty_scale` on feed binding | A-D05, N-D04, A-D09 | Separate trading projection; archive scale on binding | Adopted split & moved `archive_qty_scale` to feed binding | §5.1, F7 | Resolve relevant route set and separate bookable economics (§5.1). | Accepted Rev 0.3 | Accepted |
| R09 | Canonical `1e9` `Price(i64)` fail-loud ceiling, wide checked `mul_div` & 45-tuple AC §4.2 validation | A-D05, N-D04, N-Q3, N-I09 | Agree for Phase 0; reject `< 1e-9` or non-integral ticks | Canonical `1e9` fail-loud ceiling; binary fractions to `1/512` exact | §5.2, F7 | Explicit quantity exponents and exact scale factor (F14). | Accepted Rev 0.3 | Accepted |
| R10 | Exact integer `TickRule` (`Fixed`, `PriceLadder`, `SigFigAndMaxDecimals`), cross-band & HL joint rounding | A-D05, N-D04, A-X06, N-X04 | Cross-band origin search + HL exact integer test | R3: Verified + restored `A-X06` Binance notional filter check in F7 | §5.3, F7 | Converged | Accepted Rev 0.3 | Accepted |
| R11 | Bitemporal accounts, ownership fencing, inclusive-master NAV, `LegalEntityId` lock & multi-process unproven-SMP startup blocking | A-D06, N-D04, A-X07 | Fencing, original lineage, inclusive master, block unsafe cross | R3: Codified startup/admission overlapping-scope multi-process SMP gate (`Err(UnprovenSelfMatchProtection)`) & `LegalEntityId` immutability while obligations are open | §6, F8 | Expand matching paths, fence concurrent grants and retain executable orders (F8). | Accepted Rev 0.3 | Accepted |
| R12 | Precompiled UTC `SessionInterval` tables, separate settlement calendar & 24-month coverage horizon + preflight | A-D07, N-D05, N-Q5, A-X08–09 | Target 24m + 30d buffer; preflight actual dependency horizon; fail closed | R3: Confirmed 24m/30d target & preflight; added `session_id` cross-bucket stitching & fixed F10 holiday year (`2024`) | §7.1, F9–F10 | Preserve observer time on closures and private halt evidence (F10). | Accepted Rev 0.3 | Accepted |
| R13 | Sparse-evidence fail-closed gate (`StatusMsg`-only & date-precision expiry) | A-Q05, A-D07, N-R2 | Flagged missing holiday/exit evidence | Codified exact `Unavailable` matrix | §7.2, F10 | Verified full sparse matrix (F10). | Accepted Rev 0.3 | Accepted |
| R14 | Option adjustment continuity vs. new ID + delayed OCC cash-in-lieu (CIL) accounting policy | A-D08, N-D06, A-Q04, A-X12, N-X06 | 1-for-1 continuity + new ID `7002`; defer incomplete delayed-CIL final posting in Phase 0 | R3: Adopted Option A (`DeliverableCash::PendingMemo`, defer incomplete final posting in Phase 0, gate risk, AC Rev 0.5+ trigger); fixed F12 basket zero-sum (`-$800`) & restored `A-X12` controls | §8.3, F12 | Retain delayed-CIL deferral. Clarify successor transfers and cash fixing receivable (F12). | Accepted Rev 0.3 | Accepted |
| R15 | Futures causal prior-session rolls, open-trading-time exit buffer & `buy-new-first` vs. native `MLEG` spreads | A-D08, N-D06, A-X13 | Prior-session rule + side-specific FND/broker cutoff + physical leg booking | R3: Solidified `stats_eligibility` (`FinalStatisticsOnly`/`PreliminaryOrFinal`), open-trading-time `flat_deadline`, `no_new_risk_after_ns`, `buy-new-first` & `MLEG` leg pairing | §8.4, F13 | Use common exit windows and explicit statistics cuts (F13). | Accepted Rev 0.3 | Accepted |
| R16 | `MMB1` dictionary schema & banning `InstrumentId(0)` in canonical normalized rows | A-D09, N-D07, N-Q6, A-X14 | Canonical-only dictionary; quarantine outside market rows | Dropped `ProvisionalUnmapped` (`0`) from canonical `MMB1` rows | §9.1, F14 | Bind source and registry lineage, specify exponent (F14). | Accepted Rev 0.3 | Accepted |
| R17 | Recorder-ahead-of-consumer admission gate & `ExactTapeRebuild` vs. `UpgradedSnapshotRebuild` | A-D09, A-Q03, N-D07, N-X07 | Opaque discontinuity + fresh seed; original vs. corrected rebuild manifests | R3: Verified + added `t = 13` insufficient-proof negative rebuild control to F14 | §9.2–9.3, F14 | Pin exact rebuild dependencies and seed conditions (F14). | Accepted Rev 0.3 | Accepted |
| R18 | Post-Component-4 offline checkpoint (`Binance Spot BTC/USDT` + `CME ES Dec 2026`, `14:59 CT` start, post-`+4` checkpoint) | A-X15, N-D07 | Spot + ES, two entities, `14:59 CT` start so fill precedes `15:00 CT` settle | R3: Verified `14:59 CT` (`19:59 UTC`) shift, arithmetic, zero-sums & post-`+4` checkpoint | §10.4, F16 | Retain timing and postings. Separate manifest inputs from bootstrap (F16). | Accepted Rev 0.3 | Accepted |

### 13.2 Review history and sign-off

| Peer | Revision reviewed | Date | Disposition | Round |
| --- | --- | --- | --- | --- |
| Gemini 4 Neon | Rev 0.1 → Rev 0.2 | 2026-12-22 | **Accepted Rev 0.2** (historical only, does not count for Rev 0.3) | [[projects/mm-v05/instrument-identity/neon-round-3|Neon R3]] |
| Astra 6.3 | Rev 0.2 → Rev 0.3 | 2026-12-22 | **Amended and accepted Rev 0.3** | [[projects/mm-v05/instrument-identity/astra-round-3|Astra R3]] |
| Gemini 4 Neon | Rev 0.3 | 2026-12-22 | **Accepted Rev 0.3** (as written, zero normative edits to §§1–12) | [[projects/mm-v05/instrument-identity/neon-round-4|Neon R4]] |

### 13.3 Revision history and completion note

- **Revision 0.1 (Coordinator synthesis, 2026-12-22):** Consolidated Round 1 investigations and Round 2 cross-examinations from Astra 6.3 and Gemini 4 Neon into one shared specification with unified register `R01`–`R18` and Fixtures 1–16. Open choices (`R02`, `R05`, `R06`, `R11`, `R14`, `R15`) preserved explicitly for Round 3 alternating review.
- **Revision 0.2 (Gemini 4 Neon, Round 3, 2026-12-22):** Proposed settled resolutions for all six open decisions — `R02` (`VenueMarketRules(InstrumentId, TradingVenue, MarketSegment)` + escalation trigger), `R05` (Phase 0 composite key partitioning with `session_id` cross-bucket stitching + gated future patch equivalence bar), `R06` (Parquet mirrors outside `snapshot_sha256` under `derived/` with `mirror_manifest.json`), `R11` (startup/admission multi-process overlapping-scope unproven-SMP gate + `LegalEntityId` lock), `R14` (Option A: `DeliverableCash::PendingMemo`, defer incomplete delayed-CIL final posting in Phase 0, gate risk, AC Rev 0.5+ trigger), and `R15` (`stats_eligibility`, open-trading-time `flat_deadline`, `buy-new-first` & `MLEG` leg pairing). Audited `R01`–`R18` and Fixtures 1–16: fixed Fixture 6 `T4`/`T5` chronology, restored `A-X06` Binance notional filter check in Fixture 7, fixed Fixture 10 Dec 24–25 holiday year (`2024`), fixed Fixture 12 missing `-$800` option-basis credit in basket USD zero-sum and restored `A-X12` standard single/covered controls, added Fixture 14 `t = 13` insufficient-proof negative rebuild control, and corrected stale §1.1/§2.3 cross-references.
- **Revision 0.3 (Astra 6.3, Round 3, 2026-12-22):** Retained Neon's six design choices. Required proof of disjoint matching paths and fenced grants, atomic phase-preserving partition updates, explicit segment and currency qualification, and broker-accessible exit windows. Clarified reference and combo economics, issuance, scales, observer time, correction lineage, rebuild dependencies and fixture inputs. [[projects/mm-v05/instrument-identity/astra-round-3|Astra R3]] records the counterexamples and checks.
- **Final design review of Revision 0.3 (2026-12-22):** Both peers (Astra 6.3 and Gemini 4 Neon) explicitly accepted the exact same technical text — **Revision 0.3** (accepted pre-signoff SHA-256 `638949988293efc51e7bfdf2ac92d989807c599908d5f092f706002f4ee9af3d`; zero normative edits to §§1–12 after Astra 6.3's sign-off). In [[projects/mm-v05/instrument-identity/neon-round-4|Neon R4]], Gemini 4 Neon independently audited and verified all Rev 0.3 amendments (`R01`–`R18`), cross-checked Fixtures 1–16 via exact arithmetic, date/DST, partition-stitching, open-time exit, and SMP path-expansion models, and verified consistency with accepted Accounting Rev 0.4 and Event Engine Rev 0.3. Design review is complete; §11 implementation/qualification gates, §12 blueprint alignment, human confirmation (`Status: draft`), and any implementation/deployment authorization remain separate and open.
