---
name: engineering-roundtable
description: Coordinate an engineering design roundtable across independent peers using Markdown rounds and one evolving specification. Use for independent investigations, cross-examination, synthesis, outside review, alternating revisions, a disputed decision or mutual sign-off. Avoid invoking for ordinary code review or implementation.
---

# Engineering roundtable

Two peers have equal design and editing authority. The person directing the project sets objectives, constraints, participants and product decisions. The assigned turn determines who can edit the spec. A synthesizer, outside reviewer or tie-breaker has only the authority the user gives them.

Work one requested turn. Never impersonate the other peer, initiate another model's turn, send material externally or infer permission to implement from design approval. A request to read, advise or review stays read-only unless the user asks for a written round, a spec edit or recorded acceptance.

## Start or resume

1. Identify the component folder, the user's requested action, your identity in this discussion and the peer names. Use existing files and instructions. Ask only if a missing assignment would change what you can read, write or sign. An outside reviewer may run the same model as one peer.
2. Follow local project instructions. List filenames **before** reading round content. Check the independence rules below before searching the folder or loading summaries. Read the relevant architecture, accepted dependencies, scope and reference audits. Prefer primary evidence for contested claims.
3. Use the existing shared spec and naming conventions. A placeholder or empty file is not a completed synthesis. Once a spec exists, its review state drives progress. Read the current revision, open decisions and applicable prior rounds. After a reorganization resolve stale paths from the actual folder. If the spec and the latest completed handoff conflict, reconcile the evidence before editing.
4. For a fresh component, use one folder, one shared spec and `<peer>-round-<n>.md` files. A round counts discussion turns for each peer. A revision identifies the exact technical text. They advance independently. Keep completed rounds immutable. Correct mistakes in a later round. Never overwrite a completed round on retry.

## Choose the assigned activity

For a new collaboration, default to parallel investigations in round 1 and parallel cross-examinations in round 2. Then synthesize once, include any requested outside review, and alternate peer turns starting in round 3. Respect the user's existing sequence and resume where they left off. Use only the resources for the current activity.

- **Independent investigation** — Each peer works in parallel from the common brief and evidence. Do not read the other's current round or summaries of it. Use [investigation](assets/independent-investigation.md).
- **Independent cross-examination** — Once both investigations are complete, examine both prior rounds. Address the other peer's strongest claims and open questions. Do not read the other peer's concurrent response or its summary until both finish. Use [cross-examination](assets/cross-examination.md). If already exposed to a concurrent response, disclose it and label the review informed.
- **Synthesis** — The assigned participant, including a guest, consolidates completed rounds into the [shared specification](assets/specification.md). Preserve alternatives and unresolved decisions. Drafting confers no continuing role or acceptance. Skip creation if a substantive shared spec already exists.
- **Outside review** — Compare the synthesis with the completed rounds and accepted dependencies. Identify missing agreements, lost dissent, invented consensus, unsupported claims or complexity. Return a short prioritized review with exact locations, decisive examples and minimal fixes. Do not start peer revisions, consume a peer's turn or sign for them.
- **Alternating revision or acceptance** — Use [the turn procedure](references/turns.md) and [review round](assets/review-round.md). One peer at a time may challenge, amend or accept the current revision. Both peers can edit on their respective turns. When no substantive change is needed, accept as written.
- **Tie-break** — Use [dispute resolution](references/disputes.md) for a specific impasse only when invited. No permanent third vote.

Apply [evidence standards](references/evidence.md) to investigations, synthesis and technical review. Adapt templates to the project, omitting unused sections. Never impose a new folder layout or migrate prior rounds just to use a template.

## Handoff

Verify affected files, links, examples and review state. Keep rationale in the rounds and the settled contract, unresolved issues and next action in the spec. Report the revision reviewed, outcome, evidence limits, changed paths and **one next action with its participant**. Give a short relay prompt when useful. Stop at the agreed handoff. If both peers accepted the same technical text, close design review and preserve separate verification or rollout gates.
