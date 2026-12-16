# Actual deployed application acceptance

The [cloud acceptance script](../scripts/cloud_acceptance.py) is prepared for the explicitly approved fictional demo deployment. It has **not been run against a live endpoint by its author**. Syntax/help and offline guard checks are preparation, not passing cloud evidence. The lead runs it only after the saved own public web revision exists and the deployment/budget gates pass.

## Run from the submission root

Use the pinned Python 3.12 development environment. The script uses installed `httpx` and standard-library multiprocessing; it neither runs Azure CLI nor reads an Azure credential cache. It reads the private deployment target/recovery JSON only to validate scope and never prints their private values.

```bash
.venv312/bin/python scripts/cloud_acceptance.py \
  --config infra/target.local.json \
  --state .deployment_state.json \
  --output docs/evidence/AZURE_APP_ACCEPTANCE.json \
  --wait-worker --worker-timeout 180
```

Omit `--wait-worker` for core API acceptance only. That output explicitly says background verification was not requested; it is not an event-driven/cloud completion pass. A separate evidence filename can retain an earlier core run when diagnosing a subsequent worker run. Each run creates two fresh fictional accounts (two registration and two login calls, four account requests), so avoid rapid reruns against the shared per-client account limiter. An actual unexpected 429/5xx fails the corresponding check; do not weaken the result to get a pass.

The script permits only a root-contained JSON evidence path. It requires real, matching, authorized schema-2 target/recovery state, the source fingerprint, verified budget-currency match, exact own web manifest entry, a saved public-web completed step, and an HTTPS hostname beginning with the configured own app name under `azurecontainerapps.io`. It refuses credentials/ports/path/query in that origin and a saved run older than the approved 24-hour exposure window. It never accepts a command-line replacement URL. A partially completed infrastructure run can be tested only if the public web/managed data/image/budget steps are recorded complete; the saved `DEPLOYING` status remains visible and is not promoted to an infrastructure pass.

Before account/reservation actions it checks actual HTTPS liveness/readiness, Azure storage mode, production security headers, local HTML/CSS/JS assets, `sample_data=true`, the **exact four fictional room IDs/capacities/modes**, Madrid metadata, and an unstarted date within the server-provided horizon. It selects tomorrow and **10:00, 11:00, 12:00**; each selected small library/group slot must be initially empty. It refuses occupied/unknown inventory rather than cancelling someone else's reservation or probing school resources. The separate recording script uses 15:00 to avoid these slots.

## Observable checks

Core checks use the real deployed HTTPS API:

- Anonymous owner-list/create rejection; foreign-Origin login and booking rejection; missing/other-session CSRF rejection; forged owner input rejection; production `__Host-` Secure/HttpOnly/SameSite/Path cookie attributes and security headers.
- Numeric ascending/descending capacity, stable room-ID ties, availability-first ordering, independent room-mode/available-only filters, invalid sort rejection, and no private fields/test email/purpose in public search.
- Two fresh fictional accounts share the four-seat library as three plus one, then receive a conflict for another seat. A two-person group claims the entire four-seat group room; the other user's request conflicts.
- Same-key replay returns the same booking; each owner sees exactly its own records; the other owner cannot cancel; repeated cancellation releases capacity once; replay after cancellation returns the cancelled original without reallocating.
- Independent spawned **client processes** race both room modes: competing creates, repeated same-key retries, then two cancellations mixed with two replacement/retry submissions per mode. Expected conflicts are retained as 409 observations. A final same-key reconciliation settles any expected create-before-cancel conflict, followed by own-history/availability invariant checks. This does not force requests onto distinct ACA server replicas, so cross-replica placement is not claimed.

The invariant evidence compares the fresh accounts' stored API history/allocation with public availability, including restored capacity. Readiness reports Azure mode, but this is not a direct Table entity audit. The lead should separately retain the managed datastore/service/revision/image evidence required by the course.

