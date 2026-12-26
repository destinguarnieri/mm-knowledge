# Component 9 · Research framework, model fitting and deployment parity — Astra 6.3, round 1

Status: draft

**Independent investigation** · 2026-12-26 · Equal peer with Gemini Neon · Blind Round 1, no prior peer exposure.

**Recommendation.** Generate durable training data by replaying sealed journals with a Rust sampler. Promote a frozen graph and model together. Treat a Python portfolio answer as a new sequenced input. These three choices keep one authoritative record of what the strategy could see and what Rust accepted.

## Scope and common inputs

**I** means inspected source, **C** an accepted contract, **S** a secondary account, **P** a proposal, **A** independently checked arithmetic and **Q** an open qualification gate. Inferences below describe possible failures, without claiming a reproduced Rust defect.

- **I** Clean `/Users/destinguarnieri/Desktop/codebase/mm_v05` at `45b8984baf80f9024effec905ea6b5f8ef2094ba` (`45b8984`). Rust paths below are relative to that root. Source layout uses `crates/mm-signals/src/graph/{mod,freeze,run}.rs` in place of a flat graph file.
- **I** Local probes returned macOS 15.8.5 arm64, Rust 1.100.1, Python 3.13.1 and `/Users/destinguarnieri/.local/bin/uv` 0.5.24. No builds, new bindings, data runs or performance tests in this round.
- **C** Wiki paths resolve under `/Users/destinguarnieri/Desktop/codebase/mm-knowledge/wiki/projects/mm-v05/` at `6dc674c` unless marked otherwise. [[projects/mm-v05/mm-v05-architecture|Architecture]] lines 24–34, 125–225, 315–324 define the language boundary, clean harness, parity and delivery phases.
- **C** [[projects/mm-v05/capture-and-storage/mm-v05-capture-and-storage|CS 0.3]] lines 292–298, 361–371 require typed streams, derived Parquet, separate measurements and identical Fixture 16 inputs. [[projects/mm-v05/event-engine/mm-v05-event-engine|EE 0.3]] lines 139–141, 278–286, 529–545, 579–606, 868–869 govern external work and replay.
- **C** [[projects/mm-v05/signals/mm-v05-signals|Signals 0.2]] lines 28–37, 58–60, 68–102, 155–158 place the host above the engine and define online identity, validity, sampling and numeric gates. [[projects/mm-v05/exchange-simulation/mm-v05-exchange-simulation|ES 0.2]] lines 68–87, 96–97, 123–124 define execution fidelity and isolation.
- **S** [[projects/mm-v05/components-1-8-checkpoint-report|C1–8 report]] lines 15–38, 43–59 reports 420 passes in each profile, codec/restore/sweep equivalence and a 250k-packet Rust probe. This is baseline evidence only. Reuse `crates/mm-signals/tests/checkpoint_components_1_to_8.rs:1325,1491,1806`.
- **S** [[projects/monte-deep-dive|Monte account]] (`../monte-deep-dive.md:203–205,209–222,389–392`) suggests event sampling, baseline-relative predictors, no-change scoring, independent fixtures and profiling. Raw Monte source uninspected. Its links, DART support, sample counts and cutoffs confer no MM qualification.

## Findings at 45b8984

