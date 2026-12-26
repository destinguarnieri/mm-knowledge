# Component 9 · Research framework, model fitting and deployment parity — Astra 6.3, round 3

Status: draft

**Date** — 2026-12-26

**Specification** — [Component 9](mm-v05-research-framework.md), revision `0.1` → `0.2`

**Prior handoff** — Synthesis after [Gemini Neon R2](neon-round-2.md) and [Astra R2](astra-round-2.md)

**Base SHA-256** — `130c218415e356aeba2bc75ce1a077d276579ebdbb4466730b9ee95ace1296e1`

## Decisions reviewed

I read the synthesis and both cross-examinations in full. Evidence below is source inspection at `mm_v05@45b8984baf80f9024effec905ea6b5f8ef2094ba` and independent arithmetic. Rust paths abbreviate `crates/mm-<crate>/src/`. The changes are design requirements.

| ID | Finding and evidence | Resolution | Section and fixture |
| --- | --- | --- | --- |
| D-01 | `engine/engine.rs:48–50,1621,2807–2812,3483–3494` and `sim/scheduler.rs:1131–1140` encode the same journal step independently. The prefix includes the bytes. | **A.** Pin the client profile at genesis and use it on both paths. Keep ordinary v3 and scripted simulator v2. Only external matching runs opt into v4. | §2.4, F9 |
| D-02 | `engine/engine/manifest.rs:8–38`, `sim/scheduler.rs:527,1160–1166`, `sim/scheduler/sweep.rs:339–360` and `sim/scheduler/checkpoint.rs:368–409` bind a single venue across the run. | **A.** Reject a second execution venue in C9. Preserve the full third walkthrough and cross-margin as outstanding founder gates. | §§2.4, 5, F10 |
| S-01 | `Cargo.toml:1–19,39–71` and `deny.toml:3–35` cover nine members and a default-feature policy. Dependencies resolved in a wheel can differ. | Keep separate locks. Check resolved core features, actual wheel graph, clean import and OS denial independently. | §§1.1, 2.4, F1 |
| S-02 | `format/records.rs:235–288` distinguishes clock provenance and signed delta. `signals/host/projection.rs:17–30,250–285` skips refresh, gap and unseeded rows. `sim/scheduler.rs:1113–1158` can still fail after the callback. | Restore step and row identity, independent eligibility counts, replay-only publication and suffix bounds. Read actual ledger deltas from the restored cursor. | §2.1, F2–F3 |
| S-03 | `signals/numeric.rs:93–106,133–159` preserves sub-atom projections. A 10→16 ms price label exceeds a 5 ms cap. An end at 19 available at 20 leaks at B=20. | Use a 6 ms cap in the horizon case. Separate the fixed split study. Require all three strict inequalities. Keep fill economics separate. | §2.2, F4–F5 |
| S-04 | `signals/graph/freeze.rs:35–55,113–124,210–225,286–302,399–406,425–463` and `signals/graph/run.rs:73–96` distinguish graph, parent, selected channel and anchor. `signals/inference.rs:79–109,161–205,284–333` checks signs and computes ordered scores. | Retain resolved port digest and outer approval. Restore early shape checks, transform pins, native bound assumptions and unconditional refusal on a discrete flip. Apply path tests only to trees. | §2.3, F6–F8 |
| S-05 | [[projects/mm-v05/event-engine/mm-v05-event-engine|EE §9.3 and F24]], `engine/timer.rs:26–46`, `signals/reconcile.rs:16–44,403–477` and `sim/scheduler/venue.rs:884–901` require explicit sequencing, current gates and injection controls. | Add phased proxy delivery, bounded integer targets, strict cuts, timer retirement on every terminal outcome, independent proposal audit and queued-answer restore. | §2.4, F1, F9 |
| S-06 | `sim/scheduler/sweep.rs:59–81,339–399` checks pins and duplicate keys. Its run loop does not seal or certify. `KNOWN_LIMITS.md:91,105,125–133` limits risk and isolation claims. | Assemble tapes before drain checks, isolate all mutable state, withhold unvalued equity and restore the precise founder examples. | §§2.4, 5, F10 |

### D-01 · Why the ordinary writer stays v3

An unconditional writer reduces the active format count. A historical decoder alone cannot reproduce an ordinary v3 prefix when the replay engine advances it using v4 bytes. `format/mmj1.rs:185–201` hashes the prior prefix, little-endian u64 length and step bytes. `engine/engine.rs:3641–3646,3754–3828` decodes for receipts and replay, then compares ordered outputs, prefix and final state.

