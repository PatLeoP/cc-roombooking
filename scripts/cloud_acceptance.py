"""Bounded acceptance against an explicitly approved, saved fictional Azure deployment.

No Azure CLI/account calls. HTTPS writes occur only after target/state/catalog guards.
Credentials remain in memory; output contains fictional booking IDs and aggregate checks.
"""
from __future__ import annotations

import argparse
from collections import Counter
from contextlib import ExitStack
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
import importlib.util
import json
import multiprocessing
from pathlib import Path
import queue
import re
import secrets
import time
from urllib.parse import urlsplit
import uuid

import httpx

ROOT = Path(__file__).resolve().parents[1]
CATALOG = {
    "demo-library-quiet": (12, "shared_seats"),
    "demo-library-study": (4, "shared_seats"),
    "demo-group-small": (4, "exclusive_room"),
    "demo-group-large": (8, "exclusive_room"),
}
LIBRARY = "demo-library-study"
GROUP = "demo-group-small"
SLOTS = ("10:00", "11:00", "12:00")
PUBLIC_ROOM_FIELDS = {"id", "name", "campus", "capacity", "booking_mode", "remaining_seats", "available", "suitable", "configuration_review_required"}
HEX_ID = re.compile(r"^[a-f0-9]{32}$")


class CheckFailed(RuntimeError):
    """Only fixed, nonsecret check labels are placed in this exception."""


def now():
    return datetime.now(timezone.utc).isoformat()


def json_object(response):
    try:
        value = response.json()
    except (ValueError, UnicodeError) as exc:
        raise CheckFailed("response_not_json") from exc
    if not isinstance(value, dict):
        raise CheckFailed("response_not_object")
    return value


