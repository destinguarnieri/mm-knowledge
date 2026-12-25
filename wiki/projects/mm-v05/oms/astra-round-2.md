# Component 6 · Order Management and Execution Lifecycle (`mm-oms`) — Astra 6.3, round 2

Status: draft

**Independent cross-examination · 2026-12-24**

## Reviewed inputs

I did not read, list, search, stat or inspect `neon-round-2.md`, any concurrent Round 2 output or any summary of those outputs.
I read both completed proposals in full, [[projects/mm-v05/oms/neon-round-1|Neon R1]] (N) and [[projects/mm-v05/oms/astra-round-1|Astra R1]] (A).
I followed the engineering-roundtable cross-examination template and evidence standards. This is a peer recommendation. No shared revision or acceptance yet.

- [[projects/mm-v05/mm-v05-architecture|Blueprint]] §3.5 leaves the state count open. Its retention interval is a candidate.
- Confirmed [[projects/mm-v05/margin_and_accounting/mm-v05-margin-and-accounting|AC 0.4]] §§3, 5.4–5.5, 6.3–6.4 and [[projects/mm-v05/event-engine/mm-v05-event-engine|EE 0.3]] §§3, 5.3, 7.3, 9, 11 govern facts, risk and release.
- Confirmed [[projects/mm-v05/instrument-identity/mm-v05-instrument-identity|II 0.3]] §§4.3, 5.3, 6–8, [[projects/mm-v05/capture-and-storage/mm-v05-capture-and-storage|CS 0.3]] §8.1 and [[projects/mm-v05/order-book/mm-v05-order-book|OB 0.2]] §§2.6–2.8 govern eligibility, durability and visibility.
- Static inspection of `mm_v05` HEAD `d1373b54fd6304ba15f6ea6d7429c2f943e7a23b`. Source references start at `crates/`. `engine.rs` and `io.rs` are in `mm-engine/src/`, `ledger.rs` in `mm-accounting/src/`.
- [[projects/monte-deep-dive|Monte]] §8.1 (`78067d0c`) and [[projects/quantpylib-deep-dive|QuantPyLib]] §5 (`b380ac98`) are secondary failure examples. No live capabilities inferred.
- I checked the arithmetic independently with integer and rational examples. The traces below are proposed tests and source-based inferences. No Rust test run, venue calls, crash tests or measurements.

## Findings by question

| Prior ID or question | Position | Evidence or counterexample | Proposed disposition |
| --- | --- | --- | --- |
| N Q1 · pipelining | Agree | B can be working while its parent A still has an unresolved cancel. Testing only B's state lets C through. | Enforce `None` across the unresolved operation, including both endpoints. |
| N Q2 · `PendingCancel` | Dispute | Two external units can replace our two at the same price. OB's size check passes in both worlds. | Require confirmed inclusion at the exact pin. Unknown → `None` at the affected level. |
| N Q3 · preflight | Agree with amendment | Two orders can spend one boolean locate approval. `TradingSpec` already checks the grid. | Keep rules in refdata. Bind `PreFlightTicket` to one candidate and stage resource consumption. |
| N Q4a · `OrderId` | Agree | The correlation parser already rejects zero. The type admits zero by construction and deserialization. | Adopt the existing nonzero macro before v3. Scope all references by epoch. |
| N Q4b · latch | Agree with amendment | A nonzero digest from a previous incident can pass a presence check. | Add explicit release bound to current verified evidence and latch generation. |
| N §2 / A Q1 · nine or ten | Change to ten | Native edit pending and ordinary cancel pending differ on whether cancel demand is already covered. | Encode `PendingReplace(child)` as the active parent link. No second mutable replace flag. |
| N §§1, 3 · IDs | Amend | Restored `(7,1)` and newly issued `(8,1)` collide in a map keyed by low half. | Use the full generation key and derive request identity from the output. |
| N §2 / A Q2 · native edit | Amend | Delayed execution at a price legal for either generation identifies neither. | Require an execution discriminator and verified quantity boundary. Disable ambiguous edits. |
| N-F2, N §5 · reduction | Agree on gap, correct example | At +10 the current code independently classifies the first sell 6 as reducing. | Place it while flat first. Include all possible sells and apply AC §6.4. |
| N-F6 / A Q3 · execution credit | Amend | The same fill can change legitimately across revisions. One `Applied` can drain several. | Keep ledger revision authority and expose the resulting contribution. |
| N-F4 / A Q4 · inclusion | Amend | A private terminal can precede public deletion. A live acknowledgement can precede insertion. | Use a replayable display witness or proven feed exclusion. |
| N §§3, 6 · safety | Agree with amendment | An empty open list and matching positions can coexist with missing fills and fees. | Require complete history, balances, terminal proof and a coherent cut. |
| N §1, F10 · checkpoint | Agree with amendment | Restoring the order table alone misses pending reports, stale grants and simulator consequences. | Pin OMS v1, engine v3, step v3 and simulation v2 separately. |

