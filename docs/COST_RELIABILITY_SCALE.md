# Cost, reliability, and scale

Prepared **30 November 2026** for P2.2. The current approved target is Spain Central, an existing group and EUR billing; the user reported sufficient Students credit. The USD10 total demo boundary and stricter EUR8 operating budget apply through all attempts and final teardown. [Spain Central lifecycle pricing](evidence/P2_SPAINCENTRAL_COST_PREFLIGHT.md) leads the current decision; the West Europe/USD figures below are a historical architecture comparison. Estimates, local measurements and provider SLAs remain distinct from actual billing and deployed measurements.

## Configuration being priced

The current [deployment automation](../infra/deploy.py) proposes a Consumption Container App with 0.5 vCPU/1 GiB per replica, zero minimum/two maximum replicas, one Uvicorn process, and an HTTP scale threshold of 20 concurrent requests. It uses ACR Basic, separate Standard_LRS StorageV2 accounts for application Tables/Queues and Function host/deployment Blobs, Python 3.12 Flex Consumption Functions at 512 MB with no configured always-ready instances, and Log Analytics/Application Insights. Public ingress requires HTTPS; no dedicated workload profile, private endpoint, or planned-maintenance option is requested.

The Function maximum-instance setting of 1 applies **per independently scaling function group**, rather than limiting the whole app to one instance. It is not a spending cap. See [current Functions event-driven scaling guidance](https://learn.microsoft.com/en-us/azure/azure-functions/event-driven-scaling) and [Flex scaling behavior](https://learn.microsoft.com/en-us/azure/azure-functions/flex-consumption-plan).

## Dated price inputs and retrieval limits

Rates below were actually retrieved on 30 November 2026 from the unauthenticated [Azure Retail Prices API](https://prices.azure.com/api/retail/prices). Its [official API documentation](https://learn.microsoft.com/en-us/rest/api/cost-management/retail-prices/azure-retail-prices) explains filtering and pagination. Queries used `armRegionName eq 'westeurope'`, `priceType eq 'Consumption'`, `currencyCode=USD`, and the service/product/SKU filters in the table. All successful responses had no `NextPageLink`; only the relevant meters are transcribed here. Effective date is the API's meter date, not the retrieval date.

| Meter/product filter | Retrieved rate USD | Unit | Effective date | Meter ID |
| --- | ---: | --- | --- | --- |
| Azure Container Apps / Standard vCPU Active Usage | 0.000034 | vCPU-second | 2022-06-01 | `0426badc-b719-5201-b141-b2d5c4943b7d` |
| Azure Container Apps / Standard Memory Active Usage | 0.000004 | GiB-second | 2022-06-01 | `3ba64b1c-cb46-5ee0-b086-a68736392ac0` |
| Azure Container Apps / Standard Requests | 0.56 | million requests | 2022-06-01 | `b110d175-46b6-5bbc-adde-cf3438ed87f0` |
| Container Registry / Basic Registry Unit | 0.1666 | day | 2018-01-01 | `5c9e7a65-5784-494c-9718-7749d4075dd9` |
| Functions / Flex Consumption / On Demand Execution Time, paid tier | 0.000026 | GB-second | 2025-06-01 | `1b89c7d8-fbb8-528b-bcb8-8a439a637524` |
| Functions / Flex Consumption / On Demand Total Executions, paid tier | 0.000004 | 10 executions | 2025-06-01 | `13bbc1e0-136c-573b-8c2b-bab44bbc2179` |
| Storage / Tables / Standard LRS / LRS Data Stored | 0.045 | GB-month | 2019-06-01 | `3f2b1e1c-c886-4ec6-ad6f-dd0ef38819c9` |
| Storage / Tables / Standard LRS / Write Operations | 0.00036 | 10,000 operations | 2016-04-11 | `9cb0bde8-bc0d-468c-8423-a25fe06779d3` |
| Storage / Tables / Standard LRS / Read Operations | 0.00036 | 10,000 operations | 2016-04-11 | `12da282f-7e96-49e2-983a-9a65da2a4866` |
| Storage / Tables / Standard LRS / Batch Write Operations | 0.00036 | 10,000 operations | 2016-04-11 | `b9e5e77c-a0b3-4a2c-9b8b-57fa54f31c52` |
| Storage / Queues v2 / Standard LRS / LRS Data Stored | 0.045 | GB-month | 2017-11-01 | `d6b6271c-3113-44a9-9d62-b2da937da902` |
| Storage / Queues v2 / Standard LRS / LRS Class 1 Operations | 0.004 | 10,000 operations | 2017-11-01 | `e776ccb8-0827-4253-9f8b-23470e8ddbd6` |
| Storage / Queues v2 / Standard LRS / Class 2 Operations | 0.004 | 10,000 operations | 2017-11-01 | `5b2f9d7e-7534-4a11-b3a8-977a93fcb889` |
| Storage / General Block Blob v2 / Hot LRS Data Stored, first tier | 0.0196 | GB-month | 2017-02-03 | `10e5ee74-8fd6-4972-909f-65a83f92f0ce` |
| Storage / General Block Blob v2 / Hot LRS Write Operations | 0.054 | 10,000 operations | 2016-05-09 | `15adff7b-0dab-4c00-889d-caa6d4fb31bb` |
| Log Analytics / Analytics Logs Data Ingestion, paid tier | 2.99 | GB | 2018-02-01 | `e5626349-2f1f-4563-babc-dc9219884716` |

StorageV2 uses the **Queues v2** price family; the cheaper legacy `Queues` meters also appeared in the API and were deliberately excluded. Tables retain the `Tables` product family. Regionless marketing pages rendered numeric prices as `$-`, so those placeholders were not treated as rates. Public API reads initially failed under sandbox DNS restrictions, then succeeded through approved read-only network access; intermittent HTTP 429 responses were retried with bounded backoff. No account credentials were read, and no Azure account/resource operation occurred.

For another teammate to retrieve one input independently:

```python
import json, urllib.parse, urllib.request
query = "armRegionName eq 'westeurope' and serviceName eq 'Container Registry' and priceType eq 'Consumption'"
url = 'https://prices.azure.com/api/retail/prices?' + urllib.parse.urlencode({'$filter': query, 'currencyCode': 'USD'})
with urllib.request.urlopen(url, timeout=30) as response:
    page = json.load(response)
print([(x['meterName'], x['unitPrice'], x['unitOfMeasure'], x['effectiveStartDate'])
       for x in page['Items'] if x['skuName'] == 'Basic'])
print('NextPageLink:', page.get('NextPageLink'))
```

Follow `NextPageLink` if populated; preserve region, SKU, unit and tier rather than picking the first similarly named meter. USD retail prices are not a Students subscription invoice, local currency conversion, tax calculation, or negotiated quote. Primary product references: [ACA prices](https://azure.microsoft.com/en-us/pricing/details/container-apps/), [ACR prices](https://azure.microsoft.com/en-us/pricing/details/container-registry/), [Functions prices](https://azure.microsoft.com/en-us/pricing/details/functions/), [Tables prices](https://azure.microsoft.com/en-us/pricing/details/storage/tables/), [Queues prices](https://azure.microsoft.com/en-us/pricing/details/storage/queues/), [Blob prices](https://azure.microsoft.com/en-us/pricing/details/storage/blobs/), and [Azure Monitor cost accounting](https://learn.microsoft.com/en-us/azure/azure-monitor/cost-usage).

## Independently recomputable monthly scenario

All quantities here are **assumptions**, not measured Azure usage. Use a 30-day/720-hour month; 100,000 web requests; **60 aggregate active replica-hours** across both possible replicas (not 60 hours each); 3,000 creates and 3,000 cancellations producing 6,000 events; 43,200 one-minute timer invocations; 6,000 consumer invocations; one billed second at 0.5 GB per invocation; 1 GB Tables; 0.1 GB queues; 2 GB host/deployment blobs; 1,000,000 Table operations; 500,000 Queue operations; 10,000 Blob writes; 0.5 GB billable monitoring logs. The transaction counts include a planning allowance for readiness checks, polling, retries and host activity; replace them with service telemetry. Function billing has a one-second minimum, described in [Flex billing guidance](https://learn.microsoft.com/en-us/azure/azure-functions/flex-consumption-plan).

The gross column conservatively applies paid rates before any free grants. It is a scenario, not an upper bound; active time, scans, logs and retries can exceed the assumed quantities.

| Component | Calculation | Gross USD/month |
| --- | --- | ---: |
| ACA vCPU | `60*3600*0.5*0.000034` | 3.67200 |
| ACA memory | `60*3600*1*0.000004` | 0.86400 |
| ACA requests | `100000/1000000*0.56` | 0.05600 |
| ACR Basic, image under included 10 GB | `30*0.1666` | 4.99800 |
| Flex time | `(43200+6000)*0.5*1*0.000026` | 0.63960 |
| Flex executions | `(43200+6000)/10*0.000004` | 0.01968 |
| Tables capacity + operations | `1*0.045 + 1000000/10000*0.00036` | 0.08100 |
| Queues v2 capacity + operations | `0.1*0.045 + 500000/10000*0.004` | 0.20450 |
| Hot LRS Blob capacity + writes | `2*0.0196 + 10000/10000*0.054` | 0.09320 |
| Monitor ingestion | `0.5*2.99` | 1.49500 |
| Build, other Blob/host operations, transfer, variance reserve | **Assumed allowance**; not a retrieved rate | 2.00000 |
| **Scenario total before grants/tax** | sum of rows | **14.12298 ≈ $14.12** |

The $2 allowance is openly unpriced: optional ACR build CPU time, residual Blob operations and network transfer must be priced/measured for the approved region. Current Students preparation defaults to a local Linux/amd64 build plus own-registry push; local build CPU is not an Azure Tasks meter. Remote Tasks requires explicit opt-in because Microsoft currently warns that free-credit task runs are paused. [Publication preparation](evidence/P2_IMAGE_PUBLICATION_PREP.md). It is not a guaranteed ceiling. At this scale ACR's retained daily charge is the largest fixed line; deleting only the app leaves that charge running.

ACA's subscription-month allowances are 180,000 vCPU-seconds, 360,000 GiB-seconds and two million requests. This scenario consumes 108,000/216,000/100,000 respectively, so its ACA line becomes zero **if those allowances remain available**. [ACA billing](https://learn.microsoft.com/en-us/azure/container-apps/billing)

Flex lists 100,000 GB-seconds and 250,000 executions for eligible paid on-demand subscriptions; this scenario uses 24,600 GB-seconds and 49,200 executions. Do not presume Students eligibility or unused allowance: the pricing footnote restricts the grants to paid consumption subscriptions. Monitor's API returned a zero-price first-five-GB tier, but sharing/eligibility must also be checked. With all three assumed benefits unused and applicable, subtract `$4.592 + $0.65928 + $1.495` to get **$7.37670**, including the same uncertain $2 reserve. The conservative planning figure remains **$14.12** until the host verifies benefits. [Functions pricing and grant terms](https://azure.microsoft.com/en-us/pricing/details/functions/)

ACA environment management/private-endpoint/planned-maintenance meters appeared in the API. They are excluded because no dedicated profile, private endpoint or planned maintenance is configured; the [pricing page](https://azure.microsoft.com/en-us/pricing/details/container-apps/) identifies the applicable features. A newly enabled feature needs a new cost line. Alerts are notifications, **not hard spending caps**; remaining Students credit and active cleanup are separate controls.

### Actual spend remains missing

The authorized target is supplied, but scoped requests and the [final exactly filtered request](evidence/AZURE_FINAL_COST_QUERY.json) returned HTTP429; earlier preflight rows were empty. **Actual spend is unknown, not $0.** The host must export the approved resource group's actual costs for a stated date range, billing currency, and grouping by service/meter, redact identifiers, and retain the export/screenshot under `docs/evidence/`. Compare an estimate for the same duration with actual costs: separate grants, ACR retained days, image builds, idle/active time, storage/queue polling, logs, transfer and taxes. Short course uptime will differ from a full-month estimate. Teardown evidence must accompany the final spend window.

## Reliability model and recovery

The [current official SLA was downloaded and read](evidence/AZURE_SLA_QUALIFICATION.md). Its general limitations exclude subscription-credit-funded purchases, so this credit-funded Students demo claims no contractual SLA or service-credit entitlement. The99.85005% arithmetic below remains an educational conditional model, not an applicable app guarantee. ACA measures expected activity against customer scale rules; the reviewed edition has no explicit min-zero exclusion. Flex uses its own minute/connectivity model, distinct from classic Consumption trigger execution.


The synchronous signed-in booking path is **browser → ACA web/ingress → application Table storage**. Sessions, ownership, allocation, idempotency and outbox intent use that Table; Queue/Functions are not required to commit the booking. ACR is required for image deployment/startup/pull, not a fresh synchronous lookup for every request. Management plane, DNS/network, identity availability and application bugs remain assumptions/dependencies outside the two-factor arithmetic.

For an illustrative serial-dependency calculation, use ACA availability **99.95%** and Standard LRS reads/writes **99.9%**: `0.9995 * 0.999 = 0.9985005`, or **99.85005%**. Over 30 days that corresponds to `43200*(1-0.9985005) = 64.7784` minutes in an availability-budget model. This multiplication assumes independent outages and uses service availability as a proxy; regional correlation can invalidate that assumption, and repeated Table calls are correlated rather than independent new services. It is **not our measured uptime or a contractual application SLA**. Current ACA scale-to-zero rules, selected region, subscription eligibility, legal exclusions and the actual deployment must be checked before any guarantee claim. [ACA published availability](https://azure.microsoft.com/en-us/products/container-apps/), [ACA reliability and scale-rule qualification](https://learn.microsoft.com/en-us/azure/reliability/reliability-container-apps), [Storage redundancy/availability](https://learn.microsoft.com/en-us/azure/storage/common/storage-redundancy), [current Microsoft SLA editions](https://www.microsoft.com/licensing/docs/view/Service-Level-Agreements-SLA-for-Online-Services)

The asynchronous path is **committed outbox → timer Function → Storage Queue → queue Function → Table receipt**, plus Function host/deployment storage. Functions advertises 99.95% for Flex, but a product SLA is not a promise of completion within one minute. Queue and Table share application storage, so do not multiply the same account's availability repeatedly as if outages were independent. Keep background completion/lag/failure metrics separate from booking success. [Functions availability](https://azure.microsoft.com/en-us/products/functions), [Function host storage dependency](https://learn.microsoft.com/en-us/azure/reliability/reliability-functions)

Both accounts currently use LRS: three synchronous copies inside one primary-region datacenter protect against local drive/server/rack failure, with no zone/region failover promise. This low-cost course choice accepts a datacenter/region outage. It is not a backup against accidental deletion. There is no implemented scheduled export/restore test, so no RPO/RTO is claimed. For another month of work, add protected exports of application entities, retained event receipts and replay instructions; rehearse restore to a new approved group and verify allocation sums before reopening writes. Consider ZRS for both application and Function host/deployment data when budget/region permit; host redundancy must match the intended Function zone resilience. [Storage redundancy](https://learn.microsoft.com/en-us/azure/storage/common/storage-redundancy), [Functions reliability](https://learn.microsoft.com/en-us/azure/reliability/reliability-functions)

The implemented [worker](../src/functions/README.md) leases dispatch events, retries publication with bounded backoff, tolerates a crash between publish and state update, and uses receipt/version conditions to avoid duplicate booking effects. Cancelled/started creation confirmations are suppressed. Repeated failures retain a failed record; poison processing records valid failures, while malformed poison messages need the provisioned terminal quarantine queue and manual inspection. Recover by fixing the cause and conditionally resetting the same failed event ID with `OutboxWorker.recover`; preserve history and coordinate stale poison copies. All final confirmations are **simulated receipts, no email**. A provider acceptance status would still not prove delivery or exactly-once SMTP.

## Scale: numerical limits, local result, and next measurement

The first known **background** limit is the timer's configured batch ceiling: at most 100 newly claimed events per one-minute invocation, approximately **1.67 events/second** before runtime, retries and scanning reduce it. A sustained 120 events/minute adds at least 20 events/minute to the backlog. `query_outbox()` also reads/materializes/sorts persisted event history across date partitions, including terminal events, on every pass; its cost and memory grow with history even when there is no new work. The limit of 100 claims does not bound scan size. Index due partitions/events with a durable watermark or partition work queues, page and bound each scan, and archive terminal records with an explicit retention/replay policy; benchmark before increasing dispatch parallelism.

The **booking data** bottleneck is the shared local-date partition and hot room/slot entity. Microsoft's target is up to **2,000 one-KiB entities/second per partition**, with a 20,000 transactions/second storage-account target; these are workload-dependent targets, not measured bookings/second. A create writes four entities and reads request/slot state: even the unrealistic write-only bound is `2000/4 = 500 creates/s`, before reads, retries, background updates, security lookups and scans. A hot slot's ETag conflicts will usually constrain useful success throughput earlier. Entity-group transactions allow at most 100 entities and less than 4 MiB, all in one partition. [Table scalability targets](https://learn.microsoft.com/en-us/azure/storage/tables/scalability-targets)

Queries count scanned entities toward throughput, not just returned matches; a broad historical outbox scan can consume capacity without doing useful new work. Moving to a `date+room` partition can distribute room load while retaining slot/booking/request/outbox atomicity, but requires deliberate idempotency routing and date-list/search fan-out. Add a durable owner/date index or bounded fan-out rather than weakening owner checks. Increasing replicas alone does not remove a storage hot partition. [Table performance checklist](https://learn.microsoft.com/en-us/azure/storage/tables/storage-performance-checklist), [partition design](https://learn.microsoft.com/en-us/azure/storage/tables/table-storage-design-guidelines)

### Local measurement actually retained

The lead ran [scripts/load_check.py](../scripts/load_check.py); [raw result](evidence/LOCAL_LOAD.json) records **local HTTP/SQLite**, 20 logical clients sharing one fictional authenticated account, ten iterations each. Authentication is excluded to avoid the account-request limiter dominating booking-path timing; this is not a multi-account auth benchmark. The predeclared warm-operation target was p95 ≤1,000 ms, no unexpected 5xx, and persisted capacity invariants.

Observed: 494 measured operations in 1.168 seconds; 294 HTTP 200, 94 HTTP 201, and **106 expected conflict HTTP 409** responses. Overall p95 was **130.61 ms**; search p95 118.49 ms, create p95 143.37 ms, cancellation p95 102.05 ms. The short-run observed rate was 423.08 operations/s, including conflict responses; it is not successful bookings/s, a sustained limit, or Azure capacity. All 94 created records were cancelled and the stored post-run invariant check passed with no active allocation. Source result timestamp: `2026-11-30T00:23:10.925890+00:00`. No cold-start, soak, deployed managed-storage, provider-delivery, or Azure scale claim follows from this result.

Before P2.2 completion, run the same approved fictional workload against an identified Azure revision with explicit authorization, record region/SKUs/image digest and cold/warm phases, increase load in bounded steps, retain latency by operation/status plus storage 409/503 and queue lag, and query authoritative stored allocations afterwards. Include a longer run with worker backlog/history and distinct accounts. Stop increasing load on unexpected integrity failures; never load-test the school's service.

## Preparation verification and remaining gate

On 30 November 2026, Codex read back this analysis, `DEMO_RUNBOOK.md`, and `COURSE_ACCEPTANCE.md`; a local Python check found all **29 local links** resolved and code fences balanced. Separate `decimal.Decimal` calculations reproduced **14.12298**, **7.37670**, **99.85005%**, and **64.7784 minutes**. This checks arithmetic and document consistency only. Independent human price recalculation, authorized-region repricing, live Azure measurements/actual spend, recovery rehearsal and the course acceptance gates remain outstanding. No full-suite result is asserted by this documentation check.

## First bounded Azure load measurement

The corrected Spain Central app was measured with the reviewed [cloud harness](../scripts/cloud_load.py):20 logical clients sharing one fresh fictional account, three iterations each, tomorrow14:00 in the small library/group fixtures. The predeclared mixed-operation target was p95<=1000ms, zero unexpected5xx and capacity invariants. Authentication, preflight, warmup, inspection and cleanup were outside timing. [Actual result](evidence/azure/CLOUD_LOAD.json).

Observed138 measured operations in7.259s:78HTTP200,18HTTP201 and42expected409 conflicts. Overall p50 was391.012ms and **p95 was2880.838ms**, so the latency target **failed**. Search p95 was975.967ms; create p95 was2922.149ms; cancellation p95 was4529.898ms. There were no unexpected5xx. Both modes created bookings, all18observed records were cancelled, and HTTP history/availability checks showed zero active allocation in both fixtures. The separate [managed-identity check](evidence/AZURE_MANAGED_DATA.json) subsequently found all18load records cancelled and selected slots at zero allocation, joined in [the event/invariant record](evidence/AZURE_EVENT_PATH_CORRELATION.json).

This short contended-slot run is not sustained capacity, successful bookings per second, multi-account authentication throughput or a cold-start benchmark. Higher write latency under contention is observed; hot-slot ETag transactions and the date partition are design candidates, not an isolated measured cause. Trace retries and CPU before changing deployment sizes or partition design. More replicas alone cannot remove a hot partition. Keep the failed latency result; a future optimization needs a newly stated experiment and must preserve atomic allocation/cancellation/idempotency. No performance-driven source change is part of this demo run.

Both demo attempts are removed. The [first cleanup](evidence/AZURE_FIRST_RUN_CLEANUP.json) and [final cleanup](evidence/AZURE_FINAL_CLEANUP.json) preserve the original group and show no remaining project resources/budgets/scoped roles. The final billing query ends at the actual final cleanup time; no actual amount was retrieved. Future billing evidence must be compared against both attempts together and account for grants and delayed meters.
