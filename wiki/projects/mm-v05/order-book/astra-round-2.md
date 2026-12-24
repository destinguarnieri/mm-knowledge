# Component 5 · Order book reconstruction and feed integrity · Astra 6.3 Round 2

Status: draft

**Independent cross-examination** · 2026-12-24 · Design review only

## Reviewed inputs

Read [[projects/mm-v05/order-book/neon-round-1|Neon R1]] (N) and
[[projects/mm-v05/order-book/astra-round-1|Astra R1]] (A) in full after the roundtable
instructions, cross-examination template and evidence standard. **Strict independence** —
I did not read, list, search, stat or otherwise inspect Neon’s concurrent Round 2 file,
any other concurrent Round 2 output or any summary of them.

Checked [[projects/mm-v05/mm-v05-architecture|Architecture]] §4.1 and the confirmed contracts
[[projects/mm-v05/margin_and_accounting/mm-v05-margin-and-accounting|AC 0.4]] §§6.1–6.4,
[[projects/mm-v05/event-engine/mm-v05-event-engine|EE 0.3]] §§3, 6, 7.6, 8.1, 9, 10.3, 11,
[[projects/mm-v05/instrument-identity/mm-v05-instrument-identity|II 0.3]] §§7, 9 and
[[projects/mm-v05/capture-and-storage/mm-v05-capture-and-storage|CS 0.3]] §§3–4, 8, fixtures 2–4.
Inspected Git objects at `mm_v05@521e5045a150e4a014ce00a32b4f6f78ed669ad2`.
Below, E = `crates/mm-engine/src/engine.rs`, I = its sibling `io.rs`, F = `crates/mm-format/src/`,
S = `crates/mm-sim/src/scheduler.rs`. Venue links are primary documentation read this turn.
Examples are hand traces and a byte bound. No build, replay, latency measurement or live qualification.

## Findings by question

| Prior ID or question | Position | Evidence or counterexample | Proposed disposition |
| --- | --- | --- | --- |
| N Q1 / A Q1 · dependencies | Agree on types only | I:26–63 owns resolved rows. Engine manifest has format and refdata, no book yet. | Add engine → book → types. Borrow through one exhaustive semantic adapter. |
| N Q2 · FIFO | Choose ordered priorities | Unlinking a known slot leaves ID lookup, price maintenance and capacity to solve. | Ordered ID, price and per-level priority maps first. Benchmark before an arena. |
| N Q3 / A Q3 · lead | Defer adjustment | At equal milliseconds either interpretation can be wrong. | Evidence only on every venue. No projected deduction in v1. |
| N §1.2 · isolation | Amend both | Same instrument, channel 7 lost, channel 8 reseeded. An instrument latch admits the wrong book. | Stable route plus fenced generation and binding. Keep source identity distinct. |
| N §1.2 · reads | Amend | CS permits price alone and empty BBO. E:1780–87 retains absent sides. | Optional size, replace both sides, distinguish unavailable from empty. |
| N §2.1 · image | Agree on wait, dispute intermediate LAST | F/mmb1.rs:2224–30,2293–97 closes at the first normalized LAST. | One image, at most one completing ordinary event. |
| N §2.1 · cancel, prints | Amend | A correct ID with wrong side still passes an ID-only decrement. Fill need not be a print. | Validate witnesses. Only an eligible Trade updates last trade. |
| N §2.2 · HL | Dispute splice | A newer top says nothing about survival of the older second level. | Separate top selection and single-source depth. |
| N §2.3 / A Q2 · Spot | Dispute strict live adjacency | L=102, [102,105] covers 103. First-ever U=101 at S=100 separately triggers retry. | Keep bootstrap guard. Accept advancing live overlap. Qualify boundary below. |
| N §2.3 · REST | Amend | Two requests can share a socket and snapshot ID. | Fence outstanding request before dedup, retain the correlation for replay. |
| N §§3.1–3.3 · gates | Amend | Equal timestamps can advance. A closed market can have a dead socket. A lock has zero spread. | Separate progress, age, session, spread and portfolio permissions. |
| N §3.4 · own size | Amend | All of best and part of next are ours. A top-only answer must stop. | Walk only verified own coverage, otherwise unavailable. |
| N §1.3 / A §1 · restore | Amend both | Seeding alone loses pending diffs. EE §9.4 excludes pre-completion fragments. | Defer unsafe cuts. Version the engine and journal integration explicitly. |
| N F1–F9 / A 1–9 | Extend | Equal final top can hide an earlier trade, stale sibling or lost queue rank. | Compare ordered admissions, evidence, outputs and state through restore. |

