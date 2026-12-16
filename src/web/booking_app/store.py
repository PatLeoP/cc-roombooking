"""Conditional document storage with one-partition atomic transactions.

SQLite is a file-backed development adapter. Azure Tables uses an existing table;
provisioning belongs to deployment automation. Neither adapter falls back to memory.
"""

from __future__ import annotations

import json
import os
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterator, Literal, Protocol


class Conflict(Exception):
    """A transaction's create or version condition no longer holds."""


class StorageUnavailable(Exception):
    """Storage, credentials, configuration, or stored data cannot be used safely."""


@dataclass(frozen=True)
class Document:
    key: str
    data: dict
    etag: str


@dataclass(frozen=True)
class Change:
    kind: Literal["create", "replace", "delete"]
    key: str
    data: dict | None = None
    etag: str | None = None


class Store(Protocol):
    def get(self, partition: str, key: str) -> Document | None: ...

    def query(self, partition: str, prefix: str = "") -> list[Document]: ...

    def transact(self, partition: str, changes: list[Change]) -> None: ...

    def ping(self) -> None: ...

    def query_outbox(self) -> list[tuple[str, Document]]: ...


def _validate_name(value: str) -> None:
    if not isinstance(value, str) or not value:
        raise ValueError("Partition and document keys must be nonempty strings.")
    if any(char in "/\\#?" or ord(char) < 32 or 127 <= ord(char) <= 159 for char in value):
        raise ValueError("Partition and document keys contain a forbidden character.")
    try:
        size = len(value.encode("utf-16-le"))
    except UnicodeEncodeError as exc:
        raise ValueError("Partition and document keys must contain valid Unicode.") from exc
    if size > 1024:
        raise ValueError("Partition and document keys must fit in 1024 bytes.")


def _serialize(data: dict | None) -> str:
    if not isinstance(data, dict):
        raise ValueError("Create and replace changes require a JSON object.")
    payload = json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    if len(payload.encode("utf-16-le")) > 64 * 1024:
        raise ValueError("A document's JSON payload must fit in one Azure string property.")
    return payload


def _validate_changes(partition: str, changes: list[Change]) -> list[tuple[Change, str | None]]:
    _validate_name(partition)
    if len(changes) > 100:
        raise ValueError("A transaction may contain at most 100 changes.")
    seen: set[str] = set()
    validated = []
    for change in changes:
        _validate_name(change.key)
        if change.kind not in {"create", "replace", "delete"}:
            raise ValueError("Unknown storage change kind.")
        if change.key in seen:
            raise ValueError("Each document may appear only once in a transaction.")
        seen.add(change.key)
        if change.kind in {"replace", "delete"} and (
            not isinstance(change.etag, str) or not change.etag or change.etag == "*"
        ):
            raise Conflict("Replace and delete require an exact document ETag.")
        payload = _serialize(change.data) if change.kind != "delete" else None
        validated.append((change, payload))
    return validated


def _deserialize(key: str, payload: str, etag: str) -> Document:
    try:
        data = json.loads(payload)
    except (TypeError, ValueError) as exc:
        raise StorageUnavailable("Stored document JSON is invalid.") from exc
    if not isinstance(data, dict) or not isinstance(etag, str) or not etag:
        raise StorageUnavailable("Stored document data or version is invalid.")
    return Document(key=key, data=data, etag=etag)


