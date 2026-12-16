# Prioritized development plan

Updated: 2026-11-30.

This development chat is authorized to implement the handoff. Check off work only after its verification succeeds and the evidence is recorded.

Current verified state: **379 tests pass on each Python runtime**. The corrected Azure demo passed 76 live API checks, real timer/Queue processing and selected managed-data verification; its 65-second backup is saved. All 26 tracked entries are removed, with zero resources, budgets or scoped roles and the original empty group preserved. The cloud p95 of 2880.838 ms failed the 1000 ms target. Actual spend and the remaining course checks are documented in the [course checklist](../docs/COURSE_ACCEPTANCE.md). The group reports that it has already presented. [Current checkpoint](../docs/evidence/DEVELOPMENT_CHECKPOINT.md). Earlier execution-history entries describe their original milestones.

## Completed workflow setup

- [x] Create `Final_Project/lessons.md` for reusable lessons from user corrections, linking to the individual memory records.
- [x] Update workspace and project guidance to read `memory/MEMORY.md`, `Final_Project/lessons.md`, and this checklist at the start of every new session, and to plan here before building.
- [x] Save this workflow as its own indexed memory file and record the contribution in `Final_Project/AI_USE.md`.
- [x] Read back the startup documents, verify their local links and memory index coverage, then mark the setup items complete.

Completed 2026-11-30: created the lessons log, updated both startup instruction files, saved and indexed the workflow reminder, and updated the AI use companion. Read back all three startup documents and checked local links and memory index coverage.

## Goal and scope

Build a self-contained booking project with **fictional rooms**, using Python/FastAPI, Docker, and Azure where appropriate. Help users find suitable rooms by **availability and capacity**. Library rooms share seat capacity; group rooms are exclusive to one group per slot. Preserve `Final-Patricio/` as inspiration only.

The user reports that the existing school portal uses Microsoft sign-in through Blackboard but lacks sorting. Our project does not depend on that portal, school credentials, real inventory, or school SSO. A connector for real bookings is the final optional task.

## Completion rules

- Work in priority order. P0 protects correctness; P1 completes the main app; P2 satisfies Azure and submission requirements; P3 is optional. P2 is required for the course even though it follows local feature development.
- Every task below defines an output, verification procedure, pass criteria, evidence, and dependencies. Future tests are **tests to add**, not existing passing tests.
- Save new verification records under `docs/evidence/`, identifying the task ID, date, command or manual procedure, environment, expected result, actual result, and limitations. Redact secrets and personal information. Link the evidence when checking off a task.
- Agree contracts before parallel work and give each file one owner. A task with an unmet dependency stays unchecked.
- A local test does not prove Azure behavior. A script does not prove deployment. A simulated confirmation does not prove email delivery.

## Verified starting state

Before the planning-only instruction, an independent backend was created in `src/web/booking_app/`; no reference-app files were changed. This is a starting implementation to review, not a completed project. See [the baseline evidence](../docs/evidence/BASELINE_2026-11-30.md) and [development handoff](../docs/DEVELOPMENT_HANDOFF.md); use [the separate workflow](../docs/SUBAGENT_WORKFLOW.md) when delegating.

- [x] File-backed SQLite development storage and an Azure Table adapter with conditional transactions. Azure checks used offline substitutes only.
- [x] Registration/login, persistent sessions, logout/expiry, CSRF/Origin checks, basic account-request rate limiting, and owner-only reservation access.
- [x] Fictional catalog, aggregate availability, both room modes, atomic cancellation, date-scoped idempotency, and transactional outbox records.
- [x] Local baseline: **138 tests passed on Python 3.14.7**: 42 HTTP, 32 storage, 56 security, and 8 reservation-transaction cases, including separate-process races. Command: `.venv/bin/python -m pytest --basetemp=.cache/pytest`. One upstream Starlette/httpx deprecation warning remains.
- [x] Package configuration, pinned runtime/test dependencies, ignore rules, and Dockerfile exist. **The image was not built** because Docker was unavailable; Python 3.12/container execution and live Azure storage remain unverified.

No custom interface, sorting API, queue worker, Azure deployment automation, school SSO, or school-site connector is implemented in the new app. Outbox records remain `PENDING` until a worker is built. Current provisional policy: one-hour slots 08:00–21:00 in `Europe/Madrid`, a default 30-day horizon, cancellation before slot start, and no per-user overlap restriction.

## P0 Verify and protect the foundation

### P0.1 Reestablish the baseline in the development chat

Completed locally30November2026: 138 baseline tests reproduced on3.14.7; pins/hashes matched;3.12.16 also138passed. [Evidence](../docs/evidence/P0_1_BASELINE_2026-11-30.md).

