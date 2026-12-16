"""Booking invariants live in storage transactions, not process-local locks."""

from datetime import date, datetime, time, timedelta, timezone
import hashlib
import json
import re
from typing import Callable
import uuid
from zoneinfo import ZoneInfo

from .catalog import ROOMS, TIME_SLOTS, Room
from .models import BookingRequest
from .store import Change, Conflict, StorageUnavailable, Store

CAMPUS_TZ = ZoneInfo("Europe/Madrid")


class BookingError(Exception):
    def __init__(self, status: int, message: str):
        self.status = status
        self.message = message


def utc_now():
    return datetime.now(timezone.utc)


class BookingService:
    def __init__(self, store: Store, horizon_days: int = 30,
                 clock: Callable[[], datetime] = utc_now, rooms: tuple[Room, ...] = ROOMS):
        self.store = store
        self.horizon_days = horizon_days
        self.clock = clock
        self.rooms = {room.id: room for room in rooms}

    @staticmethod
    def partition(day: date):
        return f"date:{day.isoformat()}"

    def validate_day(self, day: date):
        today = self.clock().astimezone(CAMPUS_TZ).date()
        if day < today or day > today + timedelta(days=self.horizon_days):
            raise BookingError(422, f"Choose a date from today through {self.horizon_days} days ahead.")

    @staticmethod
    def slot_allocation(state: dict | None) -> int:
        """Fail closed on corrupt allocation data before arithmetic or mutation.

        Validate against the saved capacity and mode, because a later catalog
        change must not prevent cancellation of a valid original allocation.
        """
        if state is None:
            return 0
        capacity = state.get("capacity")
        allocated = state.get("allocated")
        mode = state.get("mode")
        if (type(capacity) is not int or capacity <= 0
                or type(allocated) is not int or not 0 <= allocated <= capacity
                or not isinstance(mode, str) or mode not in {"shared_seats", "exclusive_room"}
                or (mode == "exclusive_room" and allocated not in {0, capacity})):
            raise StorageUnavailable("Stored slot allocation is invalid.")
        return allocated

    def availability(self, day: date):
        self.validate_day(day)
        slots = {doc.key: doc.data for doc in self.store.query(self.partition(day), "slot:")}
        result = []
        for room in self.rooms.values():
            for slot in TIME_SLOTS:
                state = slots.get(f"slot:{room.id}:{slot}")
                occupied = self.slot_allocation(state)
                starts_at = datetime.combine(day, time.fromisoformat(slot), CAMPUS_TZ)
                in_past = starts_at <= self.clock().astimezone(CAMPUS_TZ)
                remaining = max(0, room.capacity - occupied)
                configuration_matches = state is None or (
                    state.get("mode") == room.booking_mode and state.get("capacity") == room.capacity
                )
                result.append({
                    "room_id": room.id, "date": day.isoformat(), "slot": slot,
                    "booking_mode": room.booking_mode, "capacity": room.capacity,
                    "remaining_seats": remaining if room.booking_mode == "shared_seats" else None,
                    "available": configuration_matches and not in_past and (
                        occupied < room.capacity if room.booking_mode == "shared_seats" else occupied == 0
                    ),
                    "configuration_review_required": not configuration_matches,
                })
        return result

    def search(self, day: date, slot: str, party_size: int = 1,
               booking_mode: str | None = None, available_only: bool = False,
               sort: str = "availability"):
        """Public, advisory search; booking creation still arbitrates capacity."""
        if slot not in TIME_SLOTS:
            raise BookingError(422, "Unknown time slot.")
        if type(party_size) is not int or not 1 <= party_size <= 100:
            raise BookingError(422, "Party size must be an integer from 1 through 100.")
        if booking_mode not in {None, "shared_seats", "exclusive_room"}:
            raise BookingError(422, "Unknown booking mode.")
        if type(available_only) is not bool:
            raise BookingError(422, "Available-only must be a boolean.")
        if sort not in {"availability", "capacity_asc", "capacity_desc"}:
            raise BookingError(422, "Unknown room sort.")
        availability = {item["room_id"]: item for item in self.availability(day) if item["slot"] == slot}
        results = []
        for room in self.rooms.values():
            if booking_mode is not None and room.booking_mode != booking_mode:
                continue
            state = availability[room.id]
            suitable = party_size <= room.capacity
            available = state["available"] and suitable and (
                room.booking_mode == "exclusive_room" or state["remaining_seats"] >= party_size
            )
            if available_only and not available:
                continue
            results.append({
                **room.public(), "remaining_seats": state["remaining_seats"],
                "available": available, "suitable": suitable,
                "configuration_review_required": state["configuration_review_required"],
            })
        if sort == "availability":
            return sorted(results, key=lambda item: (not item["available"], item["capacity"], item["id"]))
        direction = -1 if sort == "capacity_desc" else 1
        return sorted(results, key=lambda item: (direction * item["capacity"], item["id"]))

    def create(self, user_id: str, req: BookingRequest, idempotency_key: str):
        if not re.fullmatch(r"[A-Za-z0-9_-]{8,128}", idempotency_key):
            raise BookingError(422, "Idempotency-Key must be 8–128 letters, numbers, hyphens or underscores.")
        partition = self.partition(req.date)
        request_hash = hashlib.sha256(
            json.dumps(req.model_dump(mode="json"), sort_keys=True).encode()
        ).hexdigest()
        request_key = "request:" + hashlib.sha256(f"{user_id}:{idempotency_key}".encode()).hexdigest()
        for _ in range(8):
            previous = self.store.get(partition, request_key)
            if previous:
                if previous.data["payload_hash"] != request_hash:
                    raise BookingError(409, "This idempotency key was used for a different request on this date.")
                booking = self.store.get(partition, f"booking:{previous.data['booking_id']}")
                if not booking:
                    raise BookingError(503, "Reservation state is unavailable.")
                return booking.data, False
            room = self.rooms.get(req.room_id)
            if not room:
                raise BookingError(404, "Room not found.")
            if req.slot not in TIME_SLOTS:
                raise BookingError(422, "Unknown time slot.")
            if req.party_size > room.capacity:
                raise BookingError(422, "Party size exceeds room capacity.")
            slot_key = f"slot:{room.id}:{req.slot}"
            self.validate_day(req.date)
            starts_at = datetime.combine(req.date, time.fromisoformat(req.slot), CAMPUS_TZ)
            if starts_at <= self.clock().astimezone(CAMPUS_TZ):
                raise BookingError(422, "The selected time slot has already started.")
            state = self.store.get(partition, slot_key)
            allocated = self.slot_allocation(state.data if state else None)
            if state and (state.data["mode"] != room.booking_mode or state.data["capacity"] != room.capacity):
                raise BookingError(409, "Room configuration changed; this slot needs administrator review.")
            allocation = req.party_size if room.booking_mode == "shared_seats" else room.capacity
            if allocated + allocation > room.capacity:
                raise BookingError(409, "The requested room or seat capacity is no longer available.")
            booking_id = uuid.uuid4().hex
            now = self.clock().astimezone(timezone.utc).isoformat()
            record = {
                "booking_id": booking_id, "user_id": user_id, "room_id": room.id,
                "room_name": room.name, "campus": room.campus, "date": req.date.isoformat(),
                "slot": req.slot, "booking_mode": room.booking_mode, "party_size": req.party_size,
                "allocation": allocation, "room_capacity": room.capacity, "purpose": req.purpose,
                "status": "CONFIRMED", "notification_status": "PENDING", "created_at": now,
            }
            event_id = uuid.uuid4().hex
            changes = [
                Change("replace" if state else "create", slot_key,
                       {"mode": room.booking_mode, "capacity": room.capacity, "allocated": allocated + allocation},
                       state.etag if state else None),
                Change("create", f"booking:{booking_id}", record),
                Change("create", request_key, {"payload_hash": request_hash, "booking_id": booking_id}),
                Change("create", f"outbox:{event_id}", {
                    "event_id": event_id, "event_type": "booking.created", "booking_id": booking_id,
                    "date": req.date.isoformat(), "status": "PENDING", "created_at": now,
                }),
            ]
            try:
                self.store.transact(partition, changes)
                return record, True
            except Conflict:
                continue
        raise BookingError(409, "The slot is busy. Refresh availability and retry with the same request key.")

    def list_own(self, user_id: str, day: date):
        # A date is required so requests do not scan the entire table.
        return [doc.data for doc in self.store.query(self.partition(day), "booking:")
                if doc.data["user_id"] == user_id]

    def cancel(self, user_id: str, day: date, booking_id: str):
        if not re.fullmatch(r"[a-f0-9]{32}", booking_id):
            raise BookingError(404, "Booking not found.")
        partition = self.partition(day)
        for _ in range(8):
            document = self.store.get(partition, f"booking:{booking_id}")
            if not document or document.data["user_id"] != user_id:
                raise BookingError(404, "Booking not found.")
            record = document.data.copy()
            if record["status"] == "CANCELLED":
                return record
            starts_at = datetime.combine(day, time.fromisoformat(record["slot"]), CAMPUS_TZ)
            if starts_at <= self.clock().astimezone(CAMPUS_TZ):
                raise BookingError(409, "A reservation cannot be cancelled after its slot starts.")
            slot_key = f"slot:{record['room_id']}:{record['slot']}"
            state = self.store.get(partition, slot_key)
            allocated = self.slot_allocation(state.data if state else None)
            allocation = record.get("allocation")
            if (not state or type(allocation) is not int or allocation <= 0
                    or allocated < allocation
                    or (state.data["mode"] == "exclusive_room" and allocation != state.data["capacity"])):
                # Booking and slot reads are separate snapshots. Another caller
                # may have cancelled after our booking read but before our slot
                # read; its released capacity is not evidence of corruption.
                # Only retry after observing a newer booking version. Unchanged
                # inconsistent state must still fail closed without any release.
                current = self.store.get(partition, document.key)
                if current and current.etag != document.etag:
                    continue
                raise BookingError(503, "Reservation capacity state is unavailable.")
            slot_data = state.data.copy()
            slot_data["allocated"] -= allocation
            record["status"] = "CANCELLED"
            record["cancelled_at"] = self.clock().astimezone(timezone.utc).isoformat()
            event_id = uuid.uuid4().hex
            try:
                self.store.transact(partition, [
                    Change("replace", slot_key, slot_data, state.etag),
                    Change("replace", document.key, record, document.etag),
                    Change("create", f"outbox:{event_id}", {
                        "event_id": event_id, "event_type": "booking.cancelled", "booking_id": booking_id,
                        "date": day.isoformat(), "status": "PENDING", "created_at": record["cancelled_at"],
                    }),
                ])
                return record
            except Conflict:
                continue
        raise BookingError(409, "The reservation changed. Please retry cancellation.")
