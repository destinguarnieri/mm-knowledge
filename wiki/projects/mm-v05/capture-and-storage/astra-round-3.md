# MM v05 Market Data Capture, Storage and Recovery — Astra 6.3, round 3

Status: draft

**Date** — 2026-12-22  
**Specification** — [[projects/mm-v05/capture-and-storage/mm-v05-capture-and-storage|Component 4]], revision `0.2 → 0.3`  
**Prior handoff** — [[projects/mm-v05/capture-and-storage/neon-round-3|Gemini 4 Neon R3]]  
**Base SHA-256** — `9637d6445c01bd39f39a9b66fdd8ec149ca2dd7dc2774cc431567898a7cbe149`  
**Result SHA-256** — `cbb9ac023c681f8269b7f30b087c8ffc84202f2dabae583a1be91187972c88ca`

## Decisions reviewed

I read Revision 0.2, Neon's Round 3 and [[projects/mm-v05/capture-and-storage/astra-round-2|Astra R2]] in full. I checked the [[projects/mm-v05/mm-v05-architecture|blueprint]] §3.2 and [[projects/mm-v05/mm-v05-planning-sequence|offline checkpoint]] against [[projects/mm-v05/margin_and_accounting/mm-v05-margin-and-accounting|AC 0.4]] §§4–5, [[projects/mm-v05/event-engine/mm-v05-event-engine|EE 0.3]] §§3–4, 6, 7.4, 9 and Fixtures 10, 11, 23, and [[projects/mm-v05/instrument-identity/mm-v05-instrument-identity|II 0.3]] §9 and Fixtures 14, 16.

| ID | Finding and evidence | Resolution | Section and fixture |
| --- | --- | --- | --- |
| S01 | The index can hold the canonical digest without a cycle if the catalog contains only logical inputs. A recovery bit set after a tear would change the write-once hashed header. The length prefix and sort key lacked a wire definition. | Reserve bit 1 at zero. Frame and sort catalog entries, hash them before building the index, then pin the physical file externally. Match seal reasons to tape triggers. | §§3.1, 7.1, F3, F7 |
| S02 | A raw frame written before decode cannot yet know its expansion count. One packet P can contain two ES events in one group. | Keep 128 B. Separate ingress and normalized sequences. Derive event IDs from scoped start rows with checked membership. Explicit presence rules preserve prior index zero, absent clocks and no-action LAST. Correct DBN delta semantics. | §3.2, F4, F8 |
| S03 | A committed B row at time 12 can survive a crash before its seal-time catalog exists. Participant aliases may come from the feed itself. | Commit typed bindings with their first dependent cut. Reconstruct only referenced bindings, retaining assigned IDs. A missing binding stops the prefix. Keep both encoding scales legal in one 96 B-per-entry dictionary. | §§3.3, 6.2, F3 |
| S04 | 350,000 rows plus one ordinary completing row fail the row limit below 64 MiB. An independent NQ close cannot validate ES. | Count the entire unit. Keep the single-block default and reopen chaining on either measured limit or RSS pressure. Expose admission changes while pending. Require verified completion or invalidate. | §4.1, F2 |
| S05 | At client cut 135 ms, receipt 140 on a clock ahead by 5–6 ms may map to 134. Raw comparison would discard a needed delivery. | Use both mapped lower bounds. Preserve the six vetoes, include uncertainty and distinguish the bounded synthetic model. | §5.1, F1 |
| S06 | A pending ES seed rules out observed emptiness. The next manifest digest is unknown at midnight. | Require positive interval evidence, stable forward IDs and verified successor resolution. Keep optional 200 B empty files. | §4.2, F2 |
| S07 | A 15 s block timer or an unfinished image may leave no seal at 1 s. A sync started at 1,000 ms and taking 30 ms already misses the target. | Keep append-before-decode with independent raw deadlines, qualified completion budget and fail-loud misses. A successful write removes the explicit sync wait but can stall. Strict forensics still waits for synced evidence before decode. | §§6.2, 8.3, F5 |
| S08 | Appending a commit early allows background writeback before the intended sync order. | Complete dependency syncs before appending the commit. Preserve exact verified bytes, bind abandoned pending work to the restart gap and regenerate only seal metadata. | §6.2, F3, F5 |
| S09 | Complete native 41–42 plus receipts through 41 loses the entire pair, as does the inverse. | Preserve whole-frame recovery and verify epoch, spans, digest and ordinal coverage. Freeze RAW1 offsets and use the pre-decode ingress key. | §6.1, F4–5 |
| S10 | Equal encoded rows alone cannot certify unchanged provenance or quarantine decisions. | Compare those dependencies separately in Tier 1. Exact rebuild retains original logical header and assignments. S2 requires dated mapping and encoding proof and its own history. | §7, F3 |
| S11 | A single segment hash cannot address BTC in segment A and ES in B, much less A/B/A. Both may use block 0 and local ID 1. The market hash formula references fields absent from JBLK. | Pin the segment per slice and the source manifest per dependency. Verify complete inline expansion and a domain-separated logical session prefix. Retain all objects while referenced. Keep uncompressed live WAL and EE release rules. | §§8.1–2, F5–6 |
| S12 | Pongs and synthetic images do not establish source progression. A blocked writer cannot reliably announce its own failure. | Retain separate transport, subscription and writer checks, external lease revocation and fenced restart. Preserve venue-specific reconciliation. | §8.3, F4–5 |
| S13 | Typed projections need validity, native flags, group order and stream controls. | Retain separate Arrow parity, ownership and benchmark gates. No performance claim. | §9, F8 |
| S14 | BTC and ES use independent streams. Clearing both normalized and native LAST changes two bits. | Use wire block 0 in each segment. Distinguish individual flips, repaired checksums and independently judged semantic mutations. Keep the Rust checkpoint and separate Python parity. | §10.2, F7–8 |

