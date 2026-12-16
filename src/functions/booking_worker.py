"""Durable outbox delivery with simulated receipts and no external email sends.

Table transactions make receipts idempotent; a queue publish and its Table update
cannot be atomic. A lease expiry may therefore publish the same event again.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
import json
import re
from typing import Callable, Protocol
from urllib.parse import urlsplit
import uuid

from booking_app.service import CAMPUS_TZ, utc_now
from booking_app.store import Change, Conflict, StorageUnavailable, Store


TERMINAL = {"SIMULATED", "SUPPRESSED"}
EVENT_TYPES = {"booking.created", "booking.cancelled"}
HEX_ID = re.compile(r"[a-f0-9]{32}")


class PermanentPublishError(Exception):
    """Queue configuration/authorization needs operator attention."""


class InvalidEvent(ValueError):
    """A malformed envelope or stored event must reach the poison path."""


class Publisher(Protocol):
    def publish(self, envelope: dict, *, time_to_live: int) -> None: ...


def parse_envelope(value: str | bytes | dict) -> dict:
    try:
        envelope = json.loads(value) if isinstance(value, (str, bytes)) else value
        if not isinstance(envelope, dict) or set(envelope) != {"schema_version", "event_id", "date"}:
            raise InvalidEvent("Invalid event envelope fields.")
        if type(envelope["schema_version"]) is not int or envelope["schema_version"] != 1:
            raise InvalidEvent("Unsupported event schema.")
        if not isinstance(envelope["event_id"], str) or not HEX_ID.fullmatch(envelope["event_id"]):
            raise InvalidEvent("Invalid event identifier.")
        if not isinstance(envelope["date"], str) or date.fromisoformat(envelope["date"]).isoformat() != envelope["date"]:
            raise InvalidEvent("Invalid event date.")
    except (ValueError, TypeError, UnicodeError) as exc:
        raise InvalidEvent("Invalid event envelope.") from exc
    return dict(envelope)


class OutboxWorker:
    def __init__(self, store: Store, publisher: Publisher | None,
                 clock: Callable[[], datetime] = utc_now, *, lease_seconds: int = 60,
                 max_dispatch_attempts: int = 5, dispatch_limit: int = 100):
        if lease_seconds < 1 or max_dispatch_attempts < 1 or dispatch_limit < 1:
            raise ValueError("Worker limits must be positive.")
        self.store = store
        self.publisher = publisher
        self.clock = clock
        self.lease_seconds = lease_seconds
        self.max_dispatch_attempts = max_dispatch_attempts
        self.dispatch_limit = dispatch_limit

    def _now(self) -> datetime:
        value = self.clock()
        if value.tzinfo is None:
            raise ValueError("Worker clock must include a timezone.")
        return value.astimezone(timezone.utc)

    @staticmethod
    def _event(partition, document, envelope=None):
        event = document.data
        try:
            parsed = parse_envelope({"schema_version": 1, "event_id": event["event_id"], "date": event["date"]})
            if partition != f"date:{parsed['date']}" or document.key != f"outbox:{parsed['event_id']}":
                raise InvalidEvent("Event partition or key does not match.")
            if event["event_type"] not in EVENT_TYPES or not HEX_ID.fullmatch(event["booking_id"]):
                raise InvalidEvent("Invalid stored event type or booking identifier.")
            if envelope is not None and parsed != envelope:
                raise InvalidEvent("Envelope does not match stored event.")
        except (KeyError, TypeError) as exc:
            raise InvalidEvent("Invalid stored event.") from exc
        return event.copy(), parsed

    def dispatch(self) -> dict:
        if self.publisher is None:
            raise ValueError("A queue publisher is required for dispatch.")
        counts = {"queued": 0, "retry": 0, "failed": 0, "skipped": 0}
        claimed_count = 0
        # Scan all persisted date partitions; no lookback window loses old intent.
        for partition, candidate in self.store.query_outbox():
            if claimed_count >= self.dispatch_limit:
                break
            current = self.store.get(partition, candidate.key)
            if current is None:
                continue
            if current.data.get("status") not in {"PENDING", "DISPATCHING"}:
                counts["skipped"] += 1
                continue
            try:
                event, envelope = self._event(partition, current)
            except InvalidEvent:
                invalid = current.data.copy()
                invalid.update(status="FAILED", failure_code="invalid_stored_event",
                               failed_at=self._now().isoformat())
                try:
                    self.store.transact(partition, [Change("replace", current.key, invalid, current.etag)])
                    counts["failed"] += 1
                except Conflict:
                    counts["skipped"] += 1
                continue
            now = self._now()
            status = event.get("status")
            if status not in {"PENDING", "DISPATCHING"}:
                counts["skipped"] += 1
                continue
            if event.get("next_attempt_at", 0) > now.timestamp() or (
                status == "DISPATCHING" and event.get("lease_until", 0) > now.timestamp()
            ):
                counts["skipped"] += 1
                continue
            token = uuid.uuid4().hex
            event.update(status="DISPATCHING", lease_token=token,
                         lease_until=(now + timedelta(seconds=self.lease_seconds)).timestamp(),
                         dispatch_attempts=event.get("dispatch_attempts", 0) + 1)
            try:
                self.store.transact(partition, [Change("replace", current.key, event, current.etag)])
            except Conflict:
                counts["skipped"] += 1
                continue
            claimed_count += 1
            try:
                self.publisher.publish(envelope, time_to_live=-1)
            except Exception as exc:
                permanent = isinstance(exc, PermanentPublishError)
                failed = permanent or event["dispatch_attempts"] >= self.max_dispatch_attempts
                self._finish_dispatch(partition, current.key, token, {
                    "status": "FAILED" if failed else "PENDING",
                    "failure_code": "queue_permanent" if permanent else "queue_publish_failed",
                    "next_attempt_at": now.timestamp() + min(3600, 2 ** event["dispatch_attempts"] * 5),
                    "failed_at": now.isoformat() if failed else None,
                })
                counts["failed" if failed else "retry"] += 1
            else:
                self._finish_dispatch(partition, current.key, token, {
                    "status": "QUEUED", "queued_at": self._now().isoformat(), "failure_code": None,
                })
                counts["queued"] += 1
        return counts

    def _finish_dispatch(self, partition, key, token, values):
        for _ in range(8):
            current = self.store.get(partition, key)
            if current is None:
                raise StorageUnavailable("A claimed outbox event disappeared.")
            if current.data.get("status") != "DISPATCHING" or current.data.get("lease_token") != token:
                # Consumer may have completed immediately after publishing.
                return
            data = current.data.copy()
            data.update(values, lease_token=None, lease_until=0)
            changes = [Change("replace", key, data, current.etag)]
            if values.get("status") == "FAILED":
                booking_change = self._notification_change(partition, data, "FAILED")
                if booking_change is not None:
                    changes.append(booking_change)
            try:
                self.store.transact(partition, changes)
                return
            except Conflict:
                continue
        raise StorageUnavailable("Could not persist dispatch outcome; lease recovery is required.")

    def _notification_change(self, partition, event, status):
        """Update only a matching booking; malformed/missing data still retains event failure."""
        document = self.store.get(partition, f"booking:{event['booking_id']}")
        if document is None:
            return None
        record = document.data.copy()
        if (record.get("booking_id") != event["booking_id"] or record.get("date") != event["date"] or
                record.get("status") not in {"CONFIRMED", "CANCELLED"}):
            return None
        field = ("notification_status" if event["event_type"] == "booking.created"
                 else "cancellation_notification_status")
        record[field] = status
        return Change("replace", document.key, record, document.etag)

    def process(self, value: str | bytes | dict) -> dict:
        envelope = parse_envelope(value)
        partition = f"date:{envelope['date']}"
        key = f"outbox:{envelope['event_id']}"
        for _ in range(8):
            current = self.store.get(partition, key)
            if current is None:
                raise InvalidEvent("The authoritative event does not exist.")
            event, _ = self._event(partition, current, envelope)
            receipt_key = f"notification:{envelope['event_id']}"
            if event.get("status") in TERMINAL:
                receipt = self.store.get(partition, receipt_key)
                if receipt is None:
                    raise StorageUnavailable("A completed event has no notification receipt.")
                return receipt.data
            if event.get("status") == "FAILED":
                raise InvalidEvent("The event requires explicit operator recovery.")
            booking = self.store.get(partition, f"booking:{event['booking_id']}")
            if booking is None:
                raise InvalidEvent("The authoritative booking does not exist.")
            record = booking.data.copy()
            if record.get("booking_id") != event["booking_id"] or record.get("date") != envelope["date"]:
                raise InvalidEvent("Stored booking does not match the event.")
            if record.get("status") not in {"CONFIRMED", "CANCELLED"}:
                raise InvalidEvent("Stored booking has an unknown status.")
            if event["event_type"] == "booking.cancelled" and record["status"] != "CANCELLED":
                raise InvalidEvent("Cancellation event does not match booking state.")
            try:
                starts_at = datetime.combine(date.fromisoformat(record["date"]),
                                             time.fromisoformat(record["slot"]), CAMPUS_TZ)
            except (ValueError, TypeError, KeyError) as exc:
                raise InvalidEvent("Stored booking has an invalid start time.") from exc
            stale_reason = ("booking_cancelled" if record["status"] == "CANCELLED" else
                            "slot_started" if starts_at <= self._now() else None)
            suppressed = event["event_type"] == "booking.created" and stale_reason is not None
            outcome = "SUPPRESSED" if suppressed else "SIMULATED"
            now = self._now().isoformat()
            receipt = {"event_id": envelope["event_id"], "booking_id": event["booking_id"],
                       "event_type": event["event_type"], "date": envelope["date"],
                       "status": outcome, "channel": "simulation", "processed_at": now}
            if suppressed:
                receipt["suppression_reason"] = stale_reason
            status_field = ("notification_status" if event["event_type"] == "booking.created"
                            else "cancellation_notification_status")
            record[status_field] = outcome
            event.update(status=outcome, processed_at=now, lease_token=None, lease_until=0,
                         failure_code=None)
            try:
                self.store.transact(partition, [Change("replace", booking.key, record, booking.etag),
                                                Change("replace", current.key, event, current.etag),
                                                Change("create", receipt_key, receipt)])
                return receipt
            except Conflict:
                continue
        raise StorageUnavailable("Notification state remained busy; retry the event.")

    def poison(self, value: str | bytes | dict) -> dict:
        envelope = parse_envelope(value)
        partition = f"date:{envelope['date']}"
        key = f"outbox:{envelope['event_id']}"
        for _ in range(8):
            current = self.store.get(partition, key)
            if current is None:
                raise InvalidEvent("The authoritative poison event does not exist.")
            event, _ = self._event(partition, current, envelope)
            if event.get("status") in TERMINAL or event.get("status") == "FAILED":
                return {"event_id": envelope["event_id"], "status": event["status"]}
            event.update(status="FAILED", failed_at=self._now().isoformat(), failure_code="consumer_poison",
                         lease_token=None, lease_until=0)
            changes = [Change("replace", key, event, current.etag)]
            booking_change = self._notification_change(partition, event, "FAILED")
            if booking_change is not None:
                changes.append(booking_change)
            try:
                self.store.transact(partition, changes)
                return {"event_id": envelope["event_id"], "status": "FAILED"}
            except Conflict:
                continue
        raise StorageUnavailable("Could not persist poison outcome.")

    def recover(self, value: str | bytes | dict) -> dict:
        """Explicit operator action after inspecting/fixing a failed event's cause."""
        envelope = parse_envelope(value)
        partition = f"date:{envelope['date']}"
        key = f"outbox:{envelope['event_id']}"
        for _ in range(8):
            current = self.store.get(partition, key)
            if current is None:
                raise InvalidEvent("The failed event does not exist.")
            event, _ = self._event(partition, current, envelope)
            if event.get("status") != "FAILED":
                raise InvalidEvent("Only failed events can be recovered.")
            event.update(status="PENDING", dispatch_attempts=0, next_attempt_at=0,
                         lease_token=None, lease_until=0, failure_code=None,
                         recovered_at=self._now().isoformat(), recovery_count=event.get("recovery_count", 0) + 1)
            changes = [Change("replace", key, event, current.etag)]
            booking_change = self._notification_change(partition, event, "PENDING")
            if booking_change is not None:
                changes.append(booking_change)
            try:
                self.store.transact(partition, changes)
                return {"event_id": envelope["event_id"], "status": "PENDING"}
            except Conflict:
                continue
        raise StorageUnavailable("Could not recover the failed event.")


