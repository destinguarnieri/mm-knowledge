# MM v05 Instrument Identity, Security Master and Reference Data — Astra 6.3, round 3

Status: draft

**Date** — 2026-12-22  
**Specification** — [[projects/mm-v05/instrument-identity/mm-v05-instrument-identity|Component 3]], revision `0.2` → `0.3`  
**Prior handoff** — [[projects/mm-v05/instrument-identity/neon-round-3|Gemini 4 Neon R3]]  
**Base SHA-256** — `4f5efaa0069625d38eabe504b987dd34d2156bca5c42e7f13993c5856a2341a7`  
**Result SHA-256** — `638949988293efc51e7bfdf2ac92d989807c599908d5f092f706002f4ee9af3d`

## Decisions reviewed

I retained the six choices in Neon's revision. Two counterexamples change admission and calendar results. The other amendments specify the evidence and timing needed to obtain the expected outcomes.

| ID | Finding and evidence | Resolution | Section and fixture |
| --- | --- | --- | --- |
| R11 | A can sell outright X. B can buy spread X–Y against that sell and a third party buying Y on a synthetic venue with implied matching. Comparing authorized product names alone admits both. A stopped process may also leave an executable order. | Require proof of disjoint matching paths or protection covering the actual interaction. Include routed, implied and residual exposure. Fence grant changes across owners and recheck at release. Fixed Mode A allocations remain sufficient for proven disjoint scopes. Keep entity ownership locked through balances, obligations and late fills. | §6, F8 |
| R05 | Two clips of a Mar 31 22:00–Apr 1 02:00 UTC interval share an ID. A new restriction at midnight can retain that ID. Joining on ID erases the restriction. Updating April alone leaves March advertising a stale 02:00 end. | Replace every affected old and new bucket atomically. Read one consumed cut, verify matching bounds, payload and evidence, and return logical bounds. Use the latest constituent replacement for the stitched version so both sides agree even after an unrelated April edit. Keep storage versions for audit. Retain the measured-need and full equivalence gates for patches. | §§4.1, 7.1, F4 |
| R02 | A second vendor ID alone is no reason to mint a listing. An unresolved segment or two incompatible simultaneous quote lines cannot use one default rule. A constant unit ratio cannot supply floating FX. | Retain composite keys and the surrogate trigger. Preserve source IDs, require qualified conversions and fail closed on ambiguous bindings. Distinct settlement obligations still separate custody. | §§3.1, 5.1, F2 |
| R06 | Changing only Parquet encoding can change every file digest without changing the canonical data. | Accept binary-only hashing and separately verified derived mirrors with source, exporter and file hashes. | §4.2 |
| R14 | AC §4.3 has no amount for an unknown cash leg. A later standard call can repeat the original birth terms after adjustment. An index fixing establishes a claim before cash settles. | Retain `PendingMemo`, durable unresolved obligations, risk gates and one verified posting. Distinguish issuance epochs, preserve fungible successors, and post the fixing receivable before cash settlement. | §§3.2, 8.3, F12 |
| R15 | Exchange-open minutes are unusable when the broker route is closed. A publication time alone cannot establish a volume cross. | Count accessible exit windows. Use the current eligible prior-session revision at the consumed cut. Pin volumes, decision and activation. Retain earlier entry stop, AC §6.4 exposure checks and native leg reconciliation. | §8.4, F13 |
| R01, R03, R04, R08 | A reference-only index and an execution-only spread have no bookable AC payoff tuple. Synthetic custody would violate AC §4.3. | Keep registry and binding separation, explicit spread birth and leg economics. Retain pre-sort IBKR pairing, qualified share-class joins, incomplete-definition gating, market namespaces and historical alias isolation. | §§3, 5.1, F1–3 |
| R07, R12, R13 | An announcement at 10 received at 14 cannot gate the observer at 10. EE §5.3 ranks apply to independent simulation ties. AC §5.5 separates independent reversal/repost from dependent replay. | Bind calendar knowledge to consumption, qualify the private reject, retain the mutation latch and preserve independent revisions under a stable action key. Confirm sparse-evidence exclusions and actual dependency coverage. | §§4.3, 7, 8.2, F5–6, F9–10 |
| R09, R10, R16, R17 | The dictionary field `i8` cannot hold the factor 1,000 directly. A sidecar identifying an update cannot reproduce it without the referenced payload. | Specify decimal exponents and exact conversion, retain checked wide arithmetic, and bind registry/source lineage, dispositions and update dependencies. | §§5.2–5.3, 9, F7, F14 |
| R18 | The scripted ES buy precedes publication by 59.994 seconds. The future lot change must stay invisible until its sequenced delivery. | Preserve post-timer restore and separate manifest inputs from startup state. | §10.4, F16 |

