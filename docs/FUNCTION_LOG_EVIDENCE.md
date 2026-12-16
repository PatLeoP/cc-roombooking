# Scoped Function invocation evidence

`scripts/function_log_evidence.py` is prepared source. The lead is the sole live Azure operator; the author has made no Azure, network or credential calls for this script. Its default invocation and help are offline:

```bash
.venv312/bin/python scripts/function_log_evidence.py
.venv312/bin/python scripts/function_log_evidence.py --help
```

After independent source review, the lead can select the approved run's read-only query:

```bash
.venv312/bin/python scripts/function_log_evidence.py --query --config infra/target.local.json --state .deployment_state.json --output docs/evidence/AZURE_FUNCTION_LOG_EVIDENCE.json
```

The script uses existing Python/project dependencies and Azure CLI. It never installs a package/extension, logs in, changes subscription defaults, grants a role, provisions a resource, calls a Function, modifies a Table or publishes a queue message. The data-plane POST is a log query. No new permissions should be granted to manufacture evidence; an access failure is retained as unavailable.

**Deployment prerequisite found during independent review:** the current `host.json` uses default `Warning` with `Function=Information`. Successful invocation requests require `Host.Results=Information`, so leaving that category at the inherited Warning level suppresses the very request telemetry this script requires. The lead must set the explicit category in deployment configuration, for example `AzureFunctionsJobHost__logging__logLevel__Host.Results=Information`, before collecting proof. This environment override avoids changing the deployed source package. Do not weaken the query to accept traces without successful requests. The documented dotted-name limitation applies to Linux Elastic Premium/Dedicated hosting, rather than the chosen Flex plan. [Microsoft logging categories and runtime overrides](https://learn.microsoft.com/en-us/azure/azure-functions/configure-monitoring)

## Query boundary

Before Azure calls, the script reuses `cloud_acceptance.validated_target` to check the approved target/configuration fingerprint, current app source, managed-budget currency gate, active saved deployment, exact owned public app and 24-hour run window. The manifest must contain the exact created Function app, Application Insights and workspace IDs derived from that same target.

Two ARM GETs select only each monitoring resource's ID/run tags, the workspace customer ID, and the Insights-to-workspace relationship. The script verifies exact IDs, project/deployment ownership tags and the workspace relationship. It uses that GUID to query only the owned workspace; identifiers and target/configuration values are not copied into public evidence.

The structured `az rest` call uses endpoint `https://api.loganalytics.azure.com` and explicit token audience `https://api.loganalytics.io`. The latter remains the audience for both the modern and legacy endpoints. Authentication stays in Azure CLI; no token command, bearer header or credential value is printed. [Microsoft API audience reference](https://learn.microsoft.com/en-us/azure/azure-monitor/fundamentals/azure-monitor-rest-api-index), [query request format](https://learn.microsoft.com/en-us/azure/azure-monitor/logs/api/request-format)

The KQL reads only `AppRequests` and `AppTraces`, both filtered to deployment creation through query time, at most 24 hours, and `_ResourceId` equal to the exact owned Insights ID. No extra workspace, broad resource search, URL, settings, exception dump or full property bag is requested. Requests are limited to `DispatchBookingOutbox`, `ProcessBookingNotification` and `RecordPoisonBookingNotification`. Traces must match either of the source's two complete safe message patterns:

```text
Outbox dispatch outcomes: {'queued': <integer>, 'retry': <integer>, 'failed': <integer>, 'skipped': <integer>}
Notification event processed: event_id=<32hex> status=SIMULATED|SUPPRESSED channel=simulation
```

The query projects only kind, UTC time, known Function name, operation/invocation IDs, request success and those filtered messages. Local validation repeats the time/name/message/identifier checks before writing JSON. Unknown messages, identifiers, schema, extra/partial error results or server responses cannot become successful evidence. The latest 1,000 observations are retained; an extra fetched row marks truncation explicitly.

## Correlation and honest outcomes

Workspace `AppRequests`/`AppTraces` correspond to Application Insights `requests`/`traces`; their fields are `OperationId` and `Properties` rather than `operation_Id` and `customDimensions`. Function `InvocationId` is an optional observed custom dimension, not an invented value. [Microsoft Functions telemetry correlation](https://learn.microsoft.com/en-us/azure/azure-functions/analyze-telemetry-data), [workspace schema mapping](https://learn.microsoft.com/en-us/azure/azure-monitor/app/data-model-request-telemetry)

Each counted trace must have a nonempty matching `OperationId` and known Function name on a **successful** invocation request. If both records include invocation IDs, they must agree; both are retained in the correlation. A missing custom-dimension invocation ID remains null, and the evidence states only the observed operation correlation. Timer and queue executions have separate operations; this script does not require or invent one shared operation across those executions.

`OBSERVED_CORRELATED` requires both a successful timer request correlated to an outbox message with queued count greater than zero and a successful queue request correlated to an exact processed-event message. `INCOMPLETE_OR_INGESTION_LAG` covers missing/uncorrelated observations. `UNAVAILABLE` covers target/ownership/API/access/schema/query failures with a fixed redacted label. The script never labels overall acceptance PASS. CLI errors and raw response bodies are not public artifacts. Existing JSON attempts are preserved with a unique suffix on repeated queries.

For the complete proof, join the queue trace's exact event ID to the separate MI probe's `outbox:<event_id>` and `notification:<event_id>` rows and the acceptance booking/date. Retain matching simulated statuses and the actual invocation/operation IDs. Timer counts alone cannot identify which event was published. Registration alone is not execution. Missing logs can reflect ingestion lag, sampling, indexing or configuration, rather than proving an app failure. Wait and repeat this same bounded read when appropriate; do not manually invoke a trigger or rewrite application state to make proof pass. `SIMULATED`/`simulation` remains a durable project receipt, not email delivery.

## Preparation verification

Source compilation, local help and default offline mode exited 0. A pure/fake-process check returned `OFFLINE_FUNCTION_LOG_CHECK_PASS`, testing exact KQL resource/time/row bounds, allowlisted messages/identifiers, real operation-ID matching, failed/missing requests staying nonpositive, partial response rejection, redaction, the explicit audience and three correctly scoped fake CLI responses. No live SDK/network/credential calls occurred. Independent foundation review is required before the lead's first live use; this document does not claim successful telemetry retrieval.

A subsequent focused helper check returned `OFFLINE_INVOCATION_CORRELATION_PASS`: matching observed invocation IDs correlate, conflicting IDs do not, and an absent ID remains null rather than being invented. The foundation specialist independently reviewed the script/guide and ran offline default/help, compilation and pure projector/KQL cases, including conflicting invocation IDs, failed requests, partial results and unknown messages. All those checks passed; no material privacy or query-correctness issue was identified. The Host.Results integration prerequisite above was found in that review and remains the live operator's configuration responsibility. No reviewer queried Azure or credentials, and no live telemetry result is claimed here.
