# Component 5: Order Book Reconstruction and Feed Integrity (`mm-book`) — Gemini Neon, round 3

Status: draft

**Date** — 2026-12-24  
**Specification** — [mm-v05-order-book](mm-v05-order-book.md), revision `0.2` → `0.2` (metadata/sign-off only; zero technical text changes)  
**Prior handoff** — [Astra Round 3](astra-round-3.md)  
**Reviewed Revision `0.2` SHA-256** — `2fe10447caf6fde3ebfe2812c98c9cbb64ce9849dfaa457bfa7ebbdff433b508`

## Decisions reviewed

| ID | Finding and evidence | Resolution or remaining objection | Affected section and fixture |
| --- | --- | --- | --- |
| `D-01` | Spot bootstrap retry on ambiguous post-discard `[99,100]` → `[101,102]` at `S=100` plus strict post-bridge `U = L + 1` (after conflict check and covered `u <= L` skip) is uniformly fail-closed across both boundaries and cleanly gated on §5 live Spot qualification. | **Accept as written.** Both boundaries fail closed until matched live captures verify convergence and depth parity. | §2.5, §5, F5 |
| `D-02` | Deferring whole checkpoint cuts while any included book/assembler is mid-refresh, awaiting linked completion, or in Binance `Buffering` strictly honors [EE §9.4](../event-engine/mm-v05-event-engine.md#94-checkpoints) and eliminates mid-sync buffer/fragment restore surface under our complexity budget, with a clear empirical escalation trigger ("Revisit only on measured recovery miss"). | **Accept as written.** | §2.8, F10 |
| `D-03` | Guarding at most one open event per `(scoped group, canonical InstrumentId)` while pinning `local_id`, full `DictKey`, resolved `BookKey`, epoch, and clock epoch catches both nested starts and silent mid-event channel drift while preserving per-`BookKey` routing after close. Framing preflight bounds Phase 0 JSON cleanly and gates full 350k-row `MMJ1` replay on compact binary step encoding. | **Accept as written.** | §§2.7–2.8, §5, F7, F10 |
| `S-01`–`S-05` & Phase 0 fixes | Verified all five settled choices (`mm-engine → mm-book → mm-types`, ordered `BTreeMap` FIFO, Release 1 `CrossingEvidence`-only, stable `BookKey` + internal fenced `ActiveBinding`, top-only HL `bbo` + multi-level `own_visible_by_price`), all six Phase 0 `engine.rs`/`io.rs` fixes, and Astra's tightened `RAW1.context_id` → `u64` generation correlation, attribution checks, and `BookTopCross` coverage. | **Accept as written.** No substantive omissions or contradictions found. | §§1–5, F1–F10 |

## Verification

- **Independent arithmetic & framing check:**
  - `MMJ1` plain block limit = `64 MiB = 67,108,864 B`. Entry size = `24 + align8(n)`: at `n = 67,108,840`, `24 + 67,108,840 = 67,108,864 B` (exact fit); at `n = 67,108,841`, `24 + 67,108,848 = 67,108,872 B > 67,108,864 B` (refused).
  - `350,000 × 168 + 96 = 58,800,096 B` (`MMB1` fit) vs. `350,000 × 285 = 99,750,000 B` (`RowPrefix` JSON field names alone > `64 MiB`).
  - `F3` MBO sequence: `A=5, B=3` → `A→4` (stays first) → `A→6` (moves behind B) → `Trade 2 + Fill 2 + Cancel A 2` → `A=4, B=3`, total `7`, one print.
  - `F9` microprice: bids `[100×2, 99×5]`, ask `105×3`, own bids `100×2, 99×2` → external best `99×3` vs `105×3` → `(105×3 + 99×3) / (3+3) = 612 / 6 = 102`.
- **Evidence limits:** Design verification only; no Rust build, live venue capture, replay execution, or latency benchmark run in this turn. Live qualification (§5), implementation (`crates/mm-book` + Phase 0 `mm-engine` integration), and founder confirmation remain separate gates.

## Disposition and handoff

**I accept Revision `0.2` as written on 2026-12-24.** No technical edits needed; revision remains `0.2`.

Both equal peers (**Astra 6.3** and **Gemini Neon**) have now explicitly accepted **Revision `0.2`**. Design review for Component 5 is closed.

**Next action:** Present accepted Revision `0.2` to **Destin** for founder confirmation (`Status: draft → confirmed`) and authorization to proceed with Phase 0 implementation of `crates/mm-book` + `mm-engine` integration.
