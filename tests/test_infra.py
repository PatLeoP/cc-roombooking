"""Offline deployment safety tests. Azure responses are explicit test doubles."""

import importlib.util
import base64
import json
from pathlib import Path
import subprocess
from types import SimpleNamespace
import zipfile
import uuid

import pytest

SPEC = importlib.util.spec_from_file_location("booking_deploy", Path(__file__).resolve().parents[1] / "infra/deploy.py")
deploy = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(deploy)
REAL_ROOT = deploy.ROOT
REAL_DOCKER = deploy.Docker


@pytest.fixture
def cfg():
    return {"subscription_id": "11111111-2222-3333-4444-555555555555", "subscription_offer": "Azure for Students",
            "region": "westeurope", "permitted_regions": ["westeurope"], "resource_group": "rg-fictional-booking-test",
            "resource_prefix": "fictionaltest", "project_tag": "fictional-booking-test", "monthly_budget_amount": 5,
            "budget_currency": "EUR", "alert_email": "host@example.test", "authorized_spend_limit": 10,
            "authorization_confirmed": True, "image_build": "local", "resource_group_mode": "new"}


@pytest.fixture
def project(tmp_path, monkeypatch):
    (tmp_path / "infra").mkdir()
    (tmp_path / "infra/target.example.json").write_bytes((REAL_ROOT / "infra/target.example.json").read_bytes())
    functions = tmp_path / "src/functions"
    functions.mkdir(parents=True)
    for name in ("function_app.py", "booking_worker.py", "host.json", "requirements.txt"):
        (functions / name).write_text("{}" if name.endswith(".json") else "# fictional package fixture\n")
    shared = tmp_path / "src/web/booking_app"
    shared.mkdir(parents=True)
    (shared / "store.py").write_text("# shared fixture\n")
    monkeypatch.setattr(deploy, "ROOT", tmp_path)
    monkeypatch.setattr(deploy, "Docker", FakeDocker)
    monkeypatch.setattr(deploy.time, "sleep", lambda seconds: None)
    return tmp_path


class FakeDocker:
    def __init__(self):
        self.calls = []
        self.fail_on = None
        self.auth_paths = []
        self.pushed_credentials = []
        self.image_platform = "linux/amd64"

    def preflight(self):
        self.calls.append((("preflight",), None))
        if self.fail_on == "preflight":
            raise deploy.DeploymentError("injected unavailable Docker engine")
        return "unix:///fictional/local/docker.sock"

    def __call__(self, *args, env=None):
        self.calls.append((args, env))
        config_path = Path(env["DOCKER_CONFIG"]) / "config.json"
        self.auth_paths.append(config_path)
        if args[0] == "build":
            # Seeded empty entry prevents native-store auto-detection while
            # containing no credential before the build succeeds.
            auths = json.loads(config_path.read_text())["auths"]
            assert len(auths) == 1 and list(auths.values()) == [{}]
        if args[0] == "push":
            data = json.loads(config_path.read_text())
            self.pushed_credentials.append(data)
            assert config_path.stat().st_mode & 0o777 == 0o600
            assert config_path.parent.stat().st_mode & 0o777 == 0o700
        if args[0] == self.fail_on:
            raise deploy.DeploymentError("injected Docker operation failure")
        return self.image_platform if args[:2] == ("image", "inspect") else ""


class FakeAzure:
    """Small ARM simulator with resource metadata, not a success-only mock."""
    def __init__(self, cfg, state_path, existing=False):
        self.cfg, self.state_path = cfg, state_path
        self.calls, self.web_specs = [], []
        self.existing, self.tags = existing, None
        self.location = "westeurope" if existing else cfg["region"]
        self.fail_prefix, self.deletion_sticks, self.outside_inventory = None, False, False
        self.token_server = deploy.names(cfg)["acr"] + ".azurecr.io"
        self.objects = {}
        self.provider_states = {name: "Registered" for name in deploy.REQUIRED_PROVIDERS}
        self.provider_policies = {}
        self.locks = []
        self.managed_by = None
        self.budget_currency = cfg["budget_currency"]
        self.before_mutation = None

    def definition(self, name):
        return f"/subscriptions/{self.cfg['subscription_id']}/providers/Microsoft.Authorization/roleDefinitions/" + str(uuid.uuid5(uuid.NAMESPACE_URL, name))

    def mutation(self, args):
        if self.before_mutation:
            self.before_mutation(args)

    def store_object(self, rid, payload):
        self.objects[rid.lower()] = {**payload, "id": rid}

    def __call__(self, *args, output="json", allow_missing=False):
        self.calls.append(args)
        if self.fail_prefix and args[:len(self.fail_prefix)] == self.fail_prefix:
            if not (self.fail_prefix == ("rest",) and "--method" in args and args[args.index("--method") + 1] == "get"):
                raise deploy.DeploymentError("injected CLI outage")
        if args[:2] == ("provider", "show"):
            namespace = args[args.index("--namespace") + 1]
            return {"state": self.provider_states[namespace], "policy": self.provider_policies.get(namespace)}
        if args[:2] == ("lock", "list"):
            return self.locks
        if args[:2] == ("provider", "register"):
            self.mutation(args)
            self.provider_states[args[args.index("--namespace") + 1]] = "Registered"
        if args[:2] == ("group", "exists"):
            return "true" if self.existing else "false"
        if args[:2] == ("group", "create"):
            self.mutation(args)
            state = json.loads(self.state_path.read_text())
            assert state["current_step"] == "resource-group"
            assert state["resource_group_id"] == deploy.group_id(self.cfg)
            self.existing = True
            self.tags = dict(value.split("=", 1) for value in args[args.index("--tags") + 1:])
        if args[:2] == ("group", "show"):
            return {"id": deploy.group_id(self.cfg), "tags": self.tags, "location": self.location, "managedBy": self.managed_by}
        if args[:2] == ("group", "delete"):
            self.mutation(args)
            assert json.loads(self.state_path.read_text())["status"] == "DELETING"
            if not self.deletion_sticks:
                self.existing = False
                self.objects.clear()
        if args[:1] == ("rest",):
            method = args[args.index("--method") + 1]
            rid = args[args.index("--url") + 1].removeprefix("https://management.azure.com").split("?", 1)[0]
            if method == "get":
                if rid.endswith("/providers/Microsoft.Consumption/budgets"):
                    return {"value": [obj for obj in self.objects.values() if
                            "/providers/Microsoft.Consumption/budgets/" in obj["id"]]}
                if rid.endswith("/providers/Microsoft.Authorization/roleAssignments"):
                    return {"value": [obj for obj in self.objects.values() if "/roleAssignments/" in obj["id"]]}
                return self.objects.get(rid.lower())
            self.mutation(args)
            if method == "put":
                payload = json.loads(Path(args[args.index("--body") + 1][1:]).read_text())
                if "/Microsoft.Consumption/budgets/" in rid and self.budget_currency is not None:
                    payload["properties"]["currentSpend"] = {"amount": 0, "unit": self.budget_currency}
                    if self.budget_currency == "NULL":
                        payload["properties"]["currentSpend"] = None
                if "/Microsoft.App/managedEnvironments/" in rid:
                    payload["properties"]["provisioningState"] = "Succeeded"
                checkpoint = json.loads(self.state_path.read_text())
                intent = next(entry for entry in checkpoint["manifest"].values() if entry["id"].lower() == rid.lower())
                assert intent["status"] == "CREATING"
                self.store_object(rid, payload)
            if method == "delete" and not self.deletion_sticks:
                self.objects.pop(rid.lower(), None)
            return None
        if args[:3] == ("role", "definition", "list"):
            return self.definition(args[args.index("--name") + 1])
        if args[:3] == ("role", "assignment", "create"):
            self.mutation(args)
            scope = args[args.index("--scope") + 1]
            rid = scope + "/providers/Microsoft.Authorization/roleAssignments/" + args[args.index("--name") + 1]
            self.store_object(rid, {"properties": {"principalId": args[args.index("--assignee-object-id") + 1],
                "roleDefinitionId": args[args.index("--role") + 1], "scope": scope}})
        if args[:3] == ("role", "assignment", "list"):
            return [{"id": obj["id"], "scope": obj.get("properties", {}).get("scope", "")}
                    for obj in self.objects.values() if "/roleAssignments/" in obj["id"]]
        creations = [(("identity", "create"), "Microsoft.ManagedIdentity/userAssignedIdentities"),
                     (("storage", "account", "create"), "Microsoft.Storage/storageAccounts"),
                     (("acr", "create"), "Microsoft.ContainerRegistry/registries"),
                     (("monitor", "log-analytics", "workspace", "create"), "Microsoft.OperationalInsights/workspaces"),
                     (("containerapp", "env", "create"), "Microsoft.App/managedEnvironments")]
        for prefix, resource_type in creations:
            if args[:len(prefix)] == prefix:
                self.mutation(args)
                name_flag = "--workspace-name" if "--workspace-name" in args else "--name"
                name = args[args.index(name_flag) + 1]
                tags = dict(value.split("=", 1) for value in args[args.index("--tags") + 1:])
                self.store_object(deploy.resource_id(self.cfg, resource_type, name), {"tags": tags})
        if args[:2] == ("identity", "show"):
            name = args[args.index("--name") + 1]
            return {"id": deploy.resource_id(self.cfg, "Microsoft.ManagedIdentity/userAssignedIdentities", name),
                    "principalId": name + "-principal", "clientId": name + "-client"}
        if args[:3] == ("containerapp", "env", "show"):
            return "random-env.westeurope.azurecontainerapps.io"
        if args[:2] == ("containerapp", "create"):
            self.mutation(args)
            spec = json.loads(Path(args[args.index("--yaml") + 1]).read_text())
            self.web_specs.append(spec)
            self.store_object(deploy.resource_id(self.cfg, "Microsoft.App/containerApps", spec["name"]), spec)
        if args[:3] == ("monitor", "diagnostic-settings", "create"):
            self.mutation(args)
            rid = args[args.index("--resource") + 1] + "/providers/Microsoft.Insights/diagnosticSettings/" + args[args.index("--name") + 1]
            self.store_object(rid, {})
        if args[:2] == ("resource", "show"):
            return "InstrumentationKey=fixture-not-a-secret"
        if args[:2] == ("acr", "show"):
            return deploy.names(self.cfg)["acr"] + ".azurecr.io"
        if args[:2] == ("acr", "login"):
            return {"loginServer": self.token_server, "accessToken": "fixture-registry-token"}
        if args[:2] == ("resource", "list"):
            if self.outside_inventory:
                return [{"id": "/subscriptions/OTHER/resourceGroups/OTHER/providers/other/resource"}]
            prefix = deploy.group_id(self.cfg) + "/providers/"
            return [{"id": obj["id"], "tags": obj.get("tags")} for obj in self.objects.values()
                    if obj["id"].startswith(prefix) and len(obj["id"][len(prefix):].split("/")) == 3
                    and "/Microsoft.Consumption/" not in obj["id"] and "/Microsoft.Authorization/" not in obj["id"]]
        return None