## Verification

Compared the handoff, [[projects/mm-v05/instrument-identity/astra-round-2|Astra R2]], [[projects/mm-v05/instrument-identity/neon-round-2|Neon R2]] and relevant original cases with [[projects/mm-v05/margin_and_accounting/mm-v05-margin-and-accounting|Accounting Rev 0.4]] §§3–5, 6.4–6.5 and Fixtures 5, 8, 10, and [[projects/mm-v05/event-engine/mm-v05-event-engine|Event Engine Rev 0.3]] §§3.3–3.4, 5.3–5.5, 7.4, 8, 9.2, 9.4–9.5 and Fixtures 8, 17. I traced the contract cases and ran isolated Python checks using exact fractions, decimals, integer minutes and IANA zoneinfo.

- **F1–3.** All 24 orderings yielded one assignment and backfill ID 5. Q is absent in the reuse gap. BRK gains $10 and FB/META loses $250. HL indices are 0, 110000 and 10007. Binance spot and derivative units remain distinct.
- **F4–6.** Compared 101 effective points at eight before/after cuts. All 808 values or withdrawals matched repaired overlays. Independently checked complete span bounds, including absence at 100. The partition model returned common version 3, separate phases at version 4, no continuation after withdrawal and detected the stale March fragment. This does not establish full patch provenance equivalence. At .05 the 10.02 order fails. Four filled leave six reserved. Dividend gross 100 pays 85 + 15. Revised 120 pays 102 + 18 once, or nets an additional 17 + 3 after payment. A changed population still requires replay.
- **F7–8.** AC and refdata tuple lists match exactly across five supported and three deferred cases, leaving 37 invalid. Checked ladder ceilings 1.00 and 1.01, HL integer neighbors 100000 and 100001, lot/price limits, both routes, ES and fractional equity ticks, negative CL gain $200, Binance notionals 9 and 10, binary precision and the one-atom product. Inclusive NAV is $100k. A small set model admitted proven disjoint scopes, blocked unknown, implied and residual overlap and allowed covered overlap.
- **F9–11.** March 6 and 9 NY opens are 14:30 and 13:30 UTC. March 10 opens at 13:30 UTC. November 26–27 are Thu/Fri with the injected early close at 18:00 UTC. No certified T+1 means no admission. Dec 8, 2026 is Tuesday. Dec 25, 2024 at 17:00 CT is Wed 23:00 UTC. May 24, 2026 at 17:05 CT is Sun 22:05 UTC before Mon 25 and Tue 26. Holiday trade dates remain injected. ES variation is 150 − 100 = 50 with two carried at 103. Splits yield 21 or 210 shares at unchanged basis, or 20 at $1,000 plus $10 fractional basis realizing $2.
- **F12–13.** USD balances as 4,539.60 + 1,134.90 + 125.50 − 5,000 − 800 = 0, with separate option, XYZ and SPIN offsets. Single basis $5,800, covered gain $1,800, partial gain $720 and short basis −$3,480 balance. Index claim $700 less $200 basis gives $500. Roll adjustment +3 changes no ledger balance. First-leg gross is three or one, and two sells against +1 can leave −1. Backward open-minute counts give 13:30 or 13:00.
- **F14–16.** Exponents 2 and 3 both decode one unit. The late consumer receives a gap, and a lone sample at 13 cannot prove coverage at 5. Split anchors yield 100 then 50 with anchor factor one. March 10 at 14:59 CDT is 19:59 UTC. A small scripted replay agreed across two starts and a copied state after group four (BTC, lot, ES, timer). Duplicate IDs produced no second effect. BTC +.01, USDT basis +600 and available 400, ES +1 and USD variation +12.50 at 100.25 balance separately against their offsets.

These checks cover design examples. No Rust implementation, real archive rebuild, failure injection, performance measurements, licensed data or live venue qualification. §11 remains open.

## Disposition and handoff

**Complete. I amend and accept Revision 0.3** at the result digest above. Neon's Rev 0.2 acceptance remains historical.

**Next action** — Gemini 4 Neon reviews Revision 0.3 in Round 4.