## Changes to my own position

1. I withdraw A §3's preference for nine states. Nine plus a typed retirement reason can encode the same traces.
   Neon identified a simpler way to force the cancel-versus-edit decision at each match. Let the tenth variant carry the reason and active child reference itself.
   The child keeps immutable `replaces` history. Derive reverse lookups. A parent can become terminal before the operation completes.
2. I replace A's `Option<LegStatus>` with N's five explicit wire states. A lost result and a recorded transport handoff reserve the same size but trigger different recovery actions.
3. I adopt N's `Canceled(LocalSuppressed)` for a proven-unsent creation, with explicit no-send evidence. Reserve `Rejected` for a definitive venue refusal. Count neither as a successful broker cancel.
4. I adopt nonzero local IDs and a dedicated release command. A's generic acknowledgement was underspecified. I retain generation identity, the ledger readback, additive default and pin-specific visibility.

## Synthesis guidance

### 1. Keep one owner and one atomic private group

`mm-engine` already depends on book, accounting and refdata (`mm-engine/Cargo.toml`). Add `mm-engine → mm-oms → mm-types`.
Share wire-neutral IDs, request terms and versioned capability values. Keep lifecycle transitions in OMS, orchestration and the book adapter in engine.
Use deterministic ordered maps, checked arithmetic and exhaustive matches. Keep I/O, clocks and floating point outside OMS.

`io.rs:265,378–384,726–766` currently carries economic records and submit/cancel intents. Introduce typed requests, reports, send outcomes, queries and reconciliation evidence.
Keep `PrivateEventGroup(Vec<PrivateRecord>)` with order reports, bound executions and other economics in source order. Each execution carries exactly one economic event.
Splitting `[Ack(A), Fill(A,5/5)]` lets an actor edit a fictitious working remainder. One group yields a single decision seeing `Filled` (EE §§3.3–3.4).
Commit each actor's batch against preceding reservations. Reject the entire local proposal on failure, preserving earlier actors, facts and counters. Keep emergency cancels independent.

`mm-sim/src/scheduler.rs:2885–3023,3079–3114,3258–3273` can generate a synthetic cash fill, empty reject group or trace-only cancel. The bridge ignores `CancelIntent`.
Script request arrivals at rank 3 and private deliveries at rank 4 subject to lane order. Select query snapshots at arrival. Never advance client state from venue traces (EE §§5.3, 7.3).
Phase 0 needs ordered scripted evidence. Leave matching and latency qualification to their own components.

### 2. Make replace and cancel outcomes independent

Use N's six open and four terminal states with A's evidence requirements. Keep one operation per unresolved pair and independent cancellation demand. An ordinary edit requires an unencumbered resting order. Reject side, account, instrument or route changes.
For A resting sell 6 → B sell 4, same account, instrument, route and side, B means **four fresh leaves**. Before overlap is excluded reserve 10 units.

