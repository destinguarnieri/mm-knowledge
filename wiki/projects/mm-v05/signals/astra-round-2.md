# Component 8 · Signal graph, feature computation and strategy lifecycle — Astra 6.3, round 2

Status: draft

**Independent cross-examination** · 2026-12-25 · Blind. Reviewed [Astra Round 1](astra-round-1.md) and [Gemini Neon Round 1](neon-round-1.md) in full. No concurrent response or summary consulted.

## Evidence and scope

- **Contract** · [[projects/mm-v05/margin_and_accounting/mm-v05-margin-and-accounting|AC 0.4]] §§6.4–6.5, [[projects/mm-v05/event-engine/mm-v05-event-engine|EE 0.3]] §§3.4, 5.6, 6.4, 8–10, [[projects/mm-v05/instrument-identity/mm-v05-instrument-identity|II 0.3]] §§7–8, [[projects/mm-v05/capture-and-storage/mm-v05-capture-and-storage|CS 0.3]] §3 Schema 5.
- **Contract** · [[projects/mm-v05/order-book/mm-v05-order-book|OB 0.2]] §§2.6–2.7, [[projects/mm-v05/oms/mm-v05-oms|OMS 0.2]] §§2.2–2.4, [[projects/mm-v05/exchange-simulation/mm-v05-exchange-simulation|ES 0.2]] §§2.2–2.4. [[projects/mm-v05/mm-v05-architecture|Blueprint]] §§3.4, 4, 6–7 gives direction. [[projects/monte-deep-dive|Monte §§4–5]] is secondary.
- **Inspection** · `mm_v05@fbde26e0e9b1d4ce7e6951a555bf1bf52e27dead`. Crate paths start at `crates/`. Inside `mm-engine/src/`, E = `engine.rs`, B = `engine/books.rs`, O = `engine/orders.rs`, A = `engine/orders/admission.rs`. S = `mm-sim/src/scheduler/`.
- **Method** · Static inspection, upstream sources linked below and independent Python fraction/binary rounding checks. Examples predict behavior under stated inputs. No MM execution, exporter parity, allocation measurement or cross-target test. Recommendations are proposals.

## Findings by question

### Q1 · D1 · Accept one crate above the engine

**Changed.** Replace my `mm-engine → mm-signals` edge. Put `StrategyHost: EngineHook`, strategies and reconciliation in `mm-signals → mm-engine`. Keep engine dispatch generic and retain the actual borrowed views and batch types (E 335–396, 573–674, O 43–60).

- Both alternatives can avoid mirror traits. A lower pure graph plus an upper host needs only typed observations. The second crate buys an enforced dependency boundary if an independent consumer must build without execution dependencies. No such build requirement surfaced.
- For now keep graph kernels on narrow typed facts, with no OMS, ledger, simulator or Python access. Standalone sampling can run those kernels. Restrict float opt-in to numerical modules, reuse domain types and canonical encoding. Keep new dependencies to direct uses. Inherit deterministic lints, ban unsafe code, I/O, OS time and ambient RNG, and require ordered collections and exhaustive matches.
- Record the Blueprint §4.1 departure. A dependency alone does not enable arithmetic in its caller. `Cargo.toml:45–51` warns workspace-wide and `mm-sim/src/lib.rs:9` denies locally. No blanket deny across all named crates was found.

### Q2 · N2, D2 · Agree on phased commits, amend authority and fault boundaries

**The missing precondition in both rounds.** O 66–87 and A 127–138 select **one** policy actor per `(account, instrument, capability scope)`. Two strategies submitting on one identical key cannot both be authorized. My F7 and Neon's F5 need correction. AC §6.5 keeps shared-account operation conditional.

1. Flat, cap 10 contracts. Authorized actor 1 buys 6. Actor 2 must see 6 reserved and 4 remaining even in the same phase. A second actor submitting 4 on that same key gets `Unauthorized`. A rejection alone proves nothing about its view.
2. Test capacity separately with the authorized owner. With 6 still open, another 6 gives 12 > 10 and fails. Another 4 gives 10 and can pass. If the first batch failed, the observer sees zero. A 205–229, 261–320 check projected OMS state even today.
3. To exercise two authorized actors use dedicated accounts under common control and overlapping paths without native protection. Actor 1 bids 100 on A. Actor 2 sees A's reservation before deciding on B. A forced sell at 100 must fail SMP, an otherwise legal sell at 101 can pass (see `mm-oms/src/admission.rs:471–490`). Preserve separate account limits.

