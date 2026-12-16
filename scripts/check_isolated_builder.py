"""Exercise the real local build phase; a test gate prevents all Azure calls and push."""
import importlib.util
import json
from pathlib import Path
import uuid

root=Path.cwd()
spec=importlib.util.spec_from_file_location('deployment',root/'infra/deploy.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class RegistryGate(Exception):pass
calls=[]
def blocked_azure(*args,**kwargs):
    calls.append(list(args))
    raise RegistryGate('No Azure command executed; stop after local build.')
cfg={'resource_prefix':'localcheck','image_build':'local'}
run_id=str(uuid.uuid4())
deployment=m.Deployment(cfg,root/'.cache/not-created-state.json',azure=blocked_azure)
deployment.state={'deployment_id':run_id,'registry_server':'local-check.invalid'}
deployment.docker_endpoint=deployment.docker.preflight()
image='campus-booking:isolated-amd64-check'
try:
    deployment.publish_image(image,'local-check')
    raise AssertionError('Registry gate was not reached.')
except RegistryGate:
    pass
assert calls==[['acr','login','--name','localcheckacr','--expose-token']]
stage=root/'.cache/deployment'/run_id
assert not list(stage.glob('docker-auth-*'))
result={'local_endpoint_kind':'unix','built_platform':deployment.docker('image','inspect',image,'--format','{{.Os}}/{{.Architecture}}'),
        'image_id':deployment.docker('image','inspect',image,'--format','{{.Id}}'),
        'actual_local_build_in_isolated_configuration':'PASS','temporary_configuration_cleanup':'PASS',
        'azure_command_executed':False,'registry_token_requested':False,'image_pushed':False,
        'limit':'Stub gate stops before any Azure SDK/CLI authentication or push; those remain unverified.'}
assert result['built_platform']=='linux/amd64'
Path('docs/evidence/ISOLATED_LOCAL_BUILDER_CHECK.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