- [x] **Output:** inspect the independent backend and reproduce its tests before changing it; preserve the reference app.
  **Verify:** follow `README.md`; install the pinned test requirements in an isolated environment, then run `python -m pytest --basetemp=.cache/pytest`.
  **Pass:** all existing tests pass; record count, runtime, Python version, and warnings. Explain any difference from 138.
  **Evidence:** test output and starting-file summary. **Dependency:** read memory, lessons, this plan, and the development handoff.

### P0.2 Verify configuration and the intended runtime

Completed locally30November2026: Production rejects invalid settings;3.12 suite/container health/nonroot/mounted-volume recreation passed. [Evidence](../docs/evidence/P0_FOUNDATION_ACCEPTANCE.md).

- [x] **Output:** production-configuration tests and a reproducible container run, without silent storage fallback.
  **Verify:** add tests that production rejects SQLite, missing Azure configuration, and insecure cookies. Run the suite with Python 3.12; build with `docker build -f src/web/Dockerfile -t campus-booking:dev .` when Docker is available. Start in explicit development mode and check health/readiness.
  **Pass:** invalid production settings fail before serving; the image builds; health endpoints work; restarting a development container with a mounted data volume preserves a booking. Record blockers instead of claiming a pass.
  **Evidence:** configuration-test output, image identity, health responses, and restart result. **Dependency:** P0.1.

### P0.3 Preserve security and reservation invariants

Completed locally30November2026: 270 tests pass on each runtime, including deterministic cancellation fix and separate-process contention; public Azure gate remains P2. [Evidence](../docs/evidence/P0_FOUNDATION_ACCEPTANCE.md).

- [x] **Output:** regression gates for later changes and a review of public deployment settings before Azure exposure.
  **Verify:** run security, storage, HTTP, and transaction tests. Retain anonymous/forged-owner rejection, CSRF/session checks, honest 503s, and concurrent create/cancel cases. Review HTTPS, cookie/proxy trust, request limits, secrets, and the basic rate limiter for the chosen host.
  **Pass:** concurrent requests never exceed library capacity or claim a group room twice; cancellation releases once; retries allocate once; callers cannot read or change another user's bookings. Resolve identified deployment security gaps before marking public deployment ready.
  **Evidence:** regression output and resolved configuration findings. **Dependency:** P0.1; repeat relevant gates after P1 changes.

## P1 Complete the main booking app

### P1.1 Add availability and capacity sorting

Completed locally30November2026: Search API/sorts/filters/privacy/updates accepted, independent review complete. [Evidence](../docs/evidence/P1_BROWSER_ACCEPTANCE.md).

- [x] **Output:** a documented room-search API for a selected date, slot, and party size, with availability-first and numeric capacity sorting. Keep filtering separate from sorting.
  **Verify:** add HTTP tests using capacities 4, 8, and 12, both room modes, a partially occupied library, a full library, and an occupied group room. Check ascending/descending capacity, availability ranking, stable ties, invalid sort values, and changes after booking/cancellation.
  **Pass:** capacity sorts numerically; suitable available rooms rank before unavailable ones; library availability uses remaining seats, while group-room availability requires exclusivity and sufficient total capacity. Document a stable room-ID tie break. Invalid sorts return 422. Results contain no names, emails, or booking purposes.
  **Evidence:** API contract, expected ordered fixture IDs, and test output. **Dependency:** P0.1; preserve P0.3. **First feature to build.**

### P1.2 Build the room discovery interface

Completed locally30November2026: Desktop/375px controls, date/slot/all-control refresh persistence, keyboard, loading/empty/error states passed. [Evidence](../docs/evidence/P1_BROWSER_ACCEPTANCE.md).

- [x] **Output:** a responsive page using room search, with date/time/party-size inputs, room-mode filtering, and availability/capacity sort controls.
  **Verify:** browser checks at desktop and 375-pixel width. Change sorts, date/slot, and room mode; exercise loading, no-results, invalid-input, and server-error states. Operate controls by keyboard.
  **Pass:** visible order matches the API; library cards show remaining seats; group rooms show exclusive availability; selected controls survive refreshes; no horizontal overflow or inaccessible primary action. Label the catalog as fictional project data.
  **Evidence:** browser results and screenshots of both modes/sorts and failure/empty states. **Dependency:** P1.1's contract; UI can start against agreed fixtures while search is implemented.

### P1.3 Finish the complete reservation journey

Completed locally30November2026: Two-user both-mode conflicts/sharing/privacy, dropped-response retry, cancellation, logout and actual process restart passed. [Evidence](../docs/evidence/P1_BROWSER_ACCEPTANCE.md).

- [x] **Output:** sign-in/out, confirmation, own bookings, and cancellation connected to the API.
  **Verify:** two-user browser scenarios: share library seats until full; attempt a second group-room booking; retry submission; cancel twice; revisit after logout/restart. Make a search result stale by consuming its final capacity from another session.
  **Pass:** both room rules hold; stale results yield a clear conflict and refreshed availability; no duplicate booking; each user sees only their own records; unsafe text stays text. Sorting updates correctly after booking/cancellation.
  **Evidence:** browser/integration output and a fictional booking/cancellation recording. **Dependency:** P1.2 and P0.3.