**Dispatch.** EE §3.4 and OMS §2.3 require ordered visibility. Dedicated processes remain a deployment choice. One strategy per engine would evade the co-hosted test. E 1989–2061, 2739–2785 applies actions only after one callback. Admission can reject excess while the second decision still read stale facts.

- Freeze unique IDs, one phase per actor per input kind. Give the engine a bounded sorted actor mask per phase. Coalesce trigger IDs in stable order. Pull each actor once, tag sequence, phase, ID and output ordinal. Keep legacy dispatch exclusive.
- Bind the batch to the selected ID and account. E 2870–2909 checks the attribution variant. A 261–303 checks batch consistency. Neither identifies which co-hosted actor was called. Reject impersonation.
- Drop the view, apply that actor's batch, refresh holds and locates, then borrow again. Read `view.execution.holds[(account,instrument)]` when present, cross-check OMS exposure. O 157–185 derives the cache. E 2651 refreshes too late for the next actor. Never synthesize public display from a local reservation (`mm-oms/src/exposure.rs:213–249`).
- Local policy rejection consumes no IDs and preserves earlier commits. Hard fault after actor 1 poisons the instance and withholds **all** step outputs (E 1452–1469). Stage bounded sampler rows until success. An immediate sink callback can leak a row before actor 2 faults. Recover from a verified cut.

### N2–N4 · D2 · Agree on cleanup and control coverage, dispute the routing shortcut

**Market.** Apply the whole group first. Collect published facts and validity transitions in source order at B 714–781, E 1687–1785, 1832–1857. Keep observation-only facts separately filtered. A gap then reseed in one group clears old history even if the final top equals the old top. Even without visible rows, gaps must revoke readiness and trigger safety without a market decision. Pure duplicates carry no tick.

- Phase 1 settles eligible roots then runs complete-update actors. Phase 2 visits EOP subscribers in topological order, flushing pending work through each index before its callback. Drain the tail. Capture tagged previous values, coalesce samples and run EOP actors.
- Use stable Kahn order by content ID, dense local indices, reusable dirty/EOP words and lowest-set-bit pops. Deduplicate stateful evaluations by sequence, phase and sample ordinal. Two EOP parents changing together must advance a child once. Reject Phase 1 reads requiring current EOP output.
- Accept `on_market_phase3_cleanup` with **domain** scope. Two streams for one instrument can have independent history. Reset touched impulses, publish captures together, clear crossing evidence, refresh stateless descendants. No ticks, actors or samples. Omitting actions alone cannot prevent a retained sink from emitting. Keep cleanup inside the graph with no sink capability.
- EE §6.4 isolates clock pulses. A valid wake resets only its own clock. Stale generations do nothing (E 2388–2425). Use engine timers, including silent closes, in rank-6 clock, bar, portfolio order (`mm-engine/src/timer.rs:26–58`).

**Controls.** Accept the purpose of `on_book_control`. E 1529–1537 and B 843–881 can change validity without dispatch, or ignore stale controls. Surface actual effects including sibling epoch fences. Refresh first, dispatch only subscribed actors once. A `Valid → Seeding` transition revokes readiness immediately and invokes independent quote safety.

- Reuse this loop for private groups, reconciliation, session, status, reference, discontinuity, operator and visibility changes. Preserve suppression. O 483–497 and `engine/orders/private.rs:434–451` show visibility installation and conditional private dispatch. Avoid both skipped invalidations and double callbacks. Age gates apply on reads and sequenced expiry during silence.

**Mixed routing.** B 547–582 and E 3144 reject bars with registered routes. But S `venue.rs:753–761` already refuses that bootstrap. Mixed **runs** work with an observation-only client and venue depth. S `venue/market.rs:24–58` separately rejects mixed **packets** and validates bar sources. ES §2.3 requires an explicit non-depth path.

