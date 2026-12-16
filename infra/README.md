# Deployment preparation and guarded cleanup

This automation has been applied to the approved fictional Spain Central demo. The first run served the managed app but exposed a Function module collision; its cleanup and corrected-source rerun are tracked in [the checkpoint](../docs/evidence/DEVELOPMENT_CHECKPOINT.md). Code or a successful deployment command alone does not prove trigger execution, actual spend or complete teardown. Run it from the submission/project root (`Final_Project/`). The subscription host must approve the exact target, recipient, currency, credit and **total demo deployment-through-teardown allowance** before any mutating action. A monthly alert is a separate monitoring mechanism; it does not authorize standing monthly hosting or impose a spending cap.

`deploy.py` uses Python standard-library orchestration with explicit Azure/Docker argv arrays. The default action is an offline plan: no Azure/Docker process, credential access, recovery state, or cloud mutation.

```bash
python3 infra/deploy.py plan
python3 infra/deploy.py package
```

The package command creates ignored `.cache/functions.zip`: four explicitly allowed Function entry files plus shared `booking_app/*.py` at zip root, with deterministic metadata/SHA-256. It excludes private settings, arbitrary JSON files, caches and reference code. Remote Linux/Python 3.12 build installs the Function requirements. Packaging is not a successful remote build. The project worker is explicitly named `booking_worker.py` to avoid Azure Python host module collisions. Staged validation preloads a platform `worker` before indexing.

## Target input and financial approval

Copy [target.example.json](target.example.json) to ignored `infra/target.local.json` and complete every field. The example is deliberately incomplete and cannot provision.

| Field | Meaning |
| --- | --- |
| subscription_id / subscription_offer | Exact host-approved UUID; offer must be Azure for Students |
| region / permitted_regions | Explicit resource region and the host's allowed list; independently verify policy/service capacity |
| resource_group | Exact authorized group; no broad tag/name search |
| resource_group_mode | `new` refuses any existing group; `existing_empty` explicitly uses an existing, unmanaged, unlocked, empty group while preserving its ID/location/tags exactly |
| resource_prefix / project_tag | Globally unique 8–16 lowercase alphanumeric prefix beginning with a letter; project-specific tag |
| image_build | `local` is the Students default; `acr` explicitly selects remote Tasks, with no automatic fallback |
| monthly_budget_amount / budget_currency / alert_email | Proposed monthly alert amount, actual subscription billing currency and approved recipient; one actual-spend 80% notification |
| authorized_spend_limit | Approved internal total demo allowance, from deployment through teardown, in budget_currency; may be stricter than an outer user allowance in another currency |
| authorization_confirmed | Remains false until the concrete cloud operations, recipient and financial boundary have been explicitly approved |

A complete proposed target with authorization=false can be rendered as an offline plan or inspected with explicit read-only preflight. Every mutating `deploy`, `destroy`, or `register-providers` action requires both `--apply` and authorization=true before invoking external commands. Merely possessing a config file is not proof that the user approved it.

**A budget is an alert, not a cap.** Check actual credit, the subscription billing currency, current regional prices, accumulated/forecast costs and the demo duration with the host. Cost data/notifications can lag. Monitor actual spend and tear down within the approved total allowance. A stricter operating limit can provide headroom below an outer allowance; do not silently convert or expand it. An existing group's metadata location can differ from the resource region (for example West Europe metadata and Spain Central resources); the script preserves the former and explicitly applies the latter.

Before any identity, Storage, ACR, monitoring or app creation, the script creates only its uniquely named resource-group alert budget, then GETs that exact budget. `properties.currentSpend.unit` must equal the approved budget_currency. Missing/mismatched currency stops with **budget-only** recovery state; no billable resources are created. Do not bypass this gate by assuming credit denomination equals billing currency. Use the original config/state to remove that run's budget before reviewing corrected inputs. The budget readback is not real spending evidence for the final report.

## Read-only checks and explicit provider registration

Authenticate Azure CLI yourself in an authorized session. The script never runs `az login`, changes the default subscription, reads account keys, installs extensions, removes management locks, or grants human access. Every Azure call includes the configured subscription. Required permissions include target-group management, scoped role assignments, budget creation, own-registry push and code deployment. Subscription provider registration is a **separate** permission; resource-group Contributor does not establish it.

```bash
python3 infra/deploy.py plan --config infra/target.local.json
python3 infra/deploy.py preflight --config infra/target.local.json
```

