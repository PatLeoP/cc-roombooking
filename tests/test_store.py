from __future__ import annotations

import json
import multiprocessing
import sqlite3
import sys
import types
from types import SimpleNamespace

import pytest

from booking_app.store import AzureTableStore, Change, Conflict, SQLiteStore, StorageUnavailable


def test_sqlite_persists_isolates_partitions_and_returns_detached_objects(tmp_path):
    path = tmp_path / "nested" / "bookings.sqlite3"
    store = SQLiteStore(path)
    store.transact("day-one", [Change("create", "booking:one", {"seats": 2, "nested": [1]})])
    store.transact("day-two", [Change("create", "booking:one", {"seats": 4})])

    original = store.get("day-one", "booking:one")
    original.data["nested"].append(2)
    reopened = SQLiteStore(path)
    assert reopened.get("day-one", "booking:one").data == {"seats": 2, "nested": [1]}
    assert reopened.get("day-two", "booking:one").data == {"seats": 4}
    assert reopened.get("day-one", "absent") is None
    reopened.ping()


def test_sqlite_prefix_is_literal_case_sensitive_and_parameterized(tmp_path):
    store = SQLiteStore(tmp_path / "bookings.sqlite3")
    partition = "day' or '1' eq '1"
    store.transact(
        partition,
        [
            Change("create", "booking:normal", {}),
            Change("create", "book%_quote'one", {}),
            Change("create", "BOOKING:upper", {}),
        ],
    )
    store.transact("other", [Change("create", "booking:other", {})])
    assert [item.key for item in store.query(partition, "book%_")] == ["book%_quote'one"]
    assert [item.key for item in store.query(partition, "booking:")] == ["booking:normal"]
    assert len(store.query(partition)) == 3


def test_sqlite_conflicts_roll_back_every_change(tmp_path):
    store = SQLiteStore(tmp_path / "bookings.sqlite3")
    store.transact("date", [Change("create", "slot", {"seats": 0})])
    before = store.get("date", "slot")
    with pytest.raises(Conflict):
        store.transact(
            "date",
            [Change("create", "booking", {"seats": 1}), Change("replace", "slot", {"seats": 1}, "stale")],
        )
    assert store.get("date", "booking") is None
    assert store.get("date", "slot") == before
    with pytest.raises(Conflict):
        store.transact("date", [Change("create", "slot", {"seats": 99})])
    assert store.get("date", "slot") == before


def test_sqlite_exact_versions_prevent_lost_updates_and_delete_recreate_aba(tmp_path):
    store = SQLiteStore(tmp_path / "bookings.sqlite3")
    store.transact("date", [Change("create", "slot", {"seats": 0})])
    first = store.get("date", "slot")
    store.transact("date", [Change("replace", "slot", {"seats": 1}, first.etag)])
    second = store.get("date", "slot")
    assert second.etag != first.etag
    with pytest.raises(Conflict):
        store.transact("date", [Change("delete", "slot", etag=first.etag)])
    store.transact("date", [Change("delete", "slot", etag=second.etag)])
    assert store.get("date", "slot") is None
    store.transact("date", [Change("create", "slot", {"seats": 0})])
    recreated = store.get("date", "slot")
    assert recreated.etag not in {first.etag, second.etag}
    with pytest.raises(Conflict):
        store.transact("date", [Change("replace", "slot", {"seats": 99}, first.etag)])


@pytest.mark.parametrize("kind", ["replace", "delete"])
@pytest.mark.parametrize("etag", [None, "", "*"])
def test_sqlite_rejects_unconditional_mutations(tmp_path, kind, etag):
    store = SQLiteStore(tmp_path / "bookings.sqlite3")
    with pytest.raises(Conflict):
        store.transact("date", [Change(kind, "slot", {}, etag)])


def test_sqlite_missing_mutation_is_a_conflict(tmp_path):
    store = SQLiteStore(tmp_path / "bookings.sqlite3")
    for kind in ("replace", "delete"):
        with pytest.raises(Conflict):
            store.transact("date", [Change(kind, "missing", {}, "version")])


def test_sqlite_rejects_invalid_batches_before_any_write(tmp_path):
    store = SQLiteStore(tmp_path / "bookings.sqlite3")
    for changes in (
        [Change("create", "same", {}), Change("create", "same", {})],
        [Change("create", str(index), {}) for index in range(101)],
        [Change("create", "one", {"bad": float("nan")})],
        [Change("create", "one", None)],
        [Change("create", "one", {"oversized": "x" * 33000})],
    ):
        with pytest.raises(ValueError):
            store.transact("date", changes)
    assert store.query("date") == []
    store.transact("date", [])


@pytest.mark.parametrize("path", ["", ":memory:", "file::memory:", "file:state?mode=memory"])
def test_sqlite_never_uses_memory_fallback(path):
    with pytest.raises(ValueError):
        SQLiteStore(path)


