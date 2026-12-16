# P2.1 existing-group and budget safety preparation

Recorded 30 November 2026. This follow-up supersedes the former new-group-only preparation. Owned changes: `infra/**`, `tests/test_infra.py`, and this evidence. The lead owns the private target, approval conversation, report/checklist/AI record and actual Azure actions. No application/runtime source, Dockerfile, dependency pins, school services, or private target inputs were changed by this assignment.

## Input and authorization boundary

The user selected an existing Students resource group and Spain Central resources. The lead's separately recorded read-only Azure observations found that exact group empty and unmanaged, with no relevant locks/budgets, while its original metadata location was West Europe and original tags were null. That does not authorize retagging/deleting the user's group. The lead also identified required unregistered providers. These are **lead observations**, not cloud commands run by this specialist.

The user clarified that the outer allowance concerns a short demo deployment **through teardown**, not standing monthly hosting, and reported sufficient euro-denominated credit. Actual billing currency/recipient/final concrete authorization remain approval/readback gates. No exact credit balance, real subscription/tenant identifier, or recipient is reproduced here. A stricter internal operating limit can provide headroom below the outer allowance; the monthly alert remains a separate mechanism and is not a cap.

All implementation checks below were offline. No actual Azure account/resource/provider/credential command, budget creation, registration, cloud write, Docker operation, or real registry publication was performed by this assignment. The private proposed target remains authorization=false until the lead receives explicit approval.

## Interface changes

`resource_group_mode` is now required, with `new` in the deliberately incomplete [example](../../infra/target.example.json):

- `new`: existing groups cannot be adopted. The run creates and owns a new group. Cleanup removes that group only after its own manifest is deleted and a fresh resource/budget/scoped-role inventory is empty; unknown later additions preserve both themselves and the group.
- `existing_empty`: the selected group must already exist, be unmanaged/unlocked and have an empty resource inventory before first write. The run snapshots exact ID/location/original tags/managedBy, empty inventory/lock result, and existing budget IDs into private recovery state. It checks its unique proposed budget name for collision before writes. The group itself is **never** created, retagged, relocated, restored or deleted. West Europe group metadata does not change the explicitly configured Spain Central resource locations.

`checked_target(..., require_authorization=False)` supports a complete proposed config for offline `plan` and explicit read-only `preflight`. Every mutating apply action still requires authorization=true before invoking any external command. `plan` now distinguishes group mode, pending approval, the internal total-demo allowance, the monthly alert, one Actual 80% notification, private recipient and mandatory currency readback.

New commands:

```bash
python3 infra/deploy.py preflight --config infra/target.local.json
python3 infra/deploy.py register-providers --config infra/target.local.json
python3 infra/deploy.py register-providers --config infra/target.local.json --state .deployment_state.json --apply
```

`preflight` is read-only and checks exact provider registration/policy plus group metadata/inventory/locks. `register-providers` is offline without apply. Its apply stage is deliberately separate from deployment, requires the named approved subscription target and authorization, and registers only missing required namespaces. A private provider journal retains original readiness, its bounded intended set, current intent and completion **before** registration. Retries cannot silently expand the original set. RegistrationFree providers and case-normalized states are handled without unnecessary registration. Project cleanup never unregisters subscription providers.

## Budget-only first write and currency gate

The first project child write is a run-unique group budget, with only the requested actual-spend 80% notification. The unrequested forecast notification was removed. After PUT, the program GETs that exact owned budget and requires `properties.currentSpend.unit == budget_currency` **before** creating identities, Storage, ACR, monitoring or apps. Missing, null or mismatched currentSpend/unit fails closed with budget-only recovery. No inference is made from credit denomination or empty previous cost/budget API results.

The original target/state can clean that run's budget without deleting the user group. A corrected currency/config is a new reviewed target; fingerprints cannot be silently rewritten to adopt another run. Recipient/signature information is checked without recording the full recipient in recovery metadata. Budget payloads remain private mode 0600 inputs under ignored cache. Budget data is monitoring evidence, not a real-time spending cap or final actual-spend report.

## Resource manifest, ownership and recovery

Schema 2 recovery now records exact resource creation intents/IDs/API versions and an explicit persisted `creation_order`, before each mutation. The order is separate from JSON key order; a focused cleanup regression caught and fixed reliance on map insertion order after sorted JSON serialization.

Taggable project children receive project/run markers at creation. There is **no inventory-wide tagging sweep**. A pending-create resource is reconciled only if its exact identity and current ownership match this run. A pre-existing object at a never-created intent is a collision and is not adopted, retagged, updated or deleted. Changed config/builder/source, managed group relationship, metadata, locks or ownership stops recovery.

Budgets, role assignments and diagnostics use run-unique names/IDs. Untaggable role assignments retain exact principal/definition/scope and owned-parent lineage; budget ownership includes its run-unique identity and original amount/period/recipient notification signature. Table/Queue/container children inherit their verified dedicated parent's ownership. Runtime-generated contents within those project-created dedicated parents belong to their lifecycle; independently added top-level group resources remain outside the manifest.