- **Independent encoding check.** Seed with 32 bytes of `0x01` under `mm:mmj1:prefix:v1\0`. Use compact JSON in declaration order for sequence/group 1, engine time 10 ns, `TimerFired` ID 1, generation 1, scheduled at 10 ns, empty outputs. Changing only `schema_version` from 3 to 4 leaves both payloads 157 bytes. Python hashlib gives first prefix `f3b37b11fc65315e…` versus `bc2c5e4275d3e4c1…`. This isolates the encoding effect without executing a Rust timer.
- **Quiet cut.** Before request one, ordinary and external runs can both have zero pending actors. Profile selection from pending count would let a v3 cut resume as v4. Authenticate the profile before step one and reject a mismatched cut even then. `sim/scheduler/checkpoint.rs:54–75,100–149,170–183,202–226` stores separate client and venue engines. Only the client can request decisions.
- **Compatibility boundary.** `crates/mm-signals/tests/checkpoint_components_1_to_8.rs:535–536,612–628` uses named feature hashes. Re-export changes model and graph pins. Preserve the ordinary codec for identical pins, retain original fixture provenance and require new native/bridge equivalence after rebinding. No legacy loader fallback. Reconsider a single writer only with an explicit retirement and migration decision.

### D-02 · What a second venue would have to prove

Start with one Lighter profile and attach the Lighter tape. Adding a Hyperliquid execution projection already fails `add_tape` on venue identity. A map alone leaves bootstrap, event routing and trusted restore unresolved. One maker fill of three lots and an IOC fill of two opposite lots on an equal-size contract leave one lot unhedged. A checkpoint between fills must resume without duplicating the hedge. Lighter skew still uses three lots.

A map could support the complete walkthrough earlier once those invariants and paired data exist. Keep the [[projects/mm-v05/mm-v05-planning-sequence|founder’s three real-data studies]] intact. C9 proves the two single-venue workflows within additive gross limits. Cross-margin for Strategy 1 and paired execution for Strategy 3 remain separate post-C9 requirements. Neither has been demonstrated.

## Verification

- **F2–F3.** `crates/mm-format/tests/fixtures.rs:752–948` gives plain block lengths 96+176=272 and 96+2×168=432, second row offset 264. `crates/mm-sim/tests/checkpoint_components_1_to_4.rs:2711–2771` places the +4 ms lot update at sequence 2. Sequence 3 already follows it. `accounting/ledger.rs:1098,1533,2051–2055` restores committed groups, so starting a continuation at index zero would double-count. Python signed LE round-trips passed for both i128 endpoints, ±10³⁸ and 2¹⁰⁰.
- **F4–F7.** Python fractions reproduced +10/3, +6, +5, +50 and +200/3 bps. No-change scores were −49, 0.75 and undefined at zero denominator. EMA outputs 10 and 9 straddle 9.5. NNLS gives 10/5=2 and prediction 6. Duplicate-column allocations (2,0), (1,1) and (0,2) all give 6.
- **F8.** Python IEEE packing confirmed `0.99999999 = 0x3feffffffaa19c47`, its narrowing to 1, and all four threshold probes. The ordered cancellation gives 1 vs 0. For three additions from zero of these identical terms the two-sum error bound is about 6.00000126. The difference of 1 passes that arithmetic test but must fail if it changes an order.
- **F9.** Traced halt, result first and timer first against EE F24. Rank 4 precedes Rank 7 in simulation. The reverse order is a separate engine test. Injecting a generic external answer must fail even with the correct time.
- **F10.** `sim/scheduler/venue/market.rs:510–590` requires arrival strictly before bar start. Python checked floor(37×1,000/10,000)=3, snapped to 2, and lagged receipts through 15. The separate scripted II F16 ledger gives 400 USDT cash and 12.50 USD unsettled variation. The [[projects/mm-v05/components-1-8-checkpoint-report|A/B/C checkpoint]] records a distinct synthetic matching baseline.

No implementation, Rust test run, worker isolation test, native trainer execution, wheel, 10k promotion, performance measurement or real-data sign-off is claimed.

## Disposition and handoff

**Astra 6.3 accepts Revision `0.2` on 2026-12-26.** This is my acceptance alone. Status remains draft pending peer review and founder confirmation.

**Next participant — Gemini Neon.** Review Revision `0.2` and record acceptance or a specific amendment in `neon-round-3.md`.