- Keep that baseline. Reject a client depth graph at freeze if the client lacks depth. Returning `Ok(None)` for every bar neither fixes bootstrap nor proves route authority. If simultaneous client depth becomes required, admit only pinned bar routes, change both gates together, preserve intact groups and test unknown sources. Never read venue depth.

### Q3 · N5, D1, D4 · Agree on three zones, dispute universal parity

1. **Exact inputs.** Keep typed prices, sizes, time, volume, checked i128 differences and VWAP numerators. Project only declared ratios or centered offsets. At 2^53 atoms an adjacent price collapses in binary64. Subtract first, check representability and fail on unsupported range.
2. **Finite math.** Use `SignalValue<T>` over typed slots. Reserve private `FiniteF64` for projected features, smoothing and scores. Reject nonfinite inputs/intermediates, canonicalize zero, encode LE bits. Bits support equality and hashing. Unsigned bit order ranks −1 above +1. Omit ordering or use numeric total order after validation.
3. **Integer execution.** Bound and directionally round signed offsets before checked anchor addition. `mm-refdata/src/spec.rs:1753–1773` takes an existing `Price`. Then round to the legal bid floor or ask ceiling, floor size magnitude to lot, validate flags, notional, side, collar and scale. Never repair an admitted intent.

**FMA.** Accept adding both `mul_add` bans to enforce a single unfused formula. Correct N5's rationale. [Rust specifies one rounding](https://doc.rust-lang.org/std/primitive.f64.html#method.mul_add) even without a hardware instruction. For `(1+2^-27) × (1−2^-27) − 1`, fused gives −2^-54, separate binary64 operations give 0. Mixing formulas changes a sign test. Hardware availability alone proves no discrepancy.

**Cross-target gate.** `clippy.toml` lists 27 methods per width and omits `mul_add`. `crates/AGENTS.md` requires pure-Rust `libm` for platform math. No locked `libm` backend was available to compare. No demonstrated 1-ULP divergence for fixed-order basic arithmetic under matching nearest-even, gradual-underflow environments.

- Pin compiler, target/features, dependency versions and math paths. Audit subnormal handling, narrowing overflow, reduction order, contraction, and any selected sqrt/exp kernels. Reject fast math and native tuning. A lint cannot certify dependency codegen.
- Under EE §10.2 require release goldens per supported build. Require x86_64/aarch64 differential CI **before promising portable identity**. Compare canonical numeric states, branch paths and decision traces separately from binary/target manifest pins. A target mismatch withholds that qualification.

