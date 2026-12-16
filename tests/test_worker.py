"""Observable outbox acceptance checks using real, restarted SQLite storage."""

from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
import importlib
import json
import multiprocessing
from pathlib import Path
import subprocess
import sys
import textwrap

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "functions"))

from booking_app.models import BookingRequest
from booking_app.service import BookingService
from booking_app.store import Change, SQLiteStore, StorageUnavailable
from booking_worker import AzureQueuePublisher, InvalidEvent, OutboxWorker, PermanentPublishError, parse_envelope


DAY = date(2026, 12, 1)
NOW = datetime(2026, 11, 30, 7, tzinfo=timezone.utc)


def fixed_clock():
    return NOW


class Queue:
    def __init__(self, failures=0, permanent=False):
        self.messages = []
        self.failures = failures
        self.permanent = permanent

    def publish(self, envelope, *, time_to_live):
        assert time_to_live == -1
        assert set(envelope) == {"schema_version", "date", "event_id"}
        if self.failures:
            self.failures -= 1
            error = PermanentPublishError if self.permanent else RuntimeError
            raise error("secret-provider-exception-must-not-persist")
        self.messages.append(dict(envelope))


def setup_booking(tmp_path):
    path = tmp_path / "worker.sqlite3"
    store = SQLiteStore(path)
    service = BookingService(store, clock=fixed_clock)
    request = BookingRequest(room_id="demo-library-study", date=DAY, slot="09:00", party_size=2)
    booking, _ = service.create("fictional-user", request, "worker-request")
    event = store.query(f"date:{DAY}", "outbox:")[0]
    envelope = {"schema_version": 1, "date": str(DAY), "event_id": event.data["event_id"]}
    return store, service, booking, envelope


def stored_event(store, envelope):
    return store.get(f"date:{envelope['date']}", f"outbox:{envelope['event_id']}").data


def process_event_in_child(path, envelope, gate, results):
    worker = OutboxWorker(SQLiteStore(path), None, fixed_clock)
    gate.wait(timeout=15)
    try:
        results.put(worker.process(envelope)["status"])
    except Exception as exc:
        results.put(type(exc).__name__)


def test_worker_offline_intent_survives_restart_and_long_outage(tmp_path):
    store, _, booking, envelope = setup_booking(tmp_path)
    assert stored_event(store, envelope)["status"] == "PENDING"
    queue = Queue()
    restarted = SQLiteStore(store.path)
    clock = lambda: NOW + timedelta(days=400)
    worker = OutboxWorker(restarted, queue, clock)
    assert worker.dispatch()["queued"] == 1
    assert queue.messages == [envelope]
    assert stored_event(restarted, envelope)["status"] == "QUEUED"
    assert restarted.get(f"date:{DAY}", f"booking:{booking['booking_id']}").data["status"] == "CONFIRMED"
    result = worker.process(envelope)
    assert result["status"] == "SUPPRESSED" and result["suppression_reason"] == "slot_started"
    assert worker.dispatch()["queued"] == 0


def test_duplicate_delivery_has_one_receipt_and_no_booking_effects(tmp_path):
    store, _, booking, envelope = setup_booking(tmp_path)
    worker = OutboxWorker(store, Queue(), fixed_clock)
    first = worker.process(envelope)
    assert worker.process(json.dumps(envelope).encode()) == first
    assert first["status"] == "SIMULATED" and first["channel"] == "simulation"
    assert len(store.query(f"date:{DAY}", "notification:")) == 1
    assert len(store.query(f"date:{DAY}", "booking:")) == 1
    assert store.get(f"date:{DAY}", "slot:demo-library-study:09:00").data["allocated"] == 2
    assert store.get(f"date:{DAY}", f"booking:{booking['booking_id']}").data["notification_status"] == "SIMULATED"
    assert "purpose" not in first and "user_id" not in first


def test_separate_process_duplicate_deliveries_commit_one_receipt(tmp_path):
    store, _, _, envelope = setup_booking(tmp_path)
    ctx = multiprocessing.get_context("spawn")
    gate, results = ctx.Event(), ctx.Queue()
    processes = [ctx.Process(target=process_event_in_child,
                             args=(str(store.path), envelope, gate, results)) for _ in range(3)]
    try:
        for process in processes:
            process.start()
        gate.set()
        assert [results.get(timeout=30) for _ in processes] == ["SIMULATED"] * 3
        for process in processes:
            process.join(timeout=15)
            assert process.exitcode == 0
        assert len(store.query(f"date:{DAY}", "notification:")) == 1
        assert store.get(f"date:{DAY}", "slot:demo-library-study:09:00").data["allocated"] == 2
    finally:
        for process in processes:
            if process.is_alive():
                process.terminate()
                process.join(timeout=5)
        results.close()


