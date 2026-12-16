#!/usr/bin/env python3
"""Project-scoped Azure CLI deployment. The default plan never invokes Azure.

Only an explicit --apply plus a complete, user-authorized target may mutate.
No shell, Azure keys, credentials, or raw CLI responses enter the recovery file.
"""
from __future__ import annotations

import argparse
import base64
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen
import uuid
import zipfile

ROOT = Path(__file__).resolve().parents[1]
TABLE = "campusbooking"
QUEUE = "booking-events"
POISON = QUEUE + "-poison"
QUARANTINE = POISON + "-poison"  # Terminal malformed-poison holding queue; no trigger consumes it.
SMART_DETECTION_GROUP = "Application Insights Smart Detection"
ACTION_GROUP_RECEIVERS = tuple(name + "Receivers" for name in ("armRole", "automationRunbook", "azureAppPush", "azureFunction",
                               "email", "eventHub", "itsm", "logicApp", "sms", "voice", "webhook"))
REQUIRED_PROVIDERS = ("Microsoft.App", "Microsoft.ContainerRegistry", "Microsoft.Storage", "Microsoft.Web",
                      "Microsoft.ManagedIdentity", "Microsoft.OperationalInsights", "Microsoft.Insights",
                      "Microsoft.Consumption", "Microsoft.Authorization")
STEPS = [
    "new owned resource group", "resource-group budget alert", "managed identities",
    "managed Table/Queue data and Function host storage", "scoped identity roles",
    "own ACR and web build", "monitoring", "Container Apps environment",
    "internal web bootstrap", "canonical production configuration", "HTTPS external ingress",
    "Python 3.12 Flex Function app", "staged Function package deployment", "creation-time ownership and exact resource manifest",
]


class DeploymentError(RuntimeError):
    pass


def checked_target(raw: dict, *, require_authorization=True) -> dict:
    required = set(json.loads((ROOT / "infra/target.example.json").read_text()))
    if not isinstance(raw, dict) or set(raw) != required:
        raise DeploymentError("Target fields must exactly match infra/target.example.json.")
    text_fields = required - {"permitted_regions", "monthly_budget_amount", "authorized_spend_limit", "authorization_confirmed"}
    if any(not isinstance(raw[key], str) or not raw[key].strip() for key in text_fields):
        raise DeploymentError("Complete every named target field before using a configured plan/deployment.")
    cfg = {key: value.strip() if isinstance(value, str) else value for key, value in raw.items()}
    try:
        subscription = uuid.UUID(cfg["subscription_id"])
    except (ValueError, TypeError, AttributeError):
        raise DeploymentError("subscription_id must be the explicitly authorized subscription UUID.") from None
    if subscription.int == 0 or str(subscription) != cfg["subscription_id"].lower():
        raise DeploymentError("A real, canonical subscription UUID is required.")
    if cfg["subscription_offer"] != "Azure for Students":
        raise DeploymentError("This course deployment requires an Azure for Students subscription.")
    if cfg["image_build"] not in {"local", "acr"}:
        raise DeploymentError("image_build must be local (Students default) or an explicit acr opt-in; no automatic fallback.")
    if (not isinstance(cfg["permitted_regions"], list) or not cfg["permitted_regions"]
            or any(not isinstance(value, str) or not re.fullmatch(r"[a-z0-9]+", value) for value in cfg["permitted_regions"])
            or cfg["region"] not in cfg["permitted_regions"]):
        raise DeploymentError("region must be explicitly listed in the host's policy-permitted regions.")
    if not re.fullmatch(r"rg-[a-z0-9][a-z0-9-]{4,60}", cfg["resource_group"]):
        raise DeploymentError("Use the exact authorized resource_group beginning rg-.")
    if cfg["resource_group_mode"] not in {"new", "existing_empty"}:
        raise DeploymentError("resource_group_mode must be new or explicitly authorized existing_empty.")
    if not re.fullmatch(r"[a-z][a-z0-9]{7,15}", cfg["resource_prefix"]):
        raise DeploymentError("resource_prefix must be 8–16 lowercase letters/digits, starting with a letter; choose a globally unique value.")
    if not re.fullmatch(r"[A-Za-z0-9_-]{3,40}", cfg["project_tag"]):
        raise DeploymentError("project_tag must be a project-specific identifier.")
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", cfg["alert_email"]):
        raise DeploymentError("Provide the host-approved budget notification email.")
    if not re.fullmatch(r"[A-Z]{3}", cfg["budget_currency"]):
        raise DeploymentError("budget_currency must identify the subscription billing currency.")
    if any(type(cfg[key]) not in {int, float} or not 0 < cfg[key] < float("inf")
           for key in ("monthly_budget_amount", "authorized_spend_limit")):
        raise DeploymentError("Positive monthly budget and explicit authorized spending boundary are required.")
    if cfg["monthly_budget_amount"] > cfg["authorized_spend_limit"]:
        raise DeploymentError("The alert budget cannot exceed the authorized spending boundary.")
    if type(cfg["authorization_confirmed"]) is not bool:
        raise DeploymentError("authorization_confirmed must be a boolean.")
    if require_authorization and cfg["authorization_confirmed"] is not True:
        raise DeploymentError("The subscription host must explicitly authorize this target and spending boundary first.")
    return cfg


def fingerprint(cfg):
    return hashlib.sha256(json.dumps(cfg, sort_keys=True).encode()).hexdigest()


def source_identity():
    digest = hashlib.sha256()
    inputs = [ROOT / "pyproject.toml", ROOT / "requirements.lock"]
    inputs += [path for path in (ROOT / "src").rglob("*") if path.is_file()
               and "__pycache__" not in path.parts and not path.name.startswith(".")
               and path.name != "local.settings.json" and path.suffix not in {".pyc", ".pyo"}]
    for path in sorted((path for path in inputs if path.exists()), key=str):
        digest.update(str(path.relative_to(ROOT)).encode() + b"\0" + path.read_bytes() + b"\0")
    return digest.hexdigest()


def names(cfg):
    p = cfg["resource_prefix"]
    return dict(acr=p + "acr", data=p + "data", host=p + "host", web=p + "-web",
                environment=p + "-env", function=p + "-worker", web_identity=p + "-web-id",
                function_identity=p + "-worker-id", workspace=p + "-logs", insights=p + "-insights", plan=p + "-plan",
                smart_detection_group=SMART_DETECTION_GROUP)


def group_id(cfg):
    return f"/subscriptions/{cfg['subscription_id']}/resourceGroups/{cfg['resource_group']}"


def resource_id(cfg, kind, name):
    return f"{group_id(cfg)}/providers/{kind}/{name}"


