#!/usr/bin/env python3
"""Prepare or run one bounded, approved fictional Azure workload; no Azure CLI calls."""
from __future__ import annotations

import argparse
import asyncio
from collections import Counter
from datetime import date, datetime, timedelta, timezone
import json
import math
from pathlib import Path
import secrets
import time
import uuid

import httpx

from cloud_acceptance import CATALOG, GROUP, HEX_ID, LIBRARY, CheckFailed, validated_target

ROOT = Path(__file__).resolve().parents[1]
CLIENTS, ITERATIONS, SLOT, P95_TARGET_MS = 20, 3, "14:00", 1000


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def output_path(value, run_id):
    root = (ROOT / "docs/evidence/azure").resolve()
    result = Path(value).resolve()
    if not result.is_relative_to(root) or result.suffix != ".json":
        raise CheckFailed("output_must_be_json_inside_azure_evidence")
    if result.exists():
        result = result.with_name(result.stem + "-" + run_id[:12] + ".json")
    return result


def save(path, report):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    temporary.replace(path)


def latency(samples):
    values = sorted(item["elapsed_ms"] for item in samples)
    if not values:
        return {"count": 0}
    return {"count": len(values), "p50_ms": values[math.ceil(len(values) * .50) - 1],
            "p95_ms": values[math.ceil(len(values) * .95) - 1], "max_ms": values[-1]}


def object_json(response):
    try:
        data = response.json()
    except (ValueError, UnicodeError) as error:
        raise CheckFailed("response_json_invalid") from error
    if not isinstance(data, dict):
        raise CheckFailed("response_json_not_object")
    return data