| Ordered evidence | Required outcome |
| --- | --- |
| Native edit staged, then halt after handoff | A `PendingReplace(B)`, B `PendingSubmit`. A native edit supplies no independent cancel. Persist demand against every possible survivor, cancel when targetable. |
| Split cancel handed off, B proven unsent | A `PendingCancel` holding 6. B locally suppressed with tombstone. Keep the cancel in flight. |
| Split cancel proven unsent, B possibly sent | A still working absent later facts. B unresolved. Hold 10. If B is still local and authorization fails, suppress it too. |
| A fills 2, then both split legs proven unsent | Restore only A's surviving 4, retain its execution, suppress B. A full fill instead leaves A `Filled`. |
| B accepted before A cancel resolves | B working, A still exposed. Block edits on B until A's disposition is known. Allow authenticated cancellation. |
| Native rejection, B definitively refused | B `Rejected`. Verified A preserved → working or cancel pending. Verified A removed → terminal rules. Unknown → keep `PendingReplace`, hold A's possible leaves, fence and query. |
| A final cancel cumulative 3, executions credited 2 | A `PendingFill` for 1 with destination `Canceled`. Post missing 1 once, then close. If total unknown hold the possible remainder. |
| A filled before edit success arrives | Preserve A's fill. Validate B and the execution boundary separately. A late ack cannot downgrade A. |

N §2's unconditional `ReplaceAck → Canceled + Resting` can lose missing executions or overwrite a child already filled before ack.
Represent parent retirement and child creation separately even when there is one native send. A two-result venue command can still be one wire leg.
Two independent sends permit distinct delivery outcomes. Never invent half a send for an indivisible operation.
A verified submit rejection with no executions closes `PendingSubmit` or `PendingSubmitAndCancel` as `Rejected`. An early full fill closes either as `Filled`. A compatible late acknowledgement can bind aliases only.
Keep `PendingRelease`, `HandedToTransport`, `ProvenUnsent`, `UnresolvedAmbiguous`, `Confirmed` per actual leg. Record confirmed business results independently of transport.
A late transport receipt cannot regress a known business result. Any venue evidence for a proven-unsent generation fences the scope and triggers reconciliation. No snapshot rollback over fills.

A pre-ack cancel returning “gone” leaves `PendingSubmitAndCancel`. Acceptance or a partial execution triggers a deferred retry once if required.
An inconclusive cancel reject keeps demand. Return to `Resting` only with verified live remainder and no competing cancel. Timer expiry escalates and queries.
A final unsolicited cancel needs the same execution coverage. An aggregate cancel-all receipt proves no individual terminal disposition.
Revisit pipelining only with a measured workload requiring it and a route fixture resolving A→B→C overtakes, partial executions, failed descendants and restart.

### 3. Identity survives process replacement

`mm-types/src/id.rs:10–82,88–123,235–258,284–286` defines `SessionId` for trading sessions and permits zero in both order ID types. `engine.rs:77–96,3326–3333` already checks zero on parse and overflow on allocation.
Use `define_nonzero_u64_id!` for `OrderId`, update raw constructors, fixtures and serde tests. Allocate from 1 with checked advance in emission order. Never reuse a published ID, including suppressed placements. Exhaustion stops issuance before publication.
`ClientOrderId = (u128::from(issuance_epoch) << 64) | u128::from(order_id.get())`. Validate both halves on ingress to the local namespace.
Treat N's salt as a durably allocated, non-reused writer epoch. Fence the old owner before activation. No clock, random collision assumption or trading-date reset.
Replay the recorded bootstrap. Live recovery starts stopped with a fresh session and issuance epoch. Never rewrite surviving identities.
Key orders, reservations, cancel targets and aliases by full generation. Key each request by `(issuing_epoch, engine_seq, output_ordinal, leg_index)`.
A cancel issued in epoch 8 can target `(7,1)` without touching `(8,1)`. Add another counter only if a protocol needs an independent sequence.

Scope opaque venue IDs by environment, venue, product, physical account and documented symbol/client/date scope. Persist lossless aliases before release.
Keep IBKR session order number, persistent identity and reference distinct. Qualify HL hex and Binance string codecs for collisions, lookup and round-trip. No truncation.
Native example — buy A at 101, edit to B at 102, same venue ID V. After edit ack receive a delayed buy 1 at 100 for V.
Either generation could have traded. Receipt time, matching price and a unique fill ID do not assign the fill to an order generation.
Require echoed generation identity or an authoritative execution sequence split covering delayed fills and corrections, plus verified cumulative-to-leaves semantics.
Without that proof disable this native path. Offer separately authorized cancel, proven closure and fresh admission. Never silently change execution semantics.

### 4. Preflight, capabilities and common ownership

