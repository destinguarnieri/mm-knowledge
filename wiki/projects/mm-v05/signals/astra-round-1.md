# Component 8 · Signal graph, feature computation and strategy lifecycle — Astra 6.3, round 1

Status: draft

Independent investigation · 2026-12-25 · Blind. No peer work consulted.

## Scope and evidence

Can one deterministic client graph support a quote at packet completion and a portfolio decision days later, including restart, without a second execution path?

**Evidence key**

I = source inspection, C = governing contract, S = secondary account, P = proposal, A = arithmetic checked independently, Q = open qualification. All design sections below are P unless marked otherwise. Fixtures are proposed oracles. No Rust implementation, runtime reproduction, latency measurement or live qualification.

- I · Code paths below are relative to `/Users/destinguarnieri/Desktop/codebase/mm_v05` at `fbde26e0e9b1d4ce7e6951a555bf1bf52e27dead` (`mm_v05@fbde26e`), clean checkout.
- C · Wiki paths resolve under `/Users/destinguarnieri/Desktop/codebase/mm-knowledge/wiki/` at `d6639403ecd1a629e5abd4392fd1372c50268422`. Line references apply to the linked Markdown sources.
- [[projects/mm-v05/mm-v05-architecture|Blueprint]] 42–55, 72–98, 125–225, 281–295 sets direction. The page is in progress. The following confirmed revisions govern the detailed contracts.
- [[projects/mm-v05/event-engine/mm-v05-event-engine|EE 0.3]] 85–97, 145–154, 317–325, 360–376, 401–425, 474–521, 579–606, 616–644. One decision per actor per group, ordered reservations, scoped cleanup, cutoff, replay.
- [[projects/mm-v05/instrument-identity/mm-v05-instrument-identity|II 0.3]] 116–126, 129–169, 317–369, 375–386, 403–408. §3.3 covers venue qualification. §8.1 owns adjusted series isolation.
- [[projects/mm-v05/order-book/mm-v05-order-book|OB 0.2]] 143–164, [[projects/mm-v05/oms/mm-v05-oms|OMS 0.2]] 43–69, 84–110 and [[projects/mm-v05/exchange-simulation/mm-v05-exchange-simulation|ES 0.2]] 39–47, 83–97 govern publication, display evidence, admission and matching.
- S · [[projects/monte-deep-dive|Monte §§4–6.1]] 159–201, 209–236 describes bitsets, EOP ordering, labels, NNLS, binary32 splits and quote skew. Raw Monte source unverified. Borrow scheduling ideas only. MM requires stronger visibility evidence and its own matching rules.

## Findings at the pinned commit · I