def config_file(tmp_path, cfg):
    path = tmp_path / "target.local.json"
    path.write_text(json.dumps(cfg))
    return path


def test_default_plan_is_offline_and_does_not_need_a_target(monkeypatch, capsys):
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: pytest.fail("Offline plan called a process"))
    assert deploy.main([]) == 0
    result = json.loads(capsys.readouterr().out)
    assert "OFFLINE" in result["mode"] and "no Azure command" in result["mode"]
    assert "alert, not a cap" in result["warning"]
    assert result["image_publication"]["builder"] == "local"


@pytest.mark.parametrize("action", ["deploy", "destroy"])
def test_missing_apply_never_invokes_azure_or_creates_state(project, cfg, action, monkeypatch, capsys):
    config = config_file(project, cfg)
    state = project / "state.json"
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: pytest.fail("Dry-run called Azure"))
    assert deploy.main([action, "--config", str(config), "--state", str(state)]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["apply"] is False
    assert result["resources"]["acr"] == "fictionaltestacr"
    assert not state.exists()


def test_apply_without_explicit_config_stops_before_any_process(monkeypatch, capsys):
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: pytest.fail("Missing config called Azure"))
    assert deploy.main(["deploy", "--apply"]) == 2
    assert "Provide --config" in capsys.readouterr().err


def test_unauthorized_apply_cannot_preflight_authenticate_build_or_push(project, cfg, monkeypatch, capsys):
    cfg["authorization_confirmed"] = False
    config = config_file(project, cfg)
    state = project / "state.json"
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: pytest.fail("Unauthorized apply ran an external command"))
    assert deploy.main(["deploy", "--apply", "--config", str(config), "--state", str(state)]) == 2
    assert "explicitly authorize" in capsys.readouterr().err
    assert not state.exists()


@pytest.mark.parametrize("changes", [
    {"authorization_confirmed": False}, {"subscription_id": "00000000-0000-0000-0000-000000000000"},
    {"subscription_id": "not-a-subscription"}, {"subscription_offer": "Pay as you go"},
    {"region": "eastus"}, {"permitted_regions": []}, {"resource_group": "unrelated"},
    {"resource_prefix": "bad;touch /tmp/oops"}, {"project_tag": "*"}, {"alert_email": ""},
    {"monthly_budget_amount": 11}, {"monthly_budget_amount": float("nan")},
    {"authorized_spend_limit": 0}, {"budget_currency": "euros"},
    {"image_build": "automatic"},
])
def test_incomplete_unauthorized_or_unsafe_targets_are_rejected(cfg, changes):
    with pytest.raises(deploy.DeploymentError):
        deploy.checked_target({**cfg, **changes})


def test_template_cannot_provision_and_unknown_target_fields_are_rejected(cfg):
    with pytest.raises(deploy.DeploymentError):
        deploy.checked_target(json.loads((REAL_ROOT / "infra/target.example.json").read_text()))
    with pytest.raises(deploy.DeploymentError):
        deploy.checked_target({**cfg, "extra_subscription": "other"})


def test_existing_group_is_never_adopted(project, cfg):
    state = project / "state.json"
    azure = FakeAzure(cfg, state, existing=True)
    with pytest.raises(deploy.DeploymentError, match="already exists"):
        deploy.Deployment(cfg, state, azure).create()
    assert not any(call[:2] == ("group", "create") or call[:1] == ("rest",) for call in azure.calls)
    assert not state.exists()


def test_interrupted_deployment_retains_intent_and_resumes_owned_group(project, cfg):
    state = project / "state.json"
    azure = FakeAzure(cfg, state)
    azure.fail_prefix = ("rest",)
    with pytest.raises(deploy.DeploymentError, match="outage"):
        deploy.Deployment(cfg, state, azure).create()
    checkpoint = json.loads(state.read_text())
    assert checkpoint["completed_steps"] == ["resource-group"]
    assert checkpoint["current_step"] == "budget"
    assert checkpoint["status"] == "DEPLOYING"
    azure.fail_prefix = None
    result = deploy.Deployment(cfg, state, azure).create()
    assert result["status"] == "DEPLOYED_UNVERIFIED"
    assert sum(call[:2] == ("group", "create") for call in azure.calls) == 1
    assert json.loads(state.read_text())["deployment_id"] == checkpoint["deployment_id"]


def test_resume_rejects_changed_application_source_but_retains_cleanup(project, cfg):
    state = project / "state.json"
    azure = FakeAzure(cfg, state)
    azure.fail_prefix = ("rest",)
    with pytest.raises(deploy.DeploymentError):
        deploy.Deployment(cfg, state, azure).create()
    old = json.loads(state.read_text())
    (project / "src/functions/booking_worker.py").write_text("# changed after checkpoint\n")
    before = len(azure.calls)
    with pytest.raises(deploy.DeploymentError, match="sources changed"):
        deploy.Deployment(cfg, state, azure).create()
    assert len(azure.calls) == before
    assert json.loads(state.read_text())["source_sha256"] == old["source_sha256"]
    azure.fail_prefix = None
    assert deploy.Deployment(cfg, state, azure).destroy()["resource_group_absent"] is True


def test_resumed_target_and_owned_tags_must_match_before_mutation(project, cfg):
    state = project / "state.json"
    azure = FakeAzure(cfg, state)
    azure.fail_prefix = ("rest",)
    with pytest.raises(deploy.DeploymentError):
        deploy.Deployment(cfg, state, azure).create()
    with pytest.raises(deploy.DeploymentError, match="different target"):
        deploy.Deployment({**cfg, "resource_group": "rg-other-project"}, state, azure)
    azure.fail_prefix = None
    azure.tags["booking-deployment"] = "someone-else"
    before = len(azure.calls)
    with pytest.raises(deploy.DeploymentError, match="ownership"):
        deploy.Deployment(cfg, state, azure).create()
    assert not any(call[:2] == ("group", "create") or (call[:1] == ("rest",) and "put" in call) for call in azure.calls[before:])