def test_sqlite_reports_unavailable_and_corrupt_state(tmp_path):
    with pytest.raises(StorageUnavailable):
        SQLiteStore(tmp_path)
    path = tmp_path / "bookings.sqlite3"
    store = SQLiteStore(path)
    store.transact("date", [Change("create", "slot", {})])
    with sqlite3.connect(path) as connection:
        connection.execute("UPDATE documents SET payload = 'not json'")
    with pytest.raises(StorageUnavailable):
        store.get("date", "slot")
    with pytest.raises(StorageUnavailable):
        store.query("date")
    with sqlite3.connect(path) as connection:
        connection.execute("DROP TABLE documents")
    for operation in (lambda: store.get("date", "slot"), lambda: store.query("date"), store.ping):
        with pytest.raises(StorageUnavailable):
            operation()


def _process_compare_and_swap(path, etag, ready, start, results):
    try:
        store = SQLiteStore(path)
        ready.put(True)
        if not start.wait(10):
            results.put("timeout")
            return
        try:
            store.transact("date", [Change("replace", "slot", {"seats": 1}, etag)])
        except Conflict:
            results.put("conflict")
        else:
            results.put("accepted")
    except Exception as exc:
        results.put(type(exc).__name__)


def test_sqlite_concurrent_processes_cannot_both_commit_the_same_version(tmp_path):
    path = tmp_path / "bookings.sqlite3"
    store = SQLiteStore(path)
    store.transact("date", [Change("create", "slot", {"seats": 0})])
    etag = store.get("date", "slot").etag
    context = multiprocessing.get_context("spawn")
    ready = context.Queue()
    start = context.Event()
    results = context.Queue()
    workers = [
        context.Process(target=_process_compare_and_swap, args=(path, etag, ready, start, results))
        for _ in range(4)
    ]
    try:
        for worker in workers:
            worker.start()
        for _ in workers:
            assert ready.get(timeout=15) is True
        start.set()
        outcomes = [results.get(timeout=15) for _ in workers]
        assert outcomes.count("accepted") == 1
        assert outcomes.count("conflict") == 3
        for worker in workers:
            worker.join(timeout=10)
            assert worker.exitcode == 0
    finally:
        for worker in workers:
            if worker.is_alive():
                worker.terminate()
                worker.join(timeout=5)
        ready.close()
        results.close()
    assert store.get("date", "slot").data == {"seats": 1}


class FakeAzureError(Exception):
    def __init__(self, code="", status_code=None):
        self.error_code = code
        self.status_code = status_code


class FakeNotFound(FakeAzureError):
    pass


class FakeEntity(dict):
    def __init__(self, key, data=None, etag='W/"version"'):
        super().__init__(RowKey=key, payload=json.dumps(data or {}))
        self.metadata = {"etag": etag}


class RecordingAzureClient:
    def __init__(self):
        self.operations = None
        self.query = None
        self.entities = []
        self.entity = FakeEntity("booking:one", {"seats": 2})
        self.error = None

    def get_entity(self, **kwargs):
        if self.error:
            raise self.error
        return self.entity

    def query_entities(self, **kwargs):
        self.query = kwargs

        def rows():
            if self.error:
                raise self.error
            yield from self.entities

        return rows()

    def submit_transaction(self, operations):
        self.operations = operations
        if self.error:
            raise self.error


def _azure_with_client(client):
    store = AzureTableStore("https://example.table.core.windows.net", "bookings")
    store._client = client
    store._sdk = (
        FakeAzureError,
        FakeNotFound,
        SimpleNamespace(IfNotModified="if-not-modified"),
        SimpleNamespace(REPLACE="replace"),
    )
    return store


def test_azure_etags_serialized_payload_and_same_partition_batch():
    client = RecordingAzureClient()
    store = _azure_with_client(client)
    document = store.get("date", "booking:one")
    assert document.data == {"seats": 2}
    assert document.etag == 'W/"version"'
    store.transact(
        "date",
        [
            Change("create", "booking:new", {"value": "é"}),
            Change("replace", "slot", {"seats": 3}, 'W/"old"'),
            Change("delete", "guard", etag='W/"guard"'),
        ],
    )
    create, replace, delete = client.operations
    assert create == ("create", {"PartitionKey": "date", "RowKey": "booking:new", "payload": '{"value":"é"}'})
    assert replace[0] == "update"
    assert replace[2] == {"etag": 'W/"old"', "match_condition": "if-not-modified", "mode": "replace"}
    assert delete == (
        "delete",
        {"PartitionKey": "date", "RowKey": "guard"},
        {"etag": 'W/"guard"', "match_condition": "if-not-modified"},
    )