| ID | Source and observation | Implication |
| --- | --- | --- |
| A1 | `Cargo.toml:1–51`, `clippy.toml:4–29`, `KNOWN_LIMITS.md:73–78,89–96,104–110`. Eight members, signals and risk deferred. Float arithmetic warns. Configured execution uses simulated profiles. | No existing strategy runtime or general portfolio risk engine to assume. |
| A2 | `crates/mm-types/src/lib.rs:15–41`, `crates/mm-types/src/fixed.rs:90–96,430,500`, `crates/mm-types/src/time.rs:212–239`, `crates/mm-types/src/canonical.rs:1–46,132–179`. Typed atoms, clocks, IDs, little-endian encoding and domain SHA-256 exist. | Keep feature math local. Reuse the codec. |
| A3 | `crates/mm-refdata/src/calendar.rs:74–106`, `crates/mm-format/src/records.rs:1350–1406`. Stitched intervals and wire `bar_spec_id` exist. Source search across `crates/*/src` found no `BarSpec` definition. | A wire ID alone cannot establish membership or completion. |
| A4 | `crates/mm-engine/src/engine.rs` (E below) 334–445, 491–503, 573–674, 1832–1857, 1989–2061. One filtered Phase 2 callback if visible, then summary cleanup. No Phase 1 actor or Phase 3 hook. | Replaying visible rows against the final view would invent intermediate books. |
| A5 | E 2739–2785, 2855–2909, 2651–2657 and `crates/mm-engine/src/engine/orders.rs:158–185,405`. Actions apply after the callback. Holds refresh at step end. Both batch entry points reach `self.batch`. | A vector of actors inside one current callback cannot observe earlier commits. |
| A6 | `crates/mm-engine/src/engine/books.rs:547–618,714–781`, E 1888–1952. Registered routes exclude bars. Published outcomes carry prints and crossing evidence. Summary flow saturates and maps unknown side to zero. | Use committed prints from one source and separately validated observation rows. |
| A7 | `crates/mm-book/src/view.rs:76–95,120–149,353–415`, `crates/mm-book/src/session.rs:133–192`. Mid rounds half-even. Own exclusion walks verified depth. Signal, valuation and trade eligibility differ. | A locked top can inform a signal while trading remains blocked. |
| A8 | `crates/mm-engine/src/engine/orders/visibility.rs:81–165,180–192`, `crates/mm-oms/src/exposure.rs:227–249`. Pins, scales and possible displays matter even after terminal evidence. Direct MBO uses a set and string conversion. | No assumed zero and no blanket allocation claim. |
| A9 | `crates/mm-engine/src/engine/orders/admission.rs:49–100,142–200,205–320`, `crates/mm-types/src/domain.rs:627–649`. Direct future hazards, order rules, projected risk and release checks exist. No open-window buffer calculation found there. | Gate physical openings until the II §8.4 proof exists. |
| A10 | E 44–45, 674–698, 888–899, 1065–1098, 1161–1163, 1201–1259. Engine v3 hashes hook identity and optional bytes. The hook API calls this `snapshot_state`. Restore skips absent bytes. | A stateful hook must reject absence before installation. |
| A11 | `crates/mm-sim/src/scheduler/checkpoint.rs:152–165,183–241,341`. Trusted v3 matching restore calls `restore`, which supplies `NoopHook`. Custom restore separately accepts a hook. | A non-noop ID would fail that trusted wrapper by inspection. Preserve both checks. |
| A12 | `crates/mm-sim/src/scheduler/sweep.rs:58–82,340–392`. Each supplied runner projects the shared tape and runs to end. Coverage check is separate. Results collect by ordered key. | Reject duplicate keys before collection. Require `strict_through` through drain before scoring. |

## Decisive example · the witness arrives one input later

I · `crates/mm-sim/src/scheduler/venue.rs:353–357,430–438,496–498` emits a dual-view witness from a client output. `crates/mm-engine/src/engine/orders.rs:483–493` installs it through a later input after checking the current pin. Equal timestamps do not merge steps.

1. A · Start with valid L2 version 8 and witness 8. Group 40 publishes version 9, bid 100 × 6 and ask 104 × 2 in price and size atoms. All other gates pass.
2. I → inference · At packet evaluation the witness still pins 8. A8 implies `None`. Group 41 installs witness 9. No second market decision is due. A stream of version changes can leave every packet microprice unavailable. This is an inferred integration risk.
3. A · Certified disjoint simulated depth gives `(104×6 + 100×2)/8 = 103`. Four confirmed own bid atoms instead give `(104×2 + 100×2)/4 = 102`. Both worlds fit the same top. Missing evidence cannot choose between them.
4. P · For an authenticated simulation manifest proving own orders absent, derive an ephemeral `DualView` witness at the current client pin inside the engine adapter. Use the same OB function. Bind mode and covered keys into bootstrap, hook and replay. No venue read or synthetic second trigger.
5. P · Otherwise require installed exact evidence. On subsequent visibility delivery refresh dependent validity and stateless values only, unless explicitly subscribed to that control. Never rewrite group 40. Q · Prove isolation of this capability from live and unqualified runs or disable packet microprice there.

## Proposed decisions · P

