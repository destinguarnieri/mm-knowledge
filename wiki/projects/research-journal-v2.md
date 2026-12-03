# Research Journal v2

Status: in progress

See [[research-journal-schema|Research journal schema]] for the current tables, edit rules and search contract.

**Product decision for review · December 2, 2026.** Give each study a readable research document that the researcher and agent maintain together. Open it to learn what worked, where it worked, what failed, and what is worth doing next. Select a finding to see the runs, chart window and original reasoning behind it. An agent should be able to record an experiment in one write and resume a study in one read.

The pilot is the [Opposite Bid Trend journal](http://localhost:5173/research-journal?itemId=e1aa4599-dfcf-575a-ac79-357e03d99823). It has two distinct research questions, strong results worth highlighting, experiments worth parking, chart-specific observations, and historical ADX findings awaiting a replay. The [[research-journal|v1 project]] records the earlier design. The current storage model keeps authored entries append-only and version-checks changes to the study.

**Study ownership.** When research has moved into the journal, continue its narrative and entries there. Stable IDs resolve through the service, including when the original wiki checkout is absent. Image handling, including any future object storage, is deferred beyond both milestones.

## What opening a study should feel like

| Where I land | What I can answer there |
| --- | --- |
| **Overview** | What are we trying to achieve? What are the strongest findings? Under what conditions? What is open, and where should the next session start? |
| **Named section** | Show me Static execution, Dynamic ADX or Forecast-sized overlay. Give me the highlights, selected comparisons, issues and parked ideas for this question. |
| **Evidence for a finding** | Which run was the control? What changed? How did return, Sharpe and drawdown move? Open the saved chart at the candles the author discussed. |
| **Journal** | Show the dated observations and decisions in order, including the original text, evidence and any later correction. Let me filter to this section. |

In **Forecast-sized overlay**, the UNI 4H comparison places the 25% distribution control and the 10% variant beside the direct-sized EMAC benchmark. The finding records the return and drawdown tradeoff. The focused chart opens the inventory window discussed in the February observation.

## What authors can maintain

| Object | Minimum useful content | Behavior |
| --- | --- | --- |
| Study | Title, objective, current summary, next action, blockers, tags and topics | One existing work item becomes one study. Preserve status and completion criteria. The overview shows selected findings across sections. |
| Section | Stable ID, title, order and editable Markdown | Authors choose headings and optional subsections. Renaming or moving a section preserves its links and its authored entries. An author can patch one section without resending the study. |
| Entry | Note, finding or decision, body, optional section, tags, topics and evidence | Quick notes require only the study, kind and text. An entry can record a failed test or a decision to park it, with a reason to revisit. Original entries remain readable. |
| Highlight | A pinned finding or decision, with an author-chosen order | Pin to a section or the overview. The pin references the entry so qualifiers and subsequent corrections remain visible wherever it appears. |
| Related document | Title and stable reference, attached to a study and optionally a section or entry | Read the current document by ID. A document can carry a Markdown body or use its stable reference as a link-only source. |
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

A fresh agent requests the study overview and gets its objective, ordered section index, current highlights with qualifications, blockers and next action. A section read returns just its narrative, pins and evidence references. Paginated journal reads recover the complete authored entry sequence. Looking up “underwater wait” should recover the decision on cutting and rebuilding shorts, the tested conditions and the reason it was parked. Looking up a full run ID should return the findings and comparisons that used it, even if the current summary omits it.

Authors can attach multiple topics and tags to a study and independently to each entry. The study list filters on the labels assigned to the study itself. Evidence search returns matching studies and entries, and the vocabulary includes terms from both. Topics describe recurring research questions, such as capacity management. Tags identify techniques or conditions, such as underwater wait. Before introducing a term, agents look up the existing vocabulary and reuse a term when it fits. Find can match all supplied topics and tags across accessible studies, with optional text or entry kind. Tags and topics can filter results when the search text is empty.

The same underlying reads support the frontend. Study, section, finding and comparison each have a shareable internal link that survives a rename. Search hits open the relevant entry in context. Keep cursor position and section selection when a background refresh arrives. A stale edit retains the local draft and offers a reload or reapply.

## Agent contract

| Operation | Inputs and result |
| --- | --- |
| Find | Search exact text, a full run ID, tags or topics. Filter by study, section, result kind, study status or review status. Results link to authorized studies, sections, entries, documents and comparisons. |
| Read | Fetch the overview, named section, entry, related document or comparison through its stable ID. The overview provides the ordered section index and pinned entries. |
| Read all entries | Read authored entries and corrections oldest first. The first page fixes the study version for traversal. Each page returns the version, total, cumulative returned count, completion and continuation. |
| Read related document | Resolve its title, stable reference, associations and Markdown body when available. A reference alone is a link-only document. |
| Record | Append an entry with optional evidence, a pin, finding review or pickup change in one save. The response identifies the accepted entry, created objects, version and frontend links. |
| Edit | Patch current fields by stable ID and expected version. Omitted fields retain their values. Clearing is explicit. The frontend preserves the author’s draft on a stale edit. |

PostgreSQL stores current study fields, sections and related records alongside append-only authored entries. New entries and exact search results are available after commit. A recorded finding review carries the current assessment. Append a correction to preserve the original text and explain what changed.

An entry-bearing compound write is atomic and replays with the same author and idempotency key. Saved-run metrics and chart artifacts resolve through the current reader’s run permissions. The journal narrative remains readable when a referenced run is unavailable.

## Milestone 1 · A complete, searchable study

This milestone ships independently. The frontend presents a research document with an ordered section index, author-selected highlights, related documents and the underlying journal. The MCP can record, find, read and revise that material. Findings can link directly to saved runs from day one.

| Acceptance check | Demonstrate with Opposite Bid |
| --- | --- |
| Author and resume | Open Static and Dynamic independently. Render a numeric table and a fenced code block. Append a finding with run links, pin it and update pickup in one call. An identical retry creates one event. Rename a section and follow its existing link. Resume in one bounded overview read. |
| Qualify the evidence | Mark the affected ADX findings pending replay. Follow the qualification from a pin or search hit and read the original entry. The reported ETH 4H observation can still lack a run ID. Static retains its independent conclusions. |
| Find exact text, labels and references | Search “underwater wait” to recover the related decision. Look up a run by its full UUID. Find the related inventory notes by text and open the whole document. |
| Read the complete journal | Force several pages and append an entry between pages. Following the cursor returns every original entry exactly once, in order, with the final count equal to the first page’s total. A fresh traversal sees the later append. An empty study returns zero entries and a completed result. |
| Read related documents | Attach inventory notes to Static or an individual finding. Read the Markdown from both clients by ID. A link-only source shows its stable reference. |
| Bring existing research into a study | On request, an agent uses the regular journal tools to bring over the narrative, entries, ordering, run references and provenance. Once stored, the study and its documents remain readable without the wiki checkout. Preserve the original source to check research context and caveats. |

## Milestone 2 · Compare runs and inspect the candles

| Acceptance check | Demonstrate with Opposite Bid |
| --- | --- |
| Compare saved runs | Show the UNI 4H distribution control `ba18d935`, variant `b26d8502` and direct benchmark `b87f2e98` in labeled rows. Store full IDs. Verify return, Sharpe and drawdown against the saved runs, expose the settings difference and link to the finding. |
| Open a focused chart | From the February observation, open the specified UTC window and inventory panes for each retained run. Identify missing artifacts or series and keep the run link usable. |

Synchronized chart replay and cross-study dashboards remain later candidates. The two milestones can be accepted separately from a fresh agent chat and from the frontend.

## Local rollout and Opposite Bid transfer

December 2, 2026. The local application database reached `8c0f61ac9375`. The API, frontend and MCP support related documents, run comparisons, pins, finding reviews with replay pairs, focused charts, and shared tag and topic vocabulary. The [[research-journal-schema|schema]] describes current storage, version checks and exact search.

The [Opposite Bid Trend journal](http://localhost:5173/research-journal?itemId=e1aa4599-dfcf-575a-ac79-357e03d99823) was checked through the MCP on December 3 at study version 43. It has 2 sections (Static and Dynamic), 30 authored entries, 54 distinct saved-run IDs, 8 related documents, 1 comparison, 1 focused chart, 4 finding reviews and 2 overview pins. The overview leads with the BTC basis-improvement result, followed by the UNI distribution comparison. Static keeps the parked underwater timer as a section pin. Section reads include the IDs and titles of attached documents. One related document holds the full source Markdown. Continue research in the journal and use the [[opposite-bid-trend|historical wiki source]] to inspect the original context. Saved runs remain the source for standard performance metrics.