`plan` remains offline. `preflight` contacts only the configured target: exact provider states/policies, group existence/metadata, inventory and relevant subscription/group locks. It performs no cloud writes, local Docker operation or resource-state creation. Existing mode rejects a managed group, applicable lock, or nonempty inventory. Initial application must also verify the unique budget name is not already present. Providers marked RegistrationFree are accepted without unnecessary registration.

Required namespaces are `Microsoft.App`, `Microsoft.ContainerRegistry`, `Microsoft.Storage`, `Microsoft.Web`, `Microsoft.ManagedIdentity`, `Microsoft.OperationalInsights`, `Microsoft.Insights`, `Microsoft.Consumption`, and `Microsoft.Authorization`. Default deployment stops before writes if a required provider is not ready; it never silently registers it. If the host separately approves the exact missing namespaces at subscription scope:

```bash
python3 infra/deploy.py register-providers --config infra/target.local.json
python3 infra/deploy.py register-providers --config infra/target.local.json --state .deployment_state.json --apply
```

Without `--apply`, this is an offline preview. The explicit apply stage records original provider states and its bounded intended registration set in private `.deployment_state.json.providers.json` **before** registration. It registers only those required namespaces, waits/readbacks readiness and retains failures. Retries do not expand the original set if another namespace's readiness changes. Never unregister subscription providers during project cleanup; other resources may depend on them.

The program queries provider namespaces directly and normalizes returned states/policies; a differently cased provider name in a list is not treated as proof that it is missing. An unknown/failed provider or lock read blocks mutation rather than implying permission/readiness.

## Deploy, recover and inspect

After explicit target/financial approval, appropriate permissions, passing app checks and resolved provider readiness:

```bash
python3 infra/deploy.py deploy --config infra/target.local.json --state .deployment_state.json
python3 infra/deploy.py deploy --config infra/target.local.json --state .deployment_state.json --apply
```

The first command is still offline. The apply command creates:

| Resource | Configuration/purpose |
| --- | --- |
| New group, only in new mode | Tagged ownership boundary; existing_empty never creates, retags, relocates or deletes the selected group |
| Per-run budget | Exact group scope, unique run name, one actual 80% recipient notification; currency readback gate before other resources |
| Separate web/worker identities | User-assigned, scoped runtime permissions |
| App Storage | StorageV2/Standard_LRS, HTTPS/TLS1.2, public blob/Shared Key disabled; booking Table and app/poison/terminal queues |
| Host Storage | Separate private StorageV2/Standard_LRS account for Function host coordination and deployment package |
| Own ACR Basic | Admin credentials disabled; run-specific own image and managed-identity pull |
| Workspace/Application Insights | Thirty-day log retention, Function traces and Container Apps diagnostics; ingestion can cost money |
| Container Apps environment/web | 0.5 vCPU/1GiB, one process, min0/max2, HTTP scale threshold20; private-to-production HTTPS bootstrap |
| Explicit Flex plan/site | Named and tagged ARM serverfarm FC1/FlexConsumption/reserved Linux plus named Function site; Python 3.12,512MiB,maximum1 per independently scaling function group,no always-ready instance |

All taggable child resources receive `project` and `booking-deployment` at creation. The Function plan is explicitly created and referenced, rather than allowing CLI to generate an untracked implicit plan. Budgets, roles and diagnostic settings have run-unique names/IDs. No inventory-wide tagging adopts whatever happens to be in the group.

The web app first starts with internal ingress and explicit Azure storage in development mode. Its future external FQDN is derived from the returned environment domain (internal app names include `.internal.`). A second revision installs production mode/canonical HTTPS origin/secure cookies while still internal; only then is external HTTPS ingress enabled with allowInsecure=false. Probes carry canonical Host. Uvicorn ignores forwarded headers, uses one process and a connection limit 50. The app's own body/password/session/CSRF limits remain active. Per-client limiting behind the proxy is conservative; client-specific edge controls remain a future production hardening item.

The provisioning label is `DEPLOYED_UNVERIFIED`. The script cannot substitute for actual browser/reservation/trigger/cost evidence.

Recovery state is ignored `.deployment_state.json`, mode 0600 and atomically replaced, with a process lock. In existing mode it snapshots exact original ID/location/tags/managedBy, empty inventory/locks and pre-existing budget IDs **before any write**. The original user group remains untouched. State retains a per-run resource manifest and explicit dependency creation order (independent of JSON key order), exact IDs/API versions, creation/update intent and status, source identity and artifact identities. Each mutation's intent is persisted first.

