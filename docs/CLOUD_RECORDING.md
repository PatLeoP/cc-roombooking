# Record the deployed fictional booking journey

Updated 30 November 2026. [record_cloud_journey.js](../scripts/record_cloud_journey.js) recorded the real deployed browser interface. The corrected-run [canonical result](evidence/azure/DEPLOYED_JOURNEY.json) and [original passing nonce result](evidence/azure/DEPLOYED_JOURNEY-20261130113011314-495913.json) are **PASSED**, including own-booking/session cleanup. The [actual backup video](evidence/azure/deployed-journey-20261130113011314-495913.webm) is **65 seconds, 1440×960**, with separately retained [sampled playback QA](evidence/AZURE_RECORDING_QA.json). This is an automated deployed backup, not an eight-minute human rehearsal.

The live operator is the lead. The existing demo authorization already covers fictional app verification within the approved target/financial boundary; the script's `--record` flag selects live execution, not a request for another approval. Do not point it at another app, subscription or school service.

## Before recording

Run from `Final_Project/` with the already installed Node/Playwright and Chrome channel. The first attempt failed before creating an app page because Playwright's video encoder was missing; its [failed record](evidence/azure/DEPLOYED_JOURNEY_INITIAL_NO_FFMPEG.json) remains explicitly historical. The lead installed only the matching Playwright **ffmpeg encoder**, using the existing local Playwright CLI and project cache:

```bash
PLAYWRIGHT_BROWSERS_PATH="$PWD/.cache/playwright" node node_modules/playwright/cli.js install ffmpeg
```

No extra Chrome/browser installation was needed. Use the **same environment variable on the recording command**, so Playwright finds that encoder. The script uses native browser recording; no generated frames, page overlays, request mocks, fabricated address bar, speed changes or motion-rendered app stand-in are involved.

The approved ignored `infra/target.local.json` and active `.deployment_state.json` must agree. The script requires authorization=true, the matching exact group/mode, verified budget currency and an active deployed state. The local project Python helper must reproduce the state's exact approved-target fingerprint and current application-source hash; scripts/docs do not change that app hash. A fixed-message guard prevents mismatched private group/subscription identifiers from leaking in assertion diagnostics. The state must contain a successful `last_infrastructure_verification` with matching canonical HTTPS origin, ready revision, own image, external secure ingress and Azure readiness. The lead should therefore run the existing read-only infrastructure verification before recording. This script performs no Azure CLI/provisioning/identity/provider operation.

Coordinate with the other cloud harness: `cloud_acceptance` uses tomorrow's 10:00, 11:00 and 12:00 slots; this recording defaults to **tomorrow 15:00** from the live catalog's Europe/Madrid date. That separation was agreed with the verification specialist. Leave those earlier slots alone. An explicit future `--date` and hourly `--slot` are available if the lead coordinates a different reservation window.

The selected recording library/group must be unused and another suitable library must be available. The script checks public live availability and refuses a conflicting initial slot. It never clears another user's reservations to make a recording work. Both catalog and initial search must carry sample_data=true and match exactly the four approved fixture IDs, names, Demo Campus, capacities12/4/4/8 and their shared/exclusive modes, with no duplicates. Unfamiliar rooms are rejected before any account or booking write; the expected project time zone must also match.

## Review and execute

Help is local and does not read the target:

```bash
node scripts/record_cloud_journey.js --help
```

Once verified deployment state exists, the default invocation reads local target/state/source and invokes the project Python hashing helper to print an **offline recording plan**; it does not launch a browser or make network requests:

```bash
node scripts/record_cloud_journey.js --config infra/target.local.json --state .deployment_state.json
```

The lead executes the real journey when the deployed app is ready:

```bash
PLAYWRIGHT_BROWSERS_PATH="$PWD/.cache/playwright" node scripts/record_cloud_journey.js --config infra/target.local.json --state .deployment_state.json --record --slot 15:00 --poll-seconds 180
```

`--headed` is optional for visible Chrome. `--date YYYY-MM-DD` selects a future date within the live horizon. Default output is `docs/evidence/azure/`; `--output-dir` may choose a subdirectory there. Output cannot be redirected outside that evidence tree. Existing successful or failed recordings are preserved; another run uses a unique filename suffix.

The main video normally lasts 65–115 seconds, including readable pauses on real app state, with a 115-second journey watchdog. Chrome encoder flushing can add a small completion delay. Optional notification polling happens **after the primary recording has closed**, so a worker wait does not stretch a successful main clip to several minutes. Polling is bounded to at most 180 seconds plus final screenshot/context cleanup. Default `--poll-seconds 0` makes one immediate status observation without waiting for a receipt.

## What the journey actually does

1. Rechecks hosted Azure readiness and fictional catalog. Selects a clean future 15:00 library/group.
2. Opens two independent, fresh fictional account contexts. Generated passwords/session/CSRF values remain in memory; no school identity is used.
3. Records descending and ascending **numeric capacity** order against the live catalog.
4. Reserves all but one library seat for recorder A. A leaves the actual final-seat dialog open, while B reserves that remaining seat through the real UI.
5. A's stale submission must return 409 and the interface must show refreshed capacity. The now-unavailable library is disabled. Switching to availability-first must match the live search API's visible room order.
6. Verifies each session's own list excludes the other recorder's booking. A cancels only its library allocation through the interface.
7. Reserves an entire group room for A with a party of one. B's already-open second group request must return 409. The confirmed allocation must equal the whole room capacity.
8. Reloads A's page and observes the saved own group booking, then captures desktop and 375-pixel screenshots without horizontal overflow. The exact deployed URL, revision, image and digest from verified state go into JSON.
9. Closes the primary recording, optionally reloads the real UI while waiting for background status, then cleans the recorder's own bookings/sessions.

