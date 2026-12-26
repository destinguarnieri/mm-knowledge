# Component 9: Research Framework, Model Fitting and Deployment Parity (`mm_py` + `python/research/harness`)

Status: confirmed

## Review state

| Field | Current value |
| --- | --- |
| Revision | `0.2` |
| Phase | Confirmed (Revision `0.2`); Phase 0 implementation in progress |
| Equal peers | Astra 6.3 and Gemini Neon |
| Last completed action | Founder (Destin) confirmed Revision `0.2` (`D-01 A`, `D-02 A`) and authorized Phase 0 implementation |
| Open decisions | None for C9 design (`D-01 A` and `D-02 A` confirmed). Post-C9 usability and multi-venue gates remain separate (§5). |
| Next participant | **Astra 6.3 (`high`)** |
| Next action | Implement Component 9 Phase 0 Wave 1 (Rust seams + standalone `crates/mm-py`) and Wave 2 (`python/research/harness`, examples, F1–F10). |

---

## 1. Objectives, boundaries and dependencies

This specification defines `crates/mm-py` (PyO3/Arrow native extension) and `python/research/{harness,experiments}` (verified readers, durable `SamplerDataset` publication, offline label-only markouts and leak-free evaluation, NNLS/GBDT model fitting and 10,000-vector exporter parity promotion, Python sweep/replay driver, and contained EE §9.3 `BarStrategy` worker) against `mm_v05@45b8984` and the following dependencies. [[projects/mm-v05/mm-v05-architecture|Architecture]] §§2, 4.1–4.4, 7, 9, [[projects/mm-v05/capture-and-storage/mm-v05-capture-and-storage|CS 0.3]] §9, [[projects/mm-v05/event-engine/mm-v05-event-engine|EE 0.3]] §§8–9.3, 10, [[projects/mm-v05/instrument-identity/mm-v05-instrument-identity|II 0.3]] §4.2, [[projects/mm-v05/margin_and_accounting/mm-v05-margin-and-accounting|AC 0.4]], [[projects/mm-v05/order-book/mm-v05-order-book|OB 0.2]], [[projects/mm-v05/oms/mm-v05-oms|OMS 0.2]], [[projects/mm-v05/exchange-simulation/mm-v05-exchange-simulation|ES 0.2]], [[projects/mm-v05/signals/mm-v05-signals|Signals 0.2]], and [[projects/mm-v05/components-1-8-checkpoint-report|C1–8 Checkpoint]].

**Fail-Closed > Clever.** Python discovers features, fits models and prototypes bar strategies. It has no exchange credentials, sockets, signing, OMS or ledger authority. Rust alone executes the native path and exact `MMJ1` replay. Promotion requires independently approved lineage and automated Python↔Rust parity on at least 10,000 vectors.

### 1.1 Workspace isolation, build boundary and containment (`S-01` · `F1`)
- **Excluded standalone PyO3 workspace.** Keep the nine root members Python-free. Exclude `crates/mm-py` via root `[workspace]`, with a standalone `cdylib`, own lock, release overflow checks, `pyo3`, `pyo3-arrow`, `arrow` and path dependencies into Rust. Root fmt/check, dev and dst tests, `cargo clippy --all-targets -- -D warnings` and cargo-deny must pass without Python.
- **CI.** Pin maturin and Python support (≥3.11) in `python/pyproject.toml`. Lock PyArrow, Polars, SciPy and trainers in `python/uv.lock`. Check shared crate versions and resolved core features across builds, audit the complete wheel feature graph against root `deny.toml`, test bridge logic outside extension mode, then build locked and import in a fresh environment outside the tree without `experiments/`.
- **Dependency direction.** `experiments → harness → mm_py → Rust`. Check imports and ASTs for reverse dependencies, pickle, dynamic code, sockets, credentials and prohibited label substitutions (§2.2). Exclude networking, TLS, venue adapters and signing from the bridge. Enforce the actual worker boundary in §2.4.

---

## 2. Technical contract