On a lost response, resume reconciles an exact pending resource only after verifying this run's current tags/identity or its declared untaggable ownership contract. A resource that already exists at a never-created intent is a collision and is not retagged/adopted. Changed app source, builder, target/config, group metadata or ownership stops recovery. Restore the approved original config/state/source to resume, or use those original inputs for guarded cleanup. Do not fabricate state, retag unrelated resources, or run two different state files against the same planned names concurrently.

## Linux image publication and credential isolation

Microsoft currently warns that ACR Task runs funded by Azure free credits are temporarily paused. Choose `image_build=local` for Students unless remote Tasks eligibility has been explicitly verified; failure never changes the offer/subscription/region/builder automatically. [Official restriction](https://learn.microsoft.com/en-us/azure/container-registry/container-registry-tasks-overview)

Local mode resolves a local Unix Docker endpoint and requires a Linux engine **before any Azure call or resource mutation**. ARM workstations need working AMD64 emulation/build support. Remote/TLS Docker engines are outside this mode. The build uses the exact project context/Dockerfile:

```text
docker build --platform linux/amd64 --file src/web/Dockerfile --tag <own-login-server>/campus-booking:<run-tag> .
```

It inspects the built platform before requesting any registry token. Then apply-only `az acr login --name <own-acr> --expose-token` uses the existing Azure session. The actual login server is read/validated from the owned registry, including supported domain-label hashes. A private mode 0700 temporary Docker directory under ignored `.cache/deployment/<run-id>/` contains a mode 0600 config. An empty owned-registry auth entry prevents native-store auto-discovery before build; the token is placed only in that scoped auth entry before push. Helpers/stores stay empty. No Docker login/keychain update is performed. Unrelated Docker config is untouched; only its CLI plugin directory may be referenced. Context, remote builder, TLS and auth overrides are removed from the child environment while preserving the verified local Unix endpoint.

Tokens never enter command arguments, environment, logs, package, or durable state. Raw CLI/Docker diagnostics are captured and not printed. Temporary auth configuration is removed on success/ordinary errors. A hard kill/power loss cannot execute cleanup: privately remove any `docker-auth-*` directory under the exact run's ignored cache before resuming, and never commit/copy it. Local run-specific images may remain for diagnosis; unrelated images/credentials are not removed.

Explicit `image_build=acr` uses remote `az acr build --platform linux/amd64` with the same own registry/tag/Dockerfile/context and performs no local Docker/login action. Failed build/push/registration retains its checkpoint and stops without fallback.

## Runtime identities/settings

| Principal | Role | Scope |
| --- | --- | --- |
| Web | AcrPull | Own non-ABAC ACR |
| Web | Storage Table Data Contributor | Single booking Table |
| Worker | Storage Table Data Contributor | Single booking Table |
| Worker | Storage Queue Data Contributor | Each app/poison/terminal-quarantine Queue individually |
| Worker | Storage Blob Data Owner | Separate dedicated host Storage account |

Role IDs are run-unique and exact principal/definition/scope intent is retained. The worker combines dispatcher/consumer/poison responsibilities, so its queue grants cover their union. The terminal poison-poison queue has no consumer; malformed poison envelopes can be quarantined without account-wide queue creation. Inspect potentially private raw quarantine content only as an authorized operator.

Host BlobOwner is the timer/default-host requirement; unrelated Blob-trigger management/host-queue grants are absent. Host table diagnostic rights are not enabled; normal traces go to Application Insights. Runtime-generated contents inside a manifest-owned dedicated parent belong to that parent's project lifecycle. Independently added top-level group resources remain outside the manifest.

Web uses AZURE_CLIENT_ID, HTTPS Table endpoint/name, canonical PUBLIC_ORIGIN and explicit production mode. Functions use the same Table settings, Queue endpoint/names, identity-based AzureWebJobsStorage and BookingQueue prefix settings. Flex runtime/version/deployment storage are ARM functionAppConfig properties; deprecated runtime, LinuxFxVersion, alwaysOn, run-from-package and Oryx app settings are omitted. Shared booking_app is packaged at artifact root. No account keys/runtime connection strings are retrieved or committed. Application Insights' connection string enters encrypted hosted settings and is not dumped to evidence; authenticated telemetry-only identity ingestion is a future option.

## Guarded cleanup

```bash
python3 infra/deploy.py destroy --config infra/target.local.json --state .deployment_state.json
python3 infra/deploy.py destroy --config infra/target.local.json --state .deployment_state.json --apply
```

Preview is offline. Apply requires original matching schema 2 state/config and authorization. It checks exact group metadata/locks and validates **all** present manifest deletion candidates before any DELETE: current project/run markers for taggable resources, exact principal/role for assignments, original budget signature, and owned-parent lineage for untaggable children. It does not adopt never-created collisions or delete from a broad tag/resource search.

Deletion proceeds in persisted reverse dependency order. Exact deletion intent is saved first; each exact ID must subsequently return recognized resource-not-found. A permission/transport error is not absence. Unverified deletion retains recovery state for retry. Unknown later resources, budgets and group-scoped roles are not touched.

In **existing_empty mode, the original resource group is always preserved**, with its location/tags unchanged; no group deletion, retagging, tag restoration, or relocation occurs. Successful child removal returns `RESOURCES_REMOVED_GROUP_PRESERVED`. In new mode, a group created by this run is deleted only after fresh inventory shows no remaining resources, budgets, or scoped roles. If another item was added, it and the group remain preserved. Provider registrations are never undone. State and redacted evidence remain available after cleanup; actual Cost Management figures may lag.

## Actual Azure verification still required

```bash
python3 infra/deploy.py verify --config infra/target.local.json --state .deployment_state.json
```

Unlike plan, this read-only action contacts Azure/public app. It checks group ownership/baseline, ready own-image revision, HTTPS ingress, registered Function names, health/readiness and image digest. These are infrastructure observations, not proof of a real queue-trigger event or reservation persistence.

Before P2.1 completion another teammate must deploy from a fresh clone, prove own-ACR managed pull, book/share/exclude/cancel both fictional room modes through the public app, restart a revision and contend from separate replicas, observe real timer→Queue→Function simulated receipts/poison/recovery, inspect managed state/scoped roles/tags/budget currency, recover an interrupted run, and verify cleanup preserves the existing group/unrelated items. Capture actual spend/credit and deployed workload invariants separately. No school account or real booking is needed. Record only fictional data and redact identifiers/recipients/settings in public evidence.

## Local verification and sources

```bash
.venv312/bin/python -m pytest tests/test_infra.py --basetemp=.cache/pytest-infra-existing
bash -n infra/deploy.sh
python3 -m py_compile infra/deploy.py
python3 infra/deploy.py plan
```

See [original automation evidence](../docs/evidence/P2_AUTOMATION.md), [image publication follow-up](../docs/evidence/P2_IMAGE_PUBLICATION_PREP.md), and [existing-group follow-up](../docs/evidence/P2_EXISTING_GROUP_PREP.md). Their tests use explicit ARM/Docker doubles, not cloud deployment proof.

This project's automation was authored from the brief and official references, checked 30 November 2026: [provider registration and scope permissions](https://learn.microsoft.com/en-us/azure/azure-resource-manager/management/resource-providers-and-types), [locks/inheritance](https://learn.microsoft.com/en-us/azure/azure-resource-manager/management/lock-resources), [Flex IaC](https://learn.microsoft.com/en-us/azure/azure-functions/functions-infrastructure-as-code), [site ARM schema](https://learn.microsoft.com/en-us/azure/templates/microsoft.web/2024-04-01/sites), [plan ARM schema](https://learn.microsoft.com/en-us/azure/templates/microsoft.web/2024-04-01/serverfarms), [host/trigger identity roles](https://learn.microsoft.com/en-us/azure/azure-functions/manage-connections?tabs=identity), [Flex deprecations](https://learn.microsoft.com/en-us/azure/azure-functions/functions-app-settings#flex-consumption-plan-deprecations), [ACR managed pull](https://learn.microsoft.com/en-us/azure/container-apps/managed-identity-image-pull), [hostname behavior](https://learn.microsoft.com/en-us/azure/container-apps/connect-apps), and [budget API/readback fields](https://learn.microsoft.com/en-us/rest/api/consumption/budgets/create-or-update?view=rest-consumption-2024-08-01). Actual target permissions, response shapes, regional limits and the full cloud graph remain verification gates.

The environment uses an explicit ARM2026-07-01 `WorkloadProfiles` request with only the Consumption profile and Azure Monitor logging. This avoids implicit Express mode from older CLI requests. Readiness, mode, profile, logging and absence of a custom subnet are checked before child resources. Function settings explicitly retain successful Host.Results telemetry. These compatibility changes preserve ownership and cleanup gates.

The exact default Smart Detection action group is explicitly created disabled, without receivers, and with project/run tags before Insights. It has its own write-ahead manifest entry and is removed after the component. Readbacks reject receiver/enabled/configuration drift. Preserve any unknown or unowned resource and inspect its provenance; do not broadly retag group inventory. [First-run generated-resource lesson](../docs/evidence/AZURE_GENERATED_MONITORING_ATTRIBUTION.json).