## Background observation is separate

After core/race reservations are cancelled, the script creates one active reservation with purpose **Cloud worker verification** at 12:00. With `--wait-worker`, it polls the owning user's booking for up to 180 seconds, expecting `notification_status=SIMULATED` before cleanup. `FAILED`, `SUPPRESSED`, HTTP failure and timeout are explicit failed/background results; **the earlier core result remains in the JSON**. It does not call a worker method locally, invoke a synchronous simulation endpoint, forge a receipt or claim email was sent.

The current booking API exposes notification status but **does not expose event or receipt IDs**. Therefore the script records the actual fictional booking ID/date plus a lookup reference, leaves `event_receipt_id=null`, and states the proof limit. The lead must correlate that booking with the actual timer/Queue Function invocation and managed Table outbox/receipt using separately authorized operator evidence. A `SIMULATED` status means a durable simulation result, **no email**; it alone is not an observed provider delivery or an event-ID trace.

## Cleanup and failure handling

A `finally` block lists only these two fresh accounts' own records, cancels their remaining active bookings idempotently, verifies no active own record remains, and logs both sessions out. This also discovers an ambiguous committed create whose response was lost. Cancellation retries during cleanup retain every HTTP error in metrics, and any observed 5xx keeps the overall run failed even if a later cleanup succeeds. IDs in public output are fictional test bookings; passwords, emails, owner IDs, cookies and CSRF tokens stay only in parent/child process memory.

The script never deletes account records, other users' bookings, Azure resources or the resource group. The app has no account-deletion endpoint; fictional accounts/cancelled history remain until approved project-resource teardown. If a broken anonymous boundary unexpectedly creates a booking, the script only attempts cancellation of an ID returned directly by that probe and explicitly requires target cleanup review. Unknown errors are redacted to fixed check/type names rather than raw response bodies or exception text.

Cleanup is best effort under process/network failure; SIGKILL, machine loss, expired sessions or storage failure can prevent it. The JSON reports failed/unknown cleanup and remaining known own IDs honestly. Preserve that result and perform the approved owned-resource recovery/teardown; do not delete unrelated bookings or broaden scope to hide failures.

## Output and acceptance limits

The default `docs/evidence/AZURE_APP_ACCEPTANCE.json` result is created only when the lead actually runs the harness. Until then that future artifact is not evidence. Output includes target/source/run references without subscription/recipient, core checks/ordered fixture IDs, request status counts/timings, separate-process outcomes, HTTP-observed allocation checks, separate worker status/lookup limit, and cleanup result. Exit code is zero only if the requested scope, cleanup and no-unexpected-5xx gates pass. A failed optional worker check produces a nonzero overall result while preserving the core result.

Functional acceptance timings include authentication, cold starts and polling; do not quote their combined p95 as a warm throughput benchmark. This harness does not prove actual spend, provider SLA, own ACR image digest/pull, host identity permissions, cross-replica placement, direct Table invariants, queue poison recovery, fresh-clone human deployment, presentation timing or teardown. Those remain separate [course acceptance](COURSE_ACCEPTANCE.md) evidence.

Preparation checks performed by the author: `python -m py_compile scripts/cloud_acceptance.py` and `python scripts/cloud_acceptance.py --help` passed in the project Python 3.12 environment. No actual HTTPS app, Azure account, Docker engine, user target values or live booking/worker was contacted by the author. Record any additional offline review separately; do not label this document a live pass.

Independent preparation review: the nonauthor cloud-contract specialist read the script without executing it and found no material target/cleanup/privacy/evidence issue. Six additional pure guard checks passed with fabricated in-memory target/state and a patched HTTP Client that would raise on construction: valid fixture accepted; wrong fingerprint, wrong budget currency, foreign hostname, cleaned-up state and expired 24-hour window rejected. Zero HTTP clients were created and no real private inputs were read. These are offline helper checks, not live test results.
