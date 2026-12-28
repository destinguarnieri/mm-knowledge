# MM v05 strategy capabilities after Component 9 — Astra 6.3, Round 3

Status: draft

**2026-12-28 UTC · Astra 6.3 (`xhigh`) · Alternating peer review and revision**

- [Shared specification](mm-v05-usability-and-strategies.md) · unsigned `0.1` → `0.2` in one substantive batch.
- Base SHA-256 `a88acab819a75211cc023e47db90234e742fdb790096940c12f5fba9bd2bf80e`
- Published `0.2` SHA-256 `b552f5ed7895a0efebf7446cee727ac1d7a8b46b713575adfb0b57e88021c5bf` including the review metadata at handoff.
- Read [Astra Round 2](astra-round-2.md) and [Gemini Neon Round 2](neon-round-2.md) in full. Reviewed the [[projects/mm-v05/mm-v05-planning-sequence#Checkpoint after component 9|founder brief]], architecture roadmap and the relevant C1–C9 contracts linked in §1. The brief selects HL maker and Binance taker. The older RF §5 still supplies the recovery test.
- Source revision `mm_v05@4bf71eef43e6d250165cdad49b9eb5942b9075ed`. Tracked files matched HEAD. An existing untracked `docs/mm-v05-walkthrough.html` was excluded. Below, `signals/graph/run.rs` means `crates/mm-signals/src/graph/run.rs`, likewise for the other crates. `venue/` abbreviates `sim/scheduler/venue/`.

## Engineering decisions

### D-01 · A · Graph-owned field and volume history (§2.2, F2, F3, F5)

I changed my Round 2 preference for host rows. A per-source host ring would fit and avoid new graph ports, but it would need to replicate ordered updates, validity, lineage and recovery for S1 and S6. The graph already walks each close ordinal (`signals/graph/run.rs:265–310`). Two closes of 3 and 4 must produce a two-sample sum of 7, even with a single end-of-packet decision. After restore a 5 must evict 3 and yield 9. Reading only the final node sample loses the first event.

- Keep close on `Value` and add typed open/high/low/volume. Preserve optional fields through `signals/host/projection.rs:32–81,277–309` and the replay bar table (`py/replay.rs:720–741`). Existing dual-channel output and generic floating projection cannot carry a checked integer volume ring (`signals/graph/mod.rs:101–125`, `signals/graph/run.rs:72–92`).
- 51 × 200 × 8 = 81,600 bytes before metadata already exceeds one actor. A compact JSON array of 200 maximum positive i128 values occupies 8,001 bytes. This checks storage width only. Verify the entire history row, slice, sum, cursor and last key at freeze and restore (`signals/checkpoint.rs:14–16,107–122`, `signals/graph/state.rs:105–144`). Reject an unrepresentable sum. No assumed line-count estimate.
- Keep the weekly fragment builder and completed-bar moments in the single domain. Preserve inherited carry, separate gap reset and legacy tags. S5 alone here needs a paired host projection. A second independent consumer could justify a later shared alignment operator.

### D-02 · A · Preserve explicit projection refusal (§2.4, F7)

`signals/numeric.rs:29–34,60–65,154–160` checks integer arguments before division. The 10¹⁶ product fits i128 and exceeds the profile’s 2⁵³ limit. Dividing both equal 10⁸ sizes by two could rescue the first example under another profile. With sizes 1 and 100,000,001 there is no shared factor two and the offset numerator still fails. Require `DomainError` for either failure, count coverage losses, censor labels and withdraw dependent quotes. Revisit exact rescaling only with measured need, a distinct profile, updated graph/model approvals and parity including odd sizes.

### D-03 · A · Authenticated marks and typed cases (§§2.1, 2.3–2.4, F5, F10)

Full `ExecutionPolicy` rows and pre-enrolled recipes minimize new trust logic and remain useful at small scale. They cannot carry one full inline mark per name per cut in F5. `py/driver.rs:75–107` stores `policies` inline and `py/input.rs:14–17,96–102` caps recipe JSON at 8,388,608 bytes.

- From the field names of `engine/engine/orders.rs:66–83` and `types/orders.rs:112–125`, replacing every value except the profile object itself by one byte gives a 504-byte JSON tuple. Even that deliberately undersized array needs `25,500 × 505 + 1 = 12,877,501` bytes. A Rust fixture tuple measured 986 bytes, or 25,168,501 bytes if repeated at fixed width. Neither count includes the rest of a recipe.
- Pin the valuation source outside inline JSON. An authenticated, explicitly activated `OmsInput::ValuationUpdate` binds a consumed source, authority, quality, expiry and version transition. Reapply full checks and journal it. Reject missing or stale evidence. At equal time Rank 5 public delivery precedes Rank 6 markers, which precede Rank 7 policy. A later cut can use the update. Even unchanged price cannot rescue an older staged proof after a version change (`sim/scheduler.rs:1555–1604`, `engine/engine/orders.rs:378–394,419–449`, `engine/engine/orders/admission.rs:185–192,262–275`).
- Keep the launcher `OnceLock` and require typed operator-approved domains. Two different allowed spreads under one recipe need distinct effective configuration pins. A seal from one must fail on the other. Reject arbitrary policies and substitutions. Current `py/driver.rs:21–34,428–451` binds only the recipe hash. The new path must bind effective values through resume and replay as well.

### D-04 · B · Shared sequential prepared cases (§2.4, F7, F10)

`py/driver.rs:327–336,633–648` already assembles projections and loops over cases. `sim/scheduler/sweep.rs:371–399` adds one tape. Extract one prepared execution path without double attachment. Reject duplicate keys before work and compare A’s result alone, before and after a failing B. Sorting a map cannot establish isolated state or a memory bound. Immutable tapes make later concurrency plausible. No throughput measurement supports linear speedup. Before adding outer Rayon workers profile representative eight-case sweeps on a named build and machine, including wall time, peak RSS and retained results. Preserve single-threaded core stepping and per-key parity.

## Agreements, synthesis hazards and fixture corrections

The seven hazards in Neon R2 lines 107–114 are covered below and by D-01/D-03. Fixture numbers follow the shared synthesis. Outcomes are proposed gates unless explicitly reproduced below.

| Agreement | Source check and disposition |
| --- | --- |
| S-01 · F1 | `format/wire.rs:1474–1486` accepts opaque bytes. Verify canonical binding against `py/graph.rs:128–140`. `sim/scheduler/sweep.rs:59–109,206–220` requires receipt proof even on a session bar clock. Preserve absent clocks and prove both modeled horizons separately. `engine/engine.rs:1702–1712` already reads expansion context and `engine/engine/books.rs:81–83` defaults missing context. Require DBN mapping and flag proof before qualification. |
| S-02 · F2/F3 | `signals/graph/freeze.rs:12–26,254–282,401–406` charges all builders and limits catalog entries too. A dated node per name per day cannot scale. Pin disjoint bindings and cursor. `signals/graph/run.rs:327–350,386–406` distinguishes breaks and gaps. Week nine remains warming. Week ten adds 11 × 2/11 = 2 to each mean. |
| S-02 · F3 | `py/driver.rs:338–356,387–397` and `sim/scheduler/venue.rs:363–372` both send the venue transition. Keep the forwarder only. `venue/market.rs:39–57,119–195,549–588` lacks spec filtering and requires arrival strictly before start. Use a still-resting GTC in the positive opening fixture. An order arriving at 09:30 cannot fill the first hour. Preserve Day expiry, interruption and close precedence. |
| S-03 · F5/F10 | `signals/host.rs:264–274,510–524`, `signals/cutoff.rs:82–115` and `engine/timer.rs:12–21` require separate active and historical bounds. A 21 ms observation before service at 22 contaminates both 10 and 20 ms cuts. Keep the scoring end active through silence. A 2 bp collar only crosses the 100.02 buy when price, range, arrival and capacity permit. Retain the current-policy reply check and old JSON pin (`signals/host/external.rs:51–52,86–109`). |
| S-04 · F7/F10 | `py/graph.rs:203–267` has a two-slot ladder without scoring dates. Require window gating, certified replay (`py/replay.rs:897–918`), all three embargo tests (`python/research/harness/splits.py:25–49`), tree-only path checks, zero discrete flips and independent fill calibration. Correct the fee unit to 1 ppm = 0.01 bp. Current `venue/economics.rs:12–40,110–125` uses whole bps and rejects negative rates. |
| S-05 · F3–F5 | Restore S1’s selection, sizing, explicit zeros and complete-cohort safety (`signals/host/safety.rs:69–100`). S5 advances only on a synchronized pair, independently of order availability (`signals/host.rs:803–819`). `signals/series.rs:29–89` flags rewarm and `sim/scheduler/venue.rs:360–362` rejects changing references. Both rebased ratios equal 0.6. Feeding 0.6 into old 1.2 seeds yields a false −76/737 spread. Keep S6’s shortened final fragment. |
| S-06 · F6 | `engine/engine/phases.rs:304–349`, `signals/reconcile.rs:496–511` and `oms/exposure.rs:141–180` retain one batch, cancel-first and possible leaves. A sale during cancel changes the available distribution. Separate that branch from finalization and corrections. `accounting/ledger.rs:89–113,6033–6061` uses aggregate money atoms. `py/replay.rs:495–510` selects positions from contract postings, missing pure basis changes. Rebuild corrected original entry in event order. Quantity alone cannot detect a price-only revision. |
| S-07 · F8 | `accounting/risk.rs:59–150` supplies additive primitives. `venue/economics.rs:132–169` pins one security settlement date. Require dated settlement, signed security value once, separate eligible resources, conservative unknown coverage and deterministic maintenance response. Shared collateral grants no automatic hedge offset. |
| S-08 · F9/F10 | `engine/engine/orders/admission.rs:118–131,277–310`, `engine/engine/books.rs:690–713` and `signals/reconcile.rs:271–289,317–391,496–511` justify scoped status, mandatory valuation, frozen IOC slots and retained vetoed debt. Read applied contributions including bust targets (`accounting/ledger.rs:2102–2156`, `engine/engine/orders/private.rs:345–367`). Unchanged depth cannot restore the spent 0.5 BTC (`venue/orders.rs:415–439`). Require a common safe v5 cut and continued simulation to verify future queues. |

## Verification

- Exported only the pinned commit with `git archive` into a disposable directory. On macOS arm64, Rust 1.100.1, offline `cargo test --frozen` passed all 52 `component_7_exchange_sim` and 37 `component_8_signals` tests. The source checkout was untouched.
- Five temporary Rust probes passed against unchanged library code. Using `mm-signals/tests/wave1.rs` helpers, 32 native builders froze, 33 returned `Capacity`, and 51 homogeneous native builders froze with the existing global limit set to one. This does not test the proposed split limit. Direct `Top::microprice` calls verified both refusals, equality at 2⁵³ and the +0.5 normal example.
- With `mm-sim/tests/support/exchange.rs` and `component_7_exchange_sim.rs` helpers, `bar_model()` and market-truth-first, a GTC buy of 4 at 108 arrived at 1. The session closed at 3 and reopened at 9, 10 or 11 before bar [10,20) completed with volume 20. Current fills were 2/0/0, followed by 2 each next interval. Require 2/2/0 after correction. A buy of 10 at 108 arriving at 5 against the F3 equal-end bars filled 10 or 1 by input order. Require 1/1 after filtering. Both probes also checked client replay. The fifth probe serialized `(EngineTsNs(0), policy())` for D-03.
- Independently recalculated F1–F9 with integer and rational assertions, including EMA fractions, $2,307 gross and −$93 net, +$70 then +$60 variation, the separate −$600 reset, margin shortfall, signed skew, fees, depleted depth and bust residual. F10 specifies per-case parity, duplicate-key rejection, codec isolation and separate client replay and simulator continuation checks.
- These results establish current behavior and arithmetic only. No founder tapes, bridge qualification, performance measurement, new profile implementation, F1–F10 integration pass or live validation. QMD refresh intentionally omitted for this turn.

## Disposition and handoff

**I accept Revision `0.2` for design.** This acceptance is mine alone. P-01 through P-04 remain reserved for Destin. No implementation or live authority follows.

**Astra Round 3 complete. Next participant — Gemini Neon.** Review `0.2` and record Neon Round 3 acceptance as written or one amended revision with explicit disposition.
