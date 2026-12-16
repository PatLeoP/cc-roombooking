# P1.4 durable worker implementation checks

Date: 30 November 2026. Environment: local macOS, project `.venv312`, Python 3.12.16. Scope: local source/SDK verification. Azure queue/timer execution and cloud persistence remain unverified; P1.4's full Azure gate stays open under P2.1. No external email provider exists and no email was sent.

## Change and ownership

Worker specialist owned `src/functions/**`, `tests/test_worker.py` and this evidence record. The lead separately added `Store.query_outbox()` to both adapters and owns dependency integration. The storage contract returns `(partition, Document)` pairs for all `outbox:` entries, without a date lookback. Infrastructure specialist owns Function staging/deployment settings. Shared startup instructions, fictional rooms, both room rules and unchanged capacity transactions were preserved.

Implementation:

- Persisted ETag dispatch claims, expiring leases, publish-then-mark behavior, exponential retry, known permanent failure classification, explicit manual recovery and infinite queue TTL.
- Minimal queue envelope with no personal data; authoritative event/booking lookups and one transaction for unique receipt, booking notification status and outbox completion.
- Duplicate-safe receipt creation with separate-process verification. Worker never changes capacity, booking status or reservation count.
- Cancelled or already-started creation confirmations suppressed; exact Madrid slot-start boundary tested. Cancellation races force ETag retry; cancellation receipts use their own status field.
- Python decorator Function entry points for timer, queue and poison queues; host retry/encoding configuration and identity/settings/packaging instructions in [the worker README](../../src/functions/README.md).

## Actual checks

From `Final_Project/`:

```text
.venv/bin/python -m pytest tests/test_worker.py --basetemp=.cache/pytest-worker
23 passed, 2 skipped in 0.47s

.venv312/bin/python -m pytest tests/test_worker.py --basetemp=.cache/pytest-worker312
25 passed in 2.27s
```

The first run used Python 3.14.7 without the new Functions/Queue SDK packages, so its publisher and decorator registration checks explicitly skipped. The lead then installed the pinned SDKs in the Python 3.12 environment. All checks ran there, including the real SDK decorator registration surface and publisher serialization/TTL contract with an injected nonnetwork client. These SDK checks are not host execution.

After adding exact slot-start suppression and four queue failure-class checks:

```text
.venv312/bin/python -m pytest tests/test_worker.py --basetemp=.cache/pytest-worker312
30 passed in 0.69s
```

Acceptance cases exercised: booking while worker offline and reopen; discovery after 400-day outage; duplicate ordinary deliveries; three separate processes consuming one event; concurrent dispatch claims; crash after publishing before persisting acceptance and lease recovery; consumer completing before dispatcher marking; cancellation before processing and between read/commit; expired slot suppression; transient publication backoff/recovery; permanent/repeated publication failures; poison/recovery; storage failure with no receipt/booking partial update; malformed and forged envelopes; corrupted event without starvation; bounded per-tick dispatch; SDK publish error mapping; registration of actual timer and two queue trigger decorators; host raw JSON and five-dequeue configuration.

Expected: committed intent survives outages; repeated processing has one receipt and no allocation effect; stale notifications suppress; exceptions do not become false success; actual SDK registrations match the deployment contract. Actual: every local acceptance case passed on Python 3.12. The lead owns integrated full-suite results and independent implementation review, recorded separately.

Independent lead review requested that failed events stop showing `PENDING` on the own-bookings interface. Dispatch failure, poison handling and explicit recovery now update the matching booking notification field atomically with the outbox state (`FAILED`/`PENDING`). Missing or corrupt booking data still retains the event failure without inventing a booking. Additional tests cover cancellation-specific failure/recovery without overwriting the creation status, missing bookings, and insecure/credential-bearing queue URLs.

```text
.venv312/bin/python -m pytest tests/test_worker.py --basetemp=.cache/pytest-worker312
37 passed in 0.54s
```

The worker specialist also independently reviewed the lead's request boundary, configuration and API. A no-network SDK construction probe exposed case-insensitive connection-string keys bypassing an HTTPS-only check; the lead normalized keys, rejected duplicates and validated URL ports/endpoints. The initial boundary/API regression run was `57 passed, 1 warning in 25.43s`; the warning remains the upstream Starlette/httpx TestClient deprecation. Follow-up configuration checks and the lead's final integrated evidence establish resolution.

Follow-up `.venv312/bin/python -m pytest tests/test_configuration.py --basetemp=.cache/pytest-config-review` produced `19 passed, 1 warning in 1.40s`. The no-network lower-case HTTP endpoint and duplicate-key probes both rejected configuration before SDK construction after the fix.

## Remaining verification and limits

- No Azure account commands, credentials, provisioning, managed storage, queue publication or real trigger executions were performed by the worker specialist. Unit queues and an injected SDK client are explicitly offline substitutes.
- Azure Functions Core Tools was unavailable on PATH during this contribution. Decorator registration/import checks do not replace starting the Functions host and observing real triggers.
- Dispatch is at least once. A crash after publication can enqueue twice; transactionally persisted simulated receipts are idempotent. Adding SMTP or another external provider would introduce send/commit ambiguity and needs a separate contract.
- Malformed poison messages cannot safely select an authoritative booking; the handler raises and the host can retain them in the poison queue's own `-poison` queue. Operator inspection/draining and explicit failed-event recovery are documented; no automatic destructive replay is performed.
- Full P1.4/P2.1 completion requires the real Azure timer, queue, poison/recovery and restart trace in the authorized deployment. Source and local tests alone do not satisfy that gate.