### P1.4 Implement durable background confirmation

Completed locally30November2026: 37 worker tests plus full suites pass; real SDK timer/Queue registration. Outputs are simulated receipts; live trigger is P2.1 gate. [Evidence](../docs/evidence/P1_4_WORKER.md).

- [x] **Output:** timer-driven outbox dispatcher, Storage Queue, and queue-triggered Function with statuses, retries, and poison-message handling.
  **Verify:** add tests for persisted dispatch, duplicate events, transient/permanent failures, cancellation before processing, and restart after publishing. Process a booking with the worker initially offline. Verify the actual Azure trigger under P2.1.
  **Pass:** committed bookings retain event intent; worker failure does not undo a booking; retries do not duplicate booking effects; stale confirmations are suppressed; repeated failures reach documented recovery. Distinguish simulation, provider acceptance, and failure. Do not promise exactly-once SMTP delivery.
  **Evidence:** worker tests, state transitions, and retry/recovery traces. **Dependency:** agreed outbox contract and P0.3; can proceed alongside the interface.

## P2 Deploy and demonstrate the required Azure system

### P2.1 Make deployment and teardown reproducible

- [ ] **Output:** infrastructure/deployment code for the named Students subscription and allowed region: own ACR, Container Apps, managed Tables/Queue, Functions, identities/secrets, budget, and project tags.
  **Verify:** another teammate deploys from a fresh clone, proves own-ACR image pull, books both room types, and observes the queue trigger. Interrupt deployment and recover/clean up recorded resources. Run teardown and verify removal before discarding recovery state.
  **Pass:** all seven handout minima have evidence; no hidden hand-created dependency; failed runs remain identifiable; cleanup touches only project resources. A budget is described as an alert, not a hard cap.
  **Evidence:** redacted results, image/revision, service inventory, managed-data checks, worker trace, budget/tags, and cleanup result. **Dependency:** P0.2, P0.3, P1.4, and agreed Azure target. No school credentials required.

### P2.2 Measure reliability cost and scale

- [ ] **Output:** dated monthly estimate, actual spend comparison, composite SLA, data redundancy/recovery rationale, and scaling measurements.
  **Verify:** source prices/SLAs for deployed tiers/region; independently recalculate totals; obtain real Cost Management figures; run a defined concurrent mixed-mode workload and check stored capacity afterwards. Set any latency target before measuring.
  **Pass:** each figure has sources, assumptions, or measurement procedure; estimate and actual spend remain distinct; synchronous booking and background notification reliability are separate; give a numerical bottleneck and response. No fabricated capacity/spend.
  **Evidence:** dated pricing, calculation inputs/results, redacted spend, workload/results, and invariant check. **Dependency:** P2.1 for deployed measurements; draft assumptions/estimate earlier.

### P2.3 Complete the report and demo

- [x] **Current continuation audit:** lead and independent specialist compared all eleven current README sections with the authoritative handout and retained evidence. **Actual:** nine report-content checks complete; actual cost and human contributions remain open, with human reproduction/rehearsal/submission/history gates separate. No cloud request or unchanged full-suite rerun was needed. **Evidence:** [course acceptance](../docs/COURSE_ACCEPTANCE.md); local links are included in the final bundle verification below.
- [x] **Clean teammate handoff:** implemented the allowlisted local ZIP/manifest/checker and obtained independent review, including a Markdown title/nested-link guard correction. **Actual:** fresh extracted-source suite403passed on Python3.12.16 in42.78s, including24 packaging checks; imports and application release identity verified. Initial missing-cache setup failure retained and README corrected. Final ZIP/check report stays under ignored `dist/` to avoid recursive hashes; code/config identities tie it to the tested candidate. No human fresh-clone, Git or submission claim. [Guide](../docs/SUBMISSION_BUNDLE.md), [results](../docs/evidence/SUBMISSION_EXTRACTED_CHECK.json).

- [ ] **Output:** eleven report sections, current diagram/service mapping, actual team contributions, AI acknowledgement, eight-minute deployed demo, and backup recording.
  **Verify:** use the authoritative course README as a checklist; follow fresh-clone commands literally; resolve report links; time a rehearsal; have each teammate answer architecture/failure/cost/scale questions without AI during assessment.
  **Pass:** report and evidence match deployment; all eleven sections are substantive; the demo includes sorting and both room modes; presentation fits eight minutes with three minutes for questions. State limits and confirm campus deadlines.
  **Evidence:** completed handout checklist, link check, rehearsal notes, and recording. **Dependency:** P1.3, P2.1, P2.2; maintain docs throughout development.

## P3 Optional school site integration

