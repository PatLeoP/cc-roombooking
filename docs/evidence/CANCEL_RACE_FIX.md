# P0.3 cancellation interleaving fix

Date: 30 November 2026. Implementer: Codex domain specialist; independent reviewer: Codex cloud/event specialist. Owned files for this bounded task: `src/web/booking_app/service.py`, `tests/test_cancel_interleaving.py`, and this evidence. No other source, existing tests, dependencies, infrastructure, or shared checklist files were edited by this fix.

## Observed failure and cause

The lead's integrated Python 3.12 run exposed a separate-process double-cancellation failure: one cancellation returned 503 while the other succeeded (full result reported by lead: 1 failed, 262 passed). Investigation identified a mixed-snapshot read:

1. Caller A reads booking `CONFIRMED`, with an exact ETag.
2. Caller B atomically cancels that booking and releases its slot allocation.
3. Caller A reads the newly released slot with allocation 0.
4. The inherited consistency guard reports 503 before A reaches the conditional transaction, even though B legitimately changed the booking version.

No overselling/double release was observed in this failure. It was a false storage-failure response from an idempotent cancellation path.

## Fix and guarantees

Before reporting inconsistent/missing capacity, cancellation now rereads that booking. If its ETag differs from the first read, the existing bounded outer loop retries from the current booking. A legitimate already-cancelled record then returns the existing cancellation result. If the booking ETag is unchanged, the inconsistency still returns 503 without mutating booking, allocation, or outbox. Structurally invalid slot state still fails closed through the existing storage validator. Conditional transaction contents, ownership checks, saved allocation, retry bound, CSRF/session enforcement, and request idempotency remain unchanged.

## Deterministic regression

The new tests use two complete FastAPI/TestClient apps, independent persisted sessions for the same fictional owner, and one shared SQLite file. A bounded storage-read hook captures A's old booking document, lets B complete cancellation through HTTP, and only then returns A's stale snapshot. This forces the exact scheduling window instead of relying on process timing.

For both a shared library and exclusive group room, both HTTP cancellations must return identical 200 `CANCELLED` results, allocation must be 0, and exactly one creation plus one cancellation outbox event may exist. Four further cases cover both room modes with unchanged insufficient or missing slot state: each must retain 503, preserve the exact booking/ETag, and create no cancellation event. Existing separate-process integrity tests were neither weakened nor changed.

## Actual verification

Working directory: `Final_Project/`. Interpreter: `.venv312`, Python 3.12.16. Command:

```bash
.venv312/bin/python -m pytest tests/test_cancel_interleaving.py tests/test_process_integrity.py tests/test_booking_transactions.py tests/test_api.py tests/test_search.py --basetemp=.cache/pytest-cancel-fix
```

Actual: **91 passed, 1 warning in 34.21s**. This includes 6 new deterministic/interruption cases, 2 separate-process mixed-operation cases, 8 inherited reservation transaction cases, 42 HTTP cases, and 33 search/corruption cases. The existing upstream Starlette/httpx TestClient deprecation remains the warning. Expected: both cancellations succeed once, true corruption remains 503, and all affected booking/search behavior passes. Observed results matched.

The independent cloud/event specialist read the fix and tests, approved the bounded retry and unchanged corruption handling, and separately ran `tests/test_cancel_interleaving.py` under Python 3.12: **6 passed, 1 warning in 4.12s**. This is agent review, not a human review or Azure observation.

The lead must rerun the full suite and rebuild/verify the container because source changed after its previous image. No live Azure behavior, deployment, or school service was exercised by this fix.
