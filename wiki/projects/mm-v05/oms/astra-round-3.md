# Component 6 · Order Management and Execution Lifecycle (`mm-oms`) — Astra 6.3, round 3

Status: draft

**Date** — 2026-12-24

**Specification** — [Shared OMS specification](mm-v05-oms.md), Revision `0.1` → `0.2`

**Prior handoff** — [Gemini Neon R2](neon-round-2.md) and [Astra R2](astra-round-2.md), synthesized into unsigned `0.1`

**Base SHA-256** — `4efb4bbcc820f4cf3af5918da34b9b82d753b33e3eb134d45825f4229892af86`

## Decisions reviewed

| ID | Finding and evidence | Resolution | Section and fixture |
| --- | --- | --- | --- |
| D-01 | A can fill while B’s creation remains unresolved. A can also return to working while B’s send is ambiguous. | Nine states, one typed `ActiveReplaceLink` and independent `cancel_demand`. | §§2.2, 2.7, F2, F3, F10 |
| D-02 | Suppressing B locally and confirming cancellation of A produce one broker cancellation across two closed generations. | `Rejected(LocalSuppressed)` for B. Keep the unsent proof and treat any venue evidence as a contradiction. | §§2.2, 2.6, F3, F4, F6 |

### D-01 · Why I changed my Round 2 recommendation

I favored `PendingReplace(child)` because exhaustive matching forces a distinction between a cancel and an edit.
That helps while the parent is awaiting retirement. The operation can outlive that state.
Both encodings need evidence for each send, both endpoints and an independent cancel request.

Take a long position of 10 units, A selling 6 at 100, and B replacing it with 4 fresh units at 101.
Stage `A:C`, `B:S` and one link. Without verified exclusion, reserve 10.
Run these cases independently.

1. A fills all 6 before B has a result. Position falls to 4. A must be `F` and B can still sell 4.
   Storing the only child reference inside A’s pending variant would discard it on transition to `F`.
2. A’s cancel aborts before handoff. B’s send is ambiguous. Without competing demand A is `R`, B is `S`.
   Hold 10 and block edits on both. Testing only `state == C` misses this pair.
3. B is working before A’s cancel resolves. The child alone looks editable. Membership still blocks the next edit.
4. A native modify has left local control when a halt demands cancellation. The modify itself covers no cancel.
   On verified refusal of B with A preserved, ensure one standalone cancel for A unless already covered.
   Without that demand and with a proved live remainder, A returns to `R`.

A typed link survives all four cases. The transition table still distinguishes the wire operations explicitly.
Retain historical `replaces` after clearing the active link. A historical relationship alone cannot block a future edit.
Revisit the tenth variant if a qualified sequence requires different actions for identical states, link, demand and leg evidence.

### D-02 · Why I changed my Round 2 recommendation

`Canceled(LocalSuppressed)` would keep `Rejected` exclusively for venue refusals.
It would also place an unsent creation beside genuinely canceled orders that can have prior executions.
Both encodings require a reason code. Using `J` keeps both creation failures on the zero-execution path.
Count venue refusals by `J(VenueRejected)` only. A local batch rejection before commit allocates no generation at all.

1. Send A’s cancel. Veto B’s creation before handoff. Keep A in `C`, release B’s 4 and retain B’s tombstone.
2. A fills 2. Position becomes 8, A holds 4 and free sell capacity stays 4. Final cancel with cumulative 2 releases 4.
3. The audit shows one broker cancellation for A, zero broker refusals and one local suppression for B.
4. After restore, a venue ack for B alone triggers immediate `ReconciliationMismatch`.
   A valid physical execution still enters accounting once. Its duplicate has no second effect. Never erase B’s tombstone.

An aborted cancel concerns that request alone. It cannot mark the target order unsent.
A lost result after handoff supplies no local suppression proof.

## Verification

I reviewed both completed cross-examinations and the shared draft in full. The following dependency checks informed the same revision.

| Confirmed contract | Finding carried into `0.2` |
| --- | --- |
| [[projects/mm-v05/margin_and_accounting/mm-v05-margin-and-accounting]] §§3, 5.4–5.5, 6.3–6.4 | Preserve original attribution, separate gross leaves from portfolio margin and transfer only committed execution deltas. Unknown coverage never releases a hold. |
| [[projects/mm-v05/event-engine/mm-v05-event-engine]] §§3, 5.3, 7.3, 9, 11 | Keep atomic groups, venue-arrival snapshots, sequenced release evidence and the distinction between a halt after handoff and a lost result. |
| [[projects/mm-v05/instrument-identity/mm-v05-instrument-identity]] §§4.3, 5.3, 6–8 | Separate tick revalidation from an economic mutation. Include retained grants, implied matching paths, route evidence and the integer price exception. |
| [[projects/mm-v05/capture-and-storage/mm-v05-capture-and-storage]] §8.1 | Durable prefix covers dependencies. Journal failure stops new orders and preserves emergency cancellation. |
| [[projects/mm-v05/order-book/mm-v05-order-book]] §§2.6–2.8 | Preserve pin-specific inclusion, whole-step size checks and safe cuts. A private terminal can precede public removal. |

### Static source checks

Read-only inspection at `mm_v05@d1373b54fd6304ba15f6ea6d7429c2f943e7a23b`. Paths below start at `crates/`.

- `mm-accounting/src/ledger.rs:2083–2116` exposes `acknowledge_risk_halt(account_id)`. Revision `0.1` named a nonexistent `acknowledge_reconciliation`.
  Clearance must cover all account causes. The proposed fill contribution readback remains an implementation gate.
- `ledger.rs:1550–1560,1647–1656,1795,1883` distinguishes the bust’s own ID from the affected fill and drains pending revisions.
  Read the resulting contribution of the target fill. `mm-accounting/src/events.rs:165–170` hashes economic kind, so validate binding separately.
- `mm-engine/src/engine.rs:42–43,2351,2468,3297–3312` and `mm-sim/src/scheduler.rs:49` support the schema changes, exposure wiring and explicit reduction gates.
- `mm-refdata/src/snapshot.rs:2843–2851` lacks a route selector. `KNOWN_LIMITS.md` §2 also flags sub-unit conversion and fee-ordering limitations.
- `mm-book/src/view.rs:372–415` checks the pin and subtraction bounds. Both possible histories in F8 pass the size check.

### Independent arithmetic and limits

I checked fixture quantities with integer and exact rational arithmetic.

- F2 closes with 3 posted after one missing unit. Timer escalation leaves the gap open.
- F3 rejects 12 against 10. The split case preserves `10−6 = 8−4 = 4` free units until cancellation.
- F5 needed its starting credit. On buy 8, `2+1+2 = 5`, leaving 3. Replacement at 4 changes credit by −1.
  The independent overfill case books 6 against 5 and busting 2 leaves 4.
- F8 reproduces OB’s 102. Skipping the owned ask yields 104. External size 2 instead yields `616/6`, rounding to 103.
  Unknown inclusion withholds the result. F9 ends flat with +1 cash before fees.
- F10 preserves disjoint full keys across epochs and retains deferred cancel and missing-fill state.

These are design checks. No Rust suite, venue qualification, power-failure experiment or latency benchmark ran.
Implementation, the ten offline suites, review of that implementation and live qualification remain separate gates.

## Disposition and handoff

I explicitly accept **Revision 0.2** for design on 2026-12-24. I have no outstanding objection.
Gemini Neon remains pending. The shared specification stays draft until Destin confirms it.

**Next action** — Gemini Neon — Round 3 review of Revision 0.2 and sign-off.
