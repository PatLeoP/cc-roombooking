# Read-only managed Table evidence

`scripts/managed_data_probe.py` is an operator probe, not an app endpoint, worker, deployment step or local substitute for Azure. The lead is the sole live operator. Execute it ephemerally inside the exact owned web container using its existing user-assigned identity. No operator data role, account key, new identity, queue operation, package update or production source change is needed.

**Actual result, 30 November 2026:** the lead executed the reviewed probe in the deployed web container using its existing managed identity. [Managed evidence](evidence/AZURE_MANAGED_DATA.json) records `OBSERVED`: 22 selected bookings, 5 associated slots, 44 outbox rows and 44 receipts. The selection is **18 load + 3 core + 1 worker bookings**; all selected bookings are CANCELLED and the five associated slot allocations are zero. It does not include the recording's three booking IDs. [Independent joins and limits](evidence/AZURE_FINAL_EVIDENCE_REVIEW.md) and [exact event correlation](evidence/AZURE_EVENT_PATH_CORRELATION.json) distinguish the direct Table observations from API, recording and Function-log evidence.

The probe requires `Settings.storage_backend == "azure"`, rejects storage connection strings, requires the existing public-Azure `campusbooking` Table endpoint and configured identity client ID, and uses `ManagedIdentityCredential` directly. It cannot fall back to CLI/environment-secret credentials or SQLite. It only exposes parameterized Table reads for one ISO date and four fixed row prefixes: `booking:`, `slot:`, `outbox:`, `notification:`. SDK imports and credential use happen only in actual runtime execution, not when importing the pure projection helper.

Input is `--date YYYY-MM-DD --booking-id <32 lowercase hex>` repeated for up to 64 explicit fictional IDs. Select IDs from the same approved run's actual cloud load and acceptance worker/separate-process results. The probe emits selected bookings, their associated fictional room/slots, their outbox events and simulated receipts. It constructs output from an allowlist of IDs, date, room, slot, status, allocation, event type, notification status and channel. Purpose, users, emails, sessions, hashes, ETags, secrets, raw payloads and environment/settings dumps never enter the JSON. Other rows in the date/prefix ranges may be read in memory, but are excluded from output.

## Operator invocation

First use the retained target/state and observed ready revision to establish that the console belongs to this run's exact app, own-ACR image and web identity. Use the same saved-target/source/currency/24-hour guard as `scripts/cloud_acceptance.py`; never point the probe at a hostname or app guessed from a prefix. The existing container has Python and the Table/identity SDKs installed. Container Apps supports console selection by revision, replica and container. [Microsoft console instructions](https://learn.microsoft.com/en-us/azure/container-apps/container-console)

The successful transport used **Azure CLI 2.90.0's existing Python environment and authentication**, with an in-process stdin-writer shim. This is a version-specific local operator procedure, not a supported stable CLI extension API or a deployed application dependency. Do not upgrade/install the CLI, add permissions, or replace the app image to reproduce it. The original long `--command` approach failed at the console transport with an IIS404/long-URL response; attempts to shell-quote the Python command were also misparsed. Neither failure established anything about Table rows. Do not reuse the former long `shlex.join(...)` example.

The successful `--command` value was exactly the following raw string. There is **no shell, no surrounding quote character in its argv value, and no encoded source in the URL**:

```text
python -c exec(__import__('zlib').decompress(__import__('base64').b64decode(''.join(iter(input,'END')))))
```

Prepare private transport files locally, after the same `validated_target()` approved-target/source/currency/active-state/24-hour guard succeeds. The following shows the tested file structures without publishing their private contents. It uses the retained read's safe allowlist; for a new authorized run, select IDs from that run's actual harness evidence instead. Set the replica to the exact currently running replica of the verified ready revision, not a name inferred from a prefix. The completed run's old state/rows must not be used to bypass a deleted-state or expiry guard.