`mm-refdata/src/spec.rs:1294–1340,1710–1774` checks effective price domain and tick. The plain size wrapper passes `reduce_only=false`.
Call `market_rules.size_spec.validate_order_size_with_flags` with exact quantity scale, multiplier, reference price and verified native instruction. Never round an intent to make it pass.
`mm-refdata/src/snapshot.rs:2843–2851` selects instrument, venue, segment and effective time in the consumed view. It has no route argument.
`KNOWN_LIMITS.md` §2 identifies route selection and same-currency notional conversion gaps. Reject any candidate requiring an unresolved distinction.

The engine issues an internal `PreFlightTicket` bound to the canonical candidate, owner, route, consumed cut, economic and market-rule versions, capability revision, grants, price evidence and deadline.
Bind the batch to its state version. Stage holds before checking the next candidate. With one locate for 6 shares, two shorts of 4 each pass a boolean test but require 8. Reject the batch. A single 4 leaves 2.
Recheck session, bands, SSR, locate expiry/recall, SMP and risk on release. Release can veto existing authority only. Changed terms require fresh admission.
Move primitives only if a second independent caller must evaluate the same exact rules without access to refdata or the engine.

Pin a positive allowlist by environment, account mode, product, route and endpoint. Independent feature bits alone would authorize Market + PostOnly.
Start with scripted Limit/GTC. Reject populated combo `parent_id` or `legs` even under a permissive profile. Reserve signed ratios and future per-leg postings per II §8.3.
Keep order type, TIF, flags, auctions, required post-only, edit identity, reason-specific parent survival, exclusion proof, cancel scope and fee delivery explicit.
Treat N's venue rows as test hypotheses. All live operations require qualification.

- Hyperliquid perps — integer exception, five significant digits and decimal ceiling, ALO, early cancel race, parent removal, unsupported bulk cancel.
- Binance Spot and USD-M — separate market lots, reference windows, position modes, reduce-only and cancel-replace versus modify results.
- IBKR equities and futures — route grids, client visibility, account scope of global cancel, auction, equity locate and SSR, futures deadlines, delayed commission linkage.

II §6 requires common-control coverage across all possible matching paths. A direct sell 100 pending cancel can meet a sibling SMART buy 100 despite different route labels.
Reject unprotected crosses against all staged, working and ambiguous legs. Include implied paths and retained grants. Unknown overlap requires protection or serialized exclusion.
Check concurrent grants at startup, update, admission and release. Preserve cancels on failure. Positive disjointness permits independent routes.

### 5. Reservation arithmetic and the missing exposure consumer

`engine.rs:2929–3029,3230–3255,3324–3358` ignores the advisory label and reserves only computed reductions.
At +10 the first sell 6 ordinarily enters the map. The second loses reduction status. It may still pass ordinary gates. N-F2's starting state needs a cause.

1. Start flat. With ordinary gates satisfied, leave sell 6 at 105 working. It reserves no reduction in the current scaffold.
2. A separate buy 10 fills at 99. Position is +10. The first sell is still open.
3. With only reductions now allowed, propose sell 6. The scaffold sees `10 − 6 = 4`. Actual possible position is `10 − 6 − 6 = −2`. Reject the bypass.
4. A sell 4 reaches zero safely if both execute. Admit as reducing only with all AC §6.4 proofs. Closing a hedging leg can increase margin even without reversal.

Calculate checked gross buys and sells separately, counting each open or unresolved quantity once. Ambiguous totals are subsets. Share spot inventory across pairs by physical base asset in exact units.
For additive models default to sum. Even atomic replacement can permit an old fill 2 followed by fresh child 6. A bound of 6 fails against 8.
Use `max` only with proved exclusion including in-flight partials. Revert to worst feasible exposure under ambiguity. Nonlinear margin requires portfolio outcomes or rejection.
`mm-accounting/src/risk.rs:87–153` provides arithmetic and a classifier. OMS supplies possible quantities, risk supplies constraint proofs, coverage and financial holds.
An unknown broker watermark cannot release local holds. Transfer each committed amount once into position risk. No timer-based release.

Wire OMS exposure into **both** `mm-engine/src/engine/books.rs:660–705` and `engine.rs:2348–2355,3454–3513`.
The second path feeds `apply_update_with_exposure` from ledger evidence. A flat account with only a pending buy can otherwise miss an economic mutation.
Preserve original bindings, latch economic drift, revalidate pending requests and cancel illegal resting terms absent verified grandfathering and current risk approval (II §4.3).

