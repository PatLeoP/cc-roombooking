# P2 Linux and architecture preparation review

Date: 30 November 2026. Reviewer: Codex `cloud_contracts` specialist. Scope: bounded read-only continuation audit after the local milestone, plus this evidence document and a focused independent test run after the assigned infrastructure author implemented the builder change. No application/test/deployment source changed by this reviewer, no Docker build or new app tests run by this reviewer, and no account, credentials, Azure resources or school service accessed.

## Revalidated state

Read startup instructions, memory index and relevant memories including the separate development authorization, project lessons, current checklist and durable checkpoint. At the beginning of this audit, a read-only SHA-256 comparison against `FINAL_SOURCE_SHA256.json` found **44 recorded files, zero mismatches**. Subsequent builder/script changes described below intentionally require the lead to refresh that manifest. `infra/target.local.json` was **absent** initially and on the follow-up check. The original retained container acceptance identifies `arm64`, Python 3.12.16 and UID 10001. The 270-test suites and prior Functions SDK registrations were run on the macOS environments described in their evidence, not a Linux Functions host.

P2.1–P2.3 still require the authorized Students subscription/allowed region/new group/spending boundary and credit, live registry/compute/managed-data/trigger/recovery/teardown proof, actual spend/cloud measurements, human team/campus facts and teammate deployment/rehearsal. No local architecture smoke test can supply these external facts.

## Concrete remaining local preparation gap

