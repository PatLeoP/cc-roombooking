"""Observable search ordering and fail-closed stored-allocation regressions."""

from datetime import date, datetime, timezone

from fastapi.testclient import TestClient
import pytest

from booking_app.catalog import Room
from booking_app.config import Settings
from booking_app.main import create_app
from booking_app.models import BookingRequest
from booking_app.service import BookingError, BookingService
from booking_app.store import Change, SQLiteStore, StorageUnavailable


DAY = date(2026, 12, 1)
NOW = datetime(2026, 11, 30, 7, tzinfo=timezone.utc)
# Deliberately scrambled; neither insertion nor lexical capacity order is correct.
ROOMS = (
    Room("library-12", "Fictional library 12", "Demo", 12, "shared_seats"),
    Room("group-8-b", "Fictional group 8 B", "Demo", 8, "exclusive_room"),
    Room("library-4", "Fictional library 4", "Demo", 4, "shared_seats"),
    Room("group-4", "Fictional group 4", "Demo", 4, "exclusive_room"),
    Room("library-8", "Fictional library 8", "Demo", 8, "shared_seats"),
    Room("group-8-a", "Fictional group 8 A", "Demo", 8, "exclusive_room"),
)


@pytest.fixture
def setup(tmp_path):
    store = SQLiteStore(tmp_path / "search.sqlite3")
    settings = Settings(environment="test", sqlite_path=str(store.path))
    app = create_app(settings=settings, store=store, clock=lambda: NOW)
    service = app.state.service
    service.rooms = {room.id: room for room in ROOMS}
    with TestClient(app) as client:
        yield store, service, client


def reserve(service, room_id, party_size=1, key=None):
    return service.create("private-user", BookingRequest(
        room_id=room_id, date=DAY, slot="10:00", party_size=party_size,
        purpose="Private purpose must not appear in search",
    ), key or f"reserve-{room_id}")[0]


def get_search(client, **overrides):
    params = {"date": DAY.isoformat(), "slot": "10:00", "party_size": 2}
    params.update(overrides)
    return client.get("/api/rooms/search", params=params)


def ids(items):
    return [item["id"] for item in items]


@pytest.mark.parametrize("sort,expected", [
    ("capacity_asc", ["group-4", "library-4", "group-8-a", "group-8-b", "library-8", "library-12"]),
    ("capacity_desc", ["library-12", "group-8-a", "group-8-b", "library-8", "group-4", "library-4"]),
])
def test_capacity_sort_is_numeric_with_ascending_room_id_ties(setup, sort, expected):
    _, service, client = setup
    reserve(service, "group-4")
    response = get_search(client, sort=sort)
    assert response.status_code == 200, response.text
    data = response.json()
    assert ids(data["rooms"]) == expected
    assert data["sort"] == sort
    assert data["sample_data"] is True
    assert data["time_zone"] == "Europe/Madrid"
    assert data["date"] == DAY.isoformat() and data["slot"] == "10:00"


def test_availability_sort_uses_party_remaining_capacity_and_group_exclusion(setup):
    _, service, client = setup
    reserve(service, "library-4", 3)  # One remaining seat cannot fit a party of two.
    reserve(service, "library-8", 8)  # Full.
    reserve(service, "library-12", 9)  # Three remaining seats fit two.
    reserve(service, "group-8-a", 1)  # A small party still excludes a second group.
    response = get_search(client)
    assert response.status_code == 200, response.text
    rooms = response.json()["rooms"]
    assert ids(rooms) == ["group-4", "group-8-b", "library-12", "library-4", "group-8-a", "library-8"]
    by_id = {room["id"]: room for room in rooms}
    assert [room["available"] for room in rooms] == [True, True, True, False, False, False]
    assert by_id["library-4"]["remaining_seats"] == 1
    assert by_id["library-8"]["remaining_seats"] == 0
    assert by_id["library-12"]["remaining_seats"] == 3
    assert by_id["group-8-a"]["remaining_seats"] is None
    assert all(room["suitable"] for room in rooms)


def test_filtering_is_separate_from_sorting_and_excludes_oversized_parties(setup):
    _, service, client = setup
    reserve(service, "library-8", 7)
    response = get_search(client, party_size=5, booking_mode="shared_seats", sort="capacity_desc")
    assert response.status_code == 200
    assert ids(response.json()["rooms"]) == ["library-12", "library-8", "library-4"]
    assert [room["suitable"] for room in response.json()["rooms"]] == [True, True, False]
    filtered = get_search(client, party_size=5, booking_mode="shared_seats",
                          sort="capacity_desc", available_only="true")
    assert ids(filtered.json()["rooms"]) == ["library-12"]
    group = get_search(client, booking_mode="exclusive_room", party_size=9, available_only="true")
    assert group.json()["rooms"] == []


