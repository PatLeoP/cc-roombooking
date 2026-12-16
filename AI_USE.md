# AI use in the Cloud Computing project

Last updated: 2026-11-30.

OpenAI Codex organized course materials and planning, then implemented, tested, deployed, verified and documented the independent fictional-room app in the separately authorized development chat. The originating planning chat remains documentation only. The approved Azure demo has been torn down; actual billing and human assessment evidence remain open. Course PDFs were already transcribed and were not parsed again during development. The chronological entries below record assistance and verification limits at each milestone.

## AI system and supporting tool

- **AI assistant:** [OpenAI Codex](https://openai.com/codex/), used through the Codex desktop app.
- **Document conversion:** `anydoc`, run locally to extract document text and tables into Markdown.

## Completed contributions

### Course material conversion

User request:

> Start of by using any doc and make all the content into markdowns. Include in in the content_mds

Codex identified the course documents, ran `anydoc` on 20 PDFs and one CSV, and included 20 existing Markdown documents in a collection organized by their source folders. The collection covers 12 lecture PDFs, seven practice quiz PDFs, the project handout, lab and assignment documentation, the existing project README, and the CSV table. Existing answer keys in the practice quiz PDFs were reproduced from those sources.

The outputs are used as readable course reference material in [the course collection (public source summary)](docs/COURSE_REQUIREMENTS.md#sources-and-precedence). Codex added an index, links back to source PDFs and data, and adjusted links to supporting files.

**Checks completed:** every `anydoc` conversion succeeded; all 41 document outputs were nonempty; all 84 checked local file links resolved when the collection was created. PDF page counts and the extracted endings were also inspected.

**Conversion limits:** the Markdown contains extractable text and tables. Images, diagrams, and exact slide layouts remain in the linked source PDFs. Extraction can retain unusual spacing or imperfect table structure. The checks above establish that the conversion completed and files are linked; they do not establish full visual or semantic equivalence to every source page.

### Persistent project instructions and AI use documentation

User request:

> From now on, whenever I correct you or tell you to remember something about this project, save it as its own .md file inside a memory/ folder at the root of this workspace. Prefix each file with one of: - user_ (about how I personally work) - project_ (about this specific project) - feedback_ (corrections to your behaviour) - reference_ (links, facts, or external context to remember) Keep a MEMORY.md at the root of that folder that indexes every rule with a one-line summary, so the right one loads next session. Create a companion document, outlining how the AI is being used. In addition, make sure to use the 'Class_summary_presentation', and create subfolders only within that folder when necessary.

The user then clarified the project folder:

> I meant the final_project

Codex created the [memory index (workspace history; public summary)](docs/PROJECT_DECISIONS.md#workspace-and-collaboration), saved the requested rules and folder correction in separate categorized Markdown files, and added [workspace startup guidance (public summary)](docs/PROJECT_DECISIONS.md#workspace-and-collaboration) directing future sessions to the index. New project documents are placed in the existing `Final_Project/` folder; the explicitly requested `memory/` folder stays at the workspace root. This companion records the work and will be updated with later AI contributions.

### Handout-based room booking project guidance

User request:

> This chat will mainly be used for working on the final project with the root folder being final_project, this is where all the work and output should be done. Make subfolders where necessary. The content should come from the content_mds for quicker and easier access. ALL the PDFs have already been transcribed, so no need to parse them again. Use the handout to help define the agents.md. We will be making a cloud native room booking app for our school. Define the agents.md with this information

Codex read the existing memory, the transcribed handout, the authoritative course project README, the Session 1 AI policy, and the transcribed scaffold overview. A second Codex agent independently reviewed the assignment requirements. Codex created [project guidance](AGENTS.md), linked it from [the workspace instructions (public summary)](docs/PROJECT_DECISIONS.md#workspace-and-collaboration), and saved the project scope and Markdown-source rule as separate indexed memory files. The guidance captures the seven minimum architecture requirements, submission structure, eleven report sections, presentation requirements, and evidence expectations. It distinguishes the confirmed room booking direction from proposed features and unverified scaffold claims.

The existing `Final_Project/` folder remains the working root. No PDFs were parsed again, and no application code or Azure resources were changed. These instructions guide later work; they do not establish that the application meets the assignment requirements.

**Checks completed:** all six instruction, memory, and companion documents were nonempty; all 25 local Markdown links resolved. An independent Codex review checked the project guidance against the handout; its wording refinement and group-size reminder were incorporated.

### Existing app review and build plan

User request:

> Now review the existing app in Final_Project/Final-Patricio against the handout and create a plan for what we need to build or fix for our room booking app.

When asked whether reservations should use shared seats or exclusive rooms, the user clarified:

> Depends on the room, there is different rooms at the campus. The library rooms should include seats. While the group rooms is for the whole room

Codex inspected the existing web service, frontend, Functions, Dockerfile, dependencies, deployment and cleanup scripts, ignore rules, and README against the authoritative Markdown handout. Two additional Codex agents reviewed booking logic and infrastructure/assignment coverage. Current Microsoft documentation was consulted for Table transaction constraints, queue-trigger behavior, and managed image-pull identity; official AWS documentation informed proposed service counterparts.

The resulting [app review and build plan](docs/APP_REVIEW_AND_PLAN.md) records the seven-requirement assessment, prioritized defects with source locations, proposed architecture, per-room library-seat/group-exclusive booking rules, ordered work packages, acceptance checks, and report/demo work. This is a plan, not an implemented or deployed replacement. Codex also saved the room-mode clarification in [project memory (public room-mode summary)](docs/PROJECT_DECISIONS.md#room-model-and-discovery), indexed it, and added it to [the project instructions](AGENTS.md).

**Checks completed:** Python syntax parsing for both application modules, shell syntax checks for both scripts, frontend JavaScript syntax checking, and Function host JSON parsing passed. Isolated handler checks using in-memory substitutes reproduced false registration/booking success without storage, accepted invalid booking date/slot, admin credit mutation without an authentication context, and concurrent reservations totaling eight seats in a four-seat room. A frontend rendering probe confirmed unescaped user markup reaches `innerHTML`, without executing any injected browser script. These checks were isolated probes, not full HTTP or Azure integration tests.

No application source was changed, packages installed, PDFs reparsed, deployment/cleanup scripts run, credentials read, real email sent, or Azure resources accessed. Live behavior, actual spend, cloud performance, and committed secret history remain unverified. Recommended feature removal and architecture changes are proposals for later implementation; the two room modes are the user's confirmed requirement.

Both reviewing agents checked the completed plan. Their refinements to transaction wording, date-scoped request idempotency, and cancellation allocation were incorporated. All 51 local Markdown links across the five new or updated documents resolved, and code fences were balanced.

### Sprint planning and session startup workflow

User request:

> tasks/todo.md — what I'm actively working on this sprint. Plan here before building. Mark items complete as we ship. Read MEMORY.md, lessons.md, and tasks/todo.md at the start of every new session. Confirm when you're set up. Then continue working as normal.

Codex created [the sprint checklist](tasks/todo.md) before making the other workflow changes, added [project lessons](lessons.md) grounded in the existing user instructions, and updated the workspace and project guidance to read all three startup documents each session. The existing `memory/MEMORY.md` remains the memory index. Codex also saved the request in [its own indexed memory file (public workflow summary)](docs/PROJECT_DECISIONS.md#workspace-and-collaboration).

The checklist links to the existing app review and build plan and keeps application implementation distinct from completed workflow setup. These changes maintain project documentation and session continuity.

**Checks completed:** all seven new or updated workflow documents were nonempty; their local Markdown links resolved; every memory file was indexed; and both startup instruction files named all three required documents. The three startup documents were read back and the completed setup tasks were checked off. Application code and Azure resources were unchanged by this contribution.

### Independent backend and development handoff

The user first directed:

> Now we will focus mainly on the code development after having the plan. Use only the final-patricio as inspiration. Try to use the same tech stack, but it is not necessary to build upon that app.

Before the later planning-only instruction, Codex created an independent Python/FastAPI backend under `src/web/booking_app/`, with request models, a fictional catalog, persistent sessions, CSRF and ownership checks, SQLite/Azure Table storage adapters, atomic mixed-mode reservations/cancellation, date-scoped idempotency, and transactional outbox intent. Additional agents implemented storage/security helpers and tests and reviewed the API/domain behavior. Codex added package configuration, pinned dependency lists, a Dockerfile, and ignore rules. `Final-Patricio/` was preserved without modification.

**Checks completed before the scope change:** the full suite passed **138 tests in 30.26 seconds on Python 3.14.7**, comprising 42 HTTP, 32 storage, 56 security, and 8 booking-transaction cases, including separate-process contention. Azure adapter tests used offline substitutes. One upstream Starlette/httpx TestClient deprecation warning remains. A [baseline record](docs/evidence/BASELINE_2026-11-30.md) retains the result and file hashes. The local Docker daemon was unavailable, so the Docker image was not built and its Python 3.12 runtime was not verified. No live Azure resources, real email, or school integration were used.

The user then requested a prioritized to-do plan, verifiable/testable steps, and a separate subagent workflow. The user described the existing school portal's Microsoft/Blackboard sign-in and missing room sorting, selected **availability and capacity**, and clarified:

> The main priority is just the booking app with theoretical rooms for the project

The user placed real school-site bookings last as optional work and instructed:

> Then everything will be parsed to a codex chat, a separate chat for development. do not develop in this chat

Codex stopped development and continued with documentation only. It created [the priority hierarchy](tasks/todo.md), with an output, verification procedure, pass criteria, evidence, and dependencies for every future task; [the development handoff](docs/DEVELOPMENT_HANDOFF.md), disclosing the code already present; and [setup/status documentation](README.md). After verifying the primary planning files, Codex created [the separate subagent workflow](docs/SUBAGENT_WORKFLOW.md), defining bounded roles, file ownership, shared contracts, execution waves, independent review, and integration gates. It reconciled the older review plan, updated project instructions/lessons, and saved each new scope/reminder in indexed memory.

The main app remains a fictional-room project with library seat reservations and exclusive group rooms. Sorting, a custom interface, actual background processing, Azure deployment, and final-report evidence remain future work. Real school integration is optional. No further app source, dependency, or deployment work was performed after the planning-only instruction; only documentation and document verification continued. An independent agent reviewed the planning documents without executing app tests or changing files.

**Handoff checks completed:** 25 Markdown documents were nonempty with balanced code fences; all 132 local links resolved; all memory files were indexed; each of the 11 priority tasks had verification, pass criteria, evidence, and dependencies; the optional connector was last. All 16 recorded code/configuration hashes matched. Independent review found no material issues in the primary documents or the final subagent workflow. No app tests were rerun for these documentation checks.

### Paste ready development chat prompt

User request:

> Create a prompt I can paste into the separate Codex development chat, referencing the handoff, priority plan and subagent workflow, and telling it to start with P0.1. and work through the priorities with self checks and agent workflow. I will check back tomorrow, so it can be working for a while

Codex created [a reusable development prompt](docs/DEVELOPMENT_CHAT_PROMPT.md) instructing the separate chat to start at P0.1, progress through unblocked P0–P2 work, use bounded subagents and independent review, verify task completion with retained evidence, and keep durable progress/checkpoints. The prompt preserves the fictional-room scope and keeps the school connector optional and inactive. It distinguishes sustained work while execution is available from any guarantee of uninterrupted overnight operation. An independent agent reviewed the proposed guardrails and continuity requirements. This contribution is documentation only; no application development, tests, installations, deployment, automation, or new chat creation was performed.

## Reviewing and using AI assisted work

Use the existing Markdown sources for course reference; do not parse the PDFs again. Flag ambiguity when an extraction does not preserve enough information, and use the authoritative course project README to resolve assignment wording conflicts. Review future AI generated explanations and presentation content for accuracy and alignment with the course materials before using them.

The course's [AI policy and acknowledgement format](docs/COURSE_REQUIREMENTS.md#ai-policy-and-acknowledgement) permits acknowledged AI use for group project design and development and prohibits AI use for quizzes, exams, and in-class activities. Keep this contribution record current so any acknowledgment can describe the assistance actually used in the submitted work.

## Acknowledgment of assistance completed so far

I acknowledge the use of OpenAI Codex (https://openai.com/codex/) to organize course documents, define project instructions, review a reference app, create and locally test an initial independent booking backend, and prepare a prioritized development handoff and subagent workflow. The prompts used include those recorded above and in the linked project memory. Outputs have entered the course reference collection, project code/tests, and planning/AI use documentation. The app has not been deployed or connected to the school's service. Further implementation is assigned to a separate development chat.

## Authorized implementation run — 30 November 2026

The user pasted DEVELOPMENT_CHAT_PROMPT.md into this separate development chat and authorized sustained P0–P2 implementation with active subagents, independent review, real verification, and durable checkpoints. Planning-only restrictions remain scoped to the originating chat. Codex reproduced the inherited baseline before source changes: all 16 handoff hashes and 44 dependency pins matched; 138 tests passed on Python 3.14.7 (31.07s) and a freshly installed isolated Python 3.12.16 environment (27.75s), one inherited TestClient warning each. Docker CLI was present, daemon absent. No Azure account or school credentials/resources accessed.

Contributions in progress: lead integrates API/security, a specialist implements search/domain tests, a second builds static discovery/auth/booking UI, and a third implements the durable confirmation worker with honest simulation statuses. Independent foundation review identified bounded body/hash work, canonical origin/host, production HTTPS endpoint validation, and corrupt slot state; fixes and new regression tests are being integrated. Infrastructure automation is being prepared for an explicit future authorized target. This entry does not assert completion, live deployment, notification delivery, browser verification, or human review; milestone evidence/checkpoints below will retain actual results.

### Completed local milestone and remaining cloud gates

Codex lead and three bounded specialists completed search/domain, responsive static UI/auth/reservation journey, production/security hardening, durable simulated-confirmation worker, and Azure deployment preparation. File ownership/interfaces were agreed before changes; nonauthors reviewed domain/security, worker, infrastructure and acceptance evidence. All Final-Patricio files remained outside assigned edits. No PDFs were parsed and no school connector, credentials or bookings were used.

Actual final checks:270 tests passed on Python3.12.16(41.32s) and270 on3.14.7(46.22s), one inherited TestClient deprecation each, no skips. New tests include request/production safeguards, corrupt-state503s, numeric/stable mixed-mode search, separate-process capacity/create/cancel/retry and duplicate worker delivery, real Functions SDK registration, and29 offline infrastructure safety/package cases. A real cancellation read race was found during integration, fixed with six deterministic HTTP cases and independent review, then the full suites passed; tests were not weakened. Dependency sync's removed editable install was corrected and setup documented.

Four final Chrome/Playwright acceptance scenarios passed in10.2s: desktop/375px states/keyboard, all search controls including date/slot persistence/order, two users sharing seats/excluding groups/stale conflicts, dropped committed response with retry/no duplicate, safe text/privacy/cancellation/logout, and actual server-process restart persistence. Test interception/child-process lifecycle failures were diagnosed and fixed before accepting final browser evidence. Screenshots were visually inspected. A local fictional journey recording was retained; it is not an Azure presentation backup.

Started installed Docker Desktop, built the own Dockerfile, verified Python3.12.16/nonrootUID10001/health/staticassets, and removed/recreated a development container retaining only its mounted volume: session and two booking modes persisted, then cancelled successfully. Temporary test resources were removed. Rebuilt/reverified after the cancellation fix; image identity is in CONTAINER_CHECK.json. No Azure image pull is claimed.

A predeclared20-client local HTTP/SQLite mixed workload measured494operations in1.168s,p95130.61ms,94creates/106expected409s, no unexpected5xx and persisted invariantsPASS. This excludes auth/coldstart/soak/Azure capacity. A specialist retrieved official dated WestEurope/USD rates without credentials and calculated a$14.12 gross planning scenario; lead independently recalculated$14.12298 and conditional$7.37670. The conditional SLA arithmetic99.85005% is an example with explicit assumptions, not a deployed guarantee. Actual spend is unknown.

Prepared the11-section README, scoped deployment/recovery/cleanup automation, course acceptance checklist and8minute demo runbook. P2 remains open: authorized cloud target/credit/spendingboundary, liveACR/Table/Queue/Functions/teardown evidence, realspend/cloudload, human team/campus/freshclone deployment/rehearsal/deployedbackup. No Azure account/resource commands were run, no billable resources provisioned, no human review/contribution invented. Optional Superdesign CLI authentication could not complete unattended; no canvas/result was claimed, local UI authoring continued under the user's implementation authorization. No new user-facing chat or automation was created.

Current course acknowledgement: I acknowledge the use of [OpenAI Codex](https://openai.com/codex/) to plan, implement, test, review and document this fictional-room project. The prompts used include the pasted development-lead request, P0–P2 priority/verification instructions, and the earlier room-mode/sorting and workflow prompts recorded in this companion. The output was used in source/tests, deployment preparation, report, evidence and handoff documents. Human teammates must review and understand the submission; AI is not for assessed questions. See [the durable checkpoint](docs/evidence/DEVELOPMENT_CHECKPOINT.md).

### Linux and Students publication continuation

The automatic goal continuation revalidated44 unchanged source identities and the missing authorized target/state. Independent review identified an actual local coverage gap: ACA requires Linux/amd64, while earlier container evidence was arm64 and Function native imports were macOS. Codex built Linux/amd64 and passed the same real HTTP/nonroot/volume recreation acceptance. The staged Function ZIP passed Python3.12.16 Linux native Pydantic/cryptography/Azure SDK imports, dependency consistency, three real SDK trigger registrations and duplicate-safe persisted simulated receipt checks with networking disabled. These are not Azure host/identity/binding observations. A redundant public PyPI-download rebuild timed out; its failed log is retained, and successful offline reuse of the first installed image is explicitly documented. No failed build is described as passing.

Official Microsoft ACR documentation revealed a free-credit Tasks restriction. A specialist added explicit `image_build=local|acr`, Students-local default, preflight before cloud mutation, Linux/amd64 assertion, actual owned registry hostnames, isolated temporary credential configuration/token handling, scoped push and no fallback. Fourteen meaningful safety tests extend infrastructure coverage to43; a nonauthor independently reviewed and reran them. The lead also executed the actual isolated Docker build phase with a test gate stopping before any Azure CLI credential/token request or push. Deployment metadata is excluded from web build context. No Azure account/resource command or billable provisioning occurred.

Full integrated checks after these bounded changes: **284 passed on Python3.12.16 in40.76s and284 on3.14.7 in45.97s**, one inherited warning each. No app/UI/domain/worker source changed, so the prior4-browser journey evidence remains applicable; it was not repeatedly rerun. Source identities, report, checklist and checkpoint were updated. P2 remains unchecked: authorized target/credit/spending boundary, actual registry/cloud/data/trigger/cleanup/spend measurements and human course gates still require external input. [Evidence](docs/evidence/P2_LINUX_PREPARATION.md).

### User-supplied demo target and financial clarification

The user supplied a Students subscription, the existing `rg-p2-student-dev`, Spain Central, a proposed USD10 allowance and alert recipient, then clarified the allowance covers the demo deployment/teardown rather than ongoing monthly hosting. Codex saved that correction in its own indexed memory. The user later reported sufficient EUR credit and approximately a year remaining; exact personal balance/account/recipient values are kept in private excluded input.

Codex performed scoped read-only Azure CLI checks: subscription enabled, exact group empty/unmanaged/unlocked with null tags and no budgets, metadata West Europe with Spain Central service listings, management permission metadata, required provider states and a group Cost Management query. Cost query rows were empty, so no billing currency, credit balance or zero-spend claim was inferred. Seven service providers require registration. No Azure provider/resource/budget/role write has occurred during this preflight. The computer-use tool was not approved for Google Chrome, so no browser balance was inspected; no password or school booking credentials were requested.

A specialist retrieved Spain Central prices and recalculated the short demo model (about USD2.21 planned; USD5.39 two-web-replica compute sensitivity under stated assumptions). The ECB reference rate was retrieved with certificate verification to prepare a conservative EUR8 operating/alert amount within the USD10 outer allowance. Actual budget currency must be read back before billable resources. The alert destination and concrete demo lifecycle remain subject to the final review of the original pending proposal.

The existing-group change uses explicit mode, write-ahead owned-child manifest, unique budget/role names, group/tag preservation, provider preflight/registration separation and cleanup restricted to owned entries. A portability review caught that private target inputs were described as ignored but lacked the exact Git rule. Codex fixed it immediately and verified real Git ignore behavior in a disposable repository with placeholder data; no private file was staged, committed or uploaded. Final preparation/tests/review are recorded in the linked evidence as completed, not presumed. The reference app and school connector remain untouched.

### Approved live demo continuation

The user explicitly approved the Spain Central short demo, seven provider registrations, EUR8 budget with 80% alert and owned-child cleanup preserving the existing group; USD10 remains the outer demo allowance. All seven providers were registered. Budget readback confirmed EUR before any billable resource. Azure's numeric missing-budget404 and notification label/integral-float normalization required bounded CLI compatibility fixes; independent review and focused regressions passed. The original exact-intent state was preserved. Two identities, two LRS storage accounts and a Table were then created. A documented Storage `QueueNotFound`404 stopped the next optional lookup; a bounded HTTP404 allowlist/regressions are being reviewed before resuming the same manifest. These partial observations do not establish deployed app/worker/cleanup success.

Specialists prepared guarded cloud API acceptance, a real-browser recording and a read-only managed-identity Table probe. They have not executed live cloud actions. The user supplied IE University Tower as the presentation campus; exact session time remains unspecified. Human contributions, teammate reproduction and rehearsal remain open.

The reviewed optional Storage/RBAC404 handling let the retained run create its three queues, private deployment container, scoped data/host roles, own ACR and Linux/amd64 image publication. Full integration checks passed336 cases on Python3.12.16 in42.45s and Python3.14.7 in47.56s, one inherited upstream warning each. Monitoring/hosting creation continues; app/trigger/teardown evidence is still pending. Managed Table probe evidence validation was tightened after independent review found terminal-receipt mismatch and partial exclusive-allocation false-observation cases; pure helper regressions and independent rereview passed without live calls.

Actual standard Consumption environment provisioning succeeded with no custom subnet or customer infrastructure resource group. Azure returned a server error after committing the first private app revision; exact owned-resource GET shows it running/ready, so the original state is being reconciled. Independent monitoring review found successful Function invocations would be filtered by the host's Warning default; the lead added the official Host.ResultsInformation app-setting override before Function deployment rather than weakening invocation proof or changing runtime sources mid-run. Focused deployment checks now107passed1.78s. Live public booking/worker evidence remains pending.

The real Azure API journey passed76 core checks/125 HTTPS requests with no unexpected5xx and cleaned its own bookings; notification stayedPENDING for180s and is recorded as a failed background observation. Scoped error-level logs from the exact owned Function Insights resource identified a real platform import collision: our generic worker module resolved Azure's worker.py. A specialist renamed it to booking_worker.py without changing worker business logic and added an isolated Azure-path/preloaded-module regression. Root is completing teardown before a fresh corrected-source run; it will not edit the old source fingerprint to bypass recovery. Cleanup also exposed a Flex plan already absent after site deletion; the guarded cascade reconciliation has108 focused passing cases and independent review pending. Failure artifacts are retained separately from eventual rerun results.

The user requested placeholders for human members, contributions and the exact presentation appointment. Codex saved that instruction in its own indexed memory and inserted clearly labelled fields; no human work or appointment was invented. The changed documents'71 local links were checked. The namespace fix passed350 full-suite cases on each runtime and an independently reviewed Linux artifact validation; first-run cleanup encountered a transient local DNS outage and resumed once Azure responded. Cost Management is being queried separately; empty rows will not be described as zero spend.

Final first-run inventory exposed one automatic Insights Smart Detection action group outside the25-entry manifest. Microsoft documentation, an initially empty group, creation2.1353seconds after the owned component completed, one creation correlation and unchanged default metadata supported attribution. An independent reviewer approved a separate posthoc side-effect journal rather than fake tagged ownership. Root rechecked exact metadata fingerprint, sole-resource inventory, no Smart Detector rules and original group metadata, deleted only that exact group, and verified inventory0/group preservation. The original manifest was not rewritten. Next-run infrastructure is being changed to precreate a disabled tagged default action group before Insights, with no notification receivers and ordinary ownership/collision cleanup. First-run resources are all removed.

Corrected release integration passed379 tests on each runtime (3.12:44.75s;3.14:50.14s), one inherited upstream warning each. The explicit disabled/tagged default action group was independently reviewed and its focused cases passed; no receivers are configured, and reads after Insights/end reject unexpected changes. Root archived the first private state/config, changed only the implementation-chosen name prefix for the fresh target, and began the corrected deployment under the same total demo allowance. First-run cleanup is complete; the new run's actual verification remains pending. Current code/config/test identities are retained in CLOUD_RELEASE_SOURCE_SHA256.json. A later Cost Management retry again returned429; no actual amount is invented.

The corrected Azure run passed76core API checks/100requests with zero unexpected5xx, observed its active booking becomeSIMULATED after52.421s, and exposed all three real Function registrations. Root retained the own-ACR digest/ready revision and HTTPS managed readiness. Actual timer dispatch and Queue-function request/trace correlations were queried from the owned workspace; a later query resolved ingestion lag and matched the exact booking event to successful invocation419f81ed-dc46-4903-954e-56aefdb47854.

The app's existing managed identity directly read22selected bookings,5slots,44outbox events and44matching receipts. This covers18load,3core-fixture and1worker record, not the3recording records. All18load records wereCANCELLED and selected slot allocations zero. No operator data role, app endpoint or persisted runtime source was added. The installed CLI required a short no-shell console startup command and wrapped compressed stdin; failed long-URL/shell/stream preparation attempts and a warm-up timeout were not treated as passes. Raw consoles stay private. Only the reviewed allowlisted JSON projection is public.

Actual cloud load preserved invariants and produced no unexpected5xx but **failed** the1second target:138operations/7.259s,18creates/42expected409, overallp952880.838ms. The missed target is retained as a measured limit. The real65second1440x960 browser backup passed fictional both-mode/sort/stale-conflict/reload/cancellation checks and own cleanup. An initial missing video encoder failure was preserved; the pinned project-cache encoder was installed/selected. Independent local metadata/sampled-frame review passed. Recording evidence personal paths were normalized; a small operator-error redaction change passed node syntax checking after the379-test release milestone, without changing app source.

An independent specialist validated event/row/invocation joins, load cleanup, video hash and claim boundaries. Microsoft’s current official SLA DOCX was downloaded and locally converted with anydoc; its subscription-credit exclusion means this credit-funded demo makes no contractual SLA claim. The99.85005% calculation is illustrative. Final owned-resource teardown is now active; Azure's empty environment is still asynchronously ScheduledForDelete. No final cleanup success is claimed before verified absence and group/budget/role checks.

### Final demo cleanup and handoff

The approved teardown completed: all 26 tracked entries are removed. An independent scoped readback at 13:41:15 UTC on 30 November 2026 confirmed zero resources, budgets and group-scoped roles, with the original resource-group metadata preserved. The seven provider registrations remain enabled. The historical demo URLs are retired. [Cleanup evidence](docs/evidence/AZURE_FINAL_CLEANUP.json).

The final subscription-scope ActualCost request was filtered to the exact approved resource group and returned HTTP429; no actual amount, zero-spend assertion or further retry is claimed. The SLA qualification uses the exact current official DOCX, extracted locally with the conversion skill; its credit-funded exclusion and conditional arithmetic remain explicit. The report, course acceptance checklist, runbook and durable checkpoint now describe the verified outcome, the failed 1000 ms latency target, and the user's requested placeholders. Human fresh-clone deployment, contributions, appointment, full rehearsal and submission remain unfinished. [Current handoff](docs/evidence/DEVELOPMENT_CHECKPOINT.md), [cost result](docs/evidence/AZURE_FINAL_COST_QUERY.json).

No application source changed after the 379-test release on both runtimes. The sole later operator diagnostic redaction passed Node syntax checking. Final documentation links, JSON parsing and a bounded privacy scan are recorded in [the final link check](docs/evidence/FINAL_LINK_CHECK.json). These checks do not establish a future repository-history audit, human review or full P2 completion.

### Continued completion audit and clean handoff

The continuation compared all eleven report sections with the handout and independent review: nine content checks are complete; actual cost and human contributions remain open. Compound human deployment, rehearsal, repository/history and submission gates remain separate. Codex then prepared the stdlib allowlisted [handoff packager](scripts/package_submission.py), public guide and boundary tests. It excludes private target/state/cache/key/reference files, records source/export hashes and transforms exported document copies only. Independent review found a Markdown-title/nested-label gap; the checker now validates the supported title forms and rejects unsupported nested/image-wrapped labels instead of skipping destinations.

A fresh temporary extraction exposed README's missing `.cache` setup step. The failed setup record was preserved and the command corrected. The new extraction then passed **403 tests on Python3.12.16 in42.78s**, including24 packaging checks, with one inherited warning. Imports resolved to extracted source; application identity matched the actual Azure release. Existing locked dependencies were reused. [Actual scope/input identities](docs/evidence/SUBMISSION_EXTRACTED_CHECK.json), [raw output](docs/evidence/SUBMISSION_EXTRACTED_PYTHON312_TESTS.txt), [bundle guide](docs/SUBMISSION_BUNDLE.md). A preliminary exact private-identifier scan found zero matches in174 exported text entries; final artifact hash/link checks are external to the ZIP to avoid recursive hashes.

No Azure/account/browser/Git/dependency-install or human action occurred in this continuation. Both cloud attempts remain removed; actual spend and human assessment gates still require external evidence. The original379-test release remains unchanged, with the added local packaging checks separately identified. The candidate is not submitted or uploaded.
