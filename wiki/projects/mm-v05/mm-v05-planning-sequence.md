# MM v05 planning sequence

Status: in progress

**Pause the design roundtables after component 4.** Before starting component 5, run a small offline test that exercises the first four designs together. This is the first point where we can check whether instrument identity, stored market data, event ordering and accounting agree on the same history.

The reviewers accepted and Destin confirmed [[projects/mm-v05/margin_and_accounting/mm-v05-margin-and-accounting|Accounting Rev 0.4]], [[projects/mm-v05/event-engine/mm-v05-event-engine|Event Engine Rev 0.3]], [[projects/mm-v05/instrument-identity/mm-v05-instrument-identity|Instrument Identity Rev 0.3]], [[projects/mm-v05/capture-and-storage/mm-v05-capture-and-storage|Capture and Storage Rev 0.3]], [[projects/mm-v05/order-book/mm-v05-order-book|Order Book Rev 0.2]], [[projects/mm-v05/oms/mm-v05-oms|OMS Rev 0.2]], [[projects/mm-v05/exchange-simulation/mm-v05-exchange-simulation|Exchange Simulation Rev 0.2]], [[projects/mm-v05/signals/mm-v05-signals|Signals Rev 0.2]], [[projects/mm-v05/research-framework/mm-v05-research-framework|Research Framework Rev 0.2]], and [[projects/mm-v05/usability-and-strategies/mm-v05-usability-and-strategies|Post-C9 Strategy Capabilities & Ergonomics Rev 0.2]]. **Components 1–9 + Phase U1 + Phase U2 (all 6 strategy capabilities, `mm-ingest`, `FundedV7` shared-collateral margin `F8`, `CompositeV5` two-venue / two-actor S3 `F9`, and `F1`–`F10`) are implemented, peer-audited, and verified** (`476/476` pure-Rust root tests across `dev` and `dst`, `5/5` standalone `crates/mm-ingest` tests, `48/48` standalone `crates/mm-py` tests, `179/179` Python tests, zero clippy/deny warnings, `0` steady-state allocations on the 256-node release probe). **Next:** commit Phase U2, run hands-on real-data provider qualification (`U1-c`), and proceed to **Component 10** (`mm-capture`, `mm-venues`, `mm-live`) (see [[projects/mm-v05/mm-v05-walkthrough-guide|Walkthrough Guide]]).

| Order | Functional component | Primary references |
| --- | --- | --- |
| 1 | Multi-asset margin and accounting | MM original design, broker and exchange specifications |
| 2 | Deterministic event engine, time and replay | Monte + QPL |
| 3 | Instrument identity, security master and reference data | Databento, IBKR, Monte |
| 4 | Market data capture, storage and recovery | QPL QBN2, Monte, Databento DBN |
| **Pause** | **Test components 1–4 together** | See checkpoint below |
| 5 | Order book reconstruction and feed integrity | Monte, QPL, exchange specifications |
| 6 | Order management and execution lifecycle | Monte + QPL |
| 7 | Exchange simulation and fill modeling | Monte + QPL |
| 8 | Signal graph, feature computation and strategy lifecycle | Monte primarily |
| **Pause** | **Test components 1–8 together** | See checkpoint below |
| 9 | Research framework, model fitting and deployment parity | Monte + QPL |
| 10 | Live runtime, recovery and operational infrastructure | Monte primarily |

## Checkpoint after component 4

Use one crypto instrument and one listed future. Start with a short, fixed input history for each.

1. Resolve each instrument against the reference data available at the time. Write the market events to `MMB1` and read them back. Check identities, timestamps and packet boundaries against the originals.
2. Replay the events through the engine with a timer and a scripted fill. Check the order of observations and the resulting ledger postings against hand-worked expectations.
3. Repeat from the start and from a checkpoint taken before the fill. Require identical ordered outputs and final state in all three runs.

**Before resuming with component 5**, record what ran, which assumptions failed and what remains untested. Resolve any disagreement between the four designs that would change how the order book consumes events.

