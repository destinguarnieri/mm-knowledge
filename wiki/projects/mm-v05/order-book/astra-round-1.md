# Component 5 · Order book reconstruction and feed integrity · Astra 6.3 Round 1

Status: draft

Independent proposal · 2026-12-24 · Source inspection at `mm_v05@521e504`. No venue replay or implementation claims.

**Decision.** Give each book one writer and one publication gate. Only a verified seed can restore
validity. A consumer must be able to replay that decision from the journal after raw data expires.

## 1. Scope, crate dependencies and Rust interface

Follow [[projects/mm-v05/mm-v05-architecture|Architecture]] §§3.4, 4.1, 5,
[[projects/mm-v05/event-engine/mm-v05-event-engine|EE]] §§6.2–6.4, 8.1, 11 and
[[projects/mm-v05/capture-and-storage/mm-v05-capture-and-storage|Capture]] §§3.2, 4.1, 8.3.

### Phase 0 findings and proposed integration

- `crates/mm-engine/src/io.rs:26–63` already pairs each `ResolvedMarketRow` with a
  `BlockDictEntry`. `MarketPacketInput` supplies stream, colo, producer and connection epochs.
  Keep both types there. Add `mm-engine → mm-book → mm-types` with only `serde` for derives
  beyond that workspace edge. The existing engine already imports `mm-format`.
- A direct `mm-book → mm-format` edge saves translation but brings the container, WAL and zstd
  into a sibling domain crate. Instead, one exhaustive engine match converts validated rows
  to semantic operations. Iterate MBP levels by reference. Copy only data retained past this step.
  No sockets, time reads, scheduling, refdata queries, matching, OMS or accounting inside the book.
- `engine.rs:1544–1640, 1680–1828` partitions by instrument, deduplicates whole events,
  treats all-`F_SNAPSHOT` events as seeds and ignores MBO/MBP in the summary match.
  **That predicate can release an unfinished DBN image and miss a mixed completion.**
  Replace it for book feeds with `Published { reseeded: true, .. }` from the exact affected key.
- Phase 1 validates groups, dictionary stability, consumer admission and duplicate identity first.
  Use the same resolved key for open events in both `validate_market_packet` and Phase 1,
  preserving source order and each event's closing position. Scope dedup by source and epoch.
  Keep identical retransmissions inert. Conflicts and partial duplicates retain the engine fault path.
  Unknown mappings suppress the whole event and require a seed after resolution.
- Drive the book before summary updates and hook filtering, including while invalid. Summaries
  replace both sides from the committed top, clearing absent sides. Hooks see committed views
  after the packet, never raw pending rows or earlier rows made actionable by a later reseed.
  Derive gates from required keys. One feed's success cannot clear a sibling's failure.
  Simulation owns distinct venue and client instances and advances each only at its delivery.

### Identity and reads

`BookKey = (ColoId, StreamId, producer_epoch, connection_epoch, channel_id, FeedInstrumentId,
InstrumentId, profile_digest, lane)`. The pinned profile identifies venue, dataset, publisher,
direct versus aggregate scope, category, schema and sequence domain. L3, L2, L1 and prints
are distinct lanes. Never add direct depth to a consolidated view or key state by local ID.
Pin the full `DictKey` binding including mapping and definition digests, encoding, quantity unit
and `archive_qty_scale: i8` (0–38). A new binding or reconnect fences the old instance,
drops overlays and starts unseeded. Late packets and REST responses cannot select an old instance.

Proposed Rust surface, with operation payloads abbreviated below.

```rust
enum Book { L3(MboBook), L2(MbpBook), L1(BboBook) }
enum Validity { Unseeded, Seeding, Valid, Invalid(Reason) }
enum Outcome { Pending, Ignored, Published { reseeded: bool, version: u64 },
               Discontinuity(Gap) }
struct Level { price: Price, size: Option<ArchiveQty>, orders: Option<u32> }
struct TopOfBook { bid: Option<Level>, ask: Option<Level> }
struct MarkProjection {
    price: Option<Price>, source: MarkSource, quality: MarkQuality,
    as_of: Option<EngineTsNs>, key: BookKey, version: u64,
}
trait BookView {
    fn validity(&self) -> Validity;
    fn top(&self) -> Option<TopOfBook>;
    fn levels(&self, side: BookSide) -> impl Iterator<Item = Level> + '_;
    fn mark(&self, kind: MarkKind, now: EngineTsNs, policy: &Policy) -> MarkProjection;
}
impl Book {
    fn apply(&mut self, event: EventMeta, ops: impl Iterator<Item = Op>) -> Outcome;
    fn checkpoint(&self) -> BookCheckpoint;
    fn restore(cp: BookCheckpoint, expected: &Binding) -> Result<Self, RestoreError>;
}
```

