# Room booking app review and build plan

Reviewed 30 November 2026. Application: `Final_Project/Final-Patricio/`.

Implementation direction updated 30 November 2026: the user has chosen to use `Final-Patricio/` only as inspiration. Build independently in `Final_Project/src/` and supporting folders, preferably using the same stack. This supersedes the reuse and submission-root recommendations below; the original findings still describe the reference app. Track active development in [the sprint checklist](../tasks/todo.md).

The reference app illustrates a possible stack, but the user has chosen an independent implementation. Its audit identifies pitfalls to avoid: missing server-side access control, non-atomic reservations, false storage success, and no qualifying event-driven Function. The current action plan is [the prioritized checklist](../tasks/todo.md); this document retains the source-based review.

Latest scope: planning and documentation only in this chat, with implementation handed to a separate chat. The main project uses fictional rooms and prioritizes availability/capacity sorting. School-site booking integration is last and optional; neither real inventory nor school SSO is a prerequisite. See [the development handoff](DEVELOPMENT_HANDOFF.md).

The app must support **two room types**, as clarified by the user: **library rooms allow seat reservations**, while **group rooms are reserved exclusively by one group**. The current app applies shared-seat booking to every room, so this requires a change to both booking rules and the interface.

## Current implementation

The web app (`Final-Patricio/app/main.py`, historical reference excluded) serves a single HTML interface and exposes registration, login, room metadata, bookings, cancellation, and admin credit/no-show endpoints. Its sample catalog contains ten rooms and thirteen one-hour slots. Bookings and users are read from Azure Tables when a storage connection is configured.

Booking creation currently checks seats, calls a billing Function over HTTP, debits credits, calls an email Function over HTTP, and finally writes the booking. The Function app (`Final-Patricio/functions/function_app.py`, historical reference excluded) contains three anonymous HTTP handlers for billing, email, and no-show penalties. None uses a queue, timer, or other background trigger.

The deployment script (`Final-Patricio/up.sh`, historical reference excluded) creates Storage, a Flex Consumption Function app, ACR, and a Container Apps environment/application. It builds the image in ACR and configures the container to pull it. This is useful automation already, although successful deployment and live Azure behavior still need verification.

## Compliance with the handout

