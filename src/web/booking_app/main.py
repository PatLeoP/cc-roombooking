"""FastAPI boundary for accounts and hybrid room reservations."""

from datetime import date, datetime, timedelta
import secrets
import base64
import hashlib
import re
from pathlib import Path
from threading import BoundedSemaphore
from typing import Callable, Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response, Query
from fastapi.responses import JSONResponse, FileResponse
from fastapi.exceptions import RequestValidationError
from fastapi.staticfiles import StaticFiles
from fastapi.openapi.docs import get_swagger_ui_html

from .boundary import RequestBoundary

from .catalog import TIME_SLOTS
from .config import Settings
from .models import BookingRequest, LoginRequest, RegisterRequest
from .security import (
    InvalidInput, hash_password, new_session, normalize_email, require_csrf,
    token_digest, verify_password,
)
from .service import BookingError, BookingService, CAMPUS_TZ, utc_now
from .store import AzureTableStore, Change, Conflict, SQLiteStore, StorageUnavailable, Store


def create_app(settings: Settings | None = None, store: Store | None = None,
               clock: Callable[[], datetime] = utc_now):
    settings = settings or Settings.from_environment()
    if store is None:
        store = (SQLiteStore(settings.sqlite_path) if settings.storage_backend == "sqlite" else
                 AzureTableStore(settings.azure_table_endpoint, settings.azure_table_name,
                                 settings.azure_connection_string or None))
    service = BookingService(store, settings.booking_horizon_days, clock)
    app = FastAPI(title="Campus Room Booking", version="0.1.0", docs_url=None, redoc_url=None,
                  description="Library seat reservations and exclusive group rooms. Sample inventory only.")
    app.state.store = store
    app.state.service = service
    app.state.settings = settings
    cookie_name = "__Host-campus_session" if settings.secure_cookies else "campus_session"
    dummy_password_hash = hash_password(secrets.token_urlsafe(24))
    password_slots = BoundedSemaphore(settings.password_workers)
    app.state.password_slots = password_slots
    app.add_middleware(RequestBoundary, settings=settings)

    def password_work(operation, *args):
        if not password_slots.acquire(blocking=False):
            raise HTTPException(429, "Account service is busy. Please retry.", headers={"Retry-After": "2"})
        try:
            return operation(*args)
        finally:
            password_slots.release()

    @app.exception_handler(RequestValidationError)
    async def validation_error(request, error):
        # Pydantic errors may contain submitted passwords/purposes. Return only location/type/message.
        return JSONResponse(status_code=422, content={"detail": [
            {"loc": list(item["loc"]), "type": item["type"], "msg": item["msg"]}
            for item in error.errors()
        ]})

    @app.middleware("http")
    async def browser_boundary(request: Request, call_next):
        origin = request.headers.get("origin")
        if request.method in {"POST", "PUT", "PATCH", "DELETE"} and origin:
            if origin.rstrip("/") != (settings.public_origin or str(request.base_url).rstrip("/")):
                response = JSONResponse(status_code=403, content={"detail": "Cross-origin changes are not allowed."})
            else:
                response = await call_next(request)
        else:
            response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "same-origin"
        if "Content-Security-Policy" not in response.headers:
            response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
        if settings.environment == "production":
            response.headers["Strict-Transport-Security"] = "max-age=31536000"
        return response

    @app.exception_handler(BookingError)
    async def booking_error(request: Request, error: BookingError):
        return JSONResponse(status_code=error.status, content={"detail": error.message})

    @app.exception_handler(StorageUnavailable)
    async def storage_error(request: Request, error: StorageUnavailable):
        return JSONResponse(status_code=503, content={"detail": "Storage is unavailable. Please retry later."})

    @app.exception_handler(InvalidInput)
    async def invalid_input(request: Request, error: InvalidInput):
        return JSONResponse(status_code=422, content={"detail": str(error)})

    def public_user(data):
        return {key: data[key] for key in ("user_id", "email", "name")}

    def auth_rate_limit(request: Request):
        # Durable counters protect all local processes; production also needs edge controls.
        minute = int(clock().timestamp()) // 60
        host = request.client.host if request.client else "unknown"
        partition = f"auth-rate:{minute // 1440}"
        key = token_digest(f"{host}:{minute}")
        for _ in range(8):
            current = store.get(partition, key)
            count = current.data["count"] if current else 0
            if count >= 20:
                raise HTTPException(429, "Too many account requests. Try again in a minute.",
                                    headers={"Retry-After": "60"})
            try:
                store.transact(partition, [Change("replace" if current else "create", key,
                                                {"count": count + 1}, current.etag if current else None)])
                return
            except Conflict:
                continue
        raise HTTPException(429, "Account requests are busy. Please retry.")

    def session(request: Request):
        raw = request.cookies.get(cookie_name, "")
        if not raw or len(raw) > 128:
            raise HTTPException(401, "Sign in to continue.")
        document = store.get("sessions", token_digest(raw))
        if not document or document.data["expires_at"] <= clock().timestamp():
            raise HTTPException(401, "Your session has expired. Please sign in.")
        user = store.get("users", document.data["user_id"])
        if not user:
            raise HTTPException(401, "Sign in to continue.")
        return document, user.data

    def changing_session(request: Request, authenticated=Depends(session)):
        document, user = authenticated
        if not require_csrf(request.headers.get("X-CSRF-Token"), document.data["csrf_token"]):
            raise HTTPException(403, "A valid CSRF token is required.")
        return document, user

    @app.get("/")
    def index():
        return FileResponse(Path(__file__).parent / "static" / "index.html")

    @app.get("/docs", include_in_schema=False)
    def api_docs():
        response = get_swagger_ui_html(openapi_url="/openapi.json", title="Room booking API")
        scripts = re.findall(r"<script>(.*?)</script>", response.body.decode(), re.DOTALL)
        hashes = " ".join("'sha256-" + base64.b64encode(hashlib.sha256(script.encode()).digest()).decode() + "'" for script in scripts)
        response.headers["Content-Security-Policy"] = ("default-src 'self'; script-src 'self' https://cdn.jsdelivr.net " + hashes +
            "; style-src 'self' https://cdn.jsdelivr.net; img-src 'self' data: https://fastapi.tiangolo.com; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'")
        return response

    @app.get("/health/live")
    def live():
        return {"status": "alive"}

    @app.get("/health/ready")
    def ready():
        store.ping()
        return {"status": "ready", "storage": settings.storage_backend}

    @app.post("/api/auth/register", status_code=201)
    def register(body: RegisterRequest, request: Request):
        auth_rate_limit(request)
        email = normalize_email(body.email)
        user_id = token_digest(email)
        record = {"user_id": user_id, "email": email, "name": body.name,
                  "password_hash": password_work(hash_password, body.password)}
        try:
            store.transact("users", [Change("create", user_id, record)])
        except Conflict:
            raise HTTPException(409, "An account with this email already exists.") from None
        return public_user(record)

    @app.post("/api/auth/login")
    def login(body: LoginRequest, request: Request, response: Response):
        auth_rate_limit(request)
        email = normalize_email(body.email)
        user = store.get("users", token_digest(email))
        valid = password_work(verify_password, body.password, user.data["password_hash"] if user else dummy_password_hash)
        if not user or not valid:
            raise HTTPException(401, "Invalid email or password.")
        raw, csrf = new_session()
        session_record = {"user_id": user.data["user_id"], "csrf_token": csrf,
                          "expires_at": clock().timestamp() + settings.session_hours * 3600}
        changes = [Change("create", token_digest(raw), session_record)]
        old_raw = request.cookies.get(cookie_name, "")
        if old_raw and len(old_raw) <= 128:
            old = store.get("sessions", token_digest(old_raw))
            if old:
                changes.append(Change("delete", old.key, etag=old.etag))
        try:
            store.transact("sessions", changes)
        except Conflict:
            raise HTTPException(409, "Your session changed. Please retry signing in.") from None
        response.set_cookie(cookie_name, raw, max_age=settings.session_hours * 3600,
                            httponly=True, secure=settings.secure_cookies, samesite="strict", path="/")
        return {"user": public_user(user.data), "csrf_token": csrf}

    @app.get("/api/auth/session")
    def current_session(authenticated=Depends(session)):
        document, user = authenticated
        return {"user": public_user(user), "csrf_token": document.data["csrf_token"]}

    @app.post("/api/auth/logout", status_code=204)
    def logout(authenticated=Depends(changing_session)):
        document, _ = authenticated
        try:
            store.transact("sessions", [Change("delete", document.key, etag=document.etag)])
        except Conflict:
            pass  # Another logout already revoked this exact session.
        response = Response(status_code=204)
        response.delete_cookie(cookie_name, path="/", secure=settings.secure_cookies,
                               httponly=True, samesite="strict")
        return response

    @app.get("/api/rooms")
    def rooms():
        return {"rooms": [room.public() for room in service.rooms.values()], "time_slots": TIME_SLOTS,
                "sample_data": True, "time_zone": "Europe/Madrid",
                "booking_horizon_days": settings.booking_horizon_days,
                "local_today": clock().astimezone(CAMPUS_TZ).date().isoformat(),
                "max_booking_date": (clock().astimezone(CAMPUS_TZ).date() + timedelta(days=settings.booking_horizon_days)).isoformat()}

    @app.get("/api/rooms/search")
    def search_rooms(date: date, slot: str, party_size: int = Query(default=1, ge=1, le=100),
                     booking_mode: Literal["shared_seats", "exclusive_room"] | None = None,
                     available_only: bool = False,
                     sort: Literal["availability", "capacity_asc", "capacity_desc"] = "availability"):
        return {"date": date.isoformat(), "slot": slot, "party_size": party_size,
                "sort": sort, "sample_data": True, "time_zone": "Europe/Madrid",
                "rooms": service.search(date, slot, party_size, booking_mode, available_only, sort)}

    @app.get("/api/availability")
    def availability(date: date):
        return {"date": date.isoformat(), "slots": service.availability(date)}

    @app.get("/api/bookings")
    def own_bookings(date: date, authenticated=Depends(session)):
        _, user = authenticated
        return {"bookings": service.list_own(user["user_id"], date)}

    @app.post("/api/bookings", status_code=201)
    def create_booking(body: BookingRequest, response: Response,
                       idempotency_key: str = Header(alias="Idempotency-Key", min_length=8, max_length=128),
                       authenticated=Depends(changing_session)):
        _, user = authenticated
        record, created = service.create(user["user_id"], body, idempotency_key)
        response.status_code = 201 if created else 200
        return record

    @app.delete("/api/bookings/{booking_id}")
    def cancel_booking(booking_id: str, date: date, authenticated=Depends(changing_session)):
        _, user = authenticated
        return service.cancel(user["user_id"], date, booking_id)

    static = Path(__file__).parent / "static"
    app.mount("/static", StaticFiles(directory=static), name="static")
    return app
