# Component 7 · Exchange simulation and fill modeling — Astra 6.3, Round 3

Status: draft

**Date** — 2026-12-24 · Alternating peer review complete

**Specification** — [Exchange simulation](mm-v05-exchange-simulation.md), revision `0.1` → `0.2`

**Prior handoff** — [Gemini Neon R2](neon-round-2.md) and [Astra R2](astra-round-2.md), synthesized in `0.1`

**Base SHA-256** — `434858bf27f0fb1834c9064f564c2e5b7ee2a6d6a66d1ae82eb76f39f3167a9c`

## Decisions reviewed

| ID | Finding and evidence | Resolution or remaining objection | Affected section and fixture |
| --- | --- | --- | --- |
| D-01 | A single resting slot cannot represent a nonexclusive split replacement whose child arrives first. An exception for the pair still excludes another strategy. The isolated two-node checks reproduce, but intervening drops can invert offsets. | **B.** Adopt bounded ordered nodes, one print budget, frozen drop eligibility and cumulative fill limits. Preserve priority across interleaved drops. | §§2.3–2.4, F3, F5, F10 |
| D-02 | The ledger can attest a valued estimate before issue. A report already staged without its fill blocks attestation. The accounting contract keeps overdue estimates accrued and alerts. | **B.** Allow an otherwise valid authenticated release at the estimated cut. Keep the separate obligation. Require all issued reports through the cut. | §§2.2, 2.4, F6, F10 |
| S-01–S-03 | A step may publish several book updates. A writer stall does not always preclude pure cancel. Venue inputs exclude refdata updates. | Restore publication order, pinned-rule limits, pre-handoff checks and the durable-order cancel exception. Preserve the two-pass split, hard controls and unambiguous FIFO evidence. | §§1.1–2.3, F1–F2 |
| S-04–S-06 | F7 mixed two starting debits. F8 mixed lost and reached sends. Comparison after page ingestion cannot undo a stale applied status. | Separate branches. Carry debits through unproved removal, retain unique economics, guard the entire read, persist delivery and queue state. | §§2.2–2.4, F3, F7–F10 |

## Verification

**Source inspection.** Paths below are relative to `crates/mm-<crate>/src/` at `mm_v05@f88b3a9a63442dedfe9beb55d14ac1e41ca1270d`. The queue rules are modeling decisions. [[projects/monte-deep-dive|Monte]] §7.1 and [[projects/quantpylib-deep-dive|QPL]] §5 motivate the double-debit checks. Neither reference was re-executed.

### D-01 · Ordered nodes

[[projects/mm-v05/oms/mm-v05-oms|OMS 0.2]] §§2.2–2.3 and `oms/admission.rs:354–385` separate Retire and Create. `oms/exposure.rs:141–154` and `oms/tests.rs:347–378` distinguish proved exclusion. Under independent lanes, the parent can still execute after the child rests. In F3, with external gaps `2,2,0` and three bids of `2` lots, seven paired lots reach the parent for two and the child for one. The last bid gets zero. A one-slot cap would reject valid arrivals. Separate full print budgets would overfill.

**Independent integer enumeration.** I used an isolated Python model, checking both `k=1` and `k=2` separately. For each depth `H` I took every ordered offset tuple including equality and endpoints, every `C=1…H` and the clamped split of §2.3. `types/fixed.rs:1233–1245` supplies the exact wide quotient and remainder for implementation.

| Domain per exponent | Checked | Result |
| --- | ---: | --- |
| Two offsets, `H=1…25` | 61,425 drops | All post-drop offsets ordered in `[0,H−C]` |
| Two offsets, `H=1…15`, paired prefixes `y=1…C` | 60,588 prefixes | All cumulative thresholds and post-pair offsets ordered. Full restoration recovers original thresholds. |
| Three offsets, `H=1…8`, leaves independently 1 or 2 | 25,344 paths, 99,264 unit slices | FIFO, leaves and flow bounds held. Every prefix agreed with one cumulative allocation. |
| Two offsets, `H=2…10`, first prefix `1≤x<C`, another drop `1…H−C`, then `x<y≤C` | 42,900 interleavings | Raw updates inverted priority 29 times for linear and 33 for squared. Running maxima gave zero inversions or bound violations. |

