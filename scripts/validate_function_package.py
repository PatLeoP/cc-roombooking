"""Validate a staged Function ZIP locally; never call Azure or a hosted trigger."""
import importlib
import hashlib
import importlib.metadata
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
import platform
import sys
import tempfile
import zipfile


def validate(artifact):
    with tempfile.TemporaryDirectory(prefix='function-package-check-') as folder:
        root=Path(folder)
        with zipfile.ZipFile(artifact) as archive:
            for name in archive.namelist():
                path=Path(name)
                if path.is_absolute() or '..' in path.parts:
                    raise ValueError('Unsafe artifact path.')
            archive.extractall(root)
        # Azure's host already owns a top-level worker.py before app indexing.
        # Reproduce both its import-cache entry and its path precedence locally.
        platform_worker_root=root/'_synthetic_azure_host/workers/python/3.12/LINUX/X64'
        platform_worker_root.mkdir(parents=True)
        (platform_worker_root/'worker.py').write_text('PLATFORM_WORKER_SENTINEL = True\n')
        sys.path.insert(0,str(root))
        sys.path.insert(0,str(platform_worker_root))
        for name in ('function_app','booking_worker','worker'):
            sys.modules.pop(name,None)
        platform_worker=importlib.import_module('worker')
        assert platform_worker.PLATFORM_WORKER_SENTINEL is True
        native_imports=['pydantic_core','cryptography.hazmat.bindings._rust',
                        'azure.data.tables','azure.identity','azure.storage.queue']
        for name in native_imports:
            importlib.import_module(name)
        module=importlib.import_module('function_app')
        functions={function.get_function_name():function.get_dict_repr() for function in module.app.get_functions()}
        expected={'DispatchBookingOutbox':'timerTrigger','ProcessBookingNotification':'queueTrigger',
                  'RecordPoisonBookingNotification':'queueTrigger'}
        observed={name:next(binding['type'] for binding in function['bindings']
                            if binding['type'].endswith('Trigger')) for name,function in functions.items()}
        assert observed==expected
        # Exercise the staged shared package and actual SQLite/native dependencies.
        from booking_app.models import BookingRequest
        from booking_app.service import BookingService, CAMPUS_TZ
        from booking_app.store import SQLiteStore
        from booking_worker import OutboxWorker
        assert module.OutboxWorker is OutboxWorker
        assert sys.modules['worker'] is platform_worker
        assert Path(sys.modules['booking_worker'].__file__).resolve()==(root/'booking_worker.py').resolve()
        assert Path(sys.modules['booking_app.service'].__file__).is_relative_to(root)
        assert Path(sys.modules['booking_app.store'].__file__).is_relative_to(root)
        store=SQLiteStore(root/'check.sqlite3')
        service=BookingService(store)
        day=datetime.now(timezone.utc).astimezone(CAMPUS_TZ).date()+timedelta(days=1)
        booking,_=service.create('fictional-linux-validator',BookingRequest(
            room_id='demo-library-study',date=day,slot='10:00',party_size=2),'linux-package-validation')
        event=store.query(f'date:{day}','outbox:')[0].data
        envelope={'schema_version':1,'event_id':event['event_id'],'date':event['date']}
        worker=OutboxWorker(store,None)
        first=worker.process(envelope)
        assert first['status']=='SIMULATED'
        assert worker.process(envelope)==first
        assert len(store.query(f'date:{day}','notification:'))==1
        assert store.get(f'date:{day}',f"booking:{booking['booking_id']}").data['notification_status']=='SIMULATED'
        assert store.get(f'date:{day}','slot:demo-library-study:10:00').data['allocated']==2
        return {'artifact_sha256':hashlib.sha256(Path(artifact).read_bytes()).hexdigest(),'platform':platform.platform(),'machine':platform.machine(),'python':platform.python_version(),
                'sdk_versions':{name:importlib.metadata.version(name) for name in
                    ['azure-functions','azure-storage-queue','azure-data-tables','azure-identity','pydantic']},
                'native_and_azure_sdk_imports':native_imports,'trigger_registration':observed,'staged_module_path_is_artifact':Path(module.__file__).is_relative_to(root),
                'platform_worker_preloaded_before_indexing':True,'platform_path_precedes_app':sys.path.index(str(platform_worker_root))<sys.path.index(str(root)),
                'business_worker_module':OutboxWorker.__module__,'business_worker_path_is_artifact':True,
                'durable_duplicate_safe_simulated_receipt':'PASS','live_azure_trigger_invoked':False,
                'limits':'Local staged ZIP and Linux dependencies only; no Azure host/bindings/storage/identity behavior proven.'}

if __name__=='__main__':
    if len(sys.argv)!=2: raise SystemExit('Usage: validate_function_package.py <staged-functions.zip>')
    print(json.dumps(validate(sys.argv[1]),indent=2))
