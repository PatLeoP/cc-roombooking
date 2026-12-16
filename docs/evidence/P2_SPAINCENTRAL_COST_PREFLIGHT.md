# P2 Spain Central cost preflight

Prepared **30 November 2026** by the cost/reliability specialist. Scope: public price research and arithmetic only. The user supplied a Students subscription, existing project group `rg-p2-student-dev`, and policy-permitted `spaincentral`; the clarified proposed allowance is **USD 10 total for one demo deployment through teardown**, rather than authorization for ongoing monthly hosting. The user has reported remaining credit and an approximate validity period privately; the exact balance/expiry are not published here. Native billing/budget currency, recipient and final target/readback gates still need confirmation. No subscription IDs, tenant identifiers or alert email are repeated in this public evidence.

**Recommendation:** prepare a **single deployment lasting at most 24 hours**, with prompt cleanup after cloud evidence/recording, rather than committing to a continuously available month. The priced 24-hour scenario is about **$2.21 gross**, or **$5.39** if the two permitted web replicas remained fully active for the entire 24 hours, under the stated non-compute assumptions. The fuller **monthly comparison** is **$14.10 gross**; it is not the lifecycle being authorized and does not block this short demo proposal. These are estimates, not ceilings; a budget/80% alert cannot hard-stop spending. This research does not authorize provisioning or configuring notifications.

## Actual public-source retrieval

