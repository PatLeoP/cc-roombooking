# P0.3 independent foundation review

Date: 30 November 2026. Reviewer: Codex `foundation_review` specialist, independent of the original implementation. Scope: inherited independent backend and its security, HTTP, store, and reservation tests. No source or test files were changed by this review. `Final-Patricio/`, credentials, PDFs, school services, and Azure resources were untouched.

Environment: macOS workspace; existing project `.venv/bin/python` reports Python 3.14.7. The lead owns baseline reproduction and integrated fixes. This document records observations against the inherited code; it is not approval of a deployed configuration.

## Preserved guarantees observed in source and existing tests

- The server derives booking ownership from the persisted session, rejects extra request fields, and filters private lists on the server. Cancellation checks the owner before returning booking state.
- Sessions use independent opaque tokens, store the token digest, expire, rotate on login, and are revoked on logout. Changes require the session's CSRF token. Explicit foreign Origin values are rejected, including login requests.
- Reservations write slot allocation, booking, idempotency record, and outbox intent in a single conditional transaction. Exclusive group allocation consumes the full saved capacity. Cancellation releases the saved allocation once using both booking and slot versions. Replay identity includes user, local date, and payload hash.
- SQLite uses durable files and storage transactions. Azure transactions require exact ETags and never fall back to memory/SQLite. Storage exceptions become generic HTTP 503 responses; secrets are not included in that handler.
- Existing tests cover owner forgery, session expiry/revocation, CSRF, rollback, concurrent capacity, duplicate request keys, and cancellation. Separate-process creation races exist for both room modes; the mixed create/cancel regression uses threads, so a separate-process mixed-operation test would strengthen the deployment gate.

## Findings requiring resolution before public exposure

1. **P1: bound request bodies before the JSON parser.** Inherited `main.py:37–48` has no byte limit. Pydantic field bounds run after FastAPI reads and parses the body. An isolated request containing a 1,048,576-character password returned HTTP 422 with a 1,048,727-byte response, echoing the oversized invalid input. Add a bounded ASGI receive path that also handles absent/dishonest Content-Length, returns a small 413 response, and prevents allocation/auth work. Test declared oversize and streamed oversize requests.

2. **P1: make password-work concurrency fit the chosen replica.** `security.py:22–27,63–72` requires roughly 32 MiB per active scrypt operation. `main.py:65–83` permits 20 account requests per minute per observed client and does not bound concurrent hashes across different clients. Twenty overlapping hashes can require roughly 640 MiB before interpreter/runtime overhead. This is a numerical estimate from the parameters, not a load measurement. Bound active hash work per process/replica, reject excess work cleanly, and document worker count and memory sizing. Keep the durable per-client rate limiter; it solves a different problem. Test rejection while one or more deliberately blocked hash operations hold the configured work slots.

3. **P2: lock public origin/Host and proxy trust to the actual ingress.** Inherited `main.py:39–42` compares Origin with a request-derived base URL, and there is no trusted-host allowlist. A local production-configured app with an injected test store accepted `http://untrusted.example/health/live` with HTTP 200. This probe demonstrates missing app-level guards, not a cross-site booking exploit; booking CSRF still applies. Production needs a canonical HTTPS origin/allowed hosts, ACA `allowInsecure=false`, explicit forwarded-header handling, and a documented trust boundary. Avoid trusting arbitrary client `X-Forwarded-*` merely to make Origin comparison pass. Add tests for wrong Host, wrong Origin, proxy-scheme behavior, and secure cookie attributes. Observe actual ingress behavior before claiming public deployment ready.

4. **P2: reject insecure production Table endpoints during configuration.** `Settings(environment='production', storage_backend='azure', azure_table_endpoint='http://example.table.core.windows.net', secure_cookies=True)` is accepted by inherited `config.py:20–34`. Require an HTTPS endpoint without embedded credentials and reject malformed production URLs before serving. Keep connection strings secret and do not include them in validation messages.

