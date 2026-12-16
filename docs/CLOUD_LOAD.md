# Bounded deployed workload measurement

Prepared 30 November 2026. [cloud_load.py](../scripts/cloud_load.py) is a small cloud-only measurement harness. The lead is the sole live operator. The implementing specialist prepared/compiled it without making HTTP, Azure, account or browser calls; a prepared script is not a completed load test.

The existing approved demo authorization covers this bounded fictional verification. The `--run` switch selects execution and does not request another approval or expand the target/financial scope. No infrastructure, provider, registry, school account or real room is touched by this harness.

## Fixed workload and target declared before execution

- **20 logical clients, 3 iterations each, at most 60 creation attempts.** No configurable higher load or automatic rerun.
- Tomorrow's **14:00 Europe/Madrid** slot, derived from the live catalog date. The small library and small exclusive group room must initially be empty. Other acceptance slots 10:00/11:00/12:00 and recording slot 15:00 are reserved for their separate harnesses.
- One new fictional project account shared across the logical clients; registration/login, preflight and one warmup search occur outside timing. This does not measure 20 independent accounts or password/auth throughput.
- Each iteration performs measured search GET, booking POST, and a measured owner cancellation after a successful create. POST 409 is an expected capacity/exclusivity conflict. GET 200, POST 201/409, and cancellation 200 are the accepted measured responses. Other statuses/network/schema/owner failures stop new work.
- The predeclared warm-operation **p95 target is ≤1000ms**, with no unexpected 5xx and preserved capacity/exclusivity. Latency is measured until each response body arrives. The percentile uses nearest rank, including measured expected 409 responses; auth/warmup/inspection/final cleanup are excluded. Per-method and aggregate samples/statuses are retained.

The test reports the actual result even when this latency target is missed. Do not raise the threshold after seeing the measurement or describe a failing result as a capacity pass.

## Guards before account writes

The script reuses `cloud_acceptance.validated_target`: exact approved private config/recovery target and source fingerprint, managed budget currency gate, active owned web state, own canonical HTTPS Container Apps origin and the approved 24-hour demo window. No Azure CLI or credential command is invoked.

Live prewrite reads require production security headers, healthy managed Azure storage, sample_data=true, Europe/Madrid, the exact four approved fixture IDs/capacities/modes without duplicates, valid future horizon and a clean selected 14:00 library/group. A mismatch stops before registration/bookings. It does not cancel another user's reservation to obtain an empty slot.

HTTP follows no redirects, verifies TLS and ignores proxy/credential environment settings. Generated account credentials, session/CSRF tokens, owner hashes, full bodies, private subscription/recipient/billing inputs and raw exception diagnostics are never placed in output. The JSON includes only safe target reference, method/status/timing samples, aggregate checks and selected fictional booking facts/IDs.

## Operator commands

From `Final_Project/`, inspect help without reading the target or making requests:

```bash
.venv312/bin/python scripts/cloud_load.py --help
```

After the saved public web deployment exists, the default invocation validates local private config/state/source and prints an offline plan; it makes no HTTP/Azure/browser call and creates no result artifact:

```bash
.venv312/bin/python scripts/cloud_load.py --config infra/target.local.json --state .deployment_state.json
```

The lead executes once when ready:

```bash
.venv312/bin/python scripts/cloud_load.py --config infra/target.local.json --state .deployment_state.json --run --output docs/evidence/azure/CLOUD_LOAD.json
```

Output is restricted to JSON inside `docs/evidence/azure/`, including resolved symlink checks. Existing evidence is preserved with a run suffix. A redacted initial failed-by-default report retains the fictional run ID before the first HTTP operation; a completed run replaces it with the actual outcome. Missing `completed_at` means interruption, not a completed result. Failed target/preflight/work/cleanup outcomes from an explicit run still produce a redacted failed JSON. Invalid output paths are rejected rather than written outside the evidence tree.

