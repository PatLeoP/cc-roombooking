from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import date, datetime, timezone
import multiprocessing

import pytest

from booking_app.catalog import ROOMS
from booking_app.models import BookingRequest
from booking_app.service import BookingError, BookingService
from booking_app.store import SQLiteStore, StorageUnavailable

DAY = date(2026, 12, 1)
NOW = datetime(2026, 11, 30, 7, tzinfo=timezone.utc)


def fixed_clock():
    return NOW


def request(room_id="demo-library-study", party_size=1, **values):
    return BookingRequest(room_id=room_id, date=DAY, slot="09:00", party_size=party_size, **values)


def process_reservation(path, room_id, user_id, gate, result):
    service = BookingService(SQLiteStore(path), clock=fixed_clock)
    gate.wait(timeout=15)
    try:
        booking, _ = service.create(user_id, request(room_id, 3), f"request-{user_id}")
        result.put((201, booking["allocation"]))
    except BookingError as error:
        result.put((error.status, 0))


@pytest.mark.parametrize("room_id", ["demo-library-study", "demo-group-small"])
def test_separate_processes_cannot_overallocate(tmp_path, room_id):
    path = str(tmp_path / "shared.sqlite3")
    store = SQLiteStore(path)
    context = multiprocessing.get_context("spawn")
    gate = context.Event()
    result = context.Queue()
    processes = [context.Process(target=process_reservation,
                                args=(path, room_id, f"user-{i}", gate, result)) for i in range(2)]
    try:
        for process in processes:
            process.start()
        gate.set()
        outcomes = [result.get(timeout=30) for _ in processes]
        for process in processes:
            process.join(timeout=15)
            assert process.exitcode == 0
        assert sorted(status for status, _ in outcomes) == [201, 409]
        assert sum(allocation for _, allocation in outcomes) <= 4
        assert len(store.query(f"date:{DAY}", "booking:")) == 1
        assert len(store.query(f"date:{DAY}", "outbox:")) == 1
    finally:
        for process in processes:
            if process.is_alive():
                process.terminate()
                process.join(timeout=5)
        result.close()


def test_atomic_outbox_and_replay_survive_catalog_removal(tmp_path):
    store = SQLiteStore(tmp_path / "booking.sqlite3")
    service = BookingService(store, clock=fixed_clock)
    original, created = service.create("alice", request(), "reservation-1")
    assert created
    service.rooms.clear()
    replay, created = service.create("alice", request(), "reservation-1")
    assert not created
    assert replay == original
    events = store.query(f"date:{DAY}", "outbox:")
    assert len(events) == 1
    assert events[0].data["booking_id"] == original["booking_id"]
    assert events[0].data["status"] == "PENDING"


def test_catalog_mismatch_is_unavailable_but_can_cancel_original_allocation(tmp_path):
    store = SQLiteStore(tmp_path / "booking.sqlite3")
    service = BookingService(store, clock=fixed_clock)
    booking, _ = service.create("alice", request(party_size=2), "reservation-1")
    service.rooms["demo-library-study"] = replace(
        service.rooms["demo-library-study"], booking_mode="exclusive_room", capacity=8
    )
    slot = next(item for item in service.availability(DAY)
                if item["room_id"] == "demo-library-study" and item["slot"] == "09:00")
    assert not slot["available"] and slot["configuration_review_required"]
    cancelled = service.cancel("alice", DAY, booking["booking_id"])
    assert cancelled["status"] == "CANCELLED"
    assert store.get(f"date:{DAY}", "slot:demo-library-study:09:00").data["allocated"] == 0


def test_simultaneous_retries_commit_one_booking_and_event(tmp_path):
    path = tmp_path / "booking.sqlite3"
    SQLiteStore(path)

    def create(_):
        return BookingService(SQLiteStore(path), clock=fixed_clock).create(
            "alice", request(), "reservation-1"
        )[0]["booking_id"]

    with ThreadPoolExecutor(max_workers=4) as pool:
        ids = list(pool.map(create, range(4)))
    assert len(set(ids)) == 1
    store = SQLiteStore(path)
    assert len(store.query(f"date:{DAY}", "booking:")) == 1
    assert len(store.query(f"date:{DAY}", "outbox:")) == 1


def test_simultaneous_cancellations_and_creates_preserve_capacity(tmp_path):
    path = tmp_path / "booking.sqlite3"
    service = BookingService(SQLiteStore(path), clock=fixed_clock)
    booking, _ = service.create("alice", request(party_size=4), "reservation-1")

    def change(operation):
        other = BookingService(SQLiteStore(path), clock=fixed_clock)
        try:
            if operation == "cancel":
                other.cancel("alice", DAY, booking["booking_id"])
            else:
                other.create("bob", request(party_size=4), "reservation-2")
            return 200
        except BookingError as error:
            return error.status

    with ThreadPoolExecutor(max_workers=3) as pool:
        outcomes = list(pool.map(change, ["cancel", "cancel", "create"]))
    assert outcomes[:2] == [200, 200]
    assert outcomes[2] in {200, 409}
    service.create("bob", request(party_size=4), "reservation-2")
    store = SQLiteStore(path)
    assert store.get(f"date:{DAY}", "slot:demo-library-study:09:00").data["allocated"] == 4
    records = [doc.data for doc in store.query(f"date:{DAY}", "booking:")]
    assert sum(record["allocation"] for record in records if record["status"] == "CONFIRMED") == 4
    assert len(store.query(f"date:{DAY}", "outbox:")) == 3


def test_failed_commit_does_not_confirm_or_leave_event_intent(tmp_path):
    class FailingStore(SQLiteStore):
        def transact(self, partition, changes):
            raise StorageUnavailable("Injected unavailable transaction")

    store = FailingStore(tmp_path / "booking.sqlite3")
    service = BookingService(store, clock=fixed_clock)
    with pytest.raises(StorageUnavailable):
        service.create("alice", request(), "reservation-1")
    assert store.query(f"date:{DAY}") == []


def test_cancellation_after_start_is_rejected(tmp_path):
    store = SQLiteStore(tmp_path / "booking.sqlite3")
    service = BookingService(store, clock=fixed_clock)
    booking, _ = service.create("alice", request(), "reservation-1")
    service.clock = lambda: datetime(2026, 12, 1, 8, tzinfo=timezone.utc)
    with pytest.raises(BookingError) as error:
        service.cancel("alice", DAY, booking["booking_id"])
    assert error.value.status == 409
