# SLA qualification for the Spain Central demo

Checked **30 November 2026**, using Microsoft primary sources only. Lead-supplied demo configuration: ACA Consumption **min 0 / max 2**, Standard_LRS Tables in Spain Central, and Functions Flex **512 MB**, no always-ready instances, maximum **1 per independently scaling function group**, funded by Azure for Students credit. No account/resource calls were made for this research.

## Report wording

**No contractual SLA or service-credit entitlement is claimed for this credit-funded demo under the reviewed edition.** For course comparison only, `0.9995 × 0.999 = 0.9985005`, or **99.85005%**, uses ACA and LRS service figures as assumed independent inputs. It is neither an application commitment nor measured uptime.

## Exact current terms verified

| Official section | Paraphrased finding |
| --- | --- |
| Introduction; General Terms, Limitations item 5 | Preview/free services are excluded. The limitations additionally exclude credit-funded purchases. This resolves the earlier uncertainty left by the Students offer page alone. |
| ACA, page 36 | The 99.95% credit threshold uses expected-active minutes determined by customer scaling rules. **No explicit minimum-one/minimum-two requirement or blanket min-zero exclusion appears in this section.** It does not establish continuous idle-time coverage. |
| Functions, page 58 | Flex uses trigger-availability minutes/connectivity with a 99.95% threshold. Classic Consumption instead counts triggered executions and checks for output after five minutes. Those are distinct metrics, not a project receipt deadline. |
| Storage Accounts, page 91 | LRS read/write tables use a 99.9% threshold and averaged hourly transaction errors. Table processing allowances differ: entity 2s, query 10s, batch 30s. Authentication/quota/creation exclusions apply. This is not the app's p95 target. |

These findings come from the actual [official 17 November 2026 English SLA DOCX](https://www.microsoft.com/licensing/docs/documents/download/OnlineSvcsConsolidatedSLA%28WW%29%28English%29%28Nov_17_2026%29%28CR%29.docx), selected by the [current Microsoft licensing catalog](https://www.microsoft.com/licensing/docs/view/Service-Level-Agreements-SLA-for-Online-Services). Individual governing-agreement/version and claim entitlement were not inspected. The note paraphrases the terms rather than reproducing them.

## Operational interpretation

Min-zero allows no running replicas and activation latency; max-two is not two continuously running replicas. [ACA scaling](https://learn.microsoft.com/en-us/azure/container-apps/scale-app) LRS does not provide zone/region disaster protection or undo deletion. [Storage redundancy](https://learn.microsoft.com/en-us/azure/storage/common/storage-redundancy) Flex's configured ceiling applies per independent scaling group. [Flex hosting](https://learn.microsoft.com/en-us/azure/azure-functions/flex-consumption-plan)

The project model keeps the asynchronous outbox/timer/Queue/receipt path, including host storage, separate from synchronous booking success. Shared-region/account failures are correlated; repeating a shared Storage factor does not create independent services. Keep the [course calculation](../COST_RELIABILITY_SCALE.md#reliability-model-and-recovery) conditional and assess observed background lag separately.

## Actual retrieval and local conversion

The earlier web-reader `application/octet-stream` limitation is now resolved by local conversion. A TLS-verified, bounded download retrieved **377,122 bytes** from `www.microsoft.com` into ignored `.cache/azure-sla/SLA.docx`.

- DOCX SHA-256: `f9a627a99547099d0e5d6c669244b81adaba0e0ed4dbe9a83376d0443d5b1510`.
- Installed `anydoc .cache/azure-sla/SLA.docx -o .cache/azure-sla/SLA.md` exited **0**, locally; no installation or hosted OCR.
- Converted Markdown SHA-256: `f687cf0274405a1fa10b97fb6c26964458bf945edae9585acf3cb2a73b90a8f0`.
- Targeted reads covered introduction/general limitations, ACA, classic/Flex Functions and Storage Tables; direct DOCX XML independently confirmed the date, credit exclusion and Flex heading.

No course PDF, private document, Azure credential or account endpoint was accessed. Only this evidence note and the two ignored public-source cache files were written.