def test_provisioning_contract_has_private_bootstrap_host_probes_identity_scopes_and_no_keys(project, cfg):
    state = project / "state.json"
    azure = FakeAzure(cfg, state)
    deploy.Deployment(cfg, state, azure).create()
    specs = azure.web_specs
    assert len(specs) == 3
    assert [spec["properties"]["configuration"]["ingress"]["external"] for spec in specs] == [False, False, True]
    assert all(spec["properties"]["configuration"]["ingress"]["allowInsecure"] is False for spec in specs)
    production = specs[-1]["properties"]["template"]["containers"][0]
    env = {item["name"]: item["value"] for item in production["env"]}
    assert env["APP_ENV"] == "production" and env["STORAGE_BACKEND"] == "azure"
    assert env["PUBLIC_ORIGIN"] == "https://fictionaltest-web.random-env.westeurope.azurecontainerapps.io"
    assert ".internal." not in env["PUBLIC_ORIGIN"]
    assert "--no-proxy-headers" in production["args"]
    for probe in production["probes"]:
        assert probe["httpGet"]["httpHeaders"] == [{"name": "Host", "value": env["PUBLIC_ORIGIN"][8:]}]
    assert production["image"].startswith("fictionaltestacr.azurecr.io/")
    roles = [call for call in azure.calls if call[:3] == ("role", "assignment", "create")]
    assert roles and all("--assignee-object-id" in call for call in roles)
    assert all(call[call.index("--scope") + 1].startswith(deploy.group_id(cfg) + "/") for call in roles)
    table_roles = [call for call in roles if call[call.index("--role") + 1] == azure.definition("Storage Table Data Contributor")]
    assert len(table_roles) == 2
    assert all(call[call.index("--scope") + 1].endswith("/tables/campusbooking") for call in table_roles)
    assert any("/queues/booking-events-poison-poison" in " ".join(call) for call in roles)
    assert all(call[call.index("--role") + 1] != azure.definition("Storage Account Contributor") for call in roles)
    function = azure.objects[deploy.resource_id(cfg, "Microsoft.Web/sites", deploy.names(cfg)["function"]).lower()]
    flex = function["properties"]["functionAppConfig"]
    assert flex["runtime"] == {"name": "python", "version": "3.12"}
    assert flex["deployment"]["storage"]["authentication"]["type"] == "UserAssignedIdentity"
    assert flex["scaleAndConcurrency"]["maximumInstanceCount"] == 1
    assert function["properties"]["serverFarmId"].endswith("/serverfarms/fictionaltest-plan")
    assert flex["scaleAndConcurrency"]["instanceMemoryMB"] == 512
    assert flex["deployment"]["storage"]["authentication"]["userAssignedIdentityResourceId"].endswith("/userAssignedIdentities/fictionaltest-worker-id")
    plan = azure.objects[function["properties"]["serverFarmId"].lower()]
    assert plan["sku"] == {"name": "FC1", "tier": "FlexConsumption"}
    assert plan["properties"]["reserved"] is True
    set_call = next(call for call in azure.calls if call[:4] == ("functionapp", "config", "appsettings", "set"))
    assert "AzureWebJobsStorage__credential=managedidentity" in set_call
    assert not any(value.startswith(("FUNCTIONS_WORKER_RUNTIME=", "FUNCTIONS_EXTENSION_VERSION=")) for value in set_call)
    assert not any("connection-string" in str(value).lower() or "listkeys" in str(value).lower()
                   for call in azure.calls for value in call)
    contents = state.read_text()
    assert "host@example.test" not in contents and "InstrumentationKey" not in contents
    assert "DEPLOYED_UNVERIFIED" in contents


def test_out_of_scope_inventory_is_never_tagged(project, cfg):
    state = project / "state.json"
    azure = FakeAzure(cfg, state)
    cfg["resource_group_mode"] = "existing_empty"
    azure.existing = True
    azure.outside_inventory = True
    with pytest.raises(deploy.DeploymentError, match="out-of-scope"):
        deploy.Deployment(cfg, state, azure).create()
    assert not any(call[:2] == ("tag", "update") for call in azure.calls)
    assert not state.exists()


def test_cleanup_requires_state_exact_ownership_and_verified_absence(project, cfg):
    state = project / "state.json"
    azure = FakeAzure(cfg, state)
    with pytest.raises(deploy.DeploymentError, match="original schema-2 recovery state"):
        deploy.Deployment(cfg, state, azure).destroy()
    azure.fail_prefix = ("rest",)
    with pytest.raises(deploy.DeploymentError):
        deploy.Deployment(cfg, state, azure).create()
    azure.fail_prefix = None
    azure.tags["project"] = "unrelated"
    with pytest.raises(deploy.DeploymentError, match="ownership"):
        deploy.Deployment(cfg, state, azure).destroy()
    assert not any(call[:2] == ("group", "delete") for call in azure.calls)
    azure.tags["project"] = cfg["project_tag"]
    azure.deletion_sticks = True
    with pytest.raises(deploy.DeploymentError, match="not been verified"):
        deploy.Deployment(cfg, state, azure).destroy()
    assert json.loads(state.read_text())["status"] == "DELETING"
    azure.deletion_sticks = False
    result = deploy.Deployment(cfg, state, azure).destroy()
    assert result["resource_group_absent"] is True and state.exists()
    assert json.loads(state.read_text())["status"] == "DELETED"
    delete = next(call for call in azure.calls if call[:2] == ("group", "delete"))
    assert delete[delete.index("--name") + 1] == cfg["resource_group"]


def test_cli_adapter_scopes_subscription_and_redacts_diagnostics(cfg, monkeypatch):
    seen = []
    def run(command, **kwargs):
        seen.append((command, kwargs))
        return SimpleNamespace(returncode=7, stdout="ACCOUNT_SECRET", stderr="PASSWORD_SECRET")
    monkeypatch.setattr(subprocess, "run", run)
    with pytest.raises(deploy.DeploymentError) as error:
        deploy.Azure(cfg)("group", "exists", "--name", cfg["resource_group"], output="tsv")
    assert "SECRET" not in str(error.value)
    command, kwargs = seen[0]
    assert command[command.index("--subscription") + 1] == cfg["subscription_id"]
    assert kwargs["capture_output"] is True and "shell" not in kwargs


def test_function_zip_contains_shared_package_and_no_local_secrets(tmp_path):
    output = tmp_path / "functions.zip"
    result = deploy.package_functions(output)
    with zipfile.ZipFile(output) as archive:
        names = set(archive.namelist())
        assert {"host.json", "function_app.py", "booking_worker.py", "requirements.txt", "booking_app/store.py", "booking_app/config.py"}.issubset(names)
        assert all("__pycache__" not in name and not name.endswith("local.settings.json") for name in names)
        assert all(not name.startswith(("/", "..")) for name in names)
    assert result["files"] == len(names) and len(result["sha256"]) == 64
    repeated = deploy.package_functions(tmp_path / "repeat.zip")
    assert repeated["sha256"] == result["sha256"]


def test_function_package_does_not_include_unapproved_json_settings(project):
    (project / "src/functions/local.settings.json").write_text('{"secret":"must-stay-local"}')
    (project / "src/functions/private-settings.json").write_text('{"secret":"must-stay-local"}')
    result = deploy.package_functions(project / "package.zip")
    with zipfile.ZipFile(result["path"]) as archive:
        assert "local.settings.json" not in archive.namelist()
        assert "private-settings.json" not in archive.namelist()
        assert all(b"must-stay-local" not in archive.read(name) for name in archive.namelist())