### Q1 and Q2 · Minimum implementation

`mm-format/Cargo.toml` includes zstd and crc32c. A book enum literally borrowing
`&MbpBody` from that crate would violate the chosen edge. Translate presence-qualified scalars
and iterate borrowed levels into book operations. Keep framing, DBN flag validation and
calendar lookup outside. Reject unsupported semantics. N’s line count and allocation target
are estimates. E:1808–19 already clones admitted and filtered rows. Extract shared records
only if a second independent adapter demonstrably duplicates schema handling or parity drifts.

Use side-specific signed price maps, best first without negation, checked totals, monotone
checked priority → ID per price and ID → location plus remaining size and attribution.
For a retrieved order, cancel costs logarithmic lookups without scanning the queue.
Revisit safe indexed slots only after representative GLBX and equity bursts with deep queues,
middle cancels and reprices miss a declared allocation or tail-latency target attributable
to these maps. Require identical logical FIFO digests and measured improvement (EE §10.3).

### Identity, admission and publication

- Route by colo, stream, channel, feed instrument, canonical instrument, profile and lane.
  Pin publisher, dataset, category, schema, sequence domain and direct/aggregate scope.
  Keep one authorized producer/connection epoch pair plus complete resolved `DictKey`
  per active route. An epoch tag outside the map works if checked **before every use**.
  Supersede the old route on remap, including a changed canonical ID. Late data cannot
  switch the active generation back. Venue and client simulation advance independently.
- At equal scale a definition or mapping digest can change. Fence on any binding change,
  including encoding, quantity kind/subject or scale. F/wire.rs:975–1004,58 checks 0–38
  in this build. E:2464–2518 checks the visible binding and spec. Suppress a whole unknown
  event with opaque loss, never replay it on hot-add. A conflicting known binding faults.
- **Correction to A §1.** Do not widen the event partition blindly to the full book key.
  F/mmb1.rs:2391–2432 guards group + instrument and stable local ID. E:1549–68,3216–3321
  tracks instrument within one group and compares dictionary keys. Keep the opening guard,
  additionally verify local ID and resolved route throughout. Changing channel mid-event
  cannot start a second independent open event. Reject unsupported interleavings upstream.
- E:166–225 lacks colo and uses sequence slots + ordinal or frame + ordinal. Two symbols
  with independent IDs [10,12], channel 0, ordinal 0 can collide. Use descriptor-scoped
  source identity before book mutation, including symbol where native numbering is per symbol.
  Preserve row and expansion identity. A split source row needs a stable expansion ordinal
  or comparison of the entire ordered expansion, never a fresh capture ID per retransmission.
  E:287–311 hashes quantity subject alone and excludes synthetic/quality bits from the
  normalized boundary mask (E:118–24). Cover unit kind and decision-relevant flags too.
  Whole exact repeats count once as no-ops. Conflicts and partial duplicates remain EE faults.
- Apply admitted events privately in source order with publication at their own close.
  E:1630–32,1694–1715 releases on all-snapshot + event end. Replace that predicate for
  book lanes with a validated, generation-specific reseed result. Derive availability from
  required keys. An ignored invalid delta followed by a seed in one packet must never reach
  hooks as a valid delta via E:1814–19’s final instrument filter. Pass committed observations
  only, with at most one decision per subscribed actor per group (EE §§3.4, 6.4).
- N’s transition output is useful. My single outcome omitted observable refresh start.
  Journal a sequenced start when admission changes during capture, even before any row
  arrives in EE (CS §4.1). Timers then see unavailable. An interrupted assembly emits
  `IncompleteTransaction` once, discards work and requires a verified seed. A local book
  failure gates immediately and emits one scoped incident, never a second replay input.
  Retain the receive anchor and no exchange stamp for loss. I:272–82 and S:1200–37 lose
  channel specificity. Carry scope through both or conservatively invalidate the stream.
  Malformed envelopes and unverifiable replay still stop on the EE fault path.

### MBO · what proves completeness