### 2.1 Verified Arrow v1 readers & single-pass sealed-`MMJ1` dataset publication (`S-02` · `F2`, `F3`)
- **Input trust.** Resolve opaque IDs against independently authenticated, entitlement-checked manifests and enforce bounds before allocation. A hash supplied with arbitrary experiment bytes grants no authority.
  - `MMB1` requires `Mmb1Reader::open_verified` and `verified_blocks_with_profile` against a `TrustedSegmentManifest` with full decode certification for the requested profile and resolved cross-cut dependencies. Filter only after verification. Partial analytics cannot feed replay.
  - `MMJ1` requires `Mmj1Reader::open_verified`, receipt-checked blocks, `decode_journal_step`, contiguous genesis or trusted checkpoint continuation, and `replay_mmj1(..., Some(expected_final_state_digest))` for certified execution/sample tables.
  - `RefData` mirrors (II §4.2) require `mirror_manifest.json` with source snapshot hash, exporter version and per-file hashes. Verify the sequenced update roots. Resolve through Rust at `(consumed_cut, effective_ts)`, preserving missing, unusable and withdrawn states.
- **Arrow v1.** Export per-family `RecordBatch` streams via `pyo3-arrow` and `__arrow_c_stream__`. Verify buffer ownership and lifetime independently in PyArrow and Polars before claiming zero-copy.
  - Preserve `u64` global row offsets and an ordered group directory (start/count into a row-reference list) with segment/block identity and ordered row references, including noncontiguous groups. Keep `u64` IDs, `u16` schema/version, `u32` source ordinals and both flag words, `i64` ns clocks, `i32` delta, provenance, body and clock masks. Map absence to validity bits while retaining genuine zeros.
  - Preserve `i64` prices/archive quantities, `i8` scales, nested `List<Struct>` MBP, `Mbo(action=None)` with `F_LAST` and null economic fields, `MarketStatus` and `Discontinuity`.
  - Join verified steps by run/case and `engine_seq` to group, engine time and nullable consumer receipt. Keep exchange times on individual source rows. Sample keys include phase, domain, slice ordinal (`u32`) and `SignalId` (32 bytes). Pin graph, output selectors and units.
  - *Canonical `i128`.* Store Money, Qty and signal Atoms as signed two’s complement little-endian `FixedSizeBinary(16)` plus unit/scale. Fail closed on conversion and aggregation overflow in `to_decimal128_checked` and `to_i64_checked` views. Keep authoritative totals in checked Rust.
  - *Dual-channel `SignalValue`.* Encode `value` and `secondary` independently with frozen `status: u8` (0 Ready, 1 Warming, 2 Invalid), nullable `invalid_reason: u8` and `warm_have/warm_need: u32`. Ready selects exactly one of Atoms, `Anchored(price i64, offset_bits u64)` or `Scalar(bits u64)`. Reject inconsistent tags, noncanonical bits or NaN sentinels.
  - *Economics.* Read `engine.ledger().committed_groups()[prev..]` after each replayed step, starting at the restored ledger length. `LedgerCommitted` supplies counts only. Preserve event, revision, account, attribution, unit, scale and posting order. Require per-unit conservation. Separate estimates, corrections, realized and marked values.
- **Certified `SamplerDataset` publication** (`KNOWN_LIMITS.md:132`). Keep the synchronous `SamplerSink` read-only. Live buffers are diagnostic (`certified=false`). Require successful drain and seal. Rebuild the pinned Rust host with an empty private sink.
  - Add a narrow read-only Rust `LabelObserver` to the replay path. Stage accepted prints, committed top changes, own visibility, validity transitions and bar closes from client facts. Collect step metadata and ledger deltas after each verified step in the same `replay_mmj1(..., Some(expected_final_state_digest))` execution. Never invoke Python.
  - Record counts for every replayed step including zero. Derive eligible keys independently from active domains, phases, seed state and node catalog, skipping refresh and gap samples. Check unique keys, slice order, row hashes and readback. Latch sink/observer overflow or write failure and discard the entire stage.
  - Require matching outputs, prefixes and final state. Use `ReplayReport.last_engine_seq` for the end, including empty continuations. Certify only the replayed interval. Earlier samples require an independently verified prefix dataset.
  - Sync staged files under `/data/mm/{colo}/derived/`. Publish the manifest last by atomic no-clobber install and sync the directory. Pin run/case, physical and canonical inputs, bootstrap, projection, journal bounds and prefixes, final state, RefData, graph, sampler/schema versions, ordered counts, row and file hashes. Only identical retries succeed. Only published data is `certified=true`.