### P3.1 Connect to the school service to make real bookings

- [ ] **Optional and last:** investigate an authorized interface to the school's booking site, including Microsoft/Blackboard identity only if required there.
  **Verify:** document the official interface, permitted use, access, and test environment first. If available and separately authorized, test room-ID mapping, sign-in expiry, duplicate requests, confirmation/cancellation, and outages before a controlled test booking.
  **Pass:** only an explicitly authorized request makes a real booking; retries do not silently duplicate it; outages are honest; disabling the connector leaves all fictional-room features/tests working. Without access, leave this unchecked and state the exact dependency.
  **Evidence:** interface/access decision, mapping contract, isolated tests, and approved test result if implemented. **Dependency:** main app and course deliverables complete, with authorized school access. This must never block the core project.

## Execution history — 30 November 2026

The intermediate milestones below are historical. The durable checkpoint at the end supersedes old Docker/race/in-progress statuses.

Lead owns shared API/configuration, dependencies, checklist, evidence, and AI record. First reproduce the pinned baseline without source changes (P0.1), inspect runtime/tool availability (P0.2), and obtain independent security review (P0.3). Then freeze the search contract and delegate domain, interface, and verification work with separate file ownership. Background processing and infrastructure preparation follow in parallel once their interfaces are agreed. No cloud provisioning without a named authorized target/spending boundary; no school connector.

- [x] P0.1: 138 passed in 31.07s on Python 3.14.7; pins/hashes match. [Evidence](../docs/evidence/P0_1_BASELINE_2026-11-30.md).
- [x] P0.2/P0.3 configuration/runtime/security checks passed locally; Azure release gates retained underP2.1.
- [x] P1.1 search contract, implementation, acceptance tests and independent review complete.
- [x] P1.2/P1.3 responsive interface and reservation journey:4 final browser scenarios passed. [Evidence](../docs/evidence/P1_BROWSER_ACCEPTANCE.md).
- [x] P1.4 local durable worker, retry/cancellation/restart/poison gates passed. Actual Azure trigger remainsP2.1.
- [ ] P2 automation, local validation, sourced analysis/report/demo preparation; cloud/human gates remain explicit.

Wave 1 contract frozen in [SEARCH_API.md](../docs/SEARCH_API.md). Domain specialist owns service.py plus tests/test_search.py; lead owns route integration/config/boundary. Security reviewer owns P0_3_REVIEW.md only. Cloud specialist owns preparation notes until explicit worker assignment.