| ID | Inspected source (I) | Implication |
| --- | --- | --- |
| A1 | `Cargo.toml:1–27,39–55,68–71` lists nine members. `deny.toml:3–35` checks default features, bans OpenSSL and unknown sources, restricts licenses. | Default-off PyO3 can escape normal dependency review. A wheel needs its own full check. |
| A2 | `crates/mm-format/src/mmb1.rs:92–118,740–754,921–928,1080–1110,1218–1229,1789–1806` separates physical checks from plain dictionary/row CRC32C, catalog and recomputed payload verification. | Opening alone cannot authorize a projected batch. Full verification currently retains a segment when returning blocks. |
| A3 | `crates/mm-format/src/mmj1.rs:620–638,997–1009,1208–1249,1535–1568` and `crates/mm-engine/src/engine.rs:3624–3645,3754–3828` check journal structure, receipts, ordered outputs, prefix and optionally final state. | Require an independent final digest. Matching a sequence alone cannot identify a run. |
| A4 | `crates/mm-signals/src/host.rs:74–84,846–855` emits nonempty slices with sequence, phase, SignalId, value and secondary, returning unit. `crates/mm-signals/src/host/projection.rs:17–30,250–285` skips refresh, gap and unseeded samples. | No time, row ordinal, gap proof or delivery acknowledgement. Absent rows cannot distinguish silence from invalidation. |
| A5 | `crates/mm-engine/src/engine.rs:1544–1557`, `crates/mm-sim/src/scheduler.rs:612–653,1113–1158` finish the hook, preflight consequences, optionally append, then advance. A faulted runner refuses sealing. | A callback can outlive a rejected step. This is the publication boundary in `KNOWN_LIMITS.md:127,132`. |
| A6 | `crates/mm-signals/src/graph/mod.rs:37–55,110–123,145–163,253–261` and `crates/mm-signals/src/graph/freeze.rs:35–125,210–225,259–271,286–302,399–407,425–463` compare feature lineage to a name before parent digests resolve. Node IDs already include parent content, selected ports and model digest. | Same-name substitutions can pass the local model check. A pinned final graph detects drift only if independently checked. See `KNOWN_LIMITS.md:133`. |
| A7 | `crates/mm-signals/src/inference.rs:37–55,79–92,101–166,180–205,261–268,284–333` checks supplied hash, dimensions, NNLS signs and tree profile. Evaluation applies affine transforms in place, checks all XGB inputs, returns one score. | No path oracle in that API. Supplying the candidate's own hash proves no training provenance. |
| A8 | `crates/mm-engine/src/io.rs:238–302,634–791`, `crates/mm-engine/src/engine/phases.rs:12–26,51–71` and `crates/mm-signals/src/host.rs:23–39,158–164,745–797` expose neither external request/result variants nor an external actor input kind. | EE §9.3 needs Rust changes. Wrapping synchronous observe in PyO3 would call Python during replay. |
| A9 | `crates/mm-sim/src/scheduler/sweep.rs:58–81,90–120,339–399` checks lagged receipts and drain, shares one decoded tape, rejects duplicate keys and runs each case through end. | Multiple tapes need explicit assembly. The sealed recorder and score window still belong to the caller. |
| A10 | `KNOWN_LIMITS.md:74–76,91–93,105–108,118–126,131` limits matching, gross risk, spot targets and sharing. `crates/mm-engine/src/engine/manifest.rs:7–60,93–102` pins one simulation venue and disjoint projection. | Keep claims within supported execution scope. A simulated risk check cannot establish live or portfolio-margin readiness. |

## Proposed decisions (P unless marked)

### 1 · Build and authority

- Keep `crates/mm-py/` an explicitly excluded, standalone Cargo workspace with its own lock, Rust version, release overflow checks and direct path dependencies into the root. Produce `mm_py._native` as a PyO3 cdylib. No reverse edge or Python build script in the nine crates.
- Compared with one optional-feature member, two locks add drift risk but keep even root all-feature builds independent of Python. CI compares shared core versions/features and runs root fmt, check, dev/dst tests, clippy and `cargo deny check` with Python absent.
- In a separate job run the bridge checks and deny with explicit root policy and the complete wheel feature graph, including Arrow/FFI. Verify no policy exceptions, unreviewed licenses or OpenSSL. Use maturin's extension linking only for the wheel. Use a Rust-only test target for bridge logic and test the actual extension by wheel import.
- `python/pyproject.toml` pins maturin, manifest path `../crates/mm-py/Cargo.toml`, Python source `.`, module and Python ≥3.11. Pin the uv tool separately and lock PyArrow, Polars and fit dependencies in `python/uv.lock`. Build locked wheels from the checkout and install into a fresh environment outside the source path.
- `python/mm_py/` exposes immutable handles and typed results. `python/research/experiments/` imports `python/research/harness/`, which imports `mm_py`. Enforce via import tests and a clean install with experiments absent. No experiment discovery, pickle, dynamic code or Python interpreter in production Rust.
- Separate offline setup from execution. Run research Python with no network/socket creation, credentials, keychain, signing service, inherited descriptors beyond approved pipes, or writable trusted inputs. Mount entitled data read-only and a private output area. Only Rust verifies and admits artifacts.
- A PyO3 facade cannot sandbox arbitrary Python. For the bar callback isolate the worker further, with only code, bounded request/reply pipes and no tape, journal or future rows. Rust owns scheduling and state outside that process. Reject worker startup without enforced isolation.
- **Q** Prove the locked wheel and sandbox on macOS arm64 and Linux, including denied socket, credential, file and subprocess access, malformed responses and resource exhaustion. No live callbacks or performance claims in this round.

