# MM v05 planning sequence

Status: in progress

**Pause the design roundtables after component 4.** Before starting component 5, run a small offline test that exercises the first four designs together. This is the first point where we can check whether instrument identity, stored market data, event ordering and accounting agree on the same history.

The reviewers accepted and Destin confirmed [[projects/mm-v05/margin_and_accounting/mm-v05-margin-and-accounting|Accounting Rev 0.4]], [[projects/mm-v05/event-engine/mm-v05-event-engine|Event Engine Rev 0.3]], [[projects/mm-v05/instrument-identity/mm-v05-instrument-identity|Instrument Identity Rev 0.3]], [[projects/mm-v05/capture-and-storage/mm-v05-capture-and-storage|Capture and Storage Rev 0.3]], [[projects/mm-v05/order-book/mm-v05-order-book|Order Book Rev 0.2]], [[projects/mm-v05/oms/mm-v05-oms|OMS Rev 0.2]], [[projects/mm-v05/exchange-simulation/mm-v05-exchange-simulation|Exchange Simulation Rev 0.2]], and [[projects/mm-v05/signals/mm-v05-signals|Signals Rev 0.2]]. **Components 1–7 are committed and audited in `mm_v05@fbde26e`** (`355/355` tests). **Component 8 (`mm-signals`) Phase 0 implementation and single Gemini Neon `XHigh` read-only audit are complete** in `mm_v05` working tree (`416/416` workspace tests passing across `dev` and `dst`, zero clippy/deny warnings), ready for local commit and **Component 9 (`mm_py` research framework, model fitting and deployment parity)** roundtable.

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
| 9 | Research framework, model fitting and deployment parity | Monte + QPL |
| 10 | Live runtime, recovery and operational infrastructure | Monte primarily |

## Checkpoint after component 4

Use one crypto instrument and one listed future. Start with a short, fixed input history for each.

1. Resolve each instrument against the reference data available at the time. Write the market events to `MMB1` and read them back. Check identities, timestamps and packet boundaries against the originals.
2. Replay the events through the engine with a timer and a scripted fill. Check the order of observations and the resulting ledger postings against hand-worked expectations.
3. Repeat from the start and from a checkpoint taken before the fill. Require identical ordered outputs and final state in all three runs.

**Before resuming with component 5**, record what ran, which assumptions failed and what remains untested. Resolve any disagreement between the four designs that would change how the order book consumes events.

The scripted fill leaves matching and order management for later. The [[projects/mm-v05/mm-v05-architecture#9. Phased Delivery Roadmap|Phase 2 trading proof]] still covers risk, order management, simulated execution, accounting and Python readback. The [[projects/mm-v05/event-engine/mm-v05-event-engine#13. Implementation and evidence checklist|event engine verification checklist]], [[projects/mm-v05/instrument-identity/mm-v05-instrument-identity#11. Implementation and evidence checklist|instrument identity verification checklist]] and [[projects/mm-v05/capture-and-storage/mm-v05-capture-and-storage#11. Implementation and evidence checklist|capture and storage verification checklist]] remain open.