Milestone: original pins also pass on Python 3.12.16: **138 passed, 1 warning in 27.75s** ([raw](../docs/evidence/P0_2_PYTHON312_TESTS.txt)). Production/body/hash regression additions initially 15 passed; expanded endpoint checks pending integration. P0.2 remains unchecked because Docker daemon is absent. P0.3 fixes implemented for review findings; independent review/integrated suite next. P1.1 domain/search targeted suite **83 passed**; lead integration review pending. UI and durable worker underway. Infra preparation ownership transferred to search_domain, files infra/** and tests/test_infra.py only. No authorized Azure subscription/region/RG/spending boundary provided; no resources provisioned.

Milestone:4 Chrome browser acceptance scenarios passed in10.0s, including375px keyboard/no-overflow, two independent users/stale conflicts/dropped-response retry, and actual Uvicorn process restart preserving session+booking. [Evidence](../docs/evidence/P1_BROWSER_ACCEPTANCE.md). Source-level independent review requested stronger date/slot/control-persistence/order assertions; added, awaiting final browser run. Docker Desktop started; image built, Python3.12.16/UID10001 verified and two bookings/session survived container removal+recreation with a mounted volume; temporary resources cleaned. [Container evidence](../docs/evidence/CONTAINER_CHECK.json).20-client local load494ops,p95130.61ms, no unexpected5xx, invariantsPASS; this is notAzure capacity.

Final suite found a real cancellation read race (262passed1failed): one process reads a pre-cancel booking then a post-cancel slot and returns503. P0.3 remains in progress until deterministic fix+separate-process/integrated verification pass. Domain specialist owns service.py + test_cancel_interleaving.py for fix; tests are not weakened. Worker now37 tests; infra29 tests offline.

## Durable checkpoint — end of local implementation milestone

P0.1–P1.4 local pass criteria are verified. Final source is stable: **270 passed on Python3.12.16 in41.32s;270 passed on Python3.14.7 in46.22s**, one inherited upstream TestClient warning each. **4 browser acceptance scenarios passed in10.2s** with expanded date/slot/all-control persistence and ordering checks. The final image was rebuilt after the cancellation fix and passed real container/volume recreation acceptance. Independent reviews resolved security/config/slot/cancellation/recovery findings without weakening tests.

P2.1–P2.3 remain **unchecked**. Azure IaC/deploy/verify/teardown preparation has29 offline safety tests; the report has11 substantive sections, sourced cost/SLA/scale planning, local load measurements, and an8minute demo runbook. Missing: authorized Students target/allowedregion/newRG/spendingboundary and credit, actualAzure deployment/ownACRpull/manageddata/trigger/recovery/teardown, realspend/cloudload, teammate freshclone deployment, actualhumancontributions/campus/timedrehearsal/deployedbackup. No schoolconnector used;P3.1 remainsoptional/inactive.

Read [DEVELOPMENT_CHECKPOINT.md](../docs/evidence/DEVELOPMENT_CHECKPOINT.md) for exact commands, evidence, blockers and next action. The overallP0–P2 goal is **not complete**. Do not repeat passing local checks without source changes or a new finding; continue with authorized cloud evidence when external inputs arrive.

## Continuation audit — Linux deployment preparation

Previous goal turn made implementation/verification progress. Revalidated all44 source identities unchanged and no authorized target/recovery state. P2 remains externally blocked, but one concrete local runtime gap remains: Docker acceptance was arm64/macOS-hosted whereas Azure Container Apps expects its supported Linux image architecture. Before any cloud attempt, confirm official architecture requirements, then build/accept Linux/amd64 and validate the staged Function requirements/import/registration in Linux/Python3.12. This bounded check does not replace Azure evidence or reopen passing unrelated tests. Lead owns any scripts/container_check.py parameter and new evidence; cloud specialist owns read-only P2_LINUX_PREPARATION_REVIEW.md.

- [x] Official ACA Linux/amd64 requirement confirmed; actual target image/HTTP/volume acceptance passed. [Evidence](../docs/evidence/P2_LINUX_PREPARATION.md).
- [x] Staged Function native dependencies, pip consistency, registrations and duplicate-safe receipt passed in Linux/Python 3.12 with networking disabled; live trigger remains open.
- [x] Results/checkpoint/AI record refreshed; P2 remains unchecked.

Official ACR documentation checked during continuation warns task runs are temporarily paused for Azure free credits. This is an offer/support dependency, not a proven failure in the unknown Students target. Add an explicit local Linux/amd64 build + own-ACR push path (default) with opt-in ACR Tasks, scoped temporary Docker authentication, recovery fingerprints and offline safety tests. Infra owner: search_domain (infra/**, tests/test_infra.py, P2_IMAGE_PUBLICATION_PREP.md); cloud specialist independently reviews. No cloud mutation/login occurs in this run.

Continuation result: Students default publication now uses explicit local Linux/amd64 build/push, with opt-in ACR Tasks due the current free-credit restriction. Added14 infrastructure cases (43 total), independent review and a real isolated local build stopped by a test gate before any Azure credential request/push. Full integrated results: **284 passed on3.12.16 in40.76s;284 passed on3.14.7 in45.97s**, one inherited warning each. Browser/application assets are unchanged since the4-scenario acceptance. The prior270-test evidence is retained as the original milestone, not the current count. [Linux evidence](../docs/evidence/P2_LINUX_PREPARATION.md), [image publication](../docs/evidence/P2_IMAGE_PUBLICATION_PREP.md). No approved target appeared; no Azure operations ran.

## P2 target preflight — historical decisions and verified outcomes

The user supplied an active Students subscription, existing named resource group `rg-p2-student-dev`, policy-permitted `spaincentral`, proposed USD10/month maximum and80% alert to the proposed recipient. Available credit, billing currency and recipient confirmation remain pending; the message requests approval rather than asserting those are verified. Read-only target/cost/region/inventory checks are authorized. No billable provisioning or budget notification configuration until the exact proposal is reviewable and authorization is clear.

- [x] Verify scoped CLI access, original group metadata/empty inventory and permitted region. **Actual:** preflight and both lifecycle runs verified. [Preflight](../docs/evidence/P2_SPAINCENTRAL_PREFLIGHT.md).
- [x] Verify currency before billable actions; retain unavailable credit/billing facts explicitly and reprice the approved demo. **Actual:** Azure budget EUR readback; user-reported credit retained privately; Spain Central lifecycle forecast compared with the corrected USD10 total allowance. This does not complete actual-spend verification. [Cost preflight](../docs/evidence/P2_SPAINCENTRAL_COST_PREFLIGHT.md).
- [x] Implement and verify safe use of the existing empty group, exact ownership, recovery and preserved-group cleanup. **Actual:** both cleanups verified; final independent readback is zero. [Final cleanup](../docs/evidence/AZURE_FINAL_CLEANUP.json).
- [x] Resolve the concrete target/cost/alert/cleanup proposal before provisioning. **Actual:** user approved the demo plan, stricter EUR8 operating amount and alert recipient. [Boundary](../docs/PROJECT_DECISIONS.md#demo-deployment-boundary).

User clarification:USD10 is the proposed total demo deployment/teardown allowance. It is not an authorization for ongoing monthly hosting. Use the short lifecycle forecast, retain the monthly budget alert only as a supplementary Azure notification mechanism, and verify credit/currency before billable actions. [Memory](../docs/PROJECT_DECISIONS.md#demo-deployment-boundary).

Read-only Azure target preflight confirmed activeStudents, existingemptyRG/tagsnull, RGmetadataWestEurope and SpainCentral service listings;7 requiredprovidersareNotRegistered. CostManagement returnednorows/currencyvalue. Userreported sufficient EURcredit/about1year. No providerregistration or billablewrite has occurred. [Evidence](../docs/evidence/P2_SPAINCENTRAL_PREFLIGHT.md).

Concreteexisting-group proposal is ready and finalconfirmationrequested because the suppliedalertrecipientwasexplicitlypending. Fullintegration:311passed onPython3.12.16 in42.30s and311 on3.14.7 in47.28s, oneupstreamwarningeach;70infrasafetycasesindependentlyreviewed. Actualread-onlyscriptpreflightmutation=false/groupempty/7missingproviders. NoAzurewrites. [Proposal](../docs/DEMO_DEPLOYMENT_PROPOSAL.md), [preflight](../docs/evidence/P2_TARGET_LIVE_PREFLIGHT.json). Publicstandalone-docrepairsproceedindependentlywhiletheconfirmationispending.

Userexplicitlyapprovedtheconcretedemoplan. Privateinputauthorization=true; startproviderregistration, thenbudgetcurrencygatebeforebillableresources. ApprovedscopeisUSD10demo/EUR8internal/80%EUR6.4alert,SpainCentral,existingRGpreserved. No repeatconfirmationwithinthisscope. [Authorization memory](../docs/PROJECT_DECISIONS.md#demo-deployment-boundary).

Approvedliveproviderstage: Microsoft.App completedfirst; ACRregistrationwaitwasstilllive. Root submittedtheotherfiveapprovednamespaceswithoutblockingwaitinparallel, withinthestoredoriginalintendedset. Theoriginalregistrationrunnerremainsactiveandwillverifycompletion; nojobwasrestartedandnobillableresourceshavebeencreated.

Liveapprovedstage: all7providerregistrationscompleted;312testsnowpassoneachruntime(Python3.12:45.17s;3.14:49.86s), oneupstreamwarning. Startingbudget-firstdeploymentwithcurrencyguard; resources/roles aremanifest-ownedandcleanupwillpreservetheexistinggroup. [Provider evidence](../docs/evidence/AZURE_PROVIDER_REGISTRATION.json). Actualdeploymentresultsremainpending.

Firstactualdeployattemptterminatedbeforethefirstbudgetwrite: AzureConsumptionmissingbudgetusesHTTPNotFoundwithnumericerrorcode404, whiletheCLIadapteronlyrecognizednamedcodes. StatePREPARED/budgetPLANNED/completed[];nobillableresourcescreated. Addedboundedallow_missingtranslationforthatobserved404, retaining403/429/5xxerrors;77focusedtestspassed. Independenttransportreviewrequestedbeforeauthorizedresume. [Actualresponse](../docs/evidence/AZURE_INITIAL_BUDGET_PROBE.json), [regressions](../docs/evidence/AZURE_BUDGET_404_TESTS.txt).

ActualbudgetexistsandAzureconfirmsEUR. Secondprebillstopwasbenignservicenormalization(labelactual80/float80.0); sourcecomparisonnowcanonicalizesknownlabel/integralfloatwithoutchangingoriginalstoredintent.85focusedcasespassed; originalintenthashmatchesredactedreadback. Noidentity/storage/registry/computecreatedyet. [Evidence](../docs/evidence/AZURE_BUDGET_NORMALIZATION_FIX.md).

Live continuation: budget, two managed identities, two LRS storage accounts and the application Table are manifest-owned. The next optional Queue lookup returned the documented HTTP404 `QueueNotFound`; deployment terminated without creating that Queue. Plan: recognize only documented missing Queue/Container/Table codes under the CLI's HTTP404 envelope, add negative permission/outage regressions, obtain independent review, and resume the same recovery state. Then verify Azure behavior and perform the approved owned-child teardown. Presentation campus supplied: IE University Tower; exact session time remains unspecified.

Storage404compatibilityfixpassedindependentreview; thesameruncreatedall3queuesandtheprivatedeploymentblob. ActualfirstroleGETthenreturnedHTTP404RoleAssignmentNotFoundbeforewrite. Exactcodeaddedtothesameoptional/HTTP404gate;95focusedcasespassed1.10s,wrong-scope/403/5xxremainerrors. Review/resumeusesoriginalmanifest;noACRorcomputeresourceyet. [Evidence](../docs/evidence/AZURE_STORAGE_404_FIX.md).

Independent review approved the exact actual RoleAssignmentNotFound404 handling; the same run now progresses through owned roles. Next bounded P2.2 preparation: a guarded cloud-only20logical-client x3iteration workload, tomorrow14:00, own fictional account with finally cleanup and method/status timing. Predeclared warm-operation target p95<=1000ms, no unexpected5xx and capacity invariants; this is a short measurement, not sustained Azure capacity. Root alone will execute after own revision readiness. Existing API acceptance uses10/11/12:00 and recording15:00 to avoid overlapping fixtures.

Liveintegrationboundary: allscopedrolesandownACRcreation/imagepublicationcompleted. FullsourcecheckswithactualAzureCLIregressionsnow**336passed**onPython3.12.16(42.45s)and3.14.7(47.56s), oneinheritedupstreamwarningeach. [3.12raw](../docs/evidence/AZURE_INTEGRATION_PYTHON312_TESTS.txt), [3.14raw](../docs/evidence/AZURE_INTEGRATION_PYTHON314_TESTS.txt). Monitoring/hostingcreationcontinues;noduplicatelivejobstarted.

Actual hosting compatibility issue: Azure CLI2.90's environment request was rejected with `ExpressAzureMonitorLogDestNotSupported`; the exact intended environment remains absent. Plan before implementation: replace implicit CLI environment creation with the current documented ARM2026-07-01 request specifying `environmentMode=WorkloadProfiles`, one Consumption profile and Azure Monitor logging. Preserve original resource identity/ownership manifest, poll its owned provisioning state before dependent writes, and reject wrong mode/profile/subnet/logging. Add focused readiness/failure/timeout regressions and obtain independent review; no global CLI upgrade, dedicated compute or new VNet is needed.

The explicit standard environment is observed Succeeded in Spain Central: sole Consumption profile, Azure Monitor destination, no custom subnet and no customer infrastructure resource group. Initial web create returned Azure500 after committing: exact scoped readback shows the run's web revision Succeeded/Running/Ready. Resume will reconcile its original CREATING manifest entry, not create a duplicate. This is actual interrupted-response recovery evidence. Successful Function invocation telemetry now has an explicit Host.ResultsInformation override in its pending settings phase, preserving the runtime source fingerprint.107 focused cases pass1.78s, including documented pending environment states. [Environment observation](../docs/evidence/AZURE_ENVIRONMENT_OBSERVATION.json).

Actual Azure app acceptance:76 core checks PASS,125 HTTPS requests with zero unexpected5xx; both-mode separate-process/cancellation/privacy checks and own-booking cleanup pass. Worker observation TIMEOUT after180s with PENDING; retain failed background result. Scoped own Function error logs identify a real import collision: `from worker import ...` resolves Azure's platform `worker.py`. Plan: rename our module to a project-specific name, add an Azure-host-path precedence regression, update packaging/native validator and imports, independently review and run focused/full checks. Runtime source fingerprint must not be bypassed: tear down the current owned run now, preserve redacted evidence/state, then create a fresh run with corrected source under the same approved target/spend/teardown boundary. [Actual acceptance](../docs/evidence/AZURE_APP_ACCEPTANCE.json).

First teardown found an Azure cascade: after owned Function app deletion, its exact Flex plan was already absent (ResourceNotFound). Cleanup stopped before further deletions because the predelete owner check expected it present. Bounded correction: recognize known optional-GET404 absence immediately before DELETE, record verified absence and skip mutation; present resources still require exact ownership, all candidates are checked before deletion, and unrelated entries remain untouched. A realistic dependency-removal regression passes,108 focused cases total1.86s. Independent review requested, then resume the original teardown state. [Actual probe](../docs/evidence/AZURE_CLEANUP_CASCADE_PROBE.json).

User requested placeholders for human team/contributions and the exact presentation appointment; keep those clearly labelled and do not fabricate completion. A transient local DNS failure interrupted environment-deletion polling; after connectivity returned, exact scoped GET shows ScheduledForDelete. Original teardown is resumed with its manifest, not replaced. Runtime sources are frozen after the namespace fix and350 full-suite passes on each runtime; current110 focused infrastructure cases include the actual container absence code.

Cleanup removed the environment and Insights; the workspace deletion returned an empty HTTP404 rendered by Azure CLI as exactly `ERROR: Not Found`. Plan: accept only that exact bare404 form for explicitly optional lookups, retaining mandatory/403/unknown-format failures, test those boundaries, review and resume. Cost Management returned429TooManyRequests; retain unavailable actuals and retry after the remaining run, not a zero-spend claim.

All24 non-budget entries are verified removed. One read-only budget GET remained stuck locally for38minutes after DNS recovery while a separate bounded GET succeeded. Root verified its exact PID/parent/own-budget GET argv, terminated only that stalled read-only child, observed the original actor exit2 with state retained, and restarted one cleanup actor. The budget is nonbillable; no billable services remained during this delay. Do not run concurrent mutation actors or treat a hung read as deletion success.

First-run cleanup fully verified:25 manifest entries removed, budget/roles absent, and the attributed automatic monitoring group was separately removed after independent review, exact unchanged metadata/inventory/rule checks and deletion readback. Original group metadata preserved; final inventory0. [Cleanup](../docs/evidence/AZURE_FIRST_RUN_CLEANUP.json), [attribution journal](../docs/evidence/AZURE_GENERATED_MONITORING_ATTRIBUTION.json).

Before the fresh run, explicitly create the default-named Smart Detection action group as a disabled, tagged, manifest-owned resource BEFORE the Insights component. Use the documented global2023-01-01 API, SmartDetect short name, no notification receivers; ordinary collision refusal and owned cleanup apply. This prevents an untracked platform side effect. Search specialist owns infra/deploy.py + tests/test_infra.py only; independent foundation review and focused/full checks precede fresh deployment. No old-state adoption or source-fingerprint rewrite.

Corrected release boundary:379 full tests pass on Python3.12.16(44.75s) and3.14.7(50.14s), one inherited warning each. Explicit disabled/tagged monitoring group precreation independently approved;23 focused smart-detection cases independently passed. First state/config archived privately; fresh target differs only by resource-name prefix, under the same group/region/approval and total allowance. Application source hash1ca2bd73056dbd5d3879d921fa8db7f9c7560bad9461c340494ae395485d0be0 is frozen. Starting fresh deployment; retain its recovery state. [3.12](../docs/evidence/FINAL_CLOUD_PYTHON312_TESTS.txt), [3.14](../docs/evidence/FINAL_CLOUD_PYTHON314_TESTS.txt).

Actual corrected-run cloud load finished:138ops/7.259s,78x200/18x201/42expected409, nounexpected5xx, bothmodes/cleanup/HTTPallocationinvariantsPASS. **Predeclaredp95<=1000msFAILED**:2880.838msoverall,975.967mssearch,2922.149mscreate,4529.898mscancel. Retainfailureasmeasuredlimitation; do notrerun/smallerloadtorelabelpass. All18fictionalbookingIDsretainedforpendingMIrowcrosscheck. [Result](../docs/evidence/azure/CLOUD_LOAD.json). Functionpackagebuildcontinuesindependently.

## Verified Azure milestones — corrected run

- [x] **P2.1 technical path:** own-ACR image/digest/ready revision, HTTPS/managed readiness, three Function registrations, actual timer/Queue invocation and exact booking-event/receipt join observed. **Verification:**76 live core checks PASS, asynchronous simulated receipt after52.421s, direct app-MI query22selected bookings/5slots/44outbox+receipt joins. **Evidence:** [index](../docs/evidence/AZURE_DEMO_VERIFICATION.md), [independent review](../docs/evidence/AZURE_FINAL_EVIDENCE_REVIEW.md). No email delivery claim.
- [x] **P2.2 bounded measurement:**20×3 workload measured138requests/18creates/42expected409, nounexpected5xx; all18load IDs cancelled and selected slots0 in managed Table. **Actual target:** p952880.838ms **FAILED** the1000ms target; retain this limitation. **Evidence:** [load](../docs/evidence/azure/CLOUD_LOAD.json), [managed join](../docs/evidence/AZURE_EVENT_PATH_CORRELATION.json).
- [x] **P2.3 deployed backup:** actual65second1440×960 video, both modes/sorting/stale conflict/reload/cancellation; own cleanupPASS. Sampled frames/metadata reviewed locally. **Evidence:** [recording](../docs/evidence/azure/DEPLOYED_JOURNEY.json), [QA](../docs/evidence/AZURE_RECORDING_QA.json).
- [x] **Final teardown:** Azure completed environment deletion; guarded cleanup then removed all26tracked entries. Resource/budget/scoped-role inventory0 and original group metadata preservation verified. Recovery state retained privately. [Result](../docs/evidence/AZURE_FINAL_CLEANUP.json).
- [ ] **Actual spend:** Cost Management429 persists; retain unavailable amount and obtain actual billing evidence when provider access permits. Estimates are not actual spend or spending caps.
- [ ] **Human course checks:** user-requested placeholders are present. Teammate fresh-clone deployment, real contributions, actual appointment and8minute rehearsal remain unverified. Original compoundP2items stay unchecked until their complete criteria hold.

Final handoff: corrected deployment and non-HTTP event path, selected managed data, deployed browser backup and both cleanups are verified. Last filtered billing request still429; actual amount and human course verification remain external. Current code379-test release is unchanged except operator diagnostic path redaction (node syntax passed). Do not repeat billable deployment or passing checks merely to fill placeholders. [Checkpoint](../docs/evidence/DEVELOPMENT_CHECKPOINT.md).