### Minimal ownership and numbers

- Production edges, consumer → dependency. Add `mm-engine → mm-signals` and `mm-signals → {mm-types, mm-book, mm-refdata, serde(derive), pinned pure-Rust libm}`. `mm-book` supplies borrowed tops and eligibility, `mm-refdata` supplies intervals. Put shared `BarSpec` in `mm-types`. No other new production edges.
- Keep the actor trait, graph and typed desired values in `mm-signals`. The engine adapter projects facts, translates desires and reconciles. Keep OMS and risk independent of feature math despite the blueprint diagram. No engine, sim, ledger, OMS, format, Python or Arrow import in signals.
- Inherit workspace lints plus `#![forbid(unsafe_code)]` and `#![deny(clippy::wildcard_enum_match_arm)]`. Only `BTreeMap/BTreeSet` as associative containers. Fixed arrays and preallocated vectors for hot storage. No I/O, async, OS time, ambient RNG, unordered reductions or runtime tzdata.
- Keep exact integer price, signed flow, time, volume, lots and money. Use checked wide ratios and specified rounding. A fixed-scale EMA quantizes each update. A · With unit atoms, mean 100, input 101 and α = ¼, rounding each step sticks at 100. Exact rational denominators grow with history.
- Use a private finite IEEE-754 `f64` wrapper `Finite64` only for normalized features, smoothing and inference. Reject nonfinite artifacts and intermediates, normalize either zero to +0, encode `to_bits()` as LE u64, reject noncanonical checkpoint bits. Pin operation order, nearest-even, gradual underflow, compiler, target, library and binary. Ban FMA, `mul_add`, fast-math and native tuning. Use `libm` for expm1/sqrt. Q · Audit backend and dependency codegen, require golden bits per supported build.
- A · `2^53` and `2^53+1` become the same binary64. Subtract exact anchors before conversion. Require exactly representable integer operands or reject. No epoch conversion to float. Convert model output as a bounded signed offset in declared units, round bid offsets down, asks up, quantities toward zero, range-check before casting, then checked integer addition and legal grid construction.
- Use `crates/mm-refdata/src/spec.rs:1710–1774` for directional price construction and validation. Check lot, min-notional, side, route and scale before creating `OrderIntent` (`crates/mm-oms/src/admission.rs:12–38`). Reject illegal results. Admission never silently repairs. Zero floats in OMS, accounting or simulator logic.

### Artifact and causal boundary

- Domain tags `mm:signal:v1\0`, `mm:model:v1\0`, `mm:graph:v1\0` over canonical tagged, length-prefixed bytes. Hash node kind/version, ordered input SignalIds, units, exact params, domain, clock, trigger, validity, warmup, reset, source selector and model pin. Intern equal content, reject digest conflicts.
- `model_sha256` covers ordered feature IDs, transforms, units, numeric profile, tree layout, thresholds, leaves, iteration limit, base and link. `graph_sha256` covers sorted definitions, named roots, bar and calendar pins, numeric policy and ordered subscriptions. Separately pin actor config, run policy, source bindings, code, refdata and model set in manifest.
- Reject cycles, missing edges, duplicate names/IDs, incompatible dimensions, impossible phase reads, unsupported versions, unknown fields and excess counts/depth before execution. Stable Kahn order by SignalId breaks ties. Preserve positional operands. Never hash index, path, JSON formatting or insertion order.
- A closed `OnlineNode` enum consumes only privately minted `OnlineId<T>`. The actor receives only a read-only online projection. Component 9 owns `LabelId<T>`, future buffers and fitting downstream of immutable samples. No shared node plugin, conversion or label opcode. Reject unknown serialized kinds. Q · Compile-fail label → model and label → actor, plus audit exported feature lineage. Types cannot detect a falsely labeled input dataset.

### Group dispatch and topological propagation