A UI status of `SIMULATED` means a simulated confirmation receipt was recorded; it does not claim real email delivery. `PENDING`/`QUEUED` at timeout remain honest observed states. `FAILED`/`SUPPRESSED` are retained explicitly. Pair receipt observations with the lead's actual Azure timer/Queue invocation traces; a browser label alone does not prove the trigger path.

## Artifacts

The actual successful run retained:

- `docs/evidence/azure/deployed-journey-20261130113011314-495913.webm`
- `docs/evidence/azure/DEPLOYED_JOURNEY.json`
- `docs/evidence/azure/DEPLOYED_JOURNEY-20261130113011314-495913.json`
- Screenshots with the same `-20261130113011314-495913` nonce: `journey-desktop-capacity`, `journey-stale-conflict`, `journey-exclusive-conflict`, `journey-saved-own-booking`, `journey-mobile375-group` and `journey-background-status` (`.png`).

The canonical JSON was explicitly copied from that genuine passing nonce record, with a publication note; the initial encoder failure was not relabelled as a pass. Public recording records normalize private local paths while preserving observed origin, revision, image, IDs, outcomes and timing.

[Playback QA](evidence/AZURE_RECORDING_QA.json) verified browser decode metadata, size and SHA256, then inspected frames at 15, 35 and 55 seconds in a fresh offline local-file context. An independent reviewer rechecked the same video hash/size and sampled frames. Those samples show the fictional room journey and **pending** background confirmation; the later optional poll recorded `SIMULATED` outside the primary clip. The 71.72-second script journey elapsed field includes work beyond the encoded 65-second video and is not its media duration. Neither full temporal/audio review nor a timed human presentation is claimed.

Failures retain a redacted JSON result, available failure screenshot and `deployed-journey-failed.webm`. Existing attempts receive unique suffixes rather than being overwritten. JSON checkpoints are atomically replaced as phases finish. The summary prints the actual paths.

The clip shows the actual page viewport, so Chrome's native address bar is outside the capture. The JSON records the exact `page.url()` and separately verified origin/revision/image; it does not invent a visual URL bar. Screenshots may show the generated **fictional** account names/email during registration, but passwords are password-field masked. No cookies, passwords, tokens, HAR, browser storage-state file, real subscription/recipient details or full private config are written to artifacts. Error messages redact the generated credentials/session values. Raw video is removed after a final copy saves successfully; a cleanup note identifies any retained raw folder.

## Cleanup and failure handling

On failure/timeout, both UI actors close and the retained journey promise settles before cleanup starts, preventing later browser actions from creating a booking after the cleanup snapshot. A `finally` path uses only each fresh recorder's authenticated API session and CSRF token. It lists that owner's selected-date records and cancels only records matching the exact recording date, reserved slot, selected fictional rooms and unique run-purpose marker. It never scans/deletes other users or dates, adjusts capacity directly, modifies infrastructure or touches the resource group. Already cancelled records remain idempotently recorded. Cleanup re-lists its purpose-marked own records, records any active IDs and an explicit verification outcome, then revokes each session and closes browser/API contexts.

Cleanup errors fail the overall command and remain in JSON; they are not hidden by a successful video. The generated fictional account/history rows remain until the already authorized owned-data teardown because the app has no account-deletion API. A hard process termination cannot run finally; the lead must preserve evidence and finish cleanup/teardown within the approved scope. Do not expose or reconstruct credentials from a recording.

The real run passed as a short automated **deployed** app backup. It does not replace another teammate's fresh-clone deployment, live separate-process reservation gates, an eight-minute human rehearsal, real cost evidence or verified infrastructure teardown. Its API/reload evidence for the three recording bookings is separate from the managed-data probe's 22 selected load/core/worker bookings; those three recording IDs were not directly read by that Table probe.

## Preparation checks actually run

```bash
node --check scripts/record_cloud_journey.js
node scripts/record_cloud_journey.js --help
node -p "process.version + ' / Playwright ' + require('playwright/package.json').version"
```

Actual preparation environment: Node v22.14.0 and Playwright 1.65.1. Syntax and help exited 0. Installed API typings include APIRequestContext.storageState for the in-memory session copy. Those preparation checks made no live call. The lead subsequently executed the actual Chrome 158.0.8127.38 journey against the corrected owned HTTPS deployment, installed the missing encoder as above, and retained the successful artifacts and own cleanup result. Source reviewers did not independently repeat the live journey.

Independent source review by the foundation specialist identified private-guard diagnostic leakage, a late-second-browser action race on timeout, and the need for an exact four-room fixture allowlist. All were fixed before execution: exact fixed-message/hash guards, two-actor shutdown plus journey settlement, a final own-record verification snapshot, and strict catalog/search allowlist checks before account writes. These reviews are agent feedback, separate from the lead-operated live result.

A second independent cloud specialist confirmed the exact catalog/search guard after the fix and reported no remaining material issue in the bounded source review. The later [final evidence review](evidence/AZURE_FINAL_EVIDENCE_REVIEW.md) checked the successful recording's deployment/image joins, actual video hash/size, sampled frames and explicit evidence limits. Syntax review alone was never used to establish the live outcomes.