def test_concurrent_dispatchers_claim_a_single_publish(tmp_path):
    store, _, _, envelope = setup_booking(tmp_path)
    queue = Queue()
    def dispatch(_):
        return OutboxWorker(SQLiteStore(store.path), queue, fixed_clock).dispatch()
    with ThreadPoolExecutor(max_workers=6) as pool:
        counts = list(pool.map(dispatch, range(6)))
    assert sum(count["queued"] for count in counts) == 1
    assert queue.messages == [envelope]


def test_restart_after_publish_before_table_mark_can_duplicate_safely(tmp_path):
    store, _, _, envelope = setup_booking(tmp_path)
    queue = Queue()
    class CrashAfterPublish(SQLiteStore):
        def transact(self, partition, changes):
            if any(change.data and change.data.get("status") == "QUEUED" for change in changes):
                raise StorageUnavailable("simulated process death before outcome persisted")
            return super().transact(partition, changes)
    with pytest.raises(StorageUnavailable):
        OutboxWorker(CrashAfterPublish(store.path), queue, fixed_clock).dispatch()
    assert stored_event(store, envelope)["status"] == "DISPATCHING"
    assert queue.messages == [envelope]
    worker = OutboxWorker(SQLiteStore(store.path), queue, lambda: NOW + timedelta(minutes=2))
    assert worker.dispatch()["queued"] == 1
    assert queue.messages == [envelope, envelope]
    assert worker.process(queue.messages[0]) == worker.process(queue.messages[1])
    assert len(store.query(f"date:{DAY}", "notification:")) == 1


def test_consumer_completing_during_publish_cannot_be_regressed_to_queued(tmp_path):
    store, _, _, envelope = setup_booking(tmp_path)
    class ImmediateQueue(Queue):
        def publish(self, envelope, *, time_to_live):
            super().publish(envelope, time_to_live=time_to_live)
            OutboxWorker(SQLiteStore(store.path), None, fixed_clock).process(envelope)
    worker = OutboxWorker(store, ImmediateQueue(), fixed_clock)
    assert worker.dispatch()["queued"] == 1
    assert stored_event(store, envelope)["status"] == "SIMULATED"


def test_cancelled_creation_is_suppressed_and_cancellation_has_own_receipt(tmp_path):
    store, service, booking, envelope = setup_booking(tmp_path)
    service.cancel("fictional-user", DAY, booking["booking_id"])
    cancel_event = next(e for e in store.query(f"date:{DAY}", "outbox:")
                        if e.data["event_type"] == "booking.cancelled")
    cancel_envelope = dict(envelope, event_id=cancel_event.data["event_id"])
    worker = OutboxWorker(store, Queue(), fixed_clock)
    # Cancellation arrives first; creation must not overwrite its receipt/status.
    assert worker.process(cancel_envelope)["status"] == "SIMULATED"
    assert worker.process(envelope)["status"] == "SUPPRESSED"
    current = store.get(f"date:{DAY}", f"booking:{booking['booking_id']}").data
    assert current["status"] == "CANCELLED"
    assert current["notification_status"] == "SUPPRESSED"
    assert current["cancellation_notification_status"] == "SIMULATED"
    assert store.get(f"date:{DAY}", "slot:demo-library-study:09:00").data["allocated"] == 0


def test_creation_at_exact_local_slot_start_is_suppressed(tmp_path):
    store, _, booking, envelope = setup_booking(tmp_path)
    # 09:00 Madrid in December is 08:00 UTC; the start instant is already stale.
    worker = OutboxWorker(store, None, lambda: datetime(2026, 12, 1, 8, tzinfo=timezone.utc))
    receipt = worker.process(envelope)
    assert receipt["status"] == "SUPPRESSED" and receipt["suppression_reason"] == "slot_started"
    assert store.get(f"date:{DAY}", f"booking:{booking['booking_id']}").data["status"] == "CONFIRMED"
    assert store.get(f"date:{DAY}", "slot:demo-library-study:09:00").data["allocated"] == 2


