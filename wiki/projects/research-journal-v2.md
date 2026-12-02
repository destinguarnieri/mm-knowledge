# Research Journal v2

Status: draft

**Product decision for review · December 2, 2026.** Give each study a readable research document that the researcher and agent maintain together. Open it to learn what worked, where it worked, what failed, and what is worth doing next. Select a finding to see the runs, chart window and original reasoning behind it. An agent should be able to record an experiment in one write and resume a study in one read.

The pilot is [[opposite-bid-trend|Opposite Bid Trend]]. It has two distinct research questions, strong results worth highlighting, experiments worth parking, chart-specific observations, and historical ADX findings awaiting a replay. The existing [[research-journal|v1 project and persistence contract]] supplies the identity, permissions and immutable history for v2.

**Cloud migration.** Once a study is adopted, its journal records are the authoritative copy of its narrative and history. Stable IDs resolve through the service. The frontend and MCP must work when the original wiki checkout is gone. Image handling, including any future object storage, is deferred beyond both milestones.

## What opening a study should feel like

| Where I land | What I can answer there |
| --- | --- |
| **Overview** | What are we trying to achieve? What are the strongest findings? Under what conditions? What is open, and where should the next session start? |
| **Named section** | Show me Static execution, Dynamic ADX or Forecast-sized overlay. Give me the highlights, selected comparisons, issues and parked ideas for this question. |
| **Evidence for a finding** | Which run was the control? What changed? How did return, Sharpe and drawdown move? Open the saved chart at the candles the author discussed. |
| **Journal** | Show the dated observations and decisions in order, including the original text, evidence and any later correction. Let me filter to this section. |

For example, opening **Forecast-sized overlay** should immediately tell me that smaller UNI distributions lifted net return from 52.57% to 93.00% and also deepened drawdown. Selecting that finding should show the 25% and 10% runs beside each other. The direct-sized EMAC run belongs in a separately labeled benchmark row. A chart observation about the February decline should open at that decline. Today the reader has to reconstruct those relationships from prose and UUIDs.

## What authors can maintain

| Object | Minimum useful content | Behavior |
| --- | --- | --- |
| Study | Title, objective, current summary, next action and blockers | One existing work item becomes one study. Preserve status and completion criteria. The overview shows selected findings across sections. |
| Section | Stable ID, title, order and editable Markdown | Authors choose headings and optional subsections. Renaming or moving a section preserves its links and history. An author can patch one section without resending the study. |
| Entry | Note, finding or decision, body, optional section, tags, topics and evidence | Quick notes require only the study, kind and text. An entry can record a failed test or a decision to park it, with a reason to revisit. Original entries remain readable. |
| Highlight | A pinned finding or decision, with an author-chosen order | Pin to a section or the overview. The pin references the entry so qualifiers and subsequent corrections remain visible wherever it appears. |
| Related document | Title and stable reference, attached to a study and optionally a section or entry | Read by document ID. Return separate content and indexing states so the reader can distinguish readable text, a link-only citation and text awaiting indexing. A passage link opens the matching document and heading or passage. |
| Comparison (milestone 2) | Named question, ordered saved runs with roles, chosen metric columns and interpretation | Reuse the same comparison from a section or finding. The author picks the control, variants and optional benchmark. Each row links to its saved run. |
| Focused chart reference (milestone 2) | Run, asset, interval, UTC start/end and optional saved pane names or caption | Open the existing chart at that window. Preserve the requested window and identify unavailable series or missing artifacts. A whole-run link is sufficient when no window matters. |

Markdown supports headings, bullets, emphasis, links, fenced code blocks and real tables with aligned numeric columns. An author can combine a few sentences with a dense table and maintain the raw journal below it. A finding with outstanding evidence, such as the reported ETH 4H result without an ID, can be recorded immediately and labeled as reported. A saved-run link can be attached when it is found.

## Three everyday workflows

### 1. Finish an experiment once