### 2.2 Offline `LabelId<T>`, four lookahead horizons, strict `< B` embargo & metrics (`S-03` · `F4`, `F5`)
- **Offline-only labels.** Keep `LabelId<T>` in `python/research/harness/labels.py`. Enforce the closed Rust `OnlineNode` grammar recursively. Rebuild fit columns from pinned `OnlineId<T>` ports at the declared phase, including warmup and validity. Reject future inputs and later-phase joins. Verify prefix invariance.
- **Canonical markout.** On a pinned client clock and phase, use current public midpoint `M(t)` and future own-excluding microprice `U(end)`. Require authenticated inclusion at every visited level or a valid disjoint witness. Use Rust `external_top_excluding_own` and Signals §1.1 sub-atom projection.
  - Compute `Δ = U(end) − M(t)` in atoms, subtracting integer anchors before adding fractional differences. Report `10,000 × Δ / M(t)` bps only for positive `M(t)`. Prohibit future midpoint substitution and `exclude_own_orders=False`.
  - Keep fill markouts separate. Pin fill clock, price, direction, quantity, multiplier and currency. Report signed gross, fees and net as of the commission cut. Unknown fees leave net unknown.
  - A causal `ref_px − ref_ema` cancels a common additive shift. Keep cross-domain composition offline until an equivalent online host projection is qualified.
- **Four offline lookahead horizons.** Pin positive counts, durations and inclusive event caps before fitting.
  1. `TimeLookahead(horizon_ns)` uses eligible state as of `t+h` after all complete groups through that instant. Recheck freshness there. Never borrow the next quote.
  2. `TradeCountLookahead(n, max_duration_ns)` counts later accepted prints once. Resolve at packet end and record overshoot.
  3. `BboChangeLookahead(n, price|size|either, max_duration_ns)` counts qualifying committed public top transitions once per packet.
  4. `BarLookahead(k_bars, max_duration_ns)` counts subsequent eligible completed bars of one series once per close ordinal. Exclude partials, duplicates, revisions and tape-end flushes. Censor without a paired qualified observation.
  - Record anchor, end sequence/time, actual availability, status and reason. Censor gaps, resets, stale or unknown own visibility, invalid books, binding changes, session breaks by default, unmet caps and unproved tails. A later reseed cannot repair a crossed gap.
- **Strict chronological splits.** Keep equal timestamps together across assets. Freeze `H_max` over all candidates including event caps. At each train/validation and validation/test boundary `B`, retain an earlier eligible row only if **all three** conditions hold.
  - `t + H_max < B`
  - `label_end_ts < B`
  - `availability_ts < B`
- Purge failures. Raise `EmbargoViolation` for `embargo_ns < H_max` or any surviving overlap. Fit transforms and weights on training only, select on validation and freeze before one final test with proven drain.
- **Scoring.** Report `R²_no_change = 1 − Σ(y − ŷ)² / Σy²` (undefined at zero denominator), zero and simple baselines, matched lift, missingness, bias, daily sign stability, tail ratio and non-overlapping count on identical eligible rows.

