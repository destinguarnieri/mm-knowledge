# Component 5: Order Book Reconstruction & Feed Integrity (`mm-book`) — Gemini Neon Round 1

Status: draft
Author: Gemini Neon (Round 1)
Date: 2026-12-24
Target crate: `crates/mm-book` (`[deterministic]`, `#![forbid(unsafe_code)]`, zero floats on hot path)

Design principle: **Fail-Closed > Clever.** On any sequence gap, out-of-bounds diff index, unknown order ID on cancel/modify, corrupt snapshot, staging/sync buffer overflow, scale mismatch, or unexplained post-`F_LAST` cross in continuous trading, transition immediately to `BookValidity::Invalid(reason)`, emit a structured `BookDiscontinuity`, and require a verified reseed. Never auto-heal by guessing or by elapsed time.

---

## 1. Scope, Crate Boundary & Exact Rust Types (`crates/mm-book`)

### 1.1 One-Way DAG Position (Recommendation)
Architecture §4.1 places `mm-book` as a deterministic leaf peer of `mm-format`, `mm-refdata`, and `mm-accounting`, depending **only on `mm-types`** (plus `serde`, `thiserror`).

- **Recommended DAG:** `mm-book -> mm-types` ONLY. Do **not** depend on `mm-format` (which pulls in `zstd` and `crc32c` for `MMB1`/`MMJ1` file framing) or `mm-refdata` / `mm-oms`.
- **Integration boundary:** `mm-book` defines a zero-copy borrowed `BookEvent<'a>` enum with 1:1 field parity to `mm_format::records` (`RowPrefix` metadata + `MboBody`/`MbpBody`/`BboBody`/`TradeBody`/`MarketStatusBody`/`DiscontinuityBody`). `mm-engine` (which already depends on `mm-format`, `mm-refdata`, and `mm-book`) maps `&ResolvedMarketRow` + `SessionInterval` into `BookEvent<'_>` in ~40 lines with zero heap allocation. This keeps `mm-book` and downstream `mm-signals` completely free of storage/compression crates.

### 1.2 Isolation Keys & Unified Read Interface
Books are isolated by `BookKey` so direct feeds, consolidated feeds, and multi-schema streams on the same instrument never cross-contaminate state:

```rust
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
pub enum BookScope {
    DirectL3,      // e.g., Databento XNAS.ITCH / GLBX.MDP3 MBO, future HL L4
    DirectL2,      // e.g., Binance diff-depth, Hyperliquid l2
    DirectBbo,     // e.g., Hyperliquid bbo, Binance @bookTicker
    AggregateTop,  // e.g., Databento EQUS.MINI / NBBO
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
pub struct BookKey {
    pub instrument_id: InstrumentId,
    pub stream_id: StreamId,
    pub feed_instrument_id: FeedInstrumentId,
    pub scope: BookScope,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
pub struct EpochTag {
    pub producer_epoch: u64,
    pub connection_epoch: u64,
}
```

All three book engines (`MboBook`, `MbpBook`, `BboBook`, plus the composed `HyperliquidBook` view) implement one deterministic read interface. All maps use `BTreeMap` (workspace `disallowed_types` bans `HashMap`/`HashSet`), bids key on `std::cmp::Reverse<Price>` (supporting negative `Price(i64)` like spreads/WTI without negating `i64::MIN`), and every book pins `archive_qty_scale: i8` from `BlockDictEntry.key.archive_qty_scale` (scale mismatch without clear/reseed -> `Invalid(ScaleMismatch)`):