I · E 1452–1469, 1528–1541, 1687–1785, 1989–2061, 2378–2425, 2651–2657 shows the fault latch, opaque suppression, control paths and journal boundary. E 992–1008 permits hook replacement.

P · Install one engine-owned adapter via `with_hook` at bootstrap. Freeze that choice. Extend `EngineHook` with an optional fallible phased interface. Keep existing callbacks exclusively for legacy hooks. Each phase takes a fresh borrowed `EngineView`. Only actor dispatch can request execution.

```text
begin_group(view, accepted_facts) -> Result<TriggerSet, EngineFault>
end_of_packet(view)              -> Result<TriggerSet, EngineFault>
decide_one(view, actor, triggers, actions) -> Result<(), EngineFault>
cleanup(scope)                   -> Result<(), EngineFault>
```

Here trigger sets are bounded masks over compiled subscriptions. The engine calls each phase then drains its actor mask in order. Clock and control paths use only their own scopes. No graph callback can call `step`.

1. **Ingest.** During existing publication collect scoped committed print facts, event times and validity transitions in source order before outcomes move to outputs. Include epoch fences and gaps even if no rows reach the callback. On observation-only routes consume the filtered packet once. No recorder-only identity, provisional depth, duplicate, synthetic or pre-reseed contribution.
2. **Phase 1.** After the entire group applies, before E 1990's legacy dispatch, fold facts and read final eligible tops. A gap then seed in one group resets history before accepting post-seed facts. A suppressed invalidation revokes dependent readiness and calls the engine safety path, never a market actor. Pure repeats do nothing.
3. Mark changed roots, including validity changes and declared sample ticks even at unchanged prices. Drain reusable `PendingSignals` words by lowest set bit, clear before evaluating and mark only higher-index dependents. Pop via `trailing_zeros` on nonempty words. Preallocate dense node slots, fanout ranges, domain masks, trigger sets and scratch at compile time.
4. Stateful updates require their declared clock and a unique `(EngineSeq, phase, sample ordinal)`. Coalesce fan-in. Rechecking validity never advances a mean. Complete-update actors run after settling. Reject a Phase 1 dependency needing this packet's EOP value.
5. **Phase 2.** Seed EOP subscribers into the same ordered walk. Before index i all earlier pending work must settle. Finalize accumulators, event bars and downstream models, capture `PreviousPacket` inputs into scratch, then evaluate EOP actors and stage coalesced samples. Preserve ordered close ordinals if one group completes several bars.
6. **Per actor in either phase.** Coalesce sorted trigger IDs. Reject dual-phase market subscriptions. Engine loops by `(phase, StrategyId)` once per group, obtains one actor's bounded actions, drops the view, applies them, refreshes execution holds and rebuilds the view before the next actor. Use E 2747–2784's scratch pattern and `crates/mm-engine/src/engine/orders.rs:176–185`. Never recurse on actor output.
7. Freeze the phase's market sample. Earlier local proposals have no public display. Later actors see current reservations. Tag observations with sequence, phase, strategy, trigger set and ordinal. Stage sampler rows until step success. Any invariant or capacity fault discards staged output, stops that owner and forbids checkpoint export.
8. **Phase 3.** Alongside E 2054–2061 reset only touched domains' impulses, atomically publish captured values, expire `CrossingEvidence` and refresh stateless descendants. No rolling updates, actors, timer actions or sample sink in this API. Clear scratch before journal completion. The graph owns its own history, independent of the compatibility summary.

Default packet scope is the pinned instrument and source. A wider declared scope requires atomic delivery. A reset is an internal refresh, never a new qualifying sample.

**Other groups.** After fresh private economics, session/status, reference, OMS visibility or book controls, refresh affected roots before any subscribed decision, including silent instruments. Route each group once, including private evidence inside reconciliation. Preserve existing suppression. Never manufacture a market EOP. Recheck freshness on reads and sequenced expiry even in silence.