From a saved run or the MCP, choose the study and section, write the finding and attach the control and variant. Optionally pin it and update the next action in the same save. A one-line observation takes one write regardless of whether the author has a comparison to attach. Repeating the write after a timeout yields the same entry. A compound save either records the entire requested change or leaves the study as it was.

In the comparison, read standard metrics from the saved runs. Include net return, Sharpe and close-to-close max drawdown by default, and let the author add or remove columns such as turnover. Surface differences in scored dates, venue, instrument, interval, costs, sizing and effective strategy settings when available. If settings or artifacts are unavailable, display that explicitly. Claims of identical candles or forecast values require a recorded check of those series. A separate author annotation can explain derived observations such as the fraction of cap held at a reversal and identify their source.

### 2. Revise a conclusion without losing the research

When ADX smoothing changed, ten original saved runs still described the old implementation. The conclusion about the current strategy needed revisiting. Let the author mark the affected findings **needs replay**, provide the reason once, and link the historical runs. The overview, section, comparison context and search results should carry that qualification. Static and EMAC findings keep their own status.

After a replay, append the new finding, link the original and replacement run for each completed pair, and mark only the reviewed claims current or superseded. A reader arriving at the old finding can follow its replacement. A reader arriving at the new one can inspect the original. Correcting a typo, superseding a conclusion and recording a pending replay should each convey what actually happened. Retain author, time and explanation.

### 3. Pick up a study or find an old experiment

A fresh agent requests the study overview and gets its objective, ordered section index, current highlights with qualifications, blockers and next action. A section read returns just its narrative, pins and evidence references. A complete journal read is available separately for audits. Looking up “underwater wait” should recover the decision on cutting and rebuilding shorts, the tested conditions and the reason it was parked. Looking up a full run ID should return the findings and comparisons that used it, even if the current summary omits it.

Authors can attach multiple topics and tags to an entry. Topics describe recurring research questions, such as capacity management. Tags identify techniques or conditions, such as underwater wait. Before introducing a term, agents look up the existing vocabulary and reuse a term when it fits. Find can match all supplied topics and tags across accessible studies, with optional text or entry kind. Searching by these fields alone works without embeddings.

The same underlying reads support the frontend. Study, section, finding and comparison each have a shareable internal link that survives a rename. Search hits open the relevant entry in context. Keep cursor position and section selection when a background refresh arrives. A stale edit retains the local draft and offers a reload or reapply.

## Agent contract

These are proposed operations. Tool names can follow the existing work-item vocabulary. The number of calls and the shape of the result matter more than the names.

| Operation | Inputs and result |
| --- | --- |
| Find | Accept a natural-language question, exact text or full run ID, with optional study, section, kind and status filters. Search narratives, entries and indexed related-document content. Return authorized hits with excerpts, stable passage or entry references, study context and applicable qualifications. Exact text and run-ID lookup work as soon as the corresponding records commit. |
| Read | Study ID and view. Overview is compact by default. Section, comparison, individual entry and paginated history can be fetched directly by ID. Full historical state snapshots are available on explicit revision reads. |
| Read all entries | Given a study ID, return all authored entries and corrections oldest first by immutable event sequence. Pin the first page's study version for the traversal. Each page returns that version, total entry count, cumulative returned count, a completion flag and a continuation cursor when more remain. Include full bodies, evidence references and correction links as of that version. Keep per-event state snapshots in the explicit revision view. |
| Read related document | Resolve a stable reference to its title, associations and content availability. Return readable text by passage with continuation for long documents. For a link-only citation return the reference and its availability. |
| Record | Study, entry kind and body, plus optional section, evidence, comparison, pin, qualification or pickup change. Return the accepted event ID, IDs for created objects, version and frontend links. |
| Edit | Patch named fields by stable ID, reorder sections or pins, and link revisions. Omitted fields retain their values. Explicit clearing is distinct from omission. Content edits check the expected revision and return actionable conflict details. |

