# MM v05 Margin and Multi-Asset Accounting

Status: confirmed

**Revision 0.4 · December 11, 2026 · Drafted by Gemini 4 Neon (incorporating 6.3 Astra final Rev 0.3 corrections) · Gemini 4 Neon and 6.3 Astra accepted Revision 0.4**

**Founder confirmation (2026-12-23):** Confirmed by Destin on 2026-12-23 for Phase 0 / Components 1–4 checkpoint execution.

This companion to [[projects/mm-v05/mm-v05-architecture|MM v05 Architecture Blueprint]] §3.6 specifies the multi-asset accounting, margin, valuation and aggregate risk contract for `mm_v05`. The blueprint owns system boundaries and rollout gates. Section 2 records founder direction. Sections 3–10 specify the concrete types, posting rules, margin/reservation mechanics, worked fixtures, remaining Phase 0 checklist, broker qualification checks and two-reviewer sign-off log.

---

## 1. Why this specification exists

The rewrite started with two strong crypto engineering references. [[projects/quantpylib-deep-dive|QuantPyLib]] separates exchange simulation from client observation, but its portfolio simulator computes costs outside the live OMS and skips its fee call on zero-return intervals. [[projects/monte-deep-dive|Monte]] provides a useful launch-relative P&L monitor and account locks. Neither reviewed path showed how to reconcile a stock purchase, a futures settlement and a perpetual funding payment in one multi-currency ledger. See [[projects/mm-v05/mm-v05-architecture#11. Targeted source review|the pinned source findings]].

The earlier blueprint assumed several strategies had to trade one IBKR account. That assumption drove proposals for virtual books, a shared gateway and internal netting. The actual requirement was access to equities, futures and eventually options. The broker investigation showed that dedicated accounts may keep positions separate while the broker still assesses maintenance and liquidation across accounts.

Two consequences shape the design. An account can have its own order owner and still depend on another account’s margin health. MM also needs a consolidated risk view across brokers and crypto venues even where collateral cannot move between them. The core must express both cases without a rewrite when options arrive.

---

## 2. Current direction

- Start with IBKR for US equities and CME futures. Keep execution modular across brokers and crypto venues. Market data and execution can come from different providers.
- Prefer one strategy per dedicated execution account or subaccount. Investigate IBKR Separate Trading Limit (STL) first and linked dedicated accounts second. MM plans a US entity. Formation, acceptance, permissions and the final account structure remain unconfirmed.
- Keep strategy attribution independent of account identity. Shared-account execution, virtual strategy ledgers and internal order netting are conditional extensions. They are outside the initial requirement.
- Aggregate exposure, P&L and risk across the firm. Preserve the restrictions on collateral wherever it is held.
- Design the primitives for equities, futures, options and crypto now. Defer full options analytics and execution. Require representative lifecycle examples before freezing the common types.
- Maintain one deterministic accounting path across historical simulation, shadow and live operation. Distinguish simulated events from externally observed events in every run.

---

## 3. Ownership, attribution and scope

### 3.1 Logical identities

Each identity answers one distinct question. External broker account strings are mapped via `(Venue, Environment, ExternalAccountKey)` in `mm-refdata`. API sessions, signer keys and TWS client IDs are never used as economic identities. Effective and known times of ownership, strategy assignments and margin-group memberships are bitemporally versioned so replay reconstructs the exact context in force at every decision.

| Identity | Question it answers | Example |
| --- | --- | --- |
| `LegalEntityId` | Who owns the assets and obligations? | The planned US trading entity |
| `StrategyId` | Which strategy made the decision? | An equity trend strategy |
| `AccountId` | Where did the broker book the transaction? | An STL subaccount |
| `AccountSegment` | Which partition of that account does the observation cover? | `Securities \| Commodities \| Unified` |
| `MarginGroupId` | Which accounts or segments does a particular margin rule assess together? | A consolidated maintenance calculation |
| `PortfolioId` | Which positions should a report or investment policy aggregate? | All trend strategies across venues |

### 3.2 Explicit event attribution

Replace optional or sentinel strategy IDs (such as `StrategyId::Manual` in the blueprint draft) with an exhaustive enum on every ledger event:

```rust
pub enum Attribution {
    Strategy(StrategyId),
    Manual { operator_id: OperatorId },
    AccountLevel(AccountLevelReason), // MarketDataFee, MarginInterest, BorrowFee, Dividend, CorporateAction, CashTransfer
    UnresolvedForeign,                // Unknown broker fill/order -> halts new risk at affected scope
}
```

Physical account totals equal the sum across all `Attribution` variants. Any `UnresolvedForeign` event is preserved faithfully in the ledger (never dropped or silently overwritten), halts new risk at the affected scope, and requires operator reconciliation.

### 3.3 Execution ownership and margin membership

- **Execution ownership:** Each dedicated account has one authoritative order owner (embedded in the strategy process on Day 1). Manual commands for that account enter through the same owner as `Attribution::Manual`. A new or restarted owner must reconcile open orders, executions, positions and balances before admitting new risk. If shared-account execution is later approved, reservations and order updates for that account must be serialized before enabling a second writer.
- **Margin membership:** Associate each `MarginGroupId` with an explicit purpose (`InitialMargin`, `MaintenanceMargin`, `Liquidation`), source and effective version. Membership may differ by purpose. A `PortfolioId` is strictly analytical/reporting and never grants collateral offsets.
- **Self-match controls:** Common `LegalEntityId` ownership may require venue-native self-match prevention (e.g., CME Globex SMP ID) even across unrelated accounts and margin groups. Separate `AccountId`s do not establish self-match protection.

---

## 4. Numeric representation and instrument economics

### 4.1 Fixed-point scales and checked arithmetic

| Domain | Representation | Notes |
| --- | --- | --- |
| `Price` | `i64` at `1e9` canonical scale (where representable) | Preserves compact order-book and archive layout; supports negative prices (e.g., spreads, WTI). |
| Market-data archive `Qty` | Compact `i64` with explicit per-instrument scale | Preserves high-throughput MBO/L2 storage wherever lossless representation is proven; widens at accounting boundary. |
| Accounting `Qty` / `SignedQty` | `i128` with explicit unit scale | Prevents `i64` overflow on high-unit crypto spot quantities and aggregate positions. |
| `Money` | `Money { amount: i128, unit: AssetId }` at `1e12` scale | Exact for sub-cent equity fees and sub-satoshi crypto fees with `~1.7e26` whole-unit headroom. |
| `ContractMultiplier` | Exact scaled integer or rational (`num: i128, den: i128`) | Exact representation of fractions and contract point values. |
| `FxRate` | Explicitly scaled fixed-point with `base`/`quote` pair | Never implicitly inverted or assumed `1.0`. |

**Rounding rule (no unconditional intermediate rounding):**
- Multiplying multiple scaled fixed-point factors directly in `i128` risks overflow (four `1e9`-scaled factors leave only `~170` whole units of headroom below `i128::MAX`). Conversely, rounding after every binary multiplication destroys precision (e.g., `0.000000001 * 0.000001 * 1,000 = 1e-12` rounds to `0` if truncated to `1e12` after the first product).
- All monetary calculations MUST use a checked wide `mul_div` primitive (wide intermediate arithmetic such as `I256` / double-width limb math) and apply rounding **only at the economically specified boundary** using an explicit `(RoundingMode, quantum)` rule per instrument/venue (e.g., [CME Money Calculations for Futures and Options](https://www.cmegroup.com/clearing/files/CME-Money-Calculations-Futures-and-Options.pdf)).
- Reject overflow and unsupported precisions with explicit errors. Never silently truncate, saturate or fall back to floating-point.

### 4.2 Instrument economics enums

Every `InstrumentSpec` in `mm-refdata` carries three independent, exhaustive economic axes:

```rust
pub enum PayoffConvention {
    Spot,              // Direct exchange of two fungible AssetIds (crypto spot, FX spot)
    CashSecurity,      // Principal cash consideration for CustodyPosition (equities, ETFs)
    LinearDerivative,  // Variation = qty * (p1 - p0) * multiplier in settlement_ccy (futures, linear perps)
    InverseDerivative, // Variation = qty * contract_value * (1/p0 - 1/p1) in base_ccy
    Option,            // Premium + expiry/exercise/assignment lifecycle
}

pub enum VariationModel {
    None,                  // Spot, equities, upfront-premium options
    DailySettlementReset,  // Listed futures (CME): EOD clearing cycle settles variation & resets basis
    ContinuousMarkToEntry, // Crypto perpetuals (HL, Binance USD-M): WAC persists across funding; realized on close
}

pub enum PremiumConvention {
    NotApplicable, // Non-options
    Upfront,       // Equity/index options: premium paid/received on trade
    FuturesStyle,  // CME futures-style options: daily variation settlement
}
```

**Phase 0 support matrix (exhaustive validation on `InstrumentSpec` load — every unlisted `(PayoffConvention, VariationModel, PremiumConvention)` tuple is rejected with `Err(InvalidInstrumentEconomics)`):**
- **Supported:**
  - `(Spot, None, NotApplicable)`
  - `(CashSecurity, None, NotApplicable)`
  - `(LinearDerivative, DailySettlementReset, NotApplicable)`
  - `(LinearDerivative, ContinuousMarkToEntry, NotApplicable)`
  - `(Option, None, Upfront)` (accounting & lifecycle fixtures; execution deferred)
- **Deferred / explicitly rejected until implemented (`Err(UnsupportedInstrumentEconomics)`):**
  - `(InverseDerivative, ContinuousMarkToEntry, NotApplicable)` and `(InverseDerivative, DailySettlementReset, NotApplicable)`
  - `(Option, DailySettlementReset, FuturesStyle)`
- **Invalid by construction (`Err(InvalidInstrumentEconomics)`):** All other combinations (e.g., `(Spot, None, Upfront)`, `(CashSecurity, None, FuturesStyle)`, `(LinearDerivative, None, NotApplicable)`).

### 4.3 Option settlement, deliverables and multi-leg contract shape

Retain `reference_underlying_id: InstrumentId` for pricing/analytics separately from the versioned settlement rule so both OCC adjusted physical baskets ([OCC Equity Special Settlements](https://www.theocc.com/market-data/market-data-reports/series-and-trading-data/equity-special-settlements)) and cash-settled index options (using an official reference settlement price, strike, multiplier and option right) fit without modifying Phase 0 types:

```rust
pub enum DeliverableLeg {
    Instrument { instrument_id: InstrumentId, quantity: Qty },
    Cash(Money),
}

pub enum DeliverableSpec {
    Single { instrument_id: InstrumentId, quantity: Qty },
    Basket(Vec<DeliverableLeg>),
}

pub enum OptionSettlement {
    Physical {
        deliverable: DeliverableSpec,
    },
    Cash {
        settlement_ccy: AssetId,
        reference_price_rule: ReferencePriceRule, // Official expiry settlement index/price source
        multiplier: ContractMultiplier,
    },
}
```

`OptionSpec` carries `{ strike: Price, right: Call | Put, exercise_style: American | European, reference_underlying_id: InstrumentId, settlement: OptionSettlement, is_adjusted: bool }`.

**Multi-leg / combo rule:** A combo order is strictly an execution relationship. `mm-accounting` **always** books individual physical `InstrumentId` leg fills linked via `(parent_order_id, combo_exec_id, leg_index)` — never a synthetic combo position.

---

## 5. Unit-generalized double-entry ledger (`mm-accounting`)

### 5.1 Core ledger invariants

Every `Posting` carries `(ledger_account, unit: Unit, amount: i128)` with **signed convention `Debit > 0`, `Credit < 0`**, where:

```rust
pub enum Unit {
    Asset(AssetId),          // Currencies & fungible coins (USD, EUR, USDT, BTC, BNB)
    Contract(InstrumentId),  // Securities & derivatives (AAPL, ESZ6, BTC-PERP, XYZ1_50C)
}
```

Three distinct integrity invariants hold across the stack:

1. **Native ledger integrity:** Every committed `PostingGroup` is atomic and sums to zero independently for every `Unit` touched:
   $$\forall\, u \in \text{PostingGroup}:\quad \sum \text{posting.amount}(u) = 0$$
2. **Basis integrity:** Every open economic position (securities, derivatives, and non-functional spot `Asset` holdings) maintains a deterministically reconstructible aggregate cost/settlement basis. Spot assets exist **once** in custody (`CashAvailable` / `CashRestricted`); their historical acquisition basis lives in `AssetCostBasis` — never as a second spendable asset.
3. **Reporting integrity:** Under a versioned `ValuationPolicy` and reporting currency, NAV changes reconcile exactly against external capital flows, realized P&L, unrealized P&L, FX translation and explicitly classified residuals (`RoundingResidual`, `PriorPeriodAdjustment`). Native-unit ledgers are never summed directly across currencies without explicit FX marks.

### 5.2 Chart of accounts

| Category | Normal sign | Accounts | Purpose |
| --- | --- | --- | --- |
| **Assets** | `+` (Debit) | `CashAvailable`, `CashRestricted`, `UnsettledReceivable(settle_date)`, `UnsettledVariation(trade_date)`, `InTransitTransfer(transfer_id)`, `PositionCostBasis(instrument)`, `AssetCostBasis(asset, functional_ccy)`, `CustodyPosition(contract)` | Spendable balances, encumbered cash, settlement receivables, transfers in flight, exact aggregate cost basis, custody quantities. |
| **Liabilities** | `-` (Credit) | `UnsettledPayable(settle_date)`, `MarginLoan`, `AccruedFeePayable` | Settlement payables, borrowings, accrued estimated or unpaid fees. |
| **Capital** | `-` (Credit) | `ExternalCapital` | External contributions and withdrawals (strictly excluded from performance). |
| **Income / P&L** | `-` (Credit = gain, `+` = loss) | `RealizedTradingPnL`, `RealizedAssetDisposalPnL`, `VariationSettlementPnL`, `FundingPnL`, `DividendIncome`, `CorrectionRealizedPnL` | Realized economic gains and losses. Read APIs expose `displayed_pnl = -(income + expenses)` so profit is `+`. |
| **Expenses** | `+` (Debit) | `CommissionExpense`, `ExchangeFeeExpense`, `BorrowExpense`, `InterestExpense`, `TransferFeeExpense` | Explicit trading, financing and operational costs (tagged with provenance: `Estimated \| Observed \| Simulated`). |
| **Clearing / Contra** | Balancing | `AssetInventoryClearing(asset)`, `ExternalCounterpartyUnits(contract)`, `InTransitBasis(transfer_id, functional_ccy)`, `RoundingResidual` | Per-unit balancing accounts for spot conversions, contract custody, basis-carrying internal transfers and rounding residuals. |

**Custody vs. collateral eligibility:** `CashRestricted` represents an actual custody encumbrance (e.g., pending withdrawal, regulatory freeze, segregated collateral pledge). Dynamic margin requirements, collateral eligibility and haircuts remain independent observations or computed risk state — market moves never manufacture synthetic cash transfers inside the ledger.

### 5.3 Transaction mapping by asset class

**Legal-entity functional currency & valuation boundary:** Each `LegalEntityId` declares **one accounting `functional_ccy`** (e.g., `USD`) for Phase 0. Broker-native denominations, settlement currencies, collateral currencies and portfolio reporting currencies remain independently represented, while internal transfers between MM accounts under the same legal entity carry exact historical basis without cross-functional-currency translation. Distinguish **historical transaction valuation** (recorded immutably on an accounting event only when required to establish acquisition basis or recognize a non-functional expense) from **subsequent market revaluation** (computed purely by `Valuation`; never silently mutates historical basis). Multi-functional-currency accounts remain deferred until an explicit translation and FX attribution contract is specified.

1. **Spot & FX (`PayoffConvention::Spot`, e.g., `BTC/USDT`, `EUR/USD`, `ETH/BTC`):**
   - **Buy non-functional asset with `functional_ccy`:** `Dr CashAvailable(BTC) +q / Cr AssetInventoryClearing(BTC) -q` and `Dr AssetCostBasis(BTC, functional_ccy) +cost / Cr CashAvailable(functional_ccy) -cost`.
   - **Sell non-functional asset for `functional_ccy`:** Release matched historical basis from `AssetCostBasis(BTC, functional_ccy)` and book the difference (`proceeds - released_basis`) to `RealizedTradingPnL(functional_ccy)`.
   - **Asset-to-asset cross trade (`ETH/BTC`):** Canonically decomposes in one atomic `PostingGroup` into disposal of `BTC` at recorded historical transaction FMV in `functional_ccy` (realizing gain/loss against `AssetCostBasis(BTC, functional_ccy)`) and acquisition of `ETH` with new `AssetCostBasis(ETH, functional_ccy) = FMV`.
   - **Fee paid in non-functional asset (e.g., `BNB`):** Reduces `CashAvailable(BNB)` by exact native fee (`Dr AssetInventoryClearing(BNB) +f / Cr CashAvailable(BNB) -f`), releases proportional `AssetCostBasis(BNB, functional_ccy)`, books `CommissionExpense(functional_ccy)` at recorded historical transaction FMV, and books `(FMV - released_basis)` to `RealizedAssetDisposalPnL(functional_ccy)` (preserving native fee units on event metadata). If execution-time FMV is unavailable, book provisionally at cost basis and flag `FeeValuationPending` until marked.
   - **Internal transfer of spot asset between MM accounts (same `LegalEntityId`):** Carries the native asset quantity in `InTransitTransfer` (native `AssetId` unit, e.g., `1 BTC`) and its matched historical acquisition basis in `InTransitBasis` (the entity's `functional_ccy`, e.g., `$60,000 USD`) independently — counting the asset once in firm NAV and realizing zero transfer gain/loss.
2. **Cash securities (`PayoffConvention::CashSecurity`, e.g., equities, ETFs):**
   - Custody quantities balance in `Unit::Contract(instrument)` (`CustodyPosition` vs `ExternalCounterpartyUnits`).
   - Consideration balances in settlement currency between `PositionCostBasis(instrument, ccy)` and `UnsettledPayable`/`UnsettledReceivable(settle_date)`.
   - Active in-memory settlement storage is bounded, backed by durable unresolved-obligation storage with overdue escalation alerts and an explicit overflow policy — unresolved economic obligations are **never** silently evicted.
3. **Variation-margined derivatives (`LinearDerivative`):**
   - Opening a position creates zero principal cashflow; `CustodyPosition` tracks contract count and position state tracks `settlement_basis`.
   - **`ContinuousMarkToEntry` (crypto perps):** Closing realizes `qty_closed * (close_px - wac_px) * mult` immediately into `CashAvailable` vs `RealizedTradingPnL`. Funding posts directly between `CashAvailable` and `FundingPnL` without resetting basis.
   - **`DailySettlementReset` (CME futures):** Uses three distinct logical events keyed by `(Venue, AccountId, InstrumentId, trade_date, clearing_cycle, EventKind)` (distinguishing physical accounts and individual contract maturities):
     1. `SettlementPricePublished`: records official settlement price (e.g., 15:00 CT ES window); does **not** reset basis or close the clearing cycle.
     2. `SettlementCycleFinalized`: computes the authoritative full-cycle variation from the opening position and all trades cleared in that cycle using the product's exact rounding rules ([CME Money Calculations](https://www.cmegroup.com/clearing/files/CME-Money-Calculations-Futures-and-Options.pdf)), then posts **only the incremental delta** to prevent double-counting intraday realized variation:
        ```text
        finalization_delta = authoritative_cycle_variation - variation_already_recognized_for_cycle
        ```
        Posts `finalization_delta` between `UnsettledVariation(trade_date)` and `VariationSettlementPnL`, and resets carried `settlement_basis` on the full end-of-day carried quantity to the official settlement price.
     3. `VariationCashSettled`: sweeps `UnsettledVariation(trade_date)` into `CashAvailable`.
     Live events record whether values are `Computed` vs `BrokerConfirmed`. Receiving `BrokerConfirmed` after `Computed` reconciles the **same** economic obligation (`delta = broker_confirmed - previously_posted`), never posting the entire settlement a second time.
4. **Upfront-premium options (`Option` + `Upfront`):**
   - Trade posts premium between `PositionCostBasis(option)` and `UnsettledPayable`/`UnsettledReceivable`.
   - Expiry worthless extinguishes contract units and realizes `-PositionCostBasis` to `RealizedTradingPnL`.
   - Cash-settled exercise/assignment (`OptionSettlement::Cash`) extinguishes contract units, computes cash payout from `(official_reference_price, strike, multiplier, right)`, books settlement receivable/payable, extinguishes option basis and realizes net gain/loss atomically.
   - Physical exercise/assignment (`OptionSettlement::Physical`, single or `Basket`) atomically extinguishes option units and option basis, books strike cash payable/receivable, books any cash deliverable leg, delivers underlying `InstrumentId` units, and allocates total net delivered basis (`strike_cash + option_basis - cash_deliverable` for long call) across delivered securities using a deterministic, versioned FMV allocation rule with rounding residual assigned to the designated primary leg.

### 5.4 Cost basis, zero-crossing and late commissions

- **Aggregate remaining basis (WAC):** Store exact signed `qty: i128` and exact aggregate `remaining_basis: i128` (in monetary units) per `(AccountId, InstrumentId)` (and per non-functional `AssetId`). Derive displayed average price on read rather than storing rounded average price — eliminating cumulative rounding drift across partial closes. The final closing unit always consumes the exact remaining basis. Broker-displayed average cost is qualified independently per venue rather than assumed identical.
- **Mandatory zero-crossing decomposition:** Any fill that flips a position across zero (`long -> short` or `short -> long`) decomposes atomically inside the same `PostingGroup` into (1) a close leg realizing P&L and zeroing remaining basis, followed by (2) an open leg establishing fresh basis at the fill price.
- **Tax lots:** Economic NAV and total P&L are invariant to lot selection. FIFO/SpecID/wash-sale tax lots belong in an offline deterministic projection over the immutable `MMJ1` journal, never in hot-path state.
- **Late commissions & estimated accruals:**
  - Live fills that do not carry a broker-confirmed fee accrue `EstimatedFee` immediately (`Dr CommissionExpense(Estimated) / Cr AccruedFeePayable`).
  - Broker commission reports (e.g., IBKR `CommissionAndFeesReport` linked by `exec_id`) arrive as separate economic events that reverse the exact prior estimate and book `CommissionExpense(Observed)` against `CashAvailable` (or payable if unsettled).
  - If a commission report arrives *before* its fill, stage it in bounded active storage (with durable spillover and escalation, never silent eviction) keyed by stable `EconomicEventId` / `exec_id` so the fill books `Observed` directly without duplicate estimation.
  - Revised commissions follow the economic-dependency correction rules in §5.5 (a pure `functional_ccy` commission revision uses reversal-and-repost; a non-functional asset-denominated commission revision uses dependent recomputation). Unresolved accruals past SLA escalate via alert while remaining conservatively accrued.

### 5.5 Event identity, idempotency, corrections and checkpoints

- **Separated event identity, timing and provenance:** Every economic event carries explicit lineage, bitemporal timing, sequence and provenance fields, separating stable economic identity from broker-mutated revision identifiers (e.g., [IBKR execution IDs](https://www.interactivebrokers.com/docs/tws-api/ref/execution) whose trailing digits change on correction):

| Field | Purpose |
| --- | --- |
| `EconomicEventId` | Stable identity across the entire correction lineage, mapped deterministically by the venue adapter (e.g., normalized execution base ID; `(Venue, AccountId, InstrumentId, trade_date, clearing_cycle, EventKind)` for settlements). |
| `ExternalEventId` | Exact verbatim broker identifier preserved for audit and broker reconciliation. |
| `Revision` | Monotonic version within the `EconomicEventId` lineage (`0, 1, 2, ...`). |
| `RevisionSemantics` | `FullReplacement` (complete state at that revision) vs `IncrementalDelta` (requires predecessor `revision - 1`). |
| `SupersedesEventId` | Explicit link to the prior committed ledger event. |
| `PayloadHash` | Canonical economic payload hash for duplicate vs conflict detection. |
| `effective_ts_ns` | Economic effective timestamp of the event (e.g., `T2` for a revised commission affecting basis at `T2`). Used to anchor corrected replay. |
| `observed_ts_ns` | Local observation / receipt timestamp when the engine learned of the event or correction (e.g., `T5`). Used to preserve exact as-observed decision history. |
| `engine_seq` | Monotonic session-local consumption sequence for deterministic replay and checkpoint indexing. |
| `provenance` | Explicit origin tag (`Simulated \| Observed \| Computed \| Estimated`) preserved on every event and never conflated across runs. |

- **Idempotency & out-of-order revision ordering:**
  - Identical `(EconomicEventId, Revision, PayloadHash)` → idempotent no-op.
  - Identical `(EconomicEventId, Revision)` with differing `PayloadHash` → **`ReconciliationMismatch` hard halt**.
  - **Late older revision (`revision < applied_revision`):** Never overwrites an already applied newer revision; record in durable seen-revision audit state (still checking `PayloadHash` if redelivered).
  - **Out-of-order newer revision (`revision > applied_revision`):** For `FullReplacement`, apply immediately and advance `applied_revision`. For `IncrementalDelta`, stage in bounded pending-revision storage (with durable spillover and overflow escalation) until missing predecessors arrive, then apply in strict order.
- **Two distinct histories:**
  - **As-observed history:** exact immutable stream of inputs and postings as seen when each decision occurred (never rewritten).
  - **As-corrected history:** economically accurate balances incorporating subsequent corrections and busts. Reporting aggregates original P&L accounts (`RealizedTradingPnL`, etc.) and `CorrectionRealizedPnL` consistently.
- **Correction classification by economic dependency (not event kind):**
  - **Independent functional-currency correction** (pure `functional_ccy` amount change with zero dependent inventory/basis/entitlement state, e.g., USD funding or USD commission revision): append-only full reversal of prior revision + repost of new revision.
  - **Dependent correction** (any trade bust, price/quantity correction, or non-functional asset-denominated commission, funding, interest, borrow or transfer revision affecting inventory quantity, acquisition basis, settlement basis, entitlement or downstream allocations): recompute from the **latest verified checkpoint strictly preceding the earliest affected economic event** over the corrected event stream and all subsequent dependent events. Start at the affected `(AccountId, Unit)` and expand scope automatically whenever dependencies propagate through cash, dividends, splits, exercises or cross-asset conversions (with full-account replay as the cold-path fallback). Emit append-only delta postings (`CorrectionRealizedPnL`, `PositionCostBasis` / `AssetCostBasis`, cash/unit adjustments) at current `engine_seq`. On live accounts, unexpected trade busts also halt new risk until acknowledged.
- **Deterministic checkpoints (`LedgerCheckpoint`):** Content-addressed snapshot at `(engine_seq, as_of_ts_ns)` containing all non-zero ledger account balances, open positions and aggregate basis, active/unresolved settlement obligations, pending fee accruals, staged commission reports (`PendingCommissionByExecId`), unresolved revision chains, per-cycle settlement variation already recognized (`recognized_cycle_variation`), in-transit transfers, source-specific idempotency/seen-revision state (supporting out-of-order delivery), refdata/policy hashes and canonical state hash. Retain earlier verified checkpoints and immutable journal history so cold-path corrections predating the latest checkpoint remain deterministically replayable.
  - **CI acceptance invariant:** `Replay(genesis..T) == Restore(checkpoint@k) + Replay(k..T)` bit-for-bit, including duplicates, out-of-order revisions and dependent corrections.

---

## 6. Valuation, margin, reservations and aggregate risk

### 6.1 Component responsibilities

| Component | Inputs | Responsibility |
| --- | --- | --- |
| `mm-accounting` | Fills, cash movements, fees, settlements, lifecycle events, corrections | Maintain immutable unit-balanced postings and exact aggregate basis. Native-unit postings with immutable historical transaction valuations only where basis/expense recognition requires them; no ongoing MTM/FX revaluation. |
| `Valuation` | Ledger state, `InstrumentSpec`, `MarketMark`s, `FxMark`s, `ValuationPolicy`, `as_of_ts` | Pure deterministic projection producing exposure, marked value, NAV and flow-adjusted / unitized return metrics. |
| `BrokerMarginSnapshot` | Broker/venue margin observations | Preserve reported requirements, collateral, headroom, currency, scope, timestamps, source, freshness and `SnapshotCoverage`. |
| `MarginModel` | Positions, working orders, proposed changes, marks, versioned rules | Conservatively estimate post-order requirements and simulate historical margin behavior. |
| `RiskPolicy` | Strategy limits, account/group headroom, firm budgets, feed/mark validity | Classify admission (`Cancel \| RiskReducing \| RiskIncreasingOrUnknown`), enforce latches/floors and record structured reasons. |

### 6.2 Pure valuation boundary and mark semantics

Separate mark source from mark quality independently:

```rust
pub enum MarkSource { Bbo, LastTrade, OfficialSettlement, Broker, Model }
pub enum MarkQuality { Valid, Stale, Missing, Invalid }
```

- **Liquidation / risk marking:** Long positions mark at conservative executable `Bid`; short positions at executable `Ask` (with optional depth/slippage adjustments where configured). Own-order-excluding `Microprice` is reserved for fair-value estimation and price collars, not assumed executable.
- **NAV reporting:** `Mid` during open sessions; `OfficialSettlement` / `OfficialClose` during closed sessions, flagging `Stale` or `Missing` explicitly (never silently substituting `0` or entry price).
- **Drawdown metrics (both supported explicitly):**
  1. **Absolute-dollar risk drawdown:** flow-adjusted capital baseline (`baseline += external_flow`).
  2. **Percentage performance drawdown:** flow-neutral unitized NAV / time-weighted performance index (`units_issued = external_flow / unit_nav_pre`).
  External deposits or withdrawals **never** automatically clear an active `ReducePosition` or `Stopped` drawdown latch.

### 6.3 Margin snapshot coverage and reservation lifetimes

IBKR [describes STL](https://www.interactivebrokers.com/en/accounts/account-guide.php) as assessing initial margin individually and consolidating maintenance and liquidation, distinguishing Securities (`EquityWithLoanValue`) and Commodities (`NetLiquidation`) segments ([available funds](https://www.interactivebrokers.com/support/faq/content/available-funds-273033990), [excess liquidity](https://www.interactivebrokers.com/support/faq/content/difference-between-excess-liquidity-available-28216468)). Do not derive a consolidated figure by summing child headroom. Preserve reported values verbatim and keep missing observations distinct from reported zero.

**Elapsed time never proves snapshot coverage.** IBKR’s [`reqAccountSummary`](https://www.interactivebrokers.com/docs/tws-api/doc/accounts/summary) updates on a 3-minute interval. Every `BrokerMarginSnapshot` must carry explicit coverage semantics:

```rust
pub enum SnapshotCoverage {
    ConfirmedThrough(CoverageWatermark), // Broker supplies causal proof of included orders/fills
    ExcludesWorkingOrders,               // Broker snapshot excludes open working orders
    Unknown,                             // Asynchronous/unwatermarked snapshot (default for IBKR summaries)
}
```

A staleness timeout may trigger reconciliation or mark a snapshot stale; it **never** releases an active order reservation on its own.

**Explicit admission arithmetic under `SnapshotCoverage::Unknown`:**
- **Additive capacity models:**
  ```text
  local_remaining     = local_capacity - total_local_usage
  broker_remaining    = reported_available_funds - potentially_unreflected_usage
  admissible_capacity = min(local_remaining, broker_remaining)
  ```
  This deliberately accepts conservative temporary double-counting whenever broker coverage cannot be established, rather than risking double-spending capacity against a stale snapshot.
- **Nonlinear portfolio margin models (e.g., SPAN / Portfolio Margin with offsets):** Neither `old + new` nor `max(old, new)` is universally a valid upper bound; the risk model must conservatively evaluate the **set of feasible resulting portfolio states** under the active `MarginModel`.

| Order state | Margin reservation rule |
| --- | --- |
| `PendingSubmit` / `PendingSubmitAndCancel` | Hold full worst-case potential exposure. |
| `Resting` | Retain outstanding exposure unless `SnapshotCoverage::ConfirmedThrough` proves inclusion. |
| `PartiallyFilled` | Transfer filled quantity into position risk; retain reservation on remaining executable quantity. |
| `PendingCancel` | Retain full executable exposure ([IBKR orders can fill during pending cancel](https://www.interactivebrokers.com/docs/tws-api/doc/order-management/order-status)). |
| `PendingReplace` | Evaluate feasible concurrent outcomes via `VenueCapabilities`: `max(old, new)` (additive) **only** when `mutually_exclusive_replace` is verified — guaranteeing old and new executable quantities cannot execute concurrently including partial fills already received or in flight; otherwise evaluate simultaneous execution (`old + new` for additive models; worst feasible portfolio state for nonlinear models or disconnect ambiguity). |
| `Ambiguous` / `Unknown` | Retain worst plausible exposure until reconciled. |
| `Filled` | Retain position exposure until reconciled. |
| `Confirmed Canceled` / `Rejected` | Release confirmed unfilled remainder. |

### 6.4 Admission classes and portfolio-level risk reduction

Single-instrument `|qty|` reduction is **not** sufficient to prove risk reduction (closing one leg of a hedged futures calendar spread increases directional risk and margin; two simultaneous partial-close orders can exceed the current position and flip sign). Conversely, requiring *strict* margin reduction would wrongly reject selling a fully paid cash equity whose margin requirement is `0` before and after the sale. Classify every outbound action into three classes:

| Admission class | Rule |
| --- | --- |
| `Cancel` | Remains operational during margin distress and stale snapshots, subject to authenticated ownership and operational validity. |
| `RiskReducing` | May bypass ordinary margin-headroom gates **only** when conservative portfolio-level evaluation — accounting for all working/pending orders, worst-case partial/concurrent fills, zero-crossing checks, hedge/spread offsets and relevant margin scopes — proves: **(1)** no increase in any applicable hard risk constraint (e.g., margin `0 -> 0` is permissible), **(2)** strict reduction in at least one relevant exposure or risk measure, and **(3)** no unauthorized sign reversal or hedge removal. Preserve verified native `reduce_only` flags where supported. |
| `RiskIncreasingOrUnknown` | Requires valid, fresh headroom, local/group capacity and full ordinary risk checks. |

**Emergency liquidation under stale/missing margin data:** A stale snapshot never automatically authorizes unverified hedge removal. De-risking during margin-feed loss requires a separately authorized, bounded emergency liquidation policy (`OperatorCommand::Flatten` / `mm-watchdog` policy) with explicit quantity bounds, execution collars and recorded journal reasons.

### 6.5 Multi-account, group and cross-region coordination

Count every underlying balance once in firm NAV (an inclusive master reporting `$100,000` over two `$50,000` children contributes `$100,000`, not `$200,000`; an independent `$20,000` crypto account brings firm NAV to `$120,000` without making collateral fungible).

| Scope | Phase 3a (Initial commitment: Mode A) | Future extension (Mode B) |
| --- | --- | --- |
| **Strategy** | Dedicated local risk budget, position limits, collars, drawdown latches, feed validity. | Same. |
| **Execution account** | Dedicated order owner, local `AvailableFunds` + conservative reservation tracking. | Serialized shared-account arbiter only if sharing is later approved. |
| **Same-broker `MarginGroup`** | **Mode A:** Preallocated conservative capacity bounds per subaccount (without assuming unmodeled nonlinear cross-strategy offsets) + mandatory `group_excess_liquidity` safety floor (`< floor => ReducePosition` for all members). | **Mode B:** Local same-host UDS `mm-margin-coord` arbiter for dynamic headroom borrowing (target `<100 µs` benchmark; fail closed on coordinator loss). |
| **Cross-region firm** | Preallocated regional risk budgets whose sum respects firm cap + out-of-process `mm-watchdog` aggregate breaker. Synchronous WAN locking is **excluded**. | Same + slow two-phase lease reallocation. |

**Lease/budget expiry rule (critical invariant):** Distinguish *permission to initiate new risk* from *existing obligations*. Expiring a budget lease immediately revokes permission to submit new risk-increasing orders, but **never** reclaims capacity potentially consumed by resting orders, ambiguous sends or open positions. Regional reallocation requires five steps:
1. Coordinator issues lower budget with new `epoch`.
2. Region durably applies lower admission limit.
3. Region proves reconciled outstanding usage (`positions + working + ambiguous`) fits within the new limit.
4. Coordinator records acknowledged reduction.
5. Coordinator grants released capacity elsewhere.
Disconnected capacity stays allocated until the owner is fenced and external broker state is reconciled.

### 6.6 Historical margin simulation

Historical simulations must declare the versioned `MarginModel` by product and period (cash, Reg T securities, exchange/house futures schedules, isolated/cross crypto collateral, later scenario/portfolio models), log approximation bounds, and specify explicit deterministic rules for maintenance breaches (restriction, forced liquidation pricing, slippage and liquidation fees) before relying on leveraged results.

---

## 7. Worked fixtures

All monetary values are in `USD` unless noted (`Debit > 0`, `Credit < 0`, every unit sums to `0` per posting group).

### 7.1 Ledger and lifecycle fixtures

#### Fixture 1 — Equity T+1 settlement (Buy 2 AAPL @ 100, Sell 2 @ 102, no fees)
- **Buy 2 @ 100 (trade date `T`, settle `T+1`):**
  - `AAPL`: `Dr CustodyPosition +2`, `Cr ExternalCounterpartyUnits -2`
  - `USD`: `Dr PositionCostBasis(AAPL) +200`, `Cr UnsettledPayable(T+1) -200`
- **Sell 2 @ 102 (trade date `T`, settle `T+1`):**
  - `AAPL`: `Dr ExternalCounterpartyUnits +2`, `Cr CustodyPosition -2`
  - `USD`: `Dr UnsettledReceivable(T+1) +204`, `Cr PositionCostBasis(AAPL) -200`, `Cr RealizedTradingPnL -4`
- **Settlement (`T+1`):**
  - `USD`: `Dr UnsettledPayable(T+1) +200 / Cr CashAvailable -200`; `Dr CashAvailable +204 / Cr UnsettledReceivable(T+1) -204`
- **Result:** `CashAvailable delta = +4`, `RealizedTradingPnL = -4` (`+$4` gain), unsettled `0`, qty `0`.

#### Fixture 2 — Flat-price trading with fees (Buy 1 & Sell 1 @ 100, fee 1/fill)
- Buy & sell produce `RealizedTradingPnL = 0`, `CommissionExpense = +2`, `CashAvailable delta = -2`, displayed net P&L `= -$2` (fees post identically even when price return is zero).

#### Fixture 3 — Perp funding payment and revision correction (Pay 8, revised to 6)
- **Rev 0 (`source_key=(HL, acct, Funding, interval_t), rev=0`):** `Dr FundingPnL +8`, `Cr CashAvailable -8`.
- **Rev 1 (`rev=1`, supersedes Rev 0):**
  - Reversal: `Dr CashAvailable +8`, `Cr FundingPnL -8`
  - Repost: `Dr FundingPnL +6`, `Cr CashAvailable -6`
- **Result:** Net cash `-6`, net `FundingPnL = +6` (`-$6`), qty unchanged. Re-delivering Rev 0 or Rev 1 is a no-op.

#### Fixture 4 — Internal cash transfer with separate fee (500 USD A → B, fee 2 at A)
- **Depart A:** `Dr InTransitTransfer(tx1) +500 / Cr CashAvailable(A) -500`; `Dr TransferFeeExpense(A) +2 / Cr CashAvailable(A) -2`.
- **During transit:** Firm NAV reflects `500` exactly once (`InTransitTransfer +500`); firm NAV delta `= -2`.
- **Arrive B:** `Dr CashAvailable(B) +500 / Cr InTransitTransfer(tx1) -500`.
- **Result:** `InTransitTransfer = 0`, principal firm P&L `= 0`, firm NAV delta `= -2`.

#### Fixture 5 — BTC spot round trip (60,000 → 65,000 USDT, functional ccy `USDT`)
- **Buy 1 BTC @ 60,000 USDT:**
  - `BTC`: `Dr CashAvailable(BTC) +1`, `Cr AssetInventoryClearing(BTC) -1`
  - `USDT`: `Dr AssetCostBasis(BTC, USDT) +60,000`, `Cr CashAvailable(USDT) -60,000`
- **Sell 1 BTC @ 65,000 USDT:**
  - `BTC`: `Dr AssetInventoryClearing(BTC) +1`, `Cr CashAvailable(BTC) -1`
  - `USDT`: `Dr CashAvailable(USDT) +65,000`, `Cr AssetCostBasis(BTC, USDT) -60,000`, `Cr RealizedTradingPnL(USDT) -5,000`
- **Result:** `CashAvailable(BTC) = 0`, `AssetInventoryClearing(BTC) = 0`, `AssetCostBasis(BTC, USDT) = 0`, `CashAvailable(USDT) delta = +5,000`, `RealizedTradingPnL(USDT) = -5,000` (`+$5,000` gain).

#### Fixture 6 — Appreciated BNB used for spot fee (Buy 10 BNB @ 500 USDT; pay 0.1 BNB fee @ FMV 600 USDT)
- **Buy 10 BNB @ 500 USDT:**
  - `BNB`: `Dr CashAvailable(BNB) +10`, `Cr AssetInventoryClearing(BNB) -10`
  - `USDT`: `Dr AssetCostBasis(BNB, USDT) +5,000`, `Cr CashAvailable(USDT) -5,000`
- **Pay 0.1 BNB fee (recorded FMV `600 USDT/BNB` → FMV `60`, historical basis `50`, disposal gain `+10`):**
  - `BNB`: `Dr AssetInventoryClearing(BNB) +0.1`, `Cr CashAvailable(BNB) -0.1`
  - `USDT`: `Dr CommissionExpense(USDT) +60`, `Cr AssetCostBasis(BNB, USDT) -50`, `Cr RealizedAssetDisposalPnL(USDT) -10`
- **Result:** `CashAvailable(BNB) = 9.9` (exact native reduction), `AssetCostBasis(BNB, USDT) = 4,950` (exact basis of remaining `9.9 BNB`), `CommissionExpense = +60`, `RealizedAssetDisposalPnL = -10` (`+10` gain). NAV drops from `11,000` to `10,940` (`-60`), matching `Capital(10,000) + Realized(-50) + Unrealized(9.9*600 - 4,950 = +990) = 10,940`.

#### Fixture 7 — ES partial close, daily settlement, sweep and final close (`$50/pt`, `DailySettlementReset`)
- Start: `CashAvailable = +50,000`, `ExternalCapital = -50,000`.
- **E1 (10:00 CT, `D`):** Buy 2 ES @ 100, fee `2.50` → `Dr CustodyPosition(ES) +2 / Cr ExternalCounterpartyUnits(ES) -2`; `Dr CommissionExpense +2.50 / Cr CashAvailable -2.50`. (`qty=+2, basis=100, recognized_cycle_variation=0`).
- **E2 (11:00 CT, `D`):** Sell 1 ES @ 104, fee `1.25` → `Dr ExternalCounterpartyUnits(ES) +1 / Cr CustodyPosition(ES) -1`; `Dr UnsettledVariation(D) +200 / Cr RealizedTradingPnL -200`; `Dr CommissionExpense +1.25 / Cr CashAvailable -1.25`. (`qty=+1, basis=100, recognized_cycle_variation=+200`).
- **E3 (`D`):** `SettlementPricePublished(acct, ES, D, cycle, 103)` then `SettlementCycleFinalized(acct, ES, D, cycle)`:
  - Authoritative full-cycle variation: Buy 2 @ 100 → settle 103 (`+300`) + Sell 1 @ 104 → settle 103 (`+50`) `= +350`.
  - Incremental posting: `finalization_delta = 350 - 200 = +150` → `Dr UnsettledVariation(D) +150 / Cr VariationSettlementPnL -150`.
  - Reset carried `settlement_basis = 103`. Re-delivery or subsequent matching `BrokerConfirmed` for the same cycle posts `0` delta.
- **E4 (`D`):** `VariationCashSettled(D)` → `Dr CashAvailable +350 / Cr UnsettledVariation(D) -350`.
- **E5 (`D+1`):** Sell 1 ES @ 102, fee `1.25`:
  - `ES`: `Dr ExternalCounterpartyUnits(ES) +1 / Cr CustodyPosition(ES) -1`
  - `USD`: `1*(102-103)*50 = -50` → `Dr RealizedTradingPnL +50 / Cr UnsettledVariation(D+1) -50`; `Dr CommissionExpense +1.25 / Cr CashAvailable -1.25`; sweep `Dr UnsettledVariation(D+1) +50 / Cr CashAvailable -50`.
- **Result & closing assertions:** Gross P&L `= +300`, total fees `= 5.00`, net P&L `= +295.00`, `CashAvailable = 50,295.00`, `CustodyPosition(ES) = 0`, `ExternalCounterpartyUnits(ES) = 0`, `remaining_basis = 0`, `UnsettledVariation = 0`.

#### Fixture 8 — ES fill after settlement-price publication on same trade date (`$50/pt`)
- **14:30 CT (`D`):** Buy 1 ES @ 100 (`qty=+1, trade_date=D`).
- **15:00 CT (`D`):** `SettlementPricePublished(acct, ES, D, cycle, 103)` — records official price `103`; does **not** reset basis.
- **15:30 CT (`D`):** Buy 1 ES @ 105 (`qty=+2, trade_date=D`).
- **End of clearing cycle (`D`):** `SettlementCycleFinalized(acct, ES, D, cycle)`:
  - Contract 1 variation: `1 * (103 - 100) * 50 = +150`
  - Contract 2 variation: `1 * (103 - 105) * 50 = -100`
  - Net variation: `+50` → `Dr UnsettledVariation(D) +50`, `Cr VariationSettlementPnL -50`.
- **Result:** Carried `qty = +2`, carried `settlement_basis = 103.00` (not `104.00`), variation `= +$50`.

#### Fixture 9 — Busted fill preceding a previously flat position (Equities, WAC)
- **As-observed sequence (ignoring settlement lag for clarity):**
  - `F1`: Buy 100 AAPL @ 100 → `qty=+100, basis=+10,000, Cash=-10,000`.
  - `F2`: Sell 100 AAPL @ 110 → `qty=0, basis=0, RealizedPnL=-1,000 (+1,000), Cash=+1,000` *(historically flat!)*.
  - `F3`: Buy 50 AAPL @ 120 → `qty=+50, basis=+6,000, RealizedPnL=-1,000 (+1,000), Cash=-5,000`.
- **`F4`: Exchange busts `F1`!**
  - Replay from verified checkpoint strictly preceding `F1` over corrected stream `[F2, F3]`:
    - `F2` opens short `-100 @ 110` (`basis=-11,000, Cash=+11,000`).
    - `F3` covers `+50 @ 120` → realizes `50*(110-120) = -500` (`RealizedPnL=+500`), leaving `qty=-50, basis=-5,500, Cash=+5,000`.
  - **Append-only delta postings at `F4`:**
    - `AAPL`: `Dr ExternalCounterpartyUnits +100`, `Cr CustodyPosition -100` (`+50 -> -50`).
    - `USD`: `Dr CashAvailable +10,000` (`-5,000 -> +5,000`), `Cr PositionCostBasis(AAPL) -11,500` (`+6,000 -> -5,500`), `Dr CorrectionRealizedPnL +1,500` (`RealizedPnL` moves from `+$1,000` to `-$500`). Sum USD `= 0`.
  - **Result:** Final `qty = -50`, `remaining_basis = -5,500` (`50 @ 110`), net realized P&L `= -$500`, live risk halts pending operator acknowledgment.

#### Fixture 10 — OCC adjusted call exercise (`1 XYZ1 50C`, paid `$800` premium)
- Settlement (`OptionSettlement::Physical { deliverable: DeliverableSpec::Basket(...) }`): `100 XYZ + 25 SPIN + $125.50 USD` for strike cash `$50 * 100 = $5,000.00`.
- **Single atomic `PostingGroup`:**
  - `XYZ1_50C`: `Dr ExternalCounterpartyUnits +1 / Cr CustodyPosition -1`
  - `XYZ`: `Dr CustodyPosition +100 / Cr ExternalCounterpartyUnits -100`
  - `SPIN`: `Dr CustodyPosition +25 / Cr ExternalCounterpartyUnits -25`
  - `USD`: `Cr UnsettledPayable(T+1) -5,000.00`, `Dr UnsettledReceivable(T+1) +125.50`, `Cr PositionCostBasis(XYZ1_50C) -800.00`, `Dr PositionCostBasis(XYZ) +X`, `Dr PositionCostBasis(SPIN) +Y` where `X + Y = 5,674.50` allocated deterministically by recorded exercise-date FMV weights with rounding residual to `XYZ`. Sum USD `= 0.00`.

#### Fixture 11 — Missing, delayed and revised commission (IBKR `execDetails` / `CommissionAndFeesReport`)
- **T0 (`Fill`, `EconomicEventId=E1`, no broker fee):** Accrue estimate `1.25`: `Dr CommissionExpense(Estimated) +1.25 / Cr AccruedFeePayable -1.25`.
- **T1 (`CommissionReport(E1, rev=0, actual=1.40)`):** Reverse estimate (`Dr AccruedFeePayable +1.25 / Cr CommissionExpense(Estimated) -1.25`) + post observed (`Dr CommissionExpense(Observed) +1.40 / Cr CashAvailable -1.40`).
- **T2 (`CommissionReport(E1, rev=1, actual=1.35)`):** Reverse rev 0 (`Dr CashAvailable +1.40 / Cr CommissionExpense(Observed) -1.40`) + post rev 1 (`Dr CommissionExpense(Observed) +1.35 / Cr CashAvailable -1.35`).
- **Result:** Net fee `= 1.35`, `AccruedFeePayable = 0`, re-delivering `rev=0` or `rev=1` is a no-op. If `CommissionReport` arrives before `Fill`, it stages by `EconomicEventId` / `exec_id` and suppresses duplicate estimation.

#### Fixture 18 — Asset-paid commission revision requiring dependent WAC recomputation (`functional_ccy = USDT`)
- **As-observed sequence (BNB fee FMV `500 USDT/BNB` at `T2`):**
  - `T1`: Buy `0.20 BNB` @ `500` (`100 USDT`) → `qty=0.20, basis=100, WAC=500, Cash=-100`.
  - `T2`: Pay `0.10 BNB` commission (basis `50`, FMV `50`, disposal gain `0`) → `qty=0.10, basis=50, WAC=500, CommissionExpense=+50`.
  - `T3`: Buy `0.10 BNB` @ `700` (`70 USDT`) → `qty=0.20, basis=120, WAC=600, Cash=-170`.
  - `T4`: Sell `0.10 BNB` @ `800` (`80 USDT`) → releases `60` basis, realizes `+20 USDT` (`RealizedTradingPnL=-20`), remaining `qty=0.10, basis=60, WAC=600, Cash=-90`.
- **`T5`: Broker revises `T2` commission from `0.10 BNB` to `0.05 BNB` (FMV `25 USDT`, `effective_ts_ns = T2`, `observed_ts_ns = T5`, `provenance = Observed`):**
  - Recompute from verified checkpoint strictly preceding `T2` over `[T2_rev1, T3, T4]` (corrected replay recalculates from `T2`, while observed replay preserves engine decisions through `T4`):
    - `T2_rev1`: `qty=0.15, basis=75, WAC=500, CommissionExpense=+25`.
    - `T3`: `qty=0.25, basis=145, WAC=580`.
    - `T4`: Sell `0.10 BNB` @ `800` releases `58` basis, realizes `+22 USDT`, leaving `qty=0.15, basis=87, WAC=580`.
  - **Append-only delta postings at `T5`:**
    - `BNB`: `Dr CashAvailable(BNB) +0.05 / Cr AssetInventoryClearing(BNB) -0.05` (`0.10 -> 0.15`).
    - `USDT`: `Cr CommissionExpense -25` (`+50 -> +25`), `Dr AssetCostBasis(BNB, USDT) +27` (`+60 -> +87`), `Cr CorrectionRealizedPnL -2` (`+20 -> +22`). Sum USDT `= 0`.
  - **Result:** `CashAvailable(BNB) = 0.15`, `AssetCostBasis = 87` (`WAC = 580`, not naive `85`/`566.67`), total realized gain `= +22 USDT` (not `20`), net commission `= 25 USDT`.

#### Fixture 19 — Out-of-order revisions and separated broker revision IDs (`FullReplacement` vs `IncrementalDelta`)
- **Setup:** Venue adapter maps IBKR execution revisions `0001.01.01`, `0001.01.02`, `0001.01.03` to one stable `EconomicEventId = E_1` with revisions `0, 1, 2` while retaining each verbatim `ExternalEventId`.
- **Arrival order (`FullReplacement`):** `Rev 2` → `Rev 0` → `Rev 1` → `Rev 2` (duplicate):
  1. `Rev 2` applies immediately (`applied_revision = 2`, `seen[2] = hash_2`).
  2. `Rev 0` (`0 < 2`): recorded in audit/seen-revision table; does **not** overwrite `Rev 2`.
  3. `Rev 1` (`1 < 2`): recorded in audit/seen-revision table; does **not** overwrite `Rev 2`.
  4. Duplicate `Rev 2`: matching `hash_2` → idempotent no-op (differing hash → `ReconciliationMismatch` hard halt).
- **Arrival order (`IncrementalDelta`):** `Rev 2` arrives before `Rev 0`/`Rev 1` → staged in bounded pending-revision store (with durable spillover) until `Rev 0` and `Rev 1` arrive, then applied strictly `0 → 1 → 2`.

### 7.2 Margin, reservation and risk behavioral fixtures

| # | Scenario | Initial state | Proposed action / event | Required decision & post-state |
| --- | --- | --- | --- | --- |
| **12** | **Two simultaneous reducing orders** | Long `100 AAPL`, working sell `80` (`PendingSubmit`/`Resting`). | Strategy submits another sell `80`. | Combined worst-case fill leaves `-60` (reverses sign). Classified `RiskIncreasingOrUnknown` — **rejected** under margin distress. At most `20` qualifies as `RiskReducing`. |
| **13** | **Closing one leg of a hedged spread** | Long `1 ESZ6`, Short `1 ESH7` (spread IM `$1,500`, outright IM `$12,000`). | Strategy submits sell `1 ESZ6`. | Portfolio IM rises `$1,500 → $12,000` (`+$10,500`); directional exposure rises. Classified `RiskIncreasingOrUnknown` — **blocked** from `RiskReducing` bypass. (By contrast, selling fully paid cash equity with `0 -> 0` margin satisfies `RiskReducing`.) |
| **14** | **Delayed snapshot & unknown-coverage arithmetic** | `local_capacity = $200k`, `reported_available_funds = $100k` (`SnapshotCoverage::Unknown`). Order A (`$60k` IM) acked (`total_local_usage = $60k`, `potentially_unreflected = $60k`). | Safety window elapses; delayed snapshot arrives still reporting `$100k` (`Unknown`). Order B (`$60k` IM) submitted. | Elapsed time does **not** release A's reservation: `admissible_capacity = min($200k - $60k, $100k - $60k) = min($140k, $40k) = $40k < $60k`. Order B is **rejected**; reconciliation warning logged. |
| **15** | **Non-atomic replacement** | Working order IM `$40k`; replacement IM `$45k` (additive model). | Replace submitted. | If `VenueCapabilities::mutually_exclusive_replace == true` (covering in-flight partial fills): reserve `$45k`. If `false` (cancel + new submit): reserve `$85k` until parent cancel is confirmed. Nonlinear portfolio models evaluate all feasible resulting portfolio states. |
| **16** | **Regional budget expiry with resting orders** | Region `tok` budget `$80k`, active usage `$50k` (resting + open). | Lease expires / coordinator issues epoch `N+1` shrink to `$40k`. | `tok` blocks all new risk-increasing orders immediately; coordinator **cannot** grant `$40k` to `use1` until `tok` confirms reconciled usage `<= $40k`. |
| **17** | **External deposit during drawdown** | `HWM = $100k`, `NAV = $80k` (`-$20k` dollar DD, `-20%` unitized DD, `ReducePosition` latch active). | External deposit `+$100k` arrives. | Flow-adjusted dollar HWM shifts to `$200k` (`-$20k` dollar DD preserved); unitized NAV (`0.80`) issues `125k` units (`180k / 225k = 0.80`, `-20%` TWR DD preserved). `ReducePosition` latch remains **active**. |

---

## 8. Remaining lifecycle & implementation checklist

Before freezing Phase 0 crates (`mm-types`, `mm-refdata`, `mm-accounting`, `mm-risk`):

- [ ] **Equities corporate actions:** Formalize exact posting tables for stock splits (qty scaling, preserved total basis, cash-in-lieu fractional disposal), dividend entitlement (`ex_date` receivable vs `pay_date` cash + withholding tax) and short locate/borrow daily accrual.
- [ ] **Futures & crypto edge cases:** Formalize negative-price linear variation tests, CME holiday trade-date rollover, physical-delivery restriction gates (auto-block holding past first notice day), separate close/open legs on rolls, crypto cross vs isolated forced liquidation and insurance-fund/ADL fills.
- [ ] **Valuation & FX policy:** Formalize reporting-currency translation reconciliation (explicit realized vs unrealized FX split when holding EUR assets funded with USD capital), asynchronous session closes and incomplete-valuation risk behavior.
- [ ] **Replay & crash-recovery verification:** Golden expect tests replaying Fixtures 1–19 twice (idempotency), across `LedgerCheckpoint` restore, and comparing live-shaped vs simulated inputs with identical economic content.
- [ ] **Blueprint alignment:** Sync [[projects/mm-v05/mm-v05-architecture|MM v05 Architecture Blueprint]] §3.1 (`OptionSpec.settlement`, `Qty(i128)` at accounting boundary, `Money` `1e12` scale) and §6.1 (`Attribution` replacing `StrategyId::Manual`) once Revision 0.4 is signed off.

---

## 9. Questions requiring broker evidence

IBKR is the first candidate. Its [proprietary trading group overview](https://www.interactivebrokers.com/en/accounts/proprietary-trading-group.php) describes strategy-specific limits. The [published zero deposit minimum](https://www.interactivebrokers.com/en/accounts/required-minimums.php) applies to the trading group master. It establishes neither MM eligibility nor subaccount trading capital. Outreach is pending.

1. Can one operator at a newly formed US entity run automated strategy-specific subaccounts? Confirm account limits, minimums, fees, product permissions and the linked-account fallback.
2. Which balances, offsets, sweeps, margin rules and liquidation actions apply by account, segment and consolidated group? What can be transferred, when, and through which interface?
3. Which API sessions can see, trade, cancel and reconcile each account? Verify consolidated fields, `reqAccountSummary` (3-minute cadence) vs `reqAccountUpdates` coverage and freshness, timestamps, statement coverage, `CommissionAndFeesReport` / revised `execId` behavior, broker displayed average-cost conventions, authentication, reconnects, paper parity and external market-data requirements.
4. Can independent strategies carry opposing positions? Separately, how are unintended self-matches prevented across common ownership, including manual orders and different routes? Confirm broker controls and access to [CME Globex self-match prevention](https://www.cmegroup.com/solutions/market-access/globex/trade-on-globex/faq-self-match.html). Separate account IDs alone do not establish protection.

---

## 10. Review, disagreement log and completion

Destin requires agreement from both reviewers on the same final revision before this specification is considered implementation-ready. Agreement on broad direction is insufficient. Design agreement does not authorize deployment or trading.

| Reviewer | Revision accepted | Disposition | Outstanding evidence |
| --- | --- | --- | --- |
| 6.3 Astra | Rev 0.4 (2026-12-11) | Accepted Rev 0.4 | None for design sign-off |
| Gemini 4 Neon | Rev 0.4 (2026-12-11) | Accepted Rev 0.4 | None for design sign-off |

### Final design review of Revision 0.4 · 2026-12-11

Both reviewers accepted the same revision. Astra verified that §5.3 keeps the transferred quantity in native units and the matched basis in the entity’s functional currency. Section 5.5 requires effective time, observation time, engine sequence and provenance on every economic event. Fixture 18 applies the correction to T2 while preserving the decisions made before its arrival at T5. This closes both review items from Revision 0.3. The Phase 0 checklist in §8 and broker qualification in §9 remain open.

### Astra review of Revision 0.3 · 2026-12-11

The Round 3 design choices are accepted. Independent arithmetic checks reconciled the revised fixtures, including the ES closing balances and the BNB basis correction. A small independent model checked all 12 distinct delivery orders of revisions `[0, 1, 2, 2]` under each revision mode. Implementation replay and broker qualification remain open under §§8–9.

Revision 0.3 required two corrections, both resolved in Revision 0.4.

1. **§5.3, internal spot transfer.** Remove “both in the entity's `functional_ccy`”. Carry the quantity in `InTransitTransfer` in the asset's native unit and its matched historical basis in `InTransitBasis` in the entity's functional currency. For 1 BTC with USD 60,000 basis, preserve 1 BTC in transit and USD 60,000 of basis. Count the asset once in NAV and recognize no transfer gain.
2. **§5.5, event timing.** Restore the Revision 0.2 requirement that each economic event retain `effective_ts_ns`, `observed_ts_ns`, `engine_seq` and `provenance` alongside the new lineage fields. Fixture 18 revises the fee effective at T2 but records the correction at T5. Corrected replay recalculates from T2 while observed replay preserves decisions through T4.

### Resolved disagreements log (Rounds 1–3)

| # | Question | Alternatives | Decisive example | Resolution | Affected sections |
| --- | --- | --- | --- | --- | --- |
| 1 | Spot clearing P&L realization | Pure Selinger `SpotFxClearing` only vs explicit matched basis release | Buy 1 BTC @ 60k, sell @ 65k leaves `RealizedTradingPnL = 0` without release | Track `AssetCostBasis(asset, functional_ccy)` and release matched basis into `RealizedTradingPnL` / `RealizedAssetDisposalPnL` on sale, cross-trade or asset-paid fee | §§5.1–5.3, Fixtures 5–6 |
| 2 | Fixed-point intermediate rounding | Rescale/round after every multiplication vs wide intermediate `mul_div` | `1e-9 * 1e-6 * 1000 = 1e-12` truncates to `0` if rounded after first product | Wide checked `mul_div` rounding strictly at the economically specified boundary; keep archive `Qty` compact `i64` where lossless, widen to `i128` in accounting | §4.1 |
| 3 | CME settlement event model & incremental delta | Single `DailySettlement` vs 3-event lifecycle + explicit incremental formula | 14:30 buy @ 100, 15:00 settle @ 103, 15:30 buy @ 105 → carried basis `103`; Fixture 7 intraday `+200` + full-cycle `+350` → finalization delta `+150` | Split into `SettlementPricePublished`, `SettlementCycleFinalized`, `VariationCashSettled` keyed by `(Venue, AccountId, InstrumentId, trade_date, clearing_cycle, EventKind)`; post `finalization_delta = authoritative_cycle_variation - variation_already_recognized_for_cycle`; reconcile `BrokerConfirmed` onto same obligation | §5.3, Fixtures 7–8 |
| 4 | Correction classification & replay scope | Reversal-repost by event kind + replay from last flat point vs economic-dependency classification + replay strictly before earliest affected event | Bust `F1` preceding flat `F2` leaves short `-50 @ 110`; revising `0.10 -> 0.05` BNB commission before subsequent buy/sell changes WAC `566.67 -> 580` and gain `20 -> 22` | Classify by economic dependency (inventory/basis/entitlement impact requires dependent replay from verified checkpoint strictly preceding earliest affected event) | §5.5, Fixtures 9, 18 |
| 5 | Functional currency ownership & historical valuation | Per-account `functional_ccy` vs one `functional_ccy` per `LegalEntityId` | Internal transfer of `1 BTC` (`$60k` USD basis) to USDT-functional account @ `1.02` creates basis/FX ambiguity | One accounting `functional_ccy` per `LegalEntityId` for Phase 0; distinguish immutable historical transaction valuation from pure `Valuation` revaluation | §§5.3, 6.1 |
| 6 | Event identity & out-of-order revisions | Single `ExternalEventId` key vs separated `EconomicEventId` + `ExternalEventId` | IBKR revision suffix changes `execId`; arriving `Rev 2 -> Rev 0 -> Rev 1 -> Rev 2` must not overwrite `Rev 2` | Separate `EconomicEventId`, `ExternalEventId`, `Revision`, `RevisionSemantics` (`FullReplacement \| IncrementalDelta`), `PayloadHash` | §5.5, Fixture 19 |
| 7 | Unwatermarked snapshot arithmetic & `PendingReplace` | Release after lag window + ambiguous `min` + `atomic_modify` bool vs explicit `SnapshotCoverage` + conservative `admissible_capacity` + `mutually_exclusive_replace` | Local `$200k`, reported `$100k` (`Unknown`), unreflected `$60k`: `min(140k, 100k)` wrongly passes second `$60k`; non-atomic replace can fill `$85k` | `admissible_capacity = min(local_capacity - total_local_usage, reported_available_funds - potentially_unreflected_usage)`; nonlinear models evaluate feasible portfolio states; `mutually_exclusive_replace` must cover in-flight partial fills | §6.3, Fixtures 14–15 |
| 8 | Risk-reducing exemption definition | Single-instrument `\|qty\|` reduction OR strict margin drop vs conservative portfolio-level non-increasing constraints + strict exposure reduction | ES calendar spread unhedging raises IM `$1.5k -> $12k`; two sells of 80 on long 100 flip `-60`; selling paid cash equity keeps margin `0 -> 0` | Three classes (`Cancel`, portfolio-proven `RiskReducing` allowing `0 -> 0` margin with strict exposure reduction, `RiskIncreasingOrUnknown`) + bounded emergency policy | §6.4, Fixtures 12–13 |
