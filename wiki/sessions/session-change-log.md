# Session Change Log

Historical record, not an active agenda. The 2026-10-06 research reset remains in force. This compact digest routes to durable evidence; [the full pre-compaction log](../../archive/history-compaction-2026-11-23/session-change-log.md) preserves every original entry, run ID, and verification caveat.

## 2026-12-28 — MM v05 Phase U2 (`U2-A` Funded Shared-Collateral Margin `F8` + `U2-B` Two-Venue S3 `F9`/`CompositeV5` `F10`) implemented & Neon XHigh audited

Committed Phase U1 locally (`mm_v05@54a264d`, `mm-knowledge@8eb0365`). **Astra 6.3 (`high`)** built `U2-A` (`FundedV7` profile: authenticated opening capital in client & venue ledgers, per-trade-date settlement & private funding/borrow/cash-distribution lifecycle, exact `1e12` equity & eligible collateral, shared IM/MM reservations via `mm-accounting/src/risk.rs` with `SnapshotCoverage` & `replace_reservation`, deterministic maintenance shortfall reduction, and `F8` + funded `F10` on equities & crypto perps) and `U2-B` (`CompositeV5` profile: `BTreeMap<VenueId, VenueSimulator>` two-venue matching, generation-bound routing, two-actor `Actor_HL` + `Actor_BN`, venue-scoped halts/statuses, frozen non-terminal IOC slots, zero-alloc client `Book::sweep_after`, HL-only Yenwood skew bounded by Binance hedge + fee floor, authenticated composite recovery, and `F9` + composite `v5` `F10`). Single **Gemini Neon (`XHigh`)** read-only audit live-reproduced 3 P0s (`Pair::actors()` omitting `Execution`/`BookControl`/`Session` stranding unbound hedge debt in silence; `HedgeState::bind` ignoring `issuance_epoch` crashing with `"duplicate hedge"` on restart; `Engine::margin_at` returning `None` on one invalid `RiskReducing` order and collateral-cancelling healthy liquidation orders while poisoning `MarginState::qualified`) and 4 P1s (`Context::retains` excluding `PendingSubmit` causing maker self-cancel thrash; separate HL `DirectBbo` omitted from expiry/wakeups; funded S1 liquidation collapsing to `Withdraw` on idle flat names; `FundedV7` omitting `ExternalDecision` exclusion in `ClientProfile::check`); Astra closed all 7 with regression tests (plus a BBO/L2 size-divergence wait fix) and clarified the session-cumulative spent-depth reservation in `mm_v05/KNOWN_LIMITS.md:175`. Independently re-verified all gates green: **476/476** pure-Rust root tests (`dev` & `dst`), **5/5** locked `mm-ingest` tests, **48/48** locked `mm-py` tests, **179/179** Python tests (`0` failed, `0` skipped), `0` fmt/clippy/deny warnings, isolated release wheel clean. Ready to commit Phase U2, run hands-on real-data qualification (`U1-c`), and prepare Component 10 (`mm-capture`, `mm-venues`, `mm-live`).

## 2026-12-28 — MM v05 Post-C9 Strategy Capabilities & Ergonomics roundtable + Phase U1 implementation & Neon XHigh audit complete

Completed a 3-round `engineering-roundtable` across Strategies 1–6 (blind R1 + blind R2 + synthesis `0.1` + [[projects/mm-v05/usability-and-strategies/astra-round-3|Astra R3 (`xhigh`)]] `0.2` + [[projects/mm-v05/usability-and-strategies/neon-round-3|Neon R3 (`XHigh`)]] mutual sign-off on `0.2`). Destin confirmed [[projects/mm-v05/usability-and-strategies/mm-v05-usability-and-strategies|Rev 0.2]] (`Status: confirmed`, `D-01 A`, `D-02 A`, `D-03 A`, `D-04 B`, `P-01`–`P-04`) and authorized implementation. **Astra 6.3 (`high`)** built Phase U1 Wave 1 (split `Limits::for_plan`, `BreakReset::Carry`, `OHLCV` bar outputs, bounded `RollingSum`, `CutoffSchedule`, `ClientProfile::ResearchV6` + `OmsInput::ValuationUpdate` preserving byte-identical `v2`/`v3`/`v4` goldens, `BarRoute.bar_spec_id`, compiled calendar fragments + equity `09:30`/split fixes, `price_collar_bps`, `Context::position_basis()` + `TradeBasisTracker`, `ModeledHorizonCoverage`, sub-bps `SimFeeSchedule::ppm`, sequential `run_prepared`, and excluded standalone `crates/mm-ingest` with `fetch`/`build`/`inspect`/`verify`) and Wave 2 (closed native `StrategySpec` registry in `mm-py` for S1/S2/S4/S5/S6, `plan`/`inspect`/`explain`, typed `SweepCase` overrides, `ObserverConfig`, `backtest_summary`, `F1`–`F7` & `F10`, plus live public Hyperliquid 24-bar BTC 1H fetch→replay smoke; Binance REST returned HTTP 451 geo-block). Single **Gemini Neon (`XHigh`)** read-only audit empirically reproduced 1 P0 (S4 `TrendLimitGrid` `?`-propagating `reconcile_basis` error into fatal `EngineFault` instead of fencing & withdrawing excess sells) and 6 P1s (`TradeBasisTracker::reconcile` mid-loop mutation breaking restore; stale queued Rank-7 `ValuationUpdate` faulting when superseded; `WeeklyChannel` 1H shortened close fragment rejected + non-atomic `Weekly::advance`; `RollingTurnover`/`ReturnVolatility` not clearing ring on `None`; actor-wide Rank-5 retention cancelling all unchanged siblings; `price_collar_bps` running before unavailable/`[score_start, score_end)` withdrawal); Astra closed all 7 with 11 regression tests (plus a stale pre-bust partial-fill cancel replay loop caught by the S4 test) and logged the continuous-RTH assumption in `mm_v05/KNOWN_LIMITS.md:159`. Independently re-verified all gates green: **460/460** pure-Rust root tests (`dev` & `dst`), **5/5** locked `mm-ingest` tests, **35/35** locked `mm-py` tests, **154/154** Python tests, `0` fmt/clippy/deny warnings, locked release wheel clean import without `experiments/`. Ready to commit Phase U1 and proceed to Phase U2 (`U2-A` funded shared-collateral S1 `F8` + `U2-B` two-venue S3 `F9`).

## 2026-12-27 UTC — Backtest sizing and Opposite Bid