def test_local_publication_is_linux_amd64_own_registry_and_ephemeral_credentials(project, cfg, monkeypatch):
    original_config = project / "unrelated-docker-config"
    original_config.mkdir()
    (original_config / "cli-plugins").mkdir()
    sentinel = b'{"auths":{"unrelated.example":{"auth":"DO-NOT-TOUCH"}},"credsStore":"osxkeychain"}'
    (original_config / "config.json").write_bytes(sentinel)
    monkeypatch.setenv("DOCKER_CONFIG", str(original_config))
    for key in ("DOCKER_CONTEXT", "DOCKER_AUTH_CONFIG", "DOCKER_TLS_VERIFY", "DOCKER_CERT_PATH",
                "BUILDX_BUILDER", "BUILDX_CONFIG", "BUILDKIT_HOST"):
        monkeypatch.setenv(key, "unrelated-environment-value")
    state = project / "state.json"
    azure, docker = FakeAzure(cfg, state), FakeDocker()
    result = deploy.Deployment(cfg, state, azure, docker).create()
    image = json.loads(state.read_text())["image"]
    assert docker.calls[0][0] == ("preflight",)
    commands = [args for args, env in docker.calls if env]
    assert commands == [
        ("build", "--platform", "linux/amd64", "--file", "src/web/Dockerfile", "--tag", image, "."),
        ("image", "inspect", image, "--format", "{{.Os}}/{{.Architecture}}"), ("push", image)]
    assert image.startswith("fictionaltestacr.azurecr.io/campus-booking:run-")
    assert any(call[:2] == ("acr", "login") and "--expose-token" in call for call in azure.calls)
    assert not any(call[:2] == ("acr", "build") for call in azure.calls)
    credential_config = docker.pushed_credentials[0]
    assert set(credential_config["auths"]) == {"fictionaltestacr.azurecr.io"}
    auth = credential_config["auths"]["fictionaltestacr.azurecr.io"]["auth"]
    assert base64.b64decode(auth).decode() == "00000000-0000-0000-0000-000000000000:fixture-registry-token"
    assert credential_config["credsStore"] == "" and credential_config["credHelpers"] == {}
    assert credential_config["cliPluginsExtraDirs"] == [str(original_config / "cli-plugins")]
    assert all(not path.exists() for path in docker.auth_paths)
    assert (original_config / "config.json").read_bytes() == sentinel
    for _, env in docker.calls[1:]:
        assert env["DOCKER_HOST"] == "unix:///fictional/local/docker.sock"
        assert env["DOCKER_CONFIG"] != str(original_config)
        assert env["DOCKER_BUILDKIT"] == "1"
        assert all(key not in env for key in ("DOCKER_CONTEXT", "DOCKER_AUTH_CONFIG", "DOCKER_TLS_VERIFY",
            "DOCKER_CERT_PATH", "BUILDX_BUILDER", "BUILDX_CONFIG", "BUILDKIT_HOST"))
    assert "fixture-registry-token" not in state.read_text()
    assert "fixture-registry-token" not in repr(docker.calls)
    assert result["status"] == "DEPLOYED_UNVERIFIED"


def test_acr_remote_build_is_explicit_linux_amd64_without_local_docker_or_login(project, cfg):
    cfg["image_build"] = "acr"
    state = project / "state.json"
    azure, docker = FakeAzure(cfg, state), FakeDocker()
    docker.fail_on = "preflight"
    deploy.Deployment(cfg, state, azure, docker).create()
    assert docker.calls == []
    build = next(call for call in azure.calls if call[:2] == ("acr", "build"))
    assert build[build.index("--registry") + 1] == "fictionaltestacr"
    assert build[build.index("--platform") + 1] == "linux/amd64"
    assert build[build.index("--file") + 1] == "src/web/Dockerfile" and build[-1] == "."
    assert not any(call[:2] == ("acr", "login") for call in azure.calls)
    assert json.loads(state.read_text())["image_build"] == "acr"


def test_unavailable_local_engine_stops_before_any_azure_command_or_state(project, cfg):
    state = project / "state.json"
    azure, docker = FakeAzure(cfg, state), FakeDocker()
    docker.fail_on = "preflight"
    with pytest.raises(deploy.DeploymentError, match="unavailable Docker"):
        deploy.Deployment(cfg, state, azure, docker).create()
    assert azure.calls == [] and not state.exists()


@pytest.mark.parametrize("failure", ["build", "push"])
def test_local_failure_retains_checkpoint_and_removes_credentials_without_fallback(project, cfg, failure):
    state = project / "state.json"
    azure, docker = FakeAzure(cfg, state), FakeDocker()
    docker.fail_on = failure
    with pytest.raises(deploy.DeploymentError, match="Docker operation failure"):
        deploy.Deployment(cfg, state, azure, docker).create()
    checkpoint = json.loads(state.read_text())
    assert checkpoint["current_step"] == "web-image" and "web-image" not in checkpoint["completed_steps"]
    assert checkpoint["image_build"] == "local" and checkpoint["registry_server"] == "fictionaltestacr.azurecr.io"
    assert all(not path.exists() for path in docker.auth_paths)
    assert not any(call[:2] == ("acr", "build") for call in azure.calls)
    if failure == "build":
        assert not any(call[:2] == ("acr", "login") for call in azure.calls)
        assert not docker.pushed_credentials
    before = len(azure.calls)
    with pytest.raises(deploy.DeploymentError, match="different target"):
        deploy.Deployment({**cfg, "image_build": "acr"}, state, azure, docker)
    assert len(azure.calls) == before
    docker.fail_on = None
    assert deploy.Deployment(cfg, state, azure, docker).create()["status"] == "DEPLOYED_UNVERIFIED"
    assert json.loads(state.read_text())["deployment_id"] == checkpoint["deployment_id"]
    assert all(not path.exists() for path in docker.auth_paths)


@pytest.mark.parametrize("bad_platform", ["linux/arm64", "windows/amd64"])
def test_wrong_built_image_platform_cannot_authenticate_or_push(project, cfg, bad_platform):
    state = project / "state.json"
    azure, docker = FakeAzure(cfg, state), FakeDocker()
    docker.image_platform = bad_platform
    with pytest.raises(deploy.DeploymentError, match="not Linux/amd64"):
        deploy.Deployment(cfg, state, azure, docker).create()
    assert not any(call[:2] == ("acr", "login") for call in azure.calls)
    assert not docker.pushed_credentials
    assert all(not path.exists() for path in docker.auth_paths)


def test_token_for_another_registry_is_rejected_without_push_or_credential_residue(project, cfg):
    state = project / "state.json"
    azure, docker = FakeAzure(cfg, state), FakeDocker()
    azure.token_server = "unrelated.azurecr.io"
    with pytest.raises(deploy.DeploymentError, match="invalid credential response"):
        deploy.Deployment(cfg, state, azure, docker).create()
    assert not docker.pushed_credentials
    assert all(not path.exists() for path in docker.auth_paths)
    assert "fixture-registry-token" not in state.read_text()


def test_docker_adapter_captures_and_redacts_diagnostics(monkeypatch):
    calls = []
    def run(command, **kwargs):
        calls.append((command, kwargs))
        return SimpleNamespace(returncode=3, stdout="REGISTRY_TOKEN_SECRET", stderr="PASSWORD_SECRET")
    monkeypatch.setattr(subprocess, "run", run)
    with pytest.raises(deploy.DeploymentError) as error:
        REAL_DOCKER()("push", "fictional.azurecr.io/app:run-123", env={"DOCKER_CONFIG": "/tmp/fictional"})
    assert "SECRET" not in str(error.value)
    command, kwargs = calls[0]
    assert command == ["docker", "push", "fictional.azurecr.io/app:run-123"]
    assert kwargs["capture_output"] is True and "shell" not in kwargs


def test_local_preflight_rejects_remote_endpoint_before_contacting_engine(monkeypatch):
    for key in ("DOCKER_HOST", "DOCKER_CONTEXT"):
        monkeypatch.delenv(key, raising=False)
    calls = []
    def run(command, **kwargs):
        calls.append(command)
        return SimpleNamespace(returncode=0, stdout="tcp://remote.example:2375", stderr="")
    monkeypatch.setattr(subprocess, "run", run)
    with pytest.raises(deploy.DeploymentError, match="local Unix"):
        REAL_DOCKER().preflight()
    assert calls == [["docker", "context", "inspect", "--format", "{{.Endpoints.docker.Host}}"]]


