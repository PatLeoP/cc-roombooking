"""Read selected fictional booking evidence using the app container's existing MI.

No writes, worker imports, queue operations, account commands or credential output.
Run only inside the approved owned app container; see docs/MANAGED_DATA_EVIDENCE.md.
"""
from __future__ import annotations

import argparse
from datetime import date, datetime, timezone
import json
import logging
import os
import re
import uuid

HEX_ID = re.compile(r"[a-f0-9]{32}")
PREFIXES = ("booking:", "slot:", "outbox:", "notification:")
CATALOG = {
    "demo-library-quiet": (12, "shared_seats"),
    "demo-library-study": (4, "shared_seats"),
    "demo-group-small": (4, "exclusive_room"),
    "demo-group-large": (8, "exclusive_room"),
}
BOOKING_STATUSES = {"CONFIRMED", "CANCELLED"}
NOTIFICATION_STATUSES = {"PENDING", "FAILED", "SIMULATED", "SUPPRESSED"}
EVENT_STATUSES = {"PENDING", "DISPATCHING", "QUEUED", "FAILED", "SIMULATED", "SUPPRESSED"}
EVENT_TYPES = {"booking.created", "booking.cancelled"}
TERMINAL = {"SIMULATED", "SUPPRESSED"}


class ProbeError(Exception):
    """Only fixed, nonsecret error labels may be supplied."""


def checked_inputs(day, booking_ids):
    try:
        if not isinstance(day, str) or date.fromisoformat(day).isoformat() != day:
            raise ValueError()
    except (ValueError, TypeError):
        raise ProbeError("invalid_iso_date") from None
    if (not isinstance(booking_ids, (list, tuple)) or not 1 <= len(booking_ids) <= 64
            or any(not isinstance(value, str) or not HEX_ID.fullmatch(value) for value in booking_ids)):
        raise ProbeError("one_to_64_explicit_booking_ids_required")
    return day, sorted(set(booking_ids))


def selected_record(row, prefix, selected_ids):
    data = row.data
    if not isinstance(data, dict) or data.get("booking_id") not in selected_ids:
        return None
    event_id = data.get("event_id")
    if (not isinstance(event_id, str) or not HEX_ID.fullmatch(event_id)
            or row.key != prefix + event_id):
        raise ProbeError("selected_event_identity_invalid")
    return data


def observe(reader, day, booking_ids):
    """Pure projection/join helper. The reader has only query(partition, prefix)."""
    day, requested = checked_inputs(day, booking_ids)
    partition = "date:" + day
    rows = {prefix: reader.query(partition, prefix) for prefix in PREFIXES}
    bookings, associated = {}, set()
    for row in rows["booking:"]:
        if not isinstance(row.key, str) or not row.key.startswith("booking:"):
            continue
        booking_id = row.key[len("booking:"):]
        if booking_id not in requested:
            continue
        data = row.data
        if (not isinstance(data, dict) or data.get("booking_id") != booking_id or data.get("date") != day
                or data.get("room_id") not in CATALOG or data.get("status") not in BOOKING_STATUSES
                or data.get("notification_status") not in NOTIFICATION_STATUSES
                or data.get("slot") not in {f"{hour:02d}:00" for hour in range(8, 21)}
                or data.get("booking_mode") != CATALOG[data["room_id"]][1]
                or type(data.get("allocation")) is not int
                or not 1 <= data["allocation"] <= CATALOG[data["room_id"]][0]
                or (CATALOG[data["room_id"]][1] == "exclusive_room"
                    and data["allocation"] != CATALOG[data["room_id"]][0])):
            raise ProbeError("selected_booking_shape_invalid")
        if booking_id in bookings:
            raise ProbeError("duplicate_selected_booking")
        bookings[booking_id] = {"row_id": "booking:" + booking_id, "booking_id": booking_id,
            **{key: data[key] for key in ("date", "room_id", "slot", "status", "allocation", "notification_status")}}
        associated.add((data["room_id"], data["slot"]))

    slots = {}
    for row in rows["slot:"]:
        for room_id, slot in associated:
            key = f"slot:{room_id}:{slot}"
            if row.key != key:
                continue
            data = row.data
            capacity, mode = CATALOG[room_id]
            if (not isinstance(data, dict) or data.get("mode") != mode or data.get("capacity") != capacity
                    or type(data.get("allocated")) is not int or not 0 <= data["allocated"] <= capacity
                    or (mode == "exclusive_room" and data["allocated"] not in {0, capacity})):
                raise ProbeError("selected_slot_shape_invalid")
            if key in slots:
                raise ProbeError("duplicate_selected_slot")
            slots[key] = {"row_id": key, "date": day, "room_id": room_id, "slot": slot, "allocation": data["allocated"]}

    events, receipts = {}, {}
    for prefix, destination in (("outbox:", events), ("notification:", receipts)):
        for row in rows[prefix]:
            data = selected_record(row, prefix, bookings)
            if data is None:
                continue
            status_set = EVENT_STATUSES if prefix == "outbox:" else TERMINAL
            if (data.get("date") != day or data.get("event_type") not in EVENT_TYPES
                    or data.get("status") not in status_set
                    or (prefix == "notification:" and data.get("channel") != "simulation")):
                raise ProbeError("selected_event_shape_invalid")
            event_id, booking_id = data["event_id"], data["booking_id"]
            if event_id in destination:
                raise ProbeError("duplicate_selected_event")
            booking = bookings[booking_id]
            destination[event_id] = {"row_id": prefix + event_id, "event_id": event_id,
                "booking_id": booking_id, "date": day, "room_id": booking["room_id"], "slot": booking["slot"],
                "event_type": data["event_type"], "status": data["status"]}
            if prefix == "notification:":
                destination[event_id]["channel"] = "simulation"

    for event_id in set(events) & set(receipts):
        if any(events[event_id][key] != receipts[event_id][key] for key in ("booking_id", "date", "event_type")):
            raise ProbeError("selected_receipt_event_identity_mismatch")
        if events[event_id]["status"] in TERMINAL and events[event_id]["status"] != receipts[event_id]["status"]:
            raise ProbeError("selected_terminal_outcome_mismatch")
    missing_bookings = sorted(set(requested) - set(bookings))
    missing_slots = sorted(f"slot:{room}:{slot}" for room, slot in associated if f"slot:{room}:{slot}" not in slots)
    missing_created = sorted(set(bookings) - {row["booking_id"] for row in events.values() if row["event_type"] == "booking.created"})
    missing_receipts = sorted(event_id for event_id, row in events.items() if row["status"] in TERMINAL and event_id not in receipts)
    orphan_receipts = sorted(set(receipts) - set(events))
    complete = not any((missing_bookings, missing_slots, missing_created, missing_receipts, orphan_receipts))
    return {"status": "OBSERVED" if complete else "INCOMPLETE", "backend": "azure", "read_only": True,
        "observed_at_utc": datetime.now(timezone.utc).isoformat(), "date": day,
        "partition": partition, "queried_prefixes": list(PREFIXES), "requested_booking_ids": requested,
        "missing_booking_ids": missing_bookings, "missing_slot_ids": missing_slots,
        "missing_created_event_booking_ids": missing_created, "terminal_events_without_receipt": missing_receipts,
        "orphan_notification_event_ids": orphan_receipts,
        "bookings": [bookings[key] for key in sorted(bookings)], "slots": [slots[key] for key in sorted(slots)],
        "outbox": [events[key] for key in sorted(events)], "notifications": [receipts[key] for key in sorted(receipts)],
        "limits": ["Four sequential prefix reads are not an atomic snapshot; retry read-only if worker activity changes rows.",
            "Slot allocation covers every booking in the associated slot, not only the selected booking IDs.",
            "Rows alone do not prove trigger invocation; correlate event IDs with actual Azure Function logs.",
            "SIMULATED/simulation is a durable project receipt, not email delivery."]}