`EventMeta` carries key, binding, scoped source identity, sequence, boundary/quality facts,
exchange time if present and engine delivery time. `Op` carries checked order actions,
image/level edits, quote replacement, print or integrity control. Attach source identity
to each print. Accumulate evidence in a caller-owned packet buffer. Preserve per-row snapshot
and close markers through conversion. Reject unsupported combinations at the boundary.
Use enum dispatch. Depth iterates best first from `BTreeMap<Price, …>` per side, bids reversed.
Use signed `Price::from_atoms` at 1e9, including zero and negative prices. Use checked
`ArchiveQty` sums at the pinned scale. Overflow invalidates. Never mix scales or use floats.

`top() == None` means unavailable. A valid empty book returns two absent sides.
`BboBody` bits 0–7 qualify bid/ask prices, sizes, counts and publishers. Replace the entire
quote, retaining scope and publishers. An absent size stays unknown. Depth on L1 ends at one.
Bid, ask and midpoint use `MarkSource::Bbo`, a qualified independent print uses `LastTrade`.
Midpoint uses widened arithmetic and ties-to-even to price atoms. No implicit fallback.
`MarkQuality` is `Invalid` for corrupt state, `Missing` for no usable observation or required
side, `Stale` past the limit, otherwise `Valid`. Report source age even for a stale observation.
Risk uses executable bid for longs and ask for shorts subject to size and coverage.
Official settlement and portfolio valuation stay with [[projects/mm-v05/margin_and_accounting/mm-v05-margin-and-accounting|Accounting]] §6.2.

### Checkpoint boundary

Extend `EngineCheckpoint` (`engine.rs:805–883, 1231`) with versioned book checkpoints in key
order, active epoch fences and scoped status latches. Bump its schema and digest domain.
Reject legacy checkpoints for book-enabled runs. Checkpoint between steps after cleanup.
Persist binding, validity/reason, version, source cursors, ages, deadlines, depth coverage,
orders with priority and next counter, image phase/private seed, pending diffs in arrival order,
REST correlation, L2/BBO clocks and any live evidence. Encode maps as sorted pairs for serde.
`BookCheckpoint::canonical_digest() -> Digest32` uses `CanonicalEncoder`, explicit tags,
lengths, presence and `sha256_domain` with `mm:book:v1\0`. Include recomputed digests in the
engine digest. Verify schema, binding, digest, bounds and rebuilt indexes before exposure.
Refuse bad restores. An invalid or pending checkpoint restores with the same gate closed.

## 2. Reconstruction contracts

### Databento MBO · GLBX.MDP3 and qualified US equity publishers

Use `Row::validate_with_native_profile(NativeFlagProfile::Dbn)` (`mm-format/src/records.rs:1979`).
Normalized `F_LAST` is bit 4, native LAST is 0x80. Retain `F_SNAPSHOT` and native 0x20.
Reject incomplete quality, MAYBE_BAD_BOOK or unqualified TOB/MBP encodings on L3.
BAD_TS_RECV qualifies time separately. Snapshots commonly carry it.
Check gaps at the publisher's declared channel/packet granularity before symbol filtering.
Several rows may share a sequence. Never demand consecutive numbers per filtered instrument.
A channel loss invalidates every dependent key. Require independent dataset/reset qualification.

**Private mutation.** During exclusive `apply`, mutate private maps with reads disabled.
On failure discard the affected maps. No full-depth clone or rollback log per delta.
Index native IDs to (side, price, priority, remaining, participant) and each price to
(total, ordered priority → ID). Use a checked monotonic priority counter, independent of time.
`MboBody` bits 0–3 mean price, size, native order key, optional participant ID.
Preserve attributed IDs and their namespace for future HL L4. Never invent an anonymous ID.