def test_cancellation_between_read_and_receipt_commit_forces_fresh_decision(tmp_path):
    store, service, booking, envelope = setup_booking(tmp_path)
    class InterleavedCancellation(SQLiteStore):
        fired = False
        def transact(self, partition, changes):
            if not self.fired and any(change.key.startswith("notification:") for change in changes):
                self.fired = True
                service.cancel("fictional-user", DAY, booking["booking_id"])
            return super().transact(partition, changes)
    result = OutboxWorker(InterleavedCancellation(store.path), None, fixed_clock).process(envelope)
    assert result["status"] == "SUPPRESSED"
    assert len(store.query(f"date:{DAY}", "notification:")) == 1


def test_transient_publish_backoff_then_success_preserves_booking(tmp_path):
    store, _, booking, envelope = setup_booking(tmp_path)
    queue = Queue(failures=1)
    clock_value = [NOW]
    worker = OutboxWorker(store, queue, lambda: clock_value[0])
    assert worker.dispatch()["retry"] == 1
    event = stored_event(store, envelope)
    assert event["status"] == "PENDING" and event["dispatch_attempts"] == 1
    assert "secret-provider" not in json.dumps(event)
    assert worker.dispatch()["queued"] == 0
    clock_value[0] += timedelta(minutes=1)
    assert worker.dispatch()["queued"] == 1
    assert store.get(f"date:{DAY}", f"booking:{booking['booking_id']}").data["status"] == "CONFIRMED"


@pytest.mark.parametrize("permanent,attempts", [(False, 3), (True, 1)])
def test_dispatch_failure_is_durable_and_requires_explicit_recovery(tmp_path, permanent, attempts):
    store, _, booking, envelope = setup_booking(tmp_path)
    queue = Queue(failures=20, permanent=permanent)
    clock_value = [NOW]
    worker = OutboxWorker(store, queue, lambda: clock_value[0], max_dispatch_attempts=3)
    for _ in range(attempts):
        worker.dispatch()
        clock_value[0] += timedelta(hours=2)
    assert stored_event(store, envelope)["status"] == "FAILED"
    assert store.get(f"date:{DAY}", f"booking:{booking['booking_id']}").data["notification_status"] == "FAILED"
    assert worker.dispatch()["queued"] == 0
    assert worker.recover(envelope)["status"] == "PENDING"
    assert store.get(f"date:{DAY}", f"booking:{booking['booking_id']}").data["notification_status"] == "PENDING"
    queue.failures = 0
    assert worker.dispatch()["queued"] == 1
    assert worker.process(envelope)["status"] == "SIMULATED"


def test_poison_is_durable_recoverable_and_cannot_undo_success(tmp_path):
    store, _, booking, envelope = setup_booking(tmp_path)
    worker = OutboxWorker(store, Queue(), fixed_clock)
    assert worker.poison(envelope)["status"] == "FAILED"
    assert stored_event(store, envelope)["failure_code"] == "consumer_poison"
    assert store.get(f"date:{DAY}", f"booking:{booking['booking_id']}").data["notification_status"] == "FAILED"
    with pytest.raises(InvalidEvent):
        worker.process(envelope)
    worker.recover(envelope)
    assert store.get(f"date:{DAY}", f"booking:{booking['booking_id']}").data["notification_status"] == "PENDING"
    result = worker.process(envelope)
    assert worker.poison(envelope)["status"] == "SIMULATED"
    assert worker.process(envelope) == result
    with pytest.raises(InvalidEvent):
        worker.recover(envelope)


def test_cancellation_poison_and_recovery_do_not_overwrite_creation_status(tmp_path):
    store, service, booking, envelope = setup_booking(tmp_path)
    worker = OutboxWorker(store, Queue(), fixed_clock)
    worker.process(envelope)
    service.cancel("fictional-user", DAY, booking["booking_id"])
    event = next(e for e in store.query(f"date:{DAY}", "outbox:")
                 if e.data["event_type"] == "booking.cancelled")
    cancellation = dict(envelope, event_id=event.data["event_id"])
    worker.poison(cancellation)
    record = store.get(f"date:{DAY}", f"booking:{booking['booking_id']}").data
    assert record["notification_status"] == "SIMULATED"
    assert record["cancellation_notification_status"] == "FAILED"
    assert record["status"] == "CANCELLED"
    worker.recover(cancellation)
    record = store.get(f"date:{DAY}", f"booking:{booking['booking_id']}").data
    assert record["notification_status"] == "SIMULATED"
    assert record["cancellation_notification_status"] == "PENDING"