```rust
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub struct Level {
    pub price: Price,
    pub qty: ArchiveQty,          // pinned to book's archive_qty_scale
    pub order_count: Option<u32>, // None when feed omits counts (e.g. HL diffs, Binance)
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub struct TopOfBook {
    pub bid: Option<Level>,
    pub ask: Option<Level>,
    pub is_crossed: bool,         // bid.price > ask.price (locked == is not crossed)
    pub last_exch_ts: Option<ExchTsNs>,
    pub last_update_ts: EngineTsNs,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub struct MarkProjection {
    pub price: Option<Price>,
    pub source: MarkSource,       // mm_types::MarkSource (Bbo | LastTrade | ...)
    pub quality: MarkQuality,     // mm_types::MarkQuality (Valid | Stale | Missing | Invalid)
    pub age_ns: Option<DurationNs>,
}

pub trait BookView {
    fn key(&self) -> BookKey;
    fn archive_qty_scale(&self) -> i8;
    fn validity(&self) -> BookValidity;
    fn top(&self) -> TopOfBook;
    fn levels(&self, side: BookSide, max_depth: usize, out: &mut Vec<Level>);
    fn mark(&self, now: EngineTsNs, policy: &FreshnessPolicy) -> MarkProjection;
}
```

### 1.3 Deterministic Checkpointing & Digest
Every book serializes via `BookCheckpoint` (`schema_version: u32 = 1`) capturing `BookKey`, `EpochTag`, `archive_qty_scale`, `BookValidity`, last sequence anchors, committed levels/orders (ordered deterministically), active `CrossingEvidence` overlay, and `last_trade`. `BookCheckpoint::canonical_digest(&self) -> Digest32` encodes every field with `mm_types::CanonicalEncoder` under domain `b"mm:book:checkpoint:v1\0"`. Any staging buffer is **never** silently committed across a checkpoint — checkpoints either record explicit `Seeding`/`Invalid` state or forbid mid-event splits.

---

## 2. Per-Venue Reconstruction Contracts (Initial Venues Only)

Every `apply(...) -> BookStepOutcome` returns emitted transitions (`ValidityChanged`, `Discontinuity`, `BookPublished`) so `mm-engine` logs observable state changes and routes discontinuities without peeking into book internals.

### 2.1 Databento MBO (`GLBX.MDP3` & US Equities)
- **Staged atomic publication (`F_LAST`):** Incoming `MboBody` mutations apply exclusively to private staging state (`staged_delta` / private working book). Reader-visible state publishes **only** when a row carries `F_LAST` (including boundary-only `MboAction::None` with `F_LAST | F_BOUNDARY_ONLY | F_EVENT_END`). Staging is bounded by `max_staging_rows` (e.g. `4_096`) and `max_staging_ns` (EE §6.2); exceeding either discards staging, transitions to `Invalid(IncompleteTransaction)`, and emits `Discontinuity`.
- **Two-stage `F_SNAPSHOT` completion (rejects Monte R6 fallback):**
  1. *Stage 1 (`SeedingSnapshot`):* Any `F_SNAPSHOT` row transitions the book to `Seeding` (emitting an observable transition if previously `Valid`, per EE §6.2) and mutates only private staging. Intermediate snapshot packets carrying `F_LAST` while `F_SNAPSHOT` remains set do **not** publish under multi-packet snapshot profiles unless the dataset profile explicitly marks `F_SNAPSHOT | F_LAST` terminal (e.g. single-image snapshot or `MboAction::None` close sentinel).
  2. *Stage 2 (`AwaitingPostSnapshotLast`):* If `F_SNAPSHOT` drops (`1 -> 0`) without a terminal snapshot `F_LAST`, the staged snapshot is **never published on that first ordinary row** (EE §6.2 / R6). Instead, the first live event mutates staging and the book publishes to `Valid` only when that first live event closes with `F_LAST` and passes sequence + uncrossed checks. Any gap, timeout, or overflow before that `F_LAST` fails closed to `Invalid(IncompleteSnapshot)`.
