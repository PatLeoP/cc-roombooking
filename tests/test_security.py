import hashlib

import pytest

from booking_app.security import (
    InvalidInput,
    hash_password,
    new_session,
    normalize_email,
    require_csrf,
    token_digest,
    verify_password,
)


@pytest.mark.parametrize(
    ("supplied", "expected"),
    [
        ("  Student.Name+study@EXAMPLE.COM  ", "student.name+study@example.com"),
        ("student@demo.invalid", "student@demo.invalid"),
        ("reader@campus-library.example", "reader@campus-library.example"),
    ],
)
def test_normalize_email(supplied, expected):
    assert normalize_email(supplied) == expected


@pytest.mark.parametrize(
    "email",
    [
        "",
        "missing-domain@",
        "@example.com",
        "student@example",
        "student@@example.com",
        ".student@example.com",
        "student.@example.com",
        "student..name@example.com",
        "student name@example.com",
        "student@-example.com",
        "student@example-.com",
        "student@example..com",
        "student@" + "a" * 64 + ".example",
        "a" * 65 + "@example.com",
        "a@" + ".".join(["b" * 63] * 4) + ".com",
        "student\n@example.com",
        "student@example.com\r\n",
        "student\x00@example.com",
        "élève@example.com",
        None,
    ],
)
def test_invalid_email_is_rejected(email):
    with pytest.raises(InvalidInput):
        normalize_email(email)


@pytest.fixture(scope="module")
def password_record():
    return hash_password("a long demo passphrase")


def test_password_round_trip_and_wrong_password(password_record):
    assert verify_password("a long demo passphrase", password_record)
    assert not verify_password("a wrong demo passphrase", password_record)


def test_password_hashes_use_fresh_salts(password_record):
    second = hash_password("a long demo passphrase")
    assert second != password_record
    assert second.split("$")[-2] != password_record.split("$")[-2]
    assert "a long demo passphrase" not in password_record
    assert verify_password("a long demo passphrase", second)


@pytest.mark.parametrize("password", ["x" * 12, "x" * 128, "contraseña larga de prueba"])
def test_password_length_boundaries_and_unicode(password):
    assert verify_password(password, hash_password(password))


def test_password_whitespace_is_not_removed():
    password = "  a long passphrase  "
    encoded = hash_password(password)
    assert verify_password(password, encoded)
    assert not verify_password(password.strip(), encoded)


@pytest.mark.parametrize("password", ["", "x" * 11, "x" * 129, None, "x" * 12 + "\ud800"])
def test_invalid_passwords_fail_cleanly(password, password_record):
    with pytest.raises(InvalidInput):
        hash_password(password)
    assert not verify_password(password, password_record)


@pytest.mark.parametrize(
    "encoded",
    [
        None,
        "",
        "not-a-password-hash",
        "scrypt$32768$8$3",
        "scrypt$32768$8$3$" + "0" * 32 + "$" + "0" * 63,
        "scrypt$32768$8$3$" + "0" * 31 + "$" + "0" * 64,
        "scrypt$32768$8$3$" + "z" * 32 + "$" + "0" * 64,
        "scrypt$32768$8$3$" + "0" * 32 + "$" + "z" * 64,
        "scrypt$1073741824$8$3$" + "0" * 32 + "$" + "0" * 64,
        "scrypt$2$8$3$" + "0" * 32 + "$" + "0" * 64,
        "scrypt$32768$8$1$" + "0" * 32 + "$" + "0" * 64,
        "scrypt$" + "0" * 1000,
    ],
)
def test_malformed_or_unsupported_hash_is_rejected(encoded):
    assert not verify_password("a long demo passphrase", encoded)


def test_tampered_digest_is_rejected(password_record):
    last = "0" if password_record[-1] != "0" else "1"
    assert not verify_password("a long demo passphrase", password_record[:-1] + last)


def test_session_tokens_are_independent_and_unique():
    sessions = [new_session() for _ in range(12)]
    values = [token for pair in sessions for token in pair]
    assert len(set(values)) == len(values)
    assert all(len(token) >= 43 and token.isascii() for token in values)
    assert all(raw != csrf for raw, csrf in sessions)


def test_session_digest_is_stable_and_contains_no_raw_token():
    raw, _ = new_session()
    assert token_digest(raw) == hashlib.sha256(raw.encode()).hexdigest()
    assert len(token_digest(raw)) == 64
    assert token_digest(raw) != raw
    assert token_digest(raw + "x") != token_digest(raw)


def test_csrf_matches_without_normalizing_tokens():
    _, token = new_session()
    assert require_csrf(token, token)
    assert not require_csrf(token + " ", token)
    assert not require_csrf(token[:-1], token)
    different = ("a" if token[0] != "a" else "b") + token[1:]
    assert not require_csrf(different, token)


@pytest.mark.parametrize(
    ("provided", "expected"),
    [(None, "token"), ("", ""), ("token", ""), ("", "token"), ("é", "é"), ("x" * 1025, "x" * 1025)],
)
def test_invalid_csrf_tokens_fail_cleanly(provided, expected):
    assert not require_csrf(provided, expected)
