# Booking notification worker

This component dispatches committed booking events to Azure Storage Queue and processes them with Azure Functions. It writes durable **simulated notification receipts**. It does not send email or claim provider acceptance/delivery. A booking succeeds independently of this background path.

The reservation transaction saves `outbox:<event_id>` in the booking's date partition. Every minute, `DispatchBookingOutbox` scans all outbox partitions, claims up to 100 due events with exact ETags and a 60-second lease, publishes a minimal envelope, then marks queue acceptance. A failed publish retries with exponential delay (10, 20, 40, 80 seconds; bounded at an hour); five known failed attempts or a permanent queue authorization/configuration failure sets the event to `FAILED`. Other events continue. A crash after publish/before marking may publish twice after the lease expires. Queue TTL is explicitly infinite; there is no lookback window that loses old events after a long outage.

`ProcessBookingNotification` rereads the authoritative outbox and booking. A single Table transaction updates the booking's notification status, completes the event and creates `notification:<event_id>` exactly once. Duplicate queue deliveries reuse the receipt and never allocate/release capacity. A creation event is `SUPPRESSED` if the booking was cancelled or its slot has begun in `Europe/Madrid`; otherwise it is `SIMULATED`. Cancellation events persist their own simulated receipt and `cancellation_notification_status`. Reordered events cannot overwrite each other's status. A cancellation between read and commit invalidates the booking ETag, forcing the worker to reread state.

States are `PENDING → DISPATCHING → QUEUED → SIMULATED/SUPPRESSED`. Dispatch failures and exhausted consumer failures can set `FAILED`; recovery is explicit. `QUEUED` means queue publication accepted, not processed. The worker never labels a receipt `SENT`, and no SMTP exactly-once claim applies.

Failure and recovery atomically update the corresponding booking notification field to `FAILED` or `PENDING`, so the interface does not leave a known failed confirmation looking pending. A missing or corrupt booking still leaves a durable outbox failure for operator inspection.

## Function settings and packaging

Target: Python 3.12, Functions host v4, Python decorator programming model. `requirements.txt` pins the SDKs. For Python 3.12, `azure-functions==1.26.0` is selected; its 2.x series requires Python 3.13 or newer. Deploy `function_app.py`, `booking_worker.py`, `host.json`, `requirements.txt` and a copied `booking_app/` package at the same zip root. Do not deploy a zip containing only this directory without the shared package. `booking_app` is owned by the web project; do not fork it here. Infrastructure staging owns the actual artifact.

The business module is deliberately named `booking_worker`, because the Azure Python host has its own top-level `worker.py`. The first live attempt resolved `from worker import ...` to the platform module and indexed zero Functions. The bounded fix changes this module name/import while preserving worker business logic. A fresh-process regression and the staged-package validator preload a synthetic platform `worker` ahead of the app before indexing, then require all three real SDK registrations and the app-owned `booking_worker.OutboxWorker`. This reproduces the namespace condition locally; only a new live deployment and trigger observation can establish the Azure result. Retain the failed attempt's honest pending/timeout evidence.

Local verification of this fix: **38 worker tests passed in 0.77 seconds**, including the fresh-process namespace regression. The new 13-file staged ZIP (`3501699cd1ad6e27c1e9185e9ed6514383cb03f9a801771bd584e289eed3385f`) passed the strengthened validator in the retained Linux/amd64 Python 3.12.16 dependency image with networking disabled, no image pulls, and read-only ZIP/validator mounts. All three SDK registrations, synthetic platform-module preload/path precedence, staged business/shared-module provenance and duplicate-safe simulated receipt checks passed. The SDK emitted its existing non-HTTP auth-level warning. This remains local package evidence; no Azure trigger was invoked by the validator.

Required app settings:

| Setting | Value/purpose |
| --- | --- |
| `FUNCTIONS_WORKER_RUNTIME` | `python` on classic hosting; Flex configures this through the platform runtime instead |
| `FUNCTIONS_EXTENSION_VERSION` | `~4` on classic hosting; omit this app setting on Flex |
| `APP_ENV` / `STORAGE_BACKEND` | `production` / `azure` |
| `PUBLIC_ORIGIN` | Final HTTPS web origin, because the shared production Settings validates it |
| `AZURE_TABLE_ENDPOINT` / `AZURE_TABLE_NAME` | Existing managed booking table endpoint/name |
| `AZURE_QUEUE_ENDPOINT` | Existing queue service HTTPS endpoint for the dispatch SDK |
| `BOOKING_QUEUE_NAME` | Main queue, e.g. `booking-events` |
| `BOOKING_POISON_QUEUE_NAME` | Exactly main queue name plus `-poison` |
| `AzureWebJobsStorage__accountName` | Host storage account under standard Azure DNS |
| `AzureWebJobsStorage__credential` | `managedidentity` |
| `BookingQueue__queueServiceUri` | Same queue service HTTPS endpoint for trigger bindings |
| `BookingQueue__credential` | `managedidentity` |
| `AZURE_CLIENT_ID` | User-assigned identity client ID for SDK authentication, when used |
| `AzureWebJobsStorage__clientId` / `BookingQueue__clientId` | Same user-assigned identity client ID, when used |

Host storage's blob permissions support timer coordination. The Function identity also needs Table read/write access and queue publish/process/read/poison permissions. App and poison queues must be provisioned by infrastructure. The host's deployment/content storage configuration depends on its hosting plan; identity-based data access does not automatically remove a plan's content-share secret requirement. Keep any necessary connection strings in encrypted application settings and out of the repository. See the sourced [cloud preparation notes](../../docs/evidence/CLOUD_PREPARATION_NOTES.md).

`host.json` uses extension bundle 4.x, raw JSON (`messageEncoding=none`), a 30-second failed-message visibility delay and five dequeue attempts before `<queue>-poison`. Batch size four does not guarantee serialization; table ETags protect state across instances. There is no HTTP trigger.

## Failure investigation and recovery

1. Inspect the failed event ID/date and machine-readable `failure_code` in managed storage, associated booking and Function logs. Do not log session tokens, emails, purposes, credentials or queue payloads. Confirm the booking state before retrying.
2. For `queue_permanent`, fix queue name, endpoint, identity permissions or missing infrastructure. For `queue_publish_failed`, restore the dependency. A lease left `DISPATCHING` by a process crash retries automatically once expired.
3. `RecordPoisonBookingNotification` marks a valid exhausted event `FAILED` with `consumer_poison`. The poison Function never overwrites an already successful receipt. Malformed messages cannot safely select a booking record: it raises, logs only message ID, and after the configured retries the host retains them in `<queue>-poison-poison` for manual inspection. Inspect and clean that queue deliberately; there is no automated replayer or recursive trigger on it.
4. Stop/coordinate dispatch and drain stale copies of the affected poison message before manual recovery. Fix the cause, then use `OutboxWorker.recover(envelope)` in an authenticated operator environment. This method conditionally resets only a `FAILED` outbox event to `PENDING`, preserving the same event ID and adding recovery count/time. It does not create another booking, erase history or expose an unauthenticated administration endpoint. The next dispatch publishes it; duplicate ordinary deliveries remain receipt-idempotent. Keep evidence before deleting poison messages.
5. Observe the real trigger and final `SIMULATED` or `SUPPRESSED` receipt. A local fake-publisher test does not demonstrate a live Azure queue invocation or actual message delivery.

No deployment or real Azure trigger has been verified merely by adding this source. See [worker evidence](../../docs/evidence/P1_4_WORKER.md) for actual checks and remaining gates.