### 2 · One verified projection and one dataset commit

1. Resolve opaque input IDs against independently authenticated, entitlement-checked manifests. Bound compressed and decoded sizes, counts and nesting before allocation. Reject unresolved dependencies, profile/root mismatches, partial groups and recovery tails. Never trust a hash supplied alongside arbitrary bytes by an experiment.
2. For MMB1 use `Mmb1Reader::open_verified` then `verified_blocks_with_profile` before exposure. Replay reuses `SharedMmb1Tape::decode` and its authenticated contexts (`crates/mm-sim/src/scheduler/source.rs:258–275`). Keep whole-segment limits until measured memory justifies another verified pass.
3. For MMJ1 require `Mmj1Reader::open_verified`, receipt-checked blocks, `decode_journal_step`, contiguous genesis or trusted checkpoint and continuation chain. Require `replay_mmj1(..., Some(expected_digest))` for certified execution and sample tables. Stop at the first mismatch.
4. Resolve RefData through Rust at the consumed cut and requested effective time. Verify initial and updated roots, catalog and calendars. Preserve missing, unusable and withdrawn states. A latest-state join can leak tomorrow's revision (`crates/mm-refdata/src/snapshot.rs:2641–2646,2841–2863,3141–3172`).

**P · Arrow v1** — Per-family RecordBatch streams via `pyo3-arrow` and `__arrow_c_stream__`. Expose PyArrow and Polars over the same buffers. Pin schema and enum versions. Nullable fields require validity bitmaps. Reject nonfinite payloads and inconsistent tags.

| Stream | Required columns and semantics |
| --- | --- |
| Market and group directory | Global offset, group start/count and IDs u64, family/version u16, source ordinal and flags u32, clocks i64 ns with presence/provenance, delta i32, price and archive quantity i64 with exponents i8, MBP list of typed level structs. Preserve controls and boundary-only rows. Filtered analytics cannot feed replay. |
| Journal and RefData | Run digest fixed[32], seq/group u64, engine time i64, nullable receipt, typed input and ordered output ordinal u32 with child records. Effective time, visibility cut, commit, root, instrument/feed IDs, definition, scales, lot/tick and resolution status for mirrors. |
| Samples | Case and graph digest, seq, phase, slice ordinal u32, SignalId fixed[32], output selector, domain, unit. Encode both channels independently as Ready, Warming(have,need u32) or Invalid(reason). Ready carries Atoms, Anchored(price i64, offset bits u64) or Scalar(bits u64). |
| Economics | Economic ID, revision, group and posting ordinal, account, asset, currency, signed amounts and scales. Preserve i128 quantities, money and signal atoms as 16-byte signed little-endian two's complement with checked helpers. Avoid decimal precision loss at the i128 extremes. |

**I** Column anchors are `crates/mm-format/src/records.rs:238–287,751–773,1878–1910`, `crates/mm-signals/src/lib.rs:16–34`, `crates/mm-signals/src/numeric.rs:18–45,93–106` and `crates/mm-types/src/fixed.rs:16,96,430,500,591–595`. Journal `LedgerCommitted` reports counts (`crates/mm-engine/src/io.rs:681–695`). Capture actual posting deltas from `crates/mm-accounting/src/ledger.rs:2051–2055`.

**P · Publication protocol**