def write_json(path: Path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("w") as stream:
        os.chmod(temporary, 0o600)
        json.dump(value, stream, indent=2, sort_keys=True)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    temporary.replace(path)


@contextmanager
def locked_state(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.with_name(path.name + ".lock").open("w") as stream:
        try:
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise DeploymentError("Another operation holds this recovery-state lock.") from None
        yield


class Azure:
    """Capture all CLI output; callers choose non-secret query fields explicitly."""
    def __init__(self, cfg):
        self.cfg = cfg

    def __call__(self, *args, output="json", allow_missing=False):
        command = ["az", *map(str, args), "--subscription", self.cfg["subscription_id"],
                   "--only-show-errors", "--output", output]
        result = subprocess.run(command, cwd=ROOT, text=True, capture_output=True, check=False)
        if result.returncode:
            named_missing = re.search(r'(?:\(|"code"\s*:\s*")(?:ResourceNotFound|ResourceGroupNotFound|ParentResourceNotFound|NotFound)(?:\)|")', result.stderr)
            # Consumption, Storage children and RBAC use service-specific HTTP404 envelopes.
            service_missing = (re.match(r"\s*ERROR:\s*Not Found\(", result.stderr) and
                               re.search(r'"code"\s*:\s*"(?:404|QueueNotFound|ContainerNotFound|TableNotFound|RoleAssignmentNotFound|ContainerAppNotFound)"', result.stderr))
            # Log Analytics can return HTTP404 without a provider JSON body.
            bare_missing = re.fullmatch(r"\s*ERROR:\s*Not Found\s*", result.stderr)
            if allow_missing and (named_missing or service_missing or bare_missing):
                return None
            # CLI diagnostics can include app settings. Keep raw stdout/stderr private.
            raise DeploymentError(f"Azure CLI failed for {' '.join(command[1:3])} (exit {result.returncode}); recovery state retained. Inspect this step privately without --debug.")
        if output == "none" or not result.stdout.strip():
            return None
        return json.loads(result.stdout) if output == "json" else result.stdout.strip()


class Docker:
    """Bound local-engine calls; never print build output or registry credentials."""
    def __call__(self, *args, env=None):
        result = subprocess.run(["docker", *map(str, args)], cwd=ROOT, env=env,
                                text=True, capture_output=True, check=False)
        if result.returncode:
            raise DeploymentError(f"Local Docker command failed (exit {result.returncode}); recovery state retained and temporary registry configuration removed.")
        return result.stdout.strip()

    def preflight(self):
        # Resolve the existing local endpoint before isolating Docker client config.
        # Remote/TLS contexts are deliberately outside this local build contract.
        if os.getenv("DOCKER_CONTEXT"):
            endpoint = self("context", "inspect", os.environ["DOCKER_CONTEXT"],
                            "--format", "{{.Endpoints.docker.Host}}")
        elif os.getenv("DOCKER_HOST"):
            endpoint = os.environ["DOCKER_HOST"]
        else:
            endpoint = self("context", "inspect", "--format", "{{.Endpoints.docker.Host}}")
        if not isinstance(endpoint, str) or not re.fullmatch(r"unix:///[^\x00\r\n]+", endpoint):
            raise DeploymentError("Local publication requires an explicitly local Unix Docker endpoint; remote engines are not authorized by this mode.")
        env = dict(os.environ)
        for key in ("DOCKER_CONTEXT", "DOCKER_TLS_VERIFY", "DOCKER_CERT_PATH"):
            env.pop(key, None)
        env["DOCKER_HOST"] = endpoint
        if self("info", "--format", "{{.OSType}}", env=env) != "linux":
            raise DeploymentError("Local publication requires an available Linux Docker engine before Azure mutation.")
        return endpoint


def plan(cfg=None):
    result = {"mode": "OFFLINE PLAN; no Azure command or credential access", "steps": STEPS,
              "warning": "A budget is an alert, not a cap. Credit and active monitoring govern spending.",
              "required_external_gates": ["host-authorized Students target and policy region", "current regional price/credit check",
                  "Docker image check", "actual Azure deploy/ACR pull/Table/queue trigger", "teammate fresh-clone rehearsal", "verified teardown"],
              "image_publication": {"builder": cfg["image_build"] if cfg else "local", "platform": "linux/amd64",
                  "fallback": "none; ACR Tasks can be paused for Azure free-credit offers"}}
    if cfg:
        result["steps"] = ["read-only provider/lock readiness", "snapshot and preserve existing empty resource group"
                           if cfg["resource_group_mode"] == "existing_empty" else "new owned resource group", *STEPS[1:]]
        result.update(subscription_id=cfg["subscription_id"], region=cfg["region"],
                      resource_group=cfg["resource_group"], project_tag=cfg["project_tag"], resources=names(cfg),
                      resource_group_mode=cfg["resource_group_mode"], authorization_pending=not cfg["authorization_confirmed"],
                      budget={"monthly_alert": cfg["monthly_budget_amount"], "currency": cfg["budget_currency"],
                              "total_demo_allowance": cfg["authorized_spend_limit"], "scope": "demo deployment through teardown; alert is not a cap",
                              "notification_type": "Actual", "alert_threshold_percent": 80, "notification_count": 1,
                              "recipient": "configured private recipient", "currency_readback_required_before_billable_creation": True})
    return result


def provider_status(azure, namespaces=REQUIRED_PROVIDERS):
    result = {}
    for namespace in namespaces:
        value = azure("provider", "show", "--namespace", namespace,
                      "--query", "{state:registrationState,policy:registrationPolicy}")
        if not isinstance(value, dict) or not isinstance(value.get("state"), str):
            raise DeploymentError("Could not verify a required provider's registration state.")
        state = value["state"].strip().casefold()
        if str(value.get("policy", "")).casefold() == "registrationfree" or state == "registrationfree":
            result[namespace] = "RegistrationFree"
        else:
            result[namespace] = {"registered": "Registered", "registering": "Registering",
                                 "notregistered": "NotRegistered", "unregistered": "NotRegistered"}.get(state, "Unknown")
    return result


def register_providers(cfg, state_path, azure=None):
    """A separately selected subscription-wide operation; never called by deploy."""
    azure = azure or Azure(cfg)
    journal_path = state_path.with_name(state_path.name + ".providers.json")
    statuses = provider_status(azure)
    journal = json.loads(journal_path.read_text()) if journal_path.exists() else {
        "target_fingerprint": fingerprint(cfg), "subscription_id": cfg["subscription_id"], "completed": [], "current": None,
        "original_states": statuses, "intended_registrations": [name for name, status in statuses.items()
            if status not in {"Registered", "RegistrationFree"}]}
    if journal.get("target_fingerprint") != fingerprint(cfg):
        raise DeploymentError("Provider journal belongs to a different target; refusing registration.")
    intended = journal.get("intended_registrations")
    if not isinstance(intended, list) or not set(intended).issubset(REQUIRED_PROVIDERS):
        raise DeploymentError("Provider journal lacks a bounded approved registration set.")
    if any(status not in {"Registered", "RegistrationFree"} and name not in intended for name, status in statuses.items()):
        raise DeploymentError("Provider readiness changed outside the original registration intent; review explicitly instead of expanding it.")
    write_json(journal_path, journal)
    for namespace in intended:
        if statuses[namespace] in {"Registered", "RegistrationFree"}:
            continue
        journal["current"] = namespace
        write_json(journal_path, journal)
        azure("provider", "register", "--namespace", namespace, "--wait", output="none")
        if provider_status(azure, (namespace,))[namespace] not in {"Registered", "RegistrationFree"}:
            raise DeploymentError("Provider registration is not verified; retain provider journal and retry explicitly.")
        journal["completed"].append(namespace)
        journal["current"] = None
        write_json(journal_path, journal)
    return {"status": "REQUIRED_PROVIDERS_REGISTERED", "journal": str(journal_path),
            "cleanup": "Never unregister subscription providers during project cleanup."}


def package_functions(output: Path):
    """A self-contained zip: host files + shared package, never secrets/caches."""
    output.parent.mkdir(parents=True, exist_ok=True)
    entry_files = ("function_app.py", "booking_worker.py", "host.json", "requirements.txt")
    files = [(ROOT / "src/functions" / name, Path(name)) for name in entry_files
             if (ROOT / "src/functions" / name).is_file()]
    files += [(path, Path("booking_app") / path.relative_to(ROOT / "src/web/booking_app"))
              for path in (ROOT / "src/web/booking_app").rglob("*.py")]
    required = {"function_app.py", "booking_worker.py", "host.json", "requirements.txt", "booking_app/store.py"}
    if not required.issubset({str(target) for _, target in files}):
        raise DeploymentError("Function source/package inputs are incomplete.")
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        for source, target in sorted(files, key=lambda item: str(item[1])):
            metadata = zipfile.ZipInfo(str(target), date_time=(2020, 1, 1, 0, 0, 0))
            metadata.compress_type = zipfile.ZIP_DEFLATED
            metadata.external_attr = 0o644 << 16
            archive.writestr(metadata, source.read_bytes())
    return {"path": str(output), "sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
            "files": len(files), "remote_build": "Azure installs pinned Function requirements on Linux/Python3.12"}


class Deployment:
    def __init__(self, cfg, state_path: Path, azure=None, docker=None):
        self.cfg, self.path, self.az = cfg, state_path, azure or Azure(cfg)
        self.docker = docker or Docker()
        self.docker_endpoint = None
        self.n = names(cfg)
        self.state = json.loads(state_path.read_text()) if state_path.exists() else None
        if self.state:
            if (self.state.get("target_fingerprint") != fingerprint(cfg)
                    or self.state.get("resource_group_id") != group_id(cfg)):
                raise DeploymentError("Recovery state belongs to a different target/configuration. Refusing all operations.")
            try:
                uuid.UUID(self.state["deployment_id"])
            except (ValueError, TypeError, KeyError):
                raise DeploymentError("Recovery state has an invalid deployment identity.") from None

    def save(self):
        write_json(self.path, self.state)

    def tags(self):
        return [f"project={self.cfg['project_tag']}", f"booking-deployment={self.state['deployment_id']}"]

    def exists(self):
        exists = self.az("group", "exists", "--name", self.cfg["resource_group"], output="tsv")
        if exists not in {"true", "false"}:
            raise DeploymentError("Could not determine whether the exact resource group exists.")
        return exists == "true"

    def inventory(self):
        rows = self.az("resource", "list", "--resource-group", self.cfg["resource_group"],
                       "--query", "[].{id:id,tags:tags,type:type}")
        if not isinstance(rows, list) or any(not isinstance(row, dict) or not isinstance(row.get("id"), str)
                or not row["id"].lower().startswith(group_id(self.cfg).lower() + "/") for row in rows):
            raise DeploymentError("Inventory contains an invalid or out-of-scope resource; refusing mutation.")
        return rows

    def budget_inventory(self):
        response = self.az("rest", "--method", "get", "--url", "https://management.azure.com" +
                           group_id(self.cfg) + "/providers/Microsoft.Consumption/budgets?api-version=2024-08-01")
        if not isinstance(response, dict) or not isinstance(response.get("value"), list):
            raise DeploymentError("Could not verify resource-group budget inventory.")
        if response.get("nextLink"):
            raise DeploymentError("Budget inventory is paginated; inspect all pages before applying this bounded deployment.")
        return response["value"]

    def optional_resource(self, entry):
        return self.az("rest", "--method", "get", "--url", "https://management.azure.com" +
                       entry["id"] + "?api-version=" + entry["api"], allow_missing=True)

    def role_inventory(self):
        response = self.az("rest", "--method", "get", "--url", "https://management.azure.com" +
                           group_id(self.cfg) + "/providers/Microsoft.Authorization/roleAssignments?api-version=2022-04-01")
        if not isinstance(response, dict) or not isinstance(response.get("value"), list) or response.get("nextLink"):
            raise DeploymentError("Could not verify the complete exact-group role inventory; preserve the group.")
        return [{"id": item["id"], "scope": item.get("properties", {}).get("scope", "")} for item in response["value"]]

    def verify_ownership(self):
        metadata = self.az("group", "show", "--name", self.cfg["resource_group"],
                           "--query", "{id:id,tags:tags,location:location,managedBy:managedBy}")
        if not self.state or metadata.get("id", "").lower() != group_id(self.cfg).lower():
            raise DeploymentError("Resource-group identity does not match recovery state.")
        if self.cfg["resource_group_mode"] == "existing_empty":
            baseline = self.state["group_baseline"]
            if (metadata.get("location") != baseline["location"] or metadata.get("tags") != baseline["tags"]
                    or metadata.get("managedBy") != baseline.get("managedBy")):
                raise DeploymentError("Existing resource-group metadata changed; preserve it and review before further operations.")
        elif (metadata.get("tags") or {}).get("project") != self.cfg["project_tag"] or (
                metadata.get("tags") or {}).get("booking-deployment") != self.state["deployment_id"]:
            raise DeploymentError("Resource-group ownership tags do not match recovery state.")
        return metadata

    def creation_spec(self, key):
        n, cfg = self.n, self.cfg
        top = {
            "web_identity": ("Microsoft.ManagedIdentity/userAssignedIdentities", n["web_identity"], "2023-01-31"),
            "function_identity": ("Microsoft.ManagedIdentity/userAssignedIdentities", n["function_identity"], "2023-01-31"),
            "storage-data": ("Microsoft.Storage/storageAccounts", n["data"], "2023-05-01"),
            "storage-host": ("Microsoft.Storage/storageAccounts", n["host"], "2023-05-01"),
            "acr": ("Microsoft.ContainerRegistry/registries", n["acr"], "2023-07-01"),
            "workspace": ("Microsoft.OperationalInsights/workspaces", n["workspace"], "2023-09-01"),
            "smart-detection-group": ("Microsoft.Insights/actionGroups", n["smart_detection_group"], "2023-01-01"),
            "insights": ("Microsoft.Insights/components", n["insights"], "2020-02-02"),
            "environment": ("Microsoft.App/managedEnvironments", n["environment"], "2024-03-01"),
            "web-bootstrap": ("Microsoft.App/containerApps", n["web"], "2024-03-01"),
            "function-plan": ("Microsoft.Web/serverfarms", n["plan"], "2024-04-01"),
            "function-app": ("Microsoft.Web/sites", n["function"], "2024-04-01"),
        }
        if key in top:
            kind, name, api = top[key]
            return {"id": resource_id(cfg, kind, name), "api": api, "kind": "tagged"}
        data = resource_id(cfg, "Microsoft.Storage/storageAccounts", n["data"])
        host = resource_id(cfg, "Microsoft.Storage/storageAccounts", n["host"])
        if key == "table":
            return {"id": data + "/tableServices/default/tables/" + TABLE, "api": "2023-05-01", "kind": "child", "parent": "storage-data"}
        if key.startswith("queue-") and key[6:] in {QUEUE, POISON, QUARANTINE}:
            return {"id": data + "/queueServices/default/queues/" + key[6:], "api": "2023-05-01", "kind": "child", "parent": "storage-data"}
        if key == "deployment-container":
            return {"id": host + "/blobServices/default/containers/function-releases", "api": "2023-05-01", "kind": "child", "parent": "storage-host"}
        if key == "environment-logs":
            return {"id": resource_id(cfg, "Microsoft.App/managedEnvironments", n["environment"]) +
                    "/providers/Microsoft.Insights/diagnosticSettings/" + self.state["diagnostic_name"],
                    "api": "2021-05-01-preview", "kind": "child", "parent": "environment"}
        return None

    def declare(self, key, spec):
        existing = self.state["manifest"].get(key)
        if existing:
            for field, value in spec.items():
                if field in existing and existing[field] != value:
                    raise DeploymentError("Resource intent changed since its original checkpoint.")
            return existing
        if not spec["id"].lower().startswith(group_id(self.cfg).lower() + "/"):
            raise DeploymentError("Resource intent is outside the exact authorized group.")
        entry = {**spec, "status": "PLANNED"}
        self.state["manifest"][key] = entry
        self.state["creation_order"].append(key)
        self.save()
        return entry

    @staticmethod
    def budget_signature(properties):
        notifications = {}
        for name, value in properties.get("notifications", {}).items():
            # Consumption lowercases this owned label and serializes whole-number thresholds as floats.
            canonical_name = "Actual80" if name.casefold() == "actual80" else name
            if canonical_name in notifications:
                raise DeploymentError("Budget notification names collide after service normalization.")
            notification = {key: value.get(key) for key in
                ("enabled", "operator", "threshold", "thresholdType", "contactEmails")}
            threshold = notification["threshold"]
            if type(threshold) is float and threshold.is_integer():
                notification["threshold"] = int(threshold)
            notifications[canonical_name] = notification
        try:
            start = datetime.fromisoformat(properties.get("timePeriod", {}).get("startDate", "")).timestamp()
        except (ValueError, TypeError):
            start = None
        return {"amount": properties.get("amount"), "timeGrain": properties.get("timeGrain"),
                "startDate": start,
                "notifications_hash": hashlib.sha256(json.dumps(notifications, sort_keys=True).encode()).hexdigest()}

    def verify_entry(self, key, metadata=None):
        entry = self.state["manifest"][key]
        metadata = metadata if metadata is not None else self.optional_resource(entry)
        if not metadata or metadata.get("id", "").lower() != entry["id"].lower():
            raise DeploymentError("Owned resource is missing or its identity is inconsistent: " + key)
        if entry["kind"] == "tagged":
            tags = metadata.get("tags") or {}
            if tags.get("project") != self.cfg["project_tag"] or tags.get("booking-deployment") != self.state["deployment_id"]:
                raise DeploymentError("Resource ownership marker does not match this run: " + key)
            if key == "smart-detection-group":
                props = metadata.get("properties") or {}
                if not isinstance(props, dict):
                    raise DeploymentError("Owned Smart Detection action group has invalid properties.")
                receivers = set(ACTION_GROUP_RECEIVERS) | {name for name in props if name.endswith("Receivers")}
                if (props.get("enabled") is not False or props.get("groupShortName") != "SmartDetect"
                        or any(props.get(name) not in (None, []) for name in receivers)):
                    raise DeploymentError("Owned Smart Detection action group must remain disabled with no receivers.")
        elif entry["kind"] == "role":
            props = metadata.get("properties", {})
            if (props.get("principalId", "").lower() != entry["principal_id"].lower() or
                    props.get("roleDefinitionId", "").lower() != entry["role_definition_id"].lower()):
                raise DeploymentError("Role assignment differs from this run's exact intent.")
            self.verify_entry(entry["parent"])
        elif entry["kind"] == "budget":
            if self.budget_signature(metadata.get("properties", {})) != entry["signature"]:
                raise DeploymentError("Budget differs from this run's exact intent.")
        elif entry["kind"] == "child":
            self.verify_entry(entry["parent"])
        else:
            raise DeploymentError("Unrecognized manifest ownership kind.")
        return metadata

    def step(self, key, operation):
        entry = self.state["manifest"].get(key)
        spec = self.creation_spec(key)
        if entry is None and spec:
            entry = self.declare(key, spec)
        if entry is not None:
            present = self.optional_resource(entry)
            if present is not None:
                if entry["status"] not in {"CREATING", "CREATED"}:
                    raise DeploymentError("Refusing to adopt a pre-existing resource collision: " + key)
                self.verify_entry(key, present)
                entry["status"] = "CREATED"
                if key not in self.state["completed_steps"]:
                    self.state["completed_steps"].append(key)
                self.save()
                return
            if entry["status"] == "CREATED":
                raise DeploymentError("Previously created resource disappeared; do not recreate implicitly.")
        elif key in self.state["completed_steps"]:
            return
        owners = {"acr-arm-tokens": "acr", "web-image": "acr", "web-production-internal": "web-bootstrap",
                  "web-production-external": "web-bootstrap", "function-settings": "function-app",
                  "remove-host-secret": "function-app", "function-code": "function-app"}
        if key in owners:
            self.verify_entry(owners[key])
        self.state.update(status="DEPLOYING", current_step=key)
        if entry is not None:
            entry["status"] = "CREATING"
        self.save()  # Exact creation/update intent precedes its mutation.
        operation()
        if entry is not None:
            self.verify_entry(key)
            entry["status"] = "CREATED"
        self.state["completed_steps"].append(key)
        self.state["current_step"] = None
        self.save()

    def preflight(self):
        statuses = provider_status(self.az)
        exists = self.exists()
        self.check_locks(exists)
        count = None
        if exists:
            metadata = self.az("group", "show", "--name", self.cfg["resource_group"],
                               "--query", "{id:id,tags:tags,location:location,managedBy:managedBy}")
            if metadata.get("managedBy"):
                raise DeploymentError("Managed resource groups cannot be used by this independent project deployment.")
            inventory = self.inventory()
            count = len(inventory)
            if self.state:
                self.verify_ownership()
            elif self.cfg["resource_group_mode"] == "new":
                raise DeploymentError("The resource group already exists; new mode cannot adopt it.")
            elif inventory:
                raise DeploymentError("existing_empty requires an actually empty resource group before the first write.")
        elif self.cfg["resource_group_mode"] == "existing_empty":
            raise DeploymentError("The explicitly selected existing resource group does not exist.")
        return {"provider_states": statuses, "missing_providers": [name for name, status in statuses.items() if status not in {"Registered", "RegistrationFree"}],
                "group_exists": exists, "resource_count": count, "resource_group_mode": self.cfg["resource_group_mode"],
                "mutation": False}

    def check_locks(self, group_exists=True):
        locks = self.az("lock", "list", "--query", "[].{id:id,level:level}")
        if group_exists:
            locks += self.az("lock", "list", "--resource-group", self.cfg["resource_group"],
                             "--query", "[].{id:id,level:level}")
        subscription = "/subscriptions/" + self.cfg["subscription_id"]
        group = group_id(self.cfg).lower()
        for lock in locks:
            scope = re.split(r"/providers/microsoft.authorization/locks/", lock.get("id", "").lower())[0]
            if scope == subscription.lower() or scope == group or scope.startswith(group + "/"):
                raise DeploymentError("A target/inherited management lock prevents safe deployment/teardown; never remove it automatically.")

    def create(self):
        source_hash = source_identity()
        if self.state and self.state.get("source_sha256") != source_hash:
            raise DeploymentError("Application sources changed since this deployment began. Restore the recorded source to resume, or destroy using retained state and deploy a new run.")
        if self.state and self.state.get("schema_version") != 2:
            raise DeploymentError("Old state schema cannot be adopted automatically; retain it for manual recovery.")
        if self.cfg["image_build"] == "local" and (self.state is None or "web-image" not in self.state["completed_steps"]):
            self.docker_endpoint = self.docker.preflight()
        checked = self.preflight()
        if checked["missing_providers"]:
            raise DeploymentError("Required providers are not registered: " + ", ".join(checked["missing_providers"]) +
                                  ". Use the separate register-providers --apply stage only with explicit subscription-level authorization.")
        if self.state is None:
            run_id = str(uuid.uuid4())
            baseline = None
            budgets = []
            if checked["group_exists"]:
                baseline = self.az("group", "show", "--name", self.cfg["resource_group"],
                                   "--query", "{id:id,tags:tags,location:location,managedBy:managedBy}")
                if baseline.get("id", "").lower() != group_id(self.cfg).lower() or not baseline.get("location"):
                    raise DeploymentError("Could not snapshot the exact existing group's metadata.")
                if self.inventory():
                    raise DeploymentError("The selected existing group became nonempty before the first write.")
                budgets = self.budget_inventory()
            budget_name = "booking-" + run_id.replace("-", "")[:16]
            if any(item.get("id", "").rsplit("/", 1)[-1].lower() == budget_name.lower() for item in budgets):
                raise DeploymentError("The unique proposed budget name already exists; refusing adoption.")
            self.state = {"schema_version": 2, "deployment_id": run_id, "target_fingerprint": fingerprint(self.cfg),
                          "resource_group_id": group_id(self.cfg), "resource_group_mode": self.cfg["resource_group_mode"],
                          "group_baseline": baseline, "baseline_inventory": [], "baseline_budget_ids": [item["id"] for item in budgets],
                          "baseline_locks": [],
                          "budget_name": budget_name, "diagnostic_name": budget_name + "-logs",
                          "created_at": datetime.now(timezone.utc).isoformat(), "status": "PREPARED", "source_sha256": source_hash,
                          "image_build": self.cfg["image_build"], "completed_steps": [], "current_step": None,
                          "resources": self.n, "manifest": {}, "creation_order": []}
            self.save()  # Snapshot is durable before any project resource mutation.
        elif self.state.get("status") in {"DELETED", "RESOURCES_REMOVED_GROUP_PRESERVED"}:
            raise DeploymentError("This run was cleaned up; retain its evidence and use a new run.")
        if self.cfg["resource_group_mode"] == "new":
            if not checked["group_exists"] and "resource-group" in self.state["completed_steps"]:
                raise DeploymentError("The saved new group disappeared; do not recreate implicitly.")
            if checked["group_exists"] and "resource-group" not in self.state["completed_steps"]:
                self.state["completed_steps"].append("resource-group")
                self.save()  # Reconcile a matching own group after an interrupted create.
            self.step("resource-group", lambda: self.az("group", "create", "--name", self.cfg["resource_group"],
                      "--location", self.cfg["region"], "--tags", *self.tags(), output="none"))
        self.verify_ownership()
        self.provision()
        self.state.update(status="DEPLOYED_UNVERIFIED", current_step=None)
        self.save()
        return {"status": self.state["status"], "public_origin": self.state.get("public_origin"),
                "state": str(self.path), "next": "Run verify, then execute documented acceptance/cleanup gates."}

    def rest_put(self, resource, api, body, key):
        path = ROOT / ".cache/deployment" / self.state["deployment_id"] / (key + ".json")
        write_json(path, body)
        self.az("rest", "--method", "put", "--url", f"https://management.azure.com{resource}?api-version={api}",
                "--body", "@" + str(path), output="none")

    def role(self, key, principal, role, scope):
        assignment = str(uuid.uuid5(uuid.NAMESPACE_URL, f"{scope}/{self.state['deployment_id']}/{key}"))
        definition = self.az("role", "definition", "list", "--name", role, "--query", "[0].id", output="tsv")
        if not isinstance(definition, str) or "/providers/Microsoft.Authorization/roleDefinitions/" not in definition:
            raise DeploymentError("Could not resolve the exact required role definition.")
        parents = [(name, entry) for name, entry in self.state["manifest"].items()
                   if entry["kind"] == "tagged" and (scope.lower() == entry["id"].lower()
                   or scope.lower().startswith(entry["id"].lower() + "/"))]
        if not parents:
            raise DeploymentError("Role scope has no manifest-owned parent.")
        parent = max(parents, key=lambda item: len(item[1]["id"]))[0]
        self.declare(key, {"id": scope + "/providers/Microsoft.Authorization/roleAssignments/" + assignment,
                     "api": "2022-04-01", "kind": "role", "parent": parent,
                     "principal_id": principal, "role_definition_id": definition})
        self.step(key, lambda: self.az("role", "assignment", "create", "--name", assignment,
                  "--assignee-object-id", principal, "--assignee-principal-type", "ServicePrincipal",
                  "--role", definition, "--scope", scope, output="none"))

    def provision(self):
        cfg, n, rg = self.cfg, self.n, self.cfg["resource_group"]
        location = cfg["region"]
        common = ["--resource-group", rg]
        dated = datetime.fromisoformat(self.state["created_at"]).date().replace(day=1).isoformat() + "T00:00:00Z"
        budget = {"properties": {"category": "Cost", "amount": cfg["monthly_budget_amount"],
                  "timeGrain": "Monthly", "timePeriod": {"startDate": dated},
                  "notifications": {"Actual80": {"enabled": True, "operator": "GreaterThanOrEqualTo",
                      "threshold": 80, "thresholdType": "Actual", "contactEmails": [cfg["alert_email"]]}}}}
        budget_id = group_id(cfg) + "/providers/Microsoft.Consumption/budgets/" + self.state["budget_name"]
        self.declare("budget", {"id": budget_id, "api": "2024-08-01", "kind": "budget",
                     "signature": self.budget_signature(budget["properties"])})
        self.step("budget", lambda: self.rest_put(budget_id, "2024-08-01", budget, "budget"))
        self.state.update(current_step="budget-currency", budget_currency_verified=None)
        self.save()
        budget_readback = self.verify_entry("budget")
        spend = budget_readback.get("properties", {}).get("currentSpend")
        unit = spend.get("unit") if isinstance(spend, dict) else None
        if unit != cfg["budget_currency"]:
            raise DeploymentError("Own-budget currentSpend.unit is missing or differs from the approved billing currency; no billable resources may be created.")
        self.state.update(current_step=None, budget_currency_verified=unit)
        self.save()
        identities = {}
        for kind in ("web_identity", "function_identity"):
            self.step(kind, lambda kind=kind: self.az("identity", "create", *common, "--name", n[kind],
                      "--location", location, "--tags", *self.tags(), output="none"))
            identities[kind] = self.az("identity", "show", *common, "--name", n[kind],
                      "--query", "{id:id,principalId:principalId,clientId:clientId}")
        for kind in ("data", "host"):
            self.step("storage-" + kind, lambda kind=kind: self.az("storage", "account", "create", *common,
                      "--name", n[kind], "--location", location, "--sku", "Standard_LRS", "--kind", "StorageV2",
                      "--https-only", "true", "--min-tls-version", "TLS1_2", "--allow-blob-public-access", "false",
                      "--allow-shared-key-access", "false", "--tags", *self.tags(), output="none"))
        data_id = resource_id(cfg, "Microsoft.Storage/storageAccounts", n["data"])
        host_id = resource_id(cfg, "Microsoft.Storage/storageAccounts", n["host"])
        table_id = data_id + "/tableServices/default/tables/" + TABLE
        self.step("table", lambda: self.rest_put(table_id, "2023-05-01", {}, "table"))
        for queue in (QUEUE, POISON, QUARANTINE):
            self.step("queue-" + queue, lambda queue=queue: self.rest_put(
                data_id + "/queueServices/default/queues/" + queue, "2023-05-01", {}, queue))
        self.step("deployment-container", lambda: self.rest_put(host_id + "/blobServices/default/containers/function-releases",
                  "2023-05-01", {"properties": {"publicAccess": "None"}}, "deployment-container"))
        web, worker = identities["web_identity"], identities["function_identity"]
        self.role("web-table-role", web["principalId"], "Storage Table Data Contributor", table_id)
        self.role("worker-table-role", worker["principalId"], "Storage Table Data Contributor", table_id)
        # Three triggers share one identity and the same app queues; no account-wide queue grants.
        for queue in (QUEUE, POISON, QUARANTINE):
            scope = data_id + "/queueServices/default/queues/" + queue
            self.role("worker-queue-" + queue, worker["principalId"], "Storage Queue Data Contributor", scope)
        self.role("worker-host-blob", worker["principalId"], "Storage Blob Data Owner", host_id)
        self.step("acr", lambda: self.az("acr", "create", *common, "--name", n["acr"], "--location", location,
                  "--sku", "Basic", "--admin-enabled", "false", "--tags", *self.tags(), output="none"))
        acr_id = resource_id(cfg, "Microsoft.ContainerRegistry/registries", n["acr"])
        self.role("web-acr-role", web["principalId"], "AcrPull", acr_id)
        self.step("acr-arm-tokens", lambda: self.az("acr", "config", "authentication-as-arm", "update", "--registry", n["acr"],
                  "--status", "enabled", output="none"))
        registry_server = self.az("acr", "show", "--name", n["acr"], *common, "--query", "loginServer", output="tsv")
        if not isinstance(registry_server, str) or not re.fullmatch(re.escape(n["acr"]) + r"(?:-[a-z0-9]+)?\.azurecr\.io", registry_server):
            raise DeploymentError("The configured own ACR did not return its expected login server; publication stopped.")
        self.state["registry_server"] = registry_server
        tag = "run-" + self.state["deployment_id"].replace("-", "")[:16]
        image = registry_server + "/campus-booking:" + tag
        self.step("web-image", lambda: self.publish_image(image, tag))
        self.state["image"] = image
        self.save()
        self.step("workspace", lambda: self.az("monitor", "log-analytics", "workspace", "create", *common,
                  "--workspace-name", n["workspace"], "--location", location, "--retention-time", "30",
                  "--tags", *self.tags(), output="none"))
        workspace_id = resource_id(cfg, "Microsoft.OperationalInsights/workspaces", n["workspace"])
        # Own the documented default before Insights can create it without our tags.
        # https://learn.microsoft.com/en-us/azure/azure-monitor/alerts/proactive-failure-diagnostics
        # Schema: https://learn.microsoft.com/en-us/azure/templates/microsoft.insights/2023-01-01/actiongroups
        action_group_id = resource_id(cfg, "Microsoft.Insights/actionGroups", n["smart_detection_group"])
        self.step("smart-detection-group", lambda: self.rest_put(action_group_id, "2023-01-01", {
                  "location": "global", "tags": dict(value.split("=", 1) for value in self.tags()),
                  "properties": {"groupShortName": "SmartDetect", "enabled": False,
                      **{name: [] for name in ACTION_GROUP_RECEIVERS}}}, "smart-detection-group"))
        insights_id = resource_id(cfg, "Microsoft.Insights/components", n["insights"])
        self.step("insights", lambda: self.rest_put(insights_id, "2020-02-02", {"location": location,
                  "kind": "web", "tags": dict(value.split("=", 1) for value in self.tags()),
                  "properties": {"Application_Type": "web", "WorkspaceResourceId": workspace_id}}, "insights"))
        self.verify_entry("smart-detection-group")  # Detect backend notification changes before creating more resources.
        environment_id = resource_id(cfg, "Microsoft.App/managedEnvironments", n["environment"])
        self.step("environment", lambda: self.create_environment(environment_id))
        # Reconciled interrupted creates must pass readiness too, before children.
        self.wait_environment(environment_id)
        self.step("environment-logs", lambda: self.az("monitor", "diagnostic-settings", "create", "--name", self.state["diagnostic_name"],
                  "--resource", environment_id, "--workspace", workspace_id,
                  "--logs", json.dumps([{"categoryGroup": "allLogs", "enabled": True}]), output="none"))
        self.step("web-bootstrap", lambda: self.apply_web(web, image, environment_id, origin=None, external=False))
        domain = self.az("containerapp", "env", "show", *common, "--name", n["environment"],
                         "--query", "properties.defaultDomain", output="tsv")
        if not isinstance(domain, str) or not re.fullmatch(r"[a-z0-9.-]+\.azurecontainerapps\.io", domain):
            raise DeploymentError("Azure did not return an expected environment domain; leave ingress internal.")
        # Internal ingress inserts '.internal.' into its FQDN. Configure the future
        # external FQDN before publishing, rather than retaining that internal name.
        fqdn = n["web"] + "." + domain
        origin = "https://" + fqdn
        self.state["public_origin"] = origin
        self.save()
        self.step("web-production-internal", lambda: self.apply_web(web, image, environment_id, origin, external=False))
        self.step("web-production-external", lambda: self.apply_web(web, image, environment_id, origin, external=True))
        plan_id = resource_id(cfg, "Microsoft.Web/serverfarms", n["plan"])
        self.step("function-plan", lambda: self.rest_put(plan_id, "2024-04-01", {
                  "location": location, "kind": "functionapp", "tags": dict(value.split("=", 1) for value in self.tags()),
                  "sku": {"name": "FC1", "tier": "FlexConsumption"}, "properties": {"reserved": True}}, "function-plan"))
        self.step("function-app", lambda: self.rest_put(resource_id(cfg, "Microsoft.Web/sites", n["function"]),
                  "2024-04-01", {"location": location, "kind": "functionapp,linux",
                      "tags": dict(value.split("=", 1) for value in self.tags()),
                      "identity": {"type": "UserAssigned", "userAssignedIdentities": {worker["id"]: {}}},
                      "properties": {"serverFarmId": plan_id, "httpsOnly": True,
                          "functionAppConfig": {"runtime": {"name": "python", "version": "3.12"},
                              "scaleAndConcurrency": {"instanceMemoryMB": 512, "maximumInstanceCount": 1},
                              "deployment": {"storage": {"type": "blobContainer",
                                  "value": f"https://{n['host']}.blob.core.windows.net/function-releases",
                                  "authentication": {"type": "UserAssignedIdentity", "userAssignedIdentityResourceId": worker["id"]}}}},
                          "siteConfig": {"appSettings": [
                              {"name": "AzureWebJobsStorage__accountName", "value": n["host"]},
                              {"name": "AzureWebJobsStorage__credential", "value": "managedidentity"},
                              {"name": "AzureWebJobsStorage__clientId", "value": worker["clientId"]}]}}}, "function-app"))
        app_connection = self.az("resource", "show", "--ids", insights_id, "--api-version", "2020-02-02",
                                 "--query", "properties.ConnectionString", output="tsv")
        settings = {**self.app_settings(worker, origin),
                    "AzureFunctionsJobHost__logging__logLevel__Host.Results": "Information",
                    "AzureWebJobsStorage__accountName": n["host"], "AzureWebJobsStorage__credential": "managedidentity",
                    "AzureWebJobsStorage__clientId": worker["clientId"],
                    "BookingQueue__queueServiceUri": f"https://{n['data']}.queue.core.windows.net",
                    "BookingQueue__credential": "managedidentity", "BookingQueue__clientId": worker["clientId"],
                    "AZURE_QUEUE_ENDPOINT": f"https://{n['data']}.queue.core.windows.net",
                    "BOOKING_QUEUE_NAME": QUEUE, "BOOKING_POISON_QUEUE_NAME": POISON,
                    "APPLICATIONINSIGHTS_CONNECTION_STRING": app_connection}
        self.step("function-settings", lambda: self.az("functionapp", "config", "appsettings", "set", *common,
                  "--name", n["function"], "--settings", *[f"{key}={value}" for key, value in settings.items()], output="none"))
        self.step("remove-host-secret", lambda: self.az("functionapp", "config", "appsettings", "delete", *common,
                  "--name", n["function"], "--setting-names", "AzureWebJobsStorage", output="none"))
        package = ROOT / ".cache/deployment" / self.state["deployment_id"] / "functions.zip"
        packaged = package_functions(package)
        self.state["function_package_sha256"] = packaged["sha256"]
        self.save()
        self.step("function-code", lambda: self.az("functionapp", "deployment", "source", "config-zip", *common,
                  "--name", n["function"], "--src", str(package), "--build-remote", "true", output="none"))
        self.verify_entry("smart-detection-group")
        # Ownership tags were supplied at each resource creation; never sweep/tag group inventory.

    def create_environment(self, environment_id):
        # Explicit current mode avoids older CLI requests becoming Express by default.
        self.rest_put(environment_id, "2026-07-01", {
            "location": self.cfg["region"], "tags": dict(value.split("=", 1) for value in self.tags()),
            "properties": {"environmentMode": "WorkloadProfiles",
                           "workloadProfiles": [{"name": "Consumption", "workloadProfileType": "Consumption"}],
                           "appLogsConfiguration": {"destination": "azure-monitor"}}}, "environment")
        self.wait_environment(environment_id)

    def wait_environment(self, environment_id):
        for attempt in range(61):
            metadata = self.az("rest", "--method", "get", "--url", "https://management.azure.com" +
                               environment_id + "?api-version=2026-07-01")
            self.verify_entry("environment", metadata)
            props = metadata.get("properties", {})
            status = props.get("provisioningState")
            if status == "Succeeded":
                profiles = props.get("workloadProfiles", [])
                if (props.get("environmentMode") != "WorkloadProfiles"
                        or not isinstance(profiles, list) or len(profiles) != 1 or profiles[0].get("name") != "Consumption"
                        or profiles[0].get("workloadProfileType") != "Consumption"
                        or props.get("appLogsConfiguration", {}).get("destination") != "azure-monitor"
                        or (props.get("vnetConfiguration") or {}).get("infrastructureSubnetId")):
                    raise DeploymentError("Owned environment differs from the approved Consumption/logging/network configuration.")
                self.state["environment_observation"] = {"provisioning_state": status,
                    "environment_mode": props["environmentMode"], "workload_profiles": profiles,
                    "logs_destination": "azure-monitor", "infrastructure_subnet_id": None,
                    "infrastructure_resource_group": props.get("infrastructureResourceGroup")}
                self.save()
                return
            if status not in {"Creating", "Updating", "InProgress", "Waiting", "Pending",
                              "InitializationInProgress", "InfrastructureSetupInProgress", "InfrastructureSetupComplete"}:
                raise DeploymentError("Owned environment provisioning failed or returned an unknown state; retain recovery state.")
            if attempt < 60:
                time.sleep(10)
        raise DeploymentError("Owned environment readiness timed out; retain state and inspect before resuming.")

    def app_settings(self, identity, origin):
        return {"APP_ENV": "production" if origin else "development", "STORAGE_BACKEND": "azure",
                "AZURE_TABLE_ENDPOINT": f"https://{self.n['data']}.table.core.windows.net", "AZURE_TABLE_NAME": TABLE,
                "AZURE_CLIENT_ID": identity["clientId"], "PASSWORD_WORKERS": "2", "MAX_REQUEST_BYTES": "16384",
                **({"PUBLIC_ORIGIN": origin} if origin else {})}

    def publish_image(self, image, tag):
        if self.cfg["image_build"] == "acr":
            self.az("acr", "build", "--registry", self.n["acr"], "--image", "campus-booking:" + tag,
                    "--platform", "linux/amd64", "--file", "src/web/Dockerfile", ".", output="none")
            return
        if self.docker_endpoint is None:
            raise DeploymentError("Local Docker preflight is required before image publication.")
        stage = ROOT / ".cache/deployment" / self.state["deployment_id"]
        stage.mkdir(parents=True, exist_ok=True)
        server = self.state["registry_server"]
        with tempfile.TemporaryDirectory(prefix="docker-auth-", dir=stage) as temporary:
            # Do not run docker login: on Desktop it can alter the user's native
            # keychain. This config has explicit in-file auth and no helper/store.
            config_path = Path(temporary) / "config.json"
            # An empty own-registry entry prevents Docker's automatic native
            # credential-store selection even before a token exists at build.
            docker_config = {"auths": {server: {}}, "credsStore": "", "credHelpers": {}}
            plugins = Path(os.getenv("DOCKER_CONFIG", str(Path.home() / ".docker"))) / "cli-plugins"
            if plugins.is_dir():
                docker_config["cliPluginsExtraDirs"] = [str(plugins)]
            write_json(config_path, docker_config)
            env = dict(os.environ)
            for key in ("DOCKER_CONTEXT", "DOCKER_AUTH_CONFIG", "DOCKER_TLS_VERIFY", "DOCKER_CERT_PATH",
                        "BUILDX_BUILDER", "BUILDX_CONFIG", "BUILDKIT_HOST"):
                env.pop(key, None)
            env.update(DOCKER_CONFIG=temporary, DOCKER_HOST=self.docker_endpoint, DOCKER_BUILDKIT="1")
            self.docker("build", "--platform", "linux/amd64", "--file", "src/web/Dockerfile", "--tag", image, ".", env=env)
            if self.docker("image", "inspect", image, "--format", "{{.Os}}/{{.Architecture}}", env=env) != "linux/amd64":
                raise DeploymentError("Built image is not Linux/amd64; no registry authentication or push was attempted.")
            credential = self.az("acr", "login", "--name", self.n["acr"], "--expose-token")
            if (not isinstance(credential, dict) or credential.get("loginServer") != server
                    or not isinstance(credential.get("accessToken"), str) or not credential["accessToken"]):
                raise DeploymentError("Own-ACR authentication returned an invalid credential response; publication stopped.")
            encoded = base64.b64encode(("00000000-0000-0000-0000-000000000000:" + credential["accessToken"]).encode()).decode()
            docker_config["auths"] = {server: {"auth": encoded}}
            write_json(config_path, docker_config)
            self.docker("push", image, env=env)

    def apply_web(self, identity, image, environment_id, origin, external):
        fqdn = origin.removeprefix("https://") if origin else None
        probes = []
        for kind, path in (("Liveness", "/health/live"), ("Readiness", "/health/ready")):
            http = {"path": path, "port": 8000, "scheme": "HTTP"}
            if fqdn:
                http["httpHeaders"] = [{"name": "Host", "value": fqdn}]
            probes.append({"type": kind, "httpGet": http, "initialDelaySeconds": 10,
                           "periodSeconds": 10, "failureThreshold": 6})
        spec = {"name": self.n["web"], "location": self.cfg["region"],
                "tags": dict(value.split("=", 1) for value in self.tags()),
                "identity": {"type": "UserAssigned", "userAssignedIdentities": {identity["id"]: {}}},
                "properties": {"managedEnvironmentId": environment_id,
                    "configuration": {"activeRevisionsMode": "Single", "ingress": {"external": external,
                        "targetPort": 8000, "transport": "auto", "allowInsecure": False},
                        "registries": [{"server": self.state["registry_server"], "identity": identity["id"]}]},
                    "template": {"containers": [{"name": "web", "image": image,
                        "command": ["uvicorn"], "args": ["booking_app.main:create_app", "--factory", "--host", "0.0.0.0",
                            "--port", "8000", "--no-proxy-headers", "--workers", "1", "--limit-concurrency", "50"],
                        "env": [{"name": key, "value": value} for key, value in self.app_settings(identity, origin).items()],
                        "resources": {"cpu": 0.5, "memory": "1Gi"}, "probes": probes}],
                        "scale": {"minReplicas": 0, "maxReplicas": 2, "rules": [{"name": "http",
                            "http": {"metadata": {"concurrentRequests": "20"}}}]}}}}
        path = ROOT / ".cache/deployment" / self.state["deployment_id"] / "web.json"
        write_json(path, spec)
        self.az("containerapp", "create", "--name", self.n["web"], "--resource-group", self.cfg["resource_group"],
                "--yaml", str(path), output="none")

    def destroy(self):
        if self.state is None or self.state.get("schema_version") != 2:
            raise DeploymentError("Cleanup requires the original schema-2 recovery state; never reconstruct/adopt resources.")
        if not self.exists():
            self.state.update(status="DELETED", deletion_verified_at=datetime.now(timezone.utc).isoformat())
            self.save()
            return {"status": "DELETED", "resource_group_absent": True, "state_retained": str(self.path)}
        self.verify_ownership()
        self.check_locks()
        # Validate all deletion candidates before deleting any, so a changed owner
        # cannot be hidden by cascading parent deletion later in this procedure.
        pending = []
        order = self.state.get("creation_order", [])
        if len(order) != len(set(order)) or set(order) != set(self.state["manifest"]):
            raise DeploymentError("Recovery state lacks a trustworthy resource dependency order; refusing cleanup.")
        for key in order:
            entry = self.state["manifest"][key]
            present = self.optional_resource(entry)
            if present is None:
                entry.update(status="DELETED", absence_verified_at=datetime.now(timezone.utc).isoformat())
                self.save()
                continue
            if entry["status"] not in {"CREATING", "CREATED", "DELETING"}:
                raise DeploymentError("A never-created manifest intent now collides with an unknown resource; refusing cleanup.")
            self.verify_entry(key, present)
            pending.append(key)
        for key in reversed(pending):
            entry = self.state["manifest"][key]
            present = self.optional_resource(entry)
            if present is None:
                # Azure can remove an owned dependency as a side effect (e.g. a Flex plan).
                entry.update(status="DELETED", absence_verified_at=datetime.now(timezone.utc).isoformat())
                self.save()
                continue
            self.verify_entry(key, present)  # Check current ownership immediately before DELETE.
            self.state.update(status="DELETING", current_step="delete:" + key)
            entry["status"] = "DELETING"
            self.save()
            url = "https://management.azure.com" + entry["id"] + "?api-version=" + entry["api"]
            self.az("rest", "--method", "delete", "--url", url, output="none")
            for attempt in range(12):
                if self.optional_resource(entry) is None:
                    break
                if attempt == 11:
                    raise DeploymentError("Owned resource deletion has not been verified; retain state and retry cleanup.")
                time.sleep(5)
            entry["status"] = "DELETED"
            self.save()
        remaining = self.inventory()
        remaining_budgets = self.budget_inventory()
        remaining_roles = self.role_inventory()
        scoped_roles = [item for item in remaining_roles if item.get("scope", "").lower() == group_id(self.cfg).lower()
                        or item.get("scope", "").lower().startswith(group_id(self.cfg).lower() + "/")]
        if self.cfg["resource_group_mode"] == "new" and not remaining and not remaining_budgets and not scoped_roles:
            self.verify_ownership()
            self.state.update(status="DELETING", current_step="delete-empty-owned-resource-group")
            self.save()
            self.az("group", "delete", "--name", self.cfg["resource_group"], "--yes", output="none")
            if self.exists():
                raise DeploymentError("Group deletion has not been verified; retain recovery state and retry cleanup.")
            status = "DELETED"
        else:
            # Existing groups are never deleted, retagged, or restored. Unknown
            # later resources/budgets/roles remain untouched in either mode.
            self.verify_ownership()
            status = "RESOURCES_REMOVED_GROUP_PRESERVED"
        self.state.update(status=status, current_step=None, deletion_verified_at=datetime.now(timezone.utc).isoformat(),
                          preserved_resource_ids=[item["id"] for item in remaining],
                          preserved_budget_ids=[item["id"] for item in remaining_budgets],
                          preserved_role_ids=[item["id"] for item in scoped_roles])
        self.save()
        return {"status": status, "resource_group_absent": status == "DELETED", "state_retained": str(self.path),
                "preserved_resource_count": len(remaining), "owned_resources_removed": True}

    def verify(self):
        if self.state is None or not self.exists():
            raise DeploymentError("Verification requires a retained deployment and its existing owned group.")
        self.verify_ownership()
        web = self.az("containerapp", "show", "--name", self.n["web"], "--resource-group", self.cfg["resource_group"],
                      "--query", "{revision:properties.latestReadyRevisionName,ingress:properties.configuration.ingress,containers:properties.template.containers[].{image:image},registries:properties.configuration.registries,identity:identity}")
        if (web.get("ingress", {}).get("allowInsecure") is not False or web.get("ingress", {}).get("external") is not True
                or [item.get("image") for item in web.get("containers", [])] != [self.state.get("image")]
                or not web.get("revision")):
            raise DeploymentError("Container app lacks expected HTTPS ingress, own image, or ready revision.")
        functions = self.az("functionapp", "function", "list", "--name", self.n["function"],
                            "--resource-group", self.cfg["resource_group"], "--query", "[].name")
        expected = {"DispatchBookingOutbox", "ProcessBookingNotification", "RecordPoisonBookingNotification"}
        if not expected.issubset({name.rsplit("/", 1)[-1] for name in functions}):
            raise DeploymentError("All three Function triggers are not yet registered; this is not trigger execution proof.")
        health = {}
        for endpoint in ("/health/live", "/health/ready"):
            with urlopen(self.state["public_origin"] + endpoint, timeout=30) as response:
                health[endpoint] = {"status": response.status, "body": json.loads(response.read(4096))}
            if health[endpoint]["status"] != 200:
                raise DeploymentError("Hosted health/readiness check failed.")
        image_digest = self.az("acr", "repository", "show", "--name", self.n["acr"],
                              "--image", self.state["image"].split("/", 1)[1], "--query", "digest", output="tsv")
        report = {"observed_at": datetime.now(timezone.utc).isoformat(), "web": web, "functions_registered": functions,
                  "health": health, "own_acr_digest": image_digest,
                  "limits": "Does not prove mixed-mode bookings, actual timer/queue execution, spend, fresh-clone human rehearsal, or teardown."}
        self.state["last_infrastructure_verification"] = report
        self.save()
        return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", nargs="?", default="plan", choices=("plan", "preflight", "register-providers", "deploy", "destroy", "verify", "package"))
    parser.add_argument("--config", type=Path)
    parser.add_argument("--state", type=Path, default=ROOT / ".deployment_state.json")
    parser.add_argument("--apply", action="store_true", help="explicitly allow the selected deploy/destroy mutation")
    parser.add_argument("--output", type=Path, default=ROOT / ".cache/functions.zip")
    args = parser.parse_args(argv)
    try:
        if args.action == "package":
            result = package_functions(args.output)
        elif args.action == "plan" and args.config is None:
            result = plan()
        else:
            if args.config is None:
                raise DeploymentError("Provide --config with a complete host-authorized target; no Azure command was run.")
            write_action = args.action in {"deploy", "destroy", "register-providers"} and args.apply
            cfg = checked_target(json.loads(args.config.read_text()), require_authorization=write_action)
            if args.action == "plan" or (args.action in {"deploy", "destroy", "register-providers"} and not args.apply):
                result = {**plan(cfg), "requested_action": args.action, "apply": False}
            elif args.action == "register-providers":
                with locked_state(args.state):
                    result = register_providers(cfg, args.state)
            else:
                with locked_state(args.state):
                    deployment = Deployment(cfg, args.state)
                    result = {"preflight": deployment.preflight, "deploy": deployment.create, "destroy": deployment.destroy,
                              "verify": deployment.verify}[args.action]()
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0
    except (DeploymentError, OSError, ValueError) as error:
        print(f"Deployment stopped: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