[Databento snapshots](https://databento.com/docs/conventions/mbo-snapshot) start with Clear
then zero or more priority-ordered Adds. Empty Clear + LAST is a complete empty seed.
BAD_TS_RECV is expected there. Validate with `NativeFlagProfile::Dbn` explicitly
(F/records.rs:1122–49,1979–2017). E:3227–30 calls generic validation and S:1082–1104
defaults to Generic. MAYBE_BAD_BOOK requires incomplete quality, which blocks publication.
Reject unsupported TOB/MBP forms. Check continuity at the qualified publisher/channel unit
before filtering. CS fixture 4 has seq 42 twice with distinct ordinals. Scalar mode alone
proves neither strict row increase nor per-symbol adjacency. Keep snapshot and live anchors distinct.

1. Begin ES refresh from Valid. Clear, Add A=5, snapshot event end without LAST. NQ LAST in
   its own group and an ES timer cannot release ES. The old all-snapshot test could.
2. Apply linked ordinary Modify A→4 then zero-body None + boundary-only + LAST + event end.
   Publish ES once with 4. Repeat as one mixed event without the earlier event end. The old
   predicate misses that reseed. A first ordinary row carrying the actual LAST can itself close.
3. Require the link to the verified unit, same binding and clock epoch. Reject a second image,
   rows after LAST, return to snapshot or completing ordinary event ending without LAST.
   F/mmb1.rs:2274–2354 permits a mixed event or a linked continuation, including across groups.
   S:1123–59,1327–35 delivers groups separately. Retain that linkage through delivery and
   replay. Never infer it merely from the next row for ES. No intermediate normalized LAST.
4. CS §4.1 bounds the whole unit including dictionary and completion at 350,000 rows and
   64 MiB plain. Ordinary blocks use 16,384 and 4 MiB. N’s illustrative 4,096-row limit
   would reject a valid 50k image. Use the applicable bounds and a sequenced time deadline.

[DBN reconstruction example](https://databento.com/docs/examples/order-book/limit-order-book)
and F/records.rs:1067–1118 separate economic checks from zero-filled wire slots.
For this profile require side, price, positive size and ID presence for Add/Cancel/Modify.
A bid 100×5 then Cancel A ask 100×2 or bid 99×2 invalidates without publishing 3.
A matching partial cancel leaves 3 at old rank. At one price A=5 then B=3, Modify A→4
keeps A first, A→6 moves behind B. Reprice requeues. Reject side change, duplicate live ID,
unknown Modify (stricter than the example), overcancel or conflicting participant.
Trade 2 + paired Fill 2 + Cancel 2 leaves A=4, total 7 and one print. Fill alone updates
neither depth nor last trade. Do not duplicate the MBO print via schema 4. Qualify each
publisher’s actual pairing before enabling it. Queue reconstruction implies no fill allocation.

### Reads and Hyperliquid

`top() -> Option<TopOfBook>` distinguishes unavailable from valid empty. Each side is
optional with price, optional size and optional count. Preserve scope, publishers, scale,
source key/version and qualified clocks. Derive spread state. After 100/102, a BBO with
only bit 0 and bid 101 gives bid 101 of unknown size and no ask, never 101/102 or size zero.
Then mask 0 gives an empty BBO (CS §3.2, F/records.rs:586–622). Replace summaries too.
Expose coverage alongside a best-first walk. L1 stops at one. No executable size from missing data.

[HL subscriptions](https://hyperliquid.gitbook.io/hyperliquid-docs/for-developers/api/websocket/subscriptions.md)
specify `l2` image up to 20 per side, then prior-index removals followed by price replacements.
One small ordered array per side suffices. Resolve every removal before editing. Reject absent
index bit 3, duplicate or out-of-range indices, inconsistent witnesses and unqualified ops.
Require unique ordered positive image levels and qualified absolute updates. Changed sizes
without counts lose the count. The generic MBP enum alone cannot authorize zero deletes here.

- At t=10 bids [100,99,98], at t=11 BBO bid 101. Two possible current ladders are
  [101,100,99,98] and [101,97]. Splicing asserts 100 in both. Return 101 for a qualified
  top query only. Depth stays explicitly t=10 L2. A joint current walk is unavailable.
  Remove prior indices [0,1] → [98]. Index 3 invalidates L2 even with a healthy BBO.
- Require compatible aggregation and comparable clocks. Fresh strictly newer BBO wins
  as a whole, including null sides. L2 wins a tie by policy. Reject stale regressions
  as overlay candidates. No top selection heals a depth gap. Uncomparable views stay separate.
- `WsTrade.tid` hashes the order pair. Use (block time, coin, tid) within source scope.
  Two blocks may reuse tid. Neither a gap counter nor a cadence assumption follows from it.

### Binance · separate synchronization from continuity

Use the [Spot procedure](https://github.com/binance/binance-spot-api-docs/blob/master/web-socket-streams.md#how-to-manage-a-local-order-book-correctly)
and [USD-M procedure](https://developers.binance.com/docs/derivatives/usds-margined-futures/websocket-market-streams/How-to-manage-a-local-order-book-correctly.md).
S denotes REST lastUpdateId, L the last applied u. Validate mode, fields, U ≤ u and checked arithmetic.

| Case | Spot · Range | USD-M · RangeWithPrev |
| --- | --- | --- |
| Bootstrap | Retry if S < original buffered U. Drop u ≤ S. | Drop u < S. First retained must cover S inclusively. |
| S=100 | First-ever [101,102] retries. [99,102] succeeds. | [98,100] bridges even at equality. [101,102] fails. |
| Live L=102 | [102,105] advances. [104,105] misses 103 and invalidates. | [103,105] pu=101 fails. pu=102 succeeds. |
| Progress | After conflict checks ignore covered u ≤ L. Require U ≤ L+1 ≤ u for advancement. | After exact dedup require pu=L and u>L. Reject pu=102, [99,101] at L=102. |

Spot calls exact adjacency “normally” true. It also says the first retained range should
contain S, while its general update rule accepts coverage of S+1. **Amend A §2** —
[99,100] discarded then [101,102] is ambiguous at bootstrap. Retry within budget by default.
Enable that adjacency branch only after matched capture versus independently verified depth
qualifies it. This does not tighten live overlap. Ignoring covered live equality on Spot and
requiring strict live advancement on USD-M are local defensive policies. Never regress L.

Subscribe WS, retain original U, buffer whole diffs in arrival order with count, bytes and
oldest-age caps. A cap of two admits two and fails before copying the third. No eviction.
Deadlines run in silence. Retry cannot renew the oldest deadline. Keep the scalar FullImage
private until bridged and the entire buffer drains successfully. No retained diff means wait.
Validate each event, apply absolute Set quantities, zero deletes even if absent, reject negatives.
A failed tail publishes nothing. Separate image and diffs (F/mmb1.rs:2249–72). If limited bids
[100,99] disappear, a new bid 97 cannot exclude unseen 98. Report exhausted coverage and reseed.

Request g1 times out, g2 starts on the same socket, g1 returns S=110, g2 returns S=105.
Only g2 can enter synchronization. Reject stale responses before source dedup without poisoning
healthy current state, even when both S values match. Accept once against active route, epoch,
attempt and request generation. Journal issuance, expiry and correlation in versioned inputs.
I:44–63 lacks this evidence. Historical replay needs an immutable response/cause association
keyed by scoped capture identity, retained after raw expiry. Without it refuse that profile.

### Q3 · Evidence lifetime and own-order exclusion

Ask 104×3, observed buy 1, then depth with the same millisecond. An unrelated bid update
may precede the trade in venue truth, so `>=` can clear too soon. Absolute ask 2 may already
include it, so `>` can show 1. Waiting for a later stamp has no 1 ms upper bound. A TTL,
unrelated sequence or new depth version cannot prove causal inclusion.

Emit scoped `CrossingEvidence` with causal ID, origin, prior key/version, side, price, size
and observed versus inferred classification. Preserve eligible crossing-order evidence separately
from prints. Exclude USD-M NA, INSURANCE_FUND and ADL. No synthetic depth, fill or last trade.
Expose through phases 1–2 and clear in phase 3 for that packet domain only (EE §§6.4, 7.6).
Reopen a signal-only projection if matched Binance captures show repeatable incremental benefit
and no double deduction across ties and reordering. Bound any future projection by the next
authoritative depth version or packet cleanup, whichever is first. Only a documented common
sequence could establish causal reconciliation. Never alter canonical reads.

Use a caller-supplied confirmed visible quantity lookup by side and price, same key, binding,
scale and version. Explicit zero differs from unknown. Skip fully owned levels only inside
verified coverage. Unknown inclusion, excess, stale version, missing size or exhausted side
returns unavailable. No OMS import. N’s single-price input can safely stop at depletion.
For bids 100×2, 99×5 versus ask 105×3 with own bids 2 and 2, external best is 99×3.
Microprice is 102. Ignoring the second own quantity gives 102.75. For external sizes B,A,
round `(ask × B + bid × A)/(B + A)` once to price atoms with checked i128 and HalfEven
(`mm-types/src/fixed.rs:814–16,1245–59`). No mixed-time walk. Fair value and collars only.

### Gates and marks

- A lock is distinct from a cross. Preserve 100/100 as structurally valid, block ordinary
  execution by default pending explicit venue permission. Check crosses at each complete
  event. A transient private cross can resolve. An unexplained final cross invalidates.
  Only qualified indicative phases may retain a cross with invalid BBO mark and no trading.
  Recheck on exit **before** a timer can act, even without a new LAST. Pre alone proves nothing.
- CS §8.3 separates transport, subscription advancement and writer health. Distinct authentic
  IDs at one timestamp advance progress without making an old source mark younger. Synthetic
  images, repeats and siblings cannot reset it. Require independent change-only health.
  Suppress expected trading silence only at certified closure. No blanket PreOpen exemption.
  Staleness blocks use. Confirmed loss invalidates until verified reseed, including across close.
- II §7.3 gives Closed precedence, then Halted over active phases. Keep scoped status and
  permission latches with observed/effective times, bands, auction, quoting and SSR.
  E:1983–2003 merges venue/product into one boolean. Venue halt then product open must
  remain halted. Clear only a matching explicit restriction. Missing required evidence blocks.
- Book projects requested bid, ask, mid or qualified print with optional price, source,
  quality, observation time, age at decision, key and version. Missing side → Missing,
  corrupt/crossed → Invalid, over-age → Stale. Never silently substitute a print.
  AC §6.2 uses executable bid for longs, ask for shorts, open mid for NAV and separately
  qualified official settlement/close when closed. Keep each source’s own quality.
- **EE owns composition.** Report complete for required valid covered lanes, fresh by use,
  valuation by chosen mark policy, signal by strategy and phase, trading by executable view
  and permissions, portfolio risk by all exposures and reservations. Attach session, validity,
  quality and age to each decision. A gapped closed equity can retain qualified settlement NAV.
  A healthy future cannot establish portfolio risk with a missing option mark. Apply declared
  unavailability policy, block unknown increases and preserve AC §6.4 cancel/reduction rules.

## Changes to my own position

I withdraw the optional first-release lead adjustment, unconditional post-discard Spot adjacency,
full-key event partition and automatic checkpointing of private image fragments. I adopt N’s
explicit transition reporting and book checkpoint domain. Ordered priority, independent depth,
generation fencing, own-price coverage and verified reseed remain my recommendations.

## Synthesis guidance

**Checkpoint boundary.** EE §9.4 permits only completed steps after cleanup. Use book schema 1
and `mm:book:checkpoint:v1\0`, engine schema/domain v2 (E:37–40,805–980,1127–57,1231–68).
Encode tagged, length-delimited logical state in key and price/FIFO order. Include binding,
profile, generation fences, validity/reason, version, sequence and dedup state, coverage,
orders and next priority, qualified clocks, deadlines, prints, BBO/L2 and scoped latches.
Exclude scratch, derived indexes and packet impulses. Bind recomputed book hashes into engine
state, verify manifest/prefix, schemas, limits, uniqueness, sums and rebuilt indexes before use.
A v1 engine checkpoint lacks books. Refuse it for book runs. Defer cuts while private image
or REST buffers are needed. Replay from the preceding safe cut. If measured recovery targets
require mid-sync cuts, specify complete normalized pending state or verified deterministic
reread first. A Seeding flag alone cannot reproduce the next close.

**Journal size is a separate gate.** E:3324–55 serializes inline JSON. Counting the 24
derived `RowPrefix` field names (F/records.rs:236–287,1936–43) gives 285 ASCII bytes per row
before punctuation or values. A single 350k-row group fits MMB1 at 58,800,096 plain bytes
with one binding. Field names alone need 99,750,000 bytes in one step, over the 67,108,864
plain JBLK limit (F/mmj1.rs:778–812, F/wire.rs:50). This is a lower bound, no benchmark.
Require step-size preflight and fail closed before release. Version changed journal inputs
separately from checkpoints. Qualify a bounded inline binary step encoding for large groups
before claiming full-cap replay. Preserve whole groups, resolved bindings and CS §8.1 durability.

**Golden acceptance.** Keep both nine-case sets, merge overlaps and add the cases above to
F1–3 (mixed close, empty seed, same sequence, wrong witnesses), F4–5 (phantom depth,
same-socket retry, overlap, cap and coverage), F6–8 (scoped clear, lock, equal-ms evidence,
multi-level own size) and F9 (journal cap, pending-cut refusal, corrupted rank and binding).
Run through MMB1 → delivery → EE → MMJ1. Compare ordered outputs, evidence IDs, gates,
versions and final canonical digest from start versus restore before refresh, after recovery
and while invalid. Assert one incident per failure, zero premature decisions and successful
reseed of only affected lanes. Keep unqualified venue branches disabled.

**Handoff** — Independent cross-examination complete. The coordinator should synthesize after
both responses finish, retaining the disputed bootstrap edge and replay-size gate explicitly.
