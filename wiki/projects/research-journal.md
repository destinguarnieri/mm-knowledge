# Research journal

Status: in progress

Proposed next version: [[research-journal-v2|Research Journal v2 specification]].

## Approved scope — 2026-12-01

Destin approved a research-only work journal, not an engineering task tracker. The
item shows objective/completion criteria, summary, **highlights**, next actions,
and blockers. Status is inbox, active, paused, done or dropped. A separate immutable
journal records findings, notes, decisions, corrections and state revisions.

The frontend lives at `/research-journal`. The five MCP tools are `list_work_items`,
`get_work_item`, `create_work_item`, `update_work_item` and `append_work_entry`.
Both clients use the same authenticated async backend service. No research/backtest
manager, live trading operation or websocket overlay is needed for journal writes.
The page refreshes current state from REST every ten seconds while open.

## Persistence and operating contract

- `research_item` is the current projection; `research_event` contains the immutable
  history. Every event retains its state snapshot, authenticated actor, server UTC
  timestamp, source label, per-item version and evidence references. The latest
  event snapshot supplies the current editable state for reconstruction.
- State and event commit together before success. A database insertion failure
  rolls both back. History UPDATE, DELETE and TRUNCATE are blocked by triggers.
  This is application history protection, not tamper-proof storage against a DB administrator.
- UUID idempotency keys are scoped to the authenticated actor. Identical retries
  return the accepted event; different content under the same key returns 409.
  Transaction advisory locks serialize retry races; row locks/version checks
  prevent stale state replacement. Every appended entry advances the version.
- Corrections reference an event in the same item. No deletion endpoint exists.
  Foreign keys retain parent/user identity and restrict deleting referenced rows.
- Owners access their work. Superusers and explicitly configured
  `RESEARCH_JOURNAL_COLLABORATOR_EMAILS` can read/write across owners. The collaborator
  list defaults empty; configure a separate MCP login explicitly when needed.
  Source labels are caller-supplied, never substitutes for authenticated actor IDs.
- Run IDs are checked against saved-run access at append time. They remain historical
  references if a run later becomes unavailable; metrics/artifacts are not copied.
  Saved-run shared reads still use `BT_SAVED_RUN_SHARED_READ_EMAILS`, independently
  of journal write access. Source links accept HTTP(S) only; no attachment upload.
- Lists default to 30, history to 20, both capped at 100. State text fields cap at
  12,000 characters, entry bodies at 24,000, links at 32 run IDs and 16 source URLs.
  No unbounded frontend history accumulation or new backend worker/cache is used.

## Delivery and verification

Implementation is committed in `mm_v04` as `f908ae5f` (not pushed). Migration `f35c7d02b814` follows
`e24b6c91a703`. On December 1, with Destin's explicit authorization, applied
`backend/.venv/bin/alembic upgrade head` from `backend/` to the configured local
`localhost:5432/app` database. The previous revision was the immediate parent, so
only the journal migration ran. Read-only verification confirmed head
`f35c7d02b814`, both journal tables, enabled UPDATE/DELETE and TRUNCATE rejection
triggers, and both idempotency/version unique constraints. No application restart,
live runtime startup, account mutation, deployment, commit or push occurred.

Verified on December 1: 11 disposable PostgreSQL integration cases pass, including
migration installation, duplicate/concurrent writes, stale edits, authorization,
corrections, pagination, immutability and atomic rollback on an injected event failure.
The full Research MCP suite passes (175 tests), two frontend rendering checks pass,
and frontend production build, scoped Ruff/Biome and backend strict type checks pass.
A fresh headless browser using only mocked APIs verified create, retry, highlights,
entry/run links, correction, conflict draft preservation and desktop/mobile layout.
The existing coverage warning in `forecast.py` remains unrelated.

## Activation and continuity

The local application migration is applied. Destin will restart Codex after another
active task finishes; backend, MCP and Codex were deliberately left running without
restart. Collaborator configuration was not changed during migration. If MCP and
browser use different accounts, configure the journal collaborator allowlist as
needed while retaining the existing saved-run read policy. After the user-controlled
restart/reload, verify a real item through both clients; backend reload may still
be needed if its running process has not picked up the new routes.

Existing Markdown studies remain canonical until explicitly adopted/migrated. For an
adopted item, the DB journal becomes the work-state source and the former page should
point to it. Do not maintain two editable journals. Original source files and reusable
architecture/reference knowledge remain in the KB. No bulk migration, engineering
backlog replacement, task hierarchy, automatic summaries or attachment system is included.

## Live workflow verification — 2026-12-01

After Codex restart, all five tools were available. Live MCP and in-app browser
checks passed for create/read/update/append, exact retry deduplication, state and
correction round trips, stale-version rejection with browser draft preservation,
search/history pagination, saved-run navigation and invalid/cross-item reference
rejection. No backtest was launched and no service was restarted.

The initial activation check found `RESEARCH_JOURNAL_COLLABORATOR_EMAILS` empty. The
active non-superuser MCP account `hermes-agent@moneymachine.dev` cannot read
browser-owned items. The browser account can maintain MCP-owned items. Proposed
fix: explicitly allow that existing agent for journal collaboration, then safely
reload the backend and retest. Configuration has not been changed. Hold further
MCP runbook updates until this handoff passes.

Synthetic test items retain the verification evidence (now marked done after the successful retest below):
- MCP-owned: `0caef39b-89ec-45fd-b90c-751d1bf3a482`.
- Browser-owned: `5acbdfae-f22b-45be-a778-624b42f93634`.

## Collaborator configuration authorized — 2026-12-01

After clarifying that authentication is unchanged, Destin explicitly approved
journal collaboration for the existing `hermes-agent@moneymachine.dev` account.
Added it to `RESEARCH_JOURNAL_COLLABORATOR_EMAILS` in the local root `.env`,
preserving other configuration. A fresh backend Settings instance loaded the
allowlist successfully. No backend/MCP restart or account mutation was performed.
Destin then reloaded the backend. MCP successfully read the browser-owned item,
appended a verification entry, retried it without duplication, and updated its
state across owners. Read-back confirmed the persisted revision and unchanged
browser ownership. Both synthetic test items are done with blockers cleared.
The MCP runbook now includes the verified setup and the distinction between the
existing login and backend journal authorization. No additional account roles or
trading permissions were granted.
