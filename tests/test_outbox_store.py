"""Outbox discovery must survive long outages and report data failures honestly."""
import pytest
from booking_app.store import Change, SQLiteStore, StorageUnavailable
from test_store import RecordingAzureClient, FakeEntity, FakeAzureError, _azure_with_client


def test_sqlite_outbox_discovers_old_future_and_cancel_events_after_restart(tmp_path):
    path = tmp_path / 'outbox.sqlite'
    store = SQLiteStore(path)
    for partition in ['date:2025-01-01', 'date:2026-12-30']:
        store.transact(partition, [Change('create', 'outbox:a', {'status': 'PENDING'}),
                                   Change('create', 'booking:a', {})])
    store.transact('users', [Change('create', 'outbox:private', {})])
    found = SQLiteStore(path).query_outbox()
    assert [(partition, doc.key) for partition, doc in found] == [
        ('date:2025-01-01', 'outbox:a'), ('date:2026-12-30', 'outbox:a')]


def test_azure_outbox_reads_all_pages_with_partition_and_row_ranges():
    client = RecordingAzureClient()
    a, b = FakeEntity('outbox:a'), FakeEntity('outbox:b')
    a['PartitionKey'], b['PartitionKey'] = 'date:2025-01-01', 'date:2026-12-30'
    client.entities = [b, a]
    found = _azure_with_client(client).query_outbox()
    assert [partition for partition, _ in found] == ['date:2025-01-01', 'date:2026-12-30']
    assert client.query['parameters'] == {'start': 'date:', 'end': 'date;', 'prefix': 'outbox:', 'upper': 'outbox;'}
    client.error = FakeAzureError('ServerBusy', 503)
    with pytest.raises(StorageUnavailable):
        _azure_with_client(client).query_outbox()
