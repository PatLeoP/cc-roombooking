"""Release settings and HTTP boundaries: exercise observable rejection paths."""
from dataclasses import replace
from concurrent.futures import ThreadPoolExecutor
from threading import Event
import pytest
from fastapi.testclient import TestClient
from booking_app.config import Settings
from booking_app.main import create_app
from booking_app.store import SQLiteStore


def production(**overrides):
    values = dict(environment='production', storage_backend='azure', secure_cookies=True,
                  azure_table_endpoint='https://example.table.core.windows.net',
                  public_origin='https://booking.example.test')
    values.update(overrides)
    return Settings(**values)


@pytest.mark.parametrize('values', [
    {'storage_backend': 'sqlite'}, {'azure_table_endpoint': ''}, {'secure_cookies': False},
    {'public_origin': ''},
    {'public_origin': 'https://booking.example.test:invalid'},
    {'azure_table_endpoint': 'https://example.table.core.windows.net:invalid'},
    {'azure_connection_string': 'DefaultEndpointsProtocol=https;tableendpoint=http://bad'},
    {'azure_connection_string': 'DefaultEndpointsProtocol=https;defaultendpointsprotocol=http'}, {'public_origin': 'http://booking.example.test'},
    {'public_origin': 'https://booking.example.test/path'},
    {'azure_table_endpoint': 'http://example.table.core.windows.net'},
    {'azure_table_endpoint': 'https://user:secret@example.table.core.windows.net'},
    {'azure_table_endpoint': 'https://example.table.core.windows.net?secret=x'},
    {'azure_connection_string': 'UseDevelopmentStorage=true'},
    {'azure_connection_string': 'DefaultEndpointsProtocol=https;TableEndpoint=http://bad;AccountKey=demo'},
])
def test_invalid_production_configuration_fails_before_application_creation(values):
    with pytest.raises(ValueError):
        production(**values)


def test_explicit_production_environment_never_falls_back(monkeypatch):
    monkeypatch.setenv('APP_ENV', 'production')
    monkeypatch.setenv('STORAGE_BACKEND', 'sqlite')
    monkeypatch.setenv('PUBLIC_ORIGIN', 'https://booking.example.test')
    with pytest.raises(ValueError):
        create_app()


def test_production_host_origin_cookie_and_security_headers(tmp_path):
    app = create_app(production(), SQLiteStore(tmp_path / 'data.sqlite'))
    with TestClient(app, base_url='https://booking.example.test') as client:
        assert client.get('/health/live').status_code == 200
        assert client.get('/health/live', headers={'Host': 'evil.test'}).status_code == 400
        assert client.post('/api/auth/login', json={}, headers={'Origin': 'https://evil.test'}).status_code == 403
        # Proxy headers cannot replace canonical Origin or Host checks.
        assert client.post('/api/auth/login', json={}, headers={
            'Origin': 'https://evil.test', 'X-Forwarded-Host': 'evil.test',
            'X-Forwarded-Proto': 'https',
        }).status_code == 403
        response = client.post('/api/auth/register', json={
            'name': 'Demo', 'email': 'demo@example.test', 'password': 'long enough password',
        })
        assert response.status_code == 201
        response = client.post('/api/auth/login', json={
            'email': 'demo@example.test', 'password': 'long enough password',
        }, headers={'Origin': 'https://booking.example.test'})
        assert response.status_code == 200
        cookie = response.headers['set-cookie']
        assert '__Host-campus_session=' in cookie
        assert all(value in cookie.lower() for value in ['secure', 'httponly', 'samesite=strict', 'path=/'])
        assert response.headers['strict-transport-security'] == 'max-age=31536000'
        assert "frame-ancestors 'none'" in response.headers['content-security-policy']
        assert response.headers['cache-control'] == 'no-store'


def test_bodies_are_bounded_without_content_length_and_validation_never_echoes_password(tmp_path):
    settings = Settings(environment='test', sqlite_path=str(tmp_path / 'data.sqlite'))
    with TestClient(create_app(settings)) as client:
        # A generator uses transfer-encoding: chunked; lying/missing length cannot bypass the cap.
        response = client.post('/api/auth/login', content=iter([b'{"password":"', b'x' * 20000, b'"}']),
                               headers={'Content-Type': 'application/json'})
        assert response.status_code == 413
        assert len(response.content) < 200
        password = 'secret-value-too-long' * 10
        response = client.post('/api/auth/login', json={'email': 'demo@example.test', 'password': password})
        assert response.status_code == 422
        assert password not in response.text
        assert 'input' not in response.text


def test_password_work_is_bounded_and_capacity_recovers(tmp_path, monkeypatch):
    import booking_app.main as main
    settings = Settings(environment='test', password_workers=1, sqlite_path=str(tmp_path / 'data.sqlite'))
    app = create_app(settings)
    entered, release = Event(), Event()
    real_verify = main.verify_password

    def slow_verify(*args):
        entered.set()
        assert release.wait(5)
        return real_verify(*args)

    monkeypatch.setattr(main, 'verify_password', slow_verify)
    with TestClient(app) as client, ThreadPoolExecutor(max_workers=1) as pool:
        body = {'email': 'missing@example.test', 'password': 'long enough password'}
        pending = pool.submit(client.post, '/api/auth/login', json=body)
        try:
            assert entered.wait(5)
            blocked = client.post('/api/auth/login', json=body)
            assert blocked.status_code == 429
            assert blocked.headers['retry-after'] == '2'
        finally:
            release.set()
        assert pending.result(timeout=5).status_code == 401
        assert client.post('/api/auth/login', json=body).status_code == 401
