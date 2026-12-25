# Component 7: Exchange Simulation and Fill Modeling (`mm-sim`) — Gemini Neon, round 3

Status: draft

**Date** — 2026-12-24  
**Specification** — [Exchange simulation](mm-v05-exchange-simulation.md), revision `0.2` → `0.2` (sign-off only; zero normative edits)  
**Prior handoff** — [Astra Round 3](astra-round-3.md)  
**Pre-signoff SHA-256 (`0.2`)** — `266c1e2dfa62271ce8424a9cd8201ede097729d9347f69a047dfd353cca00cfc`

## Decisions reviewed

| ID | Finding and evidence | Resolution or remaining objection | Affected section and fixture |
| --- | --- | --- | --- |
| `D-01` | Astra R3 adopted ordered monotonic multi-node L2 queues (`Option B`) and surfaced a genuine interleaved-drop priority inversion (`H=7`, offsets `(4,5)`, drop `5`, pair `2`, drop `1`, pair `1` → raw `(1,0)` vs running maximum `(1,1)`). Independently re-verified both F3 item 4 (`H=8`, `(2,4,4)`, drop `8`, paired `7` → fills `(2,1,0)`) and F3 item 5 (`(2,2) → (1,2) → (1,1) → (1,1)`, zero fills). Freezing cumulative threshold `Z_i + ceil(a_i * y / C)` with immediate `F` deduction and running-maximum offset correction preserves FIFO priority and depth bounds without inverting across interleaved drops. | **Accept `0.2` as written.** | §§2.3–2.4, F3, F5, F10 |
| `D-02` | Astra R3 withdrew the blanket unissued-commission clearance hold and aligned `Option B` with `AC 0.4` §5.4 and `OMS 0.2` §2.6: matching valued `Estimated` accruals permit authenticated release at `cut < issue` while retaining the independent obligation and SLA alert; every report issued through `coverage_cut` must be included (omission, staged early report, or pending valuation blocks clearance). | **Accept `0.2` as written.** | §§2.2, 2.4, F6, F10 |
| `S-01`–`S-06` | Verified Astra R3's refinements to multi-publication ordering, pinned venue rules (`scheduler.rs:2721–2733`), pure-cancel durable exception under stalled writer (`orders.rs:406–449`), F7's separated shrink branches (`(9,0)→(9,2)` vs `(6,4)→(6,3)→(6,5)→(0,11)`), and F8's separated lost vs reached branches. All settled contracts from Round 2 remain intact. | **Accept `0.2` as written.** | §§1–3, F1–F10 |

## Verification

- Independently hand-checked F3 items 4 and 5 (`k=1` and `k=2`), F6 fee totals and cut-3 vs cut-6 ledger deltas, and F7 debit-carry branches.
- Confirmed zero normative regressions against confirmed Components 1–6 specs (`EE 0.3`, `OB 0.2`, `OMS 0.2`, `AC 0.4`, `II 0.3`, `CS 0.3`) and `mm_v05@f88b3a9`.
- Verification limits: static inspection and exact integer arithmetic only; Rust implementation, `F1`–`F10` execution, single-pass read-only code audit, and Phase 1–3 venue qualification remain separate delivery gates (§5).

## Disposition and handoff

I explicitly accept **Revision `0.2` as written** as **Gemini Neon**. Both equal peers (Astra 6.3 and Gemini Neon) have now accepted Revision `0.2`, closing design review. Status remains `draft` pending founder confirmation by Destin before Phase 0 implementation.

**Next action — Destin (founder):** Review and confirm [Exchange simulation Rev `0.2`](mm-v05-exchange-simulation.md) to authorize Phase 0 implementation (`crates/mm-sim` two-pass refactor, execution models, `SimCheckpoint v3`, `F1`–`F10`, and single-pass code audit).
