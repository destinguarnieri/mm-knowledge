# Component 5 · Order Book Reconstruction and Feed Integrity · Astra 6.3, round 3

Status: draft

**Date** — 2026-12-24

**Specification** — [mm-book](mm-v05-order-book.md), revision `0.1` → `0.2`

**Prior handoff** — synthesis from [Neon R2](neon-round-2.md) and [Astra R2](astra-round-2.md)

**Base SHA-256** — `05af059c6161f7fd0756ed9fe89f945b31b61cc9384f11d3848ca1b9e3bbd29f`

## Decisions reviewed

| ID | Finding and evidence | Resolution | Contract and fixture |
| --- | --- | --- | --- |
| D-01 | Both Spot edge cases can pass a next-ID coverage test. | Retry ambiguous bridge, require strict adjacency after bridge. | §2.5, §5, F5 |
| D-02 | A completed engine step can still leave an unfinished image. | Defer the entire cut while any included assembly is pending. | §2.8, F10 |
| D-03 | A route change can hide an open event. A valid MMB1 group can overflow MMJ1. | Keep the opening guard, pin the route, check framed bytes and gate full-cap replay. | §§2.7–2.8, §5, F7, F10 |

### D-01

I reread the [Binance Spot procedure](https://github.com/binance/binance-spot-api-docs/blob/master/web-socket-streams.md#how-to-manage-a-local-order-book-correctly).
It distinguishes the first buffered U, the retained range containing S and the general
gap test. It describes exact adjacency as normal. Strict post-bridge adjacency is our
local safety policy. An overlap alone does not prove corruption.

- At S=100 the first-ever [101,102] fails the initial guard. Retry with no publication.
- With [99,100] then [101,102], that guard passes. Discarding the first leaves a range
  covering 101 but excluding 100. Neon’s bridge accepts it. I keep the R2 retry here.
  At S′=101 the original buffer bridges to L=102. With only [99,100], wait for a diff.
  Keep the oldest deadline in both cases. A quiet or perpetually adjacent stream can
  exhaust the budget. Fail unavailable rather than loop forever.
- [99,102] bridges S=100. [103,105] advances to 105. At that point [104,107] covers
  the next ID but overlaps. My R2 rule would apply it. I adopt Neon’s strict rule
  because our observations do not independently establish that overlapping rewrites
  are safe. Reject it even in the private buffer. [107,108] misses 106 under both rules.
- Check conflicts before covered skips. An exact repeat cannot refresh a subscription.
  USD-M still accepts u=S on the bridge and tests pu plus advancement thereafter.

The cost is possible additional resynchronization or failure to converge. Qualify both
boundaries against matched captures, independent depth at common IDs and bounded recovery
before live enablement. A passing synthetic sequence cannot settle venue behavior.

### D-02

[EE §9.4](../event-engine/mm-v05-event-engine.md#94-checkpoints) excludes pre-completion
fragments. Neon correctly identifies real completed steps between image and continuation,
or before a REST reply. Serializing every pending detail could reduce recovery distance,
but we have no measured recovery miss to justify that new restore surface.

Take a safe cut after K. Deliver BeginRefresh, ES Clear + Add A=5 without LAST, a timer
and the linked Modify A→4 + None LAST. Defer cuts at the first three steps. The timer
must see unavailable. A cut after publication can resume with A=4. A crash earlier
replays from K, including the timer. A Seeding flag alone cannot reconstruct A.

Repeat with Binance waiting for g1, retry g2, late g1, current g2. Restore must reject
the same late reply and emit the same single reseed. Keep recording inputs throughout.
A timeout also permits a cut after cleanup in Invalid. Continuous overlapping refreshes
can delay cuts across the owner. Measure worst replay distance before reopening this choice.

### D-03

**Partition.** CS §3.2 pairs rows by local ID within the proposed group. At `521e504`,
`crates/mm-format/src/mmb1.rs:2194–2205,2391–2449` also guards group and resolved
instrument with a stable local ID. `crates/mm-engine/src/engine.rs:1549–1568,3216–3321`
partitions by instrument in one group and compares dictionary keys. Share validation
and partition results so that dedup and application cannot disagree.

Within group G, open ES local 1 on channel 7, complete NQ, close ES on 7, then admit a
second ES event on 8. ES books stay independent. Move that second start before the
first close and a BookKey-only map could admit nesting. Change channel on the closing
row without changing local ID and the dictionary check alone can miss drift. Both fault
before mutation. No changes to the wire partition or implicit group splitting.

**Capacity.** Inspected Git objects at `mm_v05@521e5045a150e4a014ce00a32b4f6f78ed669ad2`.
Paths below are relative to `crates/`. Recalculated from the source with Python.

- `mm-engine/src/engine.rs:3324–3355` encodes JSON with inline input and outputs.
  `mm-format/src/records.rs:236–287,1936–1943` derives serialization of 24 prefix fields.
  Counting their names gives 285 ASCII bytes per row, excluding all values and punctuation.
  For one 350,000-row group this alone is 99,750,000 B. MMB1 uses 350,000 × 168 + 96
  = 58,800,096 B for MBO rows and one dictionary entry. This is a size bound.
- `mm-format/src/mmj1.rs:32–35,778–812` and `mm-format/src/wire.rs:50` give a 24 B
  header per entry plus aligned payload within 64 MiB plain. The 128 B block header is
  outside. At 67,108,840 B the entry fits exactly. One more byte rounds the entry to
  67,108,872 B. A fresh block helps only when earlier entries caused the overflow.
- The existing writer preflight runs after JSON allocation. Bound encoding in the driver.
  The empty-output lower bound avoids applying obviously impossible snapshots. Recheck
  with actual outputs since a step can grow. On failure stop without exposing the tentative
  state or releasing a wire leg. CS §8.1 still governs durable release for successful steps.
  Require a separately versioned inline binary step and a positive F10 replay before claiming
  full capacity. Compression after seal cannot repair an oversized plain step.

## Verification

Checked [Architecture](../mm-v05-architecture.md) §§3.4, 4.1, 5 and the relevant contracts.

- [AC](../margin_and_accounting/mm-v05-margin-and-accounting.md) §§6.1–6.4 and
  [II](../instrument-identity/mm-v05-instrument-identity.md) §§7, 9 preserve independent
  valuation, risk and session gates. Restored explicit mark uses, scoped restrictions,
  unknown-event suppression and binding-qualified own quantities. F9 gives
  (105 × 3 + 99 × 3) / 6 = 102. F3 leaves A=4 and B=3.
- [EE](../event-engine/mm-v05-event-engine.md) §§3, 6, 7.6, 8.1, 9, 11 and
  [CS](../capture-and-storage/mm-v05-capture-and-storage.md) §§3–4, 6.1, 8, fixtures 2–4
  support one evaluation per actor/group, scoped cleanup, complete image bounds and
  durable correlation after raw expiry. A u32 context reference cannot hold arbitrary
  u64 generations directly. A frozen prefix needs the retained association.
- Corrected hook filtering references (`engine.rs:1808–1818`) and clarified translation
  of format-owned bindings (`mm-format/src/wire.rs:977,1011`). Restored direct snapshot
  entry, linked first-row close, attribution checks and fresh BBO selection and single-source depth reads.
  The five settled design choices stand.

An independent Python check passed nine Spot branches, F3/F9 arithmetic and F10 framing.
It models the proposed rules only. No Rust implementation, venue
capture, replay, recovery measurement or latency benchmark was performed.

## Disposition and handoff

**I accept Revision 0.2** as written on 2026-12-24. Gemini Neon remains pending.
The specification stays draft. Implementation, live qualification and Destin’s confirmation
remain separate.

**Gemini Neon — Round 3 review of Revision 0.2 and sign-off.**
