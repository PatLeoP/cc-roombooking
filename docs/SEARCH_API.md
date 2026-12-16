# Room search contract

Agreed 30 November 2026 for P1.1–P1.3. Fictional room data only.

`GET /api/rooms/search?date=YYYY-MM-DD&slot=10:00&party_size=2&sort=availability`

Required: local `date` and hourly `slot` from `/api/rooms`. Optional `party_size` integer 1–100 (default 1), `booking_mode` (`shared_seats` or `exclusive_room`), `available_only` boolean (default false), and `sort` (`availability`, `capacity_asc`, `capacity_desc`; default availability). Bad sorts, filters, dates, slots, and party sizes return 422. Storage failure returns 503.

Response: `{date, slot, party_size, sort, sample_data: true, time_zone: "Europe/Madrid", rooms: [...]}`. Each result merges public room fields (`id`, `name`, `campus`, numeric `capacity`, `booking_mode`) with `remaining_seats` (integer for libraries, null for group rooms), `available` (for this party), `suitable` (party fits total capacity), and `configuration_review_required`.

Library availability requires remaining seats >= party size. Group-room availability requires no allocation and party size <= total capacity. Started slots and configuration mismatches are unavailable. Availability sorting uses available first, then capacity ascending, then room ID ascending. Capacity sorts use numeric capacity only (ascending or descending), then room ID ascending. Filtering is independent: mode filters rooms; available_only removes unavailable results. All room-ID ties are ascending even for descending capacity. Public search returns no users, email, purpose, or booking/event identifiers.

Search is advisory. POST booking retains atomic allocation, CSRF/session ownership, and date-scoped idempotency; a stale result can return 409. Refresh search after booking, cancellation, or conflict. The UI persists query controls in URL parameters, never credentials/tokens.
