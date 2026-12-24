# MM v05 Components 1–4 Offline Checkpoint Report

Status: in progress

Completed 2026-12-24 in sibling repository `mm_v05` (Rust `1.100.1`, edition `2024`, `cargo-deny 0.22.3`). Implements and peer-audits the Option A checkpoint-first vertical slice required by [[projects/mm-v05/mm-v05-planning-sequence#Checkpoint after component 4|the planning sequence]] across confirmed [[projects/mm-v05/margin_and_accounting/mm-v05-margin-and-accounting|Accounting Rev 0.4]], [[projects/mm-v05/event-engine/mm-v05-event-engine|Event Engine Rev 0.3]], [[projects/mm-v05/instrument-identity/mm-v05-instrument-identity|Instrument Identity Rev 0.3]] and [[projects/mm-v05/capture-and-storage/mm-v05-capture-and-storage|Capture and Storage Rev 0.3]]. **Component 4 → 5 gate passed; ready to begin Component 5 (Order book reconstruction and feed integrity).**

---

## 1. What ran and passed

Six deterministic Rust crates (`mm-types`, `mm-refdata`, `mm-accounting`, `mm-format`, `mm-engine`, `mm-sim`) built under `#![forbid(unsafe_code)]`, `clippy.toml` determinism bans (`HashMap`/`HashSet`, `SystemTime::now`, `Instant::now`, platform float transcendentals), `wildcard_enum_match_arm = "deny"`, and zero-ignore `deny.toml` (`openssl-sys` banned; pure integer `mm_types::NaiveDate` replacing `chrono`).

- **Integration checkpoint (`crates/mm-sim/tests/checkpoint_components_1_to_4.rs`):** Executed **II Fixture 16 / CS Fixture 8** end-to-end (`2026-03-10 14:59 CT` = `19:59 UTC` = `1_773_172_740_000_000_000 ns`, zero fees):
  - **Step 1 (`MMB1` write & readback):** Independent `BTC/USDT` (`InstrumentId(101)`, `e = 8`, `272 B` plain, Row 0 at `96`) and `CME ES` Dec 2026 (`InstrumentId(20089)`, `e = 0`, `432 B` plain, Row 0 at `96`, Row 1 `Mbo(action=None)` `F_LAST | F_BOUNDARY_ONLY` at `264`, `source_row_ordinal` at `276`, `record_flags = 0x201A` at `280`, `native_flags = 0x80` at `284`), exact 48 B `VersionRef` catalog entries, explicit `ExecutionContractBinding`s and `BuildProvenance` (`2026a`), verified across both `Codec::Zstd` and `Codec::None` with identical `canonical_payload_sha256`.
  - **Step 2 (Order & checkpoint):** Verified exact group order: BTC packet (`+3 ms`, observing `.001` lot) → rank-5 BTC lot update `.001 → .01` (`+4 ms`) → complete 2-row ES packet (`+4 ms`) → rank-6 timer (`+4 ms`, observing `.01` lot and both packets). Serialized `SimCheckpoint` via JSON immediately after Group 4 cleanup against an independent `RunManifest` trust anchor.
  - **Step 3–4 (Fills, duplicates, settlement & ledger):** Resolved scripted fill economics directly from pinned `InstrumentSpec` / `ExecutionContractBinding`; applied BTC buy `.01 @ 60,000` (`+5 ms`), ES buy `1 @ 100` (`+6 ms`), identical duplicates (`+7/+8 ms`, zero postings), `15:00 CT` `SettlementPricePublished(100.25)` (basis kept at `100`), scheduled `16:00 CT` CME close from `mm-refdata`, and `16:01 CT` `SettlementCycleFinalized`. Verified exact Entity 1 (`BTC +.01`, `AssetCostBasis +600`, `CashAvailable(USDT) +400`), Entity 2 (`ES +1`, `UnsettledVariation +12.50`, `VariationSettlementPnL -12.50`, carried basis `100.25`), per-unit zero-sum, zero cross-currency leakage, and physical-to-attribution parity.
  - **Step 5 (4-way equivalence, prefix invariance & 3-tier tamper matrix):** Confirmed bit-for-bit identical ordered trace and canonical digests across full run, fresh rerun, prefix + restored JSON `SimCheckpoint` suffix, and exact `MMJ1` replay (`replay_mmj1` from genesis and `+4 ms` checkpoint). Extended through `16:05 CT` post-scoring correction (committed at consuming `engine_seq = 12`) with 100% unchanged `0..16:01 CT` prefix. Passed Tiers A, B, and C including genuine full-reseal lying-header rejection (`ts_exch_ns extrema mismatch`).
- **Final workspace verification (all exit code `0`, zero warnings):**
  - `cargo fmt --all -- --check`: **PASS**
  - `cargo test --workspace` (`dev`): **180 passed, 0 failed** (`mm-types` 26, `mm-refdata` 33, `mm-accounting` 53, `mm-format` 27, `mm-engine` 23, `mm-sim` 18)
  - `cargo test --profile dst --workspace` (`dst`): **180 passed, 0 failed**
  - `cargo clippy --workspace --all-targets -- -D warnings`: **PASS** (`0` warnings)
  - `cargo deny check`: **PASS** (`advisories ok, bans ok, licenses ok, sources ok`, `0` ignores)

---

## 2. Independent peer code audit summary (Astra 6.3 `xhigh`)

Cross-model separation was maintained throughout: **Gemini Neon** authored all crates and fixes; **Astra 6.3 (`xhigh`)** performed three rounds of read-only sharded adversarial audits (compiling independent probes and Python wire/arithmetic oracles in isolated temp copies):

- **Verified rock-solid across all rounds:**
  - `mm-types`: **0 P0 / 0 P1**; 70,500+ exact Python arbitrary-precision wide-math checks, 205,821 ladder tick cases, 27,360 sig-fig cases, exact `NaiveDate` endpoints, 45-tuple economics, panic-free `CanonicalEncoder`.
  - `mm-format`: **0 P0**; byte-for-byte wire fidelity verified against an independent Python encoder, Castagnoli `CRC32C`, `L3 → L9` canonical digest invariance, exhaustive truncation and single-bit-flip recovery, `JournalContinuation` rotation anchors, and `VerificationState` skip-revocation latch.
  - `mm-accounting`: 48/48 golden tests verified with checkpoint restore + duplicate redelivery after *every single accepted event* (both live and simulated provenance).
  - `mm-refdata`: full 808-cut bitemporal matrix, 36/36 visibility-isolation checks on all read-only helpers, authenticated `IdentityRegistry` lineage & HWM transitions, separated `runtime_tables` vs. `snapshot_future_commits`.
- **Major defects caught and fixed across Rounds 1–3 + final 6 surgical P0 fixes:**
  - Correlated `OrderId` reservations on `pending_reductions` (preventing unrelated strategy fills from releasing another order's reduction reservation and flipping a halted account).
  - Preserved non-conflicting future preloaded calendar commits across live `ReferenceDataUpdate`s and validated immutable `ClearingScope` against `CanonicalBirthKey`.
  - Added per-`(instrument_id, clearing_cycle)` identity to `VariationCashSettled`, pinned `TradeBust` lineage targets, and latched `risk_halted_accounts` immediately on `UnresolvedForeign` / observed `TradeBust` ingestion.
  - Closed full `LedgerCheckpoint::canonical_digest()` coverage, backdated anchor ordering, historical futures confirmation basis preservation, consumer-side `BlockDictEntry` vs. `RefDataState` `MappingNotYetKnownToConsumer` gating, `MMJ1` pre-allocation cap guard, `u64::MAX` sequence exhaustion, and `EngineHook` identity binding.
- **Zero cross-component design contradictions** surfaced that would alter how Component 5 (`mm-book`) consumes events.

---

## 3. Parked fail-closed limits & complexity budget (before Phase 3 / live)

Per founder direction (2026-12-24), we stopped open-ended adversarial loops after closing all load-bearing P0s and applied an explicit **Fail-Closed > Clever** complexity budget. The canonical running ledger of all fail-closed boundaries and parked edge cases now lives inside the code repo at `mm_v05/KNOWN_LIMITS.md`. Summary of parked items from Astra Round 3 (revisit only before enabling the affected live workflow):

- **`mm-refdata`:** Pre-announced economic mutations delivered while flat activating silently after exposure opens (`R2-04` subcase); gap-assisted or empty-evidence stale revision replay (`R2-06` subcase); insertion-order sensitivity during atomic rename replay; same-ID overlapping alias encoding differences; same-currency `unit_conversion` scaling in notional checks; synthetic two-route `TradingSpec` matrix.
- **`mm-accounting`:** Overlapping `D`/`D+1` futures cycle barrier interacting with an intervening cross-asset BNB fee disposal; arrival-order edge between observed valued fill-attached fee and a separate report; incremental fill revisions overwriting prior estimated accrual reversals; dependent replay across already-swept obligations after settlement price revision or settled equity bust; fractional derivative close double-rounding; near-zero-NAV drawdown re-deposit unit drift; resealed internal checkpoint basis/committed-group checks.
- **`mm-format`:** MBP `FullImage` containing `RemoveByPriorIndex` ops; delayed-predecessor `2,1,3` cross-block timestamp regression; quantity-unit catalog injectivity; multi-record DBN `F_LAST` expansion run verification; O(N²) reverse feed-symbol scan on bulk catalog decode.
- **`mm-engine` / `mm-sim` / Fixture 16:** Complete 48 B `VersionRef` propagation into `MarketPacketInput`; hot-add feed fencing immediately on mapping install; two-stage DBN snapshot spanning two groups; multi-expansion MBO dedup discriminator; per-scope `MarketStatus` clearing; durable Rank-2 venue calendar state across later arrivals; requiring explicit non-`"noop"` `EngineHook::hook_id`; nested `ReferenceDataUpdate` byte accounting in queue budget; additional Fixture 16 literal oracle fields.
- **Intentionally deferred under Option A:** `mm_py` PyO3/Arrow parity suite & stage-separated benchmarks (CS §§9, 11); live `mm-capture` / `.raw.zst` / `.dbn.zst` + sidecar / `.tape.mmt` / `mm-rebuild-mmb` / `MMJ1` compaction (Phase 1); remaining specialized fixtures (options delayed CIL, corporate actions, futures rolls, regional budget leases); external IBKR / Databento / CME qualification.

### Operating discipline locked in for Components 5–10

1. **Lean, concrete specs** targeting actual initial venues (Hyperliquid, Binance, Databento, IBKR).
2. **Fail-closed on exotic (<0.1%) edge cases** (`Err` + halt + raw-byte retention) instead of building multi-thousand-line auto-repair engines.
3. **Hard 1-audit cap per milestone:** Build → one targeted Astra review → fix concrete P0s → advance toward real market data capture, backtests, and live P&L.
