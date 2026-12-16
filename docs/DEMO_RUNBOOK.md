# Eight-minute demo and rehearsal runbook

Originally prepared on 30 November 2026 for P2.3. The group has completed its presentation. This runbook preserves the planned sequence and technical demo evidence. Use only fictional project accounts and fictional rooms. The optional school connector stays inactive.

The [corrected Azure run](evidence/AZURE_DEMO_VERIFICATION.md) is verified and retired. [API acceptance](evidence/AZURE_APP_ACCEPTANCE.json) passed **76 checks / 100 HTTPS requests**, with zero unexpected 5xx; the worker booking reached `SIMULATED` after **52.421 seconds**. The [managed-data read](evidence/AZURE_MANAGED_DATA.json) observed **22 bookings / 5 slots / 44 outbox events / 44 receipts**, and the [event correlation](evidence/AZURE_EVENT_PATH_CORRELATION.json) joins the exact worker event to its successful Queue invocation. The 22 Table-selected bookings exclude the recording's three bookings. A [65-second deployed backup](evidence/azure/deployed-journey-20261130113011314-495913.webm) and [sampled QA](evidence/AZURE_RECORDING_QA.json) are retained. [Final cleanup](evidence/AZURE_FINAL_CLEANUP.json) verified all **26 manifest entries removed**, zero project resources/budgets/scoped roles, and original group metadata preserved: deletion verified **12:13:37 UTC**, summary recorded **12:14 UTC**. The historical URLs are deleted; no app is being kept online.

The [cloud workload](evidence/azure/CLOUD_LOAD.json) made **18 bookings / 42 expected conflicts / 138 measured requests**. Its p95 **2880.838 ms failed** the predeclared 1000 ms target; allocation invariants, no-unexpected-5xx and own cleanup passed. Corrected-source suites passed **379 tests on each runtime** ([Python 3.12](evidence/FINAL_CLOUD_PYTHON312_TESTS.txt), [Python 3.14](evidence/FINAL_CLOUD_PYTHON314_TESTS.txt)). The [first run](evidence/AZURE_FIRST_RUN_APP_ACCEPTANCE.json) remains historical **core PASS / worker TIMEOUT / overall FAIL**; its separate [cleanup](evidence/AZURE_FIRST_RUN_CLEANUP.json) removed 25 manifest resources plus the attributed platform action group. None of these results establishes a human rehearsal or actual spend amount.

## Presentation and demo evidence

