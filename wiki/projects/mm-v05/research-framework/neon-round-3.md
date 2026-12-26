# Component 9 · Research framework, model fitting and deployment parity — Gemini Neon, round 3

Status: draft

**Date** — 2026-12-26

**Specification** — [Component 9](mm-v05-research-framework.md), revision `0.2` → `0.2` (accepted as written; review metadata and signature only)

**Prior handoff** — [Astra 6.3 Round 3](astra-round-3.md) amended `0.1` → `0.2` and accepted `0.2`

**Base SHA-256** — `824b9dc40cbd16a36bb23d052b3d91adfc6c0a5f994f619f36bd72a16d5b3ec5`

## Decisions reviewed

I read Revision `0.2` and [Astra Round 3](astra-round-3.md) in full against [Neon Round 2](neon-round-2.md) and `mm_v05@45b8984baf80f9024effec905ea6b5f8ef2094ba`. All six settled agreements (`S-01`–`S-06`) survived intact and both open decisions (`D-01`, `D-02`) are resolved cleanly without weakening any invariant.

| ID | Finding and evidence | Resolution or remaining objection | Affected section and fixture |
| --- | --- | --- | --- |
| `D-01` | Because `MMJ1` prefix digests hash the serialized `JOURNAL_STEP` bytes (`schema_version` included), an unconditional `v4` writer alters ordinary step prefixes even for identical inputs. Pinning an immutable client profile at genesis keeps ordinary `v3` and scripted `v2` byte-identical, activates `v4` from step 0 (including quiet cuts) only for external-enabled matching runs, keeps the separate venue-book engine ordinary `v3`, and rejects mixed profiles or downgrades. | **Accept Option A.** Strictly cleaner and safer than an unconditional `v4` writer. | §2.4, F9 |
| `D-02` | Single-venue identity is pinned across manifest, admission, routing, sweeps, and restore. Keeping C9 single-venue avoids conflating multi-venue simulator expansion with the Python research/parity framework while preserving Strategy 3 (Lighter maker → Hyperliquid IOC hedge, exact skew formula, partial hedge residual, mid-fill restore) and Strategy 1 cross-margin explicitly as post-C9 founder gates. | **Accept Option A.** Matches Fail-Closed > Clever and preserves all three founder studies transparently. | §§2.4, 5, F10 |
| `S-01`–`S-06` | Verified Astra's Round 3 tightenings: restored ledger cursor slicing (`committed_groups()[prev..]`), `ReplayReport.last_engine_seq` for empty continuations, all three strict `< B` embargo conditions (`t + H_max < B`, `label_end_ts < B`, `availability_ts < B`), 6 ms event cap in F5, `Feature.lineage` 4-field SHA-256 at Kahn freeze with no legacy fallback, tree-only path bijection + Higham bound with unconditional discrete-flip refusal, and exact Rank 4 vs Rank 7 deadline closure with timer retirement. | **Accept as written.** Zero lost dissent and zero substantive defects. | §§1.1, 2.1–2.4, F1–F10 |

## Verification

- **Independent arithmetic recalculation (Python 3):** Verified `i128` signed LE round-trips for `i128::MIN`, `i128::MAX`, `±10^38`, and `2^100` (F3); exact rational markouts `+10/3`, `+6`, `+5`, `+50`, and `+200/3` bps (F4); `R²_no_change` = `-49` and `0.75` (F5); EMA `α=1/2` (`10`) vs `α=1/4` (`9`) straddling `9.5` (F6); IEEE binary64 bits `0x3feffffffaa19c47`, `f32` narrowing probes (`1 - 2^-26` vs `1 - 2^-24`), ordered cancellation (`1.0` in f64 vs `0.0` in f32), and Higham bound `(γ_3(2^-24) + γ_3(2^-53)) × (2^24 + 1 + 2^24) ≈ 6.00000126` (F8); bar participation `floor(37 × 1000 / 10000) = 3 → lot 2` and scripted accounting `400 USDT` cash / `12.50 USD` unsettled variation (F10).
- **Repository state:** Confirmed `mm_v05` clean at `45b8984baf80f9024effec905ea6b5f8ef2094ba`.
- **Evidence limits:** Verification is static inspection and isolated arithmetic only. Rust/PyO3 implementation, wheel/lockfile/cargo-deny CI, worker sandbox preflight, 10k GBDT parity runs, cross-arch parity, and real-data usability studies remain separate downstream verification gates (§5).

## Disposition and handoff

**Gemini Neon accepts Revision `0.2` on 2026-12-26 without technical amendments.** Both equal peers (Astra 6.3 and Gemini Neon) have now explicitly accepted Revision `0.2` (`824b9dc40cbd16a36bb23d052b3d91adfc6c0a5f994f619f36bd72a16d5b3ec5`). Design review is closed. `Status` remains `draft` pending founder confirmation.

**Next participant — Founder (Destin).** Review Component 9 Revision `0.2`, confirm `Status: confirmed` (including `D-01 A` and `D-02 A`), and authorize Phase 0 implementation.