def test_search_refreshes_after_creation_cancellation_and_date_slot_changes(setup):
    _, service, client = setup
    original = ids(get_search(client).json()["rooms"])
    booking = reserve(service, "group-4")
    assert ids(get_search(client).json()["rooms"])[-1] == "group-4"
    assert ids(get_search(client, slot="11:00").json()["rooms"]) == original
    assert ids(get_search(client, date="2026-12-02").json()["rooms"]) == original
    service.cancel("private-user", DAY, booking["booking_id"])
    assert ids(get_search(client).json()["rooms"]) == original


def test_search_public_allowlist_never_exposes_booking_details(setup):
    _, service, client = setup
    booking = reserve(service, "library-12")
    response = get_search(client)
    expected_keys = {"id", "name", "campus", "capacity", "booking_mode", "remaining_seats",
                     "available", "suitable", "configuration_review_required"}
    assert response.status_code == 200
    assert all(set(room) == expected_keys for room in response.json()["rooms"])
    for value in ["private-user", "Private purpose", booking["booking_id"], "@", "outbox:"]:
        assert value not in response.text


@pytest.mark.parametrize("changes", [
    {"sort": "capacity"}, {"sort": "CAPACITY_ASC"}, {"booking_mode": "library"},
    {"party_size": 0}, {"party_size": 101}, {"party_size": "1.5"}, {"party_size": "true"},
    {"available_only": "maybe"}, {"slot": "10:30"}, {"slot": "07:00"},
    {"date": "not-a-date"}, {"date": "2026-11-29"}, {"date": "2027-01-01"},
])
def test_invalid_search_values_return_422(setup, changes):
    _, _, client = setup
    assert get_search(client, **changes).status_code == 422


def test_started_slot_is_unavailable_and_filtered_to_empty(setup):
    _, service, client = setup
    service.clock = lambda: datetime(2026, 12, 1, 9, tzinfo=timezone.utc)
    response = get_search(client)
    assert response.status_code == 200
    assert all(not room["available"] for room in response.json()["rooms"])
    assert get_search(client, available_only="true").json()["rooms"] == []


def test_configuration_mismatch_is_unavailable_and_search_storage_error_is_503(setup, monkeypatch):
    store, service, client = setup
    reserve(service, "library-4", 2)
    service.rooms["library-4"] = Room("library-4", "Changed", "Demo", 8, "exclusive_room")
    room = next(room for room in get_search(client).json()["rooms"] if room["id"] == "library-4")
    assert room["configuration_review_required"] is True and room["available"] is False

    def fail(*args, **kwargs):
        raise StorageUnavailable("private infrastructure detail")
    monkeypatch.setattr(store, "query", fail)
    response = get_search(client)
    assert response.status_code == 503
    assert "private infrastructure detail" not in response.text


INVALID_STATES = [
    {}, {"allocated": 0}, {"mode": "shared_seats", "capacity": 4, "allocated": "invalid"},
    {"mode": "shared_seats", "capacity": 4, "allocated": -1},
    {"mode": "shared_seats", "capacity": 4, "allocated": 5},
    {"mode": "shared_seats", "capacity": 4, "allocated": True},
    {"mode": "shared_seats", "capacity": True, "allocated": 0},
    {"mode": "shared_seats", "capacity": 0, "allocated": 0},
    {"mode": "unknown", "capacity": 4, "allocated": 0},
    {"mode": [], "capacity": 4, "allocated": 0},
    {"mode": "exclusive_room", "capacity": 4, "allocated": 1},
]


@pytest.mark.parametrize("state", INVALID_STATES)
def test_corrupt_slot_state_fails_closed_in_availability_search_create_and_cancel(setup, state):
    store, service, client = setup
    booking = reserve(service, "library-4", 2)
    partition = service.partition(DAY)
    key = "slot:library-4:10:00"
    old = store.get(partition, key)
    store.transact(partition, [Change("replace", key, state, old.etag)])
    assert client.get("/api/availability", params={"date": DAY.isoformat()}).status_code == 503
    assert get_search(client).status_code == 503
    with pytest.raises(StorageUnavailable):
        reserve(service, "library-4", 1, "new-reserve-key")
    with pytest.raises(StorageUnavailable):
        service.cancel("private-user", DAY, booking["booking_id"])
    assert store.get(partition, key).data == state
    assert len(store.query(partition, "booking:")) == 1
    assert len(store.query(partition, "outbox:")) == 1


def test_negative_stored_booking_allocation_cannot_add_seats_on_cancel(setup):
    store, service, _ = setup
    booking = reserve(service, "library-4", 2)
    partition = service.partition(DAY)
    old = store.get(partition, "booking:" + booking["booking_id"])
    store.transact(partition, [Change("replace", old.key, {**old.data, "allocation": -2}, old.etag)])
    with pytest.raises(BookingError) as error:
        service.cancel("private-user", DAY, booking["booking_id"])
    assert error.value.status == 503
    assert store.get(partition, "slot:library-4:10:00").data["allocated"] == 2