I · `crates/mm-engine/src/timer.rs:26–58,69–76`, E 536–560, 2388–2425. P · Arm from bootstrap and use engine registrations only. Rank 1 restrictions precede rank 6 strategy clock, bar close and portfolio cutoff in that suborder. Fire only the active generation. A stale wake changes no graph state. Reset only the fired clock. Replay consumes recorded wakes.

Q · Count allocations for a warmed 256-node fanout/diamond graph over 1M packets with quiet periods, validity changes and bar closes on the pinned release build. Require zero per propagation including bitset reuse. Measure projection, own-depth lookup, actor, journal and simulator separately. Report hardware, flags, allocations and p99 before claiming speed.

### Values, catalog and boundaries

`SignalValue<T> = Ready(T) | Warming { have, need } | Invalid(Reason)`. Carry source, as-of, unit, sequence and validity epoch. Invalid dominates warming, ties by declared port order. No last-good substitution. No NaN sentinel.

- Read `EngineView::book`, `book_eligibility`, scoped health and status at engine time. Missing input, gap, stale mark, halt, closure, unknown display, unsupported scale and numeric failure are distinct dispositions. Preserve a coarse `OwnDepthUnavailable` when OB returns only `None`. Recheck trading and portfolio gates independently.
- Reset affected history and partial bars on continuity loss, unproved rebinding, split or roll. Clear previous values. Require verified reseed after book loss. Block closed/halted inputs. Reset intraday state at breaks by default. Carry daily state only across expected closures under a pinned continuity policy. Unobserved required samples invalidate the chain and restart warmup.
- Warmup counts eligible samples on the declared clock, including the seed. Trading stays disabled through the manifest warmup window and until all required roots are ready. Independent safety cancellation remains active.

| Online primitive | Phase 0 semantics |
| --- | --- |
| `Midpoint`, `Spread` | Use OB mid and checked ask minus bid from one valid top. Missing side invalid. Locked spread zero. |
| `Microprice`, `BookImbalance` | Always exclude own for microprice. For explicitly public top imbalance use checked `(B−A)/(B+A)` with known sizes and positive sum. Never substitute it for external depth. |
| `SignedTradeFlow` | Sum observed buys positive and sells negative in checked same-scale i128. Unknown aggressor invalidates signed flow. Genuine quiet publication in domain yields zero. No double count from crossing evidence, fills or secondary rows. |
| `Ema`, `EwmaVar` | Seed `m=x,v=0`. For each sample `d=x−m`, `v'=(1−α)×(v+α×d×d)`, `m'=m+α×d`. Population variance. Event α in (0,1], or `−expm1(−ln2×Δengine/H)` with pinned ln2, H positive. Zero elapsed gives zero weight and no warmup credit. Reject negative elapsed or bad variance. |
| `SessionBarBuilder`, `PreviousPacket` | Rules below. Previous starts warming, captures the complete tagged value at EOP and publishes only in cleanup for its domain. |
| `LinearCombination` | Ordered separate multiply and add with explicit intercept, finite weights, pinned centering and scaling. NNLS training stays offline. Validate nonnegativity where declared. |
| `TreeEnsemble` | Bounded scalar additive GBDT, identity link, ordered base plus weighted leaves. Pin strict `<` and split precision. For binary32 export round input and threshold once to finite binary32, widen for comparison. Require every feature ready. Reject categorical, missing-branch reliance, invalid children, cycles or unsupported objectives. |

Q · Compare exported vectors, feature order, validity, exact split sides and scores with the pinned exporter before enabling each profile. Defer expression languages, arbitrary callbacks, arbitrary model runtimes, auto-fit and additional indicators until an actual graph needs them.

**Bars.** Pin clock, source, calendar and trade-date versions, origin, threshold/units, trade conditions, auction, break, empty, partial, lateness, completion and cutoff. Reject unsupported combinations. Default exclude auctions, close on known observations, no late decision revisions.

