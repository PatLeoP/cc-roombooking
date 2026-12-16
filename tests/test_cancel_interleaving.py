"""Force the mixed-snapshot cancellation race rather than relying on scheduling."""

from datetime import datetime, timezone

from fastapi.testclient import TestClient
import pytest

from booking_app.config import Settings
from booking_app.main import create_app
from booking_app.store import Change, SQLiteStore


DAY = "2026-12-01"
PASSWORD = "fictional cancellation test password"


def clock():
    return datetime(2026, 11, 30, 7, tzinfo=timezone.utc)


class InterleavingStore(SQLiteStore):
    """Run a second complete cancellation after returning an old booking snapshot."""
    booking_key = None
    after_booking_read = None

    def get(self, partition, key):
        document = super().get(partition, key)
        if self.after_booking_read is not None and key == self.booking_key:
            operation = self.after_booking_read
            self.after_booking_read = None
            operation()
        return document


def login(client):
    response = client.post("/api/auth/login", json={"email": "cancel@example.test", "password": PASSWORD})
    assert response.status_code == 200
    return response.json()["csrf_token"]


@pytest.mark.parametrize("room", ["demo-library-study", "demo-group-small"])
def test_two_http_cancellations_between_booking_and_slot_reads_both_succeed_once(tmp_path, room):
    path = tmp_path / "cancel.sqlite3"
    store_a = InterleavingStore(path)
    store_b = SQLiteStore(path)
    settings = Settings(environment="test", sqlite_path=str(path))
    app_a = create_app(settings=settings, store=store_a, clock=clock)
    app_b = create_app(settings=settings, store=store_b, clock=clock)
    with TestClient(app_a) as a, TestClient(app_b) as b:
        registered = a.post("/api/auth/register", json={"email": "cancel@example.test", "name": "Fictional tester",
                                                       "password": PASSWORD})
        assert registered.status_code == 201
        csrf_a, csrf_b = login(a), login(b)
        created = a.post("/api/bookings", json={"room_id": room, "date": DAY, "slot": "09:00", "party_size": 4},
                         headers={"X-CSRF-Token": csrf_a, "Idempotency-Key": "deterministic-cancel-race"})
        assert created.status_code == 201
        booking_id = created.json()["booking_id"]
        store_a.booking_key = "booking:" + booking_id
        responses_b = []

        def complete_second_cancellation():
            response = b.delete(f"/api/bookings/{booking_id}", params={"date": DAY},
                                headers={"X-CSRF-Token": csrf_b})
            responses_b.append(response)
            assert response.status_code == 200, response.text
            assert store_b.get("date:" + DAY, f"slot:{room}:09:00").data["allocated"] == 0

        store_a.after_booking_read = complete_second_cancellation
        response_a = a.delete(f"/api/bookings/{booking_id}", params={"date": DAY},
                              headers={"X-CSRF-Token": csrf_a})
        assert len(responses_b) == 1
        assert response_a.status_code == responses_b[0].status_code == 200
        assert response_a.json() == responses_b[0].json()
        assert response_a.json()["status"] == "CANCELLED"
        assert store_a.get("date:" + DAY, f"slot:{room}:09:00").data["allocated"] == 0
        events = store_a.query("date:" + DAY, "outbox:")
        assert [event.data["event_type"] for event in events].count("booking.created") == 1
        assert [event.data["event_type"] for event in events].count("booking.cancelled") == 1


@pytest.mark.parametrize("room", ["demo-library-study", "demo-group-small"])
@pytest.mark.parametrize("missing", [False, True])
def test_unchanged_insufficient_or_missing_slot_still_returns_503_without_release(tmp_path, room, missing):
    path = tmp_path / "inconsistent.sqlite3"
    store = SQLiteStore(path)
    settings = Settings(environment="test", sqlite_path=str(path))
    app = create_app(settings=settings, store=store, clock=clock)
    with TestClient(app) as client:
        assert client.post("/api/auth/register", json={"email": "cancel@example.test", "name": "Fictional tester",
                                                     "password": PASSWORD}).status_code == 201
        csrf = login(client)
        created = client.post("/api/bookings", json={"room_id": room, "date": DAY, "slot": "09:00", "party_size": 4},
                              headers={"X-CSRF-Token": csrf, "Idempotency-Key": "corrupt-state-cancellation"})
        assert created.status_code == 201
        booking_id = created.json()["booking_id"]
        partition, slot_key = "date:" + DAY, f"slot:{room}:09:00"
        booking = store.get(partition, "booking:" + booking_id)
        slot = store.get(partition, slot_key)
        store.transact(partition, [Change("delete", slot_key, etag=slot.etag) if missing else
                                  Change("replace", slot_key, {**slot.data, "allocated": 0}, slot.etag)])
        response = client.delete(f"/api/bookings/{booking_id}", params={"date": DAY}, headers={"X-CSRF-Token": csrf})
        assert response.status_code == 503
        current = store.get(partition, "booking:" + booking_id)
        assert current == booking  # Rejected operation did not mutate status, notification, or ETag.
        current_slot = store.get(partition, slot_key)
        assert current_slot is None if missing else current_slot.data["allocated"] == 0
        assert len(store.query(partition, "outbox:")) == 1
