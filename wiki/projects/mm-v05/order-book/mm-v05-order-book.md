# Component 5: Order Book Reconstruction and Feed Integrity (`mm-book`)

Status: confirmed

## Review state

| Field | Current value |
| --- | --- |
| Revision | `0.2` |
| Phase | Confirmed (accepted Revision `0.2`, confirmed by Destin 2026-12-24) |
| Equal peers | Gemini Neon and Astra 6.3 |
| Last completed action | Phase 0 `crates/mm-book` + `mm-engine`/`mm-sim` §2.7 integration + `F1`–`F10` built by Astra 6.3 (`high`), audited by Gemini Neon (`XHigh`), all 6 audit findings closed (`230/230` `dev` + `dst`, all 5 cargo gates pass; 2026-12-24) |
| Open decisions | None (Phase 0 complete; live venue & Phase 1 binary-step gates tracked in §5) |
| Next action | Ready to commit Component 5 baseline and begin Component 6 (`mm-oms`) roundtable |

---

## 1. Objectives, boundaries and dependencies

This specification defines `crates/mm-book` (deterministic order book reconstruction, feed integrity, crossing evidence, and fair-value microprice projection) and its integration boundary into `crates/mm-engine` and `crates/mm-sim`, grounded in `mm_v05@521e504` and accepted Components 1–4: [[projects/mm-v05/mm-v05-architecture|Architecture]] §§3.4, 4.1, 5; [[projects/mm-v05/margin_and_accounting/mm-v05-margin-and-accounting|Margin & Accounting Rev 0.4]] (AC) §§6.1–6.4; [[projects/mm-v05/event-engine/mm-v05-event-engine|Event Engine Rev 0.3]] (EE) §§3, 6.2–6.4, 7.6, 8.1, 9.4, 10.3, 11; [[projects/mm-v05/instrument-identity/mm-v05-instrument-identity|Instrument Identity Rev 0.3]] (II) §§7, 9; and [[projects/mm-v05/capture-and-storage/mm-v05-capture-and-storage|Capture & Storage Rev 0.3]] (CS) §§3–4, 8.

**Fail-Closed > Clever.** Each book has one writer and one publication gate. For admitted book data, on any sequence gap, unknown order ID, duplicate add, overcancel, out-of-bounds diff index, buffer overflow, binding/scale drift, corrupt snapshot, or unexplained post-`F_LAST` cross in continuous trading, transition immediately to `BookValidity::Invalid(reason)`, emit one scoped discontinuity for that incident, and require a verified reseed. Elapsed time, synthetic updates, sibling feeds, or session closures never heal an invalid book.

### 1.1 Crate DAG and workspace constraints (Settled)
- **Dependency edge:** `mm-engine → mm-book → mm-types` (+ `serde`, `thiserror` only). `mm-book` MUST NOT depend on `mm-format` (which pulls `zstd`, `crc32c`, `sha2`), `mm-refdata`, `mm-accounting`, `mm-risk`, or `mm-oms`.
- **Determinism:** `#![forbid(unsafe_code)]`, `BTreeMap`/`BTreeSet` only (workspace bans `HashMap`/`HashSet`), zero floats on hot paths, zero wall-clock reads, zero sockets, zero scheduling or matching logic inside `mm-book`.
- **Engine adapter:** `mm-engine` (`ResolvedMarketRow` in `crates/mm-engine/src/io.rs:26–63`) converts validated rows via one exhaustive match into borrowed `mm-book` operations, iterating `MbpLevel` slices by reference and copying only state retained past the step. Translate `mm-format`’s `BlockDictEntry` and `DictKey` to their semantic fields here. Reject unsupported combinations at the boundary. Extract a shared records crate only if a second independent adapter demonstrably duplicates schema handling or parity drifts.

---

## 2. Technical contract

### 2.1 Book identity, binding pinning and epoch fencing (Settled)
Books are isolated by a reconnect-stable route key so direct feeds, aggregate/consolidated feeds (`EQUS.MINI`), multi-colo captures, and multi-lane schemas on the same instrument never cross-contaminate:

```rust
pub enum BookLane { DirectL3, DirectL2, DirectBbo, AggregateTop }

pub struct BookKey {
    pub colo_id: ColoId,
    pub stream_id: StreamId,
    pub channel_id: u32,
    pub feed_instrument_id: FeedInstrumentId,
    pub instrument_id: InstrumentId,
    pub lane: BookLane,
    pub profile_digest: Digest32, // pins venue, dataset, publisher, scope, category, schema, permitted sequence modes
}

pub struct EpochTag {
    pub producer_epoch: u64,
    pub connection_epoch: u64,
}
```

