"""Real development-container health and volume persistence acceptance check."""
import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import subprocess
import time
import uuid
import httpx


def docker(*args, check=True):
    result=subprocess.run(['docker',*args],text=True,capture_output=True)
    if check and result.returncode: raise RuntimeError(result.stderr[-2000:])
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--image', default='campus-booking:dev')
    parser.add_argument('--output', default='docs/evidence/CONTAINER_CHECK.json')
    parser.add_argument('--expected-architecture', choices=['amd64','arm64'])
    args=parser.parse_args()
    image=args.image
    suffix=uuid.uuid4().hex[:12]
    name, volume='campus-booking-check-'+suffix,'campus-booking-data-'+suffix
    evidence={'observed_utc':datetime.now(timezone.utc).isoformat(),'image_id':docker('image','inspect',image,'--format','{{.Id}}').stdout.strip(),
              'architecture':docker('image','inspect',image,'--format','{{.Architecture}}').stdout.strip(),
              'runtime':docker('run','--rm',image,'python','--version').stdout.strip(),
              'uid':docker('run','--rm',image,'id','-u').stdout.strip()}
    evidence['image_tag']=image
    if args.expected_architecture:
        assert evidence['architecture']==args.expected_architecture
    def start():
        docker('run','-d','--name',name,'--mount',f'type=volume,source={volume},target=/app/.data',
               '-p','127.0.0.1:8767:8000','-e','APP_ENV=development',image)
        for _ in range(100):
            try:
                response=httpx.get('http://127.0.0.1:8767/health/ready',timeout=1)
                if response.status_code==200: return response.json()
            except httpx.HTTPError: pass
            time.sleep(.1)
        raise RuntimeError('Container did not become ready: '+docker('logs',name,check=False).stdout[-1000:])
    docker('volume','create','--label','project=campus-booking-local-check',volume)
    try:
        evidence['health_ready']=start()
        with httpx.Client(base_url='http://127.0.0.1:8767',timeout=10) as client:
            evidence['health_live']=client.get('/health/live').raise_for_status().json()
            assert 'text/html' in client.get('/').raise_for_status().headers['content-type']
            assert client.get('/static/app.js').status_code==200
            metadata=client.get('/api/rooms').raise_for_status().json()
            day=(datetime.fromisoformat(metadata['local_today'])+timedelta(days=1)).date().isoformat()
            email='container-'+suffix+'@example.test'
            client.post('/api/auth/register',json={'email':email,'name':'Container demo','password':'container only unique password'}).raise_for_status()
            session=client.post('/api/auth/login',json={'email':email,'password':'container only unique password'}).raise_for_status().json()
            ids=[]
            for room in ['demo-library-study','demo-group-small']:
                booking=client.post('/api/bookings',json={'room_id':room,'date':day,'slot':'10:00','party_size':2},
                                    headers={'X-CSRF-Token':session['csrf_token'],'Idempotency-Key':'container-key-'+room}).raise_for_status().json()
                ids.append(booking['booking_id'])
            # Recreate rather than merely restart, preserving only the mounted data volume.
            docker('rm','-f',name)
            evidence['recreated_health']=start()
            assert client.get('/api/auth/session').status_code==200
            records=client.get('/api/bookings',params={'date':day}).raise_for_status().json()['bookings']
            assert sorted(b['booking_id'] for b in records)==sorted(ids)
            public=client.get('/api/rooms/search',params={'date':day,'slot':'10:00'}).raise_for_status().json()['rooms']
            assert next(r for r in public if r['id']=='demo-library-study')['remaining_seats']==2
            assert next(r for r in public if r['id']=='demo-group-small')['available'] is False
            for booking_id in ids:
                client.delete('/api/bookings/'+booking_id,params={'date':day},headers={'X-CSRF-Token':session['csrf_token']}).raise_for_status()
            evidence.update(mounted_volume_recreation='PASS: session and both booking modes persisted',persisted_bookings=len(records),
                            cancellation_after_recreation='PASS')
        rejected=docker('run','--rm','-e','APP_ENV=production',image,check=False)
        assert rejected.returncode!=0
        evidence['invalid_production_container']='PASS: failed before serving'
    finally:
        docker('rm','-f',name,check=False)
        removed=docker('volume','rm',volume,check=False)
        evidence['temporary_container_volume_cleanup']='PASS' if removed.returncode==0 else 'FAILED; inspect '+volume
    Path(args.output).write_text(json.dumps(evidence,indent=2)+'\n')
    print(json.dumps(evidence,indent=2))

if __name__=='__main__': main()
