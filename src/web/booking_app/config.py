"""Explicit environment configuration; production never falls back to local storage."""

from dataclasses import dataclass
import os
from urllib.parse import urlsplit


@dataclass(frozen=True)
class Settings:
    environment: str = "development"
    storage_backend: str = "sqlite"
    sqlite_path: str = ".data/bookings.sqlite3"
    azure_table_endpoint: str = ""
    azure_table_name: str = "campusbooking"
    azure_connection_string: str = ""
    session_hours: int = 8
    booking_horizon_days: int = 30
    secure_cookies: bool = False
    public_origin: str = ""
    max_request_bytes: int = 16_384
    password_workers: int = 2

    def __post_init__(self):
        if not 1024 <= self.max_request_bytes <= 65536:
            raise ValueError("Request body limit must be 1024–65536 bytes.")
        if not 1 <= self.password_workers <= 4:
            raise ValueError("Password workers must be 1–4 per process.")
        if self.public_origin:
            parsed = urlsplit(self.public_origin)
            parsed.port  # Validate the optional numeric TCP port before serving.
            if (parsed.scheme not in {"http", "https"} or not parsed.hostname or
                    parsed.username or parsed.password or parsed.path or parsed.query or parsed.fragment):
                raise ValueError("PUBLIC_ORIGIN must be an origin without credentials/path/query.")
        if self.environment == "production":
            if not self.public_origin.startswith("https://"):
                raise ValueError("Production requires a canonical HTTPS PUBLIC_ORIGIN.")
            if self.azure_table_endpoint:
                endpoint = urlsplit(self.azure_table_endpoint)
                endpoint.port
                if (endpoint.scheme != "https" or not endpoint.hostname or endpoint.username or
                        endpoint.password or endpoint.query or endpoint.fragment or endpoint.path not in {"", "/"}):
                    raise ValueError("Production Table endpoints require an HTTPS service URL without credentials.")
            if self.azure_connection_string:
                # Only explicit HTTPS Azure connections; no emulator or HTTP credentials in production.
                parts = {}
                for piece in self.azure_connection_string.split(";"):
                    if not piece:
                        continue
                    if "=" not in piece:
                        raise ValueError("Invalid production storage connection configuration.")
                    key, value = piece.split("=", 1)
                    key = key.strip().casefold()
                    if key in parts:
                        raise ValueError("Duplicate production storage connection setting.")
                    parts[key] = value.strip()
                if parts.get("defaultendpointsprotocol") != "https":
                    raise ValueError("Production storage connection strings require HTTPS.")
                for key, value in parts.items():
                    if key.endswith("endpoint"):
                        endpoint = urlsplit(value)
                        endpoint.port
                        if (endpoint.scheme != "https" or not endpoint.hostname or endpoint.username or
                                endpoint.password or endpoint.query or endpoint.fragment or endpoint.path not in {"", "/"}):
                            raise ValueError("Production storage endpoints require HTTPS without credentials.")
        if self.environment not in {"development", "test", "production"}:
            raise ValueError("APP_ENV must be development, test, or production.")
        if self.storage_backend not in {"sqlite", "azure"}:
            raise ValueError("STORAGE_BACKEND must be sqlite or azure.")
        if self.environment == "production" and self.storage_backend != "azure":
            raise ValueError("Production requires managed Azure storage.")
        if self.environment == "production" and not self.secure_cookies:
            raise ValueError("Production requires secure session cookies over HTTPS.")
        if self.storage_backend == "azure" and not (
            self.azure_table_endpoint or self.azure_connection_string
        ):
            raise ValueError("Azure mode requires a Table endpoint or an explicit connection string.")
        if not 1 <= self.session_hours <= 24 or not 1 <= self.booking_horizon_days <= 90:
            raise ValueError("Session hours or booking horizon is out of range.")

    @classmethod
    def from_environment(cls):
        environment = os.getenv("APP_ENV", "development")
        return cls(
            environment=environment,
            storage_backend=os.getenv("STORAGE_BACKEND", "sqlite"),
            sqlite_path=os.getenv("SQLITE_PATH", cls.sqlite_path),
            azure_table_endpoint=os.getenv("AZURE_TABLE_ENDPOINT", ""),
            azure_table_name=os.getenv("AZURE_TABLE_NAME", "campusbooking"),
            azure_connection_string=os.getenv("AZURE_STORAGE_CONNECTION_STRING", ""),
            session_hours=int(os.getenv("SESSION_HOURS", "8")),
            booking_horizon_days=int(os.getenv("BOOKING_HORIZON_DAYS", "30")),
            secure_cookies=environment == "production",
            public_origin=os.getenv("PUBLIC_ORIGIN", "").rstrip("/"),
            max_request_bytes=int(os.getenv("MAX_REQUEST_BYTES", "16384")),
            password_workers=int(os.getenv("PASSWORD_WORKERS", "2")),
        )