```python
import base64, importlib.util, json, os, sys, textwrap, zlib
from pathlib import Path

root = Path.cwd()
def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module

acceptance = load("acceptance_guard", root / "scripts/cloud_acceptance.py")
probe = load("managed_probe", root / "scripts/managed_data_probe.py")
config_path, state_path = root / "infra/target.local.json", root / ".deployment_state.json"
acceptance.validated_target(config_path, state_path)  # Local validation only.
cfg, state = json.loads(config_path.read_text()), json.loads(state_path.read_text())
report = json.loads((root / "docs/evidence/AZURE_APP_ACCEPTANCE.json").read_text())
if report["deployment"]["deployment_id"] != state["deployment_id"]:
    raise RuntimeError("Acceptance and saved deployment must be the same run.")
selection = json.loads((root / "docs/evidence/AZURE_MANAGED_DATA.json").read_text())
day, ids = probe.checked_inputs(selection["date"], selection["requested_booking_ids"])
ready_revision = state["last_infrastructure_verification"]["web"]["revision"]
replica = "EXACT_RUNNING_REPLICA_FROM_OPERATOR"
if (replica == "EXACT_RUNNING_REPLICA_FROM_OPERATOR"
        or not ready_revision.startswith(state["resources"]["web"] + "--")
        or not replica.startswith(ready_revision + "-")):
    raise RuntimeError("Independently verify the exact ready revision and running replica first.")
probe_argv = ["managed_probe", "--date", day,
              *[part for booking in ids for part in ("--booking-id", booking)]]
probe_source = (root / "scripts/managed_data_probe.py").read_text()
# The inner exec receives the unchanged source as a repr string. This keeps its
# from __future__ import legal, rather than appending it after wrapper statements.
wrapper = "import sys\nsys.argv = " + repr(probe_argv) + "\nexec(" + repr(probe_source) + ")\n"
encoded = base64.b64encode(zlib.compress(wrapper.encode())).decode("ascii")
payload = textwrap.fill(encoded, width=76) + "\nEND\n"
remote = "python -c exec(__import__('zlib').decompress(__import__('base64').b64decode(''.join(iter(input,'END')))))"
argv = ["az", "containerapp", "exec", "--subscription", cfg["subscription_id"],
        "--resource-group", cfg["resource_group"], "--name", state["resources"]["web"],
        "--revision", ready_revision, "--container", "web", "--command", remote,
        "--only-show-errors", "--replica", replica]
private = root / ".cache"
private.mkdir(parents=True, exist_ok=True)
for name, content in (("managed-probe-bulk-argv.json", json.dumps(argv)),
                      ("managed-probe-bulk-payload.txt", payload)):
    path = private / name
    with path.open("w") as stream:
        os.chmod(path, 0o600)
        stream.write(content)
```

The argv file is a JSON list of CLI arguments; the payload file is zlib-compressed wrapper/source, base64-wrapped at **76 characters**, followed by a separate `END` line and newline. The observed payload had 77 base64 lines (the last shorter) and one sentinel line. Those counts depend on source/selection; do not hardcode them. Encoding is transport, not encryption. Never publish these private files, target values, payload or raw console. The probe is executed in memory, not written into the container.

The lead's working local `.cache/azure-cli-bulk-probe.py` contained the following shim. It imports the **installed CLI's own modules**, changes stdin writers only in this process, and invokes the exact saved argument list through that CLI. It does not obtain or print a token itself. The CLI uses the operator's existing console authentication; the probe's Table reads use only the app's managed identity.

```python
from pathlib import Path
import json, threading, time, sys, websocket
from azure.cli.core import get_default_cli
from azure.cli.command_modules.containerapp import custom, _ssh_utils

root = Path.cwd()
argv = json.loads((root / ".cache/managed-probe-bulk-argv.json").read_text())
payload = (root / ".cache/managed-probe-bulk-payload.txt").read_bytes()
websocket.setdefaulttimeout(25)

def writer(connection):
    def send():
        time.sleep(.5)
        for offset in range(0, len(payload), 1024):
            connection.send(_ssh_utils.SSH_INPUT_PREFIX + payload[offset:offset + 1024])
            time.sleep(.04)
        while connection.is_connected:
            time.sleep(.1)
    return threading.Thread(target=send, daemon=True)

custom.get_stdin_writer = writer
_ssh_utils.get_stdin_writer = writer
sys.exit(get_default_cli().invoke(argv[1:]))
```

On the tested Homebrew installation, the lead ran that file using the existing CLI 2.90.0 interpreter, rather than the project virtual environment:

```bash
/opt/homebrew/Cellar/azure-cli/2.90.0/libexec/bin/python .cache/azure-cli-bulk-probe.py
```

That interpreter location is host/version-specific. Use the Python environment named by the already installed CLI launcher; do not install modules into a different Python to imitate it. The private `_ssh_utils`/writer interface may change in another CLI release. Retain process failures as failures rather than treating a changed transport as missing data or adding an application endpoint.

Capture stdout/stderr privately. The probe prints one JSON object; the console can add banners, echoed input or terminal control characters. Extract only the actual probe JSON into `docs/evidence/AZURE_MANAGED_DATA.json`, validate it with a JSON parser, and retain its failure status if present. Never publish raw console, payload, CLI debug output, auth URL/header, environment dump or unparsed account response. A CLI zero exit code or a successful console connection is not proof that the probe succeeded. The successful bulk transport was executed by the lead; the source/projection specialists did not perform independent live data calls.

## Interpretation and correlation

`OBSERVED` means all requested bookings, associated slots and created-event rows were found, with the reported terminal-event receipts present. Selected bookings must match the fixture's stored booking mode, and an exclusive booking must allocate the whole room capacity. A terminal outbox event and its receipt must have the same outcome; contradictory `SIMULATED`/`SUPPRESSED` values fail with a fixed label. `INCOMPLETE` lists missing selected IDs or links; `FAILED` emits a fixed redacted error label. The probe does not label the overall Azure acceptance as PASS. Unknown configuration, identity/data access failures and malformed selected rows cannot become empty successful evidence.

Use the returned `outbox:<event_id>` and `notification:<event_id>` rows to join an acceptance booking/date to the actual `ProcessBookingNotification` log containing the same event ID and simulated status. Retain the actual Azure invocation name/ID/time and timer dispatch/queue execution correlation separately. The API booking route never calls this probe or a worker. Do not directly invoke a worker, manually edit row status or enqueue a synthetic replacement to make proof pass.

The four queries are sequential, not one atomic snapshot. A moving worker can change a row between reads; wait and repeat the same bounded read when needed. Slot allocation includes all bookings for that room/slot, while only allowlisted bookings are emitted; the projection alone cannot establish the complete sum of every owner's records. A cancelled booking can legitimately retain an earlier `notification_status=SIMULATED`; its cancellation has a separate outbox/receipt. `SIMULATED` with channel `simulation` means a durable in-app project receipt, never an email or provider delivery.

The probe does not establish replica placement, own-ACR pull, resource ownership, direct queue history, true exactly-once transport, actual spend or infrastructure cleanup. Keep the separate deployment, API, Function invocation and retained-state teardown evidence.

## Local verification retained

Before live execution, the author compiled the source and exercised `observe()` with a fake query-only reader. The check confirmed exact date/four-prefix scope, selected booking/associated slot filtering, event-to-receipt IDs, omission of unrelated IDs and a sentinel placed in purpose/user/email/password/session/hash fields, incomplete status for a missing terminal receipt, and rejection of invalid date/ID inputs. A configuration stub verified SQLite rejection before constructing a credential reader. Result: `OFFLINE_HELPER_CHECK_PASS`, exit 0, zero Azure/data/token calls. These remain source/helper checks, distinct from the lead's later actual result above.

Independent source review by the foundation specialist identified two false-observation cases: contradictory immutable terminal outcomes and a partial exclusive-room allocation. Both were tightened before live execution. A focused six-case pure-helper check verified a valid full exclusive allocation/redacted output, rejection of terminal outcome mismatch, rejection of partial exclusive allocation, rejection of booking-mode drift, allowance for a nonterminal-to-receipt change between sequential reads, and `INCOMPLETE` for a missing terminal receipt. Source compilation also passed. Result: `OFFLINE_PROBE_FIX_CHECK_PASS`, exit 0, zero Azure/data/token calls.

The foundation specialist then independently rereviewed the fixes and ran fake-reader cases confirming valid/redacted full exclusive evidence, exact date/four-prefix scope, rejection of the three invalid outcome/allocation/mode cases, and allowance for legal nonterminal-to-receipt cross-read progress. No remaining material privacy/source issue was identified in that bounded rereview. Neither specialist executed the live factory, SDK, network or managed storage; these checks do not claim a live result.