class LoadRun:
    def __init__(self, report, origin):
        self.report, self.origin = report, origin
        self.stop = asyncio.Event()
        self.samples, self.tasks = [], []
        self.csrf, self.owner, self.day = "", "", None
        self.marker = "Fictional cloud load " + report["run_id"]
        self.created, self.observed = {}, {}
        self.first_day, self.last_day = None, None
        self.attempts = 0
        self.uncertain_write = False
        self.http = httpx.AsyncClient(base_url=origin, timeout=20, verify=True, follow_redirects=False,
                                      trust_env=False, limits=httpx.Limits(max_connections=20, max_keepalive_connections=20))

    async def call(self, method, route, expected, *, measured=False, room_id=None, **kwargs):
        started = time.perf_counter()
        try:
            response = await self.http.request(method, route, **kwargs)
        except httpx.HTTPError as error:
            if measured:
                self.samples.append({"method": method, "status": "NETWORK_ERROR", "room_id": room_id,
                                     "elapsed_ms": round((time.perf_counter() - started) * 1000, 3)})
                self.stop.set()
            if method == "POST" and route == "/api/bookings":
                self.uncertain_write = True
            raise CheckFailed("request_network_failure_" + method + "_" + type(error).__name__) from error
        if measured:
            self.samples.append({"method": method, "status": response.status_code, "room_id": room_id,
                                 "elapsed_ms": round((time.perf_counter() - started) * 1000, 3)})
        if response.status_code not in expected:
            if measured:
                self.stop.set()
            if method == "POST" and route == "/api/bookings":
                self.uncertain_write = True
            raise CheckFailed("unexpected_http_" + str(response.status_code) + "_" + method)
        return response

    async def own(self, *, all_rows=False, day=None):
        data = object_json(await self.call("GET", "/api/bookings", {200}, params={"date": day or self.day}))
        rows = data.get("bookings")
        if not isinstance(rows, list) or any(not isinstance(row, dict) or row.get("user_id") != self.owner for row in rows):
            raise CheckFailed("own_bookings_shape_or_owner_mismatch")
        if all_rows:
            return rows
        return [row for row in rows if row.get("purpose") == self.marker or row.get("booking_id") in self.observed]

    def observe(self, row):
        key = row.get("booking_id", "")
        if not isinstance(key, str) or not HEX_ID.fullmatch(key) or row.get("user_id") != self.owner:
            raise CheckFailed("booking_identity_or_owner_mismatch")
        if key not in self.observed and len(self.observed) >= CLIENTS * ITERATIONS:
            raise CheckFailed("observed_booking_count_exceeds_60_bound")
        self.observed.setdefault(key, set())  # Preserve the safe ID even if other response fields are corrupt.
        try:
            day = date.fromisoformat(row.get("date", ""))
            if day.isoformat() != row["date"] or not self.first_day <= day <= self.last_day:
                raise ValueError
        except (TypeError, ValueError, KeyError) as error:
            raise CheckFailed("booking_date_not_safe_for_cleanup") from error
        self.observed[key].add(day.isoformat())
        return key, day.isoformat()

    def remember(self, row):
        key, day = self.observe(row)
        room, status = row.get("room_id"), row.get("status")
        if room not in {LIBRARY, GROUP} or day != self.day or row.get("slot") != SLOT or row.get("purpose") != self.marker:
            raise CheckFailed("booking_fixture_or_marker_contract_mismatch")
        capacity, mode = CATALOG[room]
        party, allocated = row.get("party_size"), row.get("allocation")
        if (type(party) is not int or party != 1 or type(allocated) is not int
                or allocated != (party if mode == "shared_seats" else capacity)
                or row.get("booking_mode") != mode or status not in {"CONFIRMED", "CANCELLED"}):
            raise CheckFailed("booking_fields_contract_mismatch")
        # Only known, validated fields enter public evidence, including on a failed run.
        self.created[key] = {"booking_id": key, "room_id": room, "date": day, "slot": SLOT,
                             "party_size": party, "allocation": allocated, "booking_mode": mode, "status": status}

    async def prewrite(self):
        live = await self.call("GET", "/health/live", {200})
        if ("max-age=" not in live.headers.get("strict-transport-security", "")
                or live.headers.get("x-content-type-options") != "nosniff" or live.headers.get("cache-control") != "no-store"):
            raise CheckFailed("production_security_headers_missing")
        ready = object_json(await self.call("GET", "/health/ready", {200}))
        if ready.get("storage") != "azure" or ready.get("status") != "ready":
            raise CheckFailed("managed_azure_readiness_not_verified")
        metadata = object_json(await self.call("GET", "/api/rooms", {200}))
        rows = metadata.get("rooms", [])
        observed = {row.get("id"): (row.get("capacity"), row.get("booking_mode")) for row in rows if isinstance(row, dict)}
        if (metadata.get("sample_data") is not True or metadata.get("time_zone") != "Europe/Madrid"
                or observed != CATALOG or len(rows) != len(CATALOG)):
            raise CheckFailed("exact_fictional_catalog_not_verified")
        try:
            selected = date.fromisoformat(metadata["local_today"]) + timedelta(days=1)
            maximum = date.fromisoformat(metadata["max_booking_date"])
        except (ValueError, TypeError, KeyError) as error:
            raise CheckFailed("catalog_date_horizon_invalid") from error
        if selected > maximum or SLOT not in metadata.get("time_slots", []):
            raise CheckFailed("future_14h_slot_not_within_horizon")
        self.day = selected.isoformat()
        self.first_day, self.last_day = selected - timedelta(days=1), maximum
        self.report["future_date"] = self.day
        search = object_json(await self.call("GET", "/api/rooms/search", {200},
                              params={"date": self.day, "slot": SLOT, "party_size": 1, "sort": "availability"}))
        found = search.get("rooms", [])
        indexed = {row.get("id"): row for row in found if isinstance(row, dict)}
        if (search.get("sample_data") is not True or len(found) != len(CATALOG) or set(indexed) != set(CATALOG)
                or any((indexed[key].get("capacity"), indexed[key].get("booking_mode")) != spec for key, spec in CATALOG.items())):
            raise CheckFailed("search_catalog_mismatch_before_writes")
        if any(indexed[key].get("available") is not True or indexed[key].get("configuration_review_required")
               or (key == LIBRARY and indexed[key].get("remaining_seats") != 4)
               or (key == GROUP and indexed[key].get("remaining_seats") is not None) for key in (LIBRARY, GROUP)):
            raise CheckFailed("selected_14h_fixtures_not_empty_choose_coordinated_slot_without_deleting_others")
        self.report["prewrite_guards"] = "PASS"

    async def authenticate_and_warm(self):
        email, password = "load-" + self.report["run_id"] + "@example.test", secrets.token_urlsafe(24)
        await self.call("POST", "/api/auth/register", {201}, json={"email": email, "name": "Fictional cloud load", "password": password})
        response = await self.call("POST", "/api/auth/login", {200}, json={"email": email, "password": password})
        data = object_json(response)
        self.csrf, self.owner = data.get("csrf_token", ""), data.get("user", {}).get("user_id", "")
        if not isinstance(self.csrf, str) or len(self.csrf) < 20 or not isinstance(self.owner, str) or not self.owner:
            raise CheckFailed("authenticated_session_shape_invalid")
        cookie = response.headers.get("set-cookie", "").lower()
        if not all(value in cookie for value in ("__host-campus_session=", "secure", "httponly", "samesite=strict", "path=/")) or "domain=" in cookie:
            raise CheckFailed("production_cookie_contract_invalid")
        if await self.own(all_rows=True):
            raise CheckFailed("fresh_recorder_account_not_empty")
        # Auth/prewrite/cold-start/warmup and final inspection are outside measured samples.
        await self.call("GET", "/api/rooms/search", {200}, params={"date": self.day, "slot": SLOT, "party_size": 1})
        email = password = None

    async def logical_client(self, number):
        try:
            for iteration in range(ITERATIONS):
                if self.stop.is_set():
                    return
                room_id = (LIBRARY, GROUP)[(number + iteration) % 2]
                await self.call("GET", "/api/rooms/search", {200}, measured=True, room_id=room_id,
                                params={"date": self.day, "slot": SLOT, "party_size": 1, "sort": "availability"})
                if self.stop.is_set():
                    return
                self.attempts += 1  # No await before increment/check: event-loop-local bound.
                if self.attempts > CLIENTS * ITERATIONS:
                    raise CheckFailed("create_attempt_bound_exceeded")
                body = {"room_id": room_id, "date": self.day, "slot": SLOT, "party_size": 1, "purpose": self.marker}
                response = await self.call("POST", "/api/bookings", {201, 409}, measured=True, room_id=room_id, json=body,
                    headers={"X-CSRF-Token": self.csrf, "Idempotency-Key": self.report["run_id"] + f"-{number}-{iteration}"})
                if response.status_code == 201:
                    try:
                        row = object_json(response)
                        self.remember(row)
                        expected = 1 if room_id == LIBRARY else 4
                        if (row.get("room_id") != room_id or row.get("date") != self.day or row.get("slot") != SLOT
                                or row.get("allocation") != expected or row.get("party_size") != 1
                                or row.get("booking_mode") != CATALOG[room_id][1] or row.get("status") != "CONFIRMED"):
                            raise CheckFailed("created_booking_contract_mismatch")
                    except BaseException:
                        self.uncertain_write = True
                        raise
                    # Release successful own allocation even when a peer set stop.
                    cancelled = object_json(await self.call("DELETE", "/api/bookings/" + row["booking_id"], {200},
                        measured=True, room_id=room_id, params={"date": self.day}, headers={"X-CSRF-Token": self.csrf}))
                    if cancelled.get("status") != "CANCELLED" or cancelled.get("booking_id") != row["booking_id"]:
                        raise CheckFailed("measured_cancellation_contract_mismatch")
                    self.remember(cancelled)
        except BaseException:
            self.stop.set()
            raise

    async def invariant_snapshot(self):
        rows = await self.own()
        for row in rows:
            self.remember(row)
        public = object_json(await self.call("GET", "/api/availability", {200}, params={"date": self.day})).get("slots", [])
        snapshots = []
        for room_id in (LIBRARY, GROUP):
            active = [row for row in rows if row["room_id"] == room_id and row.get("status") == "CONFIRMED"]
            allocated = sum(row.get("allocation", -1000) for row in active)
            selected = [row for row in public if row.get("room_id") == room_id and row.get("slot") == SLOT]
            if len(selected) != 1:
                raise CheckFailed("post_work_availability_shape_invalid")
            item = selected[0]
            remaining, available = item.get("remaining_seats"), item.get("available")
            if (type(available) is not bool or (room_id == LIBRARY and (type(remaining) is not int or not 0 <= remaining <= 4))
                    or (room_id == GROUP and remaining is not None)):
                raise CheckFailed("post_work_availability_fields_invalid")
            safe = 0 <= allocated <= 4 and not item.get("configuration_review_required")
            if room_id == LIBRARY:
                safe = safe and remaining == 4 - allocated
            else:
                safe = safe and len(active) <= 1 and allocated in {0, 4} and available == (allocated == 0)
            snapshots.append({"room_id": room_id, "active_own_bookings": len(active), "active_allocation": allocated,
                              "remaining_seats": remaining, "available": available, "passed": bool(safe)})
        return {"passed": all(item["passed"] for item in snapshots), "rooms": snapshots}

    async def cleanup(self):
        result = self.report["cleanup"]
        result["attempted"] = True
        try:
            session = await self.call("GET", "/api/auth/session", {200, 401})
            if session.status_code == 401:
                result["session"] = "NO_ACTIVE_SESSION"
                if self.attempts:
                    raise CheckFailed("session_missing_before_booking_cleanup")
                return
            data = object_json(session)
            if self.owner and data.get("user", {}).get("user_id") != self.owner:
                raise CheckFailed("cleanup_session_owner_changed")
            self.owner, self.csrf = data["user"]["user_id"], data["csrf_token"]
            if not self.day:
                result["records"] = "NO_BOOKING_PHASE"
                return
            # A malformed successful response may drift from the requested fixture. Query only
            # bounded, validated dates, then use the list query's authoritative partition date.
            days = {self.day} | {day for dates in self.observed.values() for day in dates}
            for day in sorted(days):
                for row in await self.own(day=day):
                    key = row.get("booking_id", "")
                    if not isinstance(key, str) or not HEX_ID.fullmatch(key):
                        raise CheckFailed("cleanup_booking_identity_invalid")
                    if key not in self.observed and len(self.observed) >= CLIENTS * ITERATIONS:
                        raise CheckFailed("observed_booking_count_exceeds_60_bound")
                    self.observed.setdefault(key, set()).add(day)
                    try:
                        self.remember(row)
                    except CheckFailed as error:
                        result["errors"].append(str(error))
                    if row.get("status") != "CANCELLED":
                        cancelled = object_json(await self.call("DELETE", "/api/bookings/" + key, {200},
                            params={"date": day}, headers={"X-CSRF-Token": self.csrf}))
                        if cancelled.get("status") != "CANCELLED" or cancelled.get("booking_id") != key:
                            raise CheckFailed("cleanup_cancellation_not_confirmed")
                        try:
                            self.remember(cancelled)
                        except CheckFailed as error:
                            result["errors"].append(str(error))
                        result["cancelled_active_booking_ids"].append(key)
            remaining = set()
            for day in sorted(days):
                for row in await self.own(day=day):
                    key = row.get("booking_id", "")
                    if not isinstance(key, str) or not HEX_ID.fullmatch(key):
                        raise CheckFailed("cleanup_remaining_booking_identity_invalid")
                    if row.get("status") != "CANCELLED":
                        remaining.add(key)
            result["remaining_active_own_booking_ids"] = sorted(remaining)
            result["verified_empty"] = not remaining
            result["final_http_invariants"] = await self.invariant_snapshot()
            if remaining or not result["final_http_invariants"]["passed"]:
                raise CheckFailed("cleanup_remaining_allocations_or_invariant_failure")
        except Exception as error:
            result["errors"].append(str(error) if isinstance(error, CheckFailed) else "cleanup_failed_" + type(error).__name__)
        finally:
            if self.csrf:
                try:
                    logout = await self.call("POST", "/api/auth/logout", {204, 401}, headers={"X-CSRF-Token": self.csrf})
                    result["logout_status"] = logout.status_code
                except Exception as error:
                    result["errors"].append(str(error) if isinstance(error, CheckFailed) else "logout_failed_" + type(error).__name__)


