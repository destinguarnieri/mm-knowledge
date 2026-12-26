# Component 9 · Research framework, model fitting and deployment parity — Astra 6.3, round 2

Status: draft

**Independent cross-examination** · 2026-12-26 · Equal peer with Gemini Neon · Complete, blind to concurrent work.

**Reviewed inputs** — [Neon R1](neon-round-1.md) in full, including N-F1–7, N-D1–5, F1–10 and Q1–6, and [Astra R1](astra-round-1.md) in full. No shared revision or acceptance implied.

**Evidence** — I inspected clean `mm_v05@45b8984baf80f9024effec905ea6b5f8ef2094ba`. Rust paths below abbreviate `crates/mm-<name>/src/` to `<name>/`. Wiki contracts are at `6dc674c` except the working planning note identified below.
I checked arithmetic independently with Python `Fraction` and IEEE `struct` packing. External sources are tagged examples, with no wheel version selected. All proposed integration outcomes remain unexecuted. No linkage, sandbox, native predictor or performance result is claimed.

**Scope** — [[projects/mm-v05/mm-v05-architecture|Architecture §§4.3–4.4, 7]] sets the research boundary. The findings below are my proposals unless identified as source behavior or accepted contracts.

## Answers and changes to my position

| Neon question | Disposition for synthesis |
| --- | --- |
| Q1 · N-F1/D1 | **Agree** on exclusion and two locks. **Dispute** inevitable linkage failure from membership alone. |
| Q2 · N-F3/D4 | **Changed** from direct parent equality to one digest of the resolved parent and port. Keep the explicit tuple in the outer manifest. |
| Q3 · N-F4/D5 | **Amend** my general version bump to one external-enabled v4 profile fixed at bootstrap. Keep ordinary C1–8 v3 bytes. |
| Q4 · N-F6/D4 | **Agree** on exact leaves and MM bits. **Dispute** a generic relative tolerance. Require a source-specific native bound and unchanged actions. |
| Q5 · N-F2/D2 | **Agree** on the synchronous sink. **Dispute** certifying buffered run rows by trimming. Generate durable rows in Rust on verified replay. |
| Q6 · N-F5/D2 | **Retain** signed fixed-width bytes. **Adopt** checked decimal views for analysis. Neither proposed numeric type spans i128. |

## Findings by question

### Q1 · Build and containment