Store and index searchable passages and their embeddings in PostgreSQL. Tie each passage to its owning object and content revision. When text changes, exact retrieval uses the committed revision immediately and semantic retrieval exposes pending indexing until the new passages are available. Retire stale passages from results. Apply the reader’s permissions to both retrieval paths before exposing excerpts, counts or document text.

Two agents can append independent observations without overwriting each other. A stale write editing the same content reports a conflict and preserves both the accepted revision and the caller's ability to retry. Keep v1 actor attribution, idempotency, authorization and transactional history. Resolve saved-run metrics and chart artifacts using the current reader's run permissions. A journal reader without run access sees an unavailable reference and can still read the authorized journal narrative.

## Milestone 1 · A complete, searchable study

This milestone ships independently. The frontend presents a research document with an ordered section index, author-selected highlights, related documents and the underlying journal. The MCP can record, find, read and revise that material. Findings can link directly to saved runs from day one.

| Acceptance check | Demonstrate with Opposite Bid |
| --- | --- |
| Author and resume | Open Static and Dynamic independently. Render a numeric table and a fenced code block. Append a finding with run links, pin it and update pickup in one call. An identical retry creates one event. Rename a section and follow its existing link. Resume in one bounded overview read. |
| Qualify the evidence | Mark the affected ADX findings pending replay. Follow the qualification from a pin or search hit and read the original entry. The reported ETH 4H observation can still lack a run ID. Static retains its independent conclusions. |
| Find by meaning and by exact reference | Ask “Did we try freeing capacity when trades stopped cycling?” and recover the underwater wait decision. Find a known run by its full UUID. Retrieve a relevant passage from the linked inventory-risk notes, with a link back to that passage. Exact lookup still works while embeddings are pending. |
| Read the complete journal | Force several pages and append an entry between pages. Following the cursor returns every original entry exactly once, in order, with the final count equal to the first page’s total. A fresh traversal sees the later append. An empty study returns zero entries and a completed result. |
| Read related documents | Attach the inventory-risk notes to Static and cite a passage from a finding. Read it from both clients by stable reference. Show a separate link-only citation and a readable document awaiting indexing. Document access rules apply to both reading and search. |
| Bring existing research into a study | On request, an agent uses the regular journal tools to bring over the narrative, entries, ordering, run references and provenance. Once stored, the study and its documents remain readable without the wiki checkout. Existing v1 items, IDs and events remain accessible. |

## Milestone 2 · Compare runs and inspect the candles

| Acceptance check | Demonstrate with Opposite Bid |
| --- | --- |
| Compare saved runs | Show the UNI 4H distribution control `ba18d935`, variant `b26d8502` and direct benchmark `b87f2e98` in labeled rows. Store full IDs. Verify return, Sharpe and drawdown against the saved runs, expose the settings difference and link to the finding. |
| Open a focused chart | From the February observation, open the specified UTC window and inventory panes for each retained run. Identify missing artifacts or series and keep the run link usable. |

Synchronized chart replay and cross-study dashboards remain later candidates. The two milestones can be accepted separately from a fresh agent chat and from the frontend.

## Implementation in the working tree

December 2, 2026. Both milestones are implemented in MM v04. Stable study links, the v1 event history and existing IDs survive the additive migrations. The standalone MCP runbook documents the v2 read, record and retrieval tools. PostgreSQL stores the passages and embeddings. Semantic indexing requires a configured embedding service.

The original Opposite Bid pilot covered seven sections, twenty entries and two related documents. The disposable PostgreSQL pilot verified preview, idempotent adoption, complete journal traversal, qualifications, document citations and the UNI comparison against the three saved runs. Browser checks used synthetic authentication and stubbed responses. The local application database was subsequently migrated to `c931eb72da64`. Both preexisting studies and all 12 events were preserved. The running local frontend serves the v2 actions. Authenticated MCP overview, history and exact search passed against the browser-owned v1 study. A live Opposite Bid preview resolved all 39 saved-run references. Destin subsequently removed the dedicated adoption workflow. An agent can bring selected research over with the regular authoring tools when requested. The pilot was previewed only. Semantic indexing remains pending.