- UTC, RTH, ETH and trade-date windows use exchange membership in half-open intervals, split at breaks, with daily grouping by certified trade date. Retain the closing interval through a same-time Rank 1 transition. Rank 6 closes even in silence. Empty has no OHLC. Partial remains labeled and ineligible by default.
- Keep the next bucket separate when equal-time public data precedes close. Bound simultaneously open buckets and close buffers. Refuse unproved timestamps or overflow. For volume/dollar count the entire crossing print once then reset to zero. Require a nonnegative dollar convention and currency. Reset at breaks. Process each close in order, one actor decision on the settled set.
- Select either local aggregation or validated Schema 5 per series. Verify wire ID against the pinned catalog. Never count revisions twice. Respect the mixed client observation limit (`KNOWN_LIMITS.md:107`). Reject unavailable size/depth features. No simulated venue data in a client feature.

**Corporate actions.** Only raw `InstrumentId` binds execution. A separate research `SeriesId` projection composes deduplicated visible actions with `observation < effective ≤ anchor`. Prior completed eligible statistics alone drive continuous rolls. Freeze prior decisions. No adjusted-to-raw price cast. Use an explicit executable raw leg and raw reference, or refuse. Leave custody, cash flows and reconciliation to their owners.

### One strategy lifecycle

```rust
trait Actor {
    fn observe(&mut self, cut: &DecisionView, triggers: &[TriggerId]);
    fn desired(&self, out: &mut DesiredBuffer) -> Result<(), StrategyFault>;
}
// Engine adapter alone reconciles DesiredBuffer against the fresh EngineView.
```

- One actor owns one account and declared slots. `observe` updates deterministic state. `desired` emits typed quote terms, signed position targets, explicit hold or withdrawal. Quote and portfolio actors differ in clocks and desired values. Neither mints order IDs nor marks itself filled.
- **Reconcile.** Read ledger position, all possible exposure, open generations and active links. Match owned slots by strategy, instrument, route and side. Refuse ambiguous ownership. One working generation per slot apart from its linked replacement. Identical leaves and terms → no-op. Empty slot → submit. Withdraw → cancel every possible survivor under authority.
- For absolute account targets require exclusive target ownership. Compute signed target minus actual position. Retain matching working leaves. On incompatible or uncertain working orders cancel owned conflicts and await proof, then recompute. Never subtract both pending replace endpoints as certain fills. Shared account exposure and spot base stay in the risk check.
- Reprice only unencumbered `Resting` via permitted replace with fresh leaves, else cancel then await terminal proof. During `PendingSubmit`, `PendingCancel`, `PendingSubmitAndCancel`, `PendingFill` or `ActiveReplaceLink` at either end, no new edit or duplicate submit. Preserve independent cancel demand. `modify_pipelining = None`. Reserve old + new unless OMS proves exclusion.
- I · `crates/mm-oms/src/lib.rs:119–139`, `crates/mm-oms/src/exposure.rs:141–225`, `crates/mm-engine/src/engine/orders.rs:41–60`, `crates/mm-engine/src/engine/orders/private.rs:321–365,445–449` expose links, holds, batches and ledger contribution credit.
- Emit one scoped `HookAction::Batch(OrderBatch)` through the same handler as `OmsInput::Batch`. Enforce actor identity. No second sequenced copy. Keep safety cancels independent. Plan → risk, grants, SMP, locates and grids → commit → durable release revalidation → private evidence → ledger → OMS contribution delta. A policy rejection preserves observations and consumes no order IDs.
- On invalid input withdraw dependent quotes, block increases and apply the declared unavailable-instrument policy. `ReduceOnly` needs proven non-crossing including all possible same-side leaves and qualified portfolio reduction. Ordinary Pause/Halt allows only independently proved reductions with trading status, can-close and clear economic/account gates. A venue halt can prevent those too.
- `ReconciliationMismatch` blocks submits and edits even for reductions. Preserve facts, queries and authenticated cancels. Only explicit verified latch release clears it. No actor emergency flatten. Hard fault stops outputs and requires verified recovery.
- For physical delivery require complete broker/exchange exit windows. Subtract open-time buffer from earliest notice, last trade or broker cutoff. Enforce earlier no-new-risk at admission and release. Re-evaluate interruptions without moving the hazard later. Cancel and escalate until flat with working exposure reconciled. A timer cannot prove flatness.

