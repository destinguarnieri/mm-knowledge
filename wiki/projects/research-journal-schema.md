# Research journal schema

Status: in progress

A study has sections and journal entries. Every entry belongs to one study. Assigning an entry to a section is optional.

| Table | Fields |
| --- | --- |
| **ResearchStudy** | `id` UUID, `owner_id` UUID, integer `version`, `title` text, `status` text, `objective` text, `summary` text, `completion_criteria` text, `highlights` text, `next_actions` text, `blockers` text, `created_at` and `updated_at` timestamps, `extra` JSONB for optional metadata |
| **ResearchSection** | `id` UUID, `study_id` UUID, optional `parent_id` UUID, integer `version`, `title` text, `body` Markdown text, `position` integer |
| **ResearchJournalEntry** | `id` UUID, `study_id` UUID, optional `section_id` UUID, `actor_id` UUID, `created_at` timestamp, `source` text, integer `version`, `idempotency_key` UUID, optional `request_hash` text, `kind` (note, finding, decision), `body` Markdown text, `run_ids` UUID array, `source_urls` text array, optional `corrects_entry_id` and `comparison_id` UUIDs |
| **ResearchTag** | `id` UUID, `name` unique text |
| **ResearchTopic** | `id` UUID, `name` unique text |

**Sections.** A parent section and its child belong to the same study. An entry and its optional section also belong to the same study. Overview shows the study fields. A named section shows its body and its entries. Journal shows all entries in the study.

**Edits.** Study and section edits update typed columns directly. Study and section versions guard concurrent edits. Journal entries are append-only, with their own author, creation time, and write identity. The entry version records its position in the study timeline. A correction points to an earlier entry in the same study. Saved-run IDs and source URLs live on entries. The optional study field `extra` holds additional metadata.

**Tags and Topics.** Studies and entries share the two vocabularies. Four join tables associate a study or an entry with a Tag or a Topic. Each pair of foreign keys is its table’s primary key. A study and its entries can have independent assignments.

**Structured research records**

| Database object | What it stores |
| --- | --- |
| `research_entry_chart` | An ordered bookmark on a journal entry that identifies a saved run, asset, interval, UTC time window, pane names, and caption. |
| `research_document` | A named source with a stable reference and optional Markdown body. It belongs to a study and can also reference a section or entry. |
| `research_comparison` | The research question, selected metric columns, interpretation, and annotation. |
| `research_comparison_run` | Each participating saved run, its explicit control, variant, or benchmark role, its display order, and optional asset. |
| `research_section_comparison` | Links a comparison to a section. Entries can link to a comparison through their own foreign key. |
| `research_study_pin` | An ordered reference to an entry on the overview or in a section. |
| `research_finding_review` | The current assessment of an entry, including status, reason, reviewer, timestamp, relevant runs, and an optional replacement entry. |
| `research_replay_pair` | An original run and the specific replacement run used to reassess an entry. |

**Implementation.** Journal SQLModel tables live in `backend/app/models.py`. API contracts live together in `backend/app/data_models/dto/research_journal.py`. Migration `8c0f61ac9375` follows `db47d8c3ec21` and preserves the existing focused chart references alongside documents, comparisons, pins, and finding reviews. The local application database reached this revision on December 2. The journal API, MCP, and frontend support all five features. An entry-bearing compound write records the evidence atomically and supports replay by idempotency key. A standalone evidence edit uses the current study version. Exact search covers current study and section text, entries, related documents, comparisons, review status, tags, topics and referenced run IDs. A history cursor fixes the authored entry sequence at the first page’s study version.
