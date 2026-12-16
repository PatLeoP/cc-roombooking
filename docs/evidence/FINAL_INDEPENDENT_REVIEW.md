# Final independent agent review

Date: 30 November 2026. Reviewer: Codex `cloud_contracts` specialist. This is an independent agent review, not a human teammate rehearsal or Azure deployment. Scope: lead verification scripts, browser acceptance assertions, recent API/configuration fixes, and targeted Python 3.14 checks. No app, test or deployment source was edited by this review.

## Actual verification

From `Final_Project/`, after `.cache/install314.log` showed completed conditional Functions/Queue SDK installation and editable package reinstall:

```text
.venv/bin/python --version
Python 3.14.7

.venv/bin/python -m pytest tests/test_worker.py tests/test_configuration.py tests/test_infra.py --basetemp=.cache/pytest-final-independent314
85 passed, 1 warning in 3.49s
```

No skips. This includes 37 worker checks, 19 configuration checks and 29 infrastructure safety/package checks, including actual Python 3.14 Functions SDK decorator registration. The warning is the existing upstream Starlette/httpx TestClient deprecation. These targeted checks do not replace the lead's full Python 3.12 suite or live Azure evidence.

Read `scripts/load_check.py`, `scripts/container_check.py`, `tests/browser/journey.spec.js`, relevant API/search/process tests, current boundary/configuration code, local load/container JSON, latest available browser log, and current full-suite output. Docker checks were not repeated by this reviewer.

## Evidence assessment

- `LOCAL_LOAD.json` records 20 concurrent logical clients sharing one fictional authenticated account, 494 measured operations, p95 130.61 ms and no remaining active allocation. The script checks per-room saved booking allocations against capacity and public availability after the run. This is a warm, short local HTTP/SQLite measurement; it does not establish Azure limits, cold-start behavior, multi-account authentication throughput, a soak result, or that transient over-allocation could never occur. Separate-process invariant tests are the corresponding concurrency gate.
- `CONTAINER_CHECK.json` records Python 3.12.16, arm64 image identity, UID 10001, actual health/readiness, recreation with only a named volume retained, session and two booking-mode records surviving, cancellation afterwards, invalid production startup rejection and successful temporary resource cleanup. Those claims match the script's assertions and observations. This is local development SQLite/container evidence, not managed Azure storage or own-ACR pull proof.
- `BROWSER_TESTS_3.txt` records four passing browser tests, including responsive mode/sort states, lost-response idempotency retry, stale two-user conflicts, shared seats/group exclusivity, unsafe purpose staying text, logout and a real server-process restart. Error/loading presentation uses controlled browser route responses; backend storage-failure 503 handling is covered separately by HTTP tests. Double cancellation is exercised by HTTP/process tests; the UI removes the cancelled record's action. Keyboard checks cover native controls/dialog Escape and keyboard activation of a primary room action; they are not a comprehensive accessibility audit.
- Current configuration changes normalize connection-string keys, reject duplicates and invalid endpoint ports, preserve canonical Host/Origin handling, bound bodies/password work and avoid validation input reflection. The earlier concrete lower-case HTTP endpoint bypass was fixed and independently rechecked. Standard response headers now also pass through explicit foreign-Origin rejection.
- The final Function-package allowlist excludes arbitrary JSON/private settings. Independent review confirmed that bounded hardening and its secret-sentinel test. Infrastructure source/tests remain offline preparation; no Azure mutation, image pull, queue execution or teardown was observed by this reviewer.

## Findings sent to the lead

1. **Required integration gate:** the available `FINAL_PYTHON312_TESTS.txt` initially contained one failed and 262 passed tests. Separate-process double cancellation for a group room observed HTTP/domain 503 on one retry. Source showed a possible stale confirmed-booking read followed by an already-released slot read before the ETag transaction could detect the race. The lead must resolve this race with a deterministic regression and retain a passing full-suite result before declaring the local foundation complete. Do not weaken the expected two successful idempotent cancellations.
2. **Browser acceptance gap:** the initial browser suite did not operate date/slot controls after navigation and only asserted sort refresh persistence, while P1.2 requires changing date/slot and retaining selected controls. Add bounded browser assertions, or keep that criterion unchecked. API tests already prove date/slot search behavior; they do not prove control wiring.
3. **Minor reusable-tool wording:** `load_check.py`'s predeclared target text hardcodes 20 clients while `--clients` is configurable. The retained run actually used 20, so this evidence is accurate; future non-20 runs should interpolate the configured count or explicitly distinguish their different workload.

## Resolution checks

The domain specialist fixed the cancellation race by rereading the authoritative booking only when slot state appears insufficient/missing, retrying if its ETag has changed, and retaining 503 when the inconsistent snapshot is unchanged. The reviewer inspected that bounded change: transaction conditions, saved allocation, ownership and once-only release remain intact. No expected cancellation result was weakened.

The new deterministic regression uses two HTTP clients/apps over one SQLite file. It forces the second cancellation to commit after the first caller captured the old booking but before its slot read. Both room modes must return the same successful cancelled record with one cancellation event and zero allocation. Four unchanged insufficient/missing-slot cases still return 503 without changing the booking or writing a cancellation event.

```text
.venv312/bin/python -m pytest tests/test_cancel_interleaving.py --basetemp=.cache/pytest-cancel-independent
6 passed, 1 warning in 4.12s
```

The lead also added source assertions that date/slot and all selected controls survive reload, plus browser availability ordering after booking/cancellation. The load target text now interpolates the configured client count.

The reviewer inspected the fresh lead full-suite outputs: `FINAL_PYTHON312_TESTS.txt` records **270 passed, 1 warning in 41.32s**; `FINAL_PYTHON314_TESTS.txt` records **270 passed, 1 warning in 46.22s**. The full-suite cancellation failure is resolved without weakening its expectation. The rebuilt container acceptance records image `sha256:a9e7ec9da0f944b11f99854cc5bba1bd50d97e36b44e1cd93133460900146cc3` and again passes health, mounted-volume recreation, both modes/session persistence, cancellation and cleanup.

The expanded browser run initially passed the three interface/journey/mobile tests but timed out in the real server-restart test. Its unbounded child-process cleanup checked only `exitCode === null`; a signal-terminated child can keep that value null while `signalCode` is set, making a second wait for its already-emitted exit event hang. The lead fixed that actual harness lifecycle bug with signal-aware process state, an exit promise registered before signaling, bounded graceful/forced waits and bounded health fetches. A forced shutdown now fails the test; restart/persistence assertions remain in place. Earlier mobile screenshot/timeout observations were not asserted to prove an application defect.

The reviewer inspected the revised harness and [fresh browser output](FINAL_BROWSER_TESTS.txt): **4 passed in 10.2s**. This run includes the added date/slot/all-controls refresh and availability ordering assertions plus the real process restart. No required local finding remains open from this review. The report correctly leaves Azure execution, managed persistence, actual spend, teammate deployment, human contributions, campus/deadline confirmation and deployed rehearsal/backup recording open. This review approves the bounded local implementation/evidence corrections, not overall P0–P2 completion or public-cloud readiness.