- **Exact `MboAction` rules:**
  - `Clear`: resets staged orders/levels; awaits `F_LAST` to publish.
  - `Add`: requires `Bid`/`Ask`, `size > 0`, and absent `native_order_key` (duplicate key -> `Invalid(DuplicateOrderId)`). Appends at tail of price level with monotonic `priority_seq: u64`. Preserves optional `participant_id: Option<u64>` (`body_presence_mask & (1 << 3)`) for future Hyperliquid L4 (`StreamL4Book`).
  - `Cancel`: looks up `native_order_key` (**unknown ID -> `Invalid(UnknownOrderId)`**). `size` is canceled quantity: `size <= 0 || size > order.qty` -> `Invalid(InvalidOrderSize)`; `size == order.qty` removes order; `size < order.qty` reduces in place and **retains `priority_seq`**.
  - `Modify`: looks up `native_order_key` (**unknown ID -> `Invalid(UnknownOrderId)`**). Side change or `size <= 0` -> `Invalid(...)`. Same price and `new_size <= old_size` **retains `priority_seq`**; price change or `new_size > old_size` assigns a fresh `priority_seq` at back of target level.
  - `Trade` / `Fill`: **zero book mutation** (Databento pairs `Fill`/`Trade` with explicit `Cancel`/`Modify`; mutating on `Fill` double-decrements). Updates `last_trade` only upon event `F_LAST` commit.
  - `None`: boundary-only close; zero mutation, triggers atomic commit of staging.
- **Quality & sequence flags:** `F_INCOMPLETE_QUALITY` (which `mm-format` binds to DBN `F_MAYBE_BAD_BOOK`) or non-monotonic `venue_seq0` (on `SeqMode::Scalar` feeds) transitions immediately to `Invalid(MaybeBadBook | SequenceGap)`.

### 2.2 Hyperliquid (`l2` + `bbo` + `trades`)
- **Strict separation of `L2StreamBook` and `bbo`:** `HyperliquidBook` owns `l2: L2StreamBook` (`BookScope::DirectL2`) and `bbo: BboBook` (`BookScope::DirectBbo`) independently. `bbo` (~100 ms) **never** mutates `l2`'s level vectors or `BTreeMap`.
- **`L2StreamBook` diff contract:** Maintains exact pre-diff ordered price vectors (`prior_bids`, `prior_asks`, best-to-worst) alongside the `BTreeMap`.
  - `MbpUpdateKind::FullImage`: clears book, inserts all levels, rebuilds `prior_bids`/`prior_asks`, transitions to `Valid`.
  - `MbpUpdateKind::Delta`: first resolves all `MbpOp::RemoveByPriorIndex` operations strictly against the **pre-diff** `prior_*` array (`native_idx == 0` is valid!). **If `native_idx >= prior.len()` -> fail closed `Invalid(OutOfBoundsDiffIndex)` + emit `Discontinuity`.** Then applies `Set`/`Insert`/`Modify`/`Delete`, deletes zero-size levels, and snapshots new canonical `prior_bids`/`prior_asks`. `order_count` stays `None` on diffs where `level_presence_mask` omits bit 2.
- **Non-corrupting `bbo` overlay:** On read, if `bbo` is `Valid` and `bbo.last_exch_ts > l2.last_exch_ts`, `TopOfBook` returns the fresher `bbo`, and depth walks project `bbo` at level 0 followed by `l2` levels strictly worse than `bbo` (`bid < bbo.bid_px`, `ask > bbo.ask_px`). If `bbo.last_exch_ts < l2.last_exch_ts`, stale `bbo` is ignored.
- **Trades:** `trades_lead_the_book = false` (HL block image leads trades). `tid` (`venue_seq0`) is non-monotonic on HL and used solely for dedup, never gap detection.

### 2.3 Binance (`Spot` vs `USD-M` Diff-Depth + REST Snapshot)
- **Bounded `SyncState`:**
  ```rust
  pub enum BinanceSyncState {
      Unseeded,
      Buffering { epoch: EpochTag, pending: VecDeque<BufferedMbpDelta>, max_diffs: usize },
      Synced { epoch: EpochTag, last_update_id: u64 },
      Invalid(BookInvalidReason),
  }
  ```