class AzureQueuePublisher:
    """Lazy SDK adapter; infrastructure must create the named queue beforehand."""

    def __init__(self, endpoint: str, queue_name: str, *, client=None):
        parsed = urlsplit(endpoint)
        if (parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or
                parsed.query or parsed.fragment or parsed.path not in {"", "/"} or
                not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,61}[a-z0-9]", queue_name) or "--" in queue_name):
            raise ValueError("An HTTPS Queue endpoint and a valid queue name are required.")
        self.endpoint, self.queue_name, self._client = endpoint, queue_name, client
        self._credential = None

    def publish(self, envelope: dict, *, time_to_live: int = -1) -> None:
        from azure.core.exceptions import AzureError
        from azure.identity import DefaultAzureCredential
        from azure.storage.queue import QueueClient

        if self._client is None:
            self._credential = DefaultAzureCredential(exclude_interactive_browser_credential=True)
            self._client = QueueClient(account_url=self.endpoint, queue_name=self.queue_name,
                                       credential=self._credential)
        try:
            self._client.send_message(json.dumps(parse_envelope(envelope), separators=(",", ":")),
                                      time_to_live=time_to_live)
        except AzureError as exc:
            status = getattr(exc, "status_code", None)
            if status is not None and 400 <= status < 500 and status not in {408, 409, 429}:
                raise PermanentPublishError("Queue authorization or configuration failed.") from exc
            raise StorageUnavailable("Queue publication failed.") from exc