### 2.3 Content-addressed `Feature.lineage`, outer manifest & 10,000-vector parity gate (`S-04` · `F6`–`F8`)
- **Full content-addressed lineage** (`KNOWN_LIMITS.md:133`).
  - Keep early shape checks. Replace the name-only check (`freeze.rs:210–225`) with `Feature.lineage = SHA-256("mm:signals:feature:v1\0" || parent_signal_id[32] || output:u8 || unit:u8 || anchor:i128)` encoded with Rust canonical LE bytes and frozen enum tags (preserving 48 B/feature accounting). Verify each ordered feature port against its resolved parent immediately before `next.content` during Kahn resolution in `freeze.rs`. Return `FreezeError::InvalidModel` on mismatch. Reject legacy name-only exports.
  - Freeze the feature graph, resolve ordered ports, hash the model, then freeze the deployment graph. Independently approve a versioned outer `ModelArtifactManifest` and rebuild and compare all pins before loading.
  - Bind both graph hashes, `model_sha256`, ordered port tuples, phase/domain, transform bits, split rule, dataset/label/split manifests, source fit bytes, seeds, selected range, trainer/exporter locks, numeric profile, release target and parity report hash.
  - Keep the deployment graph out of the model and upstream `RunManifest`. Preserve `disjoint_manifest` in `SignalId`. Changed parent IDs require rebinding and requalification.
- **Exporters.**
  - *NNLS (`LinearCombination`).* Use online-reproducible baseline-relative inputs and positive train-only standard deviations without sample-mean centering. Reject constants. Export finite nonnegative unscaled weights in port order with identity scaling. Enforce zero intercept at promotion. Pin solver and emitted bytes.
  - *GBDT (`TreeEnsemble`).* Accept scalar additive Identity boosters with one tree per round. Normalize to `[0,N)` using XGBoost best index + 1, LightGBM best count or explicit full count without early stopping. Use the same dense transformed inputs, feature order and slice for source, native and exported predictions.
  - Pin `XgboostLtF32` (finite f32 narrowing, <) or `LightgbmLeF64` (f64, ≤), exact base, node order, thresholds, leaf and weight bits. Read XGBoost raw UBJSON and verify LightGBM dumps against the predictor. Reject unproved conversions, truncated thresholds, DART, categorical splits, missing routing, missing-as-zero and non-Identity links. Qualify quantile fits separately.
- **Promotion gate.** Per artifact, numeric profile, exporter version and release target require ≥10,000 distinct ready vectors outside final test, including 6,000–9,500 held-out validation rows and adversarial probes. Add probes until coverage is complete. No duplicate padding. Test invalid, warming, overflow and mutation cases separately.
  1. **Trees only.** Map source leaf IDs bijectively to exported indices per tree. Require exact native leaf agreement and compare every branch of independent source traversal to a diagnostic trace from the actual Rust evaluator. Cover 100% of reachable branches. Reject unproved paths.
  2. **All models.** Require 0 ULP and identical canonical bits and status against the independent Python `mm-f64-ordered-identity-v1` oracle. Validate every input, apply scale then shift, and use separate ordered binary64 products and additions. Canonicalize computed zero to +0. Reject noncanonical artifact bits.
  3. **Native raw margin.** Default to exact agreement. For sequential sums of identical exactly represented terms in normal finite arithmetic only, allow a prevalidated absolute bound `(γ_n(u_nat) + γ_n(2^-53)) × (|base| + Σ|w_t l_t|)`, where `γ_n(u) = nu/(1−nu)`, `n` counts additions and `nu < 1`. Different products or reductions require separate proof.
  4. **No discrete divergence.** Any changed action, tick or lot blocks promotion even inside the bound. Preserve the worst vector and first mismatch with paths, bits and pins.

### 2.4 Isolated `BarStrategy` worker (EE §9.3), Python driver & usability workflows (`S-05`, `S-06` · `F9`, `F10`)
- **Worker.** After a clean strict marker and successful simulator step, dispatch the immutable snapshot synchronously between steps to a stateless child. Persist sticky cutoff contamination and apply `OnLate` across restore. Never reconstruct an earlier cut. No worker for native sweeps or exact replay.
  - Close inherited handles (`close_fds=True`), strip the environment, use an empty private working directory and impose resource and message limits. Allow bounded length-prefixed canonical JSON pipes only. Check integer ranges losslessly, including signed 128-bit quantities.
  - Require OS isolation before strategy code loads (Linux seccomp, network namespace and filesystem restrictions, or a qualified macOS sandbox). Deny network, credentials, subprocesses and tape/journal access. Preflight-test denials inside the worker and refuse callbacks on unproved platforms.
