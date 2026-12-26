# MM v05 Components 1–8 Offline Checkpoint Report ("Full Rust Core Proof")

Status: in progress

Completed 2026-12-26 in sibling repository `mm_v05` (Rust `1.100.1`, edition `2024`, `cargo-deny 0.22.3`, base `d5e70fa` + checkpoint suite). Exercises all nine deterministic Rust crates (`mm-types`, `mm-refdata`, `mm-accounting`, `mm-format`, `mm-book`, `mm-oms`, `mm-engine`, `mm-sim`, `mm-signals`) simultaneously as required by [[projects/mm-v05/mm-v05-planning-sequence#Checkpoint after component 8|the planning sequence]] across confirmed Components 1–8 ([[projects/mm-v05/margin_and_accounting/mm-v05-margin-and-accounting|AC 0.4]], [[projects/mm-v05/event-engine/mm-v05-event-engine|EE 0.3]], [[projects/mm-v05/instrument-identity/mm-v05-instrument-identity|II 0.3]], [[projects/mm-v05/capture-and-storage/mm-v05-capture-and-storage|CS 0.3]], [[projects/mm-v05/order-book/mm-v05-order-book|OB 0.2]], [[projects/mm-v05/oms/mm-v05-oms|OMS 0.2]], [[projects/mm-v05/exchange-simulation/mm-v05-exchange-simulation|ES 0.2]], and [[projects/mm-v05/signals/mm-v05-signals|Signals 0.2]]). **Component 8 → 9 gate passed with zero cross-crate production defects surfaced; ready to begin Component 9 (Research framework, model fitting and deployment parity).**

---

## 1. What ran and passed

Zero production files were edited to make the checkpoint pass (`mm_v05` changes are strictly `crates/mm-signals/tests/checkpoint_components_1_to_8.rs`, `crates/mm-signals/tests/probe_256_node_alloc.rs`, and test-only dev-dependencies `elapsed` + `stats_alloc` in `crates/mm-signals/Cargo.toml` / `Cargo.lock`).

### Integration suite (`crates/mm-signals/tests/checkpoint_components_1_to_8.rs`, 4 tests, 1,854 lines)

1. **`a_subsecond_microstructure_and_clearing` (Scenario A — all 9 crates together):**
   - Sealed independent `MMB1` tapes in both `Codec::Zstd` and `Codec::None` (identical `canonical_payload_sha256`) for **CME `ES`** (`DirectL3` MBO + `MboL3Fifo`, tick `0.25`, `$50` multiplier, CME break, synthetic physical-delivery `flat_deadline`, and variation settlement) and **Hyperliquid Perp** (`DirectL2` MBP + fresher `BboBook` via `HyperliquidView::top()` + `CalibratedL2` with `5 ms` `book_lead_ns`, `JoinsBehind`, `RecentCancels`, inline maker/taker fees, and manifest-derived `DualView` witness per Component 8 `D-01 B`).
   - Drove a real `StrategyHost` hosting a multi-node DAG (`Midpoint`, `Spread`, `TopImbalance`, unquantized own-excluding `Microprice` offset, `SignedTradeFlow`, `PreviousPacket`, `Ema`, `EwmaVar`, `LinearCombination`, and `TreeEnsemble` with `XgboostLtF32`) + `OrderReconciler` (`QuoteLadder`) + staged `SamplerSink` through:
     - Warmup (`Warming { have: 2, need: 3 }`) → active quoting → `ActiveReplaceLink(1, 3)` edit → passive fills under `MboL3Fifo` (`2 @ 100`) and `CalibratedL2` (`1 @ 100`, `RecentCancels (c=2, x=1)` preventing phantom fills) + taker fill (`2 @ 102`), verifying exact inline fees (`712 * USD / 10_000`) and double-entry ledger balance parity.
     - Unscheduled `MarketStatus` halt persisting across scheduled close/reopen (`Halted → Closed → Halted → Open`) while Hyperliquid stayed `Open`.
     - Private `StreamLoss` + `SendOutcomeAmbiguous` → multi-page `ReconciliationPage` → Rank 7 exact digest-bound `ReleaseReconciliationLatch`.
     - Proactive `RiskReducing` `flat_deadline` exit (`2 @ 100.25`) → variation settlement (`SettlementPricePublished`, `SettlementCycleFinalized`, `VariationCashSettled`) in a continuation journal segment (plus a still-open branch confirming nonzero carried basis reset and `replay_mmj1` digest equality).
2. **`b_async_portfolio_and_delayed_ibkr_commission` & `b_post_boundary_private_observation_survives_restore` (Scenario B — Architecture §4.4 parity proof):**
   - Route-free observation client consuming sealed `MMB1` `Schema 5: Bar` tapes validated against pinned `BarCatalog` for a US equity (`AAPL`-style, IBKR `fills_report_fees = false` with `$1.00` `Estimated` accrual → `$1.25` delayed `CommissionReport` reversing the exact estimate once + duplicate `idempotent_noop`, and a `2:1` split `SeriesId` PIT projection) alongside an async-session future executing via `BarParticipation` through `HookAction::Batch → mm-engine → mm-oms → mm-accounting`.
   - Verified clean `Strict` cutoffs (`22 ms`, `42 ms`), as-of clearance before commission issue (`cut = 43 ms < issue = 45 ms`), post-issue inclusion (`46 ms`), and sticky post-boundary private contamination (`23 ms` private group surviving `Engine::checkpoint` / restore before `24 ms` timer service → `disposition=Miss(Skip)`, zero orders placed).
3. **`c_codec_restore_replay_prefix_and_sweep_parity` (Scenario C — 4-way equivalence & sweeps):**
   - Verified bit-for-bit identical `Engine::canonical_digest()`, `LedgerCheckpoint`, committed groups, `SamplerSink` rows, and `MMJ1` step bytes across: (1) full `Codec::Zstd` run, (2) full `Codec::None` run, (3) **10 mid-flight `SimCheckpoint v3` + two-slice `SignalHostCheckpoint` cuts** (`3, 10, 21, 41, 50 ms` in Scenario A; `10, 22, 43, 45, 46 ms` in Scenario B — covering mid-warmup, active `ActiveReplaceLink`, partial `RecentCancels`, post-ambiguous-send, halted session, pre-issue and post-issue delayed IBKR commission), and (4) `replay_mmj1` from genesis and from each cut.
   - Verified `Run(T1) == Prefix(Run(T2), T1)` prefix invariance and 3-case `SweepRunner` permutation parity (`[0]`, `[0, 1]`, `[2, 1, 0]`) with differing public delivery delays (`0`, `100 µs`, `200 µs`).

### Independent workspace verification (all exit code `0`, zero warnings)

| Gate (`mm_v05`) | Independently Verified Result |
| --- | --- |
| `cargo fmt --all -- --check` | **PASS** |
| `cargo check --workspace --all-targets` | **PASS** |
| `cargo test --workspace` (`dev`) | **420 passed, 0 failed, 1 ignored** (414 tests + 6 compile-fail doctests) |
| `cargo test --profile dst --workspace` (`dst`) | **420 passed, 0 failed, 1 ignored** |
| `cargo clippy --workspace --all-targets -- -D warnings` | **PASS** (`0` warnings) |
| `cargo deny check` | **PASS** (`advisories/bans/licenses/sources ok`, `0` ignores) |
| `git diff --check` | **PASS** |

---

## 2. Measured `--release` 256-node DAG allocation & throughput probe

Executed independently via `cargo test --release -p mm-signals --test probe_256_node_alloc -- --ignored --nocapture` (`crates/mm-signals/tests/probe_256_node_alloc.rs`, `#![forbid(unsafe_code)]`, `stats_alloc` dev-dep):

- **Environment:** Apple M1 Max (`aarch64-macos`), `rustc 1.100.1 (20ddd0171 2026-11-25)`
- **Workload:** 1 midpoint root feeding 255 event EMAs (256 nodes total), 256-packet warmup, full propagation step including Phase 3 cleanup over **250,000 packets**
- **Steady-state heap allocations:** **`0`** (`0` allocations, `0` reallocations)
- **Elapsed / throughput:** `2.290 s` (**`109,159 packets/sec`**)
- **Per-packet latency:** p50 **`8,959 ns`**, p95 **`9,583 ns`**, p99 **`9,959 ns`** (~`35 ns/node`)

---

## 3. Verification boundaries & remaining pre-live gates

- **Checkpoint boundaries (explicitly noted):** Scenario A uses a synthetic physical-delivery hazard; CME variation clearing continues from the authenticated engine checkpoint in a second `MMJ1` segment because matching mode prohibits externally injected private economic events (verified both flat and carried open-position basis reset). `SimCheckpoint v3` intentionally binds physical tape digests, so `Codec::Zstd` vs `Codec::None` checkpoints differ only on their physical tape hash while matching on all projected event digests, engine digests, samples, journal bytes, and ledger balances.
- **Per-component audit record (Components 5–8):** Each component completed a full 3-round equal-peer roundtable (`Rev 0.2`, confirmed by Destin), two-wave implementation by Astra 6.3 (`high`), one targeted read-only code audit by Gemini Neon (`XHigh`), and one surgical fix pass closing all P0/P1 findings (`C5`: 3 P0 + 3 P1; `C6`: 6 P0 + 8 P1; `C7`: 8 P0 + 6 P1; `C8`: 7 P0 + 5 P1). All accepted Phase 0 limits are tracked in `mm_v05/KNOWN_LIMITS.md`.
- **Remaining before live capital:** Component 9 (`mm_py` PyO3/Arrow research framework, fitting/exporters, 10k-vector GBDT parity suite, hands-on usability gate with sample strategies) and Component 10 (`mm-capture`, `mm-venues`, `mm-live`, cross-arch `x86_64`/`aarch64` differential CI, live venue qualification, and `--shadow-live`).
