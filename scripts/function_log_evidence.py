"""Read narrowly scoped Function telemetry; default is offline preparation only."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import sys
import uuid

ROOT = Path(__file__).resolve().parents[1]
FUNCTIONS = ("DispatchBookingOutbox", "ProcessBookingNotification", "RecordPoisonBookingNotification")
COLUMNS = ("Kind", "Time", "FunctionName", "OperationId", "InvocationId", "Success", "Message")
DISPATCH = r"Outbox dispatch outcomes: \{'queued': ([0-9]+), 'retry': ([0-9]+), 'failed': ([0-9]+), 'skipped': ([0-9]+)\}"
PROCESSED = r"Notification event processed: event_id=([a-f0-9]{32}) status=(SIMULATED|SUPPRESSED) channel=simulation"
LIMIT = 1000


class EvidenceError(Exception):
    """Only fixed nonsecret labels may be used."""


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def timestamp(value):
    if not isinstance(value, str) or len(value) > 64:
        raise EvidenceError("invalid_telemetry_time")
    try:
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if result.tzinfo is None:
            raise ValueError()
        return result.astimezone(timezone.utc)
    except ValueError:
        raise EvidenceError("invalid_telemetry_time") from None


def utc_text(value):
    return value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def operation_id(value):
    if value in {None, ""}:
        return None
    if isinstance(value, str) and re.fullmatch(r"[a-fA-F0-9]{32}|[a-fA-F0-9]{8}(?:-[a-fA-F0-9]{4}){3}-[a-fA-F0-9]{12}", value):
        return value.lower()
    raise EvidenceError("invalid_telemetry_identifier")


def context(config, state_path, now=None):
    guard = load_module("function_logs_acceptance_guard", ROOT / "scripts/cloud_acceptance.py")
    guard.validated_target(config, state_path)  # Local validation, no network.
    deploy = load_module("function_logs_deployment_contract", ROOT / "infra/deploy.py")
    cfg, saved = json.loads(config.read_text()), json.loads(state_path.read_text())
    expected = {
        "workspace": deploy.resource_id(cfg, "Microsoft.OperationalInsights/workspaces", deploy.names(cfg)["workspace"]),
        "insights": deploy.resource_id(cfg, "Microsoft.Insights/components", deploy.names(cfg)["insights"]),
        "function-app": deploy.resource_id(cfg, "Microsoft.Web/sites", deploy.names(cfg)["function"]),
    }
    for key, resource in expected.items():
        entry = saved.get("manifest", {}).get(key, {})
        if entry.get("status") != "CREATED" or str(entry.get("id", "")).lower() != resource.lower():
            raise EvidenceError("exact_owned_telemetry_manifest_required")
    start, stop = timestamp(saved["created_at"]), now or datetime.now(timezone.utc)
    if not 0 <= (stop - start).total_seconds() <= 24 * 3600:
        raise EvidenceError("query_outside_approved_run_window")
    return {"cfg": cfg, "saved": saved, "resources": expected, "start": start, "stop": stop}


def cli(cfg, args, stage, run=subprocess.run):
    argv = ["az", *args, "--subscription", cfg["subscription_id"], "--only-show-errors", "--output", "json"]
    try:
        result = run(argv, cwd=ROOT, capture_output=True, text=True, check=False, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        raise EvidenceError(stage + "_unavailable") from None
    if result.returncode:
        # CLI stderr can contain identifiers/settings. Never print it or the argv.
        raise EvidenceError(stage + "_unavailable")
    try:
        return json.loads(result.stdout)
    except (TypeError, ValueError):
        raise EvidenceError(stage + "_invalid_response") from None


def verify_owner(metadata, resource, cfg, saved):
    if (not isinstance(metadata, dict) or str(metadata.get("id", "")).lower() != resource.lower()
            or (metadata.get("tags") or {}).get("project") != cfg["project_tag"]
            or (metadata.get("tags") or {}).get("booking-deployment") != saved["deployment_id"]):
        raise EvidenceError("live_telemetry_resource_ownership_mismatch")


def workspace_id(ctx, run=subprocess.run):
    cfg, saved, resources = ctx["cfg"], ctx["saved"], ctx["resources"]
    workspace = cli(cfg, ["rest", "--method", "get", "--url", "https://management.azure.com" + resources["workspace"] + "?api-version=2023-09-01",
        "--query", "{id:id,tags:tags,customerId:properties.customerId}"], "workspace_read", run)
    verify_owner(workspace, resources["workspace"], cfg, saved)
    insights = cli(cfg, ["rest", "--method", "get", "--url", "https://management.azure.com" + resources["insights"] + "?api-version=2020-02-02",
        "--query", "{id:id,tags:tags,workspaceId:properties.WorkspaceResourceId}"], "insights_read", run)
    verify_owner(insights, resources["insights"], cfg, saved)
    if str(insights.get("workspaceId", "")).lower() != resources["workspace"].lower():
        raise EvidenceError("insights_workspace_relationship_mismatch")
    try:
        return str(uuid.UUID(workspace["customerId"]))
    except (KeyError, TypeError, ValueError):
        raise EvidenceError("workspace_customer_id_invalid") from None


def build_query(resource, start, stop):
    # Values come from checked resource IDs/times; json.dumps is KQL string
    # literal encoding here, never shell escaping. CLI uses an argv array.
    own = json.dumps(resource)
    window = f"| where TimeGenerated between (datetime({utc_text(start)}) .. datetime({utc_text(stop)}))\n| where _ResourceId =~ {own}\n"
    names = ",".join(json.dumps(name) for name in FUNCTIONS)
    dispatch, processed = json.dumps("^" + DISPATCH + "$"), json.dumps("^" + PROCESSED + "$")
    return (
        "let invocations = AppRequests\n" + window + f"| where Name in ({names})\n"
        '| project Kind="request", Time=TimeGenerated, FunctionName=Name, OperationId, '
        'InvocationId=tostring(Properties["InvocationId"]), Success=tobool(Success), Message="";\n'
        "let workerTraces = AppTraces\n" + window + f"| where Message matches regex {dispatch} or Message matches regex {processed}\n"
        f'| extend FunctionName=iif(Message matches regex {dispatch}, "DispatchBookingOutbox", "ProcessBookingNotification")\n'
        '| project Kind="trace", Time=TimeGenerated, FunctionName, OperationId, '
        'InvocationId=tostring(Properties["InvocationId"]), Success=bool(null), Message;\n'
        f"union invocations, workerTraces\n| order by Time desc\n| take {LIMIT + 1}"
    )


def project_response(response, start, stop):
    if not isinstance(response, dict) or response.get("error"):
        raise EvidenceError("logs_query_error_or_partial_result")
    tables = response.get("tables")
    if not isinstance(tables, list) or len(tables) != 1:
        raise EvidenceError("logs_query_schema_invalid")
    table = tables[0]
    columns = table.get("columns", [])
    if [column.get("name") for column in columns] != list(COLUMNS) or not isinstance(table.get("rows"), list):
        raise EvidenceError("logs_query_schema_invalid")
    raw = table["rows"]
    if len(raw) > LIMIT + 1:
        raise EvidenceError("logs_query_bound_invalid")
    observations = []
    for values in raw[:LIMIT]:
        if not isinstance(values, list) or len(values) != len(COLUMNS):
            raise EvidenceError("logs_query_row_invalid")
        row = dict(zip(COLUMNS, values))
        observed = timestamp(row["Time"])
        if not start <= observed <= stop or row["FunctionName"] not in FUNCTIONS or row["Kind"] not in {"request", "trace"}:
            raise EvidenceError("logs_query_row_outside_scope")
        success = row["Success"]
        if success is not None and type(success) is not bool:
            raise EvidenceError("logs_success_shape_invalid")
        item = {"kind": row["Kind"], "time_utc": utc_text(observed), "function_name": row["FunctionName"],
            "operation_id": operation_id(row["OperationId"]), "invocation_id": operation_id(row["InvocationId"]), "success": success}
        if row["Kind"] == "request":
            if row["Message"] not in {None, ""}:
                raise EvidenceError("unexpected_request_message")
        else:
            message = row["Message"]
            if not isinstance(message, str):
                raise EvidenceError("worker_trace_shape_invalid")
            dispatched, processed = re.fullmatch(DISPATCH, message), re.fullmatch(PROCESSED, message)
            if dispatched and row["FunctionName"] == "DispatchBookingOutbox":
                item.update(message=message, dispatch=dict(zip(("queued", "retry", "failed", "skipped"), map(int, dispatched.groups()))))
            elif processed and row["FunctionName"] == "ProcessBookingNotification":
                item.update(message=message, event_id=processed[1], status=processed[2], channel="simulation")
            else:
                raise EvidenceError("worker_trace_outside_exact_source_messages")
        observations.append(item)
    successful = [row for row in observations
                  if row["kind"] == "request" and row["success"] is True and row["operation_id"]]
    correlations = []
    for row in observations:
        if row["kind"] != "trace" or not row["operation_id"]:
            continue
        matches = [request for request in successful
                   if request["function_name"] == row["function_name"] and request["operation_id"] == row["operation_id"]
                   and (not request["invocation_id"] or not row["invocation_id"] or request["invocation_id"] == row["invocation_id"])]
        if not matches:
            continue
        request = matches[0]
        pair = {key: row[key] for key in ("time_utc", "function_name", "operation_id", "invocation_id")}
        pair["successful_request_same_operation_id"] = True
        pair["request_invocation_id"] = request["invocation_id"]
        pair["invocation_ids_match"] = (True if request["invocation_id"] and row["invocation_id"] else None)
        for key in ("event_id", "status", "channel", "dispatch"):
            if key in row:
                pair[key] = row[key]
        correlations.append(pair)
    timer = any(row["function_name"] == "DispatchBookingOutbox" and row.get("dispatch", {}).get("queued", 0) > 0 for row in correlations)
    queue_seen = any(row["function_name"] == "ProcessBookingNotification" for row in correlations)
    return {"status": "OBSERVED_CORRELATED" if timer and queue_seen else "INCOMPLETE_OR_INGESTION_LAG",
        "truncated": len(raw) > LIMIT, "observations": observations, "operation_correlations": correlations,
        "timer_success_with_queued_event_count_observed": timer, "queue_success_with_exact_event_trace_observed": queue_seen,
        "limits": ["Timer dispatch counts do not identify which individual event was published.",
            "Join notification event IDs to the separately observed managed outbox/receipt rows before claiming the complete path.",
            "Missing telemetry can reflect indexing, sampling, ingestion delay, access or configuration; it is not a fabricated pass.",
            "Known source simulation logs and operation correlation are observations, not email delivery or overall project acceptance."]}


def collect(config, state_path, run=subprocess.run):
    ctx = context(config, state_path)
    customer = workspace_id(ctx, run)
    query = build_query(ctx["resources"]["insights"], ctx["start"], ctx["stop"])
    body = json.dumps({"query": query, "timespan": utc_text(ctx["start"]) + "/" + utc_text(ctx["stop"])})
    response = cli(ctx["cfg"], ["rest", "--method", "post", "--url", "https://api.loganalytics.azure.com/v1/workspaces/" + customer + "/query",
        "--resource", "https://api.loganalytics.io", "--headers", "Content-Type=application/json", "--body", body], "logs_query", run)
    report = project_response(response, ctx["start"], ctx["stop"])
    report.update(observed_at_utc=utc_text(datetime.now(timezone.utc)), query_start_utc=utc_text(ctx["start"]),
        query_end_utc=utc_text(ctx["stop"]), exact_owned_workspace_and_insights_verified=True,
        deployment_id=ctx["saved"]["deployment_id"], azure_changes=False)
    return report


def write_report(path, report):
    path = path.resolve()
    if not path.is_relative_to(ROOT / "docs/evidence") or path.suffix != ".json":
        raise EvidenceError("output_must_be_project_evidence_json")
    if path.exists():
        path = path.with_name(path.stem + "-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S") + "-" + uuid.uuid4().hex[:6] + ".json")
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
    temporary.replace(path)
    return path


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--query", action="store_true", help="Execute the approved run's scoped read-only Azure log queries.")
    parser.add_argument("--config", type=Path, default=ROOT / "infra/target.local.json")
    parser.add_argument("--state", type=Path, default=ROOT / ".deployment_state.json")
    parser.add_argument("--output", type=Path, default=ROOT / "docs/evidence/AZURE_FUNCTION_LOG_EVIDENCE.json")
    args = parser.parse_args(argv)
    if not args.query:
        print(json.dumps({"mode": "OFFLINE_PREPARATION", "network": False,
            "next": "Lead selects --query only for the already-approved saved deployment."}))
        return 0
    try:
        if not args.output.resolve().is_relative_to(ROOT / "docs/evidence") or args.output.suffix != ".json":
            raise EvidenceError("output_must_be_project_evidence_json")
        report = collect(args.config, args.state)
    except EvidenceError as error:
        report = {"status": "UNAVAILABLE", "reason": str(error), "azure_changes": False}
    except Exception:
        report = {"status": "UNAVAILABLE", "reason": "private_guard_or_unexpected_query_failure", "azure_changes": False}
    path = write_report(args.output, report)
    print(json.dumps({"status": report["status"], "evidence": str(path.relative_to(ROOT))}))
    return 0 if report["status"] == "OBSERVED_CORRELATED" else 2


if __name__ == "__main__":
    raise SystemExit(main())