- Enable recording before step one. Treat the run sink as diagnostic only. After successful drain and seal, rebuild the identical Rust host with an empty private sampler and replay the verified cut. Generate the canonical dataset solely from that pass. This costs another pass and removes a dual-write recovery protocol.
- Bind each callback to its replay step, enumerate rows in slice order and join phase/domain via the frozen catalog. Record per-step counts including zero, ordered row hashes and a contiguous sequence directory.
- At each step compare emitted keys with the eligible domain/phase nodes from the host projection before writing. Check the written file against these counts and hashes on readback. Latch sink overflow/write errors out of band because the callback cannot return failure. Any error invalidates the entire staging area.
- For label construction add a narrow Rust replay observer of accepted prints, atomic top changes, own visibility, control/validity transitions and observation times. Use the same engine facts and book eligibility as the host. Neither sparse sink rows nor raw trade counts establish path validity.
- Seal a derived manifest over run/case, ordered physical and canonical input hashes, bootstrap, journal bounds and prefixes, final state, RefData, graph, sampler/version, schema, row hashes/order/counts and output hashes. Write below `/data/mm/{colo}/derived/`, sync staged files, publish the manifest last by atomic no-clobber install and sync directory.
- Retry by logical identity and verify content. Identical output is a no-op. Conflicting hashes, missing steps or duplicate keys fail closed. Ignore unpublished parts. Replaying a failed run's longest readable prefix cannot qualify that run. Independently sealed earlier cuts remain valid.
- **Q** Only replace this with streaming publication if measured replay cost warrants it and crash tests show equivalent completeness. For CS §9 pin input hashes, entitlement, host, cache, codec, repetitions and workers. Time I/O/index, inflation, decode/integrity, column assembly, handoff and Polars separately across MMB1, paired DBN, Avro and Parquet.
- **Q** Include dense, sparse, interleaved and burst cases, both-clock selectivity, bytes/read, skipped blocks, groups/s, p99.9, RSS, copies, allocations and capture sync latency. Prove pointer ownership, reader drop and exactly-once capsule release. Raw DBN requires a qualified source adapter before parity claims.

### 3 · Offline labels and evaluation

- Keep `LabelId<T>` in the offline module alone. Online specs accept the closed Rust node grammar and resolved `OnlineId<T>` ports. Reject labels, arbitrary Python columns and unknown transforms recursively. Reconstruct fit matrices from pinned online roots. Recompute feature prefixes after truncating future input as a leakage test.
- Choose one declared observation clock, source, domain, phase and sampling predicate per study. Default to end-of-packet after accepted activity. Pin warmup start, trigger and cut. Keep invalid samples and report counts. Never align by exchange timestamp alone or join a later phase into an earlier decision.
- `TimeLookahead(h)` uses the eligible state as of exact client time t+h after all complete groups through that instant. Record the last contributing sequence and the deadline. Require coverage through the deadline, recheck freshness there, and never borrow the next quote.
- `TradeCountLookahead(n)` counts later accepted prints once. If n lands inside a packet, use its committed end and report overshoot. `BboChangeLookahead(n, price|size|either)` counts qualifying committed public top transitions once per packet. Both require positive n, a predeclared maximum duration and a proven endpoint.
- Censor across gaps, stale/unknown own visibility, invalid books, resets, session breaks, changed bindings, unmet counts or missing tail proof. Carry reason and actual endpoint. A later reseed cannot repair the interval. Derive counts from `crates/mm-engine/src/engine/phases.rs:51–69,83–97`.
- Use public midpoint M(t) and own-excluding microprice U(end) on the same instrument. Predict Δ = U(end) − M(t) in atoms or 10,000 Δ/M(t) bps for M(t)>0. Subtract integer anchors first. Never substitute current microprice or the secondary offset. See `crates/mm-signals/src/adapter.rs:9–48`, `crates/mm-signals/src/graph/run.rs:148–159`, `crates/mm-signals/src/numeric.rs:133–159`.
- Keep fill markouts separate. Anchor to fill price and declared fill clock, multiply by side, report gross, fees and net with currency, multiplier and as-of commission status. Unpriced fees leave net unknown.
- Cancel persistent basis with causal reference innovations, e.g. traded EMA + fixed ratio × (reference price − reference EMA), then subtract traded midpoint for a price-centered feature. Keep zero-centered features unchanged. Respect `crates/mm-signals/src/graph/freeze.rs:293–297`. Cross-domain composition stays in the host or offline until a parity-tested online equivalent exists.
- Split on global chronological boundaries shared by every asset. Freeze all candidate horizons before selection. For each boundary B embargo earlier anchors with t + Hmax ≥ B, using the longest time horizon or count cap. Also purge any actual label/availability endpoint ≥ B. Keep equal-time groups together. Enforce each fold's end including the final drain.
- Fit transforms, universe rules and weights on training data only. Use validation for horizon, early stopping and model choice. Freeze once before final test. Preserve causal warmup. No random split or backward fill. Report exclusions by reason, row count, nonoverlap count, days, bias and incremental lift on identical eligible rows.
- Score forward `R²_no_change = 1 − Σ(y−ŷ)² / Σy²`. Empty or zero denominator is undefined. Report contemporaneous diagnostics separately. **Q** Predeclare real-data sufficiency and economic thresholds with Destin. Synthetic fixtures demonstrate mechanics only.