Azure Container Apps currently requires Linux x86-64 (`linux/amd64`) images. A successful arm64 image on this Apple host does not establish that the pinned native dependencies build/load on the intended architecture. The existing Docker evidence is correctly labelled arm64; it should remain intact. [Microsoft Container Apps container requirements](https://learn.microsoft.com/en-us/azure/container-apps/containers)

The intended cloud build uses `az acr build`. ACR Tasks defaults to Linux/AMD64, so the lack of an explicit platform argument in the current command is not itself an architecture defect. The locally validated arm64 artifact is different from that future remote build. [Microsoft ACR Tasks platforms](https://learn.microsoft.com/en-us/azure/container-registry/container-registry-tasks-overview)

The Function artifact stages root-level `function_app.py`, `worker.py`, `host.json`, `requirements.txt` and shared `booking_app/*.py`; it excludes virtual environments and arbitrary private JSON. The deployment requests a remote Python build. These choices match the documented package shape and Linux dependency-build requirement. A clean Linux install/import can additionally catch missing packaged modules, conditional dependency selection and native-wheel issues before access exists. It still does not run Azure Functions host bindings or the Oryx remote build. [Microsoft Python build/package guidance](https://learn.microsoft.com/en-us/azure/azure-functions/python-build-options)

Flex is Linux based and supports Python 3.12. Its code deployment uses a package with platform-managed deployment storage; the existing `--build-remote true` request is appropriate. Do not add classic `WEBSITE_RUN_FROM_PACKAGE` or redundant runtime settings to the Flex deployment to make a local check pass. [Flex plan/runtime support](https://learn.microsoft.com/en-us/azure/azure-functions/flex-consumption-plan), [Flex code deployment](https://learn.microsoft.com/en-us/azure/azure-functions/flex-consumption-how-to)

## Focused local checks recommended to the lead

These are proposed commands, not checks executed by this reviewer. From `Final_Project/`, keep the validated native image tag and build a separate intended-architecture tag:

```bash
docker build --platform linux/amd64 -f src/web/Dockerfile -t campus-booking:linux-amd64 .
docker image inspect campus-booking:linux-amd64 --format '{{.Os}}/{{.Architecture}} {{.Id}}'
docker run --rm --platform linux/amd64 campus-booking:linux-amd64 python -c 'import platform,sys; print(platform.system(),platform.machine(),sys.version); assert platform.system()=="Linux" and platform.machine()=="x86_64"'
```

Then run one focused HTTP/container acceptance on that tag: nonroot UID, health/readiness, root/static assets, selected-slot search, one fictional booking in each mode, and persisted session/bookings after named-volume recreation. Preserve image/platform identity and cleanup outcome in a new evidence record; do not overwrite the arm64 record. Source is unchanged, so broad macOS suites do not need another run merely for this architecture check. Emulation failures or registry/package-network access are concrete local dependencies to record if encountered.

For the current Function ZIP, this clean Linux/amd64 Python 3.12 check installs only the artifact's own requirements and imports the staged package without host virtual environments, credentials or Azure endpoint settings:

```bash
.venv312/bin/python infra/deploy.py package --output .cache/functions-linux-review.zip
docker run --rm -i --platform linux/amd64 --mount type=bind,source=[project]/.cache/functions-linux-review.zip,target=/input/functions.zip,readonly python:3.12-slim python - <<'PY'
import importlib
import importlib.metadata
import json
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import zipfile

assert platform.system() == 'Linux' and platform.machine() == 'x86_64'
assert sys.version_info[:2] == (3, 12)
stage = Path(tempfile.mkdtemp(prefix='function-package-check-'))
with zipfile.ZipFile('/input/functions.zip') as archive:
    assert {'host.json', 'function_app.py', 'worker.py', 'requirements.txt', 'booking_app/store.py'}.issubset(archive.namelist())
    archive.extractall(stage)
subprocess.run([sys.executable, '-m', 'pip', 'install', '--no-cache-dir', '-r', str(stage / 'requirements.txt')], check=True)
subprocess.run([sys.executable, '-m', 'pip', 'check'], check=True)
importlib.invalidate_caches()
sys.path.insert(0, str(stage))
import pydantic_core
import cryptography.hazmat.bindings._rust
import azure.data.tables
import azure.identity
import azure.storage.queue
import function_app

functions = {item.get_function_name(): item.get_dict_repr() for item in function_app.app.get_functions()}
assert set(functions) == {'DispatchBookingOutbox', 'ProcessBookingNotification', 'RecordPoisonBookingNotification'}
triggers = {name: next(binding for binding in data['bindings'] if binding['type'].endswith('Trigger'))['type'] for name, data in functions.items()}
assert triggers == {'DispatchBookingOutbox': 'timerTrigger', 'ProcessBookingNotification': 'queueTrigger', 'RecordPoisonBookingNotification': 'queueTrigger'}
assert function_app.get_worker.cache_info().currsize == 0
print(json.dumps({'environment': 'local Linux/amd64 import and SDK registration only; not Azure execution', 'python': sys.version, 'machine': platform.machine(), 'triggers': triggers, 'versions': {name: importlib.metadata.version(name) for name in ['azure-functions', 'azure-data-tables', 'azure-identity', 'azure-storage-queue', 'pydantic', 'pydantic-core', 'cryptography']}}, indent=2))
PY
```

This generic Linux image is a native-dependency/import check, not an exact replica of Flex/Oryx's Ubuntu host. Record actual resolved versions, image identity and package hash. Do not call `get_worker`, dispatch functions, Azure SDK operations or any trigger while validating registration. Public image/package downloads are needed; no host home, `.azure`, `.aws`, `.env` or credential directory needs mounting. If this passes, the next meaningful trigger/runtime gate remains actual authorized Azure execution rather than repeating decorator inspection.

## Additional material provider dependency

The current official ACR Tasks overview says task runs using Azure free credits are temporarily paused. This may affect the project's Students-credit subscription; the missing target prevents checking applicability, and this review does **not** claim the specific subscription is blocked. Current automation unconditionally uses `az acr build`, so this is a concrete release dependency. [Microsoft ACR Tasks notice](https://learn.microsoft.com/en-us/azure/container-registry/container-registry-tasks-overview)

Prepare/document a deliberate local Linux/amd64 build plus push into the group's **own** ACR if Tasks is unavailable, with future host-approved registry-scoped push permission and authenticated Docker login. Never silently change subscription/offer, enable registry admin credentials or create a paid alternative to work around the credit restriction. No push/login/account check is authorized or performed by this review; those operations wait for the already-required named target. A local build/push preparation path can be tested offline without those credentials. Actual own-ACR pull/digest remains cloud evidence.

## Review outcome

The audit justified intended Linux/amd64 image validation, clean staged Functions package installation/import/registration, and an offer-compatible local image publication option. The lead and assigned infrastructure specialist completed the bounded local work below. Live P2 and human gates remain incomplete. The optional school connector remains inactive.

## Lead execution evidence inspected

The reviewer read [Linux/amd64 container acceptance](CONTAINER_AMD64_CHECK.json): image `campus-booking:azure-amd64`, `sha256:3e6bfaf64e8c7bbfcc22469b10f3039a0283cd13d58381a749bc13220b929eb7`, architecture `amd64`, Python 3.12.16 and UID 10001. Actual health/readiness, both booking modes and a session surviving named-volume recreation, cancellation afterwards, invalid production startup rejection and temporary container/volume cleanup all pass. The lead ran the acceptance; this reviewer did not repeat it. The original arm64 evidence remains separate.

The reviewer also inspected [staged Function ZIP results](FUNCTION_PACKAGE_LINUX_CHECK.json), [Linux image identity](FUNCTION_PACKAGE_LINUX_IMAGE.txt), and [dependency check](FUNCTION_PACKAGE_LINUX_DEPS.txt). Observed image `sha256:da11a2d99ecd3f63edf559cb849f8871976a5f27c40c40fbc6d912a1b427bcfe` is Linux/amd64. ZIP SHA-256 is `c0c387c8035fac767d687be9f95eee97da0cba0d4f0bc7dff5e690451a5a243d`. Python 3.12.16 imports the staged modules, Pydantic native core, cryptography Rust binding, and actual Table/Identity/Queue SDKs. Actual decorator indexing yields one timer and two Queue triggers. A staged shared-package booking/duplicate-consumer check creates one simulated receipt and leaves its two-seat allocation unchanged. `pip check` reports no broken requirements. The validator does not invoke an Azure SDK operation or hosted trigger; the result explicitly records `live_azure_trigger_invoked=false`.

Build provenance is deliberately qualified: [FUNCTION_PACKAGE_LINUX_BUILD.txt](FUNCTION_PACKAGE_LINUX_BUILD.txt) retains a **failed redundant rebuild**, caused by a public package-host download ReadTimeout, not a proved dependency conflict. It is not a passing build log. The lead reused the already installed Linux image, mounted the strengthened validator read-only and ran the final validation with networking disabled; image identity, actual native imports, package hash and dependency check are the successful runtime evidence. The package source/dependencies were unchanged by that validator-only strengthening. No further download retry or cloud call was needed.

## Independent review of image-publication preparation

The assigned infrastructure specialist added required `image_build=local|acr` configuration, with `local` in the example/offline plan. The local mode resolves a local Unix Docker endpoint and verifies a Linux engine before any Azure operation. After target/group/registry ownership checks, it builds explicit Linux/amd64, inspects the built architecture, then requests a short-lived token for the exact owned registry. A wrong platform cannot authenticate or push. The actual owned registry login server is used, including a domain-name-label hash.

The token is never an argv value, log, state entry or environment variable. It is placed in a mode-0600 JSON file inside a private temporary directory, scoped to the one registry. The config seeds an empty own-registry auth entry before build and disables credential helpers/stores; the builder environment retains only the selected local endpoint and removes unrelated context/build/auth overrides. No Docker login/native keychain mutation is performed. Cleanup removes that directory on success and ordinary exceptions; the guide explicitly describes private residue cleanup after a hard kill/power loss. Failed publication retains the deployment checkpoint and never switches builder/offer/subscription automatically. Explicit remote mode pins Linux/amd64 too; changing mode changes the target fingerprint and cannot silently resume an existing run.

Reviewed `infra/deploy.py`, target example, relevant tests and the updated infrastructure guide. Final independent focused check:

```text
.venv312/bin/python -m pytest tests/test_infra.py --basetemp=.cache/pytest-linux-builder-review-final
43 passed in 0.27s
```

All Azure and Docker publication calls in those tests use explicit doubles; no registry authentication or image push was actually attempted. No material local finding remains from this builder review. The future deployer still needs appropriately scoped own-registry push permission and the already-required authorized target. Current CLI documentation states that new registries default to RBAC mode, matching the prepared AcrPull/AcrPush roles; actual role/permission checks remain a deployment gate. [Official ACR create/role-mode reference](https://learn.microsoft.com/en-us/cli/azure/acr?view=azure-cli-latest)

## Final continuation consistency signoff

The reviewer inspected the lead's final continuation outputs without rerunning tests: [Python 3.12](LINUX_FOLLOWUP_PYTHON312_TESTS.txt) records **284 passed, 1 warning in 40.76s**; [Python 3.14](LINUX_FOLLOWUP_PYTHON314_TESTS.txt) records **284 passed, 1 warning in 45.97s**, with no skips. The increase from 270 is the fourteen new infrastructure cases. The existing four-browser result remains applicable because app/UI/domain/worker source did not change.

Beyond command doubles, the reviewer read `scripts/check_isolated_builder.py` and its [actual local build result](ISOLATED_LOCAL_BUILDER_CHECK.json). The production local-build path's Unix-engine preflight, isolated Docker configuration, Linux/amd64 build and image inspection ran successfully, producing image `sha256:61cfe5e09dbeb8dc28456a8a88e60b203cbf790823c8c8adca0c66335d396448`. An explicit in-process guard replaces every Azure operation and raises at the would-be registry-token step, before any CLI/authentication request or push. The private temporary configuration was removed. This result establishes the local build phase, **not** authentication/publication; the earlier Linux image acceptance separately establishes actual HTTP/volume behavior.

The current README, durable checkpoint, checklist continuation, AI record and Linux preparation note consistently report 284 tests on both runtimes, local Linux compatibility and builder preparation while retaining P2/live-cloud/spend/human gates. They preserve the failed redundant download build as a failure and distinguish later successful offline validation. No material incorrect claim remains from this final consistency check. The lead owns the final source-manifest/link refresh. No authorized cloud target or human course inputs arrived, and `P2.1–P2.3` must remain unchecked.
