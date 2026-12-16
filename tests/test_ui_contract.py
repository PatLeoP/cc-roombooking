"""HTTP/document contracts for the booking interface; browser behavior is checked separately."""
from datetime import datetime, timezone
from html.parser import HTMLParser

from fastapi.testclient import TestClient
import pytest

from booking_app.config import Settings
from booking_app.main import create_app


class Document(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.tags = []
        self.labels = set()
        self.feed(text)

    def handle_starttag(self, tag, attributes):
        values = dict(attributes)
        self.tags.append((tag, values))
        if tag == "label" and "for" in values:
            self.labels.add(values["for"])


@pytest.fixture
def client(tmp_path):
    settings = Settings(environment="test", sqlite_path=str(tmp_path / "ui.sqlite3"))
    app = create_app(settings=settings, clock=lambda: datetime(2026, 11, 30, 7, tzinfo=timezone.utc))
    with TestClient(app) as session:
        yield session


def test_home_is_accessible_html_with_discovery_and_booking_controls(client):
    response = client.get("/")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    document = Document(response.text)
    ids = [attrs["id"] for _, attrs in document.tags if "id" in attrs]
    assert len(ids) == len(set(ids)), "Duplicate IDs break labels and dialog names"
    assert {"search-form", "room-results", "my-bookings", "auth-dialog", "booking-dialog"} <= set(ids)
    for tag, attrs in document.tags:
        if tag in {"input", "select", "textarea"}:
            assert attrs.get("id") in document.labels, f"Unlabelled {tag}: {attrs}"
    assert 'href="#room-results"' in response.text
    assert "fictional" in response.text.lower()
    assert "Europe/Madrid" in response.text
    assert "school account" in response.text


def test_ui_assets_are_local_and_available_under_same_origin(client):
    response = client.get("/")
    document = Document(response.text)
    references = []
    for tag, attrs in document.tags:
        if tag == "script":
            assert attrs.get("src", "").startswith("/static/")
            assert "defer" in attrs
            references.append((attrs["src"], "javascript"))
        if tag == "link" and attrs.get("rel") == "stylesheet":
            assert attrs.get("href", "").startswith("/static/")
            references.append((attrs["href"], "text/css"))
    assert len(references) >= 2
    for path, content_type in references:
        asset = client.get(path)
        assert asset.status_code == 200
        assert content_type in asset.headers["content-type"]
        assert len(asset.content) > 100
    # Assets must not expose application code or files above the static root.
    for path in ("/static/config.py", "/static/%2e%2e/config.py", "/static/..%2fconfig.py"):
        assert client.get(path).status_code == 404


def test_booking_interface_does_not_remove_api_authorization(client):
    assert client.get("/").status_code == 200
    assert client.get("/api/auth/session").status_code == 401
    assert client.get("/api/bookings", params={"date": "2026-12-01"}).status_code == 401
    assert client.post("/api/bookings", json={
        "room_id": "demo-library-study", "date": "2026-12-01", "slot": "09:00", "party_size": 1,
    }, headers={"Idempotency-Key": "ui-contract-key"}).status_code == 401
    metadata = client.get("/api/rooms").json()
    assert metadata["sample_data"] is True
    assert metadata["local_today"] == "2026-11-30"
    assert metadata["max_booking_date"] == "2026-12-30"


def test_user_text_never_enters_the_static_html(client):
    # Account text belongs to authenticated JSON, not generated executable markup.
    marker = '<img src=x onerror="window.untrusted=true">'
    registered = client.post("/api/auth/register", json={
        "email": "ui-safety@example.test", "name": marker, "password": "unique test password 123",
    })
    assert registered.status_code == 201
    response = client.get("/")
    assert marker not in response.text
    assert "ui-safety@example.test" not in response.text
    assert response.headers["x-content-type-options"] == "nosniff"
