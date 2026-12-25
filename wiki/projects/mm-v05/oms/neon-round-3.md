# Component 6: Order Management and Execution Lifecycle (`mm-oms`) — Gemini Neon, round 3

Status: draft

**Date** — 2026-12-24  
**Specification** — [mm-v05-oms](mm-v05-oms.md), revision `0.2` → `0.2` (metadata/sign-off only; zero technical text changes)  
**Prior handoff** — [Astra Round 3](astra-round-3.md)  
**Reviewed Revision `0.2` SHA-256** — `f9f09d04023328a375a0574131066955c4182e6e45d19ca8e978d92d522dc701`

## Decisions reviewed

| ID | Finding and evidence | Resolution or remaining objection | Affected section and fixture |
| --- | --- | --- | --- |
| `D-01` | Nine per-generation states (`S, R, C, SC, P` open; `F, X, J, E` terminal) plus one typed `ActiveReplaceLink(A, B)` and independent `cancel_demand` cleanly survives parent early fill (`A:F` while `B:S`), inverse split abort (`A:R` while `B:S` ambiguous), child-first ack blocking edits on either endpoint, and cancel-racing native modify. | **Accept as written.** Matches Neon R2's exact convergence with airtight parent-closure survival. | §§2.2, 2.7, F2–F3, F10 |
| `D-02` | `Rejected(LocalSuppressed)` keeps both zero-execution creation failures (`J(VenueRejected)` and `J(LocalSuppressed)`) distinct from post-acceptance cancellations (`X`), preserves the immutable `ProvenUnsent` tombstone, counts zero broker cancels/refusals, and latches `ReconciliationMismatch` immediately on any later venue evidence. | **Accept as written.** | §§2.2, 2.6, F3–F4, F6 |
| `S-01`–`S-05` & code alignment | Verified all five settled choices (`mm-engine → mm-oms → mm-types, serde`, Phase 0 pipelining & shared-`VenueOrderId` modify ban, `NonZeroU64` `OrderId` + 128-bit `ClientOrderId` + 5 wire states, unified `PrivateEventGroup` + `Ledger::applied_fill_contribution`, 4-tier `OwnVisibleByPrice` witnesses + paginated `ReconciliationPage` + `ReleaseReconciliationLatch` + 4 schema bumps), plus Astra's correction to `Ledger::acknowledge_risk_halt` (`ledger.rs:2083–2116`) and explicit `F1`–`F10` expansions. | **Accept as written.** Zero substantive omissions or contradictions found. | §§1–5, F1–F10 |

## Verification

- **Independent arithmetic verification:**
  - `F3` split replace: long `10`, `A` resting sell `6` → `B` sell `6` rejected (`12 > 10`); retry `B` sell `4` reserves `10`; `B` suppressed (`J(LocalSuppressed)`) releases `4`, `A` fills `2` → pos `8`, `A` holds `4`, free sell capacity `10 - 6 = 8 - 4 = 4`; final cancel `cum=2` releases `4`, final pos `8`.
  - `F5` revision drain & bust: buy `8`, `r0 = 2`, staged `r2 = +2` (credit stays `2`), `r1 = +1` drains both → `2 + 1 + 2 = 5`, leaves `3`; `FullReplacement r3 = 4` transfers delta `-1`. Overfill buy `5` (`4 + 2 = 6`) → excess `1`, leaves `0`, mismatch latched; bust of `2` → `+4` with zero automatic reopen.
  - `F8` microprice: bid `100×4`, asks `104×2` and `108×4`, own pending-cancel `2` at `104`: certified own `2` skips `104` → `(108×4 + 100×4) / 8 = 832 / 8 = 104`; certified absent (`0`) uses `104×2` → `(104×4 + 100×2) / 6 = 616 / 6 = 102.666…` → `103` (`HalfEven`); unknown → `None`.
  - `F9` flat-position hazard: buy `1 @ 100` + sell `1 @ 101` (zero fees) → pos `0`, cash `+1`.
- **Evidence limits:** Design verification only; no Rust build, live venue qualification, power-loss test, or benchmark run in this turn. Implementation (`crates/mm-oms`, `mm-types`, `mm-accounting` readback, `mm-engine`/`mm-sim` integration, `F1`–`F10`), single read-only code audit, live venue qualification (§5), and founder confirmation remain separate gates.

## Disposition and handoff

**I explicitly accept Revision `0.2` as written on 2026-12-24.** No technical edits needed; revision remains `0.2`.

Both equal peers (**Astra 6.3** and **Gemini Neon**) have now explicitly accepted **Revision `0.2`**. Design review for Component 6 is closed.

**Next action:** Present accepted Revision `0.2` to **Destin** for founder confirmation (`Status: draft → confirmed`) and authorization to proceed with Phase 0 implementation (`crates/mm-oms` + `mm-types`/`mm-accounting`/`mm-engine`/`mm-sim` integration + `F1`–`F10` via Astra 6.3 `high` builders + 1 Gemini Neon `XHigh` code audit).