class SQLiteStore:
    """Durable local adapter; every operation owns and closes its connection."""

    def __init__(self, path: str | os.PathLike[str]):
        raw_path = os.fspath(path)
        if not raw_path or raw_path == ":memory:" or raw_path.startswith("file:"):
            raise ValueError("SQLite development storage requires an explicit file path.")
        self.path = Path(raw_path).expanduser().resolve()
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self._connection() as connection:
                connection.execute(
                    "CREATE TABLE IF NOT EXISTS documents ("
                    "partition_key TEXT NOT NULL, document_key TEXT NOT NULL, "
                    "payload TEXT NOT NULL, etag TEXT NOT NULL, "
                    "PRIMARY KEY (partition_key, document_key))"
                )
        except OSError as exc:
            raise StorageUnavailable("SQLite storage could not be initialized.") from exc

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        connection = None
        try:
            connection = sqlite3.connect(self.path, timeout=10, isolation_level=None)
            connection.execute("PRAGMA busy_timeout = 10000")
            yield connection
        except sqlite3.Error as exc:
            raise StorageUnavailable("SQLite storage operation failed.") from exc
        finally:
            if connection is not None:
                connection.close()

    def get(self, partition: str, key: str) -> Document | None:
        _validate_name(partition)
        _validate_name(key)
        with self._connection() as connection:
            row = connection.execute(
                "SELECT document_key, payload, etag FROM documents "
                "WHERE partition_key = ? AND document_key = ?",
                (partition, key),
            ).fetchone()
        return _deserialize(*row) if row is not None else None

    def query(self, partition: str, prefix: str = "") -> list[Document]:
        _validate_name(partition)
        if prefix:
            _validate_name(prefix)
        elif not isinstance(prefix, str):
            raise ValueError("A document prefix must be a string.")
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT document_key, payload, etag FROM documents "
                "WHERE partition_key = ? AND substr(document_key, 1, ?) = ? "
                "ORDER BY document_key",
                (partition, len(prefix), prefix),
            ).fetchall()
        return [_deserialize(*row) for row in rows]

    def query_outbox(self) -> list[tuple[str, Document]]:
        # Cross-date discovery retains intent even after an arbitrarily long outage.
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT partition_key, document_key, payload, etag FROM documents "
                "WHERE substr(partition_key, 1, 5) = 'date:' "
                "AND substr(document_key, 1, 7) = 'outbox:' ORDER BY partition_key, document_key"
            ).fetchall()
        return [(partition, _deserialize(key, payload, etag)) for partition, key, payload, etag in rows]

    def transact(self, partition: str, changes: list[Change]) -> None:
        validated = _validate_changes(partition, changes)
        if not validated:
            return
        with self._connection() as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            for change, payload in validated:
                if change.kind == "create":
                    try:
                        connection.execute(
                            "INSERT INTO documents (partition_key, document_key, payload, etag) "
                            "VALUES (?, ?, ?, ?)",
                            (partition, change.key, payload, uuid.uuid4().hex),
                        )
                    except sqlite3.IntegrityError as exc:
                        raise Conflict("The document already exists.") from exc
                elif change.kind == "replace":
                    cursor = connection.execute(
                        "UPDATE documents SET payload = ?, etag = ? "
                        "WHERE partition_key = ? AND document_key = ? AND etag = ?",
                        (payload, uuid.uuid4().hex, partition, change.key, change.etag),
                    )
                    if cursor.rowcount != 1:
                        raise Conflict("The document changed or no longer exists.")
                else:
                    cursor = connection.execute(
                        "DELETE FROM documents WHERE partition_key = ? "
                        "AND document_key = ? AND etag = ?",
                        (partition, change.key, change.etag),
                    )
                    if cursor.rowcount != 1:
                        raise Conflict("The document changed or no longer exists.")

    def ping(self) -> None:
        with self._connection() as connection:
            connection.execute("SELECT document_key FROM documents LIMIT 1").fetchone()


def _prefix_successor(prefix: str) -> str | None:
    for index in range(len(prefix) - 1, -1, -1):
        codepoint = ord(prefix[index])
        if codepoint < 0x10FFFF:
            successor = codepoint + 1
            if 0xD800 <= successor <= 0xDFFF:
                successor = 0xE000
            return prefix[:index] + chr(successor)
    return None