@pytest.mark.parametrize("engine_os", ["linux", "windows"])
def test_local_preflight_preserves_unix_context_and_requires_linux(monkeypatch, engine_os):
    monkeypatch.setenv("DOCKER_CONTEXT", "desktop-linux")
    monkeypatch.setenv("DOCKER_HOST", "tcp://unused-override.example:2375")
    monkeypatch.setenv("DOCKER_TLS_VERIFY", "1")
    monkeypatch.setenv("DOCKER_CERT_PATH", "/unrelated-certificates")
    calls = []
    def run(command, **kwargs):
        calls.append((command, kwargs))
        output = "unix:///fictional/desktop/docker.sock" if command[1] == "context" else engine_os
        return SimpleNamespace(returncode=0, stdout=output, stderr="")
    monkeypatch.setattr(subprocess, "run", run)
    if engine_os == "linux":
        assert REAL_DOCKER().preflight() == "unix:///fictional/desktop/docker.sock"
    else:
        with pytest.raises(deploy.DeploymentError, match="Linux Docker engine"):
            REAL_DOCKER().preflight()
    assert calls[0][0] == ["docker", "context", "inspect", "desktop-linux", "--format", "{{.Endpoints.docker.Host}}"]
    env = calls[1][1]["env"]
    assert env["DOCKER_HOST"] == "unix:///fictional/desktop/docker.sock"
    assert all(key not in env for key in ("DOCKER_CONTEXT", "DOCKER_TLS_VERIFY", "DOCKER_CERT_PATH"))


def test_existing_empty_group_snapshot_precedes_first_write_and_metadata_is_untouched(project, cfg):
    cfg.update(resource_group_mode="existing_empty", region="spaincentral", permitted_regions=["spaincentral"])
    state = project / "state.json"
    azure = FakeAzure(cfg, state, existing=True)
    azure.tags = None
    original = {"id": deploy.group_id(cfg), "location": "westeurope", "tags": None, "managedBy": None}
    first = []
    def before_write(args):
        if first:
            return
        first.append(args)
        checkpoint = json.loads(state.read_text())
        assert checkpoint["group_baseline"] == original
        assert checkpoint["baseline_inventory"] == [] and checkpoint["baseline_locks"] == []
        assert checkpoint["manifest"]["budget"]["status"] == "CREATING"
        assert checkpoint["current_step"] == "budget"
    azure.before_mutation = before_write
    result = deploy.Deployment(cfg, state, azure).create()
    assert result["status"] == "DEPLOYED_UNVERIFIED"
    assert azure.tags is None and azure.location == "westeurope"
    assert not any(call[:2] in {("group", "create"), ("group", "update"), ("tag", "update")} for call in azure.calls)
    saved = json.loads(state.read_text())
    assert saved["resource_group_mode"] == "existing_empty"
    assert saved["budget_currency_verified"] == "EUR"
    assert saved["manifest"]["budget"]["id"].endswith("/" + saved["budget_name"])
    for entry in saved["manifest"].values():
        if entry["kind"] == "tagged":
            assert azure.objects[entry["id"].lower()]["tags"]["booking-deployment"] == saved["deployment_id"]
    flex_plan = azure.objects[deploy.resource_id(cfg, "Microsoft.Web/serverfarms", deploy.names(cfg)["plan"]).lower()]
    assert flex_plan["location"] == "spaincentral" and flex_plan["sku"]["name"] == "FC1"


def test_existing_nonempty_group_refuses_before_any_write_or_state(project, cfg):
    cfg["resource_group_mode"] = "existing_empty"
    state = project / "state.json"
    azure = FakeAzure(cfg, state, existing=True)
    unrelated = deploy.resource_id(cfg, "Microsoft.Storage/storageAccounts", "unrelateddata")
    azure.store_object(unrelated, {"tags": {"owner": "another-project"}})
    mutations = []
    azure.before_mutation = mutations.append
    with pytest.raises(deploy.DeploymentError, match="actually empty"):
        deploy.Deployment(cfg, state, azure).create()
    assert not mutations and not state.exists()
    assert azure.objects[unrelated.lower()]["tags"] == {"owner": "another-project"}


def test_disabled_smart_detection_group_is_checkpointed_before_insights(project, cfg):
    cfg["resource_group_mode"] = "existing_empty"
    state = project / "state.json"
    azure = FakeAzure(cfg, state, existing=True)
    group_id = deploy.resource_id(cfg, "Microsoft.Insights/actionGroups", "Application Insights Smart Detection")
    component_id = deploy.resource_id(cfg, "Microsoft.Insights/components", deploy.names(cfg)["insights"])
    observed = []
    receivers = {name + "Receivers" for name in ("armRole", "automationRunbook", "azureAppPush", "azureFunction",
                 "email", "eventHub", "itsm", "logicApp", "sms", "voice", "webhook")}

    def before_write(args):
        if args[:1] != ("rest",) or args[args.index("--method") + 1] != "put":
            return
        url = args[args.index("--url") + 1]
        if group_id in url:
            checkpoint = json.loads(state.read_text())
            entry = checkpoint["manifest"]["smart-detection-group"]
            assert entry == {"id": group_id, "api": "2023-01-01", "kind": "tagged", "status": "CREATING"}
            assert checkpoint["creation_order"][-1] == "smart-detection-group"
            assert "insights" not in checkpoint["manifest"]
            assert url == "https://management.azure.com" + group_id + "?api-version=2023-01-01"
            payload = json.loads(Path(args[args.index("--body") + 1][1:]).read_text())
            assert set(payload) == {"location", "tags", "properties"}
            assert payload["location"] == "global"
            assert payload["tags"] == {"project": cfg["project_tag"], "booking-deployment": checkpoint["deployment_id"]}
            assert payload["properties"] == {"groupShortName": "SmartDetect", "enabled": False,
                                               **{name: [] for name in receivers}}
            observed.append("group")
        elif component_id in url:
            assert observed == ["group"]
            assert json.loads(state.read_text())["manifest"]["smart-detection-group"]["status"] == "CREATED"
            assert azure.objects[group_id.lower()]["properties"]["enabled"] is False
            observed.append("insights")

    azure.before_mutation = before_write
    deploy.Deployment(cfg, state, azure).create()
    assert observed == ["group", "insights"]
    saved = json.loads(state.read_text())
    assert saved["creation_order"].index("smart-detection-group") < saved["creation_order"].index("insights")


def test_smart_detection_group_collision_in_existing_empty_target_refuses_before_writes(project, cfg):
    cfg["resource_group_mode"] = "existing_empty"
    state = project / "state.json"
    azure = FakeAzure(cfg, state, existing=True)
    existing = deploy.resource_id(cfg, "Microsoft.Insights/actionGroups", deploy.SMART_DETECTION_GROUP)
    azure.store_object(existing, {"tags": {}, "properties": {"enabled": True}})
    writes = []
    azure.before_mutation = writes.append
    with pytest.raises(deploy.DeploymentError, match="actually empty"):
        deploy.Deployment(cfg, state, azure).create()
    assert not writes and not state.exists()
    assert azure.objects[existing.lower()]["properties"]["enabled"] is True


def test_smart_detection_group_new_collision_on_resume_is_never_adopted(project, cfg):
    cfg["resource_group_mode"] = "existing_empty"
    state = project / "state.json"
    azure = FakeAzure(cfg, state, existing=True)
    azure.fail_prefix = ("monitor", "log-analytics", "workspace", "create")
    with pytest.raises(deploy.DeploymentError, match="injected CLI outage"):
        deploy.Deployment(cfg, state, azure).create()
    existing = deploy.resource_id(cfg, "Microsoft.Insights/actionGroups", deploy.SMART_DETECTION_GROUP)
    original = {"tags": {}, "properties": {"enabled": True}}
    azure.store_object(existing, original)
    azure.fail_prefix = None
    before = len(azure.calls)
    with pytest.raises(deploy.DeploymentError, match="pre-existing resource collision"):
        deploy.Deployment(cfg, state, azure).create()
    assert azure.objects[existing.lower()] == {**original, "id": existing}
    assert not any(call[:1] == ("rest",) and "put" in call and existing in call[call.index("--url") + 1]
                   for call in azure.calls[before:])
    assert "insights" not in json.loads(state.read_text())["manifest"]


