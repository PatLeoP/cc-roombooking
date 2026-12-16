"""Run only against a disposable fictional deployment; report local versus cloud honestly."""
import argparse
import asyncio
from collections import Counter
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import secrets
import time
from urllib.parse import urlsplit
import uuid

import httpx


async def run(args):
    if urlsplit(args.base_url).hostname not in {'localhost', '127.0.0.1'} and not args.allow_remote_fictional_target:
        raise SystemExit('Remote workloads require --allow-remote-fictional-target and an authorized fictional deployment.')
    nonce = uuid.uuid4().hex
    async with httpx.AsyncClient(base_url=args.base_url, timeout=30) as client:
        metadata = (await client.get('/api/rooms')).raise_for_status().json()
        day = (datetime.fromisoformat(metadata['local_today']) + timedelta(days=1)).date().isoformat()
        email, password = 'load-'+nonce+'@example.test', secrets.token_urlsafe(24)
        (await client.post('/api/auth/register', json={'email': email, 'name': 'Fictional load check', 'password': password})).raise_for_status()
        session = (await client.post('/api/auth/login', json={'email':email,'password':password})).raise_for_status().json()
        csrf = session['csrf_token']
        rooms = {room['id']: room for room in metadata['rooms']}
        measurements=[]
        counts=Counter()
        async def call(method,path,**kwargs):
            started=time.perf_counter()
            result=await client.request(method,path,**kwargs)
            measurements.append((method, time.perf_counter()-started))
            counts[str(result.status_code)]+=1
            if result.status_code >= 500 or result.status_code not in {200,201,409}:
                raise RuntimeError(f'Unexpected HTTP {result.status_code} during measured {method}')
            return result
        # Warm the search path before measuring; authentication is tested separately.
        (await client.get('/api/rooms/search',params={'date':day,'slot':'12:00'})).raise_for_status()
        async def logical_client(number):
            room_ids=['demo-library-study','demo-group-small']
            for index in range(args.iterations):
                room=room_ids[(number+index)%2]
                await call('GET','/api/rooms/search',params={'date':day,'slot':'12:00','party_size':1})
                result=await call('POST','/api/bookings',json={'room_id':room,'date':day,'slot':'12:00','party_size':1,'purpose':'Fictional load verification'},
                                  headers={'X-CSRF-Token':csrf,'Idempotency-Key':nonce+f'-{number}-{index}'})
                if result.status_code==201:
                    booking=result.json()
                    await call('DELETE','/api/bookings/'+booking['booking_id'],params={'date':day},headers={'X-CSRF-Token':csrf})
        started=time.perf_counter()
        await asyncio.gather(*(logical_client(i) for i in range(args.clients)))
        elapsed=time.perf_counter()-started
        records=(await client.get('/api/bookings',params={'date':day})).raise_for_status().json()['bookings']
        active=Counter()
        for record in records:
            if record['status']=='CONFIRMED': active[record['room_id']]+=record['allocation']
        slots=(await client.get('/api/availability',params={'date':day})).raise_for_status().json()['slots']
        for room_id,room in rooms.items():
            allocated=active[room_id]
            assert 0<=allocated<=room['capacity']
            if room['booking_mode']=='exclusive_room': assert allocated in {0,room['capacity']}
            state=next(slot for slot in slots if slot['room_id']==room_id and slot['slot']=='12:00')
            if room['booking_mode']=='shared_seats': assert state['remaining_seats']==room['capacity']-allocated
            else: assert state['available']==(allocated==0)
        def latency(values):
            values=sorted(values)
            return {'count':len(values),'p50_ms':round(values[int((len(values)-1)*.50)]*1000,2),
                    'p95_ms':round(values[int((len(values)-1)*.95)]*1000,2),'max_ms':round(max(values)*1000,2)} if values else {}
        result={'observed_utc':datetime.now(timezone.utc).isoformat(),'target':args.base_url,
                'environment':'LOCAL HTTP/SQLite; not Azure' if urlsplit(args.base_url).hostname in {'localhost','127.0.0.1'} else 'remote fictional target; record deployed identity separately',
                'predeclared_target':f'warm operation p95 <=1000ms at {args.clients} concurrent logical clients; no unexpected5xx; persisted invariants',
                'logical_clients':args.clients,'identity_model':'one fictional authenticated account shared across clients; auth excluded',
                'iterations_each':args.iterations,'elapsed_s':round(elapsed,3),'http_statuses':dict(counts),
                'operations_per_second':round(len(measurements)/elapsed,2),'latency':latency([v for _,v in measurements]),
                'latency_by_method':{method:latency([value for key,value in measurements if key==method]) for method in ['GET','POST','DELETE']},
                'created_records':len(records),'remaining_active_allocations':dict(active),'post_run_invariants':'PASS',
                'p95_target_passed':latency([v for _,v in measurements])['p95_ms']<=1000,
                'limits':'No cold-start, Azure capacity, multi-account auth throughput, soak, or provider delivery claims.'}
        (await client.post('/api/auth/logout',headers={'X-CSRF-Token':csrf})).raise_for_status()
        Path(args.output).write_text(json.dumps(result,indent=2)+'\n')
        print(json.dumps(result,indent=2))
        return 0 if result['p95_target_passed'] else 1

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--base-url',default='http://127.0.0.1:8000')
    p.add_argument('--clients',type=int,default=20)
    p.add_argument('--iterations',type=int,default=10)
    p.add_argument('--output',default='docs/evidence/LOCAL_LOAD.json')
    p.add_argument('--allow-remote-fictional-target',action='store_true')
    a=p.parse_args()
    if not 1<=a.clients<=100 or not 1<=a.iterations<=100: p.error('Bound clients/iterations to1..100')
    raise SystemExit(asyncio.run(run(a)))