### 6. One execution authority, two kinds of quantity

Preserve verbatim `ExternalEventId`. Normalize a fully scoped execution lineage to one `EconomicEventId` across streams, queries and restarts. Retire the `order:<id>` correlation convention.
Bind the lineage to its generation and original attribution independently. `mm-accounting/src/events.rs:165–170` hashes the economic kind. Identical economics on A versus B can share that hash.
Check binding before accepting a duplicate. Identical lineage, revision, hash and binding is inert. One ID and revision with changed payload faults. Same economics rebound to B halts without a second posting or reservation transfer.
Ledger owns seen revisions and hashes. OMS retains binding, venue execution evidence and last credited contribution. Avoid a second independent economic deduplication policy.

`ledger.rs:416–436,1575–1616,1745–1795,1883–1942,2100–2116` returns group counts, revision and hash, with no direct final credited quantity accessor.
For a buy 8, credit revision 0 of 2. Stage incremental r2 of +2 before r1 of +1. Credit stays 2 until r1 drains both. Final credit 5, leaves 3.
A full replacement r3 of 4 then changes credit by −1. It does not create four new fills or prove the venue now works four.
Expose a narrow ledger readback of the resulting signed quantity, applied revision and bust status for each affected lineage. Delta against prior credit determines transfer.
Require authoritative agreement on working leaves after correction. Fence uncertainty. Staged, stale and duplicate deliveries never independently transfer quantity.

- Buy 5, fresh bound executions 4 and 2 → ledger +6, observed executed 6, overfill 1, ordinary leaves 0, immediate mismatch. Preserve evidence and query any further venue exposure. Never clip, wrap or treat `Filled` as clean.
- A distinct bust of the second fill corrects the ledger to +4 absent other events. Keep historical closure, no automatic new working unit. Reconcile and acknowledge before admission.
- `ledger.rs:2772–2856` checks target and account, recomputes and tombstones. AC §5.5 and EE §9.5 require a verified ledger cut strictly before the affected economics. Preserve prior strategy decisions.
- Delayed fees follow AC §5.4. Separate commission reports reconcile estimates. Gate overlapping same-kind fee sources, incremental estimated-fee chains and unsupported post-settlement replay per `KNOWN_LIMITS.md` §2.
- Process valid late physical facts even while halted. Use original attribution when proved, `UnresolvedForeign` for known-account unmapped activity. Quarantine undecodable evidence. A fresh contradiction to certified closure or unsent proof latches mismatch.
- Retain terminal lineage, aliases and bindings throughout the bounded offline run. Stop on exhausted capacity. Use 120 logical seconds only as a cache parameter after proving durable lookup across recovery and correction horizons.

### 7. Visibility is evidence about a public version

`mm-book/src/view.rs:76–78,353–415` checks the pin and quantity bounds. It cannot authenticate which orders constitute a level.
Take bid 100×4, asks 104×2 and 108×4 in integer atoms. Our sell 2 at 104 enters `PendingCancel`. No private result yet.

| Public history consistent with observed aggregate | Correct lookup at 104 | External result |
| --- | --- | --- |
| Our two remain displayed | `Some(2)` | Skip 104, compute `(108×4 + 100×4)/8 = 104`. |
| Our two left and another two replaced them | `Some(0)` | Use 104, compute `(104×4 + 100×2)/6 → 103` half-even. |
| Neither history distinguishable | `None` | No own-excluded collar. Both subtractions would pass the size guard. |

N's step 12 correctly restores exposure to 2. It restores a valid microprice **only** with an inclusion witness for the queried cut.
Keep an engine-local adapter pinned to key, binding, version and archive scale. Use exact conversion and checked aggregation across covered accounts.
Require sequenced, replayable order-level linkage or equivalent proof. Aggregate L2, a private ack and matching timestamps alone are insufficient.
Apply this to resting, canceling, both replacement prices, pending fills and terminals. A private fill can leave the prior public cut showing the old size.
Proven absence, local-only proposals and a simulation archive guaranteed to exclude all relevant own orders contribute zero.
Unknown inclusion poisons only visited levels. No fallback to the unadjusted price. Add venue-specific inference only after proving the two histories distinguishable.