@pytest.mark.parametrize("changed", ["enabled", "groupShortName", *deploy.ACTION_GROUP_RECEIVERS, "futureReceivers"])
def test_smart_detection_group_config_drift_refuses_resume_and_all_cleanup_deletes(project, cfg, changed):
    cfg["resource_group_mode"] = "existing_empty"
    state = project / "state.json"
    azure = FakeAzure(cfg, state, existing=True)
    deployment = deploy.Deployment(cfg, state, azure)
    deployment.create()
    group_id = deployment.state["manifest"]["smart-detection-group"]["id"]
    value = True if changed == "enabled" else "unexpected-name" if changed == "groupShortName" else [{"name": "unapproved-receiver"}]
    azure.objects[group_id.lower()]["properties"][changed] = value
    before = len(azure.calls)
    with pytest.raises(deploy.DeploymentError, match="must remain disabled with no receivers"):
        deployment.create()
    with pytest.raises(deploy.DeploymentError, match="must remain disabled with no receivers"):
        deployment.destroy()
    assert not any(call[:1] == ("rest",) and ("put" in call or "delete" in call) for call in azure.calls[before:])
    assert azure.objects[group_id.lower()]["properties"][changed] == value


def test_smart_detection_group_missing_or_null_receivers_remain_empty(project, cfg):
    state = project / "state.json"
    azure = FakeAzure(cfg, state)
    deployment = deploy.Deployment(cfg, state, azure)
    deployment.create()
    group_id = deployment.state["manifest"]["smart-detection-group"]["id"]
    props = azure.objects[group_id.lower()]["properties"]
    for index, name in enumerate(deploy.ACTION_GROUP_RECEIVERS):
        if index % 2:
            props.pop(name)
        else:
            props[name] = None
    assert deployment.verify_entry("smart-detection-group")["properties"]["enabled"] is False


@pytest.mark.parametrize("phase", ["insights", "function-code"])
def test_smart_detection_group_is_rechecked_after_provider_work(project, cfg, phase):
    cfg["resource_group_mode"] = "existing_empty"
    state = project / "state.json"
    azure = FakeAzure(cfg, state, existing=True)
    group_id = deploy.resource_id(cfg, "Microsoft.Insights/actionGroups", deploy.SMART_DETECTION_GROUP)
    component_id = deploy.resource_id(cfg, "Microsoft.Insights/components", deploy.names(cfg)["insights"])
    original = azure.store_object

    def store_then_change(rid, payload):
        original(rid, payload)
        if phase == "insights" and rid == component_id:
            azure.objects[group_id.lower()]["properties"]["enabled"] = True

    def call(*args, **kwargs):
        if phase == "function-code" and args[:4] == ("functionapp", "deployment", "source", "config-zip"):
            azure.objects[group_id.lower()]["properties"]["armRoleReceivers"] = [{"name": "unapproved-role"}]
        return azure(*args, **kwargs)

    azure.store_object = store_then_change
    with pytest.raises(deploy.DeploymentError, match="must remain disabled with no receivers"):
        deploy.Deployment(cfg, state, call).create()
    saved = json.loads(state.read_text())
    assert saved["manifest"]["smart-detection-group"]["status"] == "CREATED"
    assert saved["manifest"]["insights"]["status"] == "CREATED"
    assert saved["status"] != "DEPLOYED_UNVERIFIED"
    if phase == "insights":
        assert "environment" not in saved["manifest"]
    else:
        assert "function-code" in saved["completed_steps"]


def test_owned_smart_detection_group_is_deleted_after_its_component_only(project, cfg):
    cfg["resource_group_mode"] = "existing_empty"
    state = project / "state.json"
    azure = FakeAzure(cfg, state, existing=True)
    deployment = deploy.Deployment(cfg, state, azure)
    deployment.create()
    group_id = deployment.state["manifest"]["smart-detection-group"]["id"]
    component_id = deployment.state["manifest"]["insights"]["id"]
    unrelated = deploy.resource_id(cfg, "Microsoft.Insights/actionGroups", "unrelated-alerts")
    azure.store_object(unrelated, {"tags": {"owner": "someone-else"}})
    before = len(azure.calls)
    result = deployment.destroy()
    deletions = [call[call.index("--url") + 1].split("?", 1)[0].removeprefix("https://management.azure.com")
                 for call in azure.calls[before:] if call[:1] == ("rest",) and "delete" in call]
    assert deletions.index(component_id) < deletions.index(group_id)
    assert group_id.lower() not in azure.objects and unrelated.lower() in azure.objects
    assert result["preserved_resource_count"] == 1 and azure.tags is None and azure.existing
    assert deployment.state["manifest"]["smart-detection-group"]["status"] == "DELETED"


@pytest.mark.parametrize("marker", ["project", "booking-deployment"])
def test_smart_detection_group_ownership_drift_blocks_all_cleanup_deletes(project, cfg, marker):
    cfg["resource_group_mode"] = "existing_empty"
    state = project / "state.json"
    azure = FakeAzure(cfg, state, existing=True)
    deployment = deploy.Deployment(cfg, state, azure)
    deployment.create()
    group_id = deployment.state["manifest"]["smart-detection-group"]["id"]
    azure.objects[group_id.lower()]["tags"][marker] = "unrelated-owner"
    before = len(azure.calls)
    with pytest.raises(deploy.DeploymentError, match="ownership marker"):
        deployment.destroy()
    assert not any(call[:1] == ("rest",) and "delete" in call for call in azure.calls[before:])
    assert group_id.lower() in azure.objects


def test_older_manifest_cleanup_preserves_untracked_default_action_group(project, cfg):
    cfg["resource_group_mode"] = "existing_empty"
    state = project / "state.json"
    azure = FakeAzure(cfg, state, existing=True)
    deployment = deploy.Deployment(cfg, state, azure)
    deployment.create()
    # Model an earlier run: the backend-created default is not in its original ledger.
    old = deployment.state
    group_id = old["manifest"].pop("smart-detection-group")["id"]
    old["creation_order"].remove("smart-detection-group")
    old["completed_steps"].remove("smart-detection-group")
    azure.objects[group_id.lower()]["tags"] = {}
    deployment.save()
    result = deploy.Deployment(cfg, state, azure).destroy()
    assert result["preserved_resource_count"] == 1
    assert azure.objects == {group_id.lower(): azure.objects[group_id.lower()]}
    assert azure.objects[group_id.lower()]["tags"] == {} and azure.existing
    assert "smart-detection-group" not in json.loads(state.read_text())["manifest"]


@pytest.mark.parametrize("mode", ["new", "existing_empty"])
def test_unknown_later_group_resource_survives_manifest_cleanup(project, cfg, mode):
    cfg["resource_group_mode"] = mode
    state = project / "state.json"
    azure = FakeAzure(cfg, state, existing=mode == "existing_empty")
    deploy.Deployment(cfg, state, azure).create()
    original_tags = azure.tags
    unrelated = deploy.resource_id(cfg, "Microsoft.Storage/storageAccounts", "teammatelaterdata")
    payload = {"id": unrelated, "tags": {"owner": "teammate"}}
    azure.store_object(unrelated, payload)
    result = deploy.Deployment(cfg, state, azure).destroy()
    assert result["status"] == "RESOURCES_REMOVED_GROUP_PRESERVED"
    assert result["owned_resources_removed"] is True and result["preserved_resource_count"] == 1
    assert azure.existing and azure.tags == original_tags
    assert azure.objects == {unrelated.lower(): payload}
    assert not any(call[:2] in {("group", "delete"), ("tag", "update")} for call in azure.calls)
    saved = json.loads(state.read_text())
    assert saved["preserved_resource_ids"] == [unrelated]
    assert all(entry["status"] == "DELETED" for entry in saved["manifest"].values())


def test_existing_group_remains_exactly_unchanged_after_successful_child_deletion(project, cfg):
    cfg["resource_group_mode"] = "existing_empty"
    state = project / "state.json"
    azure = FakeAzure(cfg, state, existing=True)
    azure.tags = {"owner": "student", "preserve": "original"}
    original = dict(azure.tags)
    deploy.Deployment(cfg, state, azure).create()
    result = deploy.Deployment(cfg, state, azure).destroy()
    assert result["status"] == "RESOURCES_REMOVED_GROUP_PRESERVED"
    assert azure.existing and azure.tags == original and azure.location == "westeurope"
    assert not azure.objects
    assert not any(call[:2] == ("group", "delete") for call in azure.calls)