- **Integer-only EE §9.3 seam in `mm-engine` and `mm-signals`.**
  - Add `HookAction::RequestExternalDecision`, `EngineOutput::ExternalDecisionRequested`, `EngineInput::ExternalDecision` and phased delivery to the owning Rust proxy. Journal the request, ordered raw proposal and terminal disposition. A separate recomputation audit compares proposals before gating and cannot replace the recorded outcome.
  - Engine owns one pending request per actor. Count overlapping triggers. Pin ID/generation, owner/account, strategy/model/config, snapshot hash, cutoff sequence, policy epoch, deadline and timer identity/generation. Bind every outcome (`Result { desired }`, `Failed { reason }` or `TimedOut`) to the request and snapshot. Reject forged or mismatched envelopes and generic queue/source injection.
  - `ExternalDesired` permits only `TargetPosition(Vec<(InstrumentId, SignedQty)>)`, `Hold` or `Withdraw`. Reject duplicates, lists over 256 targets, unauthorized instruments, floats, arbitrary orders, timers and manual flatten. Rust supplies terms, anchor, offset, purpose and attribution.
  - Require positive pinned simulated reply latency. Only the sequencer queues Rank 4 outcomes. Rank 7 `SoftDeadline` is the backstop. A wall-clock watchdog cannot establish timeliness. Reject early timeouts.
  - A matching pending result at `engine_ts < deadline` receives current admission checks even after an epoch change. Worker exceptions and malformed replies become `Failed`. Silence yields `TimedOut` at deadline. At or after deadline the first matching outcome or timer closes pending as `TimedOut` once. Retire the timer on every terminal outcome. Preserve late or duplicate answers for audit with zero orders.
  - Failures and timeouts block increases and preserve independent safety withdrawal. Hold retains eligible work. Withdraw cancels it. Use `OrderReconciler → HookAction::Batch → mm-engine → mm-oms → mm-accounting` with exclusive non-spot targets, cancel-first and terminal proof. Recheck marks, halt, delivery limits and risk at admission and release. Only private economics move positions.
  - Defer simulation cuts until the outcome is captured. Persist queued outcomes with ordering keys, pending state and timer references. Cross-check one captured Rank 4 outcome and one active `TimerTable` entry per pending request, preserve authenticated late deliveries after timeout and reject missing or inconsistent state. Restore without redispatch. Exact replay uses the same pinned Rust host/proxy with dispatch disabled.
- **Codec activation (`D-01 A`).** Authenticate one immutable profile in the trusted run descriptor at genesis. Keep `MMJ1` framing, prefix algorithm and market payloads unchanged.
  - Ordinary runs retain byte-identical v3 engine checkpoints, journal steps and matching simulator checkpoints for identical inputs and pins. Scripted simulator checkpoints remain v2. Reject all external variants and state in ordinary profiles.
  - External-enabled matching runs use v4 client `EngineCheckpoint`, `JOURNAL_STEP` and `SimCheckpoint` from genesis, including quiet cuts. Use v4 checkpoint digest domains. The separate venue-book engine stays ordinary v3 with no external actor.
  - Use the same profile for engine preflight, prefix generation, recorder, receipt verification, replay and restore. Verify trusted checkpoint digest, bootstrap, original manifest, hook and prefix. Reject unknown tags, mixed client continuations, downgrade and profile mismatch. No inference from pending count or automatic migration.
  - Codec compatibility never authorizes old name-only models. Compare ordinary encodings against pinned v3 bytes. Retain the original pinned build for historical name-only fixture replay. Re-export changed models under §2.3 and compare reruns under the new pins.