def test_missing_booking_still_records_and_recovers_event_failure(tmp_path):
    store, _, booking, envelope = setup_booking(tmp_path)
    document = store.get(f"date:{DAY}", f"booking:{booking['booking_id']}")
    store.transact(f"date:{DAY}", [Change("delete", document.key, etag=document.etag)])
    worker = OutboxWorker(store, Queue(), fixed_clock)
    assert worker.poison(envelope)["status"] == "FAILED"
    assert worker.recover(envelope)["status"] == "PENDING"
    assert store.get(f"date:{DAY}", document.key) is None


def test_storage_failure_rolls_back_receipt_and_escapes_for_host_retry(tmp_path):
    store, _, booking, envelope = setup_booking(tmp_path)
    class DownStore(SQLiteStore):
        def transact(self, partition, changes):
            raise StorageUnavailable("offline")
    with pytest.raises(StorageUnavailable):
        OutboxWorker(DownStore(store.path), None, fixed_clock).process(envelope)
    assert store.query(f"date:{DAY}", "notification:") == []
    assert stored_event(store, envelope)["status"] == "PENDING"
    assert store.get(f"date:{DAY}", f"booking:{booking['booking_id']}").data["notification_status"] == "PENDING"


def test_invalid_stored_event_does_not_starve_valid_dispatch(tmp_path):
    store, _, _, envelope = setup_booking(tmp_path)
    store.transact("date:1900-01-01", [Change("create", "outbox:invalid", {"status": "PENDING"})])
    queue = Queue()
    counts = OutboxWorker(store, queue, fixed_clock).dispatch()
    assert counts["failed"] == 1 and counts["queued"] == 1
    assert queue.messages == [envelope]
    assert store.get("date:1900-01-01", "outbox:invalid").data["failure_code"] == "invalid_stored_event"


@pytest.mark.parametrize("value", ["not-json", "[]", {}, {"schema_version": True, "event_id": "a" * 32,
                         "date": str(DAY)}, {"schema_version": 1, "event_id": "../other", "date": str(DAY)},
                         {"schema_version": 1, "event_id": "a" * 32, "date": "2026-1-1"},
                         {"schema_version": 1, "event_id": "a" * 32, "date": str(DAY), "purpose": "unsafe"}])
def test_malformed_envelopes_are_rejected_without_state_selection(value):
    with pytest.raises(InvalidEvent):
        parse_envelope(value)


def test_missing_or_mismatched_authoritative_event_cannot_mutate_booking(tmp_path):
    store, _, booking, envelope = setup_booking(tmp_path)
    worker = OutboxWorker(store, None, fixed_clock)
    with pytest.raises(InvalidEvent):
        worker.process(dict(envelope, event_id="a" * 32))
    with pytest.raises(InvalidEvent):
        worker.process(dict(envelope, date="2026-12-02"))
    assert store.get(f"date:{DAY}", f"booking:{booking['booking_id']}").data == booking


def test_dispatch_limit_drains_later_events_on_following_tick(tmp_path):
    store, service, _, _ = setup_booking(tmp_path)
    service.create("other", BookingRequest(room_id="demo-group-large", date=DAY, slot="10:00", party_size=3),
                   "other-request")
    queue = Queue()
    worker = OutboxWorker(store, queue, fixed_clock, dispatch_limit=1)
    assert worker.dispatch()["queued"] == 1
    assert worker.dispatch()["queued"] == 1
    assert len(queue.messages) == 2


def test_actual_sdk_publisher_uses_compatible_json_and_infinite_ttl():
    pytest.importorskip("azure.storage.queue")
    calls = []
    class Client:
        def send_message(self, content, **kwargs):
            calls.append((content, kwargs))
    envelope = {"schema_version": 1, "event_id": "a" * 32, "date": str(DAY)}
    publisher = AzureQueuePublisher("https://fictional.queue.core.windows.net", "booking-events", client=Client())
    publisher.publish(envelope, time_to_live=-1)
    assert json.loads(calls[0][0]) == envelope
    assert calls[0][1] == {"time_to_live": -1}