The [course project README](https://github.com/fjsuarez/cloud-computing-labs/blob/main/project/README.md) governs this assessment; the [transcribed PDF handout (source summary)](COURSE_REQUIREMENTS.md#sources-and-precedence) is the companion reference. Status below distinguishes code from deployment evidence.

| Minimum requirement | Current status | Work needed |
| --- | --- | --- |
| At least three useful Azure services | Present in design and scripts | Demonstrate Container Apps, Functions, Storage, and ACR doing their intended work in Azure. |
| Own Dockerfile and image pulled from own ACR | Present in source | Build, record image identity, and verify the deployed revision pulls that image from the group's ACR. |
| At least one event-driven Azure Function beyond a person waiting on HTTP | **Missing** | Add a useful queue-triggered worker and provision its event source. |
| Persistent state in a managed store | Partly implemented | Keep Tables, fix false success without storage, and make reservation updates atomic. |
| Deployment reproducible from the repository | Partial | Retain CLI automation, add prerequisites/configuration, reliable reruns and recovery, and a fresh-clone deployment check by another member. Terraform or Bicep is optional under the handout. |
| No repository secrets | Not established | Complete ignore rules, remove predictable credential defaults, use scoped identities/secret references, and check tracked files and history before submission. A local `.env` exists and is ignored; its contents were not read. |
| One Students subscription, allowed region, within credit | Not established | Confirm host/subscription/region, create the budget and project tags, then capture spend and cleanup evidence. |

No Azure deployment, live email delivery, actual spend, or deployed SLA has been verified in this review. The reviewed folder has no local Git metadata, so committed history and any remote repository remain to be checked.

## Issues to fix

Priority 0 means fix before exposing or relying on the app. Priority 1 means required for the working course demonstration. Priority 2 means complete for the final submission or after the main path is sound.

| Priority | Finding and consequence | Source evidence |
| --- | --- | --- |
| 0 | **Login does not protect the API.** Login returns a role/name, but creates no session or token. Booking, cancellation, admin listing, credit changes, and penalties do not verify a caller. Booking ownership comes from the submitted email; using the configured admin email also bypasses credit checks. | main.py (`Final-Patricio/app/main.py`, historical reference excluded), lines 168–190, 237–239, 288–294, 349–408. |
| 0 | **Reservations can exceed capacity.** Capacity and same-user checks happen before a separate insert. Two requests can both pass. An isolated concurrency check accepted eight seats in a four-seat room. All rooms also currently allow unrelated groups to share their seats. | main.py (`Final-Patricio/app/main.py`, historical reference excluded), lines 247–264 and 319–341. |
| 0 | **Success can be returned without persistence.** Registration skips its write if storage is unconfigured. Booking can similarly return `CONFIRMED` without storing anything; this was reproduced using the admin-email path. Empty lists also conceal missing storage. | main.py (`Final-Patricio/app/main.py`, historical reference excluded), lines 151–165, 204–208, 247–248, 340–346. |
| 0 | **Charges and confirmation precede the booking write.** A failed final write can leave deducted credits and an email for a nonexistent reservation. Credit updates themselves use an unconditional read/change/write. | main.py (`Final-Patricio/app/main.py`, historical reference excluded), lines 110–122, 287–341. |
| 0 | **Private information and unsafe HTML reach clients.** Anyone can list booking names, emails, and purposes. The UI filters whose records to display only after fetching them all. Names and purposes are interpolated into `innerHTML`; a harmless probe confirmed unescaped markup reaches that HTML. | main.py (`Final-Patricio/app/main.py`, historical reference excluded), lines 193–234; index.html (`Final-Patricio/app/index.html`, historical reference excluded), lines 289–296, 446–486, 510–523. |
| 0 | **Known credential defaults and a public email sender.** The application and deploy script fall back to a fixed admin password. The anonymous email Function accepts a supplied recipient and sends through the configured SMTP account. | main.py (`Final-Patricio/app/main.py`, historical reference excluded), lines 17–18; up.sh (`Final-Patricio/up.sh`, historical reference excluded), lines 17–18 and 132–141; function_app.py (`Final-Patricio/functions/function_app.py`, historical reference excluded), lines 10, 43–90. |
| 1 | **No qualifying asynchronous event path.** All three Functions are HTTP handlers called by the web request. “Queued” can appear without any durable queue; SMTP errors and simulated sending both return HTTP 200. | main.py (`Final-Patricio/app/main.py`, historical reference excluded), lines 268–317; function_app.py (`Final-Patricio/functions/function_app.py`, historical reference excluded), lines 13, 43, 92–106, 111. |
| 1 | **Dates and slots are not validated.** Arbitrary strings, including invalid dates and unknown slots, are accepted. They are inserted directly into an OData filter. There is no rule for past times or campus time zones. | main.py (`Final-Patricio/app/main.py`, historical reference excluded), lines 63–71, 237–249. |
| 1 | **Cancellation and penalties are not reliable state transitions.** Cancellation deletes before refunding and labels every exception as “not found.” No-show penalties can be repeated. | main.py (`Final-Patricio/app/main.py`, historical reference excluded), lines 349–389. |
| 1 | **Deployment attempts can lose their cleanup record.** Each run generates new resource names, but writes recovery state only at the end. Failure can leave resources without a state file; another successful run overwrites the previous record. Teardown removes state immediately after requesting asynchronous deletion. | up.sh (`Final-Patricio/up.sh`, historical reference excluded), lines 20–28, 39–40, 161–167; down.sh (`Final-Patricio/down.sh`, historical reference excluded), lines 4–9. |
| 1 | **Subscription and cost controls are incomplete.** Deployment only checks that some Azure account is signed in, uses a default region, and creates no project budget or tags. The README's “any Azure region” guidance does not account for policy or service availability. | up.sh (`Final-Patricio/up.sh`, historical reference excluded), lines 11, 37–49; README.md (`Final-Patricio/README.md`, historical reference excluded), lines 8–15. |
| 2 | **Credentials and repository protections need tightening.** Scripts use a storage account connection string and ACR admin credentials. Ignore rules omit `local.settings.json`, infrastructure state, and key files. | up.sh (`Final-Patricio/up.sh`, historical reference excluded), lines 51–54, 97–112, 127–141; .gitignore (`Final-Patricio/.gitignore`, historical reference excluded), lines 1–5. |
| 2 | **Scaling claims and report are incomplete.** Reads scan all bookings, every booking uses one partition, and synchronous storage calls run inside asynchronous handlers. Setting a maximum of ten replicas does not establish application capacity. The fifteen-line README lacks the required report, and “Global Static Public IP” is unsupported. | main.py (`Final-Patricio/app/main.py`, historical reference excluded), lines 204–209, 247–249, 320; up.sh (`Final-Patricio/up.sh`, historical reference excluded), lines 133–134; README.md (`Final-Patricio/README.md`, historical reference excluded), lines 1–15. |

## Product scope

The minimum useful product lets a student sign in, choose a date and campus, see room availability, reserve seats in a library room or reserve a whole group room, view their own reservations, and cancel a reservation. A durable background task records a booking confirmation and, when SMTP is configured, sends it.

| Room mode | Reservation rule | Interface behavior |
| --- | --- | --- |
| `shared_seats` for library rooms | Multiple reservations may coexist while their combined seats stay within capacity. | Show total and remaining seats, and request a seat count. |
| `exclusive_room` for group rooms | At most one active reservation for that room and slot, regardless of group size. | Show available or booked. An optional attendee count must not turn the room into shared seating. |

Add a required `booking_mode` to each room. Validate this mode from the server's catalog; clients cannot choose a different mode to bypass it. Use clearly fictional names, inventory, and capacities for the main project; real school inventory is not required.

Recommended scope reduction: remove study credits, discounts, telepresence charges, and financial penalties from the first version. They are inherited features without a confirmed requirement and create accounting consistency work. Keep equipment as descriptive room information. If credits are required later, plan their ledger and booking transactions separately before retaining charging/refunds.

Use demonstration accounts and a fictional catalog. Document provisional opening hours, booking horizon, cancellation cutoff, and any per-user overlap policy. School SSO belongs to a future optional integration. The independent backend currently uses hourly slots and `Europe/Madrid`; the checklist and handoff describe its exact behavior.

## Proposed architecture

Keep the current Azure services and add Azure Queue Storage for durable background work. Table Storage remains suitable for this small scope if we redesign its keys and writes to enforce the booking rules.

```mermaid
flowchart LR
    U[Student browser] -->|HTTPS and verified session| W[FastAPI on Container Apps]
    R[Own ACR image] -->|Image pull| W
    W -->|Atomic reservation and event intent| T[Azure Tables]
    T -->|Pending event records| D[Timer triggered outbox dispatcher]
    D --> Q[Azure Storage Queue]
    Q --> F[Queue triggered confirmation Function]
    F -->|Notification status| T
    F --> M[SMTP provider when configured]
    Q -->|Repeated processing failure| P[Poison queue and investigation]
```

An **outbox** is a record of background work saved in the same transaction as the reservation. It prevents a crash between saving the booking and publishing its event from silently losing the confirmation task. A small timer-triggered Function dispatches pending records to the queue; the queue-triggered Function performs the useful confirmation work.

| Component | Azure choice | Behavior | Proposed AWS equivalent |
| --- | --- | --- | --- |
| Web interface and booking API | Container Apps | Request-serving container; scaling settings documented | ECS on Fargate, with suitable ingress and scaling |
| Container image registry | Azure Container Registry | Used during builds, deployments, and image pulls | ECR |
| Users, reservations, slot state, event intent | Azure Table Storage | Managed persistent state | DynamoDB, with a separately designed key/transaction model |
| Confirmation dispatch and processing | Azure Functions | Timer and queue events | Lambda, with a schedule and queue event source |
| Background message transport | Azure Queue Storage | Durable asynchronous events | SQS |

These are architectural counterparts, not identical services or an AWS deployment plan. AWS documents the underlying [container execution](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/AWS_Fargate.html), [image registry](https://docs.aws.amazon.com/AmazonECR/latest/userguide/what-is-ecr.html), [managed NoSQL store](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Introduction.html), and [queue](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/welcome.html) capabilities.

### Reservation integrity

For the initial fixed-slot design, use one partition per campus-local date in the booking table. Store slot state, the booking, its request identifier, and its outbox event in that same table and partition. If the same-user overlap rule remains, include a user-and-slot guard there too. This trades some scale for a simple transaction boundary; a busy day's partition is a bottleneck to measure and discuss.

- For a **library slot**, conditionally update its reserved-seat total using the entity version, only if enough seats remain. Commit that update with the new booking and outbox record.
- For a **group-room slot**, create or conditionally claim a unique room-and-slot record in the same transaction. A second group receives a conflict even when the first group uses fewer seats than room capacity.
- Scope each create request's idempotency key to the signed-in user and campus-local date, matching the transaction partition. Repeating a successful request in that scope returns the existing reservation instead of allocating capacity twice; a changed payload with the same scoped key is rejected. The same key on another date is a different scope, not a global duplicate check.
- Store the room mode and capacity allocation on the booking. Cancellation changes its status and releases that stored allocation atomically, rather than recomputing it from a possibly changed catalog. Repeating cancellation must not release seats twice. Keep the booking record for history instead of deleting it; changing room mode/capacity for active slots needs an explicit migration rule.
- Validate dates, slot identifiers, opening hours, booking horizon, capacity, and bounded text before querying storage. Use parameterized filters. Use full identifiers rather than six hexadecimal characters.

Azure Tables supports version checks on individual entities; multi-entity atomic transactions require the same table and partition. An in-process lock would not protect multiple container replicas. These constraints drive this proposed layout. See Microsoft's [Table design guidance](https://learn.microsoft.com/en-us/azure/storage/tables/table-storage-design) and [entity group transaction requirements](https://learn.microsoft.com/en-us/rest/api/storageservices/performing-entity-group-transactions). A future design with cross-date bookings or accounting across tables needs another transaction strategy.

### Confirmation processing

Commit the reservation first, with notification status `PENDING`. The dispatcher publishes a small event containing booking/event identifiers and records dispatch progress. The worker reads the current stored booking, records a confirmation result, and updates notification status. Do not expose an anonymous HTTP email route.

Use event identifiers and conditional processing to make repeated events safe. Let transient errors fail the Function invocation so retries happen; inspect the poison queue after repeated failures and document replay. Microsoft's [queue-trigger documentation](https://learn.microsoft.com/en-us/azure/azure-functions/functions-bindings-storage-queue-trigger) describes retries and the poison queue; record the configuration actually selected rather than assuming defaults.

Notification failure must not undo a valid booking. Distinguish `PENDING`, provider-accepted sending, simulated processing, and `FAILED`; SMTP acceptance does not prove delivery to an inbox. Suppress stale confirmations for cancelled bookings. SMTP sending has a possible duplicate window if sending succeeds just before a worker crashes, so document that limitation rather than claiming exactly-once email delivery.

### Access control and privacy

Use server-verified sessions with expiry and logout. For cookie sessions, use HttpOnly/Secure/SameSite settings and protect state-changing requests against CSRF. Derive user identity and role on the server, not from submitted email or browser state. Permit reservation cancellation only for its owner or an authorized admin, and protect any retained admin endpoints. Require explicit secrets with no fixed password fallback.

Return only aggregate availability to other users. Serve each student's personal records through an authenticated endpoint. Render user content as text rather than HTML, and bound accepted field lengths. Label demonstration accounts clearly if school identity verification is not integrated.

Use managed identities and scoped data access where supported, with secret references for remaining application/SMTP secrets. Microsoft documents [Container Apps image pulls using managed identity](https://learn.microsoft.com/en-us/azure/container-apps/managed-identity-image-pull), which allows replacing ACR administrative credentials.

## Ordered implementation plan

The estimates below are initial **person-hours**, not measured delivery commitments. They assume reuse of the existing stack and an available Azure subscription. Total: approximately **22–30 person-hours**, including documentation and demonstration preparation. This exceeds the handout's approximate 20-hour scope guide, so defer optional features and reassess after the first phase.

| Order | Work package | Estimate | Completion gate |
| --- | --- | --- | --- |
| 1 | Define fictional room catalog/modes, provisional time policies, and minimum scope. Draw the architecture and identify later Azure subscription/region requirements. | 1–2 h | Every project room is explicitly fictional with capacity and booking mode; assumptions are written down. |
| 2 | Add verified sessions, ownership/role checks, safe rendering, private booking responses, and honest storage/configuration errors. Remove known credential fallbacks and public email access. | 4–5 h | Anonymous mutations fail; students cannot access others' records or admin functions; storage failure never produces success. |
| 3 | Implement the atomic hybrid booking model, validation, request idempotency, and cancellation state changes. Remove credits/penalties if following the reduced scope. | 5–6 h | Library seats never exceed capacity; group rooms never have two active reservations for one slot; retries and cancellations preserve capacity. |
| 4 | Save outbox intent with bookings, add dispatcher and queue worker, provision the queue, and track honest notification/retry/failure states. | 3–4 h | Worker outage leaves recoverable pending work; duplicate events are safe; poison handling is demonstrated. |
| 5 | Harden deployment and cleanup, add identity/secret configuration, verify the container build and health, and normalize the submission layout. | 4–5 h | Another member can deploy and tear down the named environment using the documented commands. Failed deployment remains recoverable. |
| 6 | Complete the report, cost/SLA/scale analysis and evidence, rehearse the deployed demo, and record its backup. | 5–8 h | Eleven report sections complete; Azure main path recorded; 8-minute presentation rehearsed with every member ready for questions. |

After phase 1, access-control work, booking transactions, and deployment/report preparation can proceed in parallel with agreed API/data contracts. Phase 4 depends on the booking/event schema. Full Azure verification depends on their integration. Treat these as work streams to assign to actual teammates; do not invent contribution credits.

### Deployment and repository changes

Use `Final_Project/` as the new implementation/submission root, with independent code in `src/web/` and later `src/functions/`, deployment in `infra/`, and supporting material in `docs/`. Preserve `Final-Patricio/` as inspiration rather than moving or extending it. Keep the report and AI acknowledgement at the new project root.

The deployment work should:

1. Resolve paths from the script location, document supported tools, and validate configuration before provisioning.
2. Select and record the intended subscription, permitted service region, resource group, project tags, and budget. A budget alert is not a hard cap.
3. Reuse a named environment or deliberately create a separately recorded one. Save recovery information when the resource group is created, not only after success.
4. Provision tables, queues, identities, roles, and secret settings from code. Restrict app and worker access to their needed operations, and record role scopes.
5. Build the Docker image, identify its version/digest, pull from the group's ACR, and check application readiness. Use the HTTPS FQDN as the demo URL. Revisit the existing minimum/maximum replicas with cost and load evidence.
6. Verify cleanup completion before removing recovery state. Keep a deletion-pending record if cleanup is asynchronous. Recover a failed deployment without deleting unrelated resources.
7. Ignore `.env`, `local.settings.json`, state files, key files, generated packages, and local caches. Check tracked files and history without printing secrets; rotate credentials if exposure is found.

Once the main path works, run the container as a non-root user, package frontend styles without a runtime CDN dependency, and pin the remaining unpinned dependencies. These improvements follow reservation correctness and the mandatory Azure behavior.

## Acceptance checks

These checks become the implementation's release criteria; the current prototype does not pass them all.

| Area | Required result |
| --- | --- |
| Identity | Unauthenticated changes return 401; unauthorized ownership/admin actions return 403 or a deliberate privacy-preserving response. A forged email cannot act as another user. Logout/expiry invalidate access as designed. |
| Library seats | On a four-seat slot, simultaneous requests for three and two seats cannot both succeed. Availability reports the committed remaining seats. Repeat across separate app processes/replicas. |
| Group rooms | Two groups requesting the same room and slot cannot both succeed, even if both groups are smaller than room capacity. |
| Retry and cancel | A repeated create request allocates once; a changed payload with the same user/date/key is rejected. A repeated cancellation releases once. Concurrent cancellation and creation preserve capacity, using the booking's stored allocation even if catalog metadata changes. Cancelled records remain in history. |
| Validation | Invalid/past dates, unknown slots/modes, out-of-policy times, bad seat counts, oversized text, and forged room mode are rejected. Local-date handling works around midnight and clock changes. |
| Persistence | Reservations survive process/container restarts. Missing configuration or unavailable storage produces a clear failure, with no fake confirmation. |
| Background work | Reservation commits with the worker offline; its persisted event is processed after recovery. Repeated events do not duplicate booking effects; permanent failure reaches the documented poison/recovery path. Real and simulated sending are distinguishable. |
| Privacy and display | Availability exposes no names/emails/purposes; personal records require ownership. Stored markup is displayed as text. Connection failures and conflicts produce useful feedback; pending submits cannot silently duplicate a booking. |
| Reproducibility | From a fresh clone, another teammate builds/deploys, verifies own-ACR pull and the full Azure path, then removes the environment. An interrupted deployment can also be located and cleaned up. |

## Report and demonstration work

The required report is the submission `README.md`. Complete all eleven sections: **problem, architecture, Azure/AWS mapping, deployment and teardown, cost, reliability, security, scale, limitations, team, and AI acknowledgement**. The current README is only a starting overview and has an unclosed code fence.

- **Cost:** choose region, tiers, traffic, retention, and replica assumptions; source and date the estimate, including registry, compute, Functions, Storage, logs, and any email costs. Compare with real Cost Management spend. No euro figure is justified yet.
- **Reliability:** calculate the main synchronous path's composite SLA from the selected services/tiers and explicit assumptions. Report notification completion separately now that it is asynchronous. Explain the current LRS choice, any change, backups/recovery, retries, and failure handling.
- **Scale:** measure a defined workload with concurrent mixed-mode reservations and report latency, failures, and capacity correctness. Identify the first bottleneck with a number and test conditions. The proposed day partition and current full-table reads are candidates to examine; ten configured replicas is not a capacity measurement.
- **Evidence:** save the deployed URL/revision and image reference, architecture diagram, mixed-mode booking and conflict results, queue/worker trace, failure recovery, deployment/cleanup results, and redacted cost evidence. Preserve source citations and actual teammate contributions.
- **Demo:** show a library seat reservation, exclusive group-room reservation, conflict rejection, durable background processing, and cancellation. Explain the problem, architecture, monthly cost, one decision to defend and one to change. Rehearse **8 minutes plus 3 minutes of questions** and prepare a short backup recording of the deployed system.

The handout gives campus-specific demo dates of **30 November for Segovia** and **2 December for Madrid**, with repository/report deadlines of **14 December** and **16 December**, respectively, at **23:59 CET**. Confirm the group's campus before scheduling. If the presentation is immediate, prioritize a truthful working main path and clearly disclose remaining gaps; the repository can continue improving until its deadline.

## Checks completed for this review

Source inspection covered the web app, frontend, Function app, dependency files, Dockerfile, deployment/teardown scripts, ignore rules, and README. Python parsing, shell syntax checks, frontend JavaScript syntax checking, and Function host JSON parsing passed.

Isolated handler checks with in-memory substitutes reproduced registration success without storage; a confirmed booking without storage using an invalid date/slot; direct admin credit mutation without an authentication context; and eight reserved seats against capacity four under concurrency. A frontend rendering probe confirmed unescaped student markup reaches `innerHTML`; no injected browser script was executed.

These checks establish specific prototype defects, not a running Azure integration result. No application source was changed, dependencies installed, deployment/cleanup run, credentials read, real email sent, or cloud resources accessed. Current Microsoft documentation was consulted for transaction boundaries, queue processing, and managed image-pull identity; it does not verify this deployment.