**Exporter evidence changes the test.** Inspected ordinary numerical splits in [XGBoost v3.0.0](https://github.com/dmlc/xgboost/blob/v3.0.0/src/predictor/predict_fn.h#L16-L33) and [LightGBM v4.6.0](https://github.com/microsoft/LightGBM/blob/v4.6.0/include/LightGBM/tree.h#L337-L355). At x = threshold = 1, XGBoost float `<` takes right. LightGBM double `<=` takes left. One opcode cannot claim both.

- At `0.99999999`, binary32 rounds to 1, while a binary64 strict split goes left. Reject narrowing to infinity. Pin feature transforms, units, threshold bits, comparator and child order.
- [XGBoost's scalar CPU loop](https://github.com/dmlc/xgboost/blob/v3.0.0/src/predictor/cpu_predictor.cc#L99-L134) adds into float outputs. Base 0, ordered leaves `2^24, 1, −2^24` give 0 in binary32 and 1 in binary64. Identical branches still flip a decision above ½.
- Retain ordered binary64 accumulation as an explicit MM identity-link profile. Require a matching export oracle before use. Exact XGBoost CPU parity would need its own qualified accumulator. Pin base, leaf precision, weights, iteration slice and link. Reject unsupported DART, categorical, missing routing, Logistic and Exp profiles. A named workload plus exporter vectors can reopen them.
- Keep ordered linear terms and intercept, validate declared NNLS constraints. Require ready inputs. `allow_missing=true` must never convert unknown own visibility, feed loss or warmup into a trade. Defer `Cond` until a typed condition and explicit branch eligibility are needed.

### D3–D4 · Identity, validity and causal isolation

**Agree.** Use Neon's versioned `mm:signals:*` domain family for distinct signal, graph, model and checkpoint hashes. Use `mm-types/src/canonical.rs:36–46,277–278`. Hash ordered ports, units, source/domain, clocks, trigger, reset, eligibility, math and model pins. Include named roots and subscriptions in the graph. Bind run, actor, calendar and data pins in the manifest.

- Intern equal content, reject duplicate declarations, conflicting IDs, cycles, missing edges, incompatible units, unsupported fields and impossible phase reads. Pin sorted definitions, never insertion order or transient indices.
- Accept hard resource limits. Treat 4,096 nodes and 16,384 edges as proposed caps. 4,096 trees × 4,096 nodes permits 16,777,216 nodes **per model**. Bound aggregate bytes, nodes, depth and evaluation work before allocation.
- Agree with the compile-time barrier. A closed online enum plus private typed IDs and a host taking only the online graph suffices. Accept sealed `SignalGraph<OnlineMode>` if the API needs a marker. Keep offline lookaheads and label IDs exclusively in Component 9, with no conversion. Reject label opcodes on load and audit feature provenance.
- `Invalid(reason)` dominates `Warming(have,need)`, ties by port order. Include Neon's feed, session, own visibility, domain, bar and adjustment reasons. Retain source, age, units and continuity epoch. Unknown side invalidates signed flow. Require own exclusion for Phase 0 microprice. Unknown display never falls back to public microprice.

**Neon's decisive example needs two cuts.** `mm-book/src/view.rs:76–78,126–132,369–415` rounds mid and external microprice separately, half-even. For 5000 × 2 / 5000.25 × 6, at 10,000 atoms/unit the difference is 50,000,625 − 50,001,250 = −625 atoms. At 100 atoms/unit it is 500,006 − 500,012 = −6 atoms. State the scale.

- OB §2.6 requires current pinned inclusion proof. At publication v9, a witness for v8 fails. S `venue.rs:430–435,496–498` schedules v9 evidence from output. O 483–493 installs it in another input. Same timestamp cannot authorize an earlier sample.
- With 100 × 6 / 104 × 2 at v9, proved absent gives 824/8 = 103. Four confirmed own bid units give 408/4 = 102. Unknown gives invalid. For immediate simulation use, require a manifest proving disjoint depth for that exact key, derive the current client witness locally and bind the mode to replay. Otherwise wait for the later control. Never replay the actor.
- Separate this from an unwatermarked aggregate test. `mm-oms/src/exposure.rs:227–249` excludes pending release and proven unsent. Establish actual possible display before testing `Aggregate { removed: [] }` (`engine/orders/visibility.rs:90–111,180–192`). ES dual-view matching supplies different evidence.
- Dispute “ready iff Some”. A structurally available top aged 11 ms can still price beyond a 10 ms freshness limit (B 585–617, `mm-book/src/view.rs:137–149`). Require freshness and signal eligibility separately. `None` can mean absent depth, coverage failure or overflow. Avoid inventing an own-order diagnosis. Keep public top imbalance (B−A)/(B+A) separate, require known sizes and positive sum, reject unsupported depth and crossed inputs. Locked may signal while trading is blocked.
- Use one source of committed prints, excluding non-prints. Sum same-scale signed quantities in checked i128. `CrossingEvidence` can also describe a book-top cross. One buy 10 represented twice still contributes +10. Summary saturation and unknown-as-zero at B 759–769 and E 1934–1952 lose information.

### Q4 · D3, F2 · Change to event or clock steps for Phase 0

**Withdraw my continuous engine-time option.** Accept only explicit event or scheduled-clock α in (0,1] initially. A clock samples once on its valid generation. An unchanged eligible event still counts. A validity refresh or duplicate never counts. Seed m = x, v = 0, count the seed and block trading through warmup.

- With d = x − m, compute `v' = (1−α) × (v + ((α × d) × d))` and `m' = m + α × d` from the old mean. Reject negative or nonfinite variance. Normalize signed zero. No blanket clamp. Use pinned `libm::sqrt` for requested standard deviation.
- Carry across scheduled closures only under explicit continuity policy. From 100 at 15:59:55 to 110 at 09:30:05, Neon's open half-life 10 s yields 105. Event α = ½ also yields 105. Move the tick to 09:30:15. Open elapsed 20 s gives α = ¾ and 107.5, event still 105, engine elapsed effectively 110. Reset-on-break seeds 110 and restarts warmup.
- Defer open decay until a strategy needs that distinction and proves consumed calendar, halt, gap and restart handling. For very small elapsed fractions use a qualified `−expm1` formula. At `Δ/H = 2^-56`, correctly rounded `exp2(−Δ/H)` is 1 and subtraction loses all weight.
- Gaps invalidate dependent history, previous values and partials. Require verified reseed where applicable, then rewarm. Delivery deadlines independently require open exit time today.

### N6 · D3–D5 · Raw identity, bars and delivery

**Agree with separate identities.** `mm-types/src/id.rs:253` defines `SeriesId`. `mm-oms/src/admission.rs:22–38` takes raw `InstrumentId`. II §8.1 governs. Keep adjusted data on an isolated typed projection at the consumed cut. No generic ID unwrap or adjusted-price order conversion.

- For observation t and anchor a, apply visible deduplicated actions with t < effective ≤ a. On a roll from 100 to 103, add 3 to eligible old history at activation. The comparison becomes 103 vs 103. Historical decisions stay fixed. No synthetic variation, custody change or fill.
- Refdata visibility alone cannot pick a front. Require II §8.4 rule, eligible prior completed session statistics for both legs where applicable, tie/missing policy, activation and explicit raw bindings. Reject unsupported projections. Rewarm affected state unless an exact transition is proved. Track old exposure until actually closed.

**Agree on shared BarSpec.** No definition located under `crates/*/src`. Put the contract in `mm-types`. CS §3 and `mm-format/src/records.rs:1350–1406` give a wire ID, origin, completeness and revision. Resolve the full pinned catalog before use. Choose one native or local source per series.

- Pin II §7.4 clock, calendar/trade date, origin, duration or threshold/units, trade conditions, auctions, breaks, empty/partial treatment, completion, lateness and cutoff. Reject unsupported combinations. Default exclude auctions. Keep explicit separate auction identity.
- Use half-open event-time membership. Close on known observations by timer even in silence. Keep the next bucket separate at equal time and retain closing data across a scheduled transition. Never revise a decision from late data or duplicate a native revision.
- Volume and dollar bars consume each crossing print once with zero residual. Pin nonnegative value convention and currency. Preserve multiple close ordinals but coalesce one actor decision. Empty has no OHLC. Partial is labeled and ineligible by default.

**Amend flat_deadline ownership.** A 49–85 checks raw hazards, including delivery-window start. A 246–260 revalidates. `mm-refdata/src/calendar.rs:401–450` stores versioned intervals. Neither proves a qualified broker exit window. Make the gate common to admission and release, including direct batches. The host schedules anticipatory reductions.

- Subtract open duration from earliest applicable notice, last trade or broker cutoff over intersected exchange and broker exit windows. Preserve independent earlier restrictions. For 14:00 hazard, 13:30–14:00 break and 30 open minutes, deadline = 13:00. If broker access also ends at 13:15, deadline = 12:45 assuming prior continuous overlap.
- Enforce `no_new_risk_after < flat_deadline`. Missing coverage blocks opening with `MissingDeliveryExitEvidence`. Replan interruptions without extending the hazard. Keep cancels and authorized exits available where legal. Escalate until reconciled flat including working exposure. A timer cannot certify closure.

### D5 · Agree on one lifecycle, narrow its authority

- One fallible observation per actor returns bounded typed desires and permitted timer requests. Keep strategy state local and views read-only. The host reconciles quote slots and exclusive absolute account targets. Explicit hold differs from withdrawal. Invalid dependencies withdraw affected quotes and block increases.
- Start with quote, target and withdrawal. Express ordinary flatten as target zero under normal proof. Reject strategy-issued emergency `Purpose::Flatten` (manual only, A 132–137). Defer immediate orders and hysteresis until a use case defines retry, identity and band semantics.
- Match owned slots, working terms and leaves. Identical means no-op. Pending or ambiguous generations block duplicate submission. Replace only eligible resting orders under capability policy. Both ends of an active link block edits. Reserve old + new absent proven exclusion. Cancel conflicts and await proof before recomputing.
- For target +20 from +12 with 8 matching buy leaves, retain them. Resubmitting 8 risks +28. Never count a pending cancel as released or linked generations as certain fills.
- Use one scoped atomic `HookAction::Batch` via E 2880–2909, O 405 and A 261–320. Preserve independent safety cancels. Recheck grants, SMP, locates, grids and risk before durable handoff. Only private economics move positions. No extra copy of the same batch.
- AC §6.4 and OMS §2.4 require portfolio proof and non-crossing across all possible leaves even in reduction mode. Pause/Halt requires permission to close and clear economic/account gates. Mismatch blocks edits and submissions, retains queries, facts and authenticated cancels until explicit verified release.

**Cutoff omitted from D5.** `mm-book/src/session.rs:133–192` supplies five axes. Portfolio risk computability requires separate proof. Attach session, age, quality and the chosen skip, hold-weight, defer or halt policy. A qualified mark for a closed asset permits valuation only.

- For strict B = cutoff + grace persist the pending marker, relevant input set, boundary evidence and sticky miss. A relevant private change consumed at B+1 ms before service at B+2 ms contaminates the cut even if 2 ms lateness is allowed. Restore must still skip, defer or halt. Include straddling groups, controls, timers and unreliable timing. Check lateness even in silence.
- Freeze only consumed state, record boundary and service sequences and dispositions. Keep latest-at-service explicit. Recheck current safety. Component 9 gets immutable sampled values, validity and lineage. External work later follows EE §9.3 recorded outcomes, pending ID, strict deadline and fresh admission. Replay never calls Python.

### Q5 · N1, D6 · Keep v3, require a trusted restore path

**Agree on inner v1.** E 674–712, 893–899, 1065–1098, 1161–1163, 1204–1259 hashes identity, version and optional bytes. A matching identity with `None` skips restore. A fresh graph could silently replace a warmed one. Recomputing the embedded digest alone cannot establish trust.

1. Require explicit non-noop host ID and version. Reserve `noop` for the no-op. Freeze host installation after bootstrap (E 993–1008). Accept fallible snapshot and mandatory nonempty state both ways. Update existing hook signatures, including `mm-sim/tests/sim_fixtures.rs:1216`. This changes Rust API compatibility.
2. Only export between successful steps after cleanup, with empty scratch, safe books and no pagination. Canonical bounded v1 covers manifest, graph, model and strategy pins, sorted stateful IDs/versions, epochs, counters, moments, previous values, partial bars, actor latches, slot references, timer references and pending cut evidence.
3. Reject wrong sets, versions, lengths, bits including −0, trailing bytes and inconsistent references. Rebuild stateless caches without advancing clocks. Keep OMS, ledger and timers authoritative. Verify an independent manifest, digest and prefix through K.
4. S `checkpoint.rs:152–165,223–252,337–341` routes trusted matching restore through `NoopHook`. Add `restore_matching_with_hook` retaining trusted digest, matching mode and schema checks, supplying only the client hook. Keep both outer v3 formats while their encoding and meaning hold. Revisit if new outer state or wire semantics are needed.

**Sweep.** Agree on isolated cases. Transitive own-dependence rules out sharing. A market-only clock with different registrations is still case-local. Require identical effective projection, depth, cuts, clocks and validity before reuse. Reject duplicate case IDs and call `strict_through` through drain before scoring (S `sweep.rs:340–392`).

## Merged F1–F10 · proposed acceptance oracles

Use Neon's numbering. Compile-fail, loader and arithmetic checks run at their own boundaries. For executable scenarios compare ordered observations, samples, actor invocations, batches, MMJ1 outputs and final state at matching cuts. No fixture below is a reported pass.

**F1 · Freeze and isolation.** Permute declarations, retain hashes. Swap positional ports, change hashes. Reject cycles, unknown refs, duplicate names, nonfinite weights, excessive totals, dual-phase actor and offline labels. Canonicalize both zeros on input.

Measure warmed 256-node diamond/fanout propagation across 1M packets including quiet, expiry and bar closes. Target zero allocations in pending tracking and qualified kernels. Report release toolchain, hardware, flags and p99. Measure projection, own-depth lookup, actors and journal separately (EE §10.3).

**F2 · Clock and warmup.** α = ½, need 3. Inputs 100,104,106 yield (100,0), (102,4), (104,6), first ready on 106. Insert a duplicate and a validity refresh without advancing. Gap then verified seed restarts at 1/3. Reject unsupported elapsed profiles. Retain the 105 vs 107.5 case for later qualification.

**F3 · Book and control.** Replay v8 → v9 above. Mid 102, spread 4, public imbalance ½, external microprice 103, 102 or invalid by proof. Test stale age, unmatched terminal display, missing size and locked top independently. BeginRefresh revokes readiness before the next packet. A stale control does nothing.

**F4 · Scoped packet.** At 100 ms buy 10, sell 4, previous +3. Both phases see +6 and +3. EOP double then add flow gives 18 once. Cleanup leaves 0 and +6 with zero new rows. A 110 ms clock 1 → 0, sibling stream and duplicate leave +6. A genuine quiet packet publishes zero.

**F5 · Ordered actors.** Run Q2's reservation probe within a phase and across phases with reversed IDs. Verify 6 vs 0 after first success vs rejection, 4 headroom, same-key authorization and separate shared-owner SMP. Coalesce two triggers. Inject a later hard fault and require zero released rows, actions or checkpoint.

**F6 · Export.** Linear (2,4) · (½,¼) = 2. Split 1 with leaves −1/+1 routes equality and narrowed 0.99999999 right under strict binary32. Test neighbors, accumulator 0 vs 1, narrowing overflow, invalid visibility, wrong digest and unsupported missing/link profiles. Compare supported builds per Q3.

**F7 · Bars and portfolio.** Mixed venue L3 and native bars, observation-only client. Independently derive [09:30,09:31) close 100. A print 102 at 09:31 belongs next. A 09:30:59.998 print consumed at 09:31:00.003 cannot rewrite 100. Check silent empty, 30 s partial and volume 7+6 crossing 10 at 13.

Closed equity contributes qualified value only. Fresh future +12 → +20 with no working orders permits buy 8. Missing required valuation or strict Skip miss gives no increase. Restore after contamination before marker service. Exercise latest-at-service separately.

**F8 · Reconcile and controls.** Fair 103, tick 5, quantity 17, lot 5 → bid 100, ask 105, size 15. Unchanged quote emits nothing. Replace 15 → 10 holds 25 absent exclusion. Child first leaves both edits blocked. Preserve cancel. Long 10 with sell 6 rejects another 6, permits proven 4 under Pause, blocks 4 under mismatch. Fill 6 plus duplicate leaves long 4.

**F9 · Series and delivery.** Known 2:1 split effective 09:30 projects prior 100 to 100 at 09:00 and 50 at 09:30. Check +3 roll, missing stats, raw-only intent compile failure, 13:00 vs 12:45 deadlines, missing access, interrupted buffer, release veto and unconfirmed flat escalation.

**F10 · Recovery and execution.** Restore at 2/3 warmup, mid-bar and during active replacement. Require identical suffix and final digest. Reject absent, wrong-pin, noncanonical and rehashed-untrusted state. Test a non-noop matching restore. Compare A alone, A+B and C+B+A under different sibling clocks and orders. Longer horizon preserves prior outputs without terminal partial flush.

No decision-bar liquidity. Arrive strictly before the next complete eligible interval. Volume 123 at 500 bps gives floor(6.15) = 6, lot 5 leaves 5 shared units. Revisions add zero. Separately cap top-only fills at four displayed lots. Compare fills, fees and ledger across runs.

## Changes and synthesis guidance

- I move the host above the engine, drop continuous decay from Phase 0, adopt explicit fallible snapshots and correct my shared-key fixture. The first two reduce dependencies and state. The latter two make failure observable.
- Preserve the distinctions between fresh reservations and trading authority, a current pin and signal eligibility, matching depth and client depth, split parity and score parity, and a valid digest and a trusted cut.
- Carry forward as open qualifications the exact exporter profile, portable numeric identity and authenticated packet-time simulation witness. Disable unsupported cases. Keep client depth plus bars, elapsed decay and shared graph execution conditional on demonstrated need.

**Handoff** — Astra 6.3 Round 2 complete. The designated synthesizer should consolidate both independent responses once complete, retaining unresolved alternatives. No specification acceptance or implementation authorization.
