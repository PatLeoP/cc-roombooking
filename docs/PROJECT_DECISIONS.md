# Project decisions and collaboration scope

Prepared 30 November 2026. This public summary preserves the user's confirmed project decisions and the implemented contracts that a reviewer needs. Private workspace memory, account identifiers, personal financial details and alert addresses are omitted. The [report](../README.md), [search contract](SEARCH_API.md) and [sprint checklist](../tasks/todo.md) provide current implementation/evidence status; this summary does not create new completion claims.

## Room model and discovery

- The main app uses **fictional rooms** for the course project. It must work without the school's website, school credentials, Blackboard or Microsoft SSO.
- Prioritize sorting by **availability and capacity**. Availability is evaluated for the selected date/hour/party, independently of room-mode and availability filters. Numeric capacity order and stable room-ID ties are defined in [SEARCH_API.md](SEARCH_API.md).
- A library room supports shared seat reservations within its capacity. A group room is exclusive to one group for the slot, even when that group has fewer attendees than the room's capacity.
- The independent implementation lives under this existing project's `src/` and supporting folders. `Final-Patricio/` is preserved as inspiration, not a runtime dependency or evidence of the new app's features. Python/FastAPI, Docker and Azure are the preferred stack where appropriate.
- Connecting to the real school booking service is optional and last. No school connector, credentials or real school booking is required or authorized by the core fictional-room work.

The current provisional application policies are one-hour slots starting 08:00–20:00 in Europe/Madrid, a default 30-day booking horizon, cancellation before slot start and no per-user overlap restriction. They are project assumptions, not claims about school rules.

## Correctness and verification contracts

The server verifies booking ownership from sessions. Mutations require session/CSRF checks; public search returns aggregate availability without account names, email or purposes. Library capacity and group exclusivity use atomic conditional storage changes, with date/user-scoped idempotency and cancellation releasing the saved allocation once. The background outbox retains event intent with the booking; its current output is a simulated receipt, not an email-delivery claim.

Each priority needs an observable output, test procedure, expected result and retained evidence before completion. Separate-process checks protect reservation integrity; browser checks cover the interface; actual Azure observations are needed for deployment, managed data, image pull and trigger claims. Simulations, script preparation and mock responses must be labelled accordingly. Known blockers stay visible rather than being marked complete.

## Workspace and collaboration

The existing `Final_Project/` directory is both the project working root and intended submission root. New project code, documents and outputs belong inside it. The surrounding workspace's `memory/` folder and startup instruction file are established exceptions requested by the user; they are private maintenance context and are **not required to run or review the submission**.

The user requested reading the workspace memory index, project lessons and sprint checklist at session start, planning in the checklist before building, maintaining the AI-use record, and saving corrections/reminders durably in the workspace. This public summary carries the decisions relevant to reviewers without copying those memory files. Workspace startup instructions remain unchanged by the submission-link repair.

The originating chat became planning/documentation-only after some independent backend code already existed. A separate development chat was then explicitly authorized to implement and verify P0–P2. That authorization does not retroactively change the originating chat's scope. The AI-use record preserves the historical distinction and actual checks.

The lead owns integration and task status. Up to three bounded specialists may work alongside it with explicit file ownership, agreed contracts, dependencies, acceptance criteria and evidence. A nonauthor independently reviews material changes. Codex roles are not human team contributions, and AI must not be used during assessed questions. Existing course material is read from its supplied Markdown without reparsing PDFs; [COURSE_REQUIREMENTS.md](COURSE_REQUIREMENTS.md) gives a standalone source/policy summary.

## Demo deployment boundary

The user's clarified outer allowance is **USD 10 total for the demo deployment through teardown**, not authorization for ongoing monthly hosting. The concrete demo approval permits only the named Students/Spain Central target's project resources, the specified necessary provider registrations, and an internal **EUR 8** budget with an **80% EUR 6.40** alert to the privately supplied recipient. Cleanup preserves the existing resource group and any pre-existing/unrelated resources. Exact account/recipient/credit details remain private.

The EUR amount is a conservative internal control rather than a claim that an alert enforces a USD cap. Actual budget currency must be read back before billable resources; spending, credit and teardown gates remain explicit. The proposed forecast assumes at most 24 hours of exposure and prompt owned-resource cleanup. Monthly pricing remains an architectural comparison, not the authorized lifecycle. [Spain Central cost preflight](evidence/P2_SPAINCENTRAL_COST_PREFLIGHT.md) records the dated rates, assumptions, conversions and limitations.

Approval is distinct from observed deployment. This summary does not assert resource creation, successful budget readback/alert delivery, cloud trigger execution, actual spend or cleanup; those require their own evidence.
