# P1.1–P1.3 local browser acceptance

30 November2026. Independent implementer: foundation_review specialist; lead reviewed UI/domain and authored/executed browser acceptance. Scope: fictional rooms only. Environment: macOS Chrome with Playwright1.65.1; real Uvicorn HTTP servers, isolated file-backed SQLite; Python3.12.16. Desktop1440×1000 and mobile375×812. [Search contract](../SEARCH_API.md).

Command: `PLAYWRIGHT_BROWSERS_PATH=.cache/playwright npm run test:browser` from Final_Project. Package/package-lock pins browser tools. Tests start/stop their own8765/8766 servers and disposable databases; no school/Azure endpoints.

Actual final result: **4 passed in10.2s**, [final raw output](FINAL_BROWSER_TESTS.txt). Earlier run had1 pass/1 failure caused by request interception being unregistered while an asynchronous route was still pending. Fixed the test to await response completion before unregistering; no assertion weakened. A fresh mobile context replaced a Chrome full-page screenshot artifact after viewport resizing while video recording. A later expanded run exposed test cleanup waiting again for an already signal-terminated child (Node exitCode stays null while signalCode is set). Fixed the lifecycle predicate, registered exit waiting before kill, bounded health fetch/shutdown, and reran all4 unchanged acceptance journeys successfully. One intermediate run also timed out during a mobile screenshot/context; the final clean run passed. These harness failures are not hidden app passes. The final mobile screenshots were inspected, as were desktop and own-bookings screenshots.

Verified observable behavior:

- Numeric descending12,8,4,4 and ascending4,12 library order; both room-mode filters; selected controls survive refresh. Search/API regression fixtures also prove stable room-ID ties, party suitability, partial/full libraries, occupied groups, invalid422, private-data exclusion and book/cancel updates.
- Loading, no-results, native invalid-party input and HTTP503 states.503/loading network interception is explicit UI fault injection, not a live storage outage claim.
-375px no horizontal overflow, local controls/cards, keyboard focus/Enter reservation action and Escape dialog close. Desktop and mobile library/group screenshots retained.
- Two separately authenticated browser contexts: stale final-seat and exclusive-room choices conflict after the other user consumes capacity; conflict refreshes search.3+1 shared library seats fills4; a small group still blocks the entire group room. Each user sees only their own bookings.
- A real committed POST response was deliberately dropped, then retried with the same captured idempotency key. Only one booking appeared. Untrusted name/purpose markup remains literal text with no image element. Cancellation releases availability; HTTP/separate-process tests verify cancelling twice cannot release twice.
- Logout clears private UI/session; refresh stays signed out. Separate test stopped the actual Uvicorn process, launched a new one on the same SQLite database, restored the browser session on reload, observed the saved booking, and cancelled it successfully. Container evidence independently proves mounted-volume recreation.

Screenshots: [desktop capacity](browser/desktop-capacity.png), [desktop group](browser/desktop-group.png), [mobile library](browser/mobile-library.png), [mobile group](browser/mobile-group.png), [empty](browser/empty.png), [server error](browser/server-error.png), [own bookings](browser/own-bookings.png), [after process restart](browser/after-process-restart.png).

[Local fictional booking/cancellation recording](browser/fictional-booking-journey.webm). This is an accelerated automated local journey, not the eight-minute presentation or a backup recording of deployed Azure.

Limitations: Chrome only; no screen-reader audit or real Azure ingress/storage. The worker is not deployed; browser status stays pending until processed. Tests/independent review and worker evidence distinguish simulated confirmation receipts from email. Human team rehearsal remains open.