@pytest.mark.parametrize("currency", [None, "NULL", "USD"])
def test_budget_readback_missing_or_wrong_currency_blocks_before_billable_resources(project, cfg, currency):
    cfg.update(resource_group_mode="existing_empty", budget_currency="EUR")
    state = project / "state.json"
    azure = FakeAzure(cfg, state, existing=True)
    azure.budget_currency = currency
    with pytest.raises(deploy.DeploymentError, match="currentSpend.unit"):
        deploy.Deployment(cfg, state, azure).create()
    saved = json.loads(state.read_text())
    assert saved["current_step"] == "budget-currency" and saved["budget_currency_verified"] is None
    assert list(saved["manifest"]) == ["budget"]
    assert len(azure.objects) == 1
    budget = next(iter(azure.objects.values()))
    assert set(budget["properties"]["notifications"]) == {"Actual80"}
    assert budget["properties"]["notifications"]["Actual80"]["threshold"] == 80
    assert not any(call[:2] in {("identity", "create"), ("acr", "create")} or
                   call[:3] == ("storage", "account", "create") for call in azure.calls)
    assert deploy.Deployment(cfg, state, azure).destroy()["owned_resources_removed"] is True
    assert not azure.objects and azure.existing


def test_pending_create_reconciles_only_exact_run_owned_resource(project, cfg):
    cfg["resource_group_mode"] = "existing_empty"
    state = project / "state.json"
    azure = FakeAzure(cfg, state, existing=True)
    original_store = azure.store_object
    failed = []
    def lose_response(rid, payload):
        original_store(rid, payload)
        if rid.endswith("/userAssignedIdentities/fictionaltest-web-id") and not failed:
            failed.append(True)
            raise deploy.DeploymentError("lost response after identity create")
    azure.store_object = lose_response
    with pytest.raises(deploy.DeploymentError, match="lost response"):
        deploy.Deployment(cfg, state, azure).create()
    checkpoint = json.loads(state.read_text())
    assert checkpoint["manifest"]["web_identity"]["status"] == "CREATING"
    identity_id = checkpoint["manifest"]["web_identity"]["id"].lower()
    azure.objects[identity_id]["tags"]["booking-deployment"] = "another-run"
    before = len(azure.calls)
    with pytest.raises(deploy.DeploymentError, match="ownership marker"):
        deploy.Deployment(cfg, state, azure).create()
    assert not any(call[:2] == ("identity", "create") for call in azure.calls[before:])
    azure.objects[identity_id]["tags"]["booking-deployment"] = checkpoint["deployment_id"]
    assert deploy.Deployment(cfg, state, azure).create()["status"] == "DEPLOYED_UNVERIFIED"
    assert sum(call[:2] == ("identity", "create") and "fictionaltest-web-id" in call for call in azure.calls) == 1


def test_resume_never_adopts_a_new_collision_at_a_planned_resource_name(project, cfg):
    cfg["resource_group_mode"] = "existing_empty"
    state = project / "state.json"
    azure = FakeAzure(cfg, state, existing=True)
    azure.budget_currency = None
    with pytest.raises(deploy.DeploymentError, match="currentSpend.unit"):
        deploy.Deployment(cfg, state, azure).create()
    own_budget = next(iter(azure.objects.values()))
    own_budget["properties"]["currentSpend"] = {"amount": 0, "unit": cfg["budget_currency"]}
    collision = deploy.resource_id(cfg, "Microsoft.ManagedIdentity/userAssignedIdentities", "fictionaltest-web-id")
    azure.store_object(collision, {"tags": {"owner": "unrelated"}})
    with pytest.raises(deploy.DeploymentError, match="pre-existing resource collision"):
        deploy.Deployment(cfg, state, azure).create()
    assert azure.objects[collision.lower()]["tags"] == {"owner": "unrelated"}
    assert not any(call[:2] in {("identity", "create"), ("tag", "update")} for call in azure.calls)


@pytest.mark.parametrize("drift", ["budget", "role", "parent"])
def test_cleanup_revalidates_all_ownership_before_any_delete(project, cfg, drift):
    cfg["resource_group_mode"] = "existing_empty"
    state = project / "state.json"
    azure = FakeAzure(cfg, state, existing=True)
    deploy.Deployment(cfg, state, azure).create()
    saved = json.loads(state.read_text())
    if drift == "budget":
        entry = saved["manifest"]["budget"]
        azure.objects[entry["id"].lower()]["properties"]["notifications"]["Actual80"]["contactEmails"] = ["different@example.test"]
    elif drift == "role":
        entry = next(entry for entry in saved["manifest"].values() if entry["kind"] == "role")
        azure.objects[entry["id"].lower()]["properties"]["principalId"] = "unrelated-principal"
    else:
        entry = saved["manifest"]["storage-data"]
        azure.objects[entry["id"].lower()]["tags"]["project"] = "unrelated-project"
    before = len(azure.calls)
    with pytest.raises(deploy.DeploymentError):
        deploy.Deployment(cfg, state, azure).destroy()
    assert not any(call[:1] == ("rest",) and "delete" in call or call[:2] == ("group", "delete")
                   for call in azure.calls[before:])
    assert azure.existing


@pytest.mark.parametrize("kind", ["managed", "group-lock", "subscription-lock"])
def test_managed_or_locked_target_refuses_before_state_or_mutation(project, cfg, kind):
    cfg["resource_group_mode"] = "existing_empty"
    state = project / "state.json"
    azure = FakeAzure(cfg, state, existing=True)
    if kind == "managed":
        azure.managed_by = "/subscriptions/fictional/providers/Microsoft.Solutions/applications/owner"
    else:
        scope = deploy.group_id(cfg) if kind == "group-lock" else "/subscriptions/" + cfg["subscription_id"]
        azure.locks = [{"id": scope + "/providers/Microsoft.Authorization/locks/protect", "level": "CanNotDelete"}]
    writes = []
    azure.before_mutation = writes.append
    with pytest.raises(deploy.DeploymentError):
        deploy.Deployment(cfg, state, azure).create()
    assert not writes and not state.exists()


def test_missing_provider_blocks_deploy_without_registering_or_writing(project, cfg):
    state = project / "state.json"
    azure = FakeAzure(cfg, state)
    azure.provider_states["Microsoft.App"] = "NotRegistered"
    writes = []
    azure.before_mutation = writes.append
    with pytest.raises(deploy.DeploymentError, match="separate register-providers"):
        deploy.Deployment(cfg, state, azure).create()
    assert not writes and not state.exists()
    assert not any(call[:2] == ("provider", "register") for call in azure.calls)


def test_provider_registration_journals_original_bounded_set_and_never_unregisters(project, cfg):
    state = project / "state.json"
    azure = FakeAzure(cfg, state)
    azure.provider_states["Microsoft.App"] = "notregistered"
    azure.provider_states["Microsoft.Web"] = "NotRegistered"
    azure.provider_states["Microsoft.Authorization"] = "notregistered"
    azure.provider_policies["Microsoft.Authorization"] = "RegistrationFree"
    journal_path = state.with_name(state.name + ".providers.json")
    writes = []
    def before_registration(args):
        writes.append(args)
        journal = json.loads(journal_path.read_text())
        assert set(journal["intended_registrations"]) == {"Microsoft.App", "Microsoft.Web"}
        assert journal["original_states"]["Microsoft.Authorization"] == "RegistrationFree"
        assert journal["current"] == args[args.index("--namespace") + 1]
    azure.before_mutation = before_registration
    result = deploy.register_providers(cfg, state, azure)
    assert result["status"] == "REQUIRED_PROVIDERS_REGISTERED"
    assert [call[call.index("--namespace") + 1] for call in writes] == ["Microsoft.App", "Microsoft.Web"]
    assert all(call[:2] == ("provider", "register") and "--wait" in call for call in writes)
    assert not state.exists() and journal_path.exists()
    assert not any("unregister" in call for call in azure.calls)
    azure.provider_states["Microsoft.Storage"] = "NotRegistered"
    before = len(writes)
    with pytest.raises(deploy.DeploymentError, match="outside the original"):
        deploy.register_providers(cfg, state, azure)
    assert len(writes) == before


@pytest.mark.parametrize("action", ["deploy", "destroy", "register-providers"])
def test_all_apply_mutations_reject_pending_approval_before_any_external_command(project, cfg, monkeypatch, capsys, action):
    cfg["authorization_confirmed"] = False
    config = config_file(project, cfg)
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: pytest.fail("Unapproved mutation invoked a command"))
    assert deploy.main([action, "--apply", "--config", str(config)]) == 2
    assert "explicitly authorize" in capsys.readouterr().err