- **Inspected.** `Cargo.toml:1–19,39–55,68–71`, `clippy.toml:4–16`, `deny.toml:3–35` cover nine members, deterministic lints, overflow checks, five allowed licenses, default features and an OpenSSL ban.
- A member with all binding dependencies optional and its extension target disabled by default can keep a shared lock and ordinary tests Python-free. Enabling all features defeats that separation. [PyO3 0.27.2 guide, lines 172–180](https://github.com/PyO3/pyo3/blob/v0.27.2/guide/src/building-and-distribution.md#L172-L180) ties Unix test linkage to extension mode. No local failure was reproduced.
- **Choose** root `[workspace] exclude = ["crates/mm-py"]`, standalone locked cdylib, release overflow checks, maturin wheel and pinned uv workspace. Compare shared versions/features across locks. Revisit membership only if drift cannot be controlled.
- Gate root fmt/check/dev+dst tests/clippy/deny without Python. Check the full wheel dependency graph against explicit root policy separately. Test Rust logic outside extension mode and import the installed wheel in a fresh environment without experiments.
- Enforce `experiments → harness → mm_py → Rust` with import checks and no reverse, venue, async network, TLS or signing dependency. Keep application code out of the core. A Python alias or dynamic import defeats a spelling check.
- **Containment** requires a separate, bounded, stateless callback worker with snapshot and response pipes only. Deny credentials, network, subprocesses and tape/journal access. Refuse callbacks where OS enforcement is unproved. Exact replay and native sweeps need no worker.

### Q2 · Which identity does the model consume?

- **Inspected.** `signals/graph/mod.rs:45–55,115–130` distinguishes named handles from resolved IDs. `signals/graph/freeze.rs:210–225` compares names. Lines 286–302 validate ports, 399–406 resolve ordered parents and 425–463 hash sorted IDs and subscriptions.
- This is a weak binding check. The **graph already changes** when α changes. The stale export passes its local name test if the caller also trusts the replacement graph. No digest collision is needed.
- **Correction to Astra R1 §4.** The projection reads the selected channel, then subtracts the port anchor (`signals/graph/run.rs:73–96`, `signals/numeric.rs:98–106`).
- One parent suffices. External top in atoms 100×3 / 102×1 gives value 101.5 and offset +0.5. Both outputs have price unit. With anchor 100, changing Value to Offset changes input +1.5 to −99.5. Changing only Value's anchor to 101 gives +0.5. Parent equality accepts both substitutions.
- **Choose** `Feature.lineage = SHA256("mm:signals:feature:v1\0" || parent_id[32] || output:u8 || unit:u8 || anchor:i128)` using Rust canonical encoding and frozen enum tags. Verify each ordered port immediately before `next.content`. Keep early shape checks, fail with `InvalidModel` and reject legacy promotion.
- `signals/inference.rs:79–109,161–179` already hashes lineage, scale and shift bits and charges 48 bytes per feature. A digest preserves that accounting. Explicit fields inside Feature would require new encoding and capacity checks. Version the export and expose the tuple, phase, domain and transform bits for human audit.
- **Order** — freeze feature graph → resolve ports → hash model → freeze deployment graph → approve outer manifest independently. `freeze.rs:113–124` includes the model digest in the child. Including the final graph in the model makes each depend on the other.
- Bind both graph hashes, ordered tuples, model hash, input/split/label manifests, source fit bytes, seeds, selected range, trainer/exporter locks, numeric profile, target and parity report. Rebuild and compare all pins. A self-supplied expected hash cannot authorize a load.
- **Second cycle to avoid.** `signals/adapter.rs:62–88`, `freeze.rs:35–55` and `engine/engine/manifest.rs:13–38,93–102` feed the simulation bootstrap digest into disjoint parent identity. Keep the deployment manifest outside that upstream pin too. Changed parent IDs require requalification, even for a projection-only change.

### Q3 · External decisions, deadlines and restore

- **Contract.** [[projects/mm-v05/event-engine/mm-v05-event-engine|EE 0.3]] lines 139–141, 283–286, 579–606 and F24 require sequenced outcomes, current admission and replay without dispatch. [[projects/mm-v05/signals/mm-v05-signals|Signals 0.2]] lines 61–66, 83–102 preserve ordinary v3 and the actor/reconciler boundary.
- **Inspected.** `engine/io.rs:241–302,634–791`, `engine/engine.rs:500–566`, `engine/engine/phases.rs:12–26` and `signals/host.rs:23–39` lack the typed path. Add request action/output, outcome input, phased dispatch and canonical audit of ordered proposals before gating.
- **Version by run.** `engine/engine.rs:48–49,1148–1172,2807–2812,3483–3494,3558–3576` pins v3 and chains encoded bytes. Changing just the version on ordinary step 1 changes its prefix. Switching only when a request appears leaves two profiles indistinguishable at a quiet checkpoint.
- Keep ordinary engine/step v3 and simulator scripted v2 / matching v3. Use engine checkpoint, journal step and matching simulator checkpoint v4 for external runs from genesis, even with zero pending requests. Limit v4 simulation to matching initially. Leave MMJ1 framing and market payloads unchanged.
- Pin one codec in the trusted run descriptor. Check both engine prefix generation and recorder encoding. Reject profile mismatch, mixed continuations, unknown tags and downgrade. No migration or optional v3 trailer. `sim/scheduler/checkpoint.rs:16,49–75,202–226,261–279` already validates mode and schema.
- **Dispute embedding Target.** Signals §1.1 keeps engine and simulator float-free. `signals/reconcile.rs:16–44` puts a FiniteF64 offset inside Terms. Sending that Rust Target type into the engine would also reverse the crate dependency. Use an integer-only engine DTO.
- **Ownership.** Engine owns one pending request per actor, ID/generation, owner/account, cutoff sequence, snapshot hash, strategy/model/config pins, policy epoch, deadline and timer. Count overlapping triggers. Host owns cutoff contamination and reconciliation. Validate their references on restore.
- **Dispute NoopHook replay.** Empty host + recorded answer cannot regenerate the earlier request or subsequent reconciliation. Restore checks hook ID/version and replay compares ordered outputs at each step (`engine/engine.rs:1166–1172,3754–3788`). Use the same Rust proxy and host with dispatch disabled.
- After a clean strict marker and committed simulator step, dispatch the immutable snapshot. Admit only bounded ordered raw-instrument signed atom targets, Hold or Withdraw. Rust determines scope, price anchor, offset and purpose. Reject duplicate or unauthorized instruments, arbitrary orders, timers, manual flatten and floats.
- **Strict cut.** At boundary 8 a private update observed at 9 before service at 10 contaminates the cut. Under Skip, dispatch nothing even after restore. Never reconstruct the earlier portfolio by dropping a row from the later snapshot.
- **Timing.** Request at 10 ns, rank 6. A same-instant rank 4 response would precede its cause. Require positive pinned latency. Schedule sequencer-only rank 4 outcomes, with a rank 7 SoftDeadline backstop. Block generic injection (`sim/scheduler.rs:679–708,1482–1506`, `sim/scheduler/venue.rs:884–901`, `engine/timer.rs:26–46`).
- Match owner, request, generation and snapshot against pending state. At 14 with deadline 15, recheck current policy even after an epoch change. At 15 a result first expires once. A timer first also expires once. Retire the timer, retain stale answers for audit and issue zero orders from them.
- Record failure on exception or malformed worker output, timeout on silence. Block increases and preserve independent safety withdrawal. Hold and Withdraw differ on resting work. A wall-clock watchdog cannot make a simulated answer timely.
- Persist queued outcomes and ordering in the simulation cut or defer that cut while an answer is uncaptured. Never redispatch on restore of a captured answer. Record and compare any separate recomputation before Rust gating.
- Route accepted targets through `OrderReconciler → Batch → engine → OMS → accounting`. Enforce exclusive non-spot ownership, cancel-first and terminal proof, current marks, halt, delivery limits and risk at admission and release. Only private economics move positions (`signals/reconcile.rs:403–477`, `KNOWN_LIMITS.md:125–127`).

### Q4 · Fit and parity

- **Settled.** Signals §2.2 and §5 require ordered binary64 accumulation and 10k qualification per tree profile. `signals/inference.rs:180–205,284–333` checks flags, applies separate scale then shift, narrows every XGB feature, compares f32 `<` or f64 `≤` and returns only a score.
- **NNLS.** Use online-reproducible baseline-relative inputs, positive train-only standard deviations, no sample-mean centering, zero intercept and finite nonnegative unscaled weights. Reject constant columns. Assert zero intercept at promotion because the loader checks only the NNLS weight signs.
- **Dispute F7 sparsity.** With duplicate columns (1,2) and y=(2,4), (2,0), (1,1) and (0,2) all have zero residual. Pin the solver and emitted bytes. Test predictions and constraints. No unique zero coefficient follows.
- Accept scalar additive Identity trees with one tree per round. Record exact base, feature mapping, thresholds, leaf and weight bits, order and selected slice. Prefer XGB raw UBJSON. Verify any LightGBM dump against the source predictor. Reject DART, missing routing, categorical, transformed links and unproved conversions. Qualify quantile outputs separately.
- **Change** my “inclusive iteration” shorthand to a normalized half-open range. [XGBoost 3.0.2 callback, lines 500–504](https://github.com/dmlc/xgboost/blob/v3.0.2/python-package/xgboost/callback.py#L500-L504) slices through index + 1. [LightGBM 4.6.0 training, line 343](https://github.com/microsoft/LightGBM/blob/v4.6.0/python-package/lightgbm/engine.py#L343) already adds one and [dump, line 4659](https://github.com/microsoft/LightGBM/blob/v4.6.0/python-package/lightgbm/basic.py#L4659) uses that count.
- If round one wins and the next tree adds 7, XGB index 0 and LGB count 1 both select [0,1). Adding one again exports +7 in LGB. Record the full count explicitly without early stopping. Use the identical slice for native leaves, raw scores and export.
- **Gate** ≥10,000 distinct ready vectors per candidate/profile/target. Adopt Neon's 9,500 validation + 500 adversarial as a starting mix, never consume final test. Add probes beyond 10k for uncovered reachable routes. Keep rejected inputs separate. No duplicate padding.
- Map source leaf IDs to exported indices bijectively per tree. Require 100% native leaf agreement and compare every branch against an independent Python source traversal using a trace from the actual Rust evaluator. Equal scores can conceal wrong routes. Reject unexplained or unproved paths.
- Require 0 ULP **and** identical canonical bits and status against the Python MM oracle, including ordered products, +0 and all-feature validity. Reject missing-as-zero profiles, even for finite input ([LightGBM 4.6.0 numerical routing, lines 337–350](https://github.com/microsoft/LightGBM/blob/v4.6.0/include/LightGBM/tree.h#L337-L350)).
- **Arithmetic correction.** Neon's 0.99999999 is `0x3feffffffaa19c47`. The stated bits decode to 0.9999999987792969. Both narrow to 1.0f32. At threshold 1 the right leaf is 2²⁴. Adding 1 then −2²⁴ yields MM 1 and sequential f32 0 by ties-to-even. Naive f64 routing gives −1+1−2²⁴ = −2²⁴.
- [XGBoost 3.0.2 scalar CPU path, lines 99–135](https://github.com/dmlc/xgboost/blob/v3.0.2/src/predictor/cpu_predictor.cc#L99-L135) adds into float output. This supports the example under that path, without establishing every backend's reduction order.
- **Dispute blanket tolerance.** Neither 1e−5 for XGB nor 1e−12 for LGB follows from the split rule. Relative error at native zero is undefined. Conversely 0.999999 and 1 differ by only 10⁻⁶ yet floor to different lots. Default to exact native raw margin. Permit only a prevalidated profile bound with identical downstream discrete decisions.
- For two sequential sums of the same exactly represented terms, a candidate absolute bound is `(γₙ(2⁻²⁴)+γₙ(2⁻⁵³)) × Σ|term|`, `γₙ(u)=nu/(1−nu)`, n additions, nu<1, normal finite arithmetic. Include base. Different products, rounding or parallel reductions require separate proof. Record worst vector and block any decision flip.

**Promotion invariant** — Run native leaf and raw margin predictions on dense transformed inputs with the same order and slice. Capture first mismatch, mapped path, precision and pins. The cancellation case is a diagnostic control. A bound permitting a one-lot change must still fail promotion.

### Q5 · The publication boundary

**Agree on the hazard, dispute N-D2's remedy.** Keep the read-only synchronous `SamplerSink` unchanged. Let the Rust side of `mm-py` own publication. A second callback after append still leaves sample persistence separate from journal sealing.

1. `signals/host.rs:74–84,846–855` emits only nonempty slices, with no delivery acknowledgement. `engine/engine.rs:1554–1557` finishes the hook before `sim/scheduler.rs:1113–1158` checks consequences, optionally appends and advances cursors.
2. **Counterexample to Neon F3.** Step 5 emits two rows then exceeds a queue cap. `step_once_bounded` faults the runner and `seal_mmj1` refuses it (`scheduler.rs:642–653,842–856`). No new cut exists. An independently sealed step 4 remains usable. Never certify the failed run by truncation.
3. **Counterexample to trimming.** Suppose a sealed run has two eligible nodes at step 3. Lose one buffered row. Every remaining sequence is in range and unique. Conversely a successful refresh at 4 produces zero rows by design (`signals/host/projection.rs:17–30,250–285`). Sequence tests alone miss the first and can reject the second.
4. **Choose replay.** Require recording from genesis or a trusted continuation, successful drain and seal. Rebuild the same pinned Rust host with a fresh private sink. Verify physical segments, receipts, continuity and bootstrap. Call `replay_mmj1(..., Some(expected_final_state_digest))`.
5. `format/mmj1.rs:620–638` names `final_logical_prefix_sha256`. Get `last_engine_seq` from verified replay, including empty continuations. `engine/engine.rs:3754–3828` compares outputs, chain and optional final digest. A correct engine digest alone says nothing about delivery to the sink.
6. Derive eligible keys from active domain, phase, seed and node catalog independently of received rows. Keep one directory entry per replay step, including zero. Check ordered slice ordinals, unique expected keys, row hashes and readback. Latch overflow or write failure and discard the entire stage.
7. Join sequence, group, engine time and nullable receipt from verified steps. Exchange clocks belong to source rows. Preserve their ordinals and presence. Two prints in one packet can have different exchange times.
8. Pin inputs, cut, prefixes, final state, case, graph, sampler, RefData, schema, ordered counts and hashes. Sync files under `/data/mm/{colo}/derived/`, publish manifest last without overwrite and sync directory. Retry identical content idempotently. Conflicting content fails.

Only reconsider run-time capture if measured replay cost warrants it and crash tests prove equivalent completeness. Keep diagnostic run samples out of the training path.

### Q6 · Arrow, integrity and economic types

**Agree** on `pyo3-arrow` and `__arrow_c_stream__` per [[projects/mm-v05/capture-and-storage/mm-v05-capture-and-storage|CS 0.3 §9 and F8]]. Use one typed stream per family plus a global row offset and ordered group directory. Keep flags, boundary-only MBO, nested MBP levels, controls, u64 IDs, i64 clocks/archive atoms, scales and validity masks.

- **Amend trust.** An arbitrary path beside a matching hash supplies no authority. Resolve entitled, independently pinned manifests and bounds first. Require certified matching profile and resolved cross-cut dependencies for the public certified reader.
- `format/mmb1.rs:92–118,740–754,1080–1110,1218–1255` separates physical verification from full decoding and certification. Use `open_verified` then `verified_blocks_with_profile` before exposure. An uncertified segment may go through separate full ingestion. No silent fallback in the reader.
- Initially filter after verification. Mark partial analytics ineligible for replay. Defer optimized skips until profile-aware integrity and whole-group reconstruction are proved. Test reader drop, buffer ownership and exactly-once capsule release in both consumers.
- [[projects/mm-v05/instrument-identity/mm-v05-instrument-identity|II §4.2]] requires source snapshot, exporter and per-file hashes for mirrors. Preserve consumed cut, effective time, update roots, withdrawals and unresolved states. A later lot revision must never change an earlier row.
- **Range proof.** [[projects/mm-v05/margin_and_accounting/mm-v05-margin-and-accounting|Accounting 0.4 lines 80–82,165]] uses i128. [Arrow 19.0.1 Decimal128, line 1127](https://github.com/apache/arrow/blob/apache-arrow-19.0.1/cpp/src/arrow/type.h#L1127) permits 38 digits. The valid i128 value 10³⁸ needs 39. Even 2¹⁰⁰ fits decimal and exceeds i64.
- **Choose** canonical Arrow fixed-size binary[16], little-endian signed two's complement, plus unit/scale. Add checked `Decimal128(38,0)` and optional checked Int64 projections. Reject overflow at conversion **and** aggregation. Two valid i64 inputs `MAX,1` overflow an i64 sum. Keep authoritative totals in checked Rust.
- `signals/numeric.rs:16–40,93–106` distinguishes Atoms, Anchored(price, offset) and Scalar. Encode primary and secondary independently with status, reason or warm counts and one tagged ready payload. Preserve canonical float bits. Ready atoms can coexist with invalid secondary. One shared validity bit loses evidence.
- `engine/io.rs:681–695` reports posting group counts. Read actual ordered deltas via `accounting/ledger.rs:2051–2055` on replay. Preserve revision, account, attribution, unit and posting ordinal. Verify per-unit balance before reporting P&L. Keep estimated fees, revisions, realized and marked values distinct.

**Qualification** — CS §9 requires the same entitled projections across MMB1, DBN plus necessary sidecars, Avro and Parquet. Pin hardware, codec, cache and workload. Measure I/O, inflate, verification, column assembly, handoff and Polars separately. Keep DBN adapter parity and zero-copy claims open.

## N-D3 · Offline labels, basis and evaluation

**Agree** on offline-only `LabelId<T>`, the clean harness and AST checks. Enforce the closed online grammar recursively and rebuild fit columns from pinned online ports. Architecture §7's midpoint ban concerns substituting the **future** target. The current public midpoint is the required baseline.

- Use eligible client observations on one declared clock and phase. Reuse Rust accepted prints, book transitions, validity and own-visibility evidence (`engine/engine/phases.rs:51–97`, `signals/adapter.rs:9–48`). Raw MMB1 alone cannot identify private display or a later invalidation.
- [[projects/mm-v05/order-book/mm-v05-order-book|Book F9]] and [[projects/mm-v05/oms/mm-v05-oms|OMS F8]] require confirmed inclusion at visited levels. Use Signals §1.1 sub-atom projection (`signals/numeric.rs:133–159`). Compute future external microprice minus current public midpoint before rounding. Report bps only for positive midpoint. Keep signed, fee-aware fill markouts separate.
- **Clarify Neon F4.** For M₀=100, **public** 100×6 / 100.10×4 includes four certified own bid lots. Remaining sizes 2 and 4 give U=100+0.10×2/6 and +10/3 bps. Public U gives +6 bps, future midpoint +5. If 6 is already external, +6 is correct and subtracting again is wrong.
- **Time** uses the eligible state as of t+h after all complete groups through that instant. Require coverage and freshness at the deadline. Never borrow the next quote.
- **Trades** count later accepted prints once. Resolve at packet end with overshoot. **BBO changes** count committed public top transitions once per packet for price, quantity or either.
- **Adopt BarLookahead** beyond my R1 three horizons. Count subsequent eligible completed bars of one pinned series, once per close ordinal. Exclude partials, duplicates, revisions and tape-end flushes. A bars-only client lacks the book target. Require a paired, qualified observation or censor.
- Record anchor, end sequence/time, actual availability, status and reason. Cap all event horizons. Censor gaps, resets, stale or unknown evidence, changes of binding, session breaks by default and unproved tails. A reseed cannot repair a crossed gap.
- **Dispute equality at split.** At B=60 s the first validation quote can determine a training target ending exactly at 60. Neon’s `≤` admits it. Require both endpoint and availability strictly below B. Group equal times across assets.
- Freeze Hmax over all candidate fixed horizons and count/bar caps. Purge earlier anchors with t+Hmax ≥ B and any actual overlap. Fail a requested embargo shorter than Hmax or a surviving violation. Apply at train/validation and validation/test. Score only with proven final drain.
- **Amend Neon F5.** Separate the fixed-only study from the combined study. For a 10 s study, 49 survives and 50 fails. A 46→60.5 count label needs a cap ≥14.5 s or is censored. In a combined 15 s study even 45 is embargoed.
- Use train-only transforms, validation selection and one frozen test. Report forward `R²_no_change = 1 − Σ(y−ŷ)²/Σy²` on the same eligible rows as the zero and simple baselines.
- `ref_px − ref_ema` cancels an additive constant if both share it. It cannot guarantee predictive lift. `signals/graph/freeze.rs:286–297` rejects cross-domain ports. Keep cross-venue transforms offline until a matching online host projection is qualified.
- Report missingness, bias, daily sign stability, tail diagnostics, nonoverlapping count and incremental lift on matched rows. Predeclare any 5% exclusion policy. A nonoverlap count alone cannot prove independence. Undefined denominators stay undefined.

## N-F7 / N-D5 · Sweeps and usability

**Agree** on strict declarative specs, releasing the GIL for Rust-only execution and deterministic case-key ordering. `sim/scheduler/sweep.rs:58–81,90–120,339–399` shares one decoded tape, rejects duplicate keys and checks each case through end. It does not itself seal, replay or certify economics.

- Assemble all required tapes per isolated runner before checking coverage through drain including lag. Isolate host, orders, inventory, faults and journals. Keep case errors distinct. No sharing print-derived features where fills can affect them (`KNOWN_LIMITS.md:131`).
- Return case status, clock, coverage, hashes and typed orders, rejects, fills, observations, samples, markouts, positions, postings and P&L. Withhold aggregate equity without qualified marks and FX. Enforce [[projects/mm-v05/exchange-simulation/mm-v05-exchange-simulation|ES 0.2 lines 87,96,123]] prefix equality excluding terminal actions.
- Keep two runnable examples under experiments. [[projects/mm-v05/components-1-8-checkpoint-report|C1–8 report]] A/B/C is a synthetic regression baseline. [[projects/mm-v05/mm-v05-planning-sequence|Working plan lines 47–60]] now enumerates **three** real-data studies (SHA-256 `c5e6ef99c75a6e2d88786961237393a3687a0a5690fe8d61865178ade4c5b3b1`).
- **1** Point-in-time top 50 by volume, EMA 10/200 spread, long/short K, inverse volatility, neutral sides, 2× gross. Show unavailable names and rounding residuals. Use the async equity/future example to test the order path. Additive gross gates cannot qualify cross-margin (`KNOWN_LIMITS.md:91`).
- **2** Sample → label → embargo → fit → promote → Rust QuoteLadder sweep under calibrated L2 and FIFO L3 on appropriate tapes. Require held-out calibration and entitlement before fidelity claims.
- **3** Keep Lighter maker → Hyperliquid IOC hedge separate. With Lighter-only inventory fraction x and spread s, widen the filled side by sx/(1−x), tighten the opposite by sx and suppress increases at x≥1 before division. Track partial hedge residuals. One simulation venue pin cannot prove two-venue fills, recovery or replay. Leave this capability open.

## Merged F1–F10 for synthesis

Use Neon's numbering. These are proposed acceptance cases. Each must exercise a success and a refusal where applicable.

1. **F1 · Build and isolation** — Python-free root gates, locked wheel import, dependency and AST checks. Exercise worker access denial, oversized messages and absent sandbox. Reject future midpoint substitution while accepting the current baseline.

2. **F2 · Verified streams** — Reuse exact CS F8 / II F16 files in both codecs (`crates/mm-format/tests/fixtures.rs:752–948`). BTC 272 bytes, ES 432, second MBO row at 264 with 0x201A/0x80 and absent body. Add separate nested MBP, negative price, high ID, scale and zero/null cases. Test tampering, uncertified input, drops and release.

3. **F3 · Publication, mirrors and atoms** — Seal through 4 independently. Fault at 5 yields no new seal. Fresh success emits two ordered rows at 5, retry still two. Reject missing/duplicate rows, wrong prefix, write fault and wrong mirror hash. Accept a genuine empty step. Round-trip i128 extrema, anchored offsets and mixed validity through Polars/Parquet. Earlier .001 lot survives a later .01 revision.

4. **F4 · Markouts** — Assert +10/3, +6 and +5 bps in the three distinct public-top calculations above. Unknown inclusion censors. Shift reference 203−202 to 223−222, both +1. Reject nested labels in online specs. Mutating future data leaves prior features identical.

5. **F5 · Horizons, embargo and score** — Anchor 10 ms, two prints and size change at 12, price change at 16. Trade-one ends 12 with overshoot one, quantity-one 12, price-one 16 and time+5 at 15. Gap at 14 invalidates the latter two. Check bar revisions, split equality and count caps. For y=(1,2,−1), prediction y+10 gives correlation 1 and R²=1−300/6=−49. Perfect prediction gives 1, zero denominator undefined.

6. **F6 · Binding** — EMA seed 8 then 12 at α=½ gives 10, α=¼ gives 9. Threshold 9.5 reverses the decision. Reject stale model, swapped equal-unit ports, selector, anchor or projection mutation. Reorder insertions without changing hashes. A changed subscription alone must fail the final graph pin.

7. **F7 · NNLS** — x=(1,2), y=(2,4) gives w=10/5=2 and output 6 at 3. Check duplicate-column alternatives, negative weights, nonzero intercept, zero variance and ordered oracle bits on the ready corpus.

8. **F8 · Trees** — Both 10k gates, iteration count trap, XGB rounding and cancellation above. At 1−2⁻²⁴ both go left, at 1 XGB goes right and LGB left. Canonicalize input −0, reject noncanonical artifact bits, invalid unused features, f32 overflow and unsupported flags. One wrong path, one MM bit or one changed lot fails.

9. **F9 · External actor** — Replay EE F24 after restore without Python. Cover ordinary admission, halt before answer, contaminated cutoff, exception, silence, equality in both orders and stale duplicate. Assert one closure and timer retirement. Reject forged outcome, lost queued answer and schema mismatch. Preserve independent ordinary v3 goldens.

10. **F10 · Unified run** — Rerun A/B/C through the bridge (`crates/mm-signals/tests/checkpoint_components_1_to_8.rs:1325,1491,1587,1806`). Compare standalone, [A,B], [C,B,A], failed sibling, prefix, restore and replay. Verify ordered outputs, samples, digests and posting conservation per unit. BTC cash 1,000−.01×60,000=400 USDT, ES variation .25×50=12.50 USD in the F2 continuation.
    - Bar [12,20), eligible GTC buy 4 arriving 11, volume 37, participation 1,000 bps and lot 2 yields floor(3.7)=3 snapped to 2, leaves 2. Arrival 12 gets zero. In a separate branch drain 11 plus lag 4 requires receipts through 15.

## Synthesis guidance

**Smallest delivery sequence** — First certify sealed native runs through Arrow and replay. Then qualify the feature binding and fit gates. Add the external actor profile last so its codec changes cannot obscure reader or model failures.

**Apparent agreements to keep separate**

- Engine success, simulator append, verified seal and complete dataset are four distinct checks.
- A named node, resolved parent, selected feature port and deployed graph bind different facts.
- A Python-free replay still runs the original Rust host. A timely proposal can still fail admission.
- Equal leaves, equal MM bits, bounded native error and identical trading decisions are separate assertions.
- A coverage check, a synthetic integration pass and a real-data capability demonstration establish different claims.

**Open evidence** — Qualify wheel and worker isolation on each supported OS, exact exporter versions and bounds, cross-architecture release bits, representative readback and replay costs, cross-margin and dual-venue execution. Keep these gates separate from design acceptance.

**Handoff** — Astra 6.3 Round 2 complete. Once both independent responses are complete, the assigned synthesizer should draft one Component 9 specification, preserving unresolved alternatives and the ten merged fixtures. No implementation or sign-off in this turn.