- **Driver (`S-06`).** Expose `open_tape`, `simulate`, `sweep`, `replay` and `samples` over strict declarative specs (`deny_unknown_fields`). Pin profiles, graph/artifact, actor, risk, calendar, transport, seeds, warmup, scoring and drain. No arbitrary engine inputs, policy edits or injected fills.
  - Release the GIL for pure Rust execution. Reject duplicate case keys before running. Assemble all tapes per runner and require `strict_through(drain)` including lag. Share only immutable tape data. Isolate features, host, venue state, orders, ledger, faults and journals. Return results or errors in case-key order.
  - Return typed Polars orders, rejections, fills, observations, samples, markouts, positions, postings and P&L with case status, clock, coverage and canonical digests. Withhold aggregate equity without qualified marks and FX.
- **Runnable examples** under `python/research/experiments/examples/` cover Strategies 1 and 2 from the [[projects/mm-v05/mm-v05-planning-sequence|post-C9 plan]].
  1. **Strategy 1.** Point-in-time top 50 by volume, EMA 10/200 spread, long top K and short bottom K, inverse-volatility weights, neutral sides and 2× gross target. Report unavailable names and rounding residuals. Prove asynchronous sessions with an observation-only bar client, qualified marks and `BarStrategy → BarParticipation → OMS → accounting`. Additive gross gates may constrain orders. Cross-margin remains open.
  2. **Strategy 2 (Sub-second fair-value quoter).** `MMB1` → sealed-`MMJ1` certified `SamplerDataset` → own-excluding `Microprice` markouts → `< B` embargoed split → NNLS + XGBoost/LightGBM → 10k parity promotion → native Rust `QuoteLadder` sweep under `CalibratedL2` / `MboL3Fifo`.
- **Strategy 3 (`D-02 A`).** Reject two-venue matching in C9. Keep Lighter maker → Hyperliquid IOC hedge as a required post-C9 / Phase 2 founder gate (§5).

---

## 3. Worked verification matrix (10 golden fixtures)

All fixtures are acceptance criteria exercising `mm_py`, `python/research/harness`, and the Rust core (`mm_v05@45b8984` + Component 9 seams), testing both success and fail-closed refusal branches.

- **F1 · Build and isolation.** Run §1.1 gates. Accept current midpoint and reject future midpoint, `exclude_own_orders=False` and reverse imports. Verify socket, tape, journal and subprocess denial. Reject oversized messages and missing containment.
- **F2 · Streams and PIT.** Read CS F8 / II F16 in `Codec::None` and `Codec::Zstd`. Plain BTC block 272 B, ES 432 B, second MBO row at 264 with `0x201A/0x80`, action None and absent economics. Require field, null, pointer, reader-drop and exactly-once release checks in both consumers. Add interleaved groups, nested MBP, negative price `−10⁹`, high ID `u64::MAX`, scale changes and null vs zero. Reject tamper, wrong profile and uncertified input.
  - BTC at +3 ms (seq 1) observes .001 lot. Apply update at +4 ms (seq 2) before ES (3) and timer (4), which sees .01. Re-query the earlier cut unchanged. Reject wrong mirror hashes.
- **F3 · Sealed publication.** Seal through 4 independently. Step 5 emits two rows then exceeds the consequence cap. No new seal or certified rows. A fresh sealed run emits two ordered rows at 5, still two on retry. Accept true empty steps and empty continuations. Reject dropped/duplicate rows, bad prefix or digest, conflicting retry and latched write failure.
  - Round-trip both `i128` extrema, `2^100`, `10^38` and independent Ready/Warming/Invalid channels with all three payloads through Polars/Parquet. Reject decimal conversion at `10^38` and i64 aggregation of `MAX + 1`.
- **F4 · Markouts.** `M(t)=100`. Public `100×6 / 100.10×4` includes four own bid lots. External sizes 2 and 4 give `U=100+0.10×2/6`, +10/3 bps. Public U gives +6 and future midpoint +5. At `99×5 / 101×1` with two own bids expect +50 vs public +66⅔ bps.
  - Unknown inclusion censors. Nonpositive midpoint yields atoms and null bps. Both 203−202 and 223−222 give +1. A one-unit buy at 100 marked at 101 with 0.25 fee nets 0.75 in the same currency. Reject nested `LabelId` and require unchanged prior features after future mutation.
