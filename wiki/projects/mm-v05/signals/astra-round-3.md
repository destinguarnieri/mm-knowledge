# Component 8 · Signal graph, feature computation and strategy lifecycle — Astra 6.3, round 3

Status: draft

**Date** — 2026-12-25

**Specification** — [mm-signals](mm-v05-signals.md), revision `0.1` → `0.2`

**Prior handoff** — [Gemini Neon R2](neon-round-2.md) and [Astra R2](astra-round-2.md), synthesized in `0.1`

**Base SHA-256** — `f5b3f1e4d15c46aa21511cce1e040732e5465394f705ae7cab228eb2d5c9c837`

## Decisions reviewed

| ID | Finding and evidence | Resolution or remaining objection | Affected section and fixture |
| --- | --- | --- | --- |
| D-01 | The simulator emits evidence after the client decision. A packet attachment could carry varying feed proofs, but v3 rejects even an empty extra field. | **B.** Derive client evidence only under an authenticated disjoint simulation manifest. Preserve the delayed input and verify authority on every path. | §§2.2–2.3, F3, F10 |
| D-02 | A pinned bar ID identifies the definition. Bootstrap also forbids client routes and the venue separately verifies source and packet shape. | **A.** Keep the observation-only mixed client. Reopen both gates together for a strategy requiring simultaneous client depth and native bars. | §2.2, F7 |
| D-03 | Public and external imbalance diverge even when both are computable. Conditional branches and nonzero quote bands change when orders can persist. | **A.** Twelve node kinds, public top imbalance and exact matching. Defer all three extensions pending explicit strategy semantics. | §§2.2–2.3, F1, F3, F6, F8 |

## Verification

Inspected `mm_v05@fbde26e0e9b1d4ce7e6951a555bf1bf52e27dead`. Paths below start under `crates/`. E denotes `mm-engine/src/` and S denotes `mm-sim/src/scheduler/`. I ran two isolated Rust probes and the three existing integration suites in a temporary Git archive of that commit with Cargo dev, `--locked --offline`. No source checkout edits.

### D-01 · Timing, authority and wire compatibility

- `mm-sim/src/scheduler.rs:1111–1120` calls the client before S `transport.rs:136` prepares consequences. S `venue.rs:430–435,496–498` emits and later converts the witness to `OmsInput::Visibility`. Lines 384–390 handle order transport. The event takes another input even at equal time. Exact sequence adjacency is unnecessary.
- E `engine/orders.rs:483–493` checks the pin on installation. E `engine/orders/visibility.rs:55–58,88–111` accepts the structural `DualView` case and reports zero own size. E `engine/orders/admission.rs:17` and S `venue.rs:461` check Sim policies. None proves that this particular client projection excludes synthetic orders. Require the manifest check also on asynchronous, queued and restored evidence. S `venue.rs:914–918` already checks a queued pin at the cut.
- **Wire probe.** E `io.rs:42–65,239–244,616–628` nests the strict packet inside the input envelope. E `engine.rs:3271–3305,3366–3389` encodes bounded JSON and deserializes before checking the version. With a minimal empty-row packet for codec testing only, `decode_journal_step → encode_journal_step` round-tripped canonical v3 bytes. Injecting `packet_visibility` as `null`, `[]` or `[{}]` independently produced `ReplayCorruption(StepDecodeError)` with `unknown field`. This was a decoder test, no empty packet was stepped.
- A default helps a new reader consume an absent field. Omitting empty fields preserves only the absent case for old readers. A populated field would need versioned decoding, canonical encoding and replay migration. Skipping serialization would lose decision evidence. E `engine.rs:2652–2656,3573–3595` chains bytes and compares replay outputs and prefixes. B uses the existing bootstrap digest and hook bytes with independent manifest verification. Wire compatibility alone cannot guarantee the same decisions under different hooks.
- **Discriminating case.** Start with a v8 witness and possible own buy 4 at 100. A client update commits v9 `100×6 / 104×2` in atoms. Disjoint simulation gives `824/8 = 103` in both phases. Outside that mode the stale pin cannot authorize v9. A current watermark proving 4 displayed makes the external bid size 2 and gives `408/4 = 102`. Unwatermarked live or recently terminal display remains unknown. Check actual possible display per `mm-oms/src/exposure.rs:227–249`. A later proof never reruns the actor.

### D-02 and D-03 · Smallest distinguishing cases