### 4 · Fit, identity and promotion

1. Freeze the feature graph in Rust. Export its digest and ordered tuples (parent SignalId, output, unit, anchor, phase, domain, scale, shift). Match training and inference projection order exactly (`crates/mm-signals/src/graph/run.rs:73–96,144–146`). Preserve validity even on unvisited tree branches.
2. Fit zero-intercept NNLS on train-scaled columns, reject zero variance, unscale once and export nonnegative weights in port order. Keep centering in a reproducible online input or reject promotion. Ordinary linear fits may bind a finite intercept. Use `Model::Linear` in `LinearCombination`.
3. For `TreeEnsemble` accept scalar additive boosters, one tree per iteration, explicit selected range, base, weights, leaf precision, ordered nodes, feature mapping and threshold bits. Slice to selected iteration inclusively with normalized indexing. Reject DART, categorical, missing-dependent routing, unsupported links and unproved conversions. Qualify quantile fits separately if their raw output meets Identity.
4. Replace the early name comparison in A6. Keep shape checks there. At child resolution compare each `Feature.lineage` with the corresponding resolved parent SignalId digest, in order, before computing child content. Reject legacy name-only exports for promotion. Version the export and migrate test builders explicitly. No name fallback.
5. Compute `model_sha256` with Rust canonical encoding. Freeze the model-bearing graph and verify the final `graph_sha256` including subscriptions. Bind both graph hashes, ordered tuples and model digest in an independently approved outer manifest. Putting the final graph hash inside the model would create a hash cycle.
6. Bind source/label and split manifests, data cuts, trainer and exporter builds, locks, parameters, seeds, selected range, original fit bytes, numeric profile and parity report. Rebuild and check from an independent trust root at load. Candidate-provided expected hashes cannot authorize promotion.
7. **I → P** `crates/mm-signals/src/adapter.rs:62–88` and `crates/mm-signals/src/graph/freeze.rs:35–55` include a disjoint simulation manifest in book identity. A changed projection may change parent IDs. Require a new binding and qualification when IDs differ. Never strip the witness to force portability.

**P · Automated promotion gate** — Run per artifact, profile, exporter version and pinned release target. Fail on the first unexplained discrepancy and retain the vector, path, bits and pins.

- Require ≥10,000 deterministic ready vectors per candidate, e.g. 6,000 held-out feature rows outside the final test, 2,000 threshold/rounding probes and 2,000 seeded stress cases. Add path-constrained probes until every reachable branch is covered. Add separate invalid/warming, overflow and mutation cases. No padding with duplicates.
- Compare the original fitted library's leaf IDs with an independent Python traversal of its source representation and a diagnostic Rust trace from the actual evaluator. Map renumbered nodes explicitly. Require 100% branch and leaf agreement per tree. Reject unproved coverage or unsupported source semantics.
- After ordered binary64 scale then shift, `XgboostLtF32` narrows all features and thresholds to finite f32 and uses strict `<`. `LightgbmLeF64` compares f64 with `≤`. Under MM Identity add products in order from base/intercept, no FMA, canonical +0. Require exact Python MM-oracle versus Rust bits, validity and reasons.
- **Q** A native library raw margin may use different accumulation. Require exact agreement or a preapproved per-profile bound derived from the actual operation count, precision and sum of absolute terms. Log maximum error and require identical downstream integer decisions. Until justified, any mismatch blocks promotion. No tolerance on paths.
- **Q** Repeat release differentials on x86_64 and aarch64 before portability claims. Keep the million-packet probe and venue calibration separate from exporter correctness.

