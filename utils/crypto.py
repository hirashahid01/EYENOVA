"""Encryption at rest for personal health data (Fernet: AES-128-CBC + HMAC-SHA256).

Key source, in order:
  1. ``EYENOVA_DATA_KEY`` environment variable (recommended in production / Docker secrets)
  2. a key file (``EYENOVA_KEY_PATH`` or ``data/secret.key``), created automatically on first run

Encrypted values are stored as ``enc:v1:<token>``. Values without that prefix are treated as legacy
plaintext and still readable, so existing databases keep working and are migrated in place.

IMPORTANT: back up the key separately from the database. Without the key, encrypted data cannot be recovered.
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken

from config.settings import DATA_DIR

PREFIX = "enc:v1:"


def key_path() -> Path:
    return Path(os.environ.get("EYENOVA_KEY_PATH", DATA_DIR / "secret.key"))


@lru_cache(maxsize=4)
def _fernet(key_file: str, env_key: str) -> Fernet:
    if env_key:
        return Fernet(env_key.encode())
    path = Path(key_file)
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(Fernet.generate_key())
        try:
            os.chmod(path, 0o600)
        except OSError:  # pragma: no cover - Windows ignores POSIX modes
            pass
    return Fernet(path.read_bytes().strip())


def fernet() -> Fernet:
    return _fernet(str(key_path()), os.environ.get("EYENOVA_DATA_KEY", ""))


def key_source() -> str:
    return "environment variable" if os.environ.get("EYENOVA_DATA_KEY") else f"key file ({key_path()})"


def encrypt(text: str | None) -> str | None:
    if text is None:
        return None
    if text.startswith(PREFIX):
        return text
    return PREFIX + fernet().encrypt(text.encode("utf-8")).decode("ascii")


def decrypt(value: str | None) -> str | None:
    if value is None or not value.startswith(PREFIX):
        return value  # legacy plaintext
    try:
        return fernet().decrypt(value[len(PREFIX):].encode("ascii")).decode("utf-8")
    except InvalidToken as exc:
        raise RuntimeError("Encrypted data cannot be read: the data key is missing or wrong.") from exc


def is_encrypted(value: str | None) -> bool:
    return bool(value) and value.startswith(PREFIX)