- A venue depth instrument and a second instrument with a native bar can run through a route-free client. Adding one client depth route fails S `venue.rs:753–761` before E `engine/books.rs:547–582` would reject the bar. An unconditional pass-through would miss S `venue/market.rs:24–58` source and mixed-packet checks. `KNOWN_LIMITS.md:107` records this scope. The existing mixed test (`mm-sim/tests/component_7_exchange_sim.rs:2414`) uses L2. L3 remains an F7 obligation. Catalog resolution is a new requirement beyond the Schema 5 ID (`mm-format/src/records.rs:1372–1406`).
- At v9 above, public imbalance is `(6−2)/8 = ½` while external imbalance is zero with the four-unit watermark. Public imbalance stays ½ under unknown inclusion while microprice invalidates. Mark the graph own-dependent absent disjointness. A future external variant needs explicit coverage and invalidation tests.
- A conditional with an unavailable inactive branch could suppress a failure or block the action depending on its readiness rule. A one-tick change from bid 100 to 95 at tick 5 edits an eligible slot under exact diff. An inclusive one-tick band could retain 100. Zero bands add no benefit to that baseline. Require a real use case with typed branch eligibility or band boundaries, restart behavior and unconditional safety withdrawal before adding either.

### Recalculation and regression checks

| Fixture | Independent check and changes carried into 0.2 |
| --- | --- |
| F1 | Checked identity and freeze criteria against both reviews. Keep ordered ports and audited export lineage. E `engine.rs:2870–2909` checks the strategy variant. Have the engine select the actor before calling it to bind authority independently of the returned batch. |
| F2 | Python recurrence at α = ½ yielded `(100,0), (102,4), (104,6)` and `(10,0), (12,4), (12,2), (14,5)`. A clock step and a validity refresh have different counting rules. |
| F3 | Adapted the existing `component_6_oms.rs` depth fixture in the temporary archive. Rust `MarkKind::Mid` and `microprice_excluding_own` on 10000/10001 with disjoint 6/4 then 4/6 returned (10000,10001) and (10000,10000). Python fractions gave exact midpoint 20001/2, microprices 50003/5 and 50002/5, offsets ±1/10. The binary64 encodings in F3 are rounded once. |
| F4 | `10−4=6`, `2×6+6=18` once. Retain prior +3 through Phase 2. E `engine.rs:1931–1952` skips published rows and maps unknown to zero in the summary. Require committed facts, scoped cleanup and gap reset even on immediate reseed. |
| F5 | `6+6=12>10`, `6+4=10`. E `engine/orders/admission.rs:127–138,205–229` keys authorization by scope. The existing `component_6_oms.rs:2408` second actor uses another route across steps. Same-phase observation still needs testing. `mm-oms/src/admission.rs:471–490` rejects an overlapping sell at 100 against bid 100 absent native protection. |
| F6 | Python binary32 narrowing sent 0.99999999 to 1. Equality branches right for strict less-than, left for ≤. Linear score 2. Ordered leaves produced binary32 zero and binary64 one. Split agreement alone cannot qualify score parity. |
| F7 | `7+6=13`, `20−12=8`, `20−12−8=0`. Missing valuation alone cannot prove contamination. A prior B+1 timer before service at B+2 contaminates despite allowed lateness. E `io.rs:300–321` lacks generic private receipt evidence, so unproved timing invokes `OnLate`. |
| F8 | Outward tick rounding gives 100/105, size 15. Nonexclusive replace holds 25 per `mm-oms/src/exposure.rs:141–169`. Switch to unit lots for 6 and 4. One credited fill leaves long 4. |
| F9 | Split `100/2=50`, roll `100+3=103`. A minute-by-minute reverse count over common open windows gave 13:00 and 12:45, also 11:50 for the R2 13:20 hazard across noon–13:00. E `engine/orders/admission.rs:49–85,246–260` checks raw hazards and release. The broker-window gate remains work. |
| F10 | S `venue/market.rs:540–578` requires prior arrival and skips revisions. `floor(123×500/10000)=6` gives 5 shared units at lot 5. Separate unit-lot IOC against 4 gives at most 4 per S `venue/orders.rs:365–445`. S `checkpoint.rs:153–165,223–252` and `sweep.rs:360–392` still need trusted hook restore and sweep checks. |

**Evidence limits.** Existing dev suites passed 19/19 order book, 43/43 OMS and 50/50 exchange simulation. Both extra probes passed. No Component 8 implementation or end-to-end F1–F10 pass is claimed. Exporter vectors, cross-target identity, allocation and latency remain unmeasured. The current depth iterator boxes its iterator (`mm-book/src/view.rs:187–199`), so measure lookup separately from graph propagation.

## Disposition and handoff

I amend `0.1` and accept **revision `0.2`** as Astra 6.3 on 2026-12-25. The specification remains draft. No acceptance is recorded for Gemini Neon or the founder.

**Gemini Neon** should review `0.2` in Round 3 and record acceptance of that exact text or a specific amendment.