async def execute(report, origin):
    run = LoadRun(report, origin)
    try:
        await run.prewrite()
        await run.authenticate_and_warm()
        started = time.perf_counter()
        run.tasks = [asyncio.create_task(run.logical_client(number)) for number in range(CLIENTS)]
        results = await asyncio.gather(*run.tasks, return_exceptions=True)
        report["measured_elapsed_s"] = round(time.perf_counter() - started, 3)
        failures = [str(item) if isinstance(item, CheckFailed) else type(item).__name__
                    for item in results if isinstance(item, BaseException)]
        report["work_errors"] = sorted(set(failures))
        report["post_work_http_invariants"] = await run.invariant_snapshot()
    except Exception as error:
        report["failure"] = str(error) if isinstance(error, CheckFailed) else "work_failed_" + type(error).__name__
    finally:
        run.stop.set()
        if run.tasks:
            await asyncio.gather(*run.tasks, return_exceptions=True)  # Settle every spawned task before cleanup.
        try:
            await run.cleanup()
        except Exception as error:
            report["cleanup"]["errors"].append("cleanup_unhandled_" + type(error).__name__)
        try:
            await run.http.aclose()
        except Exception as error:
            report["cleanup"]["errors"].append("http_close_failed_" + type(error).__name__)
        report["create_attempts"] = run.attempts
        report["booking_ids"] = sorted(run.observed)
        report["booking_records"] = list(run.created.values())
        report["uncertain_write_observed"] = run.uncertain_write
        report["samples"] = run.samples
        report["http_statuses"] = dict(Counter(str(item["status"]) for item in run.samples))
        report["latency"] = latency(run.samples)
        report["latency_by_method"] = {method: latency([item for item in run.samples if item["method"] == method]) for method in ("GET", "POST", "DELETE")}
        report["p95_target_passed"] = report["latency"].get("p95_ms", float("inf")) <= P95_TARGET_MS
        report["no_unexpected_5xx"] = not any(isinstance(item["status"], int) and item["status"] >= 500 for item in run.samples)
        report["both_modes_created"] = {item["room_id"] for item in run.created.values()} == {LIBRARY, GROUP}
        report["workload_completed"] = (run.attempts == CLIENTS * ITERATIONS and not report.get("failure") and not report.get("work_errors"))
        passed = (not report.get("failure") and not report.get("work_errors") and not run.uncertain_write
                  and run.attempts == CLIENTS * ITERATIONS and report["both_modes_created"]
                  and report["p95_target_passed"] and report["no_unexpected_5xx"]
                  and report.get("post_work_http_invariants", {}).get("passed")
                  and report["cleanup"].get("verified_empty") and not report["cleanup"]["errors"])
        report["status"] = "PASSED" if passed else "FAILED"
        report["completed_at"] = timestamp()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=ROOT / "infra/target.local.json")
    parser.add_argument("--state", type=Path, default=ROOT / ".deployment_state.json")
    parser.add_argument("--output", default=str(ROOT / "docs/evidence/azure/CLOUD_LOAD.json"))
    parser.add_argument("--run", action="store_true", help="execute the already-approved small cloud workload")
    args = parser.parse_args(argv)
    run_id = uuid.uuid4().hex
    try:
        destination = output_path(args.output, run_id)
    except CheckFailed:
        print("Refused output outside the project Azure evidence JSON tree.")
        return 2
    report = {"status": "FAILED", "run_id": run_id, "started_at": timestamp(), "slot": SLOT,
              "logical_clients": CLIENTS, "iterations_each": ITERATIONS, "maximum_create_attempts": CLIENTS * ITERATIONS,
              "predeclared_target": {"warm_operation_p95_ms_lte": P95_TARGET_MS, "unexpected_5xx": 0, "capacity_invariants": True,
                  "percentile_method": "nearest rank; auth/prewrite/warmup/inspection/cleanup excluded"},
              "identity_model": "one fresh fictional authenticated account shared by 20 logical clients; auth outside timing",
              "cleanup": {"attempted": False, "cancelled_active_booking_ids": [], "remaining_active_own_booking_ids": None, "verified_empty": False, "errors": []},
              "limitations": ["Short warm mixed workload, not sustained capacity, cold-start or authentication throughput.",
                  "HTTP-observed invariants require independent managed-identity storage cross-check using all observed booking IDs.",
                  "A transport-uncertain write fails the run even if the immediate cleanup snapshot is empty.",
                  "Fictional accounts/history persist until approved managed-data teardown; no real email or school booking."]}
    try:
        origin, reference = validated_target(args.config, args.state)
        report["deployment"] = reference
        if not args.run:
            print(json.dumps({"mode": "OFFLINE PLAN; no HTTP/Azure/browser calls", "deployment": reference,
                              "slot": SLOT, "clients": CLIENTS, "iterations": ITERATIONS,
                              "maximum_creates": CLIENTS * ITERATIONS, "target": report["predeclared_target"]}, indent=2))
            return 0
        save(destination, report)  # Retain the fictional run ID before the first HTTP operation.
        asyncio.run(execute(report, origin))
    except BaseException as error:
        report["failure"] = str(error) if isinstance(error, CheckFailed) else "run_failed_" + type(error).__name__
        report["completed_at"] = timestamp()
        if not args.run:
            print("Local approved-target validation failed; no HTTP or account operation was attempted.")
            return 2
    save(destination, report)
    print(json.dumps({"status": report["status"], "evidence": str(destination.relative_to(ROOT)),
                      "create_attempts": report.get("create_attempts", 0), "observed_bookings": len(report.get("booking_ids", [])),
                      "p95_ms": report.get("latency", {}).get("p95_ms"), "cleanup_errors": len(report["cleanup"]["errors"])}))
    return 0 if report["status"] == "PASSED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