def validated_target(config_path: Path, state_path: Path):
    """Read private inputs without printing them or invoking any Azure/Docker client."""
    spec = importlib.util.spec_from_file_location("acceptance_deployment_contract", ROOT / "infra/deploy.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    cfg = module.checked_target(json.loads(config_path.read_text()), require_authorization=True)
    saved = json.loads(state_path.read_text())
    if (not isinstance(saved, dict) or saved.get("schema_version") != 2
            or saved.get("target_fingerprint") != module.fingerprint(cfg)
            or saved.get("resource_group_id") != module.group_id(cfg)
            or saved.get("resource_group_mode") != cfg["resource_group_mode"]
            or saved.get("source_sha256") != module.source_identity()
            or saved.get("budget_currency_verified") != cfg["budget_currency"]):
        raise CheckFailed("approved_target_state_source_or_budget_mismatch")
    if saved.get("status") not in {"DEPLOYING", "DEPLOYED_UNVERIFIED"}:
        raise CheckFailed("deployment_not_active")
    required = {"budget", "storage-data", "table", "acr", "web-image", "web-production-external"}
    if not required.issubset(set(saved.get("completed_steps", []))):
        raise CheckFailed("saved_public_web_deployment_not_complete")
    web = saved.get("manifest", {}).get("web-bootstrap", {})
    expected_web_id = module.resource_id(cfg, "Microsoft.App/containerApps", module.names(cfg)["web"])
    if web.get("id", "").lower() != expected_web_id.lower() or web.get("status") != "CREATED":
        raise CheckFailed("saved_web_resource_not_owned_and_created")
    origin = saved.get("public_origin", "")
    parsed = urlsplit(origin)
    if (parsed.scheme != "https" or parsed.username or parsed.password or parsed.path or parsed.query
            or parsed.fragment or parsed.port is not None or not parsed.hostname
            or parsed.netloc != parsed.hostname
            or not parsed.hostname.startswith(module.names(cfg)["web"] + ".")
            or not re.fullmatch(r"[a-z0-9.-]+\.azurecontainerapps\.io", parsed.hostname)):
        raise CheckFailed("origin_not_exact_saved_own_https_container_app")
    try:
        uuid.UUID(saved["deployment_id"])
        created = datetime.fromisoformat(saved["created_at"])
        age = (datetime.now(timezone.utc) - created).total_seconds()
    except (KeyError, ValueError, TypeError) as exc:
        raise CheckFailed("saved_deployment_time_or_identity_invalid") from exc
    if not -300 <= age <= 24 * 3600:
        raise CheckFailed("saved_deployment_outside_approved_24h_window")
    # No subscription, recipient, account IDs, or private billing values enter this return object.
    reference = {"origin": origin, "region": cfg["region"], "deployment_id": saved["deployment_id"],
                 "source_sha256": saved["source_sha256"], "target_fingerprint_match": True,
                 "budget_currency_match": True, "saved_deployment_status": saved["status"],
                 "scope_limit": "State validation is not an independent Azure ownership/registry/trigger observation."}
    return origin, reference


def client(origin, cookie=None):
    return httpx.Client(base_url=origin, timeout=20, verify=True, follow_redirects=False,
                        trust_env=False, cookies={"__Host-campus_session": cookie} if cookie else None)


@dataclass
class Account:
    label: str
    http: httpx.Client
    csrf: str = ""
    owner: str = ""


class Runner:
    def __init__(self, origin, report):
        self.origin, self.report = origin, report
        self.metrics = []
        self.accounts = []
        self.day = None
        self.run_id = uuid.uuid4().hex
        self.privacy_markers = []
        self.anonymous_http = None
        self.anonymous_probe_uncertain = False
        self.anonymous_created_ids = []

    def check(self, label, condition, observation=None):
        item = {"check": label, "passed": bool(condition)}
        if observation is not None:
            item["observation"] = observation
        self.report["core"]["checks"].append(item)
        if not condition:
            raise CheckFailed(label)

    def call(self, http, name, method, path, expected, **kwargs):
        started = time.perf_counter()
        try:
            response = http.request(method, path, **kwargs)
        except httpx.HTTPError as exc:
            self.metrics.append({"name": name, "method": method, "status": "NETWORK_ERROR",
                                 "elapsed_ms": round((time.perf_counter() - started) * 1000, 3)})
            raise CheckFailed(name + ":network_error:" + type(exc).__name__) from exc
        self.metrics.append({"name": name, "method": method, "status": response.status_code,
                             "elapsed_ms": round((time.perf_counter() - started) * 1000, 3)})
        if name == "anonymous_create_rejected" and response.status_code in {200, 201}:
            try:
                booking_id = response.json().get("booking_id", "")
                if isinstance(booking_id, str) and HEX_ID.fullmatch(booking_id):
                    self.anonymous_created_ids.append(booking_id)
            except (ValueError, AttributeError):
                pass
        if response.status_code not in expected:
            raise CheckFailed(name + ":unexpected_http_" + str(response.status_code))
        return response

    def payload(self, room, slot="10:00", size=1, purpose=None):
        return {"room_id": room, "date": self.day, "slot": slot, "party_size": size,
                "purpose": purpose or "Fictional cloud acceptance " + self.run_id}

    def create(self, account, body, key, expected={201}, name="create"):
        return json_object(self.call(account.http, name, "POST", "/api/bookings", expected,
                           json=body, headers={"X-CSRF-Token": account.csrf, "Idempotency-Key": key}))

    def cancel(self, account, booking_id, name="cancel", expected={200}):
        return json_object(self.call(account.http, name, "DELETE", "/api/bookings/" + booking_id, expected,
                           params={"date": self.day}, headers={"X-CSRF-Token": account.csrf}))

    def own(self, account, name="own_bookings"):
        data = json_object(self.call(account.http, name, "GET", "/api/bookings", {200}, params={"date": self.day}))
        if not isinstance(data.get("bookings"), list):
            raise CheckFailed("own_bookings_shape")
        return data["bookings"]

    def availability(self, http):
        data = json_object(self.call(http, "availability", "GET", "/api/availability", {200}, params={"date": self.day}))
        if not isinstance(data.get("slots"), list):
            raise CheckFailed("availability_shape")
        return data["slots"]

    def search(self, http, slot="10:00", sort="availability", size=1, **filters):
        data = json_object(self.call(http, "search:" + sort, "GET", "/api/rooms/search", {200},
                 params={"date": self.day, "slot": slot, "party_size": size, "sort": sort, **filters}))
        self.check("public_search_fictional_marker", data.get("sample_data") is True)
        rooms = data.get("rooms")
        self.check("public_search_shape", isinstance(rooms, list) and all(isinstance(x, dict) for x in rooms))
        self.check("public_search_has_no_private_fields", all(set(x).issubset(PUBLIC_ROOM_FIELDS) for x in rooms))
        text = json.dumps(data)
        self.check("public_search_has_no_test_private_values", all(marker not in text for marker in self.privacy_markers))
        return rooms

    def prewrite(self, anonymous):
        live = self.call(anonymous, "health_live", "GET", "/health/live", {200})
        self.check("production_security_headers", "max-age=" in live.headers.get("strict-transport-security", "")
                   and live.headers.get("x-content-type-options") == "nosniff" and live.headers.get("cache-control") == "no-store")
        ready = json_object(self.call(anonymous, "health_ready", "GET", "/health/ready", {200}))
        self.check("ready_uses_managed_azure_storage", ready.get("storage") == "azure" and ready.get("status") == "ready")
        html = self.call(anonymous, "html", "GET", "/", {200})
        self.check("html_fictional_context", "fictional" in html.text.lower() and "text/html" in html.headers.get("content-type", ""))
        for name, content_type in [("app.js", "javascript"), ("styles.css", "text/css")]:
            asset = self.call(anonymous, "static:" + name, "GET", "/static/" + name, {200})
            self.check("static_asset:" + name, content_type in asset.headers.get("content-type", "") and len(asset.content) > 100)
        metadata = json_object(self.call(anonymous, "catalog", "GET", "/api/rooms", {200}))
        rooms = metadata.get("rooms", [])
        observed = {x.get("id"): (x.get("capacity"), x.get("booking_mode")) for x in rooms if isinstance(x, dict)}
        self.check("exact_fictional_catalog_before_writes", metadata.get("sample_data") is True and observed == CATALOG and len(rooms) == len(CATALOG))
        self.check("catalog_timezone", metadata.get("time_zone") == "Europe/Madrid")
        try:
            today, maximum = date.fromisoformat(metadata["local_today"]), date.fromisoformat(metadata["max_booking_date"])
        except (ValueError, KeyError, TypeError) as exc:
            raise CheckFailed("catalog_date_horizon_invalid") from exc
        selected = today + timedelta(days=1)
        self.check("future_date_within_horizon", selected <= maximum and set(SLOTS).issubset(metadata.get("time_slots", [])))
        self.day = selected.isoformat()
        slots = self.availability(anonymous)
        baseline = []
        for room in (LIBRARY, GROUP):
            for slot in SLOTS:
                found = [x for x in slots if x.get("room_id") == room and x.get("slot") == slot]
                self.check("selected_slot_unambiguous", len(found) == 1)
                item = found[0]
                self.check("selected_slot_empty_before_writes", item.get("available") is True and not item.get("configuration_review_required")
                           and (room != LIBRARY or item.get("remaining_seats") == 4))
                baseline.append({"room_id": room, "slot": slot, "available": True, "remaining_seats": item.get("remaining_seats")})
        self.report["core"]["future_date"] = self.day
        self.report["core"]["baseline"] = baseline
        self.call(anonymous, "anonymous_list_rejected", "GET", "/api/bookings", {401}, params={"date": self.day})
        self.anonymous_http = anonymous
        self.anonymous_probe_uncertain = True
        self.call(anonymous, "anonymous_create_rejected", "POST", "/api/bookings", {401}, json=self.payload(LIBRARY),
                  headers={"Idempotency-Key": self.run_id + "-anonymous"})
        self.anonymous_probe_uncertain = False
        self.call(anonymous, "foreign_origin_login_rejected", "POST", "/api/auth/login", {403}, json={}, headers={"Origin": "https://untrusted.invalid"})
        self.call(anonymous, "invalid_sort_rejected", "GET", "/api/rooms/search", {422}, params={"date": self.day, "slot": "10:00", "sort": "bad_sort"})

    def register(self, account):
        # Exactly two register + two login requests in the full run. No private credentials are persisted.
        email, password = "cloud-" + self.run_id + "-" + account.label + "@example.test", secrets.token_urlsafe(24)
        self.privacy_markers.append(email)
        self.call(account.http, "register:" + account.label, "POST", "/api/auth/register", {201},
                  json={"name": "Fictional verifier " + account.label, "email": email, "password": password})
        response = self.call(account.http, "login:" + account.label, "POST", "/api/auth/login", {200}, json={"email": email, "password": password})
        data = json_object(response)
        account.csrf, account.owner = data["csrf_token"], data["user"]["user_id"]
        cookie = response.headers.get("set-cookie", "").lower()
        self.check("production_cookie:" + account.label, "__host-campus_session=" in cookie and "secure" in cookie and "httponly" in cookie
                   and "samesite=strict" in cookie and "path=/" in cookie and "domain=" not in cookie)
        self.check("fresh_account_has_no_bookings:" + account.label, self.own(account) == [])
        password = None

    def sorted_contract(self, anonymous):
        for sort in ("capacity_asc", "capacity_desc", "availability"):
            rooms = self.search(anonymous, sort=sort)
            if sort == "availability":
                expected = sorted(rooms, key=lambda x: (not x["available"], x["capacity"], x["id"]))
            else:
                expected = sorted(rooms, key=lambda x: ((-1 if sort == "capacity_desc" else 1) * x["capacity"], x["id"]))
            self.check("numeric_stable_order:" + sort, [x["id"] for x in rooms] == [x["id"] for x in expected])
            self.report["core"].setdefault("ordered_ids", {})[sort] = [x["id"] for x in rooms]
        shared = self.search(anonymous, booking_mode="shared_seats")
        self.check("mode_filter_independent", {x["id"] for x in shared} == {LIBRARY, "demo-library-quiet"})

    def slot_invariant(self, anonymous, slot, label):
        records = [row for account in self.accounts for row in self.own(account)]
        observations = []
        availability = self.availability(anonymous)
        for room in (LIBRARY, GROUP):
            active = [x for x in records if x["room_id"] == room and x["slot"] == slot and x["status"] == "CONFIRMED"]
            allocated = sum(x["allocation"] for x in active)
            item = next(x for x in availability if x["room_id"] == room and x["slot"] == slot)
            safe = 0 <= allocated <= 4
            if room == LIBRARY:
                safe = safe and item["remaining_seats"] == 4 - allocated
            else:
                safe = safe and len(active) <= 1 and allocated in {0, 4} and item["available"] == (allocated == 0)
            self.check("http_observed_allocation_invariant:" + label + ":" + room, safe)
            observations.append({"room_id": room, "slot": slot, "active_own_records": len(active), "active_allocation": allocated,
                                 "observed_remaining_seats": item.get("remaining_seats"), "observed_available": item["available"]})
        self.report["core"].setdefault("invariant_observations", []).append({"stage": label, "observations": observations})

    def sequential(self, anonymous):
        a, b = self.accounts
        body = self.payload(LIBRARY, size=3, purpose="Private fictional acceptance <text> " + self.run_id)
        self.privacy_markers.append(body["purpose"])
        self.call(a.http, "missing_csrf_rejected", "POST", "/api/bookings", {403}, json=body, headers={"Idempotency-Key": self.run_id + "-csrf"})
        self.call(a.http, "foreign_origin_create_rejected", "POST", "/api/bookings", {403}, json=body,
                  headers={"X-CSRF-Token": a.csrf, "Idempotency-Key": self.run_id + "-origin", "Origin": "https://untrusted.invalid"})
        self.call(a.http, "forged_owner_rejected", "POST", "/api/bookings", {422}, json={**body, "user_id": b.owner},
                  headers={"X-CSRF-Token": a.csrf, "Idempotency-Key": self.run_id + "-forged"})
        self.call(a.http, "other_session_csrf_rejected", "POST", "/api/bookings", {403}, json=body,
                  headers={"X-CSRF-Token": b.csrf, "Idempotency-Key": self.run_id + "-other-csrf"})
        first = self.create(a, body, self.run_id + "-lib-a", name="library_three_seats")
        replay = self.create(a, body, self.run_id + "-lib-a", {200}, "same_key_replay")
        self.check("replay_one_booking", first["booking_id"] == replay["booking_id"])
        second = self.create(b, self.payload(LIBRARY, size=1), self.run_id + "-lib-b", name="library_last_seat")
        self.create(a, self.payload(LIBRARY), self.run_id + "-lib-over", {409}, "library_full_conflict")
        group = self.create(a, self.payload(GROUP, size=2), self.run_id + "-group-a", name="exclusive_group")
        self.create(b, self.payload(GROUP), self.run_id + "-group-over", {409}, "exclusive_group_conflict")
        rows = self.search(anonymous)
        self.check("full_library_unavailable", next(x for x in rows if x["id"] == LIBRARY)["available"] is False)
        self.check("occupied_group_unavailable", next(x for x in rows if x["id"] == GROUP)["available"] is False)
        self.check("availability_first_after_writes", [x["available"] for x in rows] == sorted([x["available"] for x in rows], reverse=True))
        only_available = self.search(anonymous, available_only="true")
        self.check("available_filter_excludes_occupied", all(x["available"] and x["id"] not in {LIBRARY, GROUP} for x in only_available))
        own_a, own_b = self.own(a), self.own(b)
        ids_a, ids_b = {x["booking_id"] for x in own_a}, {x["booking_id"] for x in own_b}
        self.check("two_user_private_lists", ids_a == {first["booking_id"], group["booking_id"]} and ids_b == {second["booking_id"]})
        self.cancel(b, group["booking_id"], "other_owner_cancel_rejected", {404})
        self.slot_invariant(anonymous, "10:00", "shared_and_exclusive_full")
        self.cancel(a, first["booking_id"], "cancel_library")
        self.cancel(a, first["booking_id"], "repeat_cancel_library")
        cancelled_replay = self.create(a, body, self.run_id + "-lib-a", {200}, "cancelled_request_replay")
        self.check("cancelled_replay_does_not_allocate", cancelled_replay["booking_id"] == first["booking_id"] and cancelled_replay["status"] == "CANCELLED")
        self.cancel(b, second["booking_id"], "cancel_last_library_seat")
        self.cancel(a, group["booking_id"], "cancel_group")
        self.cancel(a, group["booking_id"], "repeat_cancel_group")
        self.slot_invariant(anonymous, "10:00", "sequential_capacity_restored")

    def race(self, jobs):
        context = multiprocessing.get_context("spawn")
        gate, results, ready = context.Event(), context.Queue(), context.Queue()
        cookie = self.accounts[0].http.cookies.get("__Host-campus_session")
        if not cookie:
            raise CheckFailed("race_session_cookie_missing")
        processes = [context.Process(target=race_child, args=(self.origin, cookie, self.accounts[0].csrf, self.day, job, gate, ready, results)) for job in jobs]
        returned = []
        try:
            for process in processes:
                process.start()
            for _ in processes:
                ready.get(timeout=20)
            gate.set()
            deadline = time.monotonic() + 45
            for _ in processes:
                returned.append(results.get(timeout=max(0.1, deadline - time.monotonic())))
            for process in processes:
                process.join(timeout=max(0.1, deadline - time.monotonic()))
                if process.exitcode != 0:
                    raise CheckFailed("race_child_did_not_exit_cleanly")
        except queue.Empty as exc:
            raise CheckFailed("race_child_timeout") from exc
        finally:
            for process in processes:
                if process.is_alive():
                    process.terminate()
                    process.join(timeout=5)
            results.close()
            ready.close()
            self.metrics.extend(x["metric"] for x in returned if "metric" in x)
        self.report["core"].setdefault("separate_process_results", []).extend(returned)
        if any(x.get("error") for x in returned):
            raise CheckFailed("race_child_request_failed")
        return returned

    def concurrent(self, anonymous):
        jobs = [{"label": mode + "-create-" + str(i), "method": "POST", "body": self.payload(room, "11:00", 3 if room == LIBRARY else 1),
                 "key": self.run_id + "-race-" + mode + "-" + str(i), "room_id": room}
                for mode, room in [("library", LIBRARY), ("group", GROUP)] for i in range(2)]
        outcomes = self.race(jobs)
        winners = {}
        for room in (LIBRARY, GROUP):
            selected = [x for x in outcomes if x["room_id"] == room]
            self.check("separate_process_exclusion:" + room, sorted(x["status"] for x in selected) == [201, 409])
            winner = next(x for x in selected if x["status"] == 201)
            winners[room] = (next(x for x in jobs if x["label"] == winner["label"]), winner["booking_id"])
        self.slot_invariant(anonymous, "11:00", "separate_process_winners")
        replay_jobs = [{**job, "label": job["label"] + "-retry-" + str(i)} for job, _ in winners.values() for i in range(2)]
        replays = self.race(replay_jobs)
        for room in (LIBRARY, GROUP):
            selected = [x for x in replays if x["room_id"] == room]
            self.check("separate_process_idempotent_retries:" + room, all(x["status"] == 200 and x.get("booking_id") == winners[room][1] for x in selected))
        mixed = []
        replacements = {}
        for room, (_, booking_id) in winners.items():
            mixed.extend({"label": room + "-cancel-" + str(i), "method": "DELETE", "booking_id": booking_id, "room_id": room} for i in range(2))
            replacement = {"label": room + "-replacement", "method": "POST", "room_id": room,
                           "body": self.payload(room, "11:00", 4 if room == LIBRARY else 1), "key": self.run_id + "-replacement-" + room}
            replacements[room] = replacement
            mixed.extend({**replacement, "label": replacement["label"] + "-" + str(i)} for i in range(2))
        outcomes = self.race(mixed)
        self.check("separate_process_double_cancel_success", all(x["status"] == 200 for x in outcomes if x["method"] == "DELETE"))
        self.check("separate_process_mixed_create_statuses", all(x["status"] in {200, 201, 409} for x in outcomes if x["method"] == "POST"))
        for room, job in replacements.items():
            self.create(self.accounts[0], job["body"], job["key"], {200, 201}, "post_race_reconcile")
        self.slot_invariant(anonymous, "11:00", "mixed_create_cancel_retry")

    def cancel_own(self, stage):
        """Discover ambiguous committed writes via only these fresh owners' private lists."""
        count, failures, remaining = 0, [], []
        if not self.day:
            return {"stage": stage, "cancelled": 0, "remaining_active_booking_ids": [], "failures": []}
        for account in self.accounts:
            if not account.csrf:
                continue
            try:
                records = self.own(account, stage + ":list")
            except CheckFailed:
                failures.append(account.label + ":list_failed")
                continue
            for row in records:
                if row.get("status") != "CONFIRMED":
                    continue
                booking_id = row.get("booking_id", "")
                if not isinstance(booking_id, str) or not HEX_ID.fullmatch(booking_id):
                    failures.append(account.label + ":invalid_owned_booking_id")
                    continue
                for attempt in range(3):
                    try:
                        cancelled = self.cancel(account, booking_id, stage + ":cancel")
                        if cancelled.get("status") != "CANCELLED":
                            raise CheckFailed("cleanup_not_cancelled")
                        count += 1
                        break
                    except CheckFailed:
                        if attempt == 2:
                            failures.append(account.label + ":cancel_failed")
                        else:
                            time.sleep(0.5)
            try:
                remaining.extend(x["booking_id"] for x in self.own(account, stage + ":verify") if x.get("status") == "CONFIRMED")
            except (CheckFailed, KeyError):
                failures.append(account.label + ":verify_failed")
        if self.anonymous_probe_uncertain:
            # A broken anonymous boundary may have allocated despite the expected 401.
            # Only IDs returned directly by this probe can be attempted; never guess owners.
            for booking_id in self.anonymous_created_ids:
                try:
                    self.call(self.anonymous_http, "cleanup_anonymous_probe", "DELETE", "/api/bookings/" + booking_id, {200}, params={"date": self.day})
                except CheckFailed:
                    remaining.append(booking_id)
            failures.append("anonymous_probe_requires_target_cleanup_review")
        return {"stage": stage, "cancelled": count, "remaining_active_booking_ids": remaining, "failures": failures}

    def worker(self, wait, timeout_seconds):
        a = self.accounts[0]
        record = self.create(a, self.payload(GROUP, "12:00", 2, "Cloud worker verification"), self.run_id + "-worker", name="worker_booking")
        result = {"requested": wait, "status": "NOT_REQUESTED", "booking_id": record["booking_id"], "date": self.day,
                  "notification_status": record.get("notification_status"), "event_receipt_id": None,
                  "receipt_lookup_reference": {"booking_id": record["booking_id"], "date_partition": "date:" + self.day},
                  "proof_limit": "Booking API exposes status, not event/receipt IDs. Correlate actual Function invocation and Table receipt separately; SIMULATED means no email."}
        self.report["worker"] = result
        if not wait:
            return
        started, deadline = time.monotonic(), time.monotonic() + timeout_seconds
        while True:
            records = self.own(a, "worker:poll")
            matches = [x for x in records if x["booking_id"] == record["booking_id"]]
            if len(matches) != 1:
                raise CheckFailed("worker_booking_missing")
            status = matches[0].get("notification_status")
            result.update(notification_status=status, elapsed_s=round(time.monotonic() - started, 3))
            if status == "SIMULATED":
                result["status"] = "PASS_SIMULATED_STATUS_OBSERVED"
                return
            if status in {"FAILED", "SUPPRESSED"}:
                result["status"] = "FAIL_" + status
                return
            if time.monotonic() >= deadline:
                result["status"] = "TIMEOUT"
                return
            time.sleep(min(5, max(0, deadline - time.monotonic())))

    def finish(self):
        statuses = Counter(str(x["status"]) for x in self.metrics)
        times = sorted(x["elapsed_ms"] for x in self.metrics)
        self.report["http"] = {"request_count": len(self.metrics), "statuses": dict(statuses),
                               "unexpected_5xx": sum(n for code, n in statuses.items() if code.isdigit() and int(code) >= 500),
                               "p95_ms": times[int((len(times) - 1) * .95)] if times else None,
                               "operations": self.metrics,
                               "latency_limit": "Functional acceptance timings, includes cold starts/auth/polling; not the separate warm load benchmark."}


def race_child(origin, cookie, csrf, day, job, gate, ready, results):
    started = time.perf_counter()
    output = {"label": job["label"], "room_id": job["room_id"], "method": job["method"]}
    try:
        with client(origin, cookie) as http:
            ready.put(job["label"])
            if not gate.wait(25):
                raise TimeoutError()
            started = time.perf_counter()
            if job["method"] == "POST":
                response = http.post("/api/bookings", json=job["body"], headers={"X-CSRF-Token": csrf, "Idempotency-Key": job["key"]})
            else:
                response = http.delete("/api/bookings/" + job["booking_id"], params={"date": day}, headers={"X-CSRF-Token": csrf})
            output["status"] = response.status_code
            output["metric"] = {"name": "race:" + job["method"], "method": job["method"], "status": response.status_code,
                                "elapsed_ms": round((time.perf_counter() - started) * 1000, 3)}
            if response.status_code in {200, 201}:
                booking_id = json_object(response).get("booking_id")
                if not isinstance(booking_id, str) or not HEX_ID.fullmatch(booking_id):
                    raise CheckFailed("race_booking_id_invalid")
                output["booking_id"] = booking_id
    except Exception as exc:
        # Never emit exception text/tracebacks containing request bodies, cookies or credentials.
        output["error"] = type(exc).__name__
        if "metric" not in output:
            output["metric"] = {"name": "race:" + job["method"], "method": job["method"], "status": "NETWORK_OR_CHILD_ERROR",
                                "elapsed_ms": round((time.perf_counter() - started) * 1000, 3)}
    results.put(output)


def write_report(path, report):
    path = path.resolve()
    if not path.is_relative_to(ROOT / "docs/evidence") or path.suffix != ".json":
        raise CheckFailed("output_must_be_project_evidence_json")
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    temporary.replace(path)


def run(args):
    report = {"started_utc": now(), "environment": "Actual approved HTTPS Azure app; no local storage substitute",
              "verification_scope": "core_api_cleanup_and_http_worker_status" if args.wait_worker else "core_api_and_cleanup_only",
              "core": {"status": "NOT_STARTED", "checks": []}, "worker": {"requested": args.wait_worker, "status": "NOT_STARTED"},
              "cleanup": {"status": "NOT_STARTED"},
              "limits": ["No secrets/cookies/CSRF/email/account IDs are retained.", "Fresh fictional accounts remain until project resource teardown; no account deletion endpoint exists.",
                         "HTTP observed aggregate/history consistency is not a direct Table audit or proof of cross-replica request placement.",
                         "No Azure CLI/resource/account operations are performed; registry/revision/Function invocation/receipt evidence is separate."]}
    runner = None
    try:
        args.output = args.output.resolve()
        if not args.output.is_relative_to(ROOT / "docs/evidence") or args.output.suffix != ".json":
            raise CheckFailed("output_must_be_project_evidence_json")
        origin, report["deployment"] = validated_target(args.config, args.state)
        runner = Runner(origin, report)
        with ExitStack() as stack:
            anonymous = stack.enter_context(client(origin))
            try:
                runner.prewrite(anonymous)
                runner.accounts = [Account(label, stack.enter_context(client(origin))) for label in ("A", "B")]
                for account in runner.accounts:
                    runner.register(account)
                runner.sorted_contract(anonymous)
                runner.sequential(anonymous)
                runner.concurrent(anonymous)
                before_worker = runner.cancel_own("before_worker")
                report["core"]["pre_worker_cleanup"] = before_worker
                runner.check("only_worker_can_remain_active", not before_worker["failures"] and not before_worker["remaining_active_booking_ids"])
                runner.slot_invariant(anonymous, "11:00", "race_capacity_restored")
                report["core"]["status"] = "PASS"
                try:
                    runner.worker(args.wait_worker, args.worker_timeout)
                except Exception as exc:
                    report["worker"].update(status="FAIL", error=type(exc).__name__, check=str(exc) if isinstance(exc, CheckFailed) else "worker_unexpected_error")
            except Exception as exc:
                report["core"].update(status="FAIL", error=type(exc).__name__, check=str(exc) if isinstance(exc, CheckFailed) else "unexpected_error")
            finally:
                try:
                    cleanup = runner.cancel_own("finally")
                except Exception:
                    cleanup = {"stage": "finally", "cancelled": 0, "remaining_active_booking_ids": [],
                               "failures": ["cleanup_state_unknown_after_unexpected_error"]}
                cleanup["logout"] = []
                for account in runner.accounts:
                    if account.csrf:
                        try:
                            response = runner.call(account.http, "logout:" + account.label, "POST", "/api/auth/logout", {204}, headers={"X-CSRF-Token": account.csrf})
                            cleanup["logout"].append({"account": account.label, "status": response.status_code})
                            account.csrf = ""
                        except CheckFailed:
                            cleanup["failures"].append(account.label + ":logout_failed")
                cleanup["status"] = "PASS" if not cleanup["failures"] and not cleanup["remaining_active_booking_ids"] else "FAIL"
                report["cleanup"] = cleanup
    except KeyboardInterrupt:
        report["interrupted"] = True
        report["core"]["status"] = "INTERRUPTED"
    except Exception as exc:
        report["refusal"] = {"error": type(exc).__name__, "check": str(exc) if isinstance(exc, CheckFailed) else "private_input_or_guard_invalid"}
    finally:
        if runner:
            runner.finish()
        report["finished_utc"] = now()
        worker_ok = report["worker"]["status"] == ("PASS_SIMULATED_STATUS_OBSERVED" if args.wait_worker else "NOT_REQUESTED")
        success = (report["core"]["status"] == "PASS" and report["cleanup"]["status"] == "PASS" and worker_ok
                   and not report.get("http", {}).get("unexpected_5xx") and not report.get("refusal") and not report.get("interrupted"))
        report["overall_status"] = "PASS" if success else "FAIL"
        write_report(args.output, report)
        print(json.dumps({"overall_status": report["overall_status"], "core": report["core"]["status"],
                          "worker": report["worker"]["status"], "cleanup": report["cleanup"]["status"],
                          "evidence": str(args.output.relative_to(ROOT)) if args.output.is_relative_to(ROOT) else "project evidence output"}))
    return 0 if success else 1


def parser():
    result = argparse.ArgumentParser(description=__doc__)
    result.add_argument("--config", type=Path, default=ROOT / "infra/target.local.json")
    result.add_argument("--state", type=Path, default=ROOT / ".deployment_state.json")
    result.add_argument("--output", type=Path, default=ROOT / "docs/evidence/AZURE_APP_ACCEPTANCE.json")
    result.add_argument("--wait-worker", action="store_true", help="Poll actual booking status for up to 180 seconds; never claim email delivery.")
    result.add_argument("--worker-timeout", type=int, default=180)
    return result


if __name__ == "__main__":
    options = parser().parse_args()
    if not 5 <= options.worker_timeout <= 180:
        raise SystemExit("worker-timeout must be 5–180 seconds")
    raise SystemExit(run(options))