### 5 · Driver, external decisions and usability

- Expose `open_tape(pin)`, `simulate(spec)`, `sweep(tape,cases,end)`, `replay(cut)` and `samples(cut)`. Strict declarative specs bind source/profile, graph, artifact, actor, risk, calendar, matching, transport, seeds and scoring/drain cuts. Never expose arbitrary engine inputs, policy changes, fills or lower-level OMS calls.
- Use `SimRunner` per case. Share only immutable decoded tape with `SweepRunner`. For several tapes add all required tapes to each isolated case runner before `strict_through(drain)`. Check every receipt including lag, actual drain completion and outstanding economics. Fail cases separately. A sweep permutation must match each standalone run.
- Return Polars orders, rejections, fills, markouts, positions, equity, ledger postings and realized P&L by asset/unit plus case status, assumptions and canonical digests. Distinguish estimated fees, later revisions, MTM and realized cash. Reject aggregate equity without qualified marks and FX. Exact replay compares engine state. Matching restore also verifies simulator state.

**P · BarStrategy protocol** — Use a Rust actor proxy and a stateless Python function over one immutable snapshot. A PyO3 entry point starts the Rust run. Only the isolated worker invokes the supplied strategy. The native fast path never calls Python.

1. After a valid strict cutoff, emit a typed request and arm `SoftDeadline`. Allow one pending request per actor, skipping and counting overlapping triggers. Persist it with unique ID, owner/account, strategy/model/config pins, snapshot digest and reconstructible inputs, cutoff sequence, deadline, generation and policy epoch. A contaminated cut follows its late policy without dispatch.
2. Outside the committed step send an immutable bounded snapshot to the isolated worker. Its only allowed `DesiredDecision` subset is ordered `TargetPosition` (raw instrument, signed atoms), `Hold` or `Withdraw`. Rust supplies terms and attribution. Reject duplicate instruments, unauthorized scope, timers, floats, unknown tags and oversized replies.
3. Add request output, hook action, typed `ExternalDecisionResult` input (success/failure/timeout), phased dispatch, canonical encoding and scheduler validation. Record ordered proposals before gating and resulting intents after reconciliation. Keep engine DTOs integer-only and independent of mm-signals. No serialized executable objects.
4. Model positive, pinned simulated reply latency. Enqueue results at rank 4, timeout service at rank 7. Avoid retroactive rank 4 insertion into the rank 6 request instant. Worker crashes and malformed replies become typed failures. For silence the driver records an external timeout at the deadline. The timer is an independent backstop. Whichever closes the request first wins. Record late answers without reopening requests. A resource watchdog cannot confer simulated timeliness.
5. Consume only matching pending replies with `engine_ts < deadline`. At equality or later expire once even if the timer is late. Retire the timer on terminal outcomes, audit stale replies with zero orders, block new exposure on failure and preserve independent safety withdrawal. Recheck current authority, epoch, marks, permissions, ownership and holds.
6. Route through `OrderReconciler → HookAction::Batch → mm-engine → mm-oms → mm-accounting`. Recheck at release. Only private economics change positions. See `crates/mm-signals/src/reconcile.rs:10–44,60–95` and `crates/mm-engine/src/engine/orders/admission.rs:262–306`. Respect exclusive non-spot targets, cancel-first and terminal proof.
7. Version the journal step and affected checkpoint codecs explicitly. Keep the pinned v3 reader for old fixtures and reject incompatible schemas. Validate pending state against timers, owner and manifest on restore. Persist queued outcomes in simulation cuts or defer the cut until captured. Never serialize interpreter state.
8. Reproduce requests deterministically but suppress dispatch on exact replay. Consume recorded answers and compare outputs and digests with Python unavailable. Optional recomputation compares pre-gate proposals in a separate run and cannot overwrite evidence.

