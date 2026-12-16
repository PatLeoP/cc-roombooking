# Development chat handoff

Prepared 30 November 2026 for a separate Codex development chat. The originating chat is for planning and documentation only; do not resume implementation there. No new chat has been created automatically.

## Objective

Develop the main course project as a self-contained room booking app using **fictional rooms**. Prioritize **availability and capacity sorting**. Library rooms allow seat reservations; group rooms are reserved exclusively for one group per slot. The user reports that the existing school portal uses Microsoft sign-in through Blackboard but lacks sorting; reproducing its identity integration is not a prerequisite.

Use `Final_Project/Final-Patricio/` only as inspiration. Prefer Python/FastAPI, Docker, Azure Container Apps, ACR, Functions, and managed Storage where appropriate. Do not assume the old code or inherited billing features must be retained. Real school-site bookings are the final optional task.

## Startup and authoritative files

The workspace is `[workspace]`; the project root is its existing `Final_Project/` directory. Keep project work and outputs there; workspace `memory/` and startup `AGENTS.md` are the established exceptions.

Read in order:

1. [Workspace memory index (public summary)](PROJECT_DECISIONS.md#workspace-and-collaboration) and relevant files, especially chat scope, theoretical rooms, room modes, and independent implementation.
2. [Project lessons](../lessons.md) and [project instructions](../AGENTS.md).
3. [Prioritized checklist](../tasks/todo.md), which defines order, tests, pass criteria, evidence, and dependencies.
4. [Project README](../README.md) for setup and current behavior.
5. [Authoritative assignment](https://github.com/fjsuarez/cloud-computing-labs/blob/main/project/README.md). Use `content_mds/`; do not parse the PDFs again.
6. [Reference app review](APP_REVIEW_AND_PLAN.md), as a historical audit with the latest scope notes applied.

Read [the separate subagent workflow](SUBAGENT_WORKFLOW.md) before parallel implementation. It defines delegation, file ownership, review, and integration.

## Existing implementation to inherit

Some code was created before the user instructed this chat to stop development. Preserve and review it rather than assuming a blank workspace or a finished app.

| Location | Current content |
| --- | --- |
| `src/web/booking_app/config.py` | Explicit development/test/production settings; Azure required in production. |
| `src/web/booking_app/catalog.py` | Four fictional rooms with per-room mode/capacity and hourly slots. |
| `src/web/booking_app/security.py` | Email validation, salted scrypt passwords, opaque session/CSRF tokens and token hashing. |
| `src/web/booking_app/store.py` | Versioned document protocol, file-backed SQLite adapter, lazy Azure Table adapter. |
| `src/web/booking_app/models.py` | Bounded request models rejecting extra fields. |
| `src/web/booking_app/service.py` | Atomic allocation/cancellation, date-scoped idempotency, outbox intent. |
| `src/web/booking_app/main.py` | FastAPI accounts/sessions, availability, own bookings, cancellation and health. |
| `tests/` | HTTP, security, storage and booking-transaction tests. |
| `pyproject.toml`, `requirements.lock`, `requirements-dev.lock` | Package definitions and pinned runtime/test dependencies. |
| `src/web/Dockerfile`, `.dockerignore`, `.gitignore` | Container recipe and secret/generated-file exclusions. |

The reference app has not been modified. No repository was initialized or cloud resources deployed by this development slice.

## Verified baseline and limits

Before the planning-only instruction, the suite passed **138 tests in 30.26 seconds on Python 3.14.7**: 42 HTTP, 32 storage, 56 security, and 8 booking-transaction cases. Separate-process tests exercise a shared SQLite file; Azure adapter tests use offline substitutes. The [baseline record](evidence/BASELINE_2026-11-30.md) includes current file hashes for comparison.

Recorded command from `Final_Project/`:

```bash
.venv/bin/python -m pytest --basetemp=.cache/pytest
```

One Starlette/httpx deprecation warning remains. The Docker daemon was unavailable, so no image build or container execution was verified. Python 3.12 is the Docker target; full tests on that runtime remain pending. Live Azure authentication, permissions, transactions, queue processing, cost, and deployment/cleanup remain unverified.

Not built: a custom interface, room sorting, queue-triggered processing, Azure infrastructure automation, Microsoft/Blackboard SSO, or a school booking connector. Outbox status is currently `PENDING` without a worker. No real email was sent.

## Contracts to preserve or revise explicitly

- Storage exposes `get`, `query`, `transact`, and `ping`. Replace/delete require exact ETags; transactions stay in one table and partition. Missing storage is an error, never a memory fallback.
- Slot state, booking, request key, and outbox intent share a local-date partition. Library allocation uses party size; group allocation consumes full capacity. Cancellation uses the saved allocation and preserves history.
- Idempotency is scoped to user, local date, and key. Replaying the same request returns its record even after catalog changes; a different payload in the same scope conflicts.
- Registration does not log in automatically. Login sets a persistent opaque session and returns a CSRF token. Mutations require the session and `X-CSRF-Token`; creation also needs `Idempotency-Key`.
- Personal records are filtered by ownership on the server. Public search must never return names, emails, or purposes. No admin endpoints or default admin credentials exist in the independent app.
- Provisional policy: hourly slots 08:00–21:00, `Europe/Madrid`, default 30-day horizon, cancellation before start, no per-user overlap restriction. Do not invent school policy when changing these.
- Agree search semantics before implementation: selected date/slot/party size, numeric capacity order, deterministic ties, and exclusive availability for group rooms.

## First development actions

Follow P0.1/P0.2 to reproduce the baseline and verify runtime/configuration. Then start **P1.1 availability and capacity sorting**, preserving security and transaction regressions. UI work may use the agreed search contract; worker work may use the agreed outbox contract.

Record the selected task in `tasks/todo.md`. Add its tests, implement the bounded output, integrate, and check it off only with retained evidence. Keep `AI_USE.md` current and save later corrections as separate indexed memory files.

## Required end state

The main fictional-room app works without the school's website or credentials. Demonstrate sorting, both reservation modes, ownership, cancellation, durable events, managed persistence, own-ACR deployment, reproducibility, and honest failures. Complete the handout's report/demo evidence. Consider real school bookings only afterwards, with authorized access and isolated connector tests.
