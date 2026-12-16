# Verified Azure demo — 30 November 2026

The corrected run deployed and verified the fictional-room app in Spain Central, then completed the approved teardown. **All 26 tracked entries are removed**, with zero resources, budgets or scoped roles remaining and the original empty group preserved. [Final cleanup](AZURE_FINAL_CLEANUP.json). This record does not make a standing-hosting, zero-spend or human-rehearsal claim.

| Check | Actual observation | Evidence |
| --- | --- | --- |
| Release verification |379 passed on Python3.12.16/3.14.7; one inherited upstream warning each | [3.12](FINAL_CLOUD_PYTHON312_TESTS.txt), [3.14](FINAL_CLOUD_PYTHON314_TESTS.txt) |
| Own container/registry | Ready revision `roomdemo6ac741-web--0000001` references the run's own ACR image; digest `sha256:672abd546b7968909ed81c3968ed6ea35cce243be1cee818df0c054b53ab5f91` | [Infrastructure](AZURE_INFRASTRUCTURE_VERIFICATION.json) |
| HTTPS/managed readiness |200live/ready, storage=azure, own assigned identity present | [Infrastructure](AZURE_INFRASTRUCTURE_VERIFICATION.json) |
| Main API/security/concurrency |76 checks PASS, 100 HTTPS requests, zero unexpected 5xx; own cleanup PASS | [API](AZURE_APP_ACCEPTANCE.json) |
| Event-driven behavior | Timer dispatch and Queue-triggered processing observed; active booking reachedSIMULATED after 52.421s | [Exact event join](AZURE_EVENT_PATH_CORRELATION.json), [Function logs](AZURE_FUNCTION_LOG_COMPLETE.json) |
| Managed data | Existing app MI queried 22 selected bookings, 5 slots, 44 outbox events and 44 matching receipts; no operator data role | [Projection](AZURE_MANAGED_DATA.json) |
| Bounded cloud load |20 logical clients × 3 iterations; 138 operations; 18 creates / 42 expected 409; no unexpected5xx; p95 **2880.838 ms**, so the 1-second target **FAILED** | [Load](azure/CLOUD_LOAD.json) |
| Load integrity/cleanup | All 18 load IDs are CANCELLED in managed Table; five selected slots have allocation 0 | [Joined checks](AZURE_EVENT_PATH_CORRELATION.json) |
| Deployed backup video |65 seconds, 1440×960; both modes, sorting, real stale conflict, cancellation/reload; own cleanup PASS | [Video](azure/deployed-journey-20261130113011314-495913.webm), [journey](azure/DEPLOYED_JOURNEY.json), [sampled QA](AZURE_RECORDING_QA.json) |
| Monitoring ownership | All 12 top-level inventory objects are manifest-owned; default action group disabled, tags matched, no receivers | [Pre-cleanup inventory](AZURE_PRE_CLEANUP_INVENTORY.json) |
| First attempt recovery/cleanup | Import collision identified/fixed; all 25 manifest objects plus attributed platform-generated group removed; original group preserved | [Correction](AZURE_FUNCTION_NAMESPACE_FIX.md), [first cleanup](AZURE_FIRST_RUN_CLEANUP.json) |
| Actual spend | CostManagement queries returned 429; no actual amount retrieved | [Initial query](AZURE_FIRST_RUN_COST_QUERY.json), [later query](AZURE_POST_CLEANUP_COST_QUERY.json), [final filtered request](AZURE_FINAL_COST_QUERY.json) |

The historical verified endpoint was `https://roomdemo6ac741-web.purplesky-9e467949.spaincentral.azurecontainerapps.io`. It has been retired under the approved lifecycle; do not use it as a promised future presentation URL. Run fresh deployment/verification for any later live assessment, within its applicable approved financial boundary.

The exact worker booking `0cad1d36e11045cdb70a6643ffc4312f` maps to event `277165ff5e3943e88a8b3e4b259eca26` and successful queue invocation `419f81ed-dc46-4903-954e-56aefdb47854`. Its Table outbox/receipt match SIMULATED. Timer counts establish dispatch in the window; no single event-specific distributed trace across the timer and queue is invented. **SIMULATED is a durable project receipt, not email delivery.**

The 22 directly audited records comprise 18 load, 3 other core-fixture and 1 worker booking. They do not include the three recording bookings; the recording's persistence observation is its actual browser reload/API history. The four Table prefix reads are sequential. The video QA sampled 15/35/55 seconds and read metadata; it is not a full playback, audio review or eight-minute human rehearsal.

The performance target miss is retained. Hot-slot/date-partition ETag contention is a design candidate, not an isolated measured cause. Cold-start/soak, authentication throughput, disaster recovery and provider-delivery guarantees were not measured. Human members/contributions/appointment use the requested placeholders; teammate fresh-clone deployment and rehearsal remain unverified. [Independent evidence review](AZURE_FINAL_EVIDENCE_REVIEW.md).
