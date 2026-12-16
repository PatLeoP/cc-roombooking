"""Actual Azure CLI missing-budget envelope; do not mistake denied/outage for absence."""
import importlib.util
from pathlib import Path
from types import SimpleNamespace
import pytest

SPEC=importlib.util.spec_from_file_location('azure_error_deploy',Path(__file__).resolve().parents[1]/'infra/deploy.py')
deploy=importlib.util.module_from_spec(SPEC);SPEC.loader.exec_module(deploy)


def response(monkeypatch,stderr):
    monkeypatch.setattr(deploy.subprocess,'run',lambda *a,**kw:SimpleNamespace(returncode=1,stdout='',stderr=stderr))
    return deploy.Azure({'subscription_id':'fixture-subscription'})


def test_actual_numeric_budget_404_is_missing_only_for_optional_lookup(monkeypatch):
    stderr='ERROR: Not Found({"error":{"code":"404","message":"No budget found matching budgetName: fixture"}})\n'
    azure=response(monkeypatch,stderr)
    assert azure('rest','--method','get','--url','https://management.azure.com/fixture',allow_missing=True) is None
    with pytest.raises(deploy.DeploymentError):
        azure('rest','--method','get','--url','https://management.azure.com/fixture')


def test_actual_bare_workspace_404_remains_only_optional_absence(monkeypatch):
    azure=response(monkeypatch,'ERROR: Not Found\n')
    assert azure('rest','--method','get','--url','https://management.azure.com/fixture',allow_missing=True) is None
    with pytest.raises(deploy.DeploymentError):
        azure('rest','--method','get','--url','https://management.azure.com/fixture')


@pytest.mark.parametrize('code',['QueueNotFound','ContainerNotFound','TableNotFound','RoleAssignmentNotFound','ContainerAppNotFound'])
def test_known_service_child_404_is_only_optional_absence(monkeypatch,code):
    azure=response(monkeypatch,'ERROR: Not Found({"error":{"code":"'+code+'","message":"missing child"}})')
    assert azure('rest','--method','get','--url','https://management.azure.com/fixture',allow_missing=True) is None
    with pytest.raises(deploy.DeploymentError):
        azure('rest','--method','get','--url','https://management.azure.com/fixture')


@pytest.mark.parametrize('stderr',[
    'ERROR: Forbidden({"error":{"code":"403","message":"No permission; reference 404"}})',
    'ERROR: Too Many Requests({"error":{"code":"429","message":"Back off"}})',
    'ERROR: Internal Server Error({"error":{"code":"500","message":"upstream"}})',
    'ERROR: Bad Request({"error":{"code":"404","message":"unknown validation"}})',
    'ERROR: Not Found({"error":{"code":"UnknownApiVersion","message":"schema error"}})',
    'ERROR: Forbidden({"error":{"code":"TableNotFound","message":"denied"}})',
    'ERROR: Bad Request({"error":{"code":"QueueNotFound","message":"invalid"}})',
    'ERROR: Internal Server Error({"error":{"code":"ContainerNotFound","message":"upstream"}})',
    'ERROR: Forbidden({"error":{"code":"RoleAssignmentNotFound","message":"denied"}})',
    'ERROR: Forbidden({"error":{"code":"ContainerAppNotFound","message":"denied"}})',
    'ERROR: Bad Request: Not Found',
    'ERROR: Not Found: UnknownApiVersion',
    'ERROR: Not Found({"error":{"code":"SubscriptionNotFound","message":"wrong subscription"}})',
    'ERROR: Not Found({"error":{"code":"SubscriptionStateForbidden","message":"subscription not ready"}})',
])
def test_optional_lookup_retains_permission_throttle_outage_and_unknown_errors(monkeypatch,stderr):
    azure=response(monkeypatch,stderr)
    with pytest.raises(deploy.DeploymentError) as error:
        azure('rest','--method','get','--url','https://management.azure.com/fixture',allow_missing=True)
    assert stderr not in str(error.value)


def budget_properties():
    return {'amount':8,'timeGrain':'Monthly','timePeriod':{'startDate':'2026-11-01T00:00:00Z'},
            'notifications':{'Actual80':{'enabled':True,'operator':'GreaterThanOrEqualTo','threshold':80,
                                       'thresholdType':'Actual','contactEmails':['demo@example.test']}}}


def test_actual_budget_case_and_integral_float_normalization_preserves_intent():
    expected=budget_properties()
    actual=budget_properties();actual['amount']=8.0
    actual['notifications']['actual80']=actual['notifications'].pop('Actual80')
    actual['notifications']['actual80']['threshold']=80.0
    assert deploy.Deployment.budget_signature(actual)==deploy.Deployment.budget_signature(expected)


@pytest.mark.parametrize('field,value',[
    ('threshold',81.0),('threshold',80.5),('contactEmails',['other@example.test']),
    ('enabled',False),('operator','GreaterThan'),('thresholdType','Forecasted'),
])
def test_actual_budget_normalization_still_detects_substantive_drift(field,value):
    expected=budget_properties();actual=budget_properties()
    actual['notifications']['Actual80'][field]=value
    assert deploy.Deployment.budget_signature(actual)!=deploy.Deployment.budget_signature(expected)


def test_budget_does_not_merge_ambiguous_notification_names():
    actual=budget_properties();actual['notifications']['actual80']=dict(actual['notifications']['Actual80'])
    with pytest.raises(deploy.DeploymentError):
        deploy.Deployment.budget_signature(actual)