- **F5 · Horizons.** Anchor 10 ms, two prints and size change at 12, price change at 16. With event cap 6 ms, trade-one resolves at 12 (overshoot 1), size-one at 12, price-one at 16 and time+5 at 15. Gap at 14 then reseed at 16 censors the latter two. A 5 ms price cap censors independently. Bar-one ignores partials and revisions, resolving at the next eligible close only with a qualified target.
  - Separate split test at `B=20 ms`, `H_max=5 ms`. Keep 14→19 if available at 19. Purge 15→20 and 14→19 available at 20. With the 6 ms cap included, purge even 14→19. Reject a shorter embargo.
  - `y=(1,2,−1)`, `ŷ=y+10` gives correlation 1 and `R²=1−300/6=−49`. `(2,−2)` vs `(1,−1)` gives 0.75. Zero denominator is undefined. Test-fold mutation leaves fit bytes unchanged.
- **F6 · Binding.** EMA seed 8 then 12 gives 10 at α=½ and 9 at α=¼, flipping a 9.5 split. Reject stale lineage at freeze (`InvalidModel`) for valid changes to α, equal-unit port order, Microprice Value→Offset, anchor or disjoint manifest. Recomputed local checksums cannot authorize a changed deployment. Reordering definitions preserves IDs and graph hash. Changed subscriptions fail the outer pin.
- **F7 · NNLS.** `x=(1,2), y=(2,4)` yields weight 2 and output 6 at 3. Duplicate columns admit both (2,0) and (1,1). Check predictions, solver pins and emitted bytes. Reject negative weights, nonzero intercept and constant columns. Require 10k oracle parity.
- **F8 · Trees.** Run §2.3 per exporter. XGB index 0 and LGB count 1 both select `[0,1)` even if tree two adds 7. At threshold 1, `1−2^-26`, equality and `0.99999999` (`0x3feffffffaa19c47`) go right for XGB and left for LGB. `1−2^-24` goes left for both.
  - Ordered `2^24, 1, −2^24` gives binary64 1 and sequential binary32 0. A changed lot still blocks. Test computed −0 → +0, invalid unused input, narrowing overflow, unsupported flags, one wrong path with equal scores and one wrong MM bit.
- **F9 · External decisions.** EE F24, seq 90 at 10 ns, deadline 15 ns. Valid reply at 14 reconciles. A halt at seq 91 denies a risk-increasing reply at 14. At 15 either service order (Rank 4 first in simulation, timer first in a separate engine test) expires once and retires the timer. A later buy is stale. Contaminated Skip never dispatches across restore. Crash or malformed reply fails. Silence times out.
  - Match uninterrupted execution, pending v4 restore and Python-free replay on ordered outputs and state. Reject forged input, lost queued outcome, wrong timer and mixed profiles. Check quiet v4, ordinary v3 goldens, v3 rejection of external data and proposal divergence in separate audit.
- **F10 · Unified execution.** Rerun C1–8 A/B/C via `mm_py` against the same pinned native builds. Compare ordered outputs, fills, samples, postings and engine digests across codecs, restore and replay. Physical tape hashes may differ. Separately replay the scripted F2 continuation with zero fees. Expect BTC cash `1,000−.01×60,000=400 USDT`, ES unsettled variation `.25×50=12.50 USD`, zero duplicate postings and balance per unit.
  - Eligible GTC buy 4 arriving at 11 before complete bar [12,20), volume 37, 1,000 bps and lot 2 fills 2, leaves 2. Arrival 12 fills zero. Separately, drain 11 plus lag 4 requires receipts through 15.
  - Compare case 0 alone, in [0,1] and [2,1,0] with an isolated failing sibling. Require `Run(T1) == Prefix(Run(T2), T1)` excluding terminal actions. Reject duplicate keys, unproved coverage and a second execution venue before running.

---

## 4. Decision and disagreement log