Each request has a 20-second timeout; connection concurrency is bounded at 20. Unexpected errors set a shared stop flag before new iteration/allocation work. Already spawned tasks are gathered with return_exceptions and settled **before** finally cleanup; successful in-flight creations still attempt their owner cancellation. No tasks are intentionally abandoned to write after a final snapshot.

## Cleanup, IDs and independent storage cross-check

Finally cleanup rereads the same owner's session, refuses an owner change, discovers only that fresh owner's exact unique run-marker records or IDs already observed in its successful responses, cancels active records, re-lists them and logs out. Queries are bounded to the intended date and validated dates observed within the live booking horizon. Discovery deliberately retains an own run record whose returned room/slot differs from the request, so an unexpected response cannot make cleanup silently drop that record. It neither mutates raw capacity nor touches unrelated owners or records. A fresh-account empty-list check occurs before measured work. No account-delete API exists; fictional history/account rows remain for the already approved owned-data teardown.

All observed valid fictional booking IDs are collected from successful responses and own-record discovery, capped at 60. IDs are retained separately even when other response fields are malformed. Only strictly validated expected fixture/date/slot/numeric/enumerated fields enter `booking_records`; malformed values produce fixed error labels and never copy arbitrary response text into evidence. The result contains `booking_ids`, `booking_records`, pre-cleanup HTTP invariants and final HTTP invariants. The lead must give these IDs to the independent managed-identity data probe and compare persisted rows/allocation rather than claiming HTTP summaries prove authoritative storage on their own.

Final checks require library remaining seats to equal 4 minus active own allocation, group allocation to be 0 or 4 with at most one confirmed group booking, and cleanup to leave no active run-owned records. Unknown later bookings are never deleted; their interference with the reserved fixtures can cause an honest invariant failure. Both modes must have at least one successful observed creation for a passing mixed-mode result.

A timeout/unreadable result after a possible create marks a transport-uncertain write and fails the run even if the immediate cleanup snapshot is empty. Inspect the retained run ID/observed IDs with the managed-data probe and finish the approved teardown. A hard process kill cannot execute finally; preserve evidence and do not claim cleanup passed. Root remains responsible for the approved total demo spending boundary and verified infrastructure removal.

## Reading the result

The result passes only if all 60 attempts complete without unexpected errors/uncertain writes, both room modes created records, p95 meets the predeclared target, no measured 5xx occurred, post-work/final HTTP invariants pass and cleanup/logout have no errors. A separate `p95_target_passed` flag distinguishes performance from reservation safety. Every failure retains its actual fixed error labels and available measurements; no response body or credential is included.

This is a short warm mixed-operation sample from the operator's network, not sustained service capacity, an SLA measurement, cold-start analysis, per-account authentication throughput or notification-delivery proof. It does not change the workload/threshold or rerun itself to seek a preferred result. Record image/revision/deployed topology separately using the lead's existing infrastructure evidence, and retain real pricing/spend/trigger/cleanup evidence for P2 completion.

## Preparation checks actually performed

```bash
.venv312/bin/python -m py_compile scripts/cloud_load.py
.venv312/bin/python scripts/cloud_load.py --help
```

Both exited 0 under project Python 3.12.16. No cloud/API/browser/account call was made by the author. A separate foundation specialist independently reviewed the final source and guide with no remaining material finding, and repeated compile/help, bound/percentile and malformed-response cleanup checks using fake async calls. Neither specialist constructed an HTTP client or read the private target during these checks. This approves preparation only; syntax/helper checks cannot verify the actual workload or cleanup.

Pure offline helper checks also passed: fixed concurrency/iteration product 60, nearest-rank p95=19 for samples 1 through 20, fixed 14:00 slot, and rejection of an unrelated `/private/tmp` output. These checks imported the module without constructing an HTTP client or reading approved-target inputs. They do not simulate a cloud pass.

An additional pure `object.__new__`/`AsyncMock` regression passed: malformed field sentinels and invalid numeric/enumerated fields are rejected without entering evidence, safe observed IDs survive that rejection, and a wrong-room own marker record is still cancelled and re-listed during cleanup. No HTTP client was constructed by these checks.