The group presented at **IE University Tower / Madrid**. The [team roster and final handoff roles](../README.md#10-team) are in the report.

The graded live demo must show a deployed Azure system. The completed demo's endpoint is retired; any later live assessment needs a fresh verified deployment within its applicable approved target and spending boundary. The retained deployed recording is a backup, not a promise that the old URL will work. The table below summarizes the retained evidence.

| Required fact | Current status |
| --- | --- |
| Presentation | Completed at IE University Tower / Madrid, as reported by the group. |
| Subscription host and authorized region/group/spending boundary | Supplied privately; Spain Central bounded demo approved; each run retains its target/budget readback guards |
| Public HTTPS app URL and ready revision | Corrected HTTPS app was verified; historical ready revision `roomdemo6ac741-web--0000001` is now deleted. See [infrastructure readback](evidence/AZURE_INFRASTRUCTURE_VERIFICATION.json). |
| Own ACR image tag and digest | Own image/revision match; digest `sha256:672abd546b7968909ed81c3968ed6ea35cce243be1cee818df0c054b53ab5f91`. Registry removed after evidence capture. |
| Actual managed Table booking persistence | 22 allowlisted bookings, 5 slots, 44 events and matching receipts read through the existing app MI; sequential reads, not an atomic/full-account audit. Recording's three bookings have separate API/reload evidence. |
| Timer/Queue invocation and durable receipt IDs | Three Functions registered; actual timer and Queue executions observed. Exact event/receipt/queue join retained; timer counts are not an event-specific distributed trace. `SIMULATED` is not email. |
| Cloud workload | 20 logical clients × 3 iterations; p95 2880.838 ms **FAIL**; invariants, zero unexpected 5xx and own cleanup PASS. |
| Price scenario vs Cost Management export | Scenario prepared; [final filtered query](evidence/AZURE_FINAL_COST_QUERY.json) returned 429. Actual amount unavailable, not zero. |
| Deployed backup recording | 65 seconds at 1440×960; [canonical result](evidence/azure/DEPLOYED_JOURNEY.json) PASS, sampled metadata/frame QA retained; full human playback/rehearsal unverified. |
| Resource removal | Both runs removed; corrected run all 26 entries deleted, resources/budgets/scoped roles zero, original group preserved. |

Open two isolated browser profiles/contexts for fictional users A and B, plus the evidence diagram and redacted Azure service/Function log view. Choose an unstarted hourly slot on a fresh date within the horizon; do not delete unrelated bookings to prepare. Avoid displaying passwords, cookies, CSRF tokens, account keys, or personal billing identifiers. Show the application's actual status labels: a background `SIMULATED` result means a stored simulation receipt, **no email sent**.

Run health/readiness and the main path before class. Confirm the selected room/date/slot is free. The 30-day date horizon means old recordings/test dates must not be reused blindly. Prewarm deliberately for the timed demo, then state that cold starts remain a tradeoff of scale-to-zero. Prepare the backup recording on the same deployed revision and date, with a legible URL and result, without passwords or tokens.

## Eight-minute sequence

| Time | Demonstration and narration | Evidence/acceptance |
| --- | --- | --- |
| 0:00–0:40 | Explain the student problem: finding a suitable available space is slow when room lists cannot be sorted. Explain shared library seats and exclusive group rooms. State that this is fictional inventory. | No claim of school SSO, real room data, or school-site bookings. |
| 0:40–1:25 | Walk through browser → containerized web app → managed Tables, with transactional outbox → timer → Queue → queue-triggered Function → stored receipt. Identify own ACR and managed identities. | Show deployed inventory/revision/digest, not only service logos. Explain each service's real work and its AWS counterpart. |
| 1:25–2:10 | Set the future date/slot and party size. Switch capacity low/high and availability-first; filter library/group independently. Show total capacity, library remaining seats, and whole-room exclusivity. | Visible numeric order matches the search API; controls stay selected after refresh. |
| 2:10–3:20 | In A, reserve **3 seats** in the four-seat fictional library. In B, refresh and reserve the remaining **1 seat**. Show zero remaining and separate owner lists. | Two independent bookings share exactly four seats. Private purpose/account details never appear in public search or the other user's list. |
| 3:20–4:20 | In B, open a reservation dialog for the free four-seat group room and leave it unsubmitted. In A, reserve it for **2 people**. In B, confirm the now-stale dialog; show the conflict and refreshed unavailable result. | The smaller group consumes the entire group room. The stale request never creates a second group booking; conflict is clear. |
| 4:20–5:05 | Show A's own bookings and cancel a library/group booking before its start. Refresh B's search to show seats/room released. Mention retry-safe creation/cancellation, supported by the retained race tests. | Allocation releases once; history remains cancelled. Do not repeatedly click if the UI has disabled a completed action. |
| 5:05–6:00 | Show a committed booking event and actual timer/Queue invocation evidence producing a stored receipt. Explain suppressed creation and separate cancellation receipts where relevant. | Use the retained exact event/receipt/Queue join. The primary video shows pending confirmation; its later optional poll observed `SIMULATED` outside the clip. Do not invent an event-specific timer-to-Queue trace. |
| 6:00–6:50 | Explain the price scenario, unavailable actual spend, serial main-path model and background lag/failure model. | Final Cost Management query returned 429; no amount or zero-spend claim. [Exact SLA qualification](evidence/AZURE_SLA_QUALIFICATION.md) excludes credit-funded purchases under the reviewed terms; 99.85005% is conditional comparison arithmetic, not a contractual application SLA. Budget alerts are not caps. |
| 6:50–7:35 | Defend the atomic Table transaction + outbox decision: a committed reservation retains event intent despite worker failure. Change one decision: coarse date partition/full historical outbox scan becomes an indexed/paged dispatch path with retention as history grows. | Quote the approximate 100-events/minute dispatcher ceiling and Table partition target as estimates/limits, separate from local/deployed measurements. |
| 7:35–8:00 | State limitations: fictional accounts, no school connector, simulated notifications, single-region LRS, untested restore and the failed one-second cloud p95 target. Confirm verified teardown and reproduction instructions, then stop. | Finish inside eight minutes; reserve three minutes for questions. A 65-second automated clip is not an eight-minute human rehearsal. |

Do not wait silently for the timer during the eight minutes. A separate teammate can observe the pending event while the presenter continues. A pre-recorded **deployed** receipt trace can back up a slow invocation, with its timestamp and limitation clearly stated.

## Three-minute questions preparation

Every member should answer these in their own words without AI during Session 14 questions:

- Why do library and group allocation differ, and what makes concurrent requests safe across replicas?
- Which exact rows are atomic, why are they colocated, and what do ETags/idempotency protect?
- What survives an app restart? What happens if Tables or the Queue is unavailable?
- Why can a duplicate queue delivery occur, and why is a simulated receipt different from email delivery?
- Who can read bookings, where do session/CSRF checks occur, and which managed identity gets which scoped role?
- What is the biggest fixed cost, what was actually spent, and why is a budget alert not a hard cap?
- What becomes hot first: password work, a slot/date partition, historical dispatch scan, or the replica cap? What measurements support the answer?
- How would you recover a failed event or deleted application data, and what is still untested?

Assign a teammate other than the deployment author to execute the fresh-clone deployment/teardown guide. A Codex agent review is not that required human rehearsal.

## Backup recording and fallback honesty

The retained [fictional local journey](evidence/browser/fictional-booking-journey.webm) remains local browser/SQLite evidence. The actual deployed backup is the [65-second corrected-run video](evidence/azure/deployed-journey-20261130113011314-495913.webm), with [canonical passing record](evidence/azure/DEPLOYED_JOURNEY.json), [original passing nonce record](evidence/azure/DEPLOYED_JOURNEY-20261130113011314-495913.json) and [sampled playback QA](evidence/AZURE_RECORDING_QA.json). It shows sorting, both modes, stale conflicts and cancellation/reload against Azure. The recorded viewport excludes Chrome's address bar; the JSON records the actual URL/revision/image. Do not claim a visible browser URL bar.

QA checked decode metadata and frames at 15/35/55 seconds, not full temporal/audio playback. Background confirmation is pending in those frames; a later optional poll recorded `SIMULATED` outside the primary clip. Direct Table inspection covers 22 other allowlisted load/core/worker bookings, not the recording's three rows. Review the complete clip and separate matched event evidence before class; keep the fictional inventory and no-email limits clear.

If a fresh live system is unavailable at assessment time, state that the verified demo was deliberately torn down and use its deployed recording as retained evidence. Use the deployment record to distinguish the retired Azure URL from the local recording.

## Rehearsal record to complete

- [ ] Fresh-clone deploy by a different teammate completed and evidenced.
- [x] Two automated fictional browser contexts exercised the verified deployed revision; actual journey/own cleanup retained.
- [x] Timer/Queue execution and the exact worker event/receipt/Queue join observed in Azure.
- [ ] Cost Management actuals and price assumptions reconciled.
- [ ] Full run timed at eight minutes or less; actual elapsed time and cuts recorded.
- [ ] Three-minute practice questions answered by every member without AI.
- [x] Deployed 65-second backup captured; decode metadata and three sampled frames checked.
- [ ] Full backup playback/audio and presentation handoffs reviewed by the human group.
- [x] Both runs cleaned up; final corrected-run removal verified with original group preserved and recovery state retained.

See the [corrected-run evidence](evidence/AZURE_DEMO_VERIFICATION.md) and [course checklist](COURSE_ACCEPTANCE.md) for the retained results. The live endpoints are retired. For any future deployment, follow the [deployment guide](../infra/README.md).
