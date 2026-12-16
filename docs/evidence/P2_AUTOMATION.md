# P2.1 deployment automation preparation

Recorded 30 November 2026. Implementer: Codex search/domain specialist reassigned to infrastructure. Owned files: `infra/**`, `tests/test_infra.py`, and this evidence. Lead owns task status, root report, dependencies, container, and final integration. The same specialist implemented P1.1 earlier; this is a separate bounded assignment.

**Status: prepared and locally verified; Azure deployment remains blocked/unverified.** No named authorized Students subscription, permitted region, resource group, available credit, budget recipient, or spending boundary was supplied. No Azure resource/account/credential commands were executed. The automation must not provision until that external input exists and the caller explicitly selects `--apply`. School integration remains disabled/out of scope. Reference code, PDFs, credentials, root/shared source, and Dockerfile were untouched by this assignment.

## Implemented result

- Python stdlib Azure CLI orchestration with direct argv lists, subscription on every CLI call, a thin POSIX wrapper, complete target validation, and a default offline plan. `deploy`/`destroy` without `--apply` never invoke Azure. The incomplete target example is deliberately rejected.
- New project-only group, exact ownership/deployment tags, resource-group alert budget before billable resources, own ACR build/private identity pull, managed Table/Queue state, separate Function host Storage, Container Apps, Flex Functions, workspace/telemetry, and scoped identities.
- Recovery is atomically persisted before the first resource mutation and before each later step. Existing unrelated groups cannot be adopted. Resume requires matching config/group/tags and unchanged application source identity; completed image/code steps cannot be silently relabelled after source edits. ZIP metadata is deterministic. Failed state is retained.
- Web bootstrap is internal-only; production canonical external origin and secure-cookie configuration are installed before external HTTPS ingress. Internal/external hostname differences are accounted for using the environment default domain. Health probes carry canonical Host. Uvicorn explicitly ignores forwarded headers, runs one process, and caps connection concurrency. Application boundaries retain their own security limits.
- Web has single-table contributor plus own-ACR pull. Worker has single-table contributor, contributor on each app/poison/terminal quarantine queue, and BlobOwner on its separate host account. Blob-trigger-specific account management/host queue privileges were removed after source review. No runtime connection string is committed or retrieved by this program; any CLI bootstrap legacy host setting is removed before code deployment.
- Function ZIP stages shared `booking_app` at artifact root. Runtime is Python3.12; current Flex platform-managed runtime app settings are not redundantly set. Host uses identity, data storage uses identity, plain JSON queue encoding matches the worker. Malformed poison can move to a precreated terminal queue without account-wide queue creation permission.
- Read-only hosted verification records revision, image/digest, registry/identity, health/readiness, and registered Function names. It explicitly does not claim actual queue-trigger processing, booking persistence, spend, human fresh-clone deployment, or teardown.
- Cleanup checks target fingerprint, exact group ID/subscription and matching tags, records delete intent, deletes only that group, verifies absence, and retains final state. Missing/mismatched state or unverified deletion blocks a success claim.

See [the infrastructure guide](../../infra/README.md) for exact fresh-clone deployment/recovery/verification/cleanup commands, privileges, identity table, cost limitations, and acceptance gates. A budget is an alert, **not a cap**; the authorization boundary is a policy input, not technical enforcement. Monitoring/credit checks remain necessary.

## Actual local commands and results

Working directory: `Final_Project/`. Runtime: project `.venv312`, Python3.12.16 on macOS. Expected: offline safety/contract tests pass; scripts parse; Function package contains worker/shared modules and no local secrets.

```bash
.venv312/bin/python -m pytest tests/test_infra.py --basetemp=.cache/pytest-infra
bash -n infra/deploy.sh
.venv312/bin/python -m py_compile infra/deploy.py
.venv312/bin/python infra/deploy.py plan
.venv312/bin/python infra/deploy.py package
```

Actual final focused result: **29 passed in 0.16s**. Shell/Python syntax checks exit0. Offline plan exits0 with explicit no-Azure mode, resource steps, financial limitation and external release gates. Package exits0 and contains13 root/shared files; SHA-256 at this checkpoint `069e079cb3a13fdb8abca9b63b98f307f68cf890235d2d1ea6bddf6c35f25eab` (a later source change intentionally changes the hash). Repeated packaging of unchanged source is tested to produce the same hash. The artifact is ignored at `.cache/functions.zip`.