@pytest.mark.parametrize("endpoint,queue", [("http://fake.queue.core.windows.net", "events"),
    ("https://user:secret@fake.queue.core.windows.net", "events"),
    ("https://fake.queue.core.windows.net?secret=value", "events"),
    ("https://fake.queue.core.windows.net/path", "events"),
    ("https://fake.queue.core.windows.net", "bad--queue")])
def test_queue_configuration_rejects_insecure_or_credential_bearing_urls(endpoint, queue):
    with pytest.raises(ValueError):
        AzureQueuePublisher(endpoint, queue)


@pytest.mark.parametrize("http_status,expected", [(403, PermanentPublishError), (404, PermanentPublishError),
                                                (429, StorageUnavailable), (503, StorageUnavailable)])
def test_actual_sdk_publisher_translates_known_failure_classes(http_status, expected):
    pytest.importorskip("azure.storage.queue")
    from azure.core.exceptions import HttpResponseError
    class Client:
        def send_message(self, *args, **kwargs):
            error = HttpResponseError("redacted-internal-error")
            error.status_code = http_status
            raise error
    publisher = AzureQueuePublisher("https://fictional.queue.core.windows.net", "booking-events", client=Client())
    with pytest.raises(expected):
        publisher.publish({"schema_version": 1, "event_id": "a" * 32, "date": str(DAY)}, time_to_live=-1)


def test_function_registration_and_host_retry_encoding_contract():
    pytest.importorskip("azure.functions")
    module = importlib.import_module("function_app")
    functions = {function.get_function_name(): function.get_dict_repr() for function in module.app.get_functions()}
    assert set(functions) == {"DispatchBookingOutbox", "ProcessBookingNotification", "RecordPoisonBookingNotification"}
    triggers = {name: next(binding for binding in item["bindings"] if binding["type"].endswith("Trigger"))
                for name, item in functions.items()}
    assert triggers["DispatchBookingOutbox"]["type"] == "timerTrigger"
    assert triggers["ProcessBookingNotification"]["type"] == "queueTrigger"
    assert triggers["RecordPoisonBookingNotification"]["type"] == "queueTrigger"
    host = json.loads((Path(__file__).resolve().parents[1] / "src/functions/host.json").read_text())
    assert host["extensions"]["queues"]["messageEncoding"] == "none"
    assert host["extensions"]["queues"]["maxDequeueCount"] == 5


def test_function_indexes_with_azure_platform_worker_preloaded_and_first_on_path(tmp_path):
    pytest.importorskip("azure.functions")
    platform = tmp_path / "azure-functions-host/workers/python/3.12/LINUX/X64"
    platform.mkdir(parents=True)
    (platform / "worker.py").write_text("PLATFORM_WORKER_SENTINEL = True\n")
    functions = Path(__file__).resolve().parents[1] / "src/functions"
    code = textwrap.dedent("""
        import importlib, json, sys
        from pathlib import Path
        platform, application = map(Path, sys.argv[1:])
        sys.path.insert(0, str(platform))
        host_worker = importlib.import_module("worker")
        assert host_worker.PLATFORM_WORKER_SENTINEL is True
        sys.path.append(str(application))
        assert sys.path.index(str(platform)) < sys.path.index(str(application))
        entry = importlib.import_module("function_app")
        own = importlib.import_module("booking_worker")
        assert entry.OutboxWorker is own.OutboxWorker
        assert Path(own.__file__).resolve() == (application / "booking_worker.py").resolve()
        assert own.OutboxWorker.__module__ == "booking_worker"
        assert sys.modules["worker"] is host_worker
        observed = {
            function.get_function_name(): next(binding["type"] for binding in function.get_dict_repr()["bindings"]
                                               if binding["type"].endswith("Trigger"))
            for function in entry.app.get_functions()
        }
        assert observed == {"DispatchBookingOutbox": "timerTrigger",
                            "ProcessBookingNotification": "queueTrigger",
                            "RecordPoisonBookingNotification": "queueTrigger"}
        print(json.dumps({"platform_worker_preloaded": True, "own_business_module": own.OutboxWorker.__module__,
                          "trigger_registration": observed}))
    """)
    result = subprocess.run([sys.executable, "-I", "-B", "-c", code, str(platform), str(functions)],
                            capture_output=True, text=True, check=False, timeout=30)
    assert result.returncode == 0, result.stderr
    observed = json.loads(result.stdout)
    assert observed["platform_worker_preloaded"] is True
    assert observed["own_business_module"] == "booking_worker"
