# Alternating peer turns

## Establish the starting point

Read the current spec and the preceding peer response in full. Check the requested role, phase, last completed round, revision and outstanding IDs. A numbered file can be incomplete. Use an explicit completion marker or the user's handoff where available. For a retry, confirm which artifacts already landed. Do not increment a round to hide a failed write.

If an outside review is pending, honor that boundary. If another participant is writing, keep the shared text untouched. When a peer's new response exists without the associated spec update, compare its recorded input and resulting revision against the actual content before choosing a base. Ask the user if the handoff remains ambiguous.

## Review the contract

Trace each unresolved issue to a section and an observable consequence. Check that previously settled decisions and worked examples survived synthesis. Look for changes outside the announced scope. Discuss the strongest alternative fairly. A decision may be accepted, disputed, awaiting evidence, deferred with a trigger, or reserved for the user. Never treat silence as agreement.

Use the smallest useful change. Avoid new abstractions without a concrete requirement or failing example. Reopen a settled decision only with a reason such as new evidence, an inconsistent invariant or a changed user requirement. Document the superseded decision and update affected examples together.

## Publish the turn

1. Record the base revision and a local snapshot or digest before drafting. Immediately before publication, recheck the spec and destination round file. If either changed unexpectedly, preserve the other writer's work and review the new base. Do not blindly overwrite or merge incompatible decisions.
2. Write only your own new round and the authorized spec changes. Record the base and result, issue IDs, evidence checked and decisions in the round. For a pure sign-off request, the acceptance row is sufficient. Never backfill a peer's round. If publication is interrupted, report which writes succeeded.
3. Keep a compact review state at the top of the spec with phase, current revision, peers, last completed action, open IDs, next participant and next action. Link to the relevant rounds using paths relative to the document. No separate coordination file is needed.
4. Make a single revision increment for a batch of substantive changes. Any change to semantics, requirements, ordering, defaults, supported behavior, failure policy or fixture outcomes requires a new revision. Record prior acceptances historically. They no longer count toward the current text. Keep the revision unchanged for review metadata, signatures and unambiguous formatting fixes.
5. Re-read the result. Check every stated resolution against the technical text, each changed example against its expected outcome, and the handoff against the next actor. Follow local verification and continuity rules.

## Close the design

Record only your own explicit acceptance, with date and exact revision, after reviewing the resulting text. A peer may amend and accept their own proposal if they explicitly approve the final text. Authorship alone never counts. A conditional acceptance, outstanding blocking objection or a signature on an older revision leaves review open. If the text is sound, avoid an extra revision just to acknowledge agreement.

Example: Peer A accepts 0.3. Peer B changes failure behavior and explicitly accepts 0.4. A's 0.3 signature remains historical. A reviews 0.4 and accepts without changing the revision. Both now agree on 0.4. Only the review status changes. Implementation tests, human confirmation and deployment permissions remain separate.