**Portfolio and research.** At a strict marker freeze only consumed features through B = cutoff + grace, recording boundary and service sequences, ages, eligibility and policy per leg. Track a sticky miss per pending marker when a relevant group observed after B enters first, including private and control changes. A straddling group belongs later. Check service lateness even in silence. Skip, defer or halt on late service, contaminated cut or missing proof. Keep latest-at-service distinct. A qualified closed asset can contribute valuation only. Block increases if portfolio risk is unknown.

Use the same order path for `TopOnlyBbo` and `BarParticipation`. No fills from a decision bar. The Component 9 `Sampler` receives immutable samples keyed by graph, sequence, phase, domain and ordinal plus validity. External decisions later require EE §9.3 recorded requests, deadlines, outcomes and fresh admission. No Python on replay.

### Checkpoint, replay and isolation

- Use existing engine v3 hook bytes only between successful completed steps after Phase 3. Pin a fixed non-noop ID and version. Require `Some` on every safe cut. Add a required-state check at E 1161 and a readiness check at E 1204. Reject absent payload, dirty scratch, active callback, fault or invalid pins. Defer through unsafe books and pagination. No new outer field needed.
- Canonical envelope v1 binds manifest pins and hashes two slices under `mm:signal-state:v1\0` and `mm:strategy-state:v1\0`. `SignalGraphCheckpoint` stores sorted SignalId, state version, validity epoch, counters, mean/variance, clock anchors, previous values, partial bars and cutoff evidence. `StrategyCheckpoint` stores sorted StrategyId, version, deterministic actor state, slot bindings, latches and last serviced markers. Include pending external work when supported.
- Never serialize topo indices, scratch, stateless caches or duplicate ledger/OMS/timer authority. Validate bounds before allocation, strict order, exact ID sets, lengths, tags, numeric bits, pin equality and no trailing bytes. After engine restore cross-check timer and order references and rebuild stateless values without ticks, decisions or samples.
- Require independently trusted state and journal prefix. Add `restore_matching_with_hook` retaining A11's trusted v3 checks and passing the supplied hook to client restore only. Keep venue hook-free. Bump outer versions only for outer schema changes. Use existing canonical observation payloads for bounded decision metadata. New wire variants would require a journal version decision.
- Verify uninterrupted versus restore after K on ordered outputs, sample suffix and final digest. Require `Run(T1) == Prefix(Run(T2), T1)` with identical covered history, excluding declared terminal actions. Never flush a partial bar because the file ends.
- Tag roots `MarketOnly` or `OwnDependent` and propagate dependence by union. Microprice always own-dependent. Public imbalance qualifies as market-only for independently proved disjoint feeds. Treat unknowns as case-local. Phase 0 shares immutable tape and pinned definitions only. Future reuse also requires identical projection, clocks, domain cuts, validity and standalone evidence.

## Ten proposed golden fixtures · P, arithmetic A

Each fixture asserts ordered observations, actor count, batch outcome and post-cleanup state where applicable. Numeric examples use atoms unless stated. No fixture has been run in Rust.

**F1 · Identity and inference.** Permute declaration order for features (2,4) with weights (½,¼). Same IDs, score 2. Swap positional wiring and require a different digest. A tree with split 1, left −1, right +1 routes equality right. Binary32 rounds `1−2^-26` to 1 while binary64 routes left. Reject wrong precision pin, NaN, a cycle and a label edge.