### 8. Durable release, restart and scoped clearance

Stage complete MMJ1 steps inline. EE §9.2 and CS §8.1 require contiguous durable inputs, outputs, identities and dependencies through k before any submit, replace leg, reduction or authorized flatten.
At one atomic handoff recheck fresh clock, authority, deadlines, halts and current admission. Sequence suppression, proven local abort or ambiguity. Never suppress after handoff.
Only a pure cancel of an already durable owned order qualifies after staging and nonblocking enqueue. Check original durable lineage across sessions. Comparing bare step numbers across boots is unsafe.
On journal failure stop new wire legs, preserve authenticated emergency cancellation even on enqueue failure and mark the gap. Flatten needs explicit bounds, collar and durable authority.
`engine.rs:2721–2779,3250–3313,3360–3378` currently alerts on flatten, clears generic flags on Resume, bypasses ordinary gates for reductions and forwards cancels. Verify ownership and authority explicitly.
Check mismatch before either admission branch. Block submits and edits on that scope, including claimed reductions. Continue facts, queries and authenticated cancels.

1. On startup, private loss, ambiguous send or reconnect fence affected scope. After crash label `CrashTailUncommitted`, replay verified prefix without effects and treat inconclusive durable requests as possibly sent.
2. Fetch all authorized clients' opens, statuses, fills, revisions, commissions, positions and balances from the last durable cursor with overlap. Buffer concurrent arrivals. Cover equal-time page boundaries.
3. Require scope and pagination proof to a common cut or validated catch-up. Apply unique economics before comparison through the ordinary path. Never overwrite newer state from an older snapshot. Advance cursor only with durable application.
4. Compare both directions, including identifiers, terms and totals. Missing expected orders need full execution proof or explicit terminal disposition with complete executions. Unknown opens, truncation or drift stay fenced even when no local order survived.
5. Flat → buy 1 at 100 → sell 1 at 101 → flat. No opens at either cut. With zero fees the cash change is +1. A truncated page fails. Even offsetting at the same price requires history proof.
6. N's ES example has a −$25 relative trading result versus holding, before fees. Realized P&L depends on opening basis. At basis 5000 the closing sale realizes +$25, and the foreign buy reopens at 5000.50. Preserve both events and halt.

Add discretionary rank 7 `ReleaseReconciliationLatch { operator_id, scope, authorization_id, reconciliation_digest, reason }`.
Require authenticated authority, a current complete reconciliation and equality with the stored digest covering incident generation, scope, cut, order dispositions, ledger comparison and grants.
A new gap invalidates the prior proof. Reject stale, zero, wrong-scope or reused clearance. Ordinary Resume clears none of these latches. A clean startup without a mismatch needs no invented incident.
`io.rs:135–159` and `mm-refdata/src/snapshot.rs:3221–3251` provide a precedent checking nonempty authorization and nonzero digest. Presence alone does not establish this equality.
`ledger.rs:2085–2092` acknowledges the whole account. Call only when all ledger causes are resolved and explicitly covered. Keep economic, operator and journal gates independent.
Emit `ReconciliationMismatch` with both observations, latch the affected account and alert. If the scope is uncertain, fence the owner. A conflicting ledger hash or invariant fault follows EE §3.2 and `engine.rs:2463–2478`. Stop, withhold ordinary outputs and recover from a verified cut.

### 9. Checkpoint schema and replay

`engine.rs:42–44,872–895,949–954,1149–1164,3754–3776,3832–3839` pins engine and journal step v2. `mm-sim/src/scheduler.rs:49–50,781–782` pins simulation v1 and uses bare order keys.
Proposed changes follow EE §9.4, CS §8.1 and OB §§2.7–2.8.