def test_pending_approval_plan_and_read_only_preflight_are_reviewable(project, cfg, monkeypatch, capsys):
    cfg.update(resource_group_mode="existing_empty", authorization_confirmed=False)
    config = config_file(project, cfg)
    assert deploy.main(["plan", "--config", str(config)]) == 0
    proposed = json.loads(capsys.readouterr().out)
    assert proposed["authorization_pending"] is True and proposed["resource_group_mode"] == "existing_empty"
    state = project / "state.json"
    azure = FakeAzure(cfg, state, existing=True)
    azure.before_mutation = lambda args: pytest.fail("Read-only preflight mutated Azure")
    monkeypatch.setattr(deploy, "Azure", lambda target: azure)
    assert deploy.main(["preflight", "--config", str(config), "--state", str(state)]) == 0
    assert json.loads(capsys.readouterr().out)["mutation"] is False
    assert not state.exists()


def test_budget_name_collision_is_refused_before_first_write(project, cfg, monkeypatch):
    cfg["resource_group_mode"] = "existing_empty"
    fixed = uuid.UUID("22222222-3333-4444-5555-666666666666")
    monkeypatch.setattr(deploy.uuid, "uuid4", lambda: fixed)
    state = project / "state.json"
    azure = FakeAzure(cfg, state, existing=True)
    budget_id = deploy.group_id(cfg) + "/providers/Microsoft.Consumption/budgets/booking-" + fixed.hex[:16]
    azure.store_object(budget_id, {"properties": {"amount": 99}})
    writes = []
    azure.before_mutation = writes.append
    with pytest.raises(deploy.DeploymentError, match="budget name already exists"):
        deploy.Deployment(cfg, state, azure).create()
    assert not writes and not state.exists()
    assert azure.objects[budget_id.lower()]["properties"]["amount"] == 99


@pytest.mark.parametrize("kind", ["budget", "role"])
def test_new_group_is_preserved_if_unrelated_budget_or_role_was_added(project, cfg, kind):
    state = project / "state.json"
    azure = FakeAzure(cfg, state)
    deploy.Deployment(cfg, state, azure).create()
    if kind == "budget":
        rid = deploy.group_id(cfg) + "/providers/Microsoft.Consumption/budgets/teammate-budget"
        payload = {"properties": {"amount": 99}}
    else:
        rid = deploy.group_id(cfg) + "/providers/Microsoft.Authorization/roleAssignments/77777777-7777-7777-7777-777777777777"
        payload = {"properties": {"scope": deploy.group_id(cfg), "principalId": "teammate"}}
    azure.store_object(rid, payload)
    result = deploy.Deployment(cfg, state, azure).destroy()
    assert result["status"] == "RESOURCES_REMOVED_GROUP_PRESERVED"
    assert azure.existing and set(azure.objects) == {rid.lower()}
    assert not any(call[:2] == ("group", "delete") for call in azure.calls)


@pytest.mark.parametrize("stderr,allow_missing,returns_none", [
    ("ERROR: (ResourceNotFound) resource absent", True, True),
    ("ERROR: (AuthorizationFailed) cannot read this resource", True, False),
    ("ERROR: (ResourceNotFound) resource absent", False, False),
])
def test_only_explicit_resource_not_found_is_deletion_absence(cfg, monkeypatch, stderr, allow_missing, returns_none):
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: SimpleNamespace(returncode=1, stdout="", stderr=stderr))
    if returns_none:
        assert deploy.Azure(cfg)("rest", "--method", "get", "--url", "https://management.azure.com/fictional", allow_missing=allow_missing) is None
    else:
        with pytest.raises(deploy.DeploymentError):
            deploy.Azure(cfg)("rest", "--method", "get", "--url", "https://management.azure.com/fictional", allow_missing=allow_missing)


def test_environment_explicit_mode_consumption_and_current_api(project, cfg):
    state = project / 'state.json'
    azure = FakeAzure(cfg, state)
    deployment = deploy.Deployment(cfg, state, azure)
    deployment.create()
    entry = deployment.state['manifest']['environment']
    props = azure.objects[entry['id'].lower()]['properties']
    assert props['environmentMode'] == 'WorkloadProfiles'
    assert props['workloadProfiles'] == [{'name': 'Consumption', 'workloadProfileType': 'Consumption'}]
    assert props['appLogsConfiguration'] == {'destination': 'azure-monitor'}
    assert 'vnetConfiguration' not in props
    assert any(call[:3] == ('rest', '--method', 'put') and entry['id']+'?api-version=2026-07-01' in call[call.index('--url')+1] for call in azure.calls)
    assert not any(call[:3] == ('containerapp', 'env', 'create') for call in azure.calls)
    assert deployment.state['environment_observation']['environment_mode'] == 'WorkloadProfiles'


@pytest.mark.parametrize('field,value', [
    ('environmentMode', 'Express'), ('workloadProfiles', [{'name':'D4','workloadProfileType':'D4'}]),
    ('appLogsConfiguration', {'destination':'none'}),
    ('vnetConfiguration', {'infrastructureSubnetId':'/foreign/subnet'}),
    ('provisioningState','Failed'), ('provisioningState', None),
])
def test_environment_reconcile_rejects_unapproved_or_failed_shape(project, cfg, field, value):
    state = project / 'state.json'; azure = FakeAzure(cfg, state)
    deployment = deploy.Deployment(cfg, state, azure); deployment.create()
    entry = deployment.state['manifest']['environment']
    azure.objects[entry['id'].lower()]['properties'][field] = value
    with pytest.raises(deploy.DeploymentError):
        deployment.wait_environment(entry['id'])


@pytest.mark.parametrize('pending', ['Creating', 'InitializationInProgress', 'InfrastructureSetupInProgress', 'InfrastructureSetupComplete'])
def test_environment_readiness_waits_and_times_out_without_new_writes(project, cfg, pending):
    state = project / 'state.json'; azure = FakeAzure(cfg, state)
    deployment = deploy.Deployment(cfg, state, azure); deployment.create()
    entry = deployment.state['manifest']['environment']; resource = azure.objects[entry['id'].lower()]
    resource['properties']['provisioningState'] = pending
    calls_before = len(azure.calls)
    with pytest.raises(deploy.DeploymentError, match='timed out'):
        deployment.wait_environment(entry['id'])
    calls = azure.calls[calls_before:]
    assert len(calls) == 61 and all(call[:3] == ('rest', '--method', 'get') for call in calls)
    resource['properties']['provisioningState'] = 'Succeeded'
    resource['properties']['vnetConfiguration'] = None
    deployment.wait_environment(entry['id'])
    assert deployment.state['environment_observation']['provisioning_state'] == 'Succeeded'


def test_function_success_invocations_remain_observable_without_source_override(project, cfg):
    state = project / 'state.json'; azure = FakeAzure(cfg, state)
    deploy.Deployment(cfg, state, azure).create()
    calls = [call for call in azure.calls if call[:4] == ('functionapp','config','appsettings','set')]
    assert len(calls) == 1
    assert 'AzureFunctionsJobHost__logging__logLevel__Host.Results=Information' in calls[0]


def test_cleanup_reconciles_dependency_absence_after_owned_delete(project, cfg):
    cfg['resource_group_mode'] = 'existing_empty'
    state = project / 'state.json'; azure = FakeAzure(cfg, state, existing=True)
    deployment = deploy.Deployment(cfg, state, azure); deployment.create()
    plan = deployment.state['manifest']['function-plan']['id']
    app = deployment.state['manifest']['function-app']['id']
    def cascade(args):
        if args[:3] == ('rest','--method','delete') and app+'?' in args[args.index('--url')+1]:
            azure.objects.pop(plan.lower())
    azure.before_mutation = cascade
    result = deployment.destroy()
    assert result['owned_resources_removed'] and result['status'] == 'RESOURCES_REMOVED_GROUP_PRESERVED'
    assert azure.existing and not azure.objects
    assert deployment.state['manifest']['function-plan']['status'] == 'DELETED'
    assert 'absence_verified_at' in deployment.state['manifest']['function-plan']
    assert not any(call[:3] == ('rest','--method','delete') and plan+'?' in call[call.index('--url')+1] for call in azure.calls)
