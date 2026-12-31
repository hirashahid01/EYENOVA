"""Password hashing (PBKDF2-HMAC-SHA256, standard library only)."""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets

from config.settings import MIN_PASSWORD_LENGTH, PBKDF2_ITERATIONS

USERNAME_RE = re.compile(r"^[A-Za-z0-9_.-]{3,32}$")


def hash_password(password: str, *, salt: bytes | None = None, iterations: int | None = None) -> str:
    """Return ``pbkdf2_sha256$<iterations>$<salt hex>$<hash hex>``."""
    iterations = iterations or PBKDF2_ITERATIONS
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return f"pbkdf2_sha256${iterations}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algo, iterations, salt_hex, hash_hex = stored.split("$")
    except ValueError:
        return False
    if algo != "pbkdf2_sha256":
        return False
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), int(iterations))
    return hmac.compare_digest(digest.hex(), hash_hex)


def validate_username(username: str) -> str | None:
    """Return an error message or None."""
    if not USERNAME_RE.match(username or ""):
        return "Username must be 3-32 characters: letters, numbers, dot, dash or underscore."
    return None


def validate_password(password: str) -> str | None:
    if len(password or "") < MIN_PASSWORD_LENGTH:
        return f"Password must be at least {MIN_PASSWORD_LENGTH} characters."
    if password.isdigit() or password.isalpha():
        return "Use a mix of letters and numbers (or symbols)."
    return None


EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def validate_email(email: str) -> str | None:
    if not EMAIL_RE.match((email or "").strip()):
        return "Enter a valid email address."
    return None


def new_recovery_code() -> str:
    """Human-friendly one-time recovery code, e.g. 7KQ2-M9XD-4TPA."""
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    raw = "".join(secrets.choice(alphabet) for _ in range(12))
    return "-".join(raw[i:i + 4] for i in range(0, 12, 4))