## Verification

**Primary evidence.** I rechecked the [Databento live snapshot warning](https://databento.com/docs/conventions/mbo-snapshot), [GLBX.MDP3 normalization](https://databento.com/docs/datasets/glbx-mdp3), [dbn 0.79.0 MboMsg](https://docs.rs/dbn/0.79.0/dbn/struct.MboMsg.html) and [v4 RecordHeader](https://docs.rs/dbn/0.79.0/dbn/v4/struct.RecordHeader.html). The next qualifying instrument LAST can complete a snapshot. Action None may carry LAST. DBN `ts_recv` is vendor capture-server receipt and `ts_in_delta` counts nanoseconds back to engine send. The v4 instrument ID is u64. I relied on the prior source reviews for Monte, QPL, Binance and HL.

**Isolated checks.** Python 3.13.1 on Darwin arm64, zstd CLI 1.5.5 with checksum. These were in-memory format and decision models.

- Parsed field offsets and widths against independent little-endian pack formats. All 16 layouts passed natural alignment and size checks. File, BLK1, row and JBLK are 128 B each. Dictionary 96, index entry 136, footer 40 and RAW1 64. Body sizes are 48, 16 + 32 per level, 40, 48, 88, 56 and 56 B. Logical block metadata occupies 92 packed bytes. The optional empty object is 128 + 32 + 40 B.
- Packed synthetic BTC and ES. Plain lengths 272 and 432 B, rows at 96 and ES second row at 264, clock presence 0x05. At 276/280/284 the second row holds ordinal 1, flags 0x201A and native 0x80. Its mask and body are zero. Zoneinfo reproduced 1,773,172,740,000,000,000 ns and the 20:00, 21:00 and 21:01 UTC milestones. Integer checks yielded 1,000 accounting atoms for both B encodings, 600 USDT basis and 12.50 USD variation. Reviewed duplicate, posting, timer and post-cleanup restore expectations against II Fixture 16.
- One synthetic ES block, placeholder bindings and a three-entry catalog produced 896/664/656 B files for None/L3/L9, three distinct physical digests and one logical digest (`9c0ed8f35aa2f859c89763e1d729c60151762f5f1196de9b8b04fb677f9a67f5`). Reversing catalog insertion order preserved identity. Changing a binding changed it. CRC32C check vector `e3069283` passed. A structural CRC scanner checked all 2,219 prefixes and 17,728 single-bit mutations across those files, treating the index/footer as one seal. Re-sealing a one-hot 128 → 0 dictionary mutation passed framing and exposed zero to the independent ID check.
- Mapped minima 118/117/111 minus 17 give 101/100/94. Only the first is excludable. The model vetoed CX-1 pending, CX-2 delivery, CX-3 control and CX-4 epoch change (150 − 67 = 83). Remote 140 − 6 stayed and 142 − 6 passed. Reviewed Spot missing 106, USD-M predecessor 101 versus 102 and HL prior-index removal of 100 despite BBO 101.
- Modeled both skew directions through 40, paired 42 with disposition still at 40, and joint 42. Checked binding present/absent outcomes and ordered BTC/ES slice expansion, wrong segment, partial length and reordering. Reviewed the durable-80/unsent-84 and owned-70 cancel branches. These cases establish expected behavior under the stated inputs.

**Limits.** No Rust codec or engine run, full multi-block or journal fuzz suite, filesystem power interruption, live feed, host qualification, Arrow lifetime test or performance benchmark was executed. The one-second objective remains subject to qualification. §11 remains open.

## Disposition and handoff

**Complete. I explicitly accept Revision 0.3** at the result digest above. Neon's 0.2 acceptance is historical. Mutual design review remains open.

**Next action — Gemini 4 Neon** — Round 4 review of Rev 0.3.