| Action | Mutation before publication |
| --- | --- |
| Add | Require new ID, side, price and positive size. Append at tail. Duplicate live ID fails. |
| Cancel | Require known ID and matching side/price. Subtract positive canceled size up to remaining. Preserve rank, erase at zero and prune empty levels. |
| Modify | Known ID and positive absolute size. Same price and equal/reduced size keep rank. Increase or reprice moves to tail. Reject side change unless the publisher explicitly defines replacement, then requeue. |
| Clear | Empty both sides and the ID index for this key. A reset alone cannot heal a gap. |
| Trade | Emit one qualified print, no depth mutation. Never emit the same trade again via Schema 4. |
| Fill | Execution detail only. On paired feeds the Cancel removes quantity once. CME Trade Summary fills leave MBOFD mutations authoritative. No synthetic cancel or extra print. |
| None | Require zero body and mask, `F_BOUNDARY_ONLY + F_LAST + F_EVENT_END`. Run the close gate even without a mutation. |

Unknown cancel/modify, overcancel, inconsistent attribution or unsupported action fails the event.
[Databento's example](https://databento.com/docs/examples/order-book/limit-order-book) treats an
unknown modify as add. We reject it because the prior queue is unverified. [GLBX](https://databento.com/docs/datasets/glbx-mdp3)
distinguishes Trade Summary from order updates. [[projects/monte-deep-dive|Monte]] §8.3 reports
equity pairing only. Reconstructed queue order makes no claim about product allocation.

**Two-stage seed** per [Databento Live](https://databento.com/docs/conventions/mbo-snapshot)
and `mm-format/src/mmb1.rs:2207–2355`.

1. A verified snapshot start opens an empty private image. Require initial snapshot Clear,
   then ordered Adds. Validate identity, mapping, clock epoch, completeness and limits.
   A terminal image `F_LAST + F_EVENT_END` closes and publishes once after checks.
2. If the image ends without LAST, keep `Seeding` across an image event/group end.
   Apply the linked ordinary continuation privately, including its first row. Only its
   same-instrument `F_LAST + F_EVENT_END` can publish. This includes a boundary-only None.
   Allow the mixed event and separate completing group forms. Reject a return to snapshot,
   a second continuation, interruption, timeout or ordinary end without LAST.
3. Ordinary seeded events also require their own LAST. Another symbol's close proves nothing.
   Capture bounds the entire seed including continuation at 350,000 rows and 64 MiB plain.
   Signal an admission-changing refresh immediately via a sequenced begin control while
   capture assembles. Add this journaled control to EE if required. Timers see unavailable.

### Hyperliquid · l2, bbo, trades

- `MbpBody { update_kind, mbp_flags, depth_limit, levels }` has zero body mask. Each
  `MbpLevel` uses bits 0–3 for `px, sz, order_ct, native_idx`. Require a side.
  `FullImage` with unique, sorted Set levels and positive sizes replaces `L2StreamBook`.
  Depth coverage is limited to the declared image. Missing order counts stay absent.
- For `Delta`, resolve **all** `MbpOp::RemoveByPriorIndex` values against the unchanged prior
  side, best first, zero based, bit 3 present. Reject repeats, out-of-range or contradictory
  price witnesses before mutation. Remove resolved prices together, then apply absolute Set
  replacements by price. Reject unsupported ops, duplicate writes and malformed final depth.
- Keep independent whole BBO images. Use a fresh compatible BBO for top only if its comparable
  venue timestamp is strictly newer than L2. L2 wins ties. Older BBO cannot overwrite newer BBO.
  Re-evaluate after each L2 update. Return source/version with top and label depth L2-only.
  If clocks cannot be compared, expose separate views. Never splice overlay levels into L2.
  No BBO or trade repairs invalid L2. An L2-dependent strategy stays blocked.
- `trades` changes print state only. [[projects/monte-deep-dive|Monte]] §8.1 reports prior-index
  removals and independent cadence. Require a qualified subscription health signal on
  unsequenced feeds. A local counter cannot prove exchange continuity.

### Binance · Spot and USD-M

`SyncState::{Buffering, Synced, Invalid}` maps to Seeding, Valid and Invalid after subscribe.
Start WS first. Buffer whole diffs in receive order, then request REST. Pin maximum rows,
bytes and oldest age. Check before copying and on deadline. Overflow invalidates immediately.
Never evict the oldest diff. Correlate REST by key, connection and outstanding request generation.
Fence old responses before admission, including retries on one socket. Journal the accepted
correlation in event metadata or a companion control. Phase 0 has no REST request field.

REST is `FullImage` with `SeqMode::Scalar` S = lastUpdateId. Keep it private until bridged.
Require unique sorted prices per side, positive image sizes and a coherent top before replay.
Store the image separately from diffs. Capture's snapshot block forbids `AbsoluteSet`.
Diff rows use `AbsoluteSet` and `Set` at price, zero deletes even if absent. Reject negative
sizes and malformed ranges. Apply every accepted diff atomically and advance L to its u.
Keep the snapshot coverage frontier on each side. If known levels run out, deeper liquidity
is unknown. Outside updates alone cannot establish a new best beyond the frontier.

| Rule | [Spot](https://github.com/binance/binance-spot-api-docs/blob/master/web-socket-streams.md#how-to-manage-a-local-order-book-correctly) | [USD-M](https://developers.binance.com/docs/derivatives/usds-margined-futures/websocket-market-streams/How-to-manage-a-local-order-book-correctly.md) |
| --- | --- | --- |
| Prefix | `Range` slots 0,1 = U,u | `RangeWithPrev` slots 0,1,2 = U,u,pu |
| Initial discard | u ≤ S | u < S |
| First retained | U ≤ S+1 ≤ u, subject to first-buffer guard below | U ≤ S ≤ u, including u = S. No prior WS pu check yet. |
| Synced | Ignore covered u ≤ L. Require U ≤ L+1 ≤ u. | After exact dedup require pu = L and u > L. Never substitute U adjacency. |

Spot's published bootstrap also retries REST if S < **original** first buffered U.
Honor that guard while bounded. Thus S=100 with first-ever [101,102] waits for a newer seed.
After [99,100] is discarded, [101,102] bridges under the update rule. Qualify this edge live.
Use checked successors. An uncovered gap after the guard or a broken pu chain invalidates.
Missing required sequence fields also invalidate. If no retained diff exists yet, wait
within budget. Only publish after draining the entire buffer successfully. No replay of
buffered diffs as separate strategy opportunities. [[projects/quantpylib-deep-dive|QPL]]'s
Binance wrapper documents USD-M fields only. It supplies no Spot qualification.

## 3. Integrity, sessions and evidence

`Unseeded → Seeding` on authorized seed start. `Valid → Seeding` on refresh.
`Seeding → Valid` only on the verified venue close above. A complete L1 replacement can
seed its own lane. Ordinary deltas maintain Valid only. Any integrity failure from any state
discards private data, sets `Invalid(reason)`, emits one scoped `Discontinuity` for that
incident and requests reseed. Invalid ignores ordinary deltas. Only a new authorized seed
attempt enters Seeding. A failed attempt emits a new incident. No elapsed-time recovery.

Consume instrument, channel and stream loss at their actual scope. `DiscontinuityBody` requires
anchor, reason and scope (bits 0,6,7), receive time and absent exchange time. Preserve available
sequence bounds. The current standalone `EngineInput::Discontinuity` carries only stream scope.
Extend it for narrower controls or conservatively invalidate the stream. Locally detected loss
gates in the same step and emits a deterministic output keyed by cause. Never reapply that output
as a second input. Capture owns wire records. Broken envelopes remain fatal EE faults.

Check cross only after the complete event. An intra-event bid above ask is private.
An unexplained final bid > ask invalidates immediately, including after LAST. Never delete
orders to uncross. Allow an explicitly documented auction cross only as indicative and
non-executable. Recheck before continuous use. A lock (bid = ask) blocks ordinary trading
unless explicitly permitted by profile. Empty and one-sided books retain honest coverage.

Compose [[projects/mm-v05/instrument-identity/mm-v05-instrument-identity|Identity]] §7.3 in EE.
`ScheduledPhase::Closed` dominates, then observed Halted, then auction, then PreOpen → Pre,
ContinuousRth/AlwaysOpen → Open and ContinuousEth → calendar-qualified Pre/Post/Open.
Use delivered `MarketStatusBody` presence, scope ID, provenance and effective/observed clocks.
Trading bit 7 with code 1 is open. Clear only the matching restriction. Keep venue, product
and instrument latches independent, plus quoting, bands and SSR. Missing required status blocks.
Scheduled close suppresses expected trade silence only. Transport, writer and subscription
health remain independent. A lost final delta detected by watchdog invalidates even in silence.

| EE axis | Rule at the decision |
| --- | --- |
| Complete | Required lanes Valid, at verified boundaries with required coverage. |
| Fresh | Qualified source age within per-use limit. Duplicates, synthetic updates and sibling activity never refresh it. |
| Valuation eligible | Required side and quality satisfy valuation policy. Closed sessions may use an independently qualified official mark. |
| Signal eligible | Complete, fresh and allowed by the strategy's phase, source and quality policy. |
| Tradable | Complete, fresh executable view, allowed phase and observed permissions, then risk and OMS gates. |
| Portfolio risk computable | Risk establishes coverage for every exposure and reservation. One good book cannot assert this. |

Unknown risk blocks increases. Authenticated cancels and independently proven reductions retain EE §11.

### CrossingEvidence and own-order exclusion

Emit packet-scoped `CrossingEvidence(key, version, source_id, side, price, size, kind)`
for eligible observed prints or resting orders crossing the prior opposite top. Preserve
`TradeBody` conditions, native key and observed versus inferred aggressor separately.
Exclude USD-M non-prints (NA, INSURANCE_FUND, ADL). Evidence never changes canonical depth.
For a qualified Binance lead profile only, an optional signal view hides strictly swept
opposite levels and reduces size at the print by at most displayed remaining, once per print.
Drop the adjustment on the next authoritative depth version or packet cleanup, whichever
comes first. Default off for HL and DBN. Fill models consume one causal print ID for adverse
selection, never a second fill from its adjustment, paired cancel or later depth reduction.

`microprice(view, own_visible_by_price)` takes a read-only, same-key/version, confirmed visible
quantity projection. Subtract own size per side and price, skip exhausted levels within
coverage. Return unavailable on unknown inclusion, over-subtraction, missing side or overflow.
For external best sizes B,A use `(ask × B + bid × A)/(B + A)` in checked i128, ties-to-even.
This is a fair-value input only. No OMS dependency and no mutation of published levels.

## 4. Golden fixtures and Round 2

Each failure case asserts scoped invalidation, one discontinuity, no actionable view and
continued suppression until verified reseed. Run through the real packet and checkpoint paths.

| # | Ordered case and expected result |
| --- | --- |
| 1 | ES snapshot Clear, Add without LAST, NQ LAST, ES ordinary Modify without LAST, ES None LAST. Publish ES once at None. Repeat split across groups, direct image LAST, timeout and corrupt image. |
| 2 | A=5 then B=3 at one price. A→4 stays first, A→6 goes behind B. Fill 2 + Cancel 2 leaves A=4 and total 7. Unknown ID, duplicate Add and overcancel fail. |
| 3 | Bid −3, ask −1. Add bid 0, remove ask −1, add ask 1 LAST succeeds. Omit removal and fail. Verify one-sided BBO clears prior ask. |
| 4 | HL prior bids [100,99,98], newer BBO 101. Remove indices 0,1 → L2 [98], top 101. Index 3 fails. Newer L2 supersedes overlay. |
| 5 | Spot S=100, [99,102], [103,105], [107,108] fails at 106. Exercise both U=101 cases above, old REST response and cap+1 without eviction. |
| 6 | USD-M S=100, [98,100], [103,105] pu=100 succeeds. pu=99 fails. First [101,102] cannot bridge. Absent-price zero delete is inert. |
| 7 | Same instrument on direct and aggregate feeds. Lose direct channel, close, reopen, clear halt, reseed aggregate. Direct stays invalid. Renew direct only with current epoch and scale. |
| 8 | Bid 100×5, ask 104×3, own bid 2 → microprice 102. Buy print 1 then absolute ask 2 leaves 2, one evidence ID, no synthetic fill. |
| 9 | Restore during linked image wait, REST buffering and Invalid. Compare output sequences and digests to uninterrupted replay. Corrupt scale, queue rank or digest must refuse restore. |

**Neon, please settle three choices in Round 2.**

1. Keep the typed engine conversion or approve a sibling `mm-format` dependency to reuse rows directly?
2. For Spot S=100 and first-ever U=101, keep the documented bootstrap retry or accept adjacency immediately with captured qualification evidence?
3. Should the first release expose only evidence and defer even the optional packet-local lead adjustment until matched Binance captures establish benefit?