5. **P2: validate persisted slot shapes before arithmetic.** `_deserialize` in inherited `store.py:97–104` checks only JSON-object shape; `service.py:52–55,97–103,152–156` trusts allocation fields. A valid JSON slot with `allocated='invalid'` returned HTTP 500 from availability, rather than the documented storage-unavailable response. Invalid negative allocation could also understate usage if storage were corrupted or a future writer were incompatible. Add domain validation of integer allocation/capacity bounds and the exclusive-room 0-or-full invariant, raising `StorageUnavailable` before using invalid values. Test query/create/cancel paths. Preserve supported historical catalog mismatch handling and cancellation from valid saved allocation; do not reject valid older room configurations solely because the current catalog differs.

## Local probes actually executed

From `Final_Project/`, commands read line-numbered `src/web/booking_app/{main,config,security,service,store}.py`, the Dockerfile, ignore files, and `tests/test_{api,security,store,booking_transactions}.py`. Two inline Python scripts used `tempfile.TemporaryDirectory(dir='.cache')`, `SQLiteStore`, injected test stores, and FastAPI `TestClient` without Azure clients. Temporary probe files were removed automatically.

The first script constructed production Settings with a placeholder HTTPS Table endpoint and secure cookies, injected a temporary SQLite store to avoid all cloud activity, and requested `/health/live` at `http://untrusted.example`. It then POSTed `/api/auth/register` with a valid fictional email/name and a password of `'x' * 1048576`. It also exercised four configuration combinations. Actual results:

```text
production_http_unlisted_host: 200 {'status': 'alive'}
oversize_password_request_bytes: 1048576 response_status: 422 response_bytes: 1048727
production + default sqlite: rejected (managed Azure storage required)
production + azure + secure cookies + no endpoint/connection string: rejected
production + azure + HTTPS endpoint + insecure cookies: rejected
production + azure + HTTP endpoint + secure cookies: ACCEPTED
```

The second script inserted a valid JSON object with wrong field type using `Change('create', 'slot:demo-library-study:09:00', {'allocated':'invalid','mode':'shared_seats','capacity':4})` into partition `date:2026-12-01`, froze the clock to 30 November 2026, and requested `/api/availability?date=2026-12-01` with `raise_server_exceptions=False`:

```text
malformed_slot_shape: 500 Internal Server Error
```

Both probe commands exited 0. The existing Starlette/httpx TestClient deprecation warning appeared. No tests were added, no whole-suite claim is made here, no memory stress attack was run, and no live ingress, Azure permissions, Azure transactions, or runtime image was tested. The lead must attach actual fix/regression evidence and mark the findings resolved or retained explicitly.

## Independent follow-up after lead boundary/configuration changes

The reviewer read the lead's new `boundary.py`, production configuration and middleware changes in `main.py`, and `tests/test_configuration.py`. The bounded ASGI receive path counts actual bytes without relying on Content-Length. Password work slots are acquired without waiting and released in `finally`. The public Origin/Host checks use the configured canonical origin instead of client forwarding headers. Validation errors omit submitted values. No material security regression was found in these changes.

Executed from `Final_Project/`:

```text
.venv/bin/python -m pytest tests/test_configuration.py --basetemp=.cache/pytest-config-review
15 passed, 1 warning in 1.72s
```

One nonblocking configuration finding was sent to the lead: accessing `urlsplit(...).hostname` does not validate the port, so both `PUBLIC_ORIGIN=https://booking.example.test:invalid` and `AZURE_TABLE_ENDPOINT=https://example.table.core.windows.net:invalid` were accepted by direct production Settings construction in an isolated no-network probe. Validate parsed `.port` for complete fail-fast URL checking.

The reviewer also checked the integration concern that canonical Host enforcement could reject platform probes. Current `infra/deploy.py` supplies an explicit canonical `Host` in HTTP probe configuration and sets `allowInsecure: false`; actual ACA ingress/probe behavior is still unverified. A source review of those settings is not live Azure evidence.
