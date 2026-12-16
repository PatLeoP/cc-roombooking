"""Separate application processes compete over one persisted allocation."""
from datetime import date, datetime, timezone
import multiprocessing as mp
import pytest
from booking_app.models import BookingRequest
from booking_app.service import BookingError, BookingService
from booking_app.store import SQLiteStore

DAY = date(2026, 12, 1)

def clock():
    return datetime(2026, 11, 30, 7, tzinfo=timezone.utc)


def change(path, room, operation, booking_id, gate, result):
    service = BookingService(SQLiteStore(path), clock=clock)
    gate.wait(15)
    try:
        if operation == 'cancel':
            record = service.cancel('alice', DAY, booking_id)
        else:
            record, _ = service.create('bob', BookingRequest(
                room_id=room, date=DAY, slot='09:00', party_size=4), 'bob-reservation-key')
        result.put((operation, 200, record['booking_id']))
    except BookingError as error:
        result.put((operation, error.status, ''))


@pytest.mark.parametrize('room', ['demo-library-study', 'demo-group-small'])
def test_process_create_retry_and_double_cancel_never_double_release(tmp_path, room):
    path = str(tmp_path / 'integrity.sqlite')
    store = SQLiteStore(path)
    service = BookingService(store, clock=clock)
    req = BookingRequest(room_id=room, date=DAY, slot='09:00', party_size=4)
    original, _ = service.create('alice', req, 'alice-reservation-key')
    context = mp.get_context('spawn')
    gate, results = context.Event(), context.Queue()
    workers = [context.Process(target=change, args=(path, room, op, original['booking_id'], gate, results))
               for op in ['cancel', 'cancel', 'create', 'create']]
    try:
        for worker in workers:
            worker.start()
        gate.set()
        outcomes = [results.get(timeout=30) for _ in workers]
        for worker in workers:
            worker.join(15)
            assert worker.exitcode == 0
        assert [status for op, status, _ in outcomes if op == 'cancel'] == [200, 200]
        assert all(status in {200, 409} for op, status, _ in outcomes if op == 'create')
        replacement, _ = service.create('bob', req, 'bob-reservation-key')
        replay, created = service.create('bob', req, 'bob-reservation-key')
        assert not created and replay['booking_id'] == replacement['booking_id']
        records = [doc.data for doc in store.query(f'date:{DAY}', 'booking:')]
        assert len(records) == 2
        assert sum(record['allocation'] for record in records if record['status'] == 'CONFIRMED') == 4
        assert store.get(f'date:{DAY}', f'slot:{room}:09:00').data['allocated'] == 4
        assert len(store.query(f'date:{DAY}', 'outbox:')) == 3
    finally:
        for worker in workers:
            if worker.is_alive():
                worker.terminate()
                worker.join(5)
        results.close()