| Boundary | Required change |
| --- | --- |
| `OmsCheckpoint` v1 | Domain `b"mm:oms:checkpoint:v1\0"`. Include issuer and counter, generations, original bindings and terms, aliases, active links, demand, leg evidence, tombstones, execution bindings, credit, gaps, reconciliation cursors and latches. |
| `EngineCheckpoint` v3 | Domain `b"mm:engine:checkpoint:v3\0"`. Replace old counter and reduction map with one OMS checkpoint. Bind recomputed OMS digest, visibility witnesses, policy and capability versions, risk and locate holds. Preserve existing ledger, book and control state. |
| Journal step v3 | Encode typed private groups, controls, release evidence and ordered outputs. Keep MMJ1 container framing unchanged. Validate fresh-block size before stepping and full size before append or release. Oversize stops without prefix advance. |
| Simulation v2 | Domain `b"mm:sim:checkpoint:v2\0"`. Include full generation keys, request and response queues, venue state, ordinals and causal ordering. Update canonical tags and byte bounds for every new input. |

Use `mm-types/src/canonical.rs:120–174,277` with explicit tags, little-endian widths, length-delimited sorted pairs and no self-digest. Reject duplicate keys before map insertion.
Persist authoritative aliases once. Rebuild lookup indexes and gross totals. Compare with independently persisted risk holds and ledger credits. Avoid duplicate mutable indexes or redundant digest fields.
Validate schemas, bounds, counters, scope uniqueness, acyclic links, request targets, evidence and trusted manifest/prefix. Reject old payloads on this path and inconsistent or tampered state.
Cut after complete groups and Phase 3 cleanup. Defer through book refresh, buffering, incomplete assembly or uncheckpointed recovery work. Never checkpoint past a failed step.
Require identical suffix outputs and canonical state at every safe split. Live restart rotates the issuer only after exact replay. A replay never sends.

### Golden fixtures for synthesis

Merge the two matrices into ten suites. Assert ordered outputs, IDs, quantities, latches, postings and digests at each relevant cut. These are acceptance criteria awaiting implementation.

| N / A | Minimum positive and adverse cases |
| --- | --- |
| F1 / G4 | Durable 80, request 84, halt 85 before commit versus after handoff. Suppression versus retained exposure and cancel. Emergency cancel on journal failure. Crash without outcome never resends. |
| F2 / G3 | Both split directions, both unsent, ambiguity, fills before ack, native rejection preserved/removed/unknown. Compare additive 10 with qualified exclusive 6. Reject chained edit from either endpoint and ambiguous reused ID. |
| F3 / G2, G5, G6 | Early gone, fill 2/5, late ack, cancel cumulative 3, missing 1 → canceled with 3 posted. Duplicate after 120 s inert. Fresh contradiction, overfill, binding conflict, revision drain, fee ordering and bust each follow §6. |
| F4 / G1 | Prior facts survive failed mixed cancel/submit batch. No ID gap, leaked hold or wire action. Corrected retry emits consecutive IDs. Grouped ack and fill allow one actor evaluation. |
| F5 / G7 | Run all §4 profiles including incompatible flags, combo rejection and locate overspend. Tick change suppresses unreleased work. Cancel illegal resting orders unless approved. Flat working exposure triggers mutation latch. |
| F6 / A decisive case | Flat-first sell sequence, shared spot base, hedge removal and missing valuation. After B suppression and A fill 2 verify `10 − 6 = 8 − 4 = 4` free sell capacity until final cancel releases 4. |
| F7 / G8 | Same-batch cross, common-owner SMART overlap, stale grant at release, proved disjoint paths. Pending cancellation still protects against self-match. |
| F8 / G8 | OB F9 yields 102. Run §7's 104/103/unknown alternatives, stale pin, inexact scale, over-subtraction, terminal before public deletion and archive exclusion. |
| F9 / G9 | Empty opens, matching flat positions, missing page, foreign fill, absent terminal proof, concurrent duplicates and balanced complete replay. Stale digest fails. Current clearance preserves unrelated holds. |
| F10 / G10 | Split through pending release, linked edit, missing executions, retention and latch. Reject zero ID, allocator wrap, duplicate alias, wrong credit, old schema, altered prefix or digest. Restore two epochs sharing low ID 1. |

The live evidence still needed concerns generation attribution, public inclusion, history coverage and release durability. Keep unqualified operations disabled. None requires a more elaborate Phase 0 simulator.

## Handoff

Independent cross-examination complete. No synthesis or sign-off in this turn.
The assigned synthesizer should combine both completed Round 2 responses into the first shared draft, preserving open disagreements and the fixture outcomes that distinguish them.