**I** Relevant seams include `crates/mm-engine/src/engine.rs:49,500–566,3558–3574`, `crates/mm-engine/src/timer.rs:26–46`, `crates/mm-sim/src/scheduler.rs:679–708,1482–1506`, `crates/mm-sim/src/scheduler/venue.rs:884–901` and `crates/mm-signals/src/checkpoint.rs:97–162`. Explicitly reject generic external injection of the new variant.

**P · Example Python workflow** — Illustrative API, pending implementation. Keep the study and all pins in a versioned config.

```python
from research import harness as h

portfolio = h.simulate(h.spec("portfolio"))
tape = h.open_tape(h.pin("quoting"))
cut = h.simulate(h.spec("sample", tape=tape)).verified_cut
study = h.fit_validate(h.samples(cut), h.spec("forward_markouts"))
artifact = h.qualify(study.fit, study.export_plan)  # raises on any failed gate
cases = h.sweep(tape, h.cases("quoting", artifact), end=study.validation_drain)
winner = h.freeze_choice(cases.require_success())
test = h.simulate(h.test_spec(winner, study.test_cut))
for result in [portfolio, test, *cases.require_success()]:
    h.replay(result.verified_cut).assert_matches(result)
```

**P · Destin's real-data walkthrough** — [[projects/mm-v05/mm-v05-planning-sequence|Planning sequence]] lines 47–58 are working-tree guidance (SHA-256 `60c63b0aed8838879086a1ade8d15ddeef25f6fc4b6b47dd3be7672d3568ce40`). Select sweep parameters on validation only and evaluate the frozen winner once on test. Keep both examples in experiments. Each should run from one pinned config and expose a replayable cut.

- Portfolio — Rank a point-in-time top 50 by volume, EMA 10/200 spread, long/short K, inverse-volatility sizing normalized to equal sides and 2× gross. Show unavailable assets, async strict markers, atom rounding, residual delta, next eligible `BarParticipation` fills and commission revisions. Show a skipped rebalance when a post-boundary private update precedes marker service, including after restore. Validate bars through `crates/mm-signals/src/bars.rs:242–281`. **Q** Pin universe windows, K, risk and margin evidence. Do not claim cross-margin fidelity from gross gates.
- Quoting — Start with two-sided midpoint maker quotes. For x = |inventory| / positive cap and base distance s, widen the filled side by s·x/(1−x), tighten the other by s·x. At x≥1 suppress increases before division and enforce passive ticks. Add signed flow, sample, label, fit, qualify, export and sweep spread/inventory under `CalibratedL2` and `MboL3Fifo` on suitable tapes.
- **Q** Preserve the Lighter maker → Hyperliquid IOC hedge test with Lighter-only skew as a distinct open capability. One pinned venue does not prove two-venue dispatch, partial hedge tracking or replay. Require actual entitled tapes and qualified matching before calling the full walkthrough complete.

## Decisive example (A + P)

A trained feature named `fast` uses event EMA α=½, seed 8, next observation 12, both ready in the same units. A strict split at 9.5 returns −1 left and +1 right. Replace α with ¼ under the same name.

The original value is ½×8 + ½×12 = 10 and the replacement is ¾×8 + ¼×12 = 9. The prediction reverses from +1 to −1. A name check sees the same symbol. Rehashing the new graph and trusting its own declaration would also pass. A6 establishes the check order. The substitution is a constructed counterexample.

**Invariant** — The old artifact must fail binding before inference. Refreezing the original definitions in reverse insertion order must succeed with identical ordered parent IDs and graph digest. A freshly trained replacement needs independent promotion.

## Ten proposed golden fixtures

**P** All expected integration outcomes remain unexecuted. **A** Numeric examples checked independently with Python integer, rational and IEEE packing probes. Times below are ms. Use fresh branches, unit ticks/lots and zero fees unless specified.

1. **F1 · Cross-language readback.** Reuse `crates/mm-format/tests/fixtures.rs:752–824,919–948`. BTC plain bytes 96+176=272, ES 96+2×168=432. ES second row at 264 retains flags 0x201A/0x80 and absent body. Compare both codecs, drop reader before consumers, release once. CRC repair with old trust pin still fails. In the CS F8 ledger continuation BTC cash is 1,000−.01×60,000=400 USDT and ES variation is (100.25−100)×50=12.50 USD.