Two unauthenticated HTTPS GETs to the [Azure Retail Prices API](https://prices.azure.com/api/retail/prices) succeeded on 30 November 2026. Both used `currencyCode=USD`, `armRegionName eq 'spaincentral'` and `priceType eq 'Consumption'`. The compute/registry/logs query returned 51 records and the narrowed Storage query returned 21; both had `NextPageLink: null`. GPU, dedicated, idle, legacy Queue and higher-storage-tier rates were not substituted for the applicable active/SKU meters. No Azure CLI, account credentials, emails, resource operations or provisioning were used by this specialist. API price presence does **not** establish subscription policy, quota, offer eligibility or regional service availability; the lead's account preflight covers those separately.

[Official API documentation](https://learn.microsoft.com/en-us/rest/api/cost-management/retail-prices/azure-retail-prices) describes the unauthenticated endpoint, units, tier thresholds and pagination. Rates are retail USD, not a Students invoice or currency/tax quote. Effective dates below are meter dates; they differ from retrieval date.

| Product/SKU and meter | Retrieved paid rate USD | Unit | Effective date | Meter ID |
| --- | ---: | --- | --- | --- |
| ACA Standard vCPU Active Usage | 0.000034 | vCPU-second | 2024-02-01 | `0eac9400-b3dd-53de-bb30-45c8092eaa8d` |
| ACA Standard Memory Active Usage | 0.000004 | GiB-second | 2024-02-01 | `5769c54d-3009-5681-a064-c39ee4e45e0c` |
| ACA Standard Requests | 0.40 | million requests | 2024-02-01 | `5e1bdd1f-1baa-5d9f-b88e-2c8a743e4e3e` |
| ACR Basic Registry Unit | 0.1666 | day | 2024-02-01 | `5c9e7a65-5784-494c-9718-7749d4075dd9` |
| Flex Consumption / On Demand Execution Time | 0.000026 | GB-second | 2025-07-01 | `870274ff-390e-5c9a-aa8f-8147bcc8d69d` |
| Flex Consumption / On Demand Total Executions | 0.000004 | 10 executions | 2025-07-01 | `b0b79568-e95b-5f21-9109-50a8b8612ea6` |
| Tables Standard LRS Data Stored | 0.045 | GB-month | 2024-02-01 | `d4b7f4b3-757e-59de-ace0-50ce50ef9621` |
| Tables Standard LRS Read Operations | 0.00036 | 10,000 operations | 2024-02-01 | `020387dd-2445-528e-bda8-64093c12500e` |
| Tables Standard LRS Write Operations | 0.00036 | 10,000 operations | 2024-02-01 | `b680a795-f56a-53a0-87d1-2a0d5d945fc8` |
| Tables Standard LRS Batch Write Operations | 0.00036 | 10,000 operations | 2024-02-01 | `baab90f1-05bf-5339-b58c-b49b0de09c44` |
| Tables Standard LRS Scan Operations | 0.00036 | 10,000 operations | 2024-02-01 | `48e8c347-b6b8-568d-9e7f-04a5cc4c345d` |
| Queues v2 Standard LRS Data Stored | 0.045 | GB-month | 2024-02-01 | `07a75a80-d992-5121-a280-d10b02575efc` |
| Queues v2 Standard LRS Class 1 Operations | 0.004 | 10,000 operations | 2024-02-01 | `1dbaa846-6bb6-577e-ba57-906607f80c1c` |
| Queues v2 Standard LRS Class 2 Operations | 0.004 | 10,000 operations | 2024-02-01 | `82a4253d-0483-54a8-89f8-3247ea5f1317` |
| General Block Blob v2 Hot LRS Data Stored, first tier | 0.0184 | GB-month | 2024-02-01 | `cc820296-b658-5a8c-80e4-578da30422b7` |
| General Block Blob v2 Hot LRS Write Operations | 0.053 | 10,000 operations | 2024-02-01 | `72305284-b9f7-538a-8634-49add835cd20` |
| General Block Blob v2 Hot Read Operations | 0.004 | 10,000 operations | 2024-02-01 | `20c80427-c8a1-56bb-9b59-32e9be601133` |
| Log Analytics Analytics Logs Data Ingestion, paid tier | 2.99 | GB | 2024-02-01 | `5c9dd944-1840-5334-b189-4db4c39ec313` |

The API also returned ACR Tasks paid CPU time at $0.0001/second after a zero-priced tier, and excess registry data at $0.10/GB-month. **Neither is included**: the prepared default builds Linux/amd64 locally and pushes to own ACR; one retained application image is assumed below Basic's included **10 GiB**. Do not enable remote Tasks or accumulate large image histories without repricing. Local Docker build CPU is not Azure Tasks usage. [ACR SKU inclusions](https://learn.microsoft.com/en-us/azure/container-registry/container-registry-skus), [local publication preparation](P2_IMAGE_PUBLICATION_PREP.md)

A reproducible API query, with no account sign-in:

```python
import json, urllib.parse, urllib.request
query = "armRegionName eq 'spaincentral' and priceType eq 'Consumption' and serviceName eq 'Azure Container Apps'"
url = 'https://prices.azure.com/api/retail/prices?' + urllib.parse.urlencode({'$filter': query, 'currencyCode': 'USD'})
with urllib.request.urlopen(url, timeout=30) as response:
    page = json.load(response)
print([(item['meterName'], item['unitPrice'], item['unitOfMeasure'], item['tierMinimumUnits'])
       for item in page['Items'] if item['skuName'] == 'Standard'])
print(page.get('NextPageLink'))
```

The original queries combined ACA/Functions/ACR/Log Analytics service filters, and restricted Storage to `Tables/Standard LRS`, `Queues v2/Standard LRS` and `General Block Blob v2/Hot LRS`. Follow pagination if later responses include a continuation URL.

## Scenario A: one short development/demo deployment

**Proposed operational window: no more than 24 hours from the first billable resource creation, then remove only the deployment's owned resources and verify removal.** The existing user-created group must be preserved unless the lead has separately verified/authorized its complete ownership and cleanup; this document does not authorize deleting the group or pre-existing resources.

Quantities are assumptions, not observations: six aggregate active web replica-hours at 0.5 vCPU/1 GiB; 5,000 HTTP requests; **two charged ACR days** to allow crossing a billing-day boundary; 1,440 timer plus 200 consumer invocations, each one billed second at 0.5 GB; 0.05 GB Tables, 0.01 GB Queues, 1 GB host/deployment Blobs retained for 1/30 month; 100,000 Table operations; 100,000 Queue operations; 10,000 Blob writes and 10,000 reads; 0.1 GB logs. All storage and host/queue polling estimates need validation from real usage. A $1 reserve is an **assumed allowance** for residual transfer/other operations/boot or rollout variance, not a retrieved tariff or guaranteed bound.

| Component | Formula | Gross USD |
| --- | --- | ---: |
| ACA active compute + requests | `6*3600*(0.5*0.000034+1*0.000004)+5000/1e6*0.4` | 0.455600 |
| ACR Basic | `2*0.1666` | 0.333200 |
| Flex time + executions | `1640*0.5*1*0.000026+1640/10*0.000004` | 0.021976 |
| Tables data + operations | `0.05/30*0.045+100000/10000*0.00036` | 0.003675 |
| Queues v2 data + operations | `0.01/30*0.045+100000/10000*0.004` | 0.040015 |
| Host/deployment Blobs + operations | `1/30*0.0184+10000/10000*0.053+10000/10000*0.004` | 0.057613 |
| Logs | `0.1*2.99` | 0.299000 |
| Unpriced residual/transfer/variance reserve | explicit assumption | 1.000000 |
| **Total before any grants/tax** | unrounded sum | **2.211079 ≈ $2.21** |

The web active-time assumption is the largest variable under direct control. With min0/max2, **two web replicas fully active for 24 hours** instead of the planned six aggregate hours changes the total to **$5.386279 ≈ $5.39**, holding every other assumed quantity fixed. It does not bound logs, requests, queue loops, extra revisions, Function execution duration, residual resources or transfer. With 48 hours/two always-active replicas, the same low other-use assumptions would leave far less headroom; a month of two continuously active replicas costs about `$0.0756*1440 = $108.864` for ACA compute alone before grants. Thus $10 cannot support arbitrary public activity or indefinite uptime.

Use the $2.21 figure for a small planned session and the $5.39 figure as a **compute sensitivity**, not a financial guarantee. Actual cost may exceed either. If current project spend or remaining credit makes the margin insufficient, do not create resources until the host chooses a smaller window or a revised boundary.

## Scenario B: monthly comparison only, outside the demo authorization

Repricing the [earlier West Europe monthly scenario](../COST_RELIABILITY_SCALE.md) for Spain Central uses 60 aggregate active replica-hours, 100,000 requests, 49,200 Function invocations at 0.5 GB/one second, 1 GB Tables/1,000,000 operations, 0.1 GB Queues/500,000 operations, 2 GB Blobs/10,000 writes, 0.5 GB logs, 30 ACR days and the same $2 residual allowance:

| Component | Gross USD/month |
| --- | ---: |
| ACA | 4.57600 |
| ACR | 4.99800 |
| Flex | 0.65928 |
| Tables | 0.08100 |
| Queues | 0.20450 |
| Blobs | 0.08980 |
| Logs | 1.49500 |
| Explicit residual allowance | 2.00000 |
| **Total** | **14.10358** |

This monthly comparison exceeds $10, but **the user’s cap applies to the entire short demo lifecycle, not a month of hosting**. It therefore does not by itself block Scenario A. Spain Central differs from the prior scenario in ACA request and Blob rates; do not simply relabel the old $14.12 as Spain pricing. If all assumed ACA/Flex/Monitor grants were both applicable and unconsumed, this arithmetic would fall to **$7.37330**. That conditional result **must not be the authorization basis** while Students/grant eligibility and shared usage are unknown.

For a narrower retained monthly dev scenario, assume 20 aggregate active web replica-hours, 10,000 requests, 44,200 one-second/0.5-GB Function executions, 30 ACR days, 0.1 GB Tables/1 million operations, 0.01 GB Queues/100,000 operations, 1 GB Blobs/10,000 writes/100,000 reads, 0.25 GB logs and a $1 residual allowance. Gross arithmetic is **$9.04613**. This leaves less than $1 for estimation error, tax/currency effects and overrun, so it is a fragile monthly plan rather than a guaranteed fit. The 24-hour evidence/demo window is preferable until actual usage is known.

## Grants, costs that continue, and operational controls

- Keep ACA Consumption at **min0**, with no dedicated profile/private endpoint/planned-maintenance feature. The published monthly subscription allowances are 180,000 vCPU-seconds, 360,000 GiB-seconds and two million requests, but this preflight prices paid usage conservatively and does not presume availability. New feature meters need new cost lines. [ACA billing](https://learn.microsoft.com/en-us/azure/container-apps/billing), [ACA pricing applicability](https://azure.microsoft.com/en-us/pricing/details/container-apps/)
- Keep Flex at 512 MB/no always-ready instances. Its published on-demand grants are 100,000 GB-seconds and 250,000 executions, but the pricing footnote limits them to eligible paid consumption subscriptions. Do not assume Students qualifies. Its instance maximum is per function scale group; it is not an app-wide or financial cap. One-second minimum billing and a timer that scans growing history mean idle web traffic does not imply zero worker cost. [Functions prices](https://azure.microsoft.com/en-us/pricing/details/functions/), [Flex billing/scaling](https://learn.microsoft.com/en-us/azure/azure-functions/flex-consumption-plan)
- ACR continues accruing its daily registry charge while retained, even with no running web app. Function timer/host storage, queue polling and retained monitoring/storage can continue after web scale-to-zero. Stopping only the web component does not complete cleanup.
- Reduce telemetry volume with restrained log levels and sampling; avoid verbose request/body logging. A proposed **0.1 GB/day** Log Analytics/App Insights safeguard, if supported for the selected workspace, is about $0.299/day at the paid ingestion rate. It must be configured and tested before being described as active; current source does not establish that it is. Daily caps can overshoot and interrupt monitoring, so they are safeguards rather than hard financial controls. A month at that volume would itself be $8.97 gross before other services. [Daily-cap behavior and limitations](https://learn.microsoft.com/en-us/azure/azure-monitor/logs/daily-cap)
- The original 80% alert would mean **$8 only if USD were the actual budget currency**. The subsequent conservative EUR proposal below is a different, lower threshold. Azure budgets send delayed notifications and do not stop resources or consumption. Have a named human check Cost Management and the resource inventory, set the teardown time in advance, and stop new work well before the remaining boundary is consumed. This proposes an operational discipline; no alert, automation, email or teardown has been executed here. [Microsoft budget behavior](https://learn.microsoft.com/en-us/azure/cost-management-billing/costs/tutorial-acm-create-budgets)
- Students offer terms describe initial credit and disabling after available credit is exhausted; they do not establish this user's current balance or a project-specific $10 cap. Keep the offer spending limit; do not upgrade/disable it to make deployment work. Current remaining credit and currency need account-owner evidence. [Azure for Students offer terms](https://azure.microsoft.com/en-us/pricing/offers/ms-azr-0170p/)

## Independent EUR conversion review

The lead retained the official ECB XML reference in [ECB_DEMO_BUDGET_REFERENCE.json](ECB_DEMO_BUDGET_REFERENCE.json): **27 November 2026, 1 EUR = 1.0957 USD**. The ECB URL is [the daily reference XML](https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml). This specialist independently recomputed the arithmetic from that retained rate using `decimal.Decimal`; the browser source reader could not parse the XML, so no separate rate-fetch success is claimed here. It is a dated reference rate, not Azure's invoice exchange rate or a guaranteed future conversion.

| Quantity | Independently recomputed reference conversion |
| --- | ---: |
| Planned demo $2.211079333… | **€2.017960512…**, approximately €2.02 |
| Two-active-replica 24-hour sensitivity $5.386279333… | **€4.915834018…**, approximately €4.92 |
| Outer $10 total demo allowance | **€9.126585744…** reference equivalent |
| Proposed internal €8 spend/budget trigger | **$8.7656** reference equivalent |
| 80% of internal €8 | **€6.40 = $7.01248** reference equivalent |

An internal **€8** amount is conservative relative to the outer **USD 10 total demo allowance** at this rate, with reference headroom of `$10 - $8.7656 = $1.2344`. Its 80% alert is **€6.40**, not an exact recreation of the earlier $8 alert proposal. Do not present the euro amount as Azure's verified billing currency while the lead's Cost Management query has no data rows. The actual budget currency/unit must be read back from the successfully created own scoped budget **before any billable resource creation**, and the host must accept that concrete amount/threshold/recipient. This is a proposal until those gates pass.

The €2.02/€4.92 forecasts retain the <=24-hour exposure and all non-compute assumptions from Scenario A. Neither currency conversion nor a budget trigger enforces the outer hard allowance. Currency movement, invoice conversion, late-arriving costs, tax, rollout overlap or larger log/worker usage can consume the margin; the timed teardown and human monitoring remain necessary. The user's credit report does not establish an exact expiry date, and its private balance need not appear in submission evidence.

## Confirm before any billable action

The lead must obtain/verify: the privately user-reported remaining credit/approximate validity and native billing/budget currency; explicit approval of the **$10 total deployment-through-teardown demo boundary** and whether existing project costs count; the alert recipient's exact approved address without publishing it; the proposed 24-hour deployment/teardown window and responsible human; exact current group inventory/ownership and preservation of pre-existing resources; allowed region and current ACA/ACR/Storage/Flex availability/quotas/RBAC; agreed logging safeguards; and a cleanup method restricted to resources created by this run. A read-only accessible subscription is not final spending authorization.

A read-only resource-group Cost Management query by the lead returned empty rows and a Currency column, which establishes neither zero actual spend nor the native currency value. Required resource providers were unregistered at preflight; their current exact list is in the lead’s target safety evidence. Registration is an explicit prerequisite/action gate, not price or deployment proof. No actual spend or quote has been obtained by this specialist. The public-price calculation is complete; provisioning, actual invoices, alert delivery, deployed measurements and cleanup remain unverified.

## Arithmetic and document checks actually performed

A separate Python `decimal.Decimal` calculation, using the unrounded input rates above, reproduced **$14.1035800** for the fuller month; **$7.3733000** only under the conditional-grant subtraction; **$2.211079333…** for the short planned session; **$5.386279333…** for the 24-hour two-active-replica compute sensitivity; and **$9.0461300** for the restrained monthly scenario. The code did not contact Azure. The document was read back and its local links checked. No application source, infrastructure, shared report, checklist, memory or AI record was edited by this assignment; the lead integrates this evidence and retains the authorization gate.
