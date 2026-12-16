"""Password and session primitives for demonstration accounts.

An accepted email address is an account identifier, not verified school identity.
Password parameters follow OWASP's 32 MiB scrypt configuration:
https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html
"""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets


class InvalidInput(ValueError):
    """An account input does not meet the application's requirements."""


_LOCAL_PART = re.compile(r"[A-Za-z0-9!#$%&'*+/=?^_`{|}~.-]+", re.ASCII)
_DOMAIN_LABEL = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?", re.ASCII)
_SCRYPT_N = 2**15
_SCRYPT_R = 8
_SCRYPT_P = 3
_SALT_BYTES = 16
_DIGEST_BYTES = 32
_MAX_SCRYPT_MEMORY = 64 * 1024 * 1024
_HASH_PREFIX = f"scrypt${_SCRYPT_N}${_SCRYPT_R}${_SCRYPT_P}"


def normalize_email(value: str) -> str:
    """Normalize a conventional ASCII email without claiming ownership verification."""
    if not isinstance(value, str) or len(value) > 320:
        raise InvalidInput("Enter a valid email address of at most 254 characters.")
    if any(ord(character) < 32 or ord(character) == 127 for character in value):
        raise InvalidInput("Enter a valid email address.")
    email = value.strip().lower()
    if len(email) > 254 or not email.isascii() or email.count("@") != 1:
        raise InvalidInput("Enter a valid email address of at most 254 characters.")
    local, domain = email.split("@")
    if (
        not 1 <= len(local) <= 64
        or not _LOCAL_PART.fullmatch(local)
        or local.startswith(".")
        or local.endswith(".")
        or ".." in local
        or "." not in domain
        or any(not _DOMAIN_LABEL.fullmatch(label) for label in domain.split("."))
    ):
        raise InvalidInput("Enter a valid email address.")
    return email


def _password_bytes(password: str) -> bytes:
    if not isinstance(password, str) or not 12 <= len(password) <= 128:
        raise InvalidInput("Password must contain between 12 and 128 characters.")
    try:
        return password.encode("utf-8")
    except UnicodeError as error:
        raise InvalidInput("Password contains invalid text.") from error


def _derive_password(password: bytes, salt: bytes) -> bytes:
    return hashlib.scrypt(
        password,
        salt=salt,
        n=_SCRYPT_N,
        r=_SCRYPT_R,
        p=_SCRYPT_P,
        dklen=_DIGEST_BYTES,
        maxmem=_MAX_SCRYPT_MEMORY,
    )


def hash_password(password: str) -> str:
    """Hash a 12–128 character password, raising InvalidInput for bad input."""
    password_bytes = _password_bytes(password)
    salt = secrets.token_bytes(_SALT_BYTES)
    digest = _derive_password(password_bytes, salt)
    return f"{_HASH_PREFIX}${salt.hex()}${digest.hex()}"


def verify_password(password: str, encoded: str) -> bool:
    """Verify an encoded password; malformed or unsupported hashes return False.

    Only this application's fixed parameter set is accepted, so a modified stored
    hash cannot request unbounded scrypt work or silently reduce its strength.
    """
    if not isinstance(encoded, str) or len(encoded) > 256:
        return False
    fields = encoded.split("$")
    if len(fields) != 6 or "$".join(fields[:4]) != _HASH_PREFIX:
        return False
    salt_hex, digest_hex = fields[4:]
    if not re.fullmatch(r"[0-9a-f]{32}", salt_hex) or not re.fullmatch(r"[0-9a-f]{64}", digest_hex):
        return False
    try:
        password_bytes = _password_bytes(password)
    except InvalidInput:
        return False
    actual = _derive_password(password_bytes, bytes.fromhex(salt_hex))
    return hmac.compare_digest(actual, bytes.fromhex(digest_hex))


def new_session() -> tuple[str, str]:
    """Return independent opaque session and CSRF tokens with 256 bits each."""
    return secrets.token_urlsafe(32), secrets.token_urlsafe(32)


def token_digest(token: str) -> str:
    """Return the SHA-256 digest to persist instead of the raw session token."""
    if not isinstance(token, str):
        raise InvalidInput("Session token must be text.")
    try:
        return hashlib.sha256(token.encode("utf-8")).hexdigest()
    except UnicodeError as error:
        raise InvalidInput("Session token contains invalid text.") from error


def require_csrf(provided: str | None, expected: str) -> bool:
    """Check nonempty bounded tokens using a timing-safe digest comparison."""
    if (
        not isinstance(provided, str)
        or not isinstance(expected, str)
        or not 1 <= len(provided) <= 1024
        or not 1 <= len(expected) <= 1024
        or not provided.isascii()
        or not expected.isascii()
    ):
        return False
    return hmac.compare_digest(provided, expected)