The 29 tests use explicit fake Azure responses, plus the CLI adapter boundary with a stubbed `subprocess.run`. They verify offline/missing-apply behavior; missing/unauthorized/incomplete/disallowed/unsafe targets; nonadoption of existing groups; intent persisted before mutation; outage checkpoints and resume; changed-source rejection while cleanup remains possible; matching ID/tags/config; exact deletion and verified absence; out-of-scope inventory rejection; scoped roles; private→production→external ordering; canonical probe Host; managed storage/Flex settings; no account key calls/raw diagnostic disclosure; and complete deterministic package contents. The final added case proves arbitrary private-settings JSON is excluded by an exact Function entry-file allowlist. These are **test doubles**, not deployment or live failure-injection evidence.

CLI command syntax was also checked using a fresh project-local config directory and help only:

```bash
AZURE_CONFIG_DIR=.cache/azure-cli az functionapp create --help
AZURE_CONFIG_DIR=.cache/azure-cli az functionapp deployment source config-zip --help
AZURE_CONFIG_DIR=.cache/azure-cli az containerapp create --help
```

Help confirms local support for Flex location/runtime/memory/maximum-instance/deployment identity flags, `--tags`, remote ZIP build, and ACA `--yaml`. No login, account enumeration, token retrieval, resource query, provisioning, deployment, or deletion was run. Help is not an ARM/service validation.

## Independent review and changes

Codex `cloud_contracts` specialist independently reviewed package staging, Flex/identity settings, roles, canonical probes, recovery/source consistency, and teardown guards. Two material findings were resolved: remove Blob-trigger-specific host roles, and prevent a checkpoint from reporting changed source/package hashes after skipping a prior image/code step. The reviewer read the final revision and independently ran:

```bash
.venv312/bin/python -m pytest tests/test_infra.py --basetemp=.cache/pytest-infra-independent
```

Actual reviewer result: **28 passed in 0.15s**, no further material findings in that review. Afterwards the Function entry-file allowlist was tightened and one secret-sentinel regression added (lead-owned integration still pending). This is an independent **agent** review, not a human teammate deployment/fresh-clone demonstration. Full-suite integration is a lead gate.

## Source basis and remaining blockers

Official references were searched/read on 30 November 2026: [Flex plan scale/memory considerations](https://learn.microsoft.com/en-us/azure/azure-functions/flex-consumption-plan), [Function create options](https://learn.microsoft.com/en-us/cli/azure/functionapp?view=azure-cli-latest), [Flex package/identity deployment](https://learn.microsoft.com/en-us/azure/azure-functions/flex-consumption-how-to), [Flex setting deprecations](https://learn.microsoft.com/en-us/azure/azure-functions/functions-app-settings#flex-consumption-plan-deprecations), [host/trigger identity permissions](https://learn.microsoft.com/en-us/azure/azure-functions/manage-connections?tabs=identity), [Container Apps ACR pull](https://learn.microsoft.com/en-us/azure/container-apps/managed-identity-image-pull), [hostname behavior](https://learn.microsoft.com/en-us/azure/container-apps/connect-apps), and [budget API](https://learn.microsoft.com/en-us/rest/api/consumption/budgets/create-or-update?view=rest-consumption-2024-08-01). The current Flex documentation lists maximum-instance lower bound 1, superseding older remembered40 minimum; the template uses 512 MiB/max1 with no always-ready instance.

P2.1 remains unchecked until a host-authorized target exists and actual service/runtime/deployment/cleanup checks succeed. Docker build/runtime later passed locally; see [foundation acceptance](P0_FOUNDATION_ACCEPTANCE.md). Still outstanding: actual regional policy/service capacity/RBAC propagation, real managed persistence and separate-replica booking invariants, timer/queue/poison/recovery invocation evidence, registry pull proof, interrupted-run recovery, all-resource tag inventory, actual spend/budget/credit, fresh-clone teammate execution, and verified deletion. No local substitute has been described as satisfying these gates.