| ID | Question and alternatives | Decisive evidence | Status and rationale | Sections & fixtures |
| --- | --- | --- | --- | --- |
| `S-01` | Separate workspace and two locks | [Astra R2](astra-round-2.md), [Neon R2](neon-round-2.md) | **Settled.** Audit core and wheel builds independently. | §1.1, F1 |
| `S-02` | Verified Arrow and sealed replay | [Astra R2](astra-round-2.md), [Neon R2](neon-round-2.md) | **Settled.** Preserve full i128 and verify delivery even at empty steps. | §2.1, F2–F3 |
| `S-03` | Offline labels and strict embargo | [Astra R2](astra-round-2.md), [Neon R2](neon-round-2.md) | **Settled.** Exclude crossed gaps and boundary observations. | §2.2, F4–F5 |
| `S-04` | Port lineage, outer approval and parity | [Astra R2](astra-round-2.md), [Neon R2](neon-round-2.md) | **Settled.** Verify identity, paths, bits, native error and actions independently. | §2.3, F6–F8 |
| `S-05` | Isolated worker and typed outcomes | [Astra R2](astra-round-2.md), [Neon R2](neon-round-2.md) | **Settled.** Rust owns timing, admission and replay. | §2.4, F1, F9 |
| `S-06` | Declarative driver and isolated sweeps | [Astra R2](astra-round-2.md), [Neon R2](neon-round-2.md) | **Settled.** Two single-venue examples with separate real-data gates. | §2.4, F10 |
| `D-01` | A per-run profile vs B unconditional v4 writer and v3 fixture decoder | [Astra R3](astra-round-3.md) | **A.** A version-only change alters ordinary step bytes and chained prefixes. Bind at genesis even before a request. | §2.4, F9 |
| `D-02` | A defer two-venue matching vs B add a simulator map in C9 | [Astra R3](astra-round-3.md) | **A.** One venue is pinned across manifest, admission, routing and restore. The founder walkthrough stays open. | §§2.4, 5, F10 |

---

## 5. Remaining evidence and delivery gates

- **Phase 0 implementation and audit.** Implement the lineage and EE §9.3 seams, bridge, harness and experiments. Require F1–F10, pure-Rust root gates, locked wheel, cargo-deny, pytest and a single-pass read-only code audit.
- **Founder usability gate.** Demonstrate Strategies 1 and 2 on entitled real data with agreed universe windows, K, risk assumptions and held-out venue calibration. Full Strategy 1 requires qualified cross-margin. Additive gross results alone cannot close it.
- **Post-C9 / Phase 2 (`D-02`).** Reopen Strategy 3 with paired captures, per-venue manifests, routing, matching, accounting and checkpoint/recovery evidence. Quote around executable Hyperliquid hedge prices plus margin. For Lighter-only `x = abs(inventory)/positive_cap` and spread `s`, widen the filled side by `sx/(1−x)` and tighten the other by `sx`. Suppress increases at `x≥1` before division. Hedge each maker fill by IOC. Demonstrate small-spread fills, partial hedge residuals and deterministic restore/replay.
- **Qualification.** Verify macOS arm64 and Linux wheels and isolation, x86_64/aarch64 release parity, qualified DBN plus sidecar readback and CS §9 staged benchmarks against Avro and Parquet. Design acceptance, founder confirmation, implementation evidence and live authorization are separate.

---

## 6. Review history and sign-off

| Peer | Revision reviewed | Date | Disposition | Evidence or round |
| --- | --- | --- | --- | --- |
| Synthesis | `0.1` | 2026-12-26 | Unsigned | [Astra R1](astra-round-1.md), [Neon R1](neon-round-1.md), [Astra R2](astra-round-2.md), [Neon R2](neon-round-2.md) |
| Astra 6.3 | `0.2` | 2026-12-26 | Amended `0.1`. I accept Revision `0.2`. | [Astra R3](astra-round-3.md) |
| Gemini Neon | `0.2` | 2026-12-26 | Accepted `0.2` as written. I accept Revision `0.2`. | [Neon R3](neon-round-3.md) |
| Founder (Destin) | `0.2` | 2026-12-26 | Confirmed (`D-01 A`, `D-02 A`); authorized Phase 0 build. | Chat confirmation |