class AzureTableStore:
    """Azure Table adapter with lazy SDK imports and no resource provisioning."""

    def __init__(self, endpoint: str, table_name: str, connection_string: str | None = None):
        if not isinstance(table_name, str) or not table_name.strip():
            raise ValueError("An existing Azure table name is required.")
        if connection_string is not None:
            if not isinstance(connection_string, str) or not connection_string.strip():
                raise ValueError("An explicit connection string cannot be empty.")
        elif not isinstance(endpoint, str) or not endpoint.strip():
            raise ValueError("An Azure Table endpoint is required for identity authentication.")
        self.endpoint = endpoint
        self.table_name = table_name
        self._connection_string = connection_string
        self._client: Any = None
        self._credential: Any = None
        self._sdk: Any = None
        self._client_lock = threading.Lock()

    def _get_client(self) -> Any:
        if self._client is not None:
            return self._client
        with self._client_lock:
            if self._client is not None:
                return self._client
            try:
                from azure.core import MatchConditions
                from azure.core.exceptions import AzureError, ResourceNotFoundError
                from azure.data.tables import TableClient, UpdateMode
                from azure.identity import DefaultAzureCredential
            except ImportError as exc:
                raise StorageUnavailable("Azure storage dependencies are not installed.") from exc
            self._sdk = (AzureError, ResourceNotFoundError, MatchConditions, UpdateMode)
            try:
                if self._connection_string is not None:
                    client = TableClient.from_connection_string(
                        conn_str=self._connection_string, table_name=self.table_name
                    )
                else:
                    self._credential = DefaultAzureCredential(exclude_interactive_browser_credential=True)
                    client = TableClient(
                        endpoint=self.endpoint, table_name=self.table_name, credential=self._credential
                    )
            except (AzureError, ValueError) as exc:
                raise StorageUnavailable("Azure storage configuration could not be initialized.") from exc
            self._client = client
            return client

    @staticmethod
    def _error_code(exc: Exception) -> str:
        code = getattr(exc, "error_code", None)
        return str(getattr(code, "value", code) or "")

    def _translate(self, exc: Exception, *, transaction: bool = False) -> Exception:
        code = self._error_code(exc)
        if code in {"TableNotFound", "TableBeingDeleted"}:
            return StorageUnavailable("The configured Azure table is unavailable.")
        if transaction and (
            code in {
                "EntityAlreadyExists", "ResourceAlreadyExists", "EntityNotFound", "ResourceNotFound",
                "UpdateConditionNotSatisfied", "ConditionNotMet",
            }
            or getattr(exc, "status_code", None) in {404, 409, 412}
        ):
            return Conflict("An Azure transaction's document conditions no longer hold.")
        return StorageUnavailable("Azure storage operation failed.")

    @staticmethod
    def _document(entity: Any) -> Document:
        try:
            key = entity["RowKey"]
            payload = entity["payload"]
            etag = entity.metadata["etag"]
        except (KeyError, TypeError, AttributeError) as exc:
            raise StorageUnavailable("The Azure table contains an invalid document.") from exc
        return _deserialize(key, payload, etag)

    def get(self, partition: str, key: str) -> Document | None:
        _validate_name(partition)
        _validate_name(key)
        client = self._get_client()
        azure_error, not_found, _, _ = self._sdk
        try:
            entity = client.get_entity(partition_key=partition, row_key=key)
        except not_found as exc:
            if self._error_code(exc) in {"EntityNotFound", "ResourceNotFound"}:
                return None
            raise self._translate(exc) from exc
        except azure_error as exc:
            raise self._translate(exc) from exc
        return self._document(entity)

    def query(self, partition: str, prefix: str = "") -> list[Document]:
        _validate_name(partition)
        if prefix:
            _validate_name(prefix)
        elif not isinstance(prefix, str):
            raise ValueError("A document prefix must be a string.")
        client = self._get_client()
        azure_error = self._sdk[0]
        query_filter = "PartitionKey eq @partition"
        parameters = {"partition": partition}
        if prefix:
            query_filter += " and RowKey ge @prefix"
            parameters["prefix"] = prefix
            upper = _prefix_successor(prefix)
            if upper is not None:
                query_filter += " and RowKey lt @upper"
                parameters["upper"] = upper
        try:
            entities = client.query_entities(query_filter=query_filter, parameters=parameters)
            documents = [self._document(entity) for entity in entities]
        except azure_error as exc:
            raise self._translate(exc) from exc
        return sorted((item for item in documents if item.key.startswith(prefix)), key=lambda item: item.key)

    def query_outbox(self) -> list[tuple[str, Document]]:
        # Deliberate full range scan for this small project. Archive terminal events as it grows.
        client = self._get_client()
        azure_error = self._sdk[0]
        try:
            entities = client.query_entities(
                query_filter="PartitionKey ge @start and PartitionKey lt @end and RowKey ge @prefix and RowKey lt @upper",
                parameters={"start": "date:", "end": "date;", "prefix": "outbox:", "upper": "outbox;"},
            )
            result = []
            for entity in entities:
                partition = entity.get("PartitionKey")
                if not isinstance(partition, str):
                    raise StorageUnavailable("The Azure outbox partition is invalid.")
                document = self._document(entity)
                if partition.startswith("date:") and document.key.startswith("outbox:"):
                    result.append((partition, document))
            return sorted(result, key=lambda item: (item[0], item[1].key))
        except azure_error as exc:
            raise self._translate(exc) from exc

    def transact(self, partition: str, changes: list[Change]) -> None:
        validated = _validate_changes(partition, changes)
        if not validated:
            return
        client = self._get_client()
        azure_error, _, match_conditions, update_mode = self._sdk
        operations = []
        for change, payload in validated:
            entity = {"PartitionKey": partition, "RowKey": change.key}
            if change.kind != "delete":
                entity["payload"] = payload
            if change.kind == "create":
                operations.append(("create", entity))
            else:
                options = {"etag": change.etag, "match_condition": match_conditions.IfNotModified}
                if change.kind == "replace":
                    options["mode"] = update_mode.REPLACE
                    operations.append(("update", entity, options))
                else:
                    operations.append(("delete", entity, options))
        try:
            client.submit_transaction(operations)
        except azure_error as exc:
            raise self._translate(exc, transaction=True) from exc

    def ping(self) -> None:
        client = self._get_client()
        azure_error = self._sdk[0]
        try:
            rows = client.query_entities(
                query_filter="PartitionKey eq @partition",
                parameters={"partition": "__readiness__"},
                results_per_page=1,
                select=["RowKey"],
            )
            next(iter(rows), None)
        except azure_error as exc:
            raise self._translate(exc) from exc