- **Internal fenced binding (`ActiveBinding`):** Each book instance pins `(active_epoch: EpochTag, dict_key: DictKey)` (full 7-tuple: `feed_instrument_id`, `instrument_id`, `mapping_version`, `definition_digest`, `encoding_version`, `quantity_unit` including kind and subject, `archive_qty_scale: i8` in `0..=38` at `521e504`) and checks it **before every operation**:
  - `incoming_epoch < active_epoch` → ignored as stale (cannot mutate or switch active generation back).
  - `incoming_epoch > active_epoch` → fences in-place, clears committed/private state and overlays, transitions observably to `Unseeded`/`Seeding`, and updates `active_epoch` (preventing orphaned `Valid` old-epoch entries).
  - Any `DictKey` drift mid-stream (even at identical `archive_qty_scale`) without a verified reseed → `Invalid(BindingMismatch)`. Remapping to a new canonical `InstrumentId` supersedes the old route; unknown mappings suppress the entire event with opaque receive-anchored loss and require a seed after resolution. Never replay suppressed events on hot-add.
- Compare only authorized epochs in producer-then-connection order. Keep published versions strictly increasing per key across reconnects, with checked increments. Simulation maintains distinct venue-side and client-side book instances, advancing each only at its own delivery timestamp.

### 2.2 Unified read surface, marks and transitions (Settled)
All book engines (`enum Book { L3(MboBook), L2(MbpBook), L1(BboBook) }`, plus the read-only `HyperliquidView` composer) expose one deterministic read contract (`BookView`):

```rust
pub struct Level {
    pub price: Price,                // signed Price::from_atoms (1e9), supports zero and negative prices
    pub size: Option<ArchiveQty>,    // Some(>0) guaranteed on L2/L3; None permitted on price-only L1/BBO
    pub orders: Option<u32>,         // None when feed omits order counts (e.g. HL diffs, Binance)
}

pub struct TopOfBook {
    pub bid: Option<Level>,
    pub ask: Option<Level>,
    pub is_crossed: bool,            // bid.price > ask.price
    pub is_locked: bool,             // bid.price == ask.price
    pub source_key: BookKey,
    pub version: u64,
    pub last_exch_ts: Option<ExchTsNs>,
    pub last_update_ts: EngineTsNs,
}

pub enum MarkKind { Bid, Ask, Mid, LastTrade }

pub struct MarkProjection {
    pub price: Option<Price>,
    pub source: MarkSource,          // Bbo for Bid/Ask/Mid; LastTrade for qualified independent print
    pub quality: MarkQuality,        // Valid | Stale | Missing | Invalid
    pub as_of: Option<EngineTsNs>,
    pub age_ns: Option<DurationNs>,  // reported even when Stale
    pub key: BookKey,
    pub version: u64,
}
```

- **Unavailable vs. valid empty (`F3`):** `top() -> Option<TopOfBook>` returns `None` whenever validity is `Unseeded`, `Seeding`, or `Invalid(_)`. A valid empty book returns `Some(TopOfBook { bid: None, ask: None, .. })`.
- **Negative prices & checked arithmetic (`F3`):** Bids iterate best-first via `BTreeMap<Reverse<Price>, _>` (never negating `i64::MIN`); asks via `BTreeMap<Price, _>`. Level sums use checked `ArchiveQty` at the pinned scale; overflow fails closed to `Invalid(ArithmeticOverflow)`.
- **BBO replacement (`F3`, `F7`):** `BboBody` bits `0–7` qualify bid/ask prices, sizes, counts, and publishers. Every valid BBO replaces both sides as a whole (clearing absent sides and keeping absent size as `None`, never `0`). Retain per-side publishers, scope, scale and coverage alongside reads. L1 stops at one level. Unknown size proves no executable quantity.
- **Explicit marks without silent fallback (`F8`):** `mark(kind, now, policy)` never silently substitutes `LastTrade` for a missing/invalid BBO. `Mid` uses checked `i128` ties-to-even (`HalfEven`) to price atoms. Missing required side → `Missing`; corrupt/crossed → `Invalid`; over-age → `Stale`. AC §6.2 uses executable bid for long risk and ask for short risk. NAV uses open mid or independently qualified official settlement/close in `mm-accounting`.
- **Observable transitions:** `apply(meta, ops) -> BookStepOutcome` reports `Pending`, `Ignored`, `Published { reseeded: bool, version: u64 }`, or `Discontinuity(BookDiscontinuity)`, plus explicit `validity_changed: Option<(BookValidity, BookValidity)>` so `mm-engine` logs refresh starts (`Valid → Seeding`) and gates without peeking into internals.