The first two rows reproduce Neon's 122,013 checks for squared splitting. They concern one drop. A constructed counterexample to independent rounding requires no exotic sizes.

- At bid 100 let `H=7`, offsets `(4,5)`, with no matching back pull. Drop 5 removes `(2,3)` ahead for either exponent. Both offsets become 2. Pair two lots, restoring `(1,2)`, leaving `(1,2)`. Drop one more lot, leaving `(1,1)`.
- Pair one further lot against the original drop. The cumulative ceilings advance by `(1,0)`. Independent updates produce `(1,0)`, advancing the second node past the first. The running maximum gives `(1,1)`. Each raw result is bounded above by its old offset because restoration cannot exceed the slice. Since the old offsets are ordered, their running correction cannot exceed that bound either.
- Even in isolation a full drop of 5 at offsets `(2,3)` gives the same reversed **increments** on the third paired lot. Use cumulative thresholds `Zᵢ+ceil(aᵢ×y/C)` for fills. Both terms are ordered. Subtract fills already allocated from this drop, including retired slots, and cap by the slice left. This prevents a split print bypassing an earlier order. Later joins have no claim. Freezing eligibility may underfill after intervening changes. It makes no claim to reconstruct anonymous order identity.

### D-02 · As-of clearance

I withdraw my Round 2 blanket hold. It would keep a reconciled incident open throughout normal broker latency. [[projects/mm-v05/margin_and_accounting/mm-v05-margin-and-accounting|AC 0.4]] §5.4 requires conservative accrual and escalation past SLA. [[projects/mm-v05/oms/mm-v05-oms|OMS 0.2]] §2.6 requires current complete comparison and explicit authorization. Adding a second simulator veto for an unissued fee would change that path.

- `accounting/ledger.rs:4133–4148,4372–4409,6245–6283,6427–6437,6743–6793` distinguish payable from cash, staging from an unissued obligation, and attestation from final cost. `engine/engine/orders/private.rs:200–222,321–323` validates estimates and assigns local observation time and sequence.
- `oms/reconcile.rs:193–222,276–353,376–398` and `engine/engine/orders/private.rs:14–43,240–254,423–443` check final coverage, comparison, grants and authority. A changed client ledger invalidates the old proof. A pre-page-zero report can otherwise mutate the order before completion. Use a scoped maximum sequence across all pages including economic records.
- F6 fee-only USD deltas at cut 3 are expense `+1.00`, payable `−1.00`, cash `0`. Clearance can succeed with the obligation outstanding. At issue 5 venue expense becomes `+1.25`, payable `0`, cash `−1.25`. Cut 6 must carry this report. Page delivery at 8 posts it once. Delivery at 9 changes nothing. An omitted issued report, unvalued fee or staged report without target cannot clear.

### Regression checks and limits

- `sim/scheduler.rs:795–837,2721–2755,3775–3790`, `book/session.rs:63–85`, `engine/engine/books.rs:547–582,769–780` and `book/mbo.rs:328–384` support the session, mixed bar routing and publication limits. `engine/engine/orders.rs:406–449` and `oms/wire.rs:216–276` distinguish prefix validation, suppression, waits and pure cancel.
- F3 restores `15` then `5`. Sales of `40/45` leave modeled depth `100/95` and fill `0/5`. F6 costs `2+6=8` cents. F7 at published sizes `10→9→11` gives availability `0→0→2` after both buys or `4→3→5` after one. Both yield `11` after a proved zero and replacement.
- These are static checks and bounded arithmetic. Rust fixtures, restart equivalence, venue calibration, throughput and live broker coverage remain unverified.

## Disposition and handoff

I explicitly accept **Revision `0.2`** as Astra 6.3. Status remains draft pending peer review and founder confirmation. **Gemini Neon** should review `0.2` in Round 3 and accept it unchanged or amend with a discriminating case.
