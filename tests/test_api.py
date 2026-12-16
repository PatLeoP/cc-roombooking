"""HTTP-level release checks for the independent booking backend."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
import pytest

from booking_app.config import Settings
from booking_app.main import create_app
from booking_app.store import SQLiteStore, StorageUnavailable


DAY = "2026-12-01"
PASSWORD = "correct horse campus battery"


@dataclass
class Environment:
    settings: Settings
    store: SQLiteStore
    clock: dict
    app: object
    client: TestClient


@pytest.fixture
def env(tmp_path):
    settings = Settings(environment="test", sqlite_path=str(tmp_path / "bookings.sqlite3"))
    store = SQLiteStore(settings.sqlite_path)
    clock = {"now": datetime(2026, 11, 30, 7, tzinfo=timezone.utc)}
    app = create_app(settings=settings, store=store, clock=lambda: clock["now"])
    with TestClient(app) as client:
        yield Environment(settings, store, clock, app, client)


def register(client, email="alice@example.test", name="Alice Example"):
    response = client.post("/api/auth/register", json={
        "email": email, "name": name, "password": PASSWORD,
    })
    assert response.status_code == 201, response.text
    return response.json()


def login(client, email="alice@example.test"):
    response = client.post("/api/auth/login", json={"email": email, "password": PASSWORD})
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["csrf_token"]
    return data["csrf_token"]


def signed_in(env, email="alice@example.test", client=None):
    client = client or env.client
    register(client, email)
    return login(client, email)


def payload(**overrides):
    result = {
        "room_id": "demo-library-study", "date": DAY, "slot": "09:00",
        "party_size": 1, "purpose": "Group study",
    }
    result.update(overrides)
    return result


def reserve(client, csrf, key="booking-key-0001", **overrides):
    return client.post("/api/bookings", json=payload(**overrides), headers={
        "X-CSRF-Token": csrf, "Idempotency-Key": key,
    })


def cancel(client, csrf, booking_id, day=DAY):
    return client.delete(f"/api/bookings/{booking_id}", params={"date": day}, headers={
        "X-CSRF-Token": csrf,
    })


def slot(client, room_id="demo-library-study", day=DAY, time_slot="09:00"):
    response = client.get("/api/availability", params={"date": day})
    assert response.status_code == 200, response.text
    return next(item for item in response.json()["slots"]
                if item["room_id"] == room_id and item["slot"] == time_slot)


def test_rooms_and_health_expose_demo_catalog_without_personal_data(env):
    response = env.client.get("/api/rooms")
    assert response.status_code == 200
    data = response.json()
    assert data["sample_data"] is True
    assert data["time_zone"] == "Europe/Madrid"
    modes = {room["booking_mode"] for room in data["rooms"]}
    assert modes == {"shared_seats", "exclusive_room"}
    assert "09:00" in data["time_slots"]
    assert env.client.get("/health/live").status_code == 200
    assert env.client.get("/health/ready").status_code == 200


def test_registration_is_persisted_but_does_not_automatically_authenticate(env):
    response = register(env.client, "  Alice@Example.Test ")
    assert "password" not in str(response).lower()
    assert env.client.get("/api/auth/session").status_code == 401
    assert login(env.client, "alice@example.test")
    session = env.client.get("/api/auth/session")
    assert session.status_code == 200
    assert session.json()["user"]["email"] == "alice@example.test"
    assert "password" not in session.text.lower()


def test_duplicate_account_is_rejected(env):
    register(env.client)
    response = env.client.post("/api/auth/register", json={
        "email": "ALICE@EXAMPLE.TEST", "name": "Other", "password": PASSWORD,
    })
    assert response.status_code == 409


@pytest.mark.parametrize("changes", [
    {"password": "short"}, {"email": "not-an-email"}, {"name": "   "},
    {"name": "Alice\nAdmin"}, {"role": "admin"},
])
def test_invalid_or_privilege_injecting_registration_is_rejected(env, changes):
    body = {"email": "alice@example.test", "name": "Alice", "password": PASSWORD}
    body.update(changes)
    response = env.client.post("/api/auth/register", json=body)
    assert response.status_code == 422


def test_login_does_not_accept_wrong_password_or_unknown_account(env):
    register(env.client)
    for email in ["alice@example.test", "missing@example.test"]:
        response = env.client.post("/api/auth/login", json={
            "email": email, "password": "incorrect password",
        })
        assert response.status_code == 401
    assert env.client.get("/api/auth/session").status_code == 401


def test_login_cookie_is_httponly_and_logout_revokes_it(env):
    register(env.client)
    response = env.client.post("/api/auth/login", json={
        "email": "alice@example.test", "password": PASSWORD,
    })
    assert response.status_code == 200
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie
    assert "samesite=" in cookie
    assert "path=/" in cookie
    csrf = response.json()["csrf_token"]
    old_cookies = dict(env.client.cookies)
    assert env.client.post("/api/auth/logout", headers={"X-CSRF-Token": csrf}).status_code == 204
    assert env.client.get("/api/auth/session").status_code == 401
    env.client.cookies.update(old_cookies)
    assert env.client.get("/api/auth/session").status_code == 401


def test_session_expiry_uses_persistent_session_deadline(env):
    signed_in(env)
    env.clock["now"] += timedelta(hours=9)
    assert env.client.get("/api/auth/session").status_code == 401


def test_signing_in_again_rotates_and_revokes_the_previous_session(env):
    signed_in(env)
    old_cookies = dict(env.client.cookies)
    login(env.client)
    new_cookies = dict(env.client.cookies)
    assert old_cookies != new_cookies
    env.client.cookies.clear()
    env.client.cookies.update(old_cookies)
    assert env.client.get("/api/auth/session").status_code == 401
    env.client.cookies.clear()
    env.client.cookies.update(new_cookies)
    assert env.client.get("/api/auth/session").status_code == 200


def test_csrf_token_from_a_different_session_is_rejected(env):
    signed_in(env)
    with TestClient(env.app) as other:
        other_csrf = signed_in(env, "bob@example.test", other)
        response = reserve(env.client, other_csrf)
    assert response.status_code == 403
    assert slot(env.client)["remaining_seats"] == 4


def test_account_request_rate_limit_persists_and_recovers_after_window(env):
    for _ in range(20):
        response = env.client.post("/api/auth/login", json={
            "email": "missing@example.test", "password": "incorrect password",
        })
        assert response.status_code == 401
    response = env.client.post("/api/auth/login", json={
        "email": "missing@example.test", "password": "incorrect password",
    })
    assert response.status_code == 429
    env.clock["now"] += timedelta(minutes=1)
    response = env.client.post("/api/auth/login", json={
        "email": "missing@example.test", "password": "incorrect password",
    })
    assert response.status_code == 401


def test_cookie_mutations_require_csrf_and_reject_foreign_origin(env):
    csrf = signed_in(env)
    for headers in [
        {"Idempotency-Key": "csrf-missing-key"},
        {"Idempotency-Key": "csrf-wrong-key", "X-CSRF-Token": "wrong"},
        {"Idempotency-Key": "foreign-origin-key", "X-CSRF-Token": csrf,
         "Origin": "https://untrusted.example"},
    ]:
        response = env.client.post("/api/bookings", json=payload(), headers=headers)
        assert response.status_code == 403
    response = env.client.post("/api/bookings", json=payload(), headers={
        "Idempotency-Key": "same-origin-key", "X-CSRF-Token": csrf,
        "Origin": "http://testserver",
    })
    assert response.status_code == 201, response.text


def test_cross_origin_login_is_rejected(env):
    register(env.client)
    response = env.client.post("/api/auth/login", json={
        "email": "alice@example.test", "password": PASSWORD,
    }, headers={"Origin": "https://untrusted.example"})
    assert response.status_code == 403
    assert env.client.get("/api/auth/session").status_code == 401


def test_unauthenticated_mutations_and_private_list_are_rejected(env):
    assert reserve(env.client, "untrusted-token").status_code == 401
    assert env.client.get("/api/bookings", params={"date": DAY}).status_code == 401
    assert cancel(env.client, "untrusted-token", "a" * 32).status_code == 401


def test_library_allows_seat_sharing_only_up_to_capacity(env):
    csrf = signed_in(env)
    first = reserve(env.client, csrf, party_size=3)
    assert first.status_code == 201, first.text
    assert first.json()["booking_mode"] == "shared_seats"
    assert first.json()["allocation"] == 3
    assert slot(env.client)["remaining_seats"] == 1
    assert reserve(env.client, csrf, key="over-capacity-key", party_size=2).status_code == 409
    last = reserve(env.client, csrf, key="last-library-seat", party_size=1)
    assert last.status_code == 201
    assert slot(env.client)["remaining_seats"] == 0
    assert slot(env.client)["available"] is False


def test_group_room_is_exclusive_even_when_group_is_smaller_than_capacity(env):
    csrf = signed_in(env)
    first = reserve(env.client, csrf, room_id="demo-group-small", party_size=1)
    assert first.status_code == 201, first.text
    booking = first.json()
    assert booking["booking_mode"] == "exclusive_room"
    assert booking["party_size"] == 1
    assert booking["allocation"] == 4
    state = slot(env.client, "demo-group-small")
    assert state["available"] is False
    assert state["remaining_seats"] is None
    second = reserve(env.client, csrf, key="second-group-key", room_id="demo-group-small")
    assert second.status_code == 409


def test_idempotency_returns_same_record_and_rejects_changed_payload(env):
    csrf = signed_in(env)
    original = reserve(env.client, csrf)
    repeat = reserve(env.client, csrf)
    assert original.status_code == 201
    assert repeat.status_code == 200
    assert repeat.json()["booking_id"] == original.json()["booking_id"]
    assert slot(env.client)["remaining_seats"] == 3
    changed = reserve(env.client, csrf, party_size=2)
    assert changed.status_code == 409
    another_date = reserve(env.client, csrf, date="2026-12-02")
    assert another_date.status_code == 201
    assert another_date.json()["booking_id"] != original.json()["booking_id"]


def test_cancel_is_idempotent_preserves_history_and_releases_library_seats(env):
    csrf = signed_in(env)
    response = reserve(env.client, csrf, party_size=3)
    booking_id = response.json()["booking_id"]
    first = cancel(env.client, csrf, booking_id)
    repeat = cancel(env.client, csrf, booking_id)
    assert first.status_code == repeat.status_code == 200
    assert first.json()["status"] == repeat.json()["status"] == "CANCELLED"
    assert slot(env.client)["remaining_seats"] == 4
    records = env.client.get("/api/bookings", params={"date": DAY}).json()["bookings"]
    assert len(records) == 1
    assert records[0]["status"] == "CANCELLED"
    replay = reserve(env.client, csrf, party_size=3)
    assert replay.status_code == 200
    assert replay.json()["status"] == "CANCELLED"
    assert slot(env.client)["remaining_seats"] == 4


def test_cancelling_group_booking_reopens_whole_room(env):
    csrf = signed_in(env)
    response = reserve(env.client, csrf, room_id="demo-group-small", party_size=2)
    assert cancel(env.client, csrf, response.json()["booking_id"]).status_code == 200
    assert slot(env.client, "demo-group-small")["available"] is True
    replacement = reserve(env.client, csrf, key="replacement-group-key", room_id="demo-group-small")
    assert replacement.status_code == 201


def test_ownership_is_enforced_by_server_and_availability_does_not_leak_details(env):
    csrf = signed_in(env)
    response = reserve(env.client, csrf, purpose="Private research purpose")
    assert response.status_code == 201
    booking_id = response.json()["booking_id"]
    with TestClient(env.app) as other:
        other_csrf = signed_in(env, "bob@example.test", other)
        listed = other.get("/api/bookings", params={"date": DAY})
        assert listed.status_code == 200
        assert listed.json()["bookings"] == []
        assert cancel(other, other_csrf, booking_id).status_code in {403, 404}
        forged = reserve(other, other_csrf, key="forged-owner-key", user_id=response.json()["user_id"])
        assert forged.status_code == 422
    public = env.client.get("/api/availability", params={"date": DAY})
    assert public.status_code == 200
    for private_value in ["alice@example.test", "Alice Example", "Private research purpose", booking_id]:
        assert private_value not in public.text


@pytest.mark.parametrize("changes,expected", [
    ({"date": "not-a-date"}, 422),
    ({"date": "2026-11-29"}, 422),
    ({"date": "2027-01-01"}, 422),
    ({"date": "2026-11-30", "slot": "08:00"}, 422),
    ({"slot": "07:00"}, 422),
    ({"slot": "09:30"}, 422),
    ({"room_id": "invented-room"}, 404),
    ({"party_size": 0}, 422),
    ({"party_size": 5}, 422),
    ({"party_size": True}, 422),
    ({"purpose": " "}, 422),
    ({"purpose": "x" * 201}, 422),
    ({"booking_mode": "shared_seats"}, 422),
    ({"student_email": "someone-else@example.test"}, 422),
])
def test_invalid_booking_input_is_rejected(env, changes, expected):
    csrf = signed_in(env)
    response = reserve(env.client, csrf, **changes)
    assert response.status_code == expected, response.text
    assert slot(env.client)["remaining_seats"] == 4


def test_missing_or_invalid_idempotency_key_cannot_allocate_capacity(env):
    csrf = signed_in(env)
    no_key = env.client.post("/api/bookings", json=payload(), headers={"X-CSRF-Token": csrf})
    assert no_key.status_code == 422
    assert reserve(env.client, csrf, key="short").status_code == 422
    assert reserve(env.client, csrf, key="invalid key spaces").status_code == 422
    assert slot(env.client)["remaining_seats"] == 4


def test_sessions_and_reservations_survive_an_application_restart(env):
    csrf = signed_in(env)
    response = reserve(env.client, csrf)
    booking_id = response.json()["booking_id"]
    app = create_app(settings=env.settings, clock=lambda: env.clock["now"])
    with TestClient(app) as restarted:
        restarted.cookies.update(dict(env.client.cookies))
        session = restarted.get("/api/auth/session")
        assert session.status_code == 200
        records = restarted.get("/api/bookings", params={"date": DAY})
        assert records.status_code == 200
        assert [item["booking_id"] for item in records.json()["bookings"]] == [booking_id]
        assert slot(restarted)["remaining_seats"] == 3


def test_unavailable_storage_is_reported_and_not_treated_as_empty_data(env, monkeypatch):
    def unavailable(*args, **kwargs):
        raise StorageUnavailable("sensitive internal diagnostic")

    monkeypatch.setattr(env.store, "query", unavailable)
    response = env.client.get("/api/availability", params={"date": DAY})
    assert response.status_code == 503
    assert "sensitive internal diagnostic" not in response.text
    monkeypatch.setattr(env.store, "ping", unavailable)
    assert env.client.get("/health/ready").status_code == 503
    assert env.client.get("/health/live").status_code == 200


def test_failed_registration_write_never_returns_success(env, monkeypatch):
    def unavailable(*args, **kwargs):
        raise StorageUnavailable("write failed")

    monkeypatch.setattr(env.store, "transact", unavailable)
    response = env.client.post("/api/auth/register", json={
        "email": "alice@example.test", "name": "Alice", "password": PASSWORD,
    })
    assert response.status_code == 503


def test_failed_booking_write_never_confirms_or_consumes_capacity(env, monkeypatch):
    csrf = signed_in(env)
    real_transact = env.store.transact

    def fail_booking_write(partition, changes):
        if partition.startswith("date:"):
            raise StorageUnavailable("booking write failed")
        return real_transact(partition, changes)

    monkeypatch.setattr(env.store, "transact", fail_booking_write)
    response = reserve(env.client, csrf, party_size=3)
    assert response.status_code == 503
    assert slot(env.client)["remaining_seats"] == 4
    records = env.client.get("/api/bookings", params={"date": DAY})
    assert records.status_code == 200
    assert records.json()["bookings"] == []

