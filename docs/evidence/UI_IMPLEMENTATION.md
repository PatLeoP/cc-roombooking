# P1.2/P1.3 interface implementation handback

Date: 30 November 2026. Author: Codex `foundation_review` specialist, now assigned interface ownership. Files owned: `src/web/booking_app/static/index.html`, `styles.css`, `app.js`, `tests/test_ui_contract.py`, and this evidence record. The lead owns HTTP route mounting, shared code, dependencies, task status, browser verification, and independent approval.

The interface is a local semantic HTML/CSS/vanilla JavaScript application. It uses the frozen [room search contract](../SEARCH_API.md), a light ink/blue palette, desktop search sidebar/results layout, and a stacked mobile layout. All assets are local; no font/CDN/framework dependency was introduced. The Superdesign skill and direct-authoring instructions were read; the lead handled the remote CLI preflight separately. The landing-page-specific design skill explicitly excludes product interfaces and was not applied.

Implemented flows:

- Selected date, slot, party size, room mode, available-only filter, and sort persist in URL parameters. Catalog metadata supplies the valid local date range and slots. The initial slot follows Madrid time.
- Search shows numeric total capacity, library remaining seats, group exclusivity, suitability, availability, and explicit fictional-project context. Loading, empty, invalid native input, service error, and retry states are present. Request versions and abort controllers discard stale search/booking-list responses.
- Native dialogs support sign in and explicit registration followed by login; logout, persistent session restoration, CSRF headers, own bookings by selected date, reservation confirmation, cancellation, and conflict refresh are connected to the API.
- CSRF/session details remain in JavaScript memory and HttpOnly cookies; credentials/tokens never enter URLs or browser storage. Untrusted values use DOM `textContent`, never HTML interpolation. Native form labels, keyboard controls, focus indicators, a skip link, live regions, and reduced-motion handling are included.
- A pending booking payload retains the same idempotency key after network/503 uncertainty. A readable successful response resolves that intent, so a later explicit reservation after cancellation can use the same purpose and receive a new key. Double submission is disabled during work. Close/Escape cannot hide an in-flight account/reservation mutation.
- Notification statuses distinguish simulated confirmation with **no email**, queued/pending processing, suppression, and operator-recovery failure. A cancellation notification status, when present, is shown separately.

## Checks actually run

Environment: project Python 3.14.7 virtual environment and installed Node.js. Commands from `Final_Project/`:

```text
node --check src/web/booking_app/static/app.js
exit 0

.venv/bin/python -m pytest tests/test_ui_contract.py --basetemp=.cache/pytest-ui
4 passed, 1 warning in 1.22s
```

The four HTTP/document checks verify labelled controls/unique IDs and fictional context, local loadable static assets and blocked traversal, unchanged API authentication requirements plus date metadata, and that registered unsafe account text cannot enter the static HTML. The existing Starlette/httpx TestClient deprecation warning remains. These tests do **not** prove JavaScript execution, visual layout, keyboard behavior, safe dynamic rendering, two-user conflicts, or cloud behavior.

Browser acceptance, screenshots at desktop/375px, failure/empty states, two-user shared/exclusive journeys, ambiguous-response retry, cancellation/rebooking, restart/logout behavior, and integrated regressions remain with the lead. Do not check off P1.2/P1.3 from this handback alone. No Azure, real email, school credentials, or real campus bookings were used.