- **Fail-closed buffer bound:** While `Buffering`, every arriving WS diff appends to `pending`. If `pending.len() >= max_diffs` (e.g. `2_048`) -> **fail closed `Invalid(SyncBufferOverflow)` + emit `Discontinuity` — NEVER evict the oldest diff.**
- **Epoch fencing & stale snapshot rejection:** A REST `FullImage` snapshot carries `(epoch, last_update_id = venue_seq0)`. Reject with `Invalid(StaleEpochSnapshot)` if `snapshot.epoch != current_epoch`; ignore/reject if already `Synced` with `snapshot.last_update_id < last_update_id`. On a new `EpochTag` from WS, immediately reset to `Buffering { epoch: new_epoch, .. }` (observable transition to `Seeding`).
- **Exact continuity checks:**
  - **Binance Spot (`SeqMode::Range`: `U = venue_seq0`, `u = venue_seq1`):** Drop buffered diffs with `u <= last_update_id`. First remaining diff must satisfy `U <= last_update_id + 1 && u >= last_update_id + 1`; if `U > last_update_id + 1` -> `Invalid(SnapshotGap)`. Once `Synced`, every subsequent diff must satisfy `U == prev_u + 1 && u >= U`, else `Invalid(SequenceGap)`.
  - **Binance USD-M (`SeqMode::RangeWithPrev`: `U = venue_seq0`, `u = venue_seq1`, `pu = venue_seq2`):** Drop buffered diffs with `u < last_update_id`. First bridging diff must satisfy `U <= last_update_id && u >= last_update_id`; if `U > last_update_id` -> `Invalid(SnapshotGap)`. Once `Synced`, every subsequent diff must satisfy `pu == prev_u && u >= U`, else `Invalid(SequenceGap)`.
- Zero-size levels (`sz == 0`) delete the price level; `sz > 0` sets absolute quantity; `sz < 0` -> `Invalid(InvalidOrderSize)`.

---

## 3. Feed Integrity, Session-Aware Validity, Crossed Books & `CrossingEvidence`

