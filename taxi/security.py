"""Password hashing helpers.

Passwords are never stored in plain text.  Each password is hashed with
PBKDF2-HMAC-SHA256 and a unique random salt.  The stored format is:

    pbkdf2_sha256$<iterations>$<salt-hex>$<digest-hex>
"""

from __future__ import annotations

import hashlib
import hmac
import secrets

ALGORITHM = "pbkdf2_sha256"
ITERATIONS = 120_000
SALT_BYTES = 16


def hash_password(password: str, *, iterations: int = ITERATIONS) -> str:
    """Hash a plain-text password with a new random salt."""

    if not isinstance(password, str) or not password:
        raise ValueError("A non-empty password is required.")
    if iterations < 1:
        raise ValueError("iterations must be positive.")

    salt = secrets.token_hex(SALT_BYTES)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        bytes.fromhex(salt),
        iterations,
    )
    return f"{ALGORITHM}${iterations}${salt}${digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Return True only when the password matches the stored hash."""

    if not isinstance(password, str) or not isinstance(stored_hash, str):
        return False
    try:
        algorithm, iteration_text, salt, expected_hex = stored_hash.split("$", 3)
        if algorithm != ALGORITHM:
            return False
        iterations = int(iteration_text)
        if iterations < 1:
            return False
        expected = bytes.fromhex(expected_hex)
        salt_bytes = bytes.fromhex(salt)
    except (ValueError, TypeError):
        return False

    actual = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt_bytes,
        iterations,
    )
    return hmac.compare_digest(actual, expected)