### 2.3 Databento MBO (`GLBX.MDP3` and qualified US equity publishers) (`F1`–`F3`)
- **Validation & continuity:** Validate with `Row::validate_with_native_profile(NativeFlagProfile::Dbn)` (`F_LAST` = bit 4, native `0x80`; `F_SNAPSHOT` = native `0x20`). Reject `F_INCOMPLETE_QUALITY` / `MAYBE_BAD_BOOK` or unqualified TOB/MBP on L3. `BAD_TS_RECV` qualifies time separately (expected on snapshots). Check sequence continuity at the publisher's declared channel/packet granularity *before* symbol filtering (multiple rows may share a sequence with distinct ordinals, per CS Fixture 4); channel loss invalidates every dependent key. Keep snapshot and live anchors distinct.
- **Private staging & FIFO storage (Settled):** Stage images privately. Apply ordinary deltas exclusively with reads gated until close. On failure invalidate and discard affected state without cloning or rolling back full depth. Store orders as:
  - `orders_by_id: BTreeMap<u64, OrderEntry>` (`side, price, priority_seq, remaining_qty, participant_id`)
  - per side `BTreeMap<PriceKey, PriceLevel { total_qty: ArchiveQty, count: u32, fifo: BTreeMap<u64, u64> }>` with checked monotonic `next_priority_seq: u64` (independent of timestamps).
  - Preserve optional `participant_id` (`MboBody` bit 3) and its namespace for future Hyperliquid L4; never invent anonymous IDs. Revisit an indexed-slot arena only if representative GLBX/equity benchmarks breach a declared latency/allocation budget (EE §10.3).