def test_azure_query_passes_user_values_as_parameters_and_reads_all_pages():
    client = RecordingAzureClient()
    client.entities = [FakeEntity("book'one"), FakeEntity("book'two"), FakeEntity("other")]
    store = _azure_with_client(client)
    partition = "date' or '1' eq '1"
    documents = store.query(partition, "book'")
    assert [item.key for item in documents] == ["book'one", "book'two"]
    assert client.query["query_filter"] == "PartitionKey eq @partition and RowKey ge @prefix and RowKey lt @upper"
    assert client.query["parameters"] == {"partition": partition, "prefix": "book'", "upper": "book("}
    assert partition not in client.query["query_filter"]
    assert "book'" not in client.query["query_filter"]


def test_azure_distinguishes_absent_entity_missing_table_and_outage():
    client = RecordingAzureClient()
    store = _azure_with_client(client)
    client.error = FakeNotFound("EntityNotFound", 404)
    assert store.get("date", "missing") is None
    client.error = FakeNotFound("TableNotFound", 404)
    with pytest.raises(StorageUnavailable):
        store.get("date", "missing")
    with pytest.raises(StorageUnavailable):
        store.query("date")
    client.error = FakeNotFound("UnknownResource", 404)
    with pytest.raises(StorageUnavailable):
        store.get("date", "missing")
    client.error = FakeAzureError("ServerBusy", 503)
    for operation in (lambda: store.get("date", "one"), lambda: store.query("date"), store.ping):
        with pytest.raises(StorageUnavailable):
            operation()


@pytest.mark.parametrize(
    "error,expected",
    [
        (FakeAzureError("EntityAlreadyExists", 409), Conflict),
        (FakeAzureError("UpdateConditionNotSatisfied", 412), Conflict),
        (FakeNotFound("EntityNotFound", 404), Conflict),
        (FakeNotFound("TableNotFound", 404), StorageUnavailable),
        (FakeAzureError("TableBeingDeleted", 409), StorageUnavailable),
        (FakeAzureError("AuthorizationPermissionMismatch", 403), StorageUnavailable),
        (FakeAzureError("ServerBusy", 503), StorageUnavailable),
    ],
)
def test_azure_translates_transaction_conflicts_separately_from_failures(error, expected):
    client = RecordingAzureClient()
    client.error = error
    with pytest.raises(expected):
        _azure_with_client(client).transact("date", [Change("create", "one", {})])


def test_azure_rejects_corrupt_stored_documents():
    client = RecordingAzureClient()
    client.entity["payload"] = "[]"
    with pytest.raises(StorageUnavailable):
        _azure_with_client(client).get("date", "one")
    client.entity = {"RowKey": "one", "payload": "{}"}
    with pytest.raises(StorageUnavailable):
        _azure_with_client(client).get("date", "one")


def test_azure_ping_reads_existing_table_without_writes():
    client = RecordingAzureClient()
    _azure_with_client(client).ping()
    assert client.query["results_per_page"] == 1
    assert client.query["select"] == ["RowKey"]
    assert client.operations is None


def test_azure_initialization_is_lazy_and_selects_explicit_authentication(monkeypatch):
    calls = []
    modules = {}
    for name in ("azure", "azure.core", "azure.core.exceptions", "azure.data", "azure.data.tables", "azure.identity"):
        module = types.ModuleType(name)
        module.__path__ = []
        modules[name] = module
        monkeypatch.setitem(sys.modules, name, module)

    class FakeTableClient(RecordingAzureClient):
        def __init__(self, **kwargs):
            super().__init__()
            calls.append(("identity-client", kwargs))

        @classmethod
        def from_connection_string(cls, **kwargs):
            calls.append(("connection-string-client", kwargs))
            return RecordingAzureClient()

    def credential(**kwargs):
        calls.append(("credential", kwargs))
        return "managed-credential"

    modules["azure.core"].MatchConditions = SimpleNamespace(IfNotModified="if-not-modified")
    modules["azure.core.exceptions"].AzureError = FakeAzureError
    modules["azure.core.exceptions"].ResourceNotFoundError = FakeNotFound
    modules["azure.data.tables"].TableClient = FakeTableClient
    modules["azure.data.tables"].UpdateMode = SimpleNamespace(REPLACE="replace")
    modules["azure.identity"].DefaultAzureCredential = credential

    identity_store = AzureTableStore("https://example.table.core.windows.net", "bookings")
    connection_store = AzureTableStore("", "bookings", connection_string="explicit-test-value")
    assert calls == []
    identity_store.ping()
    assert calls[0] == ("credential", {"exclude_interactive_browser_credential": True})
    assert calls[1][1]["credential"] == "managed-credential"
    connection_store.ping()
    assert calls[2] == (
        "connection-string-client", {"conn_str": "explicit-test-value", "table_name": "bookings"}
    )
    assert len(calls) == 3


def test_azure_invalid_configuration_fails_explicitly():
    with pytest.raises(ValueError):
        AzureTableStore("", "bookings")
    with pytest.raises(ValueError):
        AzureTableStore("https://example.table.core.windows.net", "")
    with pytest.raises(ValueError):
        AzureTableStore("https://example.table.core.windows.net", "bookings", connection_string="")