2. **F2 · Typed values and PIT.** At cut 3 BTC lot .001. Update at 4 to .01. Resolving cut 3 still gives .001. Distinguish absent, zero, −1, u64 max, i128 2^100, Warming(2,3) and Invalid(Stale) after Arrow → Polars → Parquet. Unknown profile or mismatched root yields no certified rows.

3. **F3 · Orphan callback.** Sealed through 40. Step 41 emits two rows then exceeds the consequence budget. Sealing fails, zero new published rows. Fresh successful run through 41 yields two ordered rows for 41, retry still two. A missing row, changed prefix or latched sink error rejects certification.

4. **F4 · Own exclusion.** M(t)=100. Future 99×5 / 101×1 includes two own bid lots. U=99+2×3/4=100.5, target +50 bps. Public substitution gives +66⅔ bps. Unknown inclusion censors. Reference 203−202 and 223−222 both add one to traded EMA 100.

5. **F5 · Horizon semantics.** Anchor at 10, two prints in the packet at 12 changing size only, price change at 16. Count-one trade ends at 12 with one excess print. Size-one ends at 12, price-one at 16. Time +5 uses state at 15. Insert gap at 14 and reseed at 16. Both later labels are invalid.

6. **F6 · Embargo and score.** B=20, Hmax=5. Anchor 14 ending 19 stays, 15 ending 20 goes, unresolved count is censored. On retained y=(2,−2), ŷ=(1,−1), SSE=2, denominator=8, score .75. All-zero y gives undefined. Mutating later test prices cannot change fit bytes.

7. **F7 · NNLS and identity.** Training x=(1,2), y=(2,4) yields w=10/5=2 and score 6 at x=3. Negative NNLS weight fails. Repeat the decisive EMA mutation, swap equal-unit ports and change only the output selector. All three must fail promotion even with recomputed local checksums.

8. **F8 · Tree edges.** Split at 1. At 1−2⁻²⁶ narrowing gives 1, XGB right, LGB left. Equality also splits right/left. At 1−2⁻²⁴ both go left. Base 1 plus leaves 2⁻⁵³ then −1 yields +0 in order. Invalid unused input fails. One wrong path in 10,000 blocks promotion even with equal leaf scores.

9. **F9 · Deadline and restore.** Request at seq 90, deadline 15, halt at 91. Reply at 14 is timely but denied. Alternative at 15 before timer service expires exactly once. Later buy is stale. Restore after request, replay without worker, zero orders and identical digest. Without halt a timely valid target passes ordinary admission.

10. **F10 · Unified execution.** Arrival 11 before bar [12,20), volume 37, participation 1,000 bps, lot 2, eligible GTC buy 4. Budget floor(3.7) snapped to 2, fill 2 at completion, leaves 2. Arrival 12 gets zero. Drain 11 plus receive lag 4 needs receipts through 15 in a separate coverage branch. Compare standalone and permuted sweep cases, resume mid-run, then replay each sealed journal. Also rerun C1–8 A/B/C through the bridge with matching ordered fills, postings and engine digests.

## Questions for Gemini Neon

1. Can any cheaper publication method distinguish a missed callback from a legitimate zero-row step after a crash without adding a second commit protocol?
2. How should an exporter prove safe reuse when only the disjoint projection manifest changes and the full parent IDs differ? Which smaller binding could preserve the same guarantee?
3. Can a native margin tolerance be justified for both library versions without masking a one-tick change? Which oracle independently witnesses paths when library APIs expose only leaf IDs?
4. What is the smallest enforceable macOS worker boundary and pending-reply restore protocol? Can an unchanged v3 reader reject new decisions while preserving old bytes?
5. Which cross-margin and two-venue evidence must precede the founder's walkthrough, given the present single-venue matching profile?

**Handoff** — Independent investigation complete. Gemini Neon to cross-examine these proposals and counterexamples in Round 2 after both independent investigations finish. No shared revision or acceptance implied.
