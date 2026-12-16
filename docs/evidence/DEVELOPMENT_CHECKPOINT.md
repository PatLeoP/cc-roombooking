# Development checkpoint — 30 November 2026

P0.1–P1.4 and the unblocked Azure technical path are verified. **The complete P2 course checklist remains open** for actual billing and human reproduction/rehearsal/submission evidence. Team, contribution and appointment details use the user's requested placeholders. No project Azure services are left running.

## Current outcome

The corrected Spain Central demo passed 76 live API checks, real timer/Queue processing and a managed-data audit through the app's existing identity. Its 65-second deployed backup is saved. All 26 tracked entries were removed; resource/budget/scoped-role inventory is zero and the original group is preserved. Provider registrations remain enabled. No standing monthly hosting was authorized.

The first run's namespace failure and cleanup are retained separately. No source fingerprint was rewritten to bypass recovery. Current application source SHA256 is `1ca2bd73056dbd5d3879d921fa8db7f9c7560bad9461c340494ae395485d0be0`.

| Gate | Actual result | Evidence |
| --- | --- | --- |
| Baseline before edits | 138 passed; all original source hashes/pins matched | [Baseline](P0_1_BASELINE_2026-11-30.md) |
| Corrected release | 379 passed on Python3.12.16 in44.75s and3.14.7 in50.14s; one upstream warning each | [3.12](FINAL_CLOUD_PYTHON312_TESTS.txt), [3.14](FINAL_CLOUD_PYTHON314_TESTS.txt) |
| Clean handoff extraction |403 passed on Python3.12.16 in42.78s, including24 packaging checks; extracted imports and unchanged application identity verified; locked dependencies reused | [Scope and input hashes](SUBMISSION_EXTRACTED_CHECK.json), [raw](SUBMISSION_EXTRACTED_PYTHON312_TESTS.txt), [bundle guide](../SUBMISSION_BUNDLE.md) |
| Web/container | Own Dockerfile, Linux/amd64 own-ACR image/digest, ready revision, HTTPS and Azure readiness | [Infrastructure](AZURE_INFRASTRUCTURE_VERIFICATION.json) |
| Live main path | 76 checks PASS,100 HTTPS requests, zero unexpected5xx; security, two modes, conflicts, process races, cancellation, own cleanup | [API](AZURE_APP_ACCEPTANCE.json) |
| Event-driven path | Active booking SIMULATED after52.421s; exact event matches durable outbox/receipt and successful Queue invocation; timer dispatch observed | [Join](AZURE_EVENT_PATH_CORRELATION.json), [logs](AZURE_FUNCTION_LOG_COMPLETE.json) |
| Managed rows | App MI read22selected bookings/5slots/44outbox events/44receipts;18load IDs cancelled and selected slots zero | [Projection](AZURE_MANAGED_DATA.json) |
| Cloud workload |138operations/7.259s;18creates/42expected409; no unexpected5xx; p952880.838ms **failed** the1000ms target | [Load](azure/CLOUD_LOAD.json) |
| Browser backup |65seconds,1440×960; both modes/sorting/stale conflict/reload; own cleanup; sampled frame QA | [Video](azure/deployed-journey-20261130113011314-495913.webm), [journey](azure/DEPLOYED_JOURNEY.json), [QA](AZURE_RECORDING_QA.json) |
| Cleanup | First25entries+attributed default monitoring side effect removed; corrected26entries removed; original group preserved | [First](AZURE_FIRST_RUN_CLEANUP.json), [final](AZURE_FINAL_CLEANUP.json) |
| Source/privacy/docs | App source unchanged; documented recording error-path redaction and separate added handoff tool/tests; local links/privacy checked | [Release](CLOUD_RELEASE_SOURCE_SHA256.json), [publication](PUBLICATION_SOURCE_SHA256.json), [links](FINAL_LINK_CHECK.json) |
| Independent review | Event/receipt/log joins, load invariant evidence, video hash, publication limits reviewed | [Review](AZURE_FINAL_EVIDENCE_REVIEW.md) |

The managed allowlist covers18load,3core-fixture and1worker booking, not the three recording bookings. Recording persistence is its actual browser reload/API observation. The audit is sequential, not a full atomic database snapshot. Timer counts are not a single distributed trace for each enqueue. SIMULATED means a durable project receipt, not email delivery. Poison/recovery behavior was tested locally; no live poison/fault-injection or disaster restore is claimed.

