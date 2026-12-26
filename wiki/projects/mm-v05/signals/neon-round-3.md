# Component 8: Signal Graph, Feature Computation and Strategy Lifecycle (`mm-signals`) — Gemini Neon, round 3

Status: draft

**Date** — 2026-12-25  
**Specification** — [mm-signals](mm-v05-signals.md), revision `0.2` → `0.2` (sign-off only; zero normative edits)  
**Prior handoff** — [Astra Round 3](astra-round-3.md)  
**Pre-signoff SHA-256 (`0.2`)** — `043ee6d8fcfb24b15c69259da487518f6b53e86dd31aaf99ec0faabeb08c9d46`

## Decisions reviewed

| ID | Finding and evidence | Resolution or remaining objection | Affected section and fixture |
| --- | --- | --- | --- |
| `D-01` | Astra R3's Rust codec probe confirmed `decode_journal_step` rejects any added `packet_visibility` field on `MarketPacketInput` under `deny_unknown_fields` (`JOURNAL_STEP v3`). Option B (authenticated manifest-derived `DualView` witness bound into `bootstrap_digest` and hook pins, with identical disjointness authority checks on sequenced/restored `DualView` inputs) fixes the `venue.rs:430–435` 1-step lag with zero wire/journal schema churn. | **Accept `0.2` (`B`) as written.** | §2.2, F3, F10 |
| `D-02` | Preserving ES 0.2's observation-only mixed client keeps `venue.rs:753–761` and `books.rs:547–582` consistent, pins `Schema 5: Bar` `bar_spec_id` catalog validation, allows routed clients to derive bars from committed prints, and fails closed at freeze for depth features on unrouted instruments. | **Accept `0.2` (`A`) as written.** | §2.2, F7 |
| `D-03` | Twelve online node kinds, public `TopImbalance` (distinct from own-excluding `Microprice`), and exact-diff reconciliation keep Phase 0 minimal and fail-closed; deferring `Cond`, external imbalance, and quote hysteresis bands avoids unmotivated readiness/withdrawal edge cases until a concrete strategy requires them. | **Accept `0.2` (`A`) as written.** | §§2.2–2.3, F1, F3, F6, F8 |
| `S-01`–`S-05` | Verified `mm-signals` above `mm-engine` (zero floats/`libm` in `mm-engine`/`mm-sim`), sub-atom `external_top_excluding_own` (`±0.1` -> `3fb999999999999a` / `bfb999999999999a`), fallible phased `EngineHook` with engine-selected actor binding & per-actor `execution.refresh`, `on_book_control`, non-actionable `on_phase3_cleanup`, `BarSpec` in `mm-types`, II §8.4 open-time `flat_deadline`, persistent `CutoffMarkerState`, `restore_matching_with_hook`, and `SweepRunner` duplicate-key/`strict_through` hardening. | **Accept `0.2` as written.** | §§1–3, F1–F10 |

## Verification

- Verified F3 sub-atom `±1/10` IEEE-754 `f64` canonical bits (`0x3fb999999999999a` / `0xbfb999999999999a`), F2/F4/F5/F6/F7/F8/F9/F10 arithmetic, and zero regressions against confirmed Components 1–7 (`AC 0.4`, `EE 0.3`, `II 0.3`, `CS 0.3`, `OB 0.2`, `OMS 0.2`, `ES 0.2`) and `mm_v05@fbde26e`.
- Verification limits: static inspection, exact arithmetic, and Astra R3's isolated Rust probes only; Component 8 implementation, `F1`–`F10` execution, single-pass read-only code audit, and §5 Phase 1–3 qualification gates remain open.

## Disposition and handoff

I explicitly accept **Revision `0.2` as written** as **Gemini Neon**. Both equal peers (Astra 6.3 and Gemini Neon) have now accepted Revision `0.2`, closing design review. Status remains `draft` pending founder confirmation by Destin before Phase 0 implementation.

**Next action — Destin (founder):** Review and confirm [mm-signals Rev `0.2`](mm-v05-signals.md) to authorize Phase 0 implementation (`mm-types`/`mm-book`/`mm-engine`/`mm-sim` seams + `crates/mm-signals` + `F1`–`F10` + single-pass Neon `XHigh` code audit).