[[research/trading/sizing/sizing#Backtest sizing update — 2026-12-27 UTC|Unified BASE and MAX]] and moved fixed and pyramid adds to BASE. Verified 269 backend tests, 15 frontend tests and long/short offline replays through the unchanged cap.

## 2026-12-25 — XMR 4H signal review

The [Dynamic journal](http://localhost:5173/research-journal?itemId=e1aa4599-dfcf-575a-ac79-357e03d99823&entryId=ab2ce8f2-e689-5fb1-88ed-ade83cf31039) preserves the monthly comparisons, streak cutoff, bearish spread veto and earlier check. All final permissions matched a sequential calculation. No live changes.

## 2026-12-25 — Opposite Bid backtest cycles and PX

Added bounded per-stream streak and inventory-cycle observations plus two lagged smoothed-low EMA signals. The [Dynamic journal entry](http://localhost:5173/research-journal?itemId=e1aa4599-dfcf-575a-ac79-357e03d99823&sectionId=2616cde2-d8b8-5885-8900-d6e30ac57f68&entryId=a6964a06-659e-5868-ab59-28f5d1a4b978) links three matched XMR 4H runs. Full and summary replays matched offline, and 47 targeted tests passed. Live strategy code unchanged.

## 2026-12-26 — Component 9 (`mm_py` + `python/research/harness`) roundtable, Phase 0 implementation & Neon XHigh audit complete

Committed Components 1–8 Offline Checkpoint (`mm_v05@45b8984` local; `mm-knowledge@6dc674c` pushed). Completed a 3-round `engineering-roundtable` for Component 9 (blind R1 + blind R2 + synthesis `0.1` + [[projects/mm-v05/research-framework/astra-round-3|Astra R3]] `0.2` + [[projects/mm-v05/research-framework/neon-round-3|Neon R3]] mutual sign-off on `0.2`). Destin confirmed [[projects/mm-v05/research-framework/mm-v05-research-framework|Research Framework Rev 0.2]] (`Status: confirmed`, `D-01 A` genesis-pinned `v4` preserving ordinary `v3`, `D-02 A` single-venue C9 with Strategy 3 swapped to Hyperliquid quoting / Binance hedge in [[projects/mm-v05/mm-v05-planning-sequence|the planning sequence]]). **Astra 6.3 (`high`)** built Wave 1 (content-addressed `Feature.lineage` SHA-256 at Kahn freeze in `mm-signals`, integer-only EE §9.3 external decisions & genesis-pinned `v4`/`v3` codec separation in `mm-engine`/`mm-sim`/`mm-signals`, read-only `LabelObserver` sealed-`MMJ1` replay collection, and excluded standalone `crates/mm-py` Arrow v1 C Stream bridge) and Wave 2 (`python/pyproject.toml` + `uv.lock`, locked `maturin` wheel, `python/research/harness/` verified readers, offline `LabelId`/4 lookahead horizons/strict `< B` embargo/`R²_no_change`, real `scipy` NNLS / `xgboost` raw UBJSON / `lightgbm` 10,000-vector parity promotion gate, macOS `sandbox-exec` `BarStrategy` worker, runnable Strategy 1 & 2 examples, and `F1`–`F10`). Single **Gemini Neon (`XHigh`)** read-only audit empirically reproduced 2 P0s (`release_target` unchecked at artifact load; `SamplerDataset.features()` breaking `Update -> End` joins & ignoring `scale`/`shift`) and 5 P1s (missing `external_proposal` projection/`audit_proposals()`/contaminated-`Skip` v4 test, `containment.py` stdlib bypasses, incomplete single-venue preflight across `policies`/`routes`/`quotes`/`delivery`, `BarLookahead` per-step ordinal dedup & clock-domain skew, unscoped macOS `file-read-metadata` & unbound `x[split.train]`/unclamped XGB probes); Astra closed all 7 with regression tests and logged 3 accepted Phase 0 boundaries in `mm_v05/KNOWN_LIMITS.md`. Independently re-verified all gates green: **429/429** pure-Rust root tests (`dev` & `dst`), **29/29** locked `mm-py` tests, **141/141** Python F1–F10 tests, `0` fmt/clippy/deny warnings, locked release wheel clean import without `experiments/`. Ready to commit Component 9 and begin the post-Component-9 walkthrough guide & usability checkpoint before Component 10.

## 2026-12-26 — Components 1–8 Offline Checkpoint ("Full Rust Core Proof") passed

Committed Component 8 (`mm_v05@d5e70fa` local — no remote configured; `mm-knowledge@21e8688` pushed to `origin`). Added Checkpoint after Component 8 to [[projects/mm-v05/mm-v05-planning-sequence|the planning sequence]] and executed the integrated 9-crate proof (`crates/mm-signals/tests/checkpoint_components_1_to_8.rs` + `probe_256_node_alloc.rs`, built by Astra 6.3 `high`, independently verified across all 7 workspace gates). Zero cross-crate production defects surfaced across Scenario A (CME `ES` `MboL3Fifo` + HL Perp `CalibratedL2` + multi-node `StrategyHost` DAG/`TreeEnsemble` + halt/reconciliation/`flat_deadline`/variation settlement), Scenario B (async multi-asset `Schema 5: Bar` IBKR delayed commission + `2:1` split `SeriesId` + sticky `CutoffMarkerState` across restore), and Scenario C (4-way `Codec::Zstd`/`Codec::None`/10 mid-flight `SimCheckpoint v3` + two-slice `SignalHostCheckpoint` cuts/`replay_mmj1` + prefix + 3-case `SweepRunner` parity). All 7 Cargo gates pass (**420/420** tests across `dev` and `dst`, `0` warnings, `cargo deny` clean). Independent `--release` 256-node DAG probe (Apple M1 Max, `#![forbid(unsafe_code)]`, `stats_alloc` dev-dep): `250,000` packets, **`0` heap allocations / `0` reallocations**, `109,159 pkts/s`, p50 `8.96 µs`, p95 `9.58 µs`, p99 `9.96 µs`. Recorded full evidence in [[projects/mm-v05/components-1-8-checkpoint-report|Components 1–8 Checkpoint Report]]. Ready to commit checkpoint and launch Component 9 (`mm_py` research framework, model fitting and deployment parity).

## 2026-12-25 — Component 8 (`mm-signals`) roundtable, Phase 0 implementation & Neon XHigh audit complete

Committed Component 7 baseline locally (`mm_v05@fbde26e`, `mm-knowledge@d663940`). Completed a 3-round `engineering-roundtable` for Component 8 (blind R1 + blind R2 + synthesis `0.1` + [[projects/mm-v05/signals/astra-round-3|Astra R3]] `0.2` + [[projects/mm-v05/signals/neon-round-3|Neon R3]] mutual sign-off on `0.2`). Destin confirmed [[projects/mm-v05/signals/mm-v05-signals|Signals Rev 0.2]] (`Status: confirmed`) and authorized Phase 0 implementation. **Astra 6.3 (`high`)** built Wave 1 (`clippy.toml` `mul_add` ban, `BarSpec` in `mm-types`, zero-float `external_top_excluding_own` in `mm-book`, phased `EngineHook` / `on_book_control` / manifest `DualView` (`D-01 B`) / II §8.4 open-time `flat_deadline` in `mm-engine`, `restore_matching_with_hook` + `SweepRunner` hardening in `mm-sim`, and pure `crates/mm-signals` graph/inference/bars/series with `libm` strictly isolated to `mm-signals`) and Wave 2 (`StrategyHost`, exact-diff `OrderReconciler`, persistent `CutoffMarkerState`, two-slice `SignalHostCheckpoint` inside `EngineCheckpoint v3.hook_state`, staged `SamplerSink`, and `F1`–`F10` + 6 compile-fail doctests). Single **Gemini Neon (`XHigh`)** read-only audit empirically reproduced 7 P0s (derived bar poisoning across non-closing packets, `Event::Break` resetting moments before pre-break bar close & wiping `CarryEventBar`, multi-interval gap-to-reseed bar fault, stream-wide discontinuity bricking healthy siblings, `Timing::Unproved` qualifying strict cuts in silence, dropped `TimeClock` rearm ownership blocking warmup, futures `needs_safety` visibility/post-flat/shared-route bugs) and 5 P1s; Astra closed all 12 with 14 regression tests and logged 3 accepted Phase 0 boundaries in `mm_v05/KNOWN_LIMITS.md`. All 7 workspace Cargo gates + zero-`libm` DAG check pass (**416/416** tests across `dev` and `dst`, zero outer v3 schema changes). Ready to commit locally and begin Component 9 (research framework, model fitting and deployment parity).

## 2026-12-25 — Component 7 (`mm-sim`) roundtable, Phase 0 implementation & Neon XHigh audit complete

Committed Component 6 baseline locally (`mm_v05@f88b3a9`, `mm-knowledge@94e0957`). Completed a 3-round `engineering-roundtable` for Component 7 (blind R1 + blind R2 + synthesis `0.1` + [[projects/mm-v05/exchange-simulation/astra-round-3|Astra R3]] `0.2` + [[projects/mm-v05/exchange-simulation/neon-round-3|Neon R3]] mutual sign-off on `0.2`). Destin confirmed [[projects/mm-v05/exchange-simulation/mm-v05-exchange-simulation|Exchange Simulation Rev 0.2]] (`Status: confirmed`) and authorized Phase 0 implementation. **Astra 6.3 (`high`)** built Wave 1 (Pass 1 pure structural split of 3,909-line `scheduler.rs` with `#![deny(clippy::float_arithmetic)]` and zero behavioral drift) and Wave 2 (`Arc<SharedMmb1Tape>`, `VenueSimulator` with hook-free `venue_books` + venue-side `Ledger`, `MboL3Fifo` / `CalibratedL2` (`D-01` ordered multi-node queue) / `TopOrBarModel`, typed lanes + keyed `ChaCha8`, `FaultScript`, pre-page-0 reconciliation + `D-02` as-of commission clearance, `SweepRunner`, `SimCheckpoint v3`, and `F1`–`F10`). Single **Gemini Neon (`XHigh`)** read-only audit empirically reproduced 8 P0s (`CalibratedL2` `lot_step > 1` crash, unsafe `reduce_only` multi-slice crash & print-budget theft, multi-tape shared `PublicMd` floor crushing, multi-publication `F_EVENT_END` state loss, better-price synthetic fills deducting from `print.price` `pending_trade_debits`, `BarParticipation` mid-bar unhalt phantom fill & multi-`ProductGroup` crash, `MboL3Fifo` multi-level/opposite-side ambiguity fail-open, `LevelQueue::publish` stale `pending_trade_debits` leak) and 6 P1s; Astra closed all 14 with 21 regression tests and logged 3 accepted Phase 0 boundaries in `mm_v05/KNOWN_LIMITS.md`. All 7 workspace Cargo gates pass (**355/355** tests across `dev` and `dst`, `cargo fmt`, `cargo check`, `clippy -D warnings`, `cargo deny check`, `git diff --check`). Ready to commit locally and begin Component 8 (`mm-signals` signal graph, feature computation and strategy lifecycle).

## 2026-12-24 — Component 6 (`mm-oms`) roundtable, Phase 0 implementation & Neon XHigh audit complete

Committed Component 5 baseline locally (`mm_v05@d1373b5`, `mm-knowledge@1ea9d36`). Completed a 3-round `engineering-roundtable` for Component 6 (blind R1 + blind R2 + synthesis `0.1` + [[projects/mm-v05/oms/astra-round-3|Astra R3]] `0.2` + [[projects/mm-v05/oms/neon-round-3|Neon R3]] mutual sign-off on `0.2`). Destin confirmed [[projects/mm-v05/oms/mm-v05-oms|OMS Rev 0.2]] (`Status: confirmed`) and authorized Phase 0 implementation. **Astra 6.3 (`high`)** built Wave 1 (`NonZeroU64` `OrderId`, `Ledger::applied_fill_contribution`, `crates/mm-oms` with strictly `mm-types`/`serde`/`thiserror` production deps) and Wave 2 (`mm-engine`/`mm-sim` integration, unified `PrivateEventGroup(Vec<PrivateRecord>)`, 4-tier `OwnVisibleByPrice` witnesses, durability barrier, paginated `ReconciliationPage` + Rank 7 `ReleaseReconciliationLatch`, `OmsCheckpoint v1`/`EngineCheckpoint v3`/`JOURNAL_STEP v3`/`SimCheckpoint v2`, and `F1`–`F10`). Single **Gemini Neon (`XHigh`)** read-only audit empirically reproduced 6 P0s (`ExternalEventId` normalization bypass before foreign booking, unsent terminal-order cancel leg deadlock on restart, fail-open watermarked/cross-venue depth attribution, `RiskReducing`/`Flatten`/SSR/band gating in `books_allow_increase`, fractional shared-spot scale lockout, legacy `ProposeCancel` bypass in configured mode) and 8 P1s; Astra closed all 14 with regression tests and logged 3 accepted Phase 0 boundaries in `mm_v05/KNOWN_LIMITS.md`. All 6 workspace Cargo gates pass (**302/302** tests across `dev` and `dst`, `cargo fmt`, `cargo check`, `clippy -D warnings`, `cargo deny check`). Ready to commit locally and begin Component 7 (`mm-sim` exchange simulation and fill modeling).

## 2026-12-24 — Component 5 (`mm-book`) roundtable, Phase 0 implementation & Neon XHigh audit complete

Completed a 3-round `engineering-roundtable` for Component 5 (blind R1 + blind R2 + synthesis `0.1` + [[projects/mm-v05/order-book/astra-round-3|Astra R3]] `0.2` + [[projects/mm-v05/order-book/neon-round-3|Neon R3]] mutual sign-off on `0.2`). Destin confirmed [[projects/mm-v05/order-book/mm-v05-order-book|Order Book Rev 0.2]] (`Status: confirmed`). **Astra 6.3 (`high`)** implemented `crates/mm-book` (`mm-types`-only, 29 tests), all §2.7 Phase 0 `mm-engine`/`mm-sim` fixes (`EngineCheckpoint` v2, `D-01` fail-closed Spot, `D-02` safe-cut deferral, `D-03` `(group, instrument)` partition + `MMJ1` framed JSON preflight), and end-to-end golden fixtures `F1`–`F10`. Single **Gemini Neon (`XHigh`)** read-only audit identified 3 P0s (DBN channel re-anchoring/`per_symbol_sequence`, optional lane poisoning `is_instrument_feed_valid`, HL duplicate trade framing hash) and 3 P1s (`eth_open`/session sync, standalone `Seeding` clock regression, multi-step batch journal preflight); Astra closed all 6 with 8 regression tests and appended 6 parked boundaries to `mm_v05/KNOWN_LIMITS.md`. All 5 workspace gates pass (**230/230** tests across `dev` and `dst`, `cargo fmt`, `clippy -D warnings`, `cargo deny check`). Ready to commit and proceed to Component 6 (`mm-oms`).

## 2026-12-24 — MM v05 Components 1–4 peer audit complete & gate passed

Completed 3 rounds of independent **Astra 6.3 (`xhigh`)** sharded code audits on `mm_v05` (with Gemini Neon remediation waves + final 6 surgical P0 fixes closing correlated `OrderId` pending-reduction reservations, non-conflicting future commit retention, immutable `ClearingScope` birth-key validation, cycle-scoped `VariationCashSettled`, pinned `TradeBust` targets, and immediate `UnresolvedForeign`/observed-bust halts). All workspace verification gates pass (`180/180` tests across `dev` and `dst`, `0` clippy warnings, `cargo deny check` clean). Destin adopted an explicit **Fail-Closed > Clever** complexity budget and 1-audit-per-milestone cap for Components 5–10; recorded full audit outcomes and parked exotic limits in [[projects/mm-v05/components-1-4-checkpoint-report|Components 1–4 Checkpoint Report]] and marked the Component 4 → 5 gate passed in [[projects/mm-v05/mm-v05-planning-sequence|the planning sequence]].

## 2026-12-23 — MM v05 Stage 0 bootstrap & Components 1–4 offline checkpoint

Destin confirmed Components 1–4 specs (`Status: confirmed`) and authorized Stage 0 bootstrap plus the Option A vertical slice through the post-Component-4 offline checkpoint. Aligned [[projects/mm-v05/mm-v05-architecture|MM v05 Architecture Blueprint]] with AC §8, EE §14, II §12, and CS §12. Installed Rust `1.100.1` (`clippy`, `rustfmt`, `cargo-deny 0.22.3`), bootstrapped sibling repo `mm_v05/` (`mm-types`, `mm-refdata`, `mm-accounting`, `mm-format`, `mm-engine`, `mm-sim`) with `clippy.toml` determinism bans, `#![forbid(unsafe_code)]`, zero-ignore `deny.toml` (pure integer `NaiveDate` replacing `chrono`), and executed **II Fixture 16 / CS Fixture 8** end-to-end (`73/73` tests passing across `dev` and `dst`, zero clippy warnings, `cargo deny check` clean). Recorded full outcomes, 3 boundary critic findings, and deferred items in [[projects/mm-v05/components-1-4-checkpoint-report|Components 1–4 Checkpoint Report]]. Pending peer code audit before starting Component 5.

## 2026-12-22 — Market data capture, storage and recovery peer review

[[projects/mm-v05/capture-and-storage/neon-round-3|Neon]] amended and accepted 0.2 after coordinator synthesis of Round 1–2 files, freezing all 16 wire structures. [[projects/mm-v05/capture-and-storage/astra-round-3|Astra]] amended and accepted [[projects/mm-v05/capture-and-storage/mm-v05-capture-and-storage|0.3]] after closing pre-seal catalog recovery, ingress vs. normalized sequence/event identity, mapped remote capture-clock lower bounds, independent raw sync deadlines and dependency-before-commit sync order, and per-slice multi-segment `MMJ1` compaction references. [[projects/mm-v05/capture-and-storage/neon-round-4|Neon]] then accepted 0.3 as written (zero normative edits; pre-signoff SHA-256 `cbb9ac02…`), closing all 14 register items (`S01`–`S14`). Key decisions: explicit 8B-aligned `MMB1`/`MMJ1` container (`128 B` headers & inline normative `RowPrefix`, `96 B` dictionary, `40 B` footer, `32 B` typed `Mbp` levels, `Mbo(action=None)` + `F_BOUNDARY_ONLY`), `CRC32C` + trusted external manifest `SHA-256` (`file_sha256` + compression-invariant `canonical_payload_sha256`), Phase 0 `64 MiB`/`350k`-row complete-only snapshots with Databento two-stage completion, `AppendBeforeDecode` + independent raw deadlines + cross-file commit log + clean-prefix recovery with new-epoch gap, version-dispatched multi-extent `.dbn.zst` + whole-frame paired sidecar, hash-chained `.tape.mmt` with `ExactTapeRebuild` vs. `UpgradedSnapshotRebuild`, uncompressed live `MMJ1` WAL + retention-locked offline compaction, and Rust-only post-Component-4 offline checkpoint Fixture 8 + separate `mm_py` Arrow parity suite. Design roundtables are now paused pending the Components 1–4 offline checkpoint; implementation, benchmarks, qualification (§11) and blueprint alignment (§12) remain open.

## 2026-12-22 — Instrument identity, security master and reference data peer review

[[projects/mm-v05/instrument-identity/neon-round-3|Neon]] amended and accepted 0.2 after coordinator synthesis of Round 1–2 files. [[projects/mm-v05/instrument-identity/astra-round-3|Astra]] amended and accepted [[projects/mm-v05/instrument-identity/mm-v05-instrument-identity|0.3]] after closing implied/residual-exposure SMP loopholes, cross-month calendar stitching hazards, accessible physical exit windows, option issuance epochs, and rebuild payload bindings. [[projects/mm-v05/instrument-identity/neon-round-4|Neon]] then accepted 0.3 as written (zero normative edits; pre-signoff SHA-256 `63894998…`), closing all 18 register items (`R01`–`R18`). Key decisions: clearing-fungible `InstrumentId(u64)` minted by an append-only registry; pure economic `InstrumentSpec` separated from composite `VenueMarketRules` and `TradingSpec`; knowledge-first complete-timeline bitemporal commits with consumed prefix and UTC-month key partitioning; canonical binary-only `snapshot_sha256` with derived Parquet mirrors; Phase 0 deferral of incomplete delayed-CIL option postings; `InstrumentId(0)` banned from canonical `MMB1` rows with `ExactTapeRebuild` vs. `UpgradedSnapshotRebuild`; and Binance Spot `BTC/USDT` + CME `ES` Dec 2026 (`14:59 CT` start) for the post-Component-4 offline checkpoint. Implementation, golden fixtures 1–16, vendor/broker qualification (§11), and blueprint alignment (§12) remain open.

## 2026-12-19 — Opposite Bid execution

The static and dynamic backtests now share [[engineering/bounded-ema-history#Shared Opposite Bid execution — 2026-12-19|execution, diagnostics and trade settings]]. The example supports fractional exits and forecast sizing. Matched offline replays passed.

## 2026-12-12 — MM v05 planning sequence

Destin chose a [[projects/mm-v05/mm-v05-planning-sequence#Checkpoint after component 4|checkpoint after component 4]] to test the first four designs together before building further assumptions into order book reconstruction.

## 2026-12-12 — Event engine peer review

[[projects/mm-v05/event-engine/neon-round-3|Neon]] accepted 0.2. [[projects/mm-v05/event-engine/astra-round-3|Astra]] amended and accepted [[projects/mm-v05/event-engine/mm-v05-event-engine|0.3]] after checking clock coverage, cutoff timing and cancel recovery. [[projects/mm-v05/event-engine/neon-round-4|Neon]] then accepted 0.3, closing all 24 register items. Key decisions: a pure cancel of an already-durable order releases immediately; every new order, flattens included, waits for the contiguous durable prefix; durability defaults to the power-loss-safe profile. Implementation evidence (§13) remains open.

## 2026-12-11 — Margin and accounting companion

Gemini 4 Neon and 6.3 Astra accepted [[projects/mm-v05/margin_and_accounting/mm-v05-margin-and-accounting#10. Review, disagreement log and completion|Revision 0.4]] after verifying in-transit units and event timing and provenance. Phase 0 checks and broker qualification remain open.

Created [[projects/mm-v05/margin_and_accounting/mm-v05-margin-and-accounting|MM v05 Margin and Multi-Asset Accounting]] and corrected the shared-account assumption in [[projects/mm-v05/mm-v05-architecture|the blueprint]]. Dedicated execution accounts are preferred. Revision 0.3 identified the two corrections resolved above.

## 2026-12-11 — MM v05 reference review

Updated [[projects/mm-v05/mm-v05-architecture|the draft blueprint]] with milestone checks and targeted source evidence. Reproduced QuantPyLib route-specific late drops. Verified Monte venue-time replay, partial replacement rollback and account lock limitations by inspection. Multi-asset posting examples, ownership and durable recovery remain design work. Added the source findings and verification limits to [[projects/quantpylib-deep-dive|QuantPyLib]] and [[projects/monte-deep-dive|Monte]] at the relevant sections.

## 2026-12-10 — MM v05 multi-asset Rust-core architecture blueprint

Following full source audits of [[projects/quantpylib-deep-dive|QuantPyLib]] (`b380ac98`) and [[projects/monte-deep-dive|Monte]] (`78067d0c`), pivoted from a crypto-first QuantPyLib-core `backend_v2/` inside `mm_v04` to a clean-slate, asset-class-agnostic Rust-core + Python-research monorepo (`mm_v05/`) treating external repos strictly as references. Drafted [[projects/mm-v05/mm-v05-architecture|MM v05 Architecture Blueprint]] and marked [[projects/backend-v2-architecture|Backend v2 Architecture Blueprint]] superseded. Key architectural decisions recorded: 7 multi-asset seams from [[projects/v2-multi-asset-foundation-principles|V2 Multi-Asset Foundation Principles]], compile-time domain/clock newtypes, pure synchronous `Engine::step()` core replaying all inputs, double-entry ledger accounting, bitemporal immutable reference data, 3-ring risk + full state introspection, custom aligned binary `MMB1` + Arrow/Parquet views, always-on tiered raw wire (`.dbn.zst` + `.raw.zst`), Day-1 local -> Day-2 pub/sub transport boundary, contained PyO3 Python research/bar hook, and Databento + IBKR + Hyperliquid + Binance initial venue targets.

## 2026-12-10 — Monte added to infrastructure review & full repo deep dive

Added `monad-xyz/monte` (Apache 2.0 Rust/Python market-data recording, queue-accurate simulation and live execution framework from Monad / Keone Hon) as the ninth reference in the [[projects/open-source-infrastructure#Monte — Monad’s Rust/Python market-data, simulation and execution stack|trading infrastructure review]], and completed a full source-verified repo audit (pinned at commit `78067d0c`) in [[projects/monte-deep-dive|Monte Deep Dive]] covering recorder/NATS/Avro invariants, all 27 built-in signals and sub-second fair-value modeling, empirical L2 queue measurements, Hyperliquid/CEX/on-chain/Databento adapters, security/ops tuning, LiveViewer, DST testing, and a prioritized harvest list for `backend_v2/`.

## 2026-12-08 — Backend v2 clean-slate blueprint & build prereqs

Installed and verified local macOS native build prerequisites for QuantPyLib (`cmake 4.5.1`, `ninja 1.13.2`, AppleClang 15 C++20, Python 3.11 headers). Destin decided on a clean-slate `backend_v2/` in `mm_v04` (pure trading/research infra first, leaving Research Journal and v1 UI on `backend/`), structured as a 4-package `uv` workspace (`core/`, `capture/`, `live/`, `research/`) with directory-scoped `AGENTS.md` files, clean-room `research/harness/` vs. `experiments/`, Day-1 L0 capture on Hyperliquid + Binance (perp + spot: `l2book`, `bba`, `trades`), and Linux VPS (NVMe + S3 archival) hosting. Recorded the design and Day-1 source audit checklist in [[projects/backend-v2-architecture|Backend v2 Architecture Blueprint]]. Removed an initial pre-repo scaffold so `backend_v2/` is built purposefully from scratch once `quantpylib` access arrives and its native types/interfaces are inspected.

## 2026-12-06 — Forecasting Candle Range crypto confirmation

Confirmed Part 1 range-band containment across 6.18M SHA-256 verified Binance USD-M candles (exact Part 1 parity gate; 26 contiguous 14d slices on top-10 perps at 1m; `5m`–`1d` ladder on BTC, ETH and SOL at a 60:14 rolling train:test ratio). Recorded the full wiki report in [[research/trading/next-candle-range/range-band-confirmation|range-band confirmation]] and added the confirmation section, four structured entries, attached Markdown document, and pinned dual-ATR finding to the [Forecasting Candle Range journal](http://localhost:5173/research-journal?itemId=ba42f880-36a2-5a1a-942b-15e4c109b9f7).

## 2026-12-04 — Shared journal study priority

Implemented persistent study ordering across journal views. Reorder mode supports dragging a study by its handle, dropping across page boundaries, and keyboard moves. Both layouts passed browser drag tests with mock data. The [[projects/research-journal-schema|journal schema]] records the migration and visibility rules. Fourteen journal API tests passed on disposable PostgreSQL. Browser checks with mock data covered both layouts and promotion from page two. Applied `c8df960d6c21` to the local app database and verified all five existing studies retained their order, versions and update timestamps.

## 2026-12-03 — EMAC and slope journal reconstruction

Verified both top-level study overviews in the UI. [EMAC 10/200](http://localhost:5173/research-journal?itemId=090e9376-3d95-59a5-8b08-c1e281ce2e78) contains pinned cohort results, historical entries and six saved-run comparisons. The [EMA slope study](http://localhost:5173/research-journal?itemId=bc87a786-1339-557c-8acc-31c5842e6a32) owns its full source, BTC/ETH exit data and all five candle-level files. Four July batch IDs were unavailable on readback and remain attributed to the historical source.

## 2026-12-03 — EMAC 10/200 journal adoption

Verified the full source Markdown and four research sections in the [EMAC 10/200 journal](http://localhost:5173/research-journal?itemId=090e9376-3d95-59a5-8b08-c1e281ce2e78). The wiki document preserves the historical source.

## 2026-12-03 — Opposite Bid study review

Updated the study overview and Dynamic findings, added related-document summaries to section reads, and verified the [[projects/research-journal-v2|journal handoff]] against study version 43.

## 2026-12-02 — Journal schema and Opposite Bid transfer

Destin approved the [[projects/research-journal-schema|current journal schema]] with typed related documents, comparisons, pins, finding reviews, and entry chart references. The local application database advanced to `8c0f61ac9375`. Disposable database checks exercised the populated migration and authenticated MCP workflows.

The [Opposite Bid Trend journal](http://localhost:5173/research-journal?itemId=e1aa4599-dfcf-575a-ac79-357e03d99823) was transferred using the regular journal tools and verified afterward. After consolidation it contains two sections (Static and Dynamic), 29 entries, 54 distinct saved-run IDs, 8 documents, 1 comparison, 1 focused chart, 4 finding reviews and 2 overview pins. The full source Markdown is one of the related documents. The [[research/trading/opposite_bid_trend/opposite-bid-trend|wiki source]] is historical.

## 2026-12-02 — Research Journal v2 scope

The [[projects/research-journal-v2|journal]] now supports tags and topics on studies as well as individual entries. Agents can filter the study list directly and reuse vocabulary from either level.

Destin added independent entry Tags and Topics for cross-study discovery and requested vocabulary lookup before agents introduce a new term. The local rollout applied revision `aac92e4f680d` and verified both JSONB columns and GIN indexes, the frontend components, and authenticated vocabulary and topic search through a fresh MCP connection.

The [[projects/research-journal-v2|v2 spec]] puts searchable cloud-backed studies and complete agent retrieval first, followed by comparisons and focused charts. Adopted content is independent of the local wiki. Image storage is deferred. Both milestones then landed in the working tree. Disposable PostgreSQL and isolated browser checks covered the Opposite Bid adoption and evidence workflows. The local application database then advanced to `c931eb72da64` with both studies and all 12 events preserved. Live MCP reads and exact search passed. Destin then removed the dedicated adoption workflow in favor of agent-led transfers through normal journal tools. An earlier local pilot study (`b5b54962-5dc1-45f1-b141-08efe7dd1ef6`) held the two Static findings “Flatline action labels, November 26” and “Underwater wait sensitivity and long labels”, copied from the raw experiment journal and verified by reading both entries back.

## 2026-12-01 — Custom ADX forecast volatility comparison

Custom ADX now emits both forecasts and can trade either. The volatility fields live on StrategySignalConfig, and Signal Vol uses the structured volatility controls in Backtest Config. The matched ETHUSDT comparison and saved run IDs are in [[engineering/bounded-ema-history#Custom ADX forecast volatility normalization — 2026-12-01|the ADX implementation notes]].

## 2026-12-01 — Stateful Custom ADX backtest signal

The standalone ADX and Opposite Bid Trend strategies now preserve ADX history across rolling candle windows. The ten historical Opposite Bid references are flagged for matched replay in [[research/trading/opposite_bid_trend/opposite-bid-trend#Stateful ADX replay pending — 2026-12-01|the research note]]. See [[engineering/bounded-ema-history#Stateful Custom ADX backtest signal — 2026-12-01|implementation and parity checks]].

## 2026-12-01 — Opposite Bid trend execution controls

Moved inventory targeting, profit buffer and accumulation/distribution fractions into Trade Config and enabled the static example’s pyramid and average-entry rules in both trend modes. Older run settings load in the new fields. See [[research/trading/opposite_bid_trend/opposite-bid-trend#Implementation status|strategy notes]].

## 2026-12-01 — Research journal implemented

Built the approved [[projects/research-journal|research journal v1]] with highlights, immutable history, versioned/idempotent writes, evidence links and MCP/UI access. Verified with disposable PostgreSQL, MCP tests and mocked browser workflows. Subsequently applied the explicitly authorized Alembic migration to local `localhost:5432/app`; verified revision, tables, triggers and unique constraints read-only. No services were restarted; Destin will restart Codex after another task finishes. Existing studies are unchanged.

## 2026-12-01 — Shared regression slope repaired

Replaced the rolling TA-Lib calculation in log-price and signed slope. The original BTC EMA200/3 failure now matches centered least squares with either history length. The [[research/trading/next-candle-range/next-candle-range#Dual ATR inputs, slope fit and acceleration|archived fit audit]] records the eight-speed verification.

## 2026-12-01 — Static and Dynamic Opposite Bid workflows

Separated controlled execution replays from market-driven signal runs and recorded the ETH timeframe observations. The existing trend overlay keeps its matched-strategy benchmark. See [[research/trading/opposite_bid_trend/opposite-bid-trend#Static]] and [[research/trading/opposite_bid_trend/opposite-bid-trend#Dynamic]].

## 2026-11-30 — Standalone vault dashboard built

Built and browser-verified [[projects/mm-vaults|MM Vaults]] with directory-wide dollar metrics and sampled drawdowns for 9,480 HyperCore vaults. Recorded the alpha research and direct proprietary allocation objectives, six-month coverage findings, and independent verification of a competing allocator’s holdings.

## 2026-11-30 — Range drift clarified

Recorded the [[research/trading/next-candle-range/next-candle-range#Drift of the highs and lows over time|endpoint trajectory question]] after the midpoint review. Added the provisional [[research/trading/next-candle-range/body-and-range-edge-paths|candle body, range ratio and edge paths]] study with a BTC day and ETH replication, a geometric control and a fixed-level probability update. Recorded the [[research/trading/next-candle-range/next-candle-range#Realized range drift in BPS|two midpoint measurements]] with a verified BTC candle where their signs differ. Scored the [[research/trading/next-candle-range/next-candle-range#Slope inputs for midpoint-to-midpoint drift|close, HL2 and HLC3 slope inputs]] on the same next-midpoint target. Added the [[research/trading/next-candle-range/next-candle-range#Close location and the next midpoint|interactive close-location review]] with two-observation raw and VWAP slopes.

## 2026-11-30 — Dual ATR and slope fit evaluated

Saved the [[research/trading/next-candle-range/next-candle-range#Dual ATR inputs, slope fit and acceleration|dual ATR and slope-fit study]] with a numerical reproduction, lag profile and matched acceleration / multiple-speed forecasts. Marked `lr_slope` with a FIXME and recorded the acceptance check for the pending repair.

## 2026-11-30 — Approved BTC 1m band scored

Saved the [[research/trading/next-candle-range/next-candle-range#Approved BTC 1m band results · 2026-11-30|approved BTC 1m band results]], including matched-width slope tests, three fitted model comparisons and coverage after small and large candles.

## 2026-11-30 — ATR range definition

Updated the default band to close ± one ATR (two ATRs wide) for ATR(1) and Wilder ATR(14). Saved the [[research/trading/next-candle-range/next-candle-range#BTC 1m ATR chart review|matched chart and replay]].

## 2026-11-30 — BTC 1m endpoint pilot completed

Saved the forecast comparison, quantile coverage and candle overlay in the [[research/trading/next-candle-range/next-candle-range#BTC 1m pilot · 2026-11-30|next-candle range study]].

## 2026-11-30 — Next-candle range forecast framed

Opened the [[research/trading/next-candle-range/next-candle-range|next-candle range study]] with current close as primary anchor and slope comparisons ahead of longer horizons.

## 2026-11-29 — Chronicle Queue added to infrastructure review

Added the eighth reference and linked it from Yenwood’s step 9 in the [[projects/open-source-infrastructure|trading infrastructure review]].

## 2026-11-29 — Infrastructure inventory complete

Added LiquidityMapperFast to the [[projects/open-source-infrastructure|trading infrastructure review]] for terminal charting and potential alpha inputs. All seven items are captured for deeper review.

## 2026-11-29 — Passivbot strategy candidates

Added two Passivbot strategies and the v8.1.0 default sizing behavior to the [[projects/open-source-infrastructure|trading infrastructure review]].

## 2026-11-29 — Tread.fi execution configuration

Added Tread.fi’s documented OEMS settings as a design reference in the [[projects/open-source-infrastructure|trading infrastructure review]].

## 2026-11-29 — Bullet XYZ Rust market maker

Added Bullet’s live implementation alongside Yenwood in the [[projects/open-source-infrastructure|trading infrastructure review]], with source pointers for quote pricing and replacement.

## 2026-11-29 — Yenwood HFT tutorial

Added Yenwood’s tutorial to the [[projects/open-source-infrastructure|trading infrastructure review]] as a step-by-step engineering reference. Destin wants all 15 practices compared with MM. QuantPyLib is a candidate for step 14, building the simulator.

## 2026-11-28 — Trading infrastructure review

Destin chose to capture all candidates at a high level before reviewing each in depth. The [[projects/open-source-infrastructure|trading infrastructure review]] records 0xArchive’s Rust engine as a reference or potential fork. Its commercial data service is optional. QuantPyLib joins the list as a paid-source HFT and portfolio simulation reference.

## 2026-11-28 — EMA slope study parked

Filed the visual window comparison in the [[research/trading/ema-slope/ema-slope|EMA slope study]]. Vanilla EMAC 10/200 is the active production-candidate track.

## 2026-11-28 — ETH slope retreat comparison

Saved five matched ETH 4H controls and variants. Destin parked 90 as a retreat threshold and retained 85 as a candidate. November supplied the first armed move in the two-asset comparison that ended the sample without reaching 94. See [[research/trading/emac-cross-10-200/emac-cross-10-200#From plain EMAC to slope-based profit capture — 2026-11-28]].

## 2026-11-28 — Compressed slope threshold and research history

Saved the matched BTC 4H sensitivity replay and the six-way comparison isolating trim schedule and retreat behavior, identified the retreat plus lockout in two episodes, and consolidated the experimental sequence, including the superseded chart and untested branches. See [[research/trading/emac-cross-10-200/emac-cross-10-200#From plain EMAC to slope-based profit capture — 2026-11-28]].

## 2026-11-28 — First plain EMAC slope exit replay

Registered the dedicated backtest identity and saved a parity control and favorable-extreme exit replay. See [[research/trading/emac-cross-10-200/emac-cross-10-200#BTC 4H first full exit at a favorable slope extreme — 2026-11-28]].

## 2026-11-28 — BTC 15m extended-window result and reversal diagnostics

Saved the authorized frozen 34,752-candle run online with full artifacts. Short-window performance did not persist; price/MA cross diagnostics identify a descriptive reversal-loss association, not a validated exit rule. Recorded Destin's ratchet/invalidation discussion and preserved the baseline without changes. See [[research/trading/emac-cross-10-200/emac-cross-10-200#Longer window and cross-stat diagnostics — 2026-11-28]].

## 2026-11-28 — Full accumulation retained, further work deferred

Completed matched BTC/ETH controls and target-filling variants online with full artifacts. Results differed from UNI: higher return and Sharpe, with deeper drawdown. Recorded Destin's three-part profit-capture assessment and instruction to stop this branch for today; reversal/adaptive scale-out research remains possible v2 work. See [[research/trading/opposite_bid_trend/opposite-bid-trend#Trend execution overlay]].

## 2026-11-27 — Dedicated plain EMAC strategy

Copied Example into `ema/emac_10_200.py` with independent registration and unchanged behavior/defaults. Fourteen offline registry checks and identity-normalized source comparison passed. Recorded the production objective, timeframe preference and separate trend/standalone execution pickup. No historical runs or live operations. See [[research/trading/emac-cross-10-200/emac-cross-10-200#Dedicated strategy and next comparison — 2026-11-27]].

## 2026-11-26 — First four labeled long intervals

Committed standalone execution and its pyramid control in mm_v04 at `ccd6b92b`. Saved full flat/long replays, reconciled time at cap and fill-free stretches in all four boxes, and recorded the entry-age and last-fill-age hypotheses. Verified the effective fixed-clip setting in the browser. The PNG helper's signal-row limit is documented. See [[research/trading/opposite_bid_trend/opposite-bid-trend#Standalone directional execution]].

## 2026-11-26 — Line and arrow drawing tools

Added chart-anchored Line and Arrow tools with local persistence, selection, Undo/Delete/Clear, and a fix for candle repainting during selection. Browser checks and TypeScript passed; uncommitted. See [[engineering/backtest-chart-panels#Line and arrow drawings — 2026-11-26]].

## 2026-11-26 — Autonomous side selection in production v1

Clarified the production milestone, recorded the frozen probe-level idea and compared marginal scores with actual clip earnings. See [[research/trading/opposite_bid_trend/opposite-bid-trend#Standalone directional execution]].

## 2026-11-26 — Hide lower chart panels

Added a persisted None preset that hides lower panes without clearing panel selections; restoring Normal/Compact brings back the same eight panels. Browser hide/reload/restore checks and TypeScript passed. Uncommitted follow-up to `7c29b5ba`. See [[engineering/backtest-chart-panels#Hide lower panels — 2026-11-26]].

## 2026-11-26 — Standalone execution experiment decisions

Closed the underwater timer as a standalone short-reset trigger for the tested BTC setup. Recorded the disposition of the other execution experiments and the proposed hand-labeled side replay. See [[research/trading/opposite_bid_trend/opposite-bid-trend#Experiment decisions]].

## 2026-11-26 — Basis-improving adds and inventory value

Saved a matched BTC minute replay with a basis-improvement filter and four observational marginal-value signals. Recorded wait sensitivity and market features around long-winning shadow windows. See [[research/trading/opposite_bid_trend/opposite-bid-trend#Standalone directional execution]].

## 2026-11-26 — Static accumulation pyramid

Added an opt-in, linearly increasing clip schedule and compared it with equal clips over the same BTC minute bars. See [[research/trading/opposite_bid_trend/opposite-bid-trend#Standalone directional execution]].

## 2026-11-26 — Static Opposite Bid inventory panels

Added opening utilization, directional cap reference and post-fill gap to the static example. Synthetic long and short sequences reached the cap after ten equal-price adds. See [[research/trading/opposite_bid_trend/opposite-bid-trend#Standalone directional execution]].

## 2026-11-25 — Opposite Bid research objectives

Destin distinguished a matched trend execution overlay from a standalone policy that takes a direction, builds inventory in small increments and seeks to return to flat. Recorded separate benchmarks, success criteria and the verification status of the early static example. See [[research/trading/opposite_bid_trend/opposite-bid-trend#Two research questions]].

## 2026-11-25 — Backtest panel size presets

Added persisted Normal/Compact sizing. Replaced the faulty fit-to-screen cap with exact 160px/80px lower panels and pinned the price chart while lower panels scroll, following Destin's eight-panel screenshot and scrolling constraint. Browser measurements verified both heights and pinned scrolling; Destin confirmed the behavior. Added outside-click dismissal for chart toolbar menus and verified inside/outside clicks and menu switching. TypeScript/whitespace checks passed. Implementation committed as `7c29b5ba`; not pushed. See [[engineering/backtest-chart-panels]].

## 2026-11-25 — Closing inventory versus forecast target

Added a post-execution gap signal and compared buffered and unbuffered UNI replays. Destin favored the February exit and wants to understand the preceding buildup. See [[research/trading/opposite_bid_trend/opposite-bid-trend#February distribution streak and flat inventory]].

## 2026-11-25 — Forecast-sized Opposite Bid target

Added opt-in forecast sizing with buffered risk trims and saved the matched UNI 4H comparison. Clarified the utility-derived target idea. See [[research/trading/opposite_bid_trend/opposite-bid-trend#Forecast-sized target and reversal risk]].

## 2026-11-25 — Opposite Bid inventory chart signal

Added pre-decision inventory as a percent of the active cap and reconciled it on the UNI four-hour fixed-fraction replay. See [[research/trading/opposite_bid_trend/opposite-bid-trend#UNI fixed-fraction replay]].

## 2026-11-24 — Sizing verified through MCP and committed

Six BTC daily saved backtests completed; all 4,386 candle decisions reconciled within execution tolerances, and Carver's 1%/100% allocation pair matched exactly. Committed code as `06a380bf`; no push. Run IDs and scope: [[engineering/bounded-ema-history#MCP sizing verification and commit — 2026-11-24]].

## 2026-11-24 — One sizing function, including Carver

At Destin's request, moved multi_speed_ewmac to calculate_sizing and removed the old helper and compatibility DTOs. The separate allocation cap was his crypto-leverage adaptation and is now removed. 360 offline tests and two synthetic engine replays pass; scoped typing/lint passes. Local/uncommitted. Details: [[engineering/bounded-ema-history#Single sizing function, including Carver — 2026-11-24]].

## 2026-11-24 — Maximum-based position sizing

Implemented the approved eight-caller sizing change: volatility maximum is twice the risk base, signals map onto the maximum, and clipping no longer removes the cap. Shared/engine checks: 369 passed; scoped typing/lint and frontend build passed. Local/uncommitted. Saved-config behavior and scope: [[engineering/bounded-ema-history#Maximum-based position sizing — 2026-11-24]].

## 2026-11-24 — Direction-only EMA execution

Opposite Bid Trend can use the processed sign of Example’s close EMA 10/200. Committed the selector as `7258a969`. All 2,308 saved scores on the BTC daily volatility-targeted reference matched in local replay. Recorded Destin’s internal urgency sketch and the open target and fraction choices. See [[research/trading/opposite_bid_trend/opposite-bid-trend]].

## 2026-11-24 — Opposite Bid Trend blend and saved ADX references

Destin prioritized the combined signal and dropped the solo-feature trial sequence. Recorded three hourly ADX runs using weekly sizing snapshots, the sizing cadence guidance, and both routes under consideration. See [[research/trading/opposite_bid_trend/opposite-bid-trend]].

## 2026-11-24 — Individual Opposite Bid Trend features

Added a single-feature selector for ADX, VFTI, RVWAP slope, centered RSI, and price extension. Combo v1 and Opposite Bid Trend share the component calculations. Verified the selector through synthetic engine replay and recorded two saved hourly short references. See [[research/trading/opposite_bid_trend/opposite-bid-trend]].

## 2026-11-24 — Opposite Bid Trend research focus

Destin selected trend signal, inventory fractions, and position sizing as the active research focus. Saved HYPE ADX run `d7cfc05b-32d8-44d8-93b4-08a7ac9e0723` anchors the comparison. The static example remains an execution control. See [[research/trading/opposite_bid_trend/opposite-bid-trend]].

## 2026-11-23 — Optional forecast volatility normalization

Added shared opt-in signal config with SIG_VOL_NORMALIZE and retained SIGNAL_VOL settings. EWMAC defaults on; off uses raw spreads and skips signal-volatility state/warmup. 127 focused backend checks and unchanged enabled-mode outputs across 24 synthetic engine runs pass. See [[engineering/bounded-ema-history]].

## 2026-11-23 — Multi EWMAC component ownership

Extracted bounded forecast calculation and typed snapshots, grouped per-stream state, and separated feature formatting/mock execution. Sizing/target-position functions remain unchanged. 122 focused checks and exact parity across 24 synthetic engine runs pass; schemas and signal version unchanged. Follow-up: moved MultiEwmacStream into the strategy file at Destin's request; removed the separate state module with no class-body changes. See [[engineering/bounded-ema-history]].

## 2026-11-23 — Per-speed Example forecasts

Destin selected Example processing per EWMAC speed. multi_ewmac signal version 4 now normalizes each spread by contemporaneous price-unit volatility, processes each bounded history independently, and averages processed forecasts. Fixed stale warmup configuration and trade-config registration. 114 focused tests, 12 independent synthetic replay scenarios, scoped typing/lint pass; no historical run. Supersedes the combined-spread processing below. See [[engineering/bounded-ema-history]].

## 2026-11-23 — Multi EWMAC signal normalization

Multi EWMAC signal version 3 seeds normalized spreads from warmup and retains the configured scaling lookback. Synthetic replay matched a per-bar reference at lookbacks of 32, 252 and 500. See [[engineering/bounded-ema-history]] for state and retention.

## 2026-11-23 — Multi-EWMAC strategy split

Carver’s backtest retains the registry key `multi_speed_ewmac` in `ema/multi_ewmac_example.py`. The Example-style `multi_ewmac` strategy accepts custom fast/slow pairs and uses a shared feature that returns the equally weighted raw EMA spread. The strategy optionally normalizes that spread by centered EWMA price volatility before signal processing. Its signal processing and sizing follow Example. The shared indicator and registry checks passed offline.

## 2026-11-23 — Example streaming volatility

Example now streams RMS and Centered independently for sizing and adjustment. See [[engineering/bounded-ema-history]] for retention and verification.

## 2026-11-23 — Knowledge maintenance

Simplified both agent entrypoints and [[index|the index]], made navigation optional, and added [[goals|Goals]] for selected outcomes. Compacted [[sessions/current-checkpoint|checkpoint state]] and this log; retained full history and recovered deleted reference pages in the [archive](../../archive/history-compaction-2026-11-23/README.md). Repaired links and distinguished missing historical sources from current references. No project priorities were inferred or cancelled. Documentation and local link-checking changes only.

## 2026-11-23 — Snapshot tool and strategy packaging

Fractional-distribution work committed as `da3b5e28`; snapshot MCP as `6943c2ce`. Strategy verification: 156 focused tests; MCP: 167 offline tests plus a native-image response through the refreshed connection. Saved run `d7cfc05b-32d8-44d8-93b4-08a7ac9e0723` supplied the snapshot evidence; no new research run. See [[research/trading/opposite_bid_trend/opposite-bid-trend]] and [[ops/research-mcp-runbook]].

## 2026-11-18–20 — Scoring windows and Opposite Bid Trend

Explicit dates and Latest N now select scoring candles with preceding warmup; completed-candle cutoff and saved artifacts verified through cache-backed runs. Fresh-fetch half-open filtering subsequently repaired an inclusive provider boundary; existing cached unfinished candles remain separate. Commits and run IDs: [[engineering/backtest-date-windows]].

Candle Inventory became Opposite Bid Trend. Both variants received decision-target routing repairs and zero-signal flattening; ADX added fractional distribution. Fixed BPS cost floor, cap enforcement, and neutral/doji policy evolved through explicit decisions. Final recorded behavior and verification limits: [[research/trading/opposite_bid_trend/opposite-bid-trend]]. Earlier formulas and superseded routing remain only in historical evidence.

## 2026-11-12–17 — Sizing, indicator imports, and input handling

Elapsed unit snapshots implemented and accepted after independent reconstruction of saved-run decisions; subsequent caller cleanup recorded separately. [Sizing note and run IDs](../research/trading/sizing/sizing.md).

Indicator modules grouped by family; padded helpers, ADX, DPO, range/body/log-return features, and bounded-state contracts documented in [[engineering/bounded-ema-history]]. RSI/slope padding and uniform scaler input cleanup committed; transform-units/policy work deferred. [[projects/nan-handling-positioning-audit]].

## 2026-10-30–11-11 — Terminal, lifecycle planning, and testing

Terminal progressed to existing-path order submission/cancellation, stops, scale arrays, Close, and USD conversion. Percentage/MAX removed; metadata discovery unresolved. [[projects/trading-terminal-ui]].

Live startup/recovery separation remained a plan, with dedicated strategy accounts, explicit stop-and-flatten, and per-chunk review requirements; no lifecycle implementation was authorized by those notes. See the dated summary in [[sessions/current-checkpoint]] and the [archived lifecycle checkpoint](../../archive/history-compaction-2026-11-23/current-checkpoint.md#current-focus).

Backend test isolation accepted and merged locally; full-suite baseline failures retained in [[ops/backend-testing]]. Account-equity series and local migration verification: [[engineering/backtest-risk-measurement]].

## 2026-10-06–29 — Reset, engine exploration, and bounded state

Destin reset the research agenda on October 6. Engine V2 designs and implementation attempts followed; the core rewrite was removed on October 18. Historical plans do not activate replacement work. [[projects/backtest-engine-v2-plan]]. Bounded EMA retention, initialization, and sizing/volatility work: [[engineering/bounded-ema-history]].

## Before 2026-10-06 — Historical research and implementation

Older research, strategy retirement, Position Lab, risk-contract, and data-loader decisions remain in the [full log](../../archive/history-compaction-2026-11-23/session-change-log.md) and linked domain pages. The [October reset archive](../../archive/research-reset-2026-10-06/README.md) preserves the former agenda. Neither archive is an active backlog.

## Maintenance

Add one concise entry per material outcome, linking to evidence instead of copying progress reports. Keep this file under roughly 100 lines; archive older detail with a routing summary when needed. Preserve historical run IDs and limitations in the archive or domain page.