### 3.1 Validity State Machine & Invalid Reasons
```rust
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub enum BookValidity {
    Unseeded,
    Seeding,
    Valid,
    Invalid(BookInvalidReason),
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub enum BookInvalidReason {
    SequenceGap,
    IncompleteTransaction,
    IncompleteSnapshot,
    UnknownOrderId,
    DuplicateOrderId,
    InvalidOrderSize,
    OutOfBoundsDiffIndex,
    SyncBufferOverflow,
    SnapshotGap,
    StaleEpochSnapshot,
    PersistentCross,
    ScaleMismatch,
    MaybeBadBook,
    UpstreamDiscontinuity,
    CorruptSnapshot,
}
```
- **Hard invariants:**
  1. **Elapsed time NEVER heals `Invalid(_)`** (explicitly rejects Monte's 10 s `FEED_GAP_HOLD_NS`). Only a verified reseed (`FullImage` / completed `F_SNAPSHOT` + continuity check) transitions `Invalid -> Seeding -> Valid`.
  2. **Monotonic silence clock:** Silence tracking advances `last_advancing_ts` only when `event_ts > last_advancing_ts` and the row is non-synthetic (`F_SYNTHETIC == 0`), preventing repeated minute images from masking a frozen feed.
  3. **Upstream `Discontinuity` row:** Immediately transitions affected instrument/channel/stream books to `Invalid(UpstreamDiscontinuity)`.

### 3.2 Session-Aware Composition into EE §8.1's 6 Eligibility Axes
`mm-book` exposes a pure function `evaluate_eligibility(book: &impl BookView, session: SessionContext, now: EngineTsNs, policy: &FreshnessPolicy) -> InstrumentEligibility` combining `BookValidity`, `ScheduledPhase`, and observed `MarketStatus` (`SessionState`):

- **Scheduled close rule:** During `ScheduledPhase::Closed` or `PreOpen` (or `SessionState::Closed`), silence staleness is **suppressed** (no false `Stale` fault), **without** clearing any active `Invalid(reason)`! An instrument that gapped before close stays `Invalid(SequenceGap)` until reseeded.

| Effective State | 1. Complete | 2. Fresh | 3. Valuation | 4. Signal | 5. Trade | 6. Risk Est. | Mark (`Source`, `Quality`) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `Valid` + `Open` + fresh + uncrossed | Yes | Yes | Yes | Yes | Yes | Yes | `(Bbo, Valid)` |
| `Valid` + `Open` + stale (`age/silence > limit`) | Yes | No | Policy¹ | No | No | Policy¹ | `(Bbo, Stale)` |
| `Valid` + `Closed` (fresh at close, uncrossed) | Yes | Suppressed | Yes² | Policy | No | Yes² | `(OfficialSettlement/Bbo, Valid)` |
| `Valid` + `Auction`/`Pre` (crossed indicative) | Yes | Yes | Policy | Yes | No | Policy | `(LastTrade/Model, Invalid Bbo)` |
| `Seeding` (partial refresh) or `Unseeded` | No | No | No | No | No | No | `(Bbo, Missing)` |
| `Invalid(reason)` (any phase, incl. `Closed`) | No | No | No | No | No | No | `(Bbo, Invalid)` |

¹ Stale marks never authorize executable orders; risk-reduction/valuation fallback is controlled by the strategy's `UnavailableInstrumentPolicy` and `mm-risk`. ² Closed equity can contribute qualified valuation while `can_trade == false` (EE §8.1).

### 3.3 Transient vs. Persistent Crossed Books
- **Locked book (`best_bid == best_ask`):** Allowed (`is_crossed = false`).
- **Transient intra-event cross:** Permitted strictly inside private staging prior to `F_LAST`.
- **Persistent post-`F_LAST` cross (`best_bid > best_ask`):**
  - During `SessionState::Open` (continuous trading): **fail closed** -> `Invalid(PersistentCross)`, emit `Discontinuity`, require verified reseed.
  - During `SessionState::Auction` or `Pre`: exchanges legitimately broadcast crossed indicative books; retain `BookValidity::Valid` with `TopOfBook.is_crossed == true`, force `can_trade = false` and BBO `MarkQuality::Invalid`. If the cross persists after transition back to `SessionState::Open` on the next post-transition `F_LAST`, fail closed to `Invalid(PersistentCross)`.

### 3.4 `CrossingEvidence` & Own-Order-Excluding `Microprice` Seam
- **`CrossingEvidence` (read-only overlay, opt-in per venue):** Enabled only when `VenueBookPolicy.trades_lead_the_book == true` (e.g., Binance Spot/USD-M; **disabled** on Databento MBO and Hyperliquid). When a confirmed trade prints at `(px, qty)` against a `Valid` book, `mm-book` records a bounded `CrossingOverlay { side, cut_px: px, consumed_at_px: qty, trade_exch_ts }` **without mutating raw wire levels**:
  - Read queries (`top()`, `levels()`) clip strictly printed-through opposite levels (`bid > px` or `ask < px`) and deduct `consumed_at_px` at `px` (clamped at zero).
  - **Zero double-counting:** On the next advancing book update whose `exch_ts >= trade_exch_ts` (or advancing `venue_seq`), the overlay is cleared so raw wire diffs never apply on top of a synthetic deduction.
- **Own-order-excluding `Microprice` (decoupled from `mm-oms`):** Pure read-time function accepting caller-supplied top exposure:
  ```rust
  #[derive(Debug, Clone, Copy, PartialEq, Eq)]
  pub struct OwnTopExposure {
      pub bid_px: Price,
      pub bid_qty: ArchiveQty, // must match book's archive_qty_scale
      pub ask_px: Price,
      pub ask_qty: ArchiveQty,
  }

  /// Exact integer fixed-point microprice (`Price` at 1e9 scale, `i128` intermediate via `mul_div_i128`).
  /// Returns `None` if book is not `Valid`, one-sided, crossed, or net displayed qty <= 0.
  pub fn microprice_excluding_own(
      view: &impl BookView,
      own: Option<OwnTopExposure>,
  ) -> Option<Price>;
  ```
  Subtracts `own.bid_qty` iff `own.bid_px == top.bid.price` (and symmetrically for ask). If `own_qty > displayed_qty`, returns `None` (never underflows or hides a reconciliation lag). `mm-book` never imports `mm-oms`.

---

## 4. Compact Verification Matrix (9 Golden Fixtures)

| # | Fixture | Contract Verified |
| --- | --- | --- |
| F1 | Databento MBO staged `F_LAST` + `MboAction::None` | Transient intra-event cross hidden until `F_LAST`; `MboAction::None` (`F_LAST \| F_BOUNDARY_ONLY \| F_EVENT_END`) commits atomically; timeout/row-cap -> `Invalid(IncompleteTransaction)`. |
| F2 | Databento two-stage `F_SNAPSHOT` | `F_SNAPSHOT` dropping without `F_LAST` stays `Seeding` on first ordinary row (rejects Monte R6) and publishes only on first live `F_LAST`; previously `Valid` book emits observable `Valid -> Seeding`. |
| F3 | MBO priority & fail-closed IDs | Modify size-decrease retains `priority_seq`; size-increase or price change moves to back; unknown ID on `Cancel`/`Modify` or duplicate `Add` -> `Invalid(...)` + `Discontinuity`; `Fill`/`Trade` leaves resting qty unchanged. |
| F4 | Hyperliquid `l2` + `bbo` isolation | `RemoveByPriorIndex` (`native_idx == 0` included) indexes pre-diff `prior_*` unaffected by fresher `bbo`; out-of-bounds `native_idx` -> `Invalid(OutOfBoundsDiffIndex)`; stale `bbo` ignored. |
| F5 | Binance Spot vs USD-M sync & overflow | Spot (`U <= id+1 <= u`, live `U == prev_u+1`) and USD-M (`U <= id <= u`, live `pu == prev_u`) both succeed on valid streams; pending buffer full -> `Invalid(SyncBufferOverflow)` (zero eviction); stale-epoch snapshot rejected. |
| F6 | Session-aware validity & non-healing gap | `Invalid(SequenceGap)` persists across `ScheduledPhase::Closed` and arbitrary elapsed time until verified reseed; healthy `Valid` book during `Closed` suppresses silence staleness (`can_value=true, can_trade=false`). |
| F7 | Persistent cross (Continuous vs Auction) | Post-`F_LAST` `best_bid > best_ask` in `Open` -> `Invalid(PersistentCross)` + `Discontinuity`; in `Auction` stays `Valid` with `is_crossed=true, can_trade=false`. |
| F8 | `CrossingEvidence` & `microprice_excluding_own` | Leading trade clips/deducts top without mutating raw levels and clears on next advancing book update (no double-count); negative `Price(i64)` spreads order properly; own-order exclusion matches exact `i128` fixed-point golden value. |
| F9 | Checkpoint round-trip & digest determinism | Mid-run `BookCheckpoint` round-trip produces byte-identical `canonical_digest()` and identical post-resume `TopOfBook` / `Level` sequences across `MboBook`, `MbpBook`, and `HyperliquidBook`. |

---

## 5. Open Questions for Astra

1. **Crate DAG (`mm-types`-only vs. `mm-format` dependency):** Keeping `mm-book` strictly `mm-types`-only matches Architecture §4.1 and keeps `zstd`/`crc32c` out of `mm-book` and `mm-signals`, at the cost of a ~40-line zero-alloc `Row -> BookEvent<'_>` adapter in `mm-engine`. Should we lock `mm-types`-only, or split pure record structs into a tiny `mm-records` crate shared by `mm-format` and `mm-book`?
2. **MBO Per-Level FIFO Structure:** For `MboBook`, a `BTreeMap<Price, VecDeque<OrderEntry>>` (plus `BTreeMap<u64, OrderLoc>`) is simple and deterministic but `O(k)` on mid-queue cancel/modify, whereas an arena/slot-slab intrusive doubly-linked list (`Vec<OrderSlot>` with deterministic `usize` indices + free list) gives `O(1)` cancel/modify and zero steady-state heap allocations while keeping deterministic `canonical_digest()` by traversing levels in price/FIFO order. Should Round 2 lock the index-arena FIFO design from Day 1, or start with `BTreeMap<(Price, u64), OrderEntry>` (`O(log N)`, zero custom pointer/slot bookkeeping)?
3. **`CrossingEvidence` Reconciliation Trigger:** Clearing the read-only `CrossingOverlay` on the first advancing book update (`book.exch_ts >= trade.exch_ts`) is simple and never drifts raw state, but on venues where `exch_ts` granularity is 1 ms (Binance) multiple trades and a lagging depth diff can share the same millisecond. Should we clear on `book.exch_ts > trade.exch_ts` (conservative, brief 1 ms persistence) or track per-venue `crossing_ttl_ns` / sequence evidence where available?