The Flex plan is explicitly named/tagged ARM `Microsoft.Web/serverfarms` FC1/FlexConsumption/reserved Linux. Its named/tagged Function site references that plan and the assigned worker identity, with Python 3.12,512MiB,max1 and identity-based deployment Blob container in functionAppConfig. This removes the former CLI's implicit generated-plan dependency. Deprecated runtime/LinuxFxVersion/alwaysOn/run-from-package/Oryx settings are absent. Local/ACR image publication and private-to-production web bootstrap preserve their earlier guarded contracts.

Cleanup first validates **all** present deletion candidates, including current project/run markers, exact roles, budget signature and parent ownership, before any DELETE. It then deletes exact manifest IDs in persisted reverse dependency order, records each deletion intent, and requires recognized resource-not-found afterward. Permission/transport failures are not treated as absence. Failures retain state. Unknown resources/budgets/group roles added later survive; existing groups always survive unchanged. Missing/lost/invalid state cannot be fabricated from cloud inventory.

## Actual checks

Working directory: `Final_Project/`. Python: project `.venv312`, Python 3.12.16.

```bash
.venv312/bin/python -m pytest tests/test_infra.py --basetemp=.cache/pytest-infra-existing
bash -n infra/deploy.sh
.venv312/bin/python -m py_compile infra/deploy.py
.venv312/bin/python infra/deploy.py plan
```

Actual final focused result: **71 passed in 1.21s**, no skips/warnings. Shell/Python syntax checks exited0; default plan remained offline. The suite extends the prior 43 image/authorization/ownership gates with 28 existing-group/provider/currency/cleanup cases. The Azure double maintains concrete resource metadata and mutation effects, so resume/delete checks inspect actual test-state transitions rather than unconditional success returns.

New acceptance cases prove: nonempty-group refusal; original null/custom group tags/location preserved before first write and after cleanup; resource locations independent from metadata location; budget-only missing/null/mismatched-currency stops; budget-name collision refusal; no group retagging; no broad tagging; exact manifest intent before writes; pending-create matching versus changed owner; no adoption of a later planned-name collision; budget recipient/role principal/parent marker drift blocking every DELETE; persisted dependency order; unknown later resources/budgets/roles left intact in both modes; explicit Flex plan/site configuration; target/inherited locks and managedBy refusal; provider readiness failures without automatic registration; original/bounded registration journals and no expansion/unregister; no subprocess for unapproved apply; reviewable false-authorization plan/preflight; and 404 versus denied-read deletion semantics.

Existing protections remain covered: no silent storage/target/builder fallback, private Docker credentials, Linux/amd64 publication, source/config fingerprints, honest interrupted checkpoints, scoped identities, canonical web probes, complete deterministic Function artifact and no secret diagnostic disclosure. These are **test doubles/local preparation**, not ARM live validation, actual resource deletion or P2 completion.

## Independent review and remaining gates

The cloud/event specialist independently reviewed the manifest, pending-create reconciliation, creation_order, parent/role/budget drift checks, group-preserving cleanup, explicit Flex fields and provider provenance. It independently ran the 70-case revision under Python 3.12 with exit0/no skips and found no remaining material local source issue; [review](P2_TARGET_SAFETY_REVIEW.md). The final additional case treats an explicitly null currentSpend object as a controlled missing-currency failure. This is agent review, not teammate Azure execution.

The lead must review the concrete pending plan and obtain required financial/recipient/provider authorization before any apply. Actual budget currency readback, required provider registration permission, regional resource creation, own ACR publication/managed pull, Table/Queue persistence, timer/queue/poison invocation, interrupt/recover, actual spend and verified manifest cleanup remain unverified cloud gates. The existing user group must remain unchanged after the demonstration. P2 and the overall goal remain incomplete.

Current official sources consulted: [provider registration/scope permissions](https://learn.microsoft.com/en-us/azure/azure-resource-manager/management/resource-providers-and-types), [lock inheritance](https://learn.microsoft.com/en-us/azure/azure-resource-manager/management/lock-resources), [provider RegistrationFree schema](https://learn.microsoft.com/en-us/rest/api/resources/providers/list), [Flex IaC](https://learn.microsoft.com/en-us/azure/azure-functions/functions-infrastructure-as-code), [site ARM schema](https://learn.microsoft.com/en-us/azure/templates/microsoft.web/2024-04-01/sites), [plan ARM schema](https://learn.microsoft.com/en-us/azure/templates/microsoft.web/2024-04-01/serverfarms), and [budget response fields](https://learn.microsoft.com/en-us/rest/api/consumption/budgets/create-or-update?view=rest-consumption-2024-08-01). Checked 30 November 2026; current live policy/API/runtime behavior must still be observed in the approved target.