## Important retained failures and limits

The first Function deployment indexed no functions because `worker.py` collided with Azure's runtime. The byte-identical business module was renamed `booking_worker.py`; an isolated host-path collision regression, Linux artifact validation and actual cloud revalidation passed. [Correction](AZURE_FUNCTION_NAMESPACE_FIX.md).

Azure automatically created an untracked monitoring group in the first run. Its attribution/removal was separately journaled; the corrected automation precreates that default group disabled/tagged without receivers and verifies it after Insights and provisioning. Final inventory has no unknown residual. [Attribution](AZURE_GENERATED_MONITORING_ATTRIBUTION.json), [pre-cleanup inventory](AZURE_PRE_CLEANUP_INVENTORY.json).

The initial recording failed on a missing encoder; that failure is retained. The successful attempt used the pinned project-cache encoder and native browser capture. Console URL/quoting/streaming preparation failures were resolved without an operator data role, new endpoint or persisted app code. Raw consoles remain private; the MI guide describes the tested version-specific transport.

The cloud latency target failed and remains a performance limitation. Cold starts, sustained capacity, authentication throughput and cross-replica request placement were not measured. Current official SLA terms exclude credit-funded purchases;99.85005% is illustrative course arithmetic, not this app's contractual SLA. [Analysis](../COST_RELIABILITY_SCALE.md), [SLA qualification](AZURE_SLA_QUALIFICATION.md).

## Run the current app locally

From `Final_Project/`:

```bash
uv venv --python 3.12 .venv312
uv pip sync --python .venv312/bin/python requirements-dev.lock
uv pip install --python .venv312/bin/python --no-deps -e .
.venv312/bin/python -m uvicorn booking_app.main:create_app --factory --host 127.0.0.1 --port 8000 --no-proxy-headers
```

Open `http://127.0.0.1:8000/`. Local development uses `.data/bookings.sqlite3`. The Azure verification endpoint is historical and removed. Do not reuse cleaned recovery state to recreate resources; retain it as evidence and use a fresh name prefix/state for any later approved run. Follow [the deployment guide](../../infra/README.md).

Private excluded `infra/target.local.json`, current `.deployment_state.json` and archived `.cache/` states retain target and recovery details; never publish them. This workspace has no Git commit/history to identify. Public data and diagrams are under `docs/`; `Final-Patricio/` remains unmodified inspiration and the school connector remains inactive.

The local teammate candidate is `dist/room-booking-submission.zip`, with an external `.check.json` and internal per-file source/export manifest. Explicit selection excludes private inputs/state/caches/keys/reference code; export-only document normalization makes links portable. Application/infra/test/operator/lock bytes are unchanged by export. The first extracted pytest attempt exposed a missing `.cache` setup step; the failed record is retained and README fixed before the403-pass rerun. This candidate is not a Git repository, human fresh-clone result or submission. Rebuild only after meaningful included changes; the final external report identifies its current ZIP, while extracted-test evidence records the tested code/config hashes.

## Remaining external work and exact next action

- **Actual spend:** existing-scope and final subscription-scope queries filtered to the exact project group returned429. No usable amount was retrieved; empty preflight rows did not prove zero. Preserve [the final response](AZURE_FINAL_COST_QUERY.json) and retrieve a redacted actual-cost export when the offer/provider exposes it. Do not add permissions, remove the group filter, retry indefinitely or fabricate zero. Compare both attempts together with the short-lifecycle estimate.
- **Human course evidence:** fill the requested placeholders when actual details exist; have a teammate deploy from a fresh clone, rehearse eight minutes plus questions, confirm the appointment and submit the repository with appropriate instructor access. No human contributions, rehearsal, fresh-clone result or submission is invented.
- **Future improvements:** diagnose write contention/latency, history retention, backups/restore, account lifecycle and edge abuse controls. They are not silently implemented or claimed.

No unblocked implementation or billable verification is required merely to fill placeholders. The next action is external billing/human evidence or a new user-requested change. The overall tracked P0–P2 goal is not marked complete while those required checks remain outstanding.
