# Demo deployment proposal

Historical proposal, subsequently approved and superseded by the [current decisions](PROJECT_DECISIONS.md#demo-deployment-boundary) and [execution checkpoint](evidence/DEVELOPMENT_CHECKPOINT.md). Preserve the original proposal below as history; its pending-approval/provider wording is not a new approval request.

Prepared 30 November 2026 for the user-supplied Students subscription and existing `rg-p2-student-dev`. This is a short **demo deployment, verification and teardown**, within the user's **USD 10 total allowance**. It is not standing monthly hosting authorization. Full account/recipient details remain private in excluded `infra/target.local.json`; authorization is still false while the final proposal is reviewed.

## Target and scope

- Deploy resources in **Spain Central**. The empty group's metadata is in West Europe; this does not change the selected resource region.
- Preserve the existing group, its metadata and tags. Create a named, tagged set of project child resources and a run-specific budget; cleanup deletes only that run's verified manifest entries.
- Explicitly register the seven required service providers in the supplied subscription before deployment. This enables APIs and is separate from billable resource creation; provider registrations are not automatically removed on cleanup because other projects could use them.
- Use own ACR Basic, a local Linux/amd64 image build/push, Container Apps, managed Tables/Queues, Linux/Python 3.12 Flex Functions, scoped identities and monitoring. No school connector or real room inventory.
- Run the main booking/search/cancellation/persistence and actual timer/Queue paths, capture redacted evidence and a deployed backup journey, then remove this run's billable resources. The existing group remains.

## Spending and alert proposal

The user reported sufficient remaining EUR credit and approximately a year remaining. Exact personal balance is retained privately. This is a user report, not an API audit of credit or a precise expiry date.

[Spain Central pricing](evidence/P2_SPAINCENTRAL_COST_PREFLIGHT.md) gives a **USD 2.21** planned short demo scenario (six aggregate active replica-hours in a window up to 24 hours). The compute sensitivity is **USD 5.39** if two web replicas remain fully active for that entire window while the other assumed quantities remain fixed. Both include a USD 1 unpriced reserve and two ACR day charges. They are estimates, not upper bounds; logs, retries, transfer and billing delay can change actual cost. The operational intent is to finish and tear down in this execution session rather than leave resources for 24 hours.

The proposed **internal EUR 8 allowance and budget amount** is stricter than the outer USD 10 demo allowance at the [ECB reference](evidence/ECB_DEMO_BUDGET_REFERENCE.json) of 27 November: EUR 1 = USD 1.0957, so EUR 8 ≈ USD 8.77. Its **80% alert is EUR 6.40**, approximately USD 7.01, earlier than the original proposed USD 8 alert. This reference is not an invoice conversion guarantee. The configured monthly budget is only a supplementary Azure alert during the demo; it does not enforce the total allowance or stop resources.

The proposed alert destination is the student address supplied by the user, pending final confirmation. The automation creates/reads back its own nonbillable budget **before billable resources**, and stops if Azure's returned currency is absent or differs from EUR. It will not interpret an empty Cost Management response as proof of currency or zero spend. A mismatch requires correcting the proposal rather than silently changing currency or increasing spending.

## Evidence and cleanup

Read-only preflight confirmed the subscription is enabled, the exact group is empty/unmanaged/unlocked with no existing budget, and Spain Central is listed for Container Apps and Flex. Regional listings do not prove quota or policy acceptance. Seven providers are unregistered. No Azure resource, budget, role or registration has been changed during preflight.

Before apply, locally verify existing-group ownership/recovery/currency/provider gates and retain the resolved plan. The deployment keeps private recovery state before writes, checks exact run ownership and rejects unrelated resource collisions. A failed run retains state for recovery/cleanup. Do not discard it until deletion is verified.

The final approval should cover this demo-only allowance, the supplied alert recipient, seven provider registrations and the named child-resource lifecycle. Preserve privacy: no private target input, student address, account identifiers, token or raw app-settings dump enters public evidence. Keep [the checklist](../tasks/todo.md) and [checkpoint](evidence/DEVELOPMENT_CHECKPOINT.md) accurate: live Azure gates remain open until actually observed, and human team/rehearsal gates cannot be claimed by an agent.
