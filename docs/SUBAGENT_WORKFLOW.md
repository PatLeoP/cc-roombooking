# Subagent workflow for the development chat

Use this workflow in the separate chat assigned development. The originating chat is planning/documentation only. The primary checklist and handoff were created and verified before this workflow was written.

The lead owns the final result. Subagents take bounded tasks from [the priority plan](../tasks/todo.md), work against explicit contracts, and return evidence. They do not independently change the project scope or declare the whole project complete.

## Required context

Every agent reads [the memory index (public summary)](PROJECT_DECISIONS.md#workspace-and-collaboration), relevant memory files, [lessons](../lessons.md), [project instructions](../AGENTS.md), and its assigned checklist item before acting. The lead also reads [the handoff](DEVELOPMENT_HANDOFF.md), [setup instructions](../README.md), and [the recorded baseline](evidence/BASELINE_2026-11-30.md).

Keep these constraints in every assignment: fictional rooms; availability/capacity sorting first; library seats versus exclusive group rooms; `Final-Patricio/` is inspiration only; no PDF reconversion; no school credentials or real bookings needed. Real school-site integration is optional and last.

## Lead responsibilities

1. Select the highest-priority unblocked task and write its scope/status in `tasks/todo.md` before code changes.
2. Confirm the existing files and test baseline rather than assuming the handoff is still current.
3. Freeze the smallest shared contract needed for parallel work: inputs, outputs, errors, ownership, transaction/event semantics, and pass criteria.
4. Assign non-overlapping files and test responsibilities. Keep at most three specialists active with the lead in a four-agent session; adjust to available capacity.
5. Resolve contract changes and conflicts. Integrate outputs, run relevant checks, review evidence, and own shared documentation/dependency changes.
6. Check off a task only after its integrated behavior meets the checklist. Update AI use and memory/lessons when applicable. Explain unverified or blocked parts precisely.

## File ownership

This is an assignment pattern, not permission for every agent to edit every listed file. Give each actual task an explicit allowlist. The lead owns unassigned/shared files and must transfer ownership before another agent edits them.

| Role | Typical owned files | Required handback |
| --- | --- | --- |
| Lead and API integrator | `main.py`, `models.py`, `config.py`; shared package/dependency/container settings; `tasks/`, `docs/`, `AI_USE.md`, instruction/memory updates | Agreed contract, integration results, final evidence and checklist status. |
| Search and domain specialist | Explicitly assigned parts of `service.py` and `catalog.py` | Sorting/allocation behavior, edge cases, changes and limitations. Must preserve transaction invariants. |
| Interface specialist | New static/template assets under the web package | Interface connected to the agreed API, safe rendering, accessibility and responsive behavior. No independent auth or booking rules. |
| Verification specialist | New feature/contract/browser test files named in the assignment | Tests that exercise observable requirements, commands and actual results; independent source review with concrete findings. |
| Background processing specialist in a later wave | Assigned `src/functions/` modules and worker tests | Event schema, retries/idempotency/failure behavior, local results and Azure verification limits. |
| Infrastructure specialist in a later wave | Assigned `infra/` files and deployment checks; Dockerfile only if ownership is transferred | Reproducible named deployment/cleanup, identity/secret configuration, resource recovery and evidence. |

These are specialist profiles, not six simultaneous agents. A person or agent can take a different profile in a later wave. A reviewer must not serve as the sole approver of their own implementation. Keep `store.py` under one designated owner when a feature needs storage changes.

## Shared contract before parallel work

For room search, agree all of the following before interface and domain work diverge:

- Selected local date, slot, party size, supported filters, sort fields, sort direction, and default behavior.
- Numeric capacity sorting and availability semantics for both room types, including partially occupied libraries, whole-room exclusion, past slots, and stable tie ordering.
- Public fields versus private booking fields; no personal records in search results.
- Error behavior for bad input, stale availability, storage failure, and unauthorized actions.
- Expected ordered room IDs for deterministic fixtures. Record this in the feature's evidence/contract document.

For background processing, agree the existing outbox record, event ID/type, booking lookup, dispatch state, retry/failure destination, cancellation handling, and duplicate-delivery behavior. Preserve the atomic reservation/outbox write. Do not claim exactly-once email delivery.

Any contract change must identify affected agents and tests. The lead communicates it before dependent work continues; do not silently make the UI compensate for an API mismatch.

## Execution waves

### Wave 0 Reproduce and verify the starting point

The lead performs P0.1/P0.2 or assigns bounded verification. An independent reviewer checks session/ownership, storage errors, production configuration, and both booking modes. Confirm Docker/Azure access separately from local tests. Retain blockers rather than hiding them.

**Exit:** baseline reproduced, runtime/configuration checks documented, and unresolved release gates visible. No interface work may weaken the existing security or reservation invariants.

### Wave 1 Build availability and capacity sorting

After agreeing P1.1's contract, the lead integrates the API, one specialist implements search/domain behavior, one prepares the interface against the fixtures, and one writes verification cases/reviews. With fewer slots, complete search before starting the interface.

**Exit:** search tests prove numeric/stable sorting, correct per-mode availability, private-data exclusion, invalid-input handling, and updates after booking/cancellation. The lead then verifies the interface and complete journey under P1.2/P1.3.

### Wave 2 Complete the cloud event path

Assign worker implementation and infrastructure preparation against the outbox contract. A verification specialist tests duplicate events, worker outage/restart, transient/permanent failure, and cancellation before processing. Infrastructure work can prepare a named environment while local worker tests run; cloud mutation must stay within the authorized deployment task and known target.

**Exit:** background work is durable and useful; own-ACR container pull, managed state, and actual queue-triggered execution are evidenced in Azure. A local mock cannot satisfy this exit by itself.

### Wave 3 Validate deployment and submission

Have someone other than the deployment author follow the fresh-clone guide. Verify interrupted-run recovery and teardown. Prepare actual cost/reliability/scale analysis, report consistency, and timed demonstration in parallel where their inputs are available.

**Exit:** all seven architecture requirements and eleven report sections are checked against retained evidence; demo/recording and team understanding meet the handout. School-site integration remains out of scope.

### Wave 4 Optional school connector

Consider P3.1 only after the main app and course deliverables. First establish an authorized interface and test environment. Keep the connector isolated and disabled by default so all fictional-room behavior and tests still pass without school access.

**Exit if pursued:** mapping, authentication expiry, duplicates, cancellations, outages, and an authorized test booking are verified. If access is unavailable, leave it explicitly incomplete. Never infer authorization to make real bookings from this workflow.

## Assignment format

Give each specialist a task brief containing:

1. **Task ID and objective:** one checklist item or bounded part of it.
2. **Context:** latest scope, relevant instructions, inputs, dependencies, and current baseline.
3. **Owned files:** exact paths/globs and files that must remain untouched.
4. **Contract:** request/event/data shape, errors, and interfaces owned elsewhere.
5. **Acceptance:** the observable tests/manual checks and expected result from the checklist.
6. **Limits:** no reference-app edits, no secret reads/logging, no unsolicited dependency changes, no unrelated cloud resources, and no school-site bookings in the main project.
7. **Handback:** changes, commands actually run, results, remaining gaps, and review questions. Unrun checks must be labeled unrun.

Agents report unexpected edits or contract problems to the lead. They must not overwrite another agent's changes or silently broaden a task. Shared dependencies are updated and pinned by their designated owner.

## Verification and integration gates

For each handback, the lead checks:

| Gate | Verification | Required result |
| --- | --- | --- |
| Scope | Compare changed files to the assignment and current requirements. | Only assigned work; both room modes and fictional-room scope preserved. |
| Correctness | Run the feature tests plus affected security/transaction regressions. | Expected behavior and failure cases pass in the integrated app. |
| Concurrency | Exercise separate processes/replicas where allocation or state transitions changed. | No overselling, duplicate allocation or double release. |
| Interface | Compare client behavior and server output to the shared contract. | Stable sorting, useful errors, no leaked private data or client-only authorization. |
| Cloud | Check actual image, storage, trigger and cleanup evidence for Azure tasks. | Source scripts/mocks are distinguished from observed Azure behavior. |
| Independent review | A non-author reviews the changes and test quality. | Findings fixed or explicitly retained with an owner and reason; critical findings block completion. |
| Documentation | Check setup, evidence links, checklist and AI record. | Reproduction steps match reality; no false test/deployment/completion claims. |

Run targeted checks first. Run the complete regression suite at integration boundaries or after changes affecting shared behavior. Do not repeatedly rerun unrelated checks without a new change or unresolved concern. Future browser/cloud tests are not part of the recorded 138-test baseline until they exist and run.

## Handoff and completion record

Each completed task's evidence records: task ID, owned files, input/fixture, exact command or manual procedure, environment, expected result, actual result, independent review, and remaining limitations. Link it from the checked task. Update `AI_USE.md` with actual assistance; do not present agent roles as human team contributions.

If blocked, retain the task unchecked, identify the missing input or access, and continue independent higher-priority work. The final optional connector must not hold up the main app. The lead's handoff always separates shipped and verified work, implemented but unverified work, and future work.