**F2 · One packet, two phases.** Instrument A has previous flow 7, then buy 3 and sell 1. Phase 1 sees 2 and 7. EOP parent doubles flow to 4, child adds flow to get 6 once. A second subscription for the same actor across both phases fails load. One row. Cleanup leaves flow 0, previous 2, no extra row or actor. A packet for B, a timer and a duplicate for A leave 2 intact. Genuine quiet A publishes 0.

**F3 · Display and validity.** Replay the decisive 100 × 6 / 104 × 2 example. Mid 102, spread 4, public imbalance ½. Expect microprice 103, 102 or invalid by proof. Pin drift or unmatched terminal display invalidates. A gap then seed resets warmup even within one group. No stale flow or repeated crossing print.

**F4 · Warm restart.** Event α = ½ and need 3. Samples 10,14,12,16 give (mean, variance) = (10,0), (12,4), (12,2), (14,5). First ready on 12. Resume after sample 2 and after 3, compare suffix bytes and final digest. Reject absent state, altered model and duplicate node. Q · Check one elapsed half-life against α = ½ in the qualified math profile.

**F5 · Bars and breaks.** Start `[09:30,09:31)` with one trade 100. A 102 print at 09:31 belongs to the next bucket even if delivered before close. Close first at 100. A 09:30:59.998 print delivered at 09:31:00.003 cannot change it. A silent full interval is empty. An early break at 09:32:30 truncates the 09:32 bar to 30 s, partial. Volume threshold 10 with prints 7,6 closes at 13 with zero carry.

**F6 · Asynchronous decision.** At a cutoff, closed equity has a qualified valuation, open future is fresh, total risk proved. Skip the equity, target +20 futures from +12 with no orders, propose buy 8. Remove required valuation or consume relevant post-boundary input before a strict Skip marker → no increase. Restore before the marker and retain the miss.

**F7 · Earlier reservations.** Long 10, two actors request reduction by 6 each, all other gates pass. Lower ID commits 6. Higher ID sees 4 free and abstains under all-or-none sizing. A forced second 6 fails because 12 > 10. If the first batch is rejected the second can submit 6. One private fill of 6 plus duplicate leaves long 4.

**F8 · Quote reconciliation.** Fair 103, tick 5, size 17, lot 5 → bid 100, ask 105, size 15. Replace resting 15 with 10, nonexclusive hold 25. Child accepted first still blocks edits until parent resolved. Halt preserves cancel. Mismatch blocks even reduction. Require explicit clearance. No second submit from an unchanged desired quote.

**F9 · Identity and delivery.** A known 2-for-1 split effective 09:30 keeps prior 100 at 09:00 and projects 50 at 09:30. Reject SeriesId in an intent. Independently, earliest hazard 13:20, closed 12:00–13:00 and 30 open minutes buffer give 11:50. Missing broker windows block entry. Nonzero working exposure at deadline escalates.

**F10 · Matching and sweep.** Decision bar volume unavailable for fills. Arrive before the next complete eligible interval, volume 123, cap 500 bps, lot 5 → shared budget 5. Top-only case with 4 opposite lots consumes at most 4 lots. Compare A alone, A+B and C+B+A with different sibling timers and orders. Extend horizon and restore trusted matching mid-run. Require identical A prefix, samples, orders, fills and ledger.

## Questions for Gemini Neon · Round 2

1. What smaller engine seam makes F7's second actor see committed holds across both phases while preserving fault atomicity?
2. Can a packet actor obtain a current dual-view pin without a manifest capability or a later decision group? Which input proves absence at that cut?
3. Which concrete exporter and target qualify strict split parity, and what error case would justify fixed-point smoothing instead?
4. What minimum persistent evidence detects a missed strict marker across restore when the contaminating group was private or a timer?
5. Can mixed observation-only cases support the required depth safely, or should configuration reject those graphs until a client route exists?

**Handoff** — Independent Round 1 complete. Gemini Neon to cross-examine these proposals in Round 2 after both independent investigations close. No specification acceptance or implementation authorization.