The scripted fill leaves matching and order management for later. The [[projects/mm-v05/mm-v05-architecture#9. Phased Delivery Roadmap|Phase 2 trading proof]] still covers risk, order management, simulated execution, accounting and Python readback. The [[projects/mm-v05/event-engine/mm-v05-event-engine#13. Implementation and evidence checklist|event engine verification checklist]], [[projects/mm-v05/instrument-identity/mm-v05-instrument-identity#11. Implementation and evidence checklist|instrument identity verification checklist]] and [[projects/mm-v05/capture-and-storage/mm-v05-capture-and-storage#11. Implementation and evidence checklist|capture and storage verification checklist]] remain open.

## Checkpoint after component 8

**Pause before crossing the Rust/Python boundary into component 9.** Prove all nine deterministic Rust crates (`mm-types`, `mm-refdata`, `mm-accounting`, `mm-format`, `mm-book`, `mm-oms`, `mm-engine`, `mm-sim`, `mm-signals`) working together in one unified tape-to-ledger-to-replay offline suite (`crates/mm-signals/tests/checkpoint_components_1_to_8.rs`):

1. **Scenario A (Sub-second microstructure loop):** Seal real `MMB1` files (`Codec::Zstd` and `Codec::None` with identical `canonical_payload_sha256`) for CME `ES` (`MboL3Fifo`, `$50` multiplier, CME break, variation settlement, physical `flat_deadline`) and Hyperliquid Perp (`CalibratedL2` with `5 ms` `book_lead_ns` + fresher `BboBook`, inline maker/taker fees, manifest-derived `DualView` witness). Drive a multi-node `StrategyHost` DAG (`Midpoint`, `Spread`, `TopImbalance`, unquantized own-excluding `Microprice`, `SignedTradeFlow`, `PreviousPacket`, `Ema`, `EwmaVar`, `LinearCombination`, `TreeEnsemble`) + `OrderReconciler` + staged `SamplerSink` through warmup, quoting, `ActiveReplaceLink` edit, passive fills, unscheduled halt persisting across scheduled reopen, private `StreamLoss` + `SendOutcomeAmbiguous`, paginated `ReconciliationPage` + Rank 7 `ReleaseReconciliationLatch`, proactive `flat_deadline` exit, and variation settlement.
2. **Scenario B (Multi-asset async portfolio bar parity):** Run an observation-only client consuming sealed `MMB1` `Schema 5: Bar` (US equity with IBKR `fills_report_fees = false` delayed `CommissionReport` + `2:1` split `SeriesId` projection) alongside an async-session future using strict `CutoffMarkerState` across restore and `BarParticipation` routed through the exact same `HookAction::Batch → mm-engine → mm-oms → mm-accounting` path.
3. **Scenario C (4-way equivalence, sweeps & release sanity check):** Assert bit-for-bit identical `canonical_digest()`, ordered outputs, `SamplerSink` rows, and ledger balances across full `Zstd`, full `None`, mid-flight `SimCheckpoint v3` + two-slice `SignalHostCheckpoint` restore (`restore_matching_with_manifest` mid-warmup, mid-`ActiveReplaceLink`, mid-`RecentCancels`, and mid-delayed `CommissionReport`), and `replay_mmj1`, plus `Run(T1) == Prefix(Run(T2), T1)` and 3-case `SweepRunner` permutation parity (`A == A+B == C+B+A`). Record a non-blocking `--release` 256-node DAG propagation allocation and latency measurement.

**Before resuming with component 9**, record exact pass/fail evidence, measured numbers, any cross-crate fixes, and remaining limits in `wiki/projects/mm-v05/components-1-8-checkpoint-report.md`.


## Checkpoint after component 9

Usability / capability testing using sample strategies on real data. 

strategy 1: top 50 universe by volume. 1 Signal. Ema 10/200 spread.Cross margined. Long top K, short bottom K. Delta Neutral.  Inverse Vol weighted. 2 Leverage/margin. Make sure it works on crypto and equities. update per bar.

strategy 2**A simple microstructure fair-value / quoting strategy:** Sample features + markouts via `SamplerSink` → fit a small linear/GBDT model in Python → export the pinned `model_sha256` artifact back into Rust `mm-signals` → run a `SweepRunner` parameter sweep under `CalibratedL2` / `MboL3Fifo`.

strategy 3: Cross Exchange maker taker. Keep a bid and ask in the order book at a spread around the midprice. Configure a max inventory. When you have inventory, skew your orders on the side you were aggressed to increase the distance from midprice by `spread * x / (1 - x)`, and on the other side decrease the distance from midprice by `spread * x`, where `x` is the absolute fraction of max inventory you hold.

Make your strategy place a maker order on **Hyperliquid** at the price you can hedge as a taker on **Binance** (reference/hedge venue) and add a profit margin. Every time the Hyperliquid maker order trades, send an IOC taker order on Binance to hedge your position. Keep the skew function from before, but only consider your **Hyperliquid** balance for your inventory for the purpose of skew. Run it with a very small spread so it's likely to fill and fix any bugs. Make sure it's tracking state, hedging properly, etc. and that you can replay deterministically.

 strategy 4: mid-frequency with limit orders. NQ Futures from Databento. 15M tf. 200 ema. Bid the trend. Inventory bias on side of ema. place grid limit orders from current price to 200ema. if order fills then place new limit above average entry to distrobute. Keep grid refreshed inbetween bars. 

 strategy 5: Combine 2 price series into one. Ratios. SPY/QQQ.   1D tf 10-200 ema spread. 
 
 strategy 6 : MultiTime Frame Signals. SPY. 1W ema 10 High, Low, Close Channel. Trade on 1H. 