class AzureIdentityReader:
    """Only a parameterized read query is exposed; authentication is MI-only."""
    def __init__(self, settings, client_id):
        from azure.data.tables import TableClient
        from azure.identity import ManagedIdentityCredential
        self.credential = ManagedIdentityCredential(client_id=client_id)
        self.client = TableClient(endpoint=settings.azure_table_endpoint, table_name=settings.azure_table_name,
                                  credential=self.credential, logging_enable=False)

    def query(self, partition, prefix):
        from types import SimpleNamespace
        if not partition.startswith("date:") or prefix not in PREFIXES:
            raise ProbeError("query_scope_invalid")
        upper = prefix[:-1] + chr(ord(prefix[-1]) + 1)
        entities = self.client.query_entities(
            query_filter="PartitionKey eq @partition and RowKey ge @prefix and RowKey lt @upper",
            parameters={"partition": partition, "prefix": prefix, "upper": upper},
            select=["RowKey", "payload"], logging_enable=False)
        result = []
        for entity in entities:
            try:
                result.append(SimpleNamespace(key=entity["RowKey"], data=json.loads(entity["payload"])))
            except (KeyError, TypeError, ValueError):
                raise ProbeError("managed_row_payload_invalid") from None
        return result

    def close(self):
        self.client.close()
        self.credential.close()


def live_observation(day, booking_ids):
    day, booking_ids = checked_inputs(day, booking_ids)
    from booking_app.config import Settings
    settings = Settings.from_environment()
    if settings.storage_backend != "azure" or settings.azure_connection_string:
        raise ProbeError("managed_azure_identity_required")
    if (not re.fullmatch(r"https://[a-z0-9]{3,24}\.table\.core\.windows\.net/?", settings.azure_table_endpoint)
            or settings.azure_table_name != "campusbooking"):
        raise ProbeError("approved_public_azure_table_required")
    try:
        client_id = str(uuid.UUID(os.environ.get("AZURE_CLIENT_ID", "")))
    except ValueError:
        raise ProbeError("configured_managed_identity_required") from None
    logging.getLogger("azure").setLevel(logging.CRITICAL)
    reader = AzureIdentityReader(settings, client_id)
    try:
        return observe(reader, day, booking_ids)
    finally:
        reader.close()


class SafeParser(argparse.ArgumentParser):
    def error(self, message):
        raise ProbeError("invalid_probe_arguments")


def main(argv=None):
    try:
        parser = SafeParser(description=__doc__)
        parser.add_argument("--date", required=True)
        parser.add_argument("--booking-id", action="append", required=True)
        args = parser.parse_args(argv)
        report = live_observation(args.date, args.booking_id)
    except ProbeError as error:
        report = {"status": "FAILED", "read_only": True, "error": str(error)}
    except Exception:
        # SDK/configuration exception messages can contain endpoints and private values.
        report = {"status": "FAILED", "read_only": True, "error": "managed_probe_failed"}
    print(json.dumps(report, sort_keys=True, separators=(",", ":")))
    return 0 if report["status"] == "OBSERVED" else 2


if __name__ == "__main__":
    raise SystemExit(main())