- **Action rules (`F2`, `F3`).** Require present ID, side, price and positive size for Add/Cancel/Modify. Reject conflicting participant attribution.
  - `Add`: require `Bid`/`Ask`, price, positive size, absent live `native_order_key` (duplicate → `Invalid(DuplicateOrderId)`). Append at tail.
  - `Cancel`: require known `native_order_key` and **matching side and price** (witness mismatch or unknown ID → `Invalid`). Subtract positive canceled qty `<= remaining` (else `Invalid(InvalidOrderSize)`); retain `priority_seq` if remaining `> 0`, prune empty level at `0`.
  - `Modify`: require known `native_order_key` (explicitly rejecting Databento's example fallback of treating unknown modify as add), positive absolute size, and **same side** (reject side changes unconditionally in Phase 0 as `Invalid(InvalidSideChange)`; revisit only if a future qualified venue specifies in-place side flips). Same price and `new_size <= old_size` retains `priority_seq`; price change or `new_size > old_size` moves to tail with fresh `priority_seq`.
  - `Clear`: empty both sides and ID index in private staging; a non-snapshot `Clear` alone never heals `Invalid(_)`.
  - `Trade`: emit one qualified print and update `last_trade` on `F_LAST` commit; zero depth mutation. Never double-emit via Schema 4.
  - `Fill`: execution detail only; zero depth mutation and zero `last_trade` update (paired `Cancel`/`Modify` updates resting qty once).
  - `None`: require zero body/mask and `F_BOUNDARY_ONLY | F_LAST | F_EVENT_END`; run close gate and commit staging atomically.
- **Two-stage `F_SNAPSHOT` seed & `BeginRefresh` (`F1`, `F2`):**
  1. When capture starts assembling a refresh (`IS_SNAPSHOT_BLOCK`, CS §4.1), emit a sequenced, journaled `BeginRefresh` control immediately so `Valid → Seeding` and timers observe unavailable. Without earlier assembly, a verified direct snapshot start itself enters `Seeding`.
  2. Snapshot image requires initial snapshot `Clear` followed by zero or more ordered `Add`s (empty `Clear` + `F_LAST` is a valid empty seed). Apply CS §4.1 limits to the **whole** unit in one block including dictionary, Clear and completion (`350,000` rows / `64 MiB` plain, ordinary blocks `16,384` rows / `4 MiB`) plus a sequenced deadline (`max_staging_ns`).
  3. If the image closes with normalized `F_LAST | F_EVENT_END`, publish once after checks (`reseeded = true`). No intermediate normalized `F_LAST` inside a multi-packet image.
  4. If `F_SNAPSHOT` ends without `F_LAST`, remain `Seeding` across the snapshot end and apply the **linked** ordinary continuation (same event, next event in group or separate completing group, same binding and clock epoch, explicit unit linkage through delivery/replay) privately, including its first row. Publish once only on that completing event's same-instrument `F_LAST | F_EVENT_END` (including boundary-only `None`). The first ordinary row can itself close. Reject rows after close in the unit, a return to `F_SNAPSHOT`, a second continuation, interruption, timeout, or ordinary end without `F_LAST`.

### 2.4 Hyperliquid (`l2`, `bbo`, `trades`) (`F4`)
- **Strict lane isolation:** `L2StreamBook` (`DirectL2`) and `BboBook` (`DirectBbo`) own completely separate state. `bbo` never mutates `L2StreamBook`. A verified complete replacement seeds its own BBO or L2 lane only.
- **`L2StreamBook` reconstruction:** `MbpBody` has zero body mask; `MbpLevel` bits `0–3` carry `(px, sz, order_ct, native_idx)`.
  - `FullImage`: require unique sorted positive `Set` levels per side; replaces book and sets depth coverage to the declared image (`<= 20` per side). Absent `order_ct` stays `None`.
  - `Delta`: resolve **all** `MbpOp::RemoveByPriorIndex` entries against the **unchanged pre-diff** side (zero-based, best-first, bit 3 present). Before mutating, reject out-of-range indices, duplicate indices, or contradictory price witnesses → `Invalid(OutOfBoundsDiffIndex)`. Remove resolved prices together, then apply absolute `Set` replacements (reject unsupported ops, duplicate price writes, zero deletes unless authorized by profile, or malformed final depth). A size replacement without count clears the old count.
- **Top-only `bbo` overlay (Settled — no depth splicing):** `HyperliquidView` overlays `BboBook` on `top()` **only** when both books are `Valid`, the BBO is fresh for this use, aggregation/scope is compatible, clocks are comparable without regression, and `bbo.last_exch_ts > l2.last_exch_ts` (L2 wins ties; older BBO ignored; whole quote including absent sides wins). `levels()` **always** returns pure L2 labeled `L2Only` (splicing a fresher BBO onto older L2 fabricates phantom depth levels). Incomparable clocks expose separate views. Healthy BBO never repairs invalid L2.
- **`trades` & unsequenced health:** `trades` updates print state only; deduplicate by `(block_time, coin, tid)` within source scope (never assume monotonic `tid` or cadence). Because HL `l2` is unsequenced, require an explicit adapter subscription-health signal.

### 2.5 Binance (`Spot` vs. `USD-M` diff-depth + REST snapshot) (`F5`, `F6`)
- **Bounded synchronization.** Subscribe first, enter `Seeding` / `Buffering`, buffer whole WS diffs in receive order, then request REST. Preserve the original first **U** (range start). Keep REST images and WS diffs in separate blocks under CS §4.1. Check count, bytes and oldest-age limits before copying and on sequenced deadlines even in silence. Never evict. Each retry issues a new request generation within the same budget, retaining the original buffer and deadline. Exhaustion invalidates once (`SyncBufferOverflow` for capacity, `IncompleteTransaction` for timeout).
- **Request fencing.** Accept REST once against outstanding `(BookKey, active_epoch, sync_attempt, seed_request_gen)`. Reject stale replies before normalized admission and dedup. Journal issuance, expiry and response correlation. Keep the 128 B prefix frozen. Use `RAW1.context_id` (u32) as a reference, retain the immutable scoped capture-to-request mapping past raw expiry and carry the resolved generation (u64) in engine metadata. Refuse replay without correlation.
- **REST image & depth-coverage frontier:** REST arrives as `FullImage` (`SeqMode::Scalar`, `S = lastUpdateId`) with unique sorted positive levels per side and coherent top; keep private until bridged and the entire pending buffer drains cleanly (no strategy decisions on buffered diffs; failed tail publishes nothing). Diffs use `AbsoluteSet` / `Set` where `sz == 0` deletes even if absent and `sz < 0` invalidates. Whenever `snapshot_side_len >= depth_limit` (`depth_limit > 0`), pin `bid_coverage_floor` / `ask_coverage_ceil` to the snapshot's boundary price; exhausting all known levels inside that frontier fails closed to `Invalid(CoverageExhausted)` (updates beyond the frontier cannot prove no unseen liquidity lies inside). When `snapshot_side_len < depth_limit`, coverage is full-book (honest empty thin books remain `Valid`).
- **Continuity.** Validate profile, field presence and `U ≤ u` before range skips. Check source conflicts first (§2.7). Use checked arithmetic. Evaluate each REST candidate from the original buffer. If no diff remains after skips, wait privately for the next diff under the same bridge rule and deadline. After bridging, apply the live rule immediately, including to buffered tail events. Advance `L = u` only on success. Publish one reseed after clean drain, then publish each accepted live event at close.

| Stage | Spot · `Range(U,u)` · D-01 | USD-M · `RangeWithPrev(U,u,pu)` |
| --- | --- | --- |
| REST `S` | Retry if `S < original_first_U`. Skip `u ≤ S`. | Skip `u < S`. |
| First retained | Bridge iff `U ≤ S < u`. Retry REST if `U = S+1`. Larger gap invalidates. | Require `U ≤ S ≤ u`, including equality at the end. Ignore first `pu` value. |
| After bridge | Ignore covered `u ≤ L` without refreshing. Otherwise require `U = L+1`. | After exact dedup require `pu = L` and `u > L`. No adjacency test. |

A failed continuity check, including advancing Spot overlap, invalidates and requires a fresh synchronization. A specified retry stays private. Neither Spot boundary may be relaxed without §5 qualification.

### 2.6 Feed integrity, sessions, crosses, `CrossingEvidence` and `microprice` (`F7`–`F9`)
- **Validity state machine:** `Unseeded | Seeding | Valid | Invalid(BookInvalidReason)`. Only an authorized seed attempt enters `Seeding`; only verified seed completion transitions `Seeding → Valid`. Any book integrity failure discards private staging, sets `Invalid(reason)`, emits one scoped `Discontinuity` (never re-ingested as a second input), and ignores ordinary deltas outside an authorized seed attempt until reseeded. Elapsed time never heals `Invalid(_)`.
- **Progress vs. freshness:** Distinct authentic source IDs at equal timestamps advance subscription progress without making an old mark younger. Duplicates, synthetic updates (`F_SYNTHETIC`), and sibling feeds never refresh liveness. Certified `ScheduledPhase::Closed` suppresses expected trade silence only — transport/writer/subscription faults and prior `Invalid(reason)` stay active across closure (no blanket `PreOpen` exemption).
- **Crossed vs. locked books:** Check each completed event and recheck on phase exit. Intra-event crosses stay private.
  - `best_bid > best_ask` in `Open` → `Invalid(PersistentCross)` + `Discontinuity` (never delete orders to uncross). Permitted only in explicitly documented indicative auction phases (`is_crossed = true`, `can_trade = false`, BBO `MarkQuality::Invalid`), and **rechecked immediately on exit to `Open` before any timer acts**, even without a new `F_LAST`.
  - `best_bid == best_ask` (locked) → structurally `Valid` with `is_locked = true`, but blocks ordinary trading in `Open` by default unless `profile.allow_locked_trading == true`.
- **Session & EE §8.1 6-axis composition (EE owns composition):** Follow II §7.3 precedence (`ScheduledPhase::Closed` dominates, then observed `Halted`, then `Auction`, then `PreOpen → Pre`, `ContinuousRth/AlwaysOpen → Open`, `ContinuousEth → calendar-qualified`). Keep venue, product-group and instrument latches independent, including trading/quoting, auction, bands, SSR and observed/effective times. Only matching explicit clears count. Missing required status blocks.
  - `mm-book` supplies Axes 1–5 inputs (`Complete`, `Fresh`, `Valuation`, `Signal`, `Tradable`) per required `BookKey`; `mm-accounting` owns qualified official settlement/NAV (AC §6.2); `mm-risk` owns Axis 6 (`Portfolio risk computable`) across all exposures and reservations. Attach session, validity, quality and age to decisions. Apply the declared unavailability policy and block unknown increases. Preserve EE §11 / AC §6.4 authenticated cancels and independently proven reductions.
- **`CrossingEvidence` (Settled — no Release 1 lead overlay):** Emit packet-scoped `CrossingEvidence { causal_id, origin: AggressivePrint | BookTopCross, key, prior_version, side, price, size, aggressor_classification }` for eligible prints or crossing orders, preserving `TradeBody` conditions and native keys and excluding USD-M non-prints (`NA`, `INSURANCE_FUND`, `ADL`). Evidence never mutates canonical depth, generates no synthetic fill, stays visible through EE Phases 1–2, and clears only in that packet domain’s Phase 3 cleanup (excluded from `BookCheckpoint`). Defer any optional Binance signal-only lead overlay until matched captures show repeatable incremental benefit without equal-ms double-deduction.
- **Own-order-excluding `microprice` (`F9`):** Pure read-time function `microprice_excluding_own(view, own_visible_by_price) -> Option<Price>` taking a caller-supplied, read-only, confirmed visible quantity lookup pinned to `(key, binding, version, archive_qty_scale)` (zero `mm-oms` import, explicit `0` distinct from unknown). Walks one depth source best-to-worst within verified coverage, skipping fully owned levels; computes `(ask × B + bid × A) / (B + A)` once in checked `i128` (`HalfEven`) to price atoms. Returns `None` on unknown inclusion, over-subtraction, stale version, missing size, crossed/invalid book, coverage exhaustion, or overflow. Fair-value / collar input only.

### 2.7 Phase 0 `mm-engine` / `mm-sim` integration requirements (`F7`, `F10`)
Source inspection of `mm_v05@521e504` identified concrete defects in the Phase 0 scaffolding that MUST be fixed when wiring `mm-book`:
1. **Snapshot reseed predicate (`engine.rs:1630–1632, 1694–1699`):** Replace `all(F_SNAPSHOT) && F_EVENT_END` for book lanes with `BookStepOutcome::Published { reseeded: true, .. }` from the exact `BookKey`.
2. **Pre-reseed hook leak (`engine.rs:1808–1818`):** Filter hook-visible observations at each committed boundary, never post-loop across the packet (so invalid rows before a same-packet reseed never leak to hooks). Preserve source order and evaluate each subscribed actor at most once per group after packet application (EE §3.4).
3. **Summary & one-sided BBO (`engine.rs:1750–1789`):** Drive `MarketObservationSummary` from committed `BookView::top()`, replacing both sides and clearing absent sides.
4. **Scoped `MarketStatus` latches (`engine.rs:1983–2003`):** Separate venue, product-group, and instrument latches instead of merging `ProductGroup` into `observed_venue_halted: bool`.
5. **Scoped `EngineInput::Discontinuity` (`io.rs:265–282`, `scheduler.rs:1200–1237`):** Carry `StreamWide | Channel(u32) | Instrument { instrument_id, feed_instrument_id }` plus epochs, sequence bounds and receive/detection time without exchange time (or conservatively invalidate stream when narrower scope is unavailable).
6. **Descriptor-scoped dedup & flags (`engine.rs:166–225, 287–311, 118–124`):** Scope source identity by colo, stream, epoch, sequence domain and symbol where numbering is per-symbol, include `QuantityUnit` kind and decision-relevant quality/synthetic flags in dedup conflict checks, and validate DBN packets with `NativeFlagProfile::Dbn` rather than `Generic` (`engine.rs:3229`, `scheduler.rs:1082–1104`).
   Preserve source row and expansion ordinals (or compare the whole ordered expansion). Exact complete repeats are counted no-ops. Conflicts and partial duplicate events fault before mutation.
7. **Event boundaries (`D-03`, `engine.rs:1549–1568, 3216–3321`).** Use the same validated partition for admission, dedup and apply.
   - Within each scoped `proposed_group_id`, pair `F_EVENT_START` through `F_EVENT_END` by nonzero `local_id` in capture order (CS §3.2). Match each dictionary entry. Identify the event by its opening scoped `capture_seq`. Handle zero-ID controls separately.
   - Permit at most one open event per **(scoped group, canonical InstrumentId)**. Pin its local ID, full dictionary key, resolved route (`BookKey` for book rows), epoch and clock epoch through close. No nested start, orphan, drift, `F_LAST` without end or unclosed event at group end. Reject unsupported interleaving upstream. Malformed delivered packets fault before mutation.
   - Different instruments may interleave. After close another lane of that instrument may open in the same group. Route committed state, invalidation and reseed by exact book, never by the opening guard.
8. **Journal preflight (`D-03`).** Phase 0 pins a new step payload schema for book inputs independently of checkpoint and container versions. In the driver, bound canonical JSON encoding by the available **fresh block** capacity. Before stepping, reject inputs that exceed the limit with an empty output array. After stepping, check the complete inline envelope, resolved bindings, controls, ordered outputs and applicable release evidence before append or release.
   - For nonempty payload length `n` fitting u32, checked `entry = 24 + align8(n)` must fit `67,108,864 B` plain (`mmj1.rs:32–35,778–812`). If only the accumulated block overflows, seal it and retry the whole entry on a fresh block. Never split a group, truncate, rely on compression or substitute raw references.
   - Oversize or arithmetic failure stops the affected owner/run at that sequence. Retain diagnostic input, alert and withhold ordinary outputs and every new wire leg. No partial append, prefix advance, checkpoint of failed state or further steps. Recover from the verified prefix. Preserve the authenticated emergency cancel path (EE §§9.2, 11). Successful fits still require CS §8.1 durability and release checks.

### 2.8 Deterministic checkpointing and digest (`D-02`, `D-03`, `F10`)
- Bump `EngineCheckpoint` (`engine.rs:37–39, 805–980`) to **`schema_version = 2`**, digest domain `b"mm:engine:checkpoint:v2\0"`, rejecting v1 checkpoints for book-enabled runs.
- Each book serializes via `BookCheckpoint` (`schema_version = 1`), sorted by `BookKey`, with canonical digest domain `b"mm:book:checkpoint:v1\0"` (`CanonicalEncoder`, tagged, length-delimited, maps encoded as sorted pairs, excluding transient scratch/derived indexes/packet-scoped `CrossingEvidence`).
- Persist route key, profile/binding, active epoch and request generation fences, validity/reason, version, sequence & dedup anchors, depth coverage, committed orders (`priority_seq`, `next_priority_seq`, `participant_id`), qualified clocks/deadlines, last trade, BBO/L2 states, and scoped status latches. Include recomputed book digests inside the engine digest. Restore verifies manifest, journal prefix, schema, binding, bounds, uniqueness, level sums, rebuilt indexes, and digest — refusing any tampered checkpoint.
- **Safe cuts only (EE §9.4).** After a completed step and Phase 3 cleanup, defer the entire cut if any included book or assembler is mid-refresh, awaiting linked completion or in Binance `Buffering` (even waiting with an empty retained set). Continue journaling. Retry after commit or invalidation and disposal of private work. Serialize no fragments or pending sync buffers.
- Restore the preceding verified safe cut through `K` (or bootstrap), replay complete groups from `K+1` including controls and deadlines with external effects disabled. Simulation also restores its manifest-bound driver state. No cut beyond a journal failure. Full-cap replay requires the §5 binary step gate.

---

## 3. Worked verification matrix (10 golden fixtures)

These are acceptance tests. Run admitted cases through `MMB1 → delivery → mm-engine → mm-book → MMJ1`. Inject invalid inputs at the earliest rejecting boundary. Compare ordered outputs, evidence IDs, gates, versions and final `canonical_digest()`. For each book failure assert one scoped incident, no actionable view and suppression until verified reseed. Format, engine and journal faults stop at their respective boundaries.

| # | Fixture | Ordered inputs, observable decision state & invariants verified |
| --- | --- | --- |
| **F1** | DBN atomic close | Valid ES → `BeginRefresh` → timer sees unavailable. Seed 99/101. Ordinary bid 102 briefly crosses, remove it before boundary-only zero-body `None + LAST + EVENT_END` → publish 99/101 once. Same seq 42 with distinct ordinals applies once. Whole retransmission is inert. Cap+1 or silent staging timeout → no snapshot block, one `IncompleteTransaction`. |
| **F2** | Two-stage DBN | Snapshot Clear + Add A=5 ends without LAST. Independent NQ LAST and ES timer cannot publish ES. Linked ordinary Modify A→4 then None LAST publishes ES once at 4, reseeded. Repeat mixed, separate group and Modify itself carrying LAST. Direct snapshot LAST and empty Clear LAST succeed. Reject missing link, return to snapshot or incomplete close. Ordinary Clear cannot heal Invalid. |
| **F3** | FIFO, witnesses and BBO | Same bid price A=5 then B=3. Modify A→4 retains first, A→6 moves behind B. Trade 2 + Fill 2 + Cancel A 2 leaves A=4, total 7 and one print. Separately reprice A to occupied level → tail. Wrong side/price cancel, unknown Modify, duplicate Add, overcancel and side flip invalidate. Bid −3/ask −1 sorts correctly. BBO 100/102 → bid-only 101 clears ask in summary, size unknown. Mask 0 yields valid empty. |
| **F4** | Hyperliquid `l2` + `bbo` isolation | Prior bids `[100, 99, 98]` at `t=10`; newer `bbo` bid `101` at `t=11`. `top()` returns `101`; `levels()` returns `L2Only [100, 99, 98]` (zero phantom splice). `RemoveByPriorIndex [0, 1]` yields L2 `[98]`; index `3`, duplicate index, or contradictory price witness fails L2 while healthy `bbo` cannot repair L2. Newer L2 supersedes `bbo`; incomparable clocks stay separate. |
| **F5** | Spot, independent branches | At S=100 first-ever [101,102] retries. [99,100] then [101,102] also retries, S′=101 bridges to 102. With no retained diff wait. [99,102] bridges, [103,105] advances, covered repeat inert, [104,107] invalidates on overlap or [107,108] on missing 106. Failed buffered tail publishes nothing. Late same-socket g1 after g2 issuance ignored even at equal S. Third diff at cap two fails before copying. Limited bids [100,99] exhausted with 97 known → coverage failure (98 unknown). Thin side may empty. |
| **F6** | USD-M | S=100, [98,100] bridges even at u=S, [103,105] pu=100 succeeds. At L=100, pu=99 or a nonduplicate u≤100 fails. First [101,102] cannot bridge. Absent-price zero delete inert. Exclude NA, INSURANCE_FUND and ADL from evidence. |
| **F7** | Integration | Synthetic same group ES direct start → NQ singleton → ES direct end → ES aggregate singleton succeeds with isolated keys. Nested aggregate start or changed local ID/channel before ES end faults. Invalid-period delta before a same-packet verified replacement never reaches hooks. Venue halt survives product open. Direct channel loss survives aggregate reseed and reopen. New epoch fences old views, late epoch ignored. Two per-symbol [10,12] ordinal 0 events both apply. Conflicting payload or partial duplicate faults. |
| **F8** | Sessions, crosses, locks & 6-axis gates | `Invalid(SequenceGap)` persists across `ScheduledPhase::Closed` and arbitrary elapsed time until reseed. Healthy `Closed` suppresses trade silence (`can_value=true` via official mark, `can_trade=false`). `Open` post-`F_LAST` `bid > ask` → `Invalid(PersistentCross)`; `Auction` cross stays indicative non-tradable and fails immediately on `Open` exit before any timer acts. Locked `100/100` stays `Valid` with `can_trade=false` by default. Distinct IDs at equal time advance health without rejuvenating a mark. A missing option mark can block risk increase despite healthy ES. |
| **F9** | `CrossingEvidence` & multi-level `microprice` | Equal-ms buy print `1` at ask `104×3` followed by absolute ask `2` leaves depth `2`, one `CrossingEvidence` ID, zero synthetic fill. Test independent `BookTopCross` evidence without a print, cleared only at domain cleanup. Bids `[100×2, 99×5]`, ask `105×3`, own bids `100×2` & `99×2` → external best `99×3` vs `105×3` → `microprice = 102` (checked `i128` `HalfEven`). Over-subtraction, unknown inclusion, or coverage exhaustion returns `None`. |
| **F10** | Cuts and journal | Request cuts after `BeginRefresh`, between linked DBN groups and during Binance buffering/REST retry → deferred without lost steps. Compare uninterrupted execution to restore before refresh, after recovery and while Invalid. Require identical suffix outputs, evidence IDs, gates, versions and final digest. Reject v1 engine schema, altered binding, scale, rank, prefix or digest. Run the byte cases below. |

**F10 journal cases.** Payload `67,108,840 B` fits exactly in an empty block. One byte more costs `67,108,872 B` framed and fails. Check rollover on a partially full block and overflow caused only by outputs. A single 350,000-row MBO group with one binding fits MMB1 (`58,800,096 B`). Current JSON field names alone exceed the limit (`99,750,000 B`). Require §2.7 refusal with unchanged durable prefix and no wire release, then §5 positive binary replay before enabling full capacity.

---

## 4. Decision and disagreement log

| ID | Question and alternatives | Decisive evidence | Status and rationale | Sections & fixtures |
| --- | --- | --- | --- | --- |
| `S-01` | Crate DAG (`mm-types` only vs. `mm-format` / `mm-records`) | [Neon R2](neon-round-2.md), [Astra R2](astra-round-2.md) | **Settled:** `mm-engine → mm-book → mm-types` only; borrowed engine translation. | §1.1 |
| `S-02` | MBO FIFO (`BTreeMap` ordered priority vs. index-arena Day 1) | [Neon R2](neon-round-2.md), [Astra R2](astra-round-2.md) | **Settled:** Ordered `BTreeMap` priority maps first; escalate to arena only on benchmark breach. | §2.3, F3 |
| `S-03` | Release 1 `CrossingEvidence` vs. Binance packet-local lead overlay | [Neon R2](neon-round-2.md), [Astra R2](astra-round-2.md) | **Settled:** Canonical packet-scoped `CrossingEvidence` only; defer lead overlay until matched captures prove benefit. | §2.6, F9 |
| `S-04` | Stable `BookKey` + internal fenced `ActiveBinding` vs. epochs in `BookKey` | [Neon R2](neon-round-2.md), [Astra R2](astra-round-2.md) | **Settled:** Stable route `BookKey` + internal epoch/binding fence checked before every use. | §2.1, F7 |
| `S-05` | HL `bbo` top-only overlay vs. depth splicing; multi-level `own_visible_by_price` | [Neon R2](neon-round-2.md), [Astra R2](astra-round-2.md) | **Settled:** Top-only clock-comparable HL `bbo` (`levels()` = `L2Only`); multi-level own-order microprice walk. | §§2.4, 2.6, F4, F9 |
| **`D-01`** | Spot bridge and overlap | [Astra R3](astra-round-3.md#d-01) | Retry post-discard adjacency, enforce strict advancement after bridge. Local defaults pending live evidence. | §2.5, F5 |
| **`D-02`** | Defer cuts or serialize pending buffers | [Astra R3](astra-round-3.md#d-02) | Defer whole cut and replay from safe prefix. Revisit only on measured recovery miss. | §2.8, F10 |
| **`D-03`** | Partition and journal capacity | [Astra R3](astra-round-3.md#d-03) | Guard group/instrument, validate pinned route, bound JSON now and gate full-cap replay on binary. | §§2.7–2.8, 5, F7, F10 |

---

## 5. Remaining evidence and delivery gates

- **Live venue qualification (post-Phase 0, before enabling live venues):**
  - Databento `GLBX.MDP3` / US equity publisher pairing (`Trade`/`Fill`/`Cancel`), channel-sequence granularity, and multi-packet `F_SNAPSHOT` sizes.
  - Binance Spot (`D-01`) requires matched WS/REST captures covering both adjacency cases, overlaps, true gaps and retries. Compare covered depth at common IDs against independently verified depth and demonstrate bounded convergence. Keep live disabled if unproven. Relax either rule only via a reviewed profile with matching replay fixtures. Require separate matched trade/depth evidence before reconsidering the lead overlay.
  - Hyperliquid `l2` subscription health signal, `bbo` clock comparability, and `RemoveByPriorIndex` edge cases.
- **Performance & replay gates (evidence-driven escalation only):**
  - `MboBook` indexed-slot arena only if Phase 1 GLBX/equity benchmarks miss declared latency/allocation targets under ordered `BTreeMap` priority maps.
  - **Phase 1 gate (`D-03`).** Before enabling or claiming full 350,000-row `MMJ1` replay, qualify a versioned bounded inline binary step. Fit the whole F10 group, resolved dictionary, metadata and outputs in one plain `JBLK`, verify prefix and replay equality through restore under CS §8.1. Keep the same refusal for any oversized step. Phase 0 JSON supports only steps passing §2.7.
  - Phase 0 `mm-engine` integration refactor (§2.7) and workspace gates (`cargo fmt`, `cargo test` `dev` + `dst`, `cargo clippy -D warnings`, `cargo deny check`) + single targeted Astra code audit.

---

## 6. Review history and sign-off

| Peer | Revision reviewed | Date | Disposition | Evidence or round |
| --- | --- | --- | --- | --- |
| Synthesis | `0.1` | 2026-12-24 | Unsigned | [Neon R1](neon-round-1.md), [Astra R1](astra-round-1.md), [Neon R2](neon-round-2.md), [Astra R2](astra-round-2.md) |
| Astra 6.3 | `0.2` | 2026-12-24 | **Accepted Revision 0.2** | [Astra R3](astra-round-3.md) |
| Gemini Neon | `0.2` | 2026-12-24 | **Accepted Revision 0.2** | [Neon R3](neon-round-3.md) |
