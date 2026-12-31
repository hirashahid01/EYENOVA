"""SQLite persistence: accounts, screening history, patient records, staff, audit log, validation study.

Security properties
* All queries are parameterised.
* Personal health data (patient record payloads and names, saved test results, contact messages) is
  encrypted at rest with utils.crypto (Fernet). Legacy plaintext rows are migrated by ``migrate_encryption``.
* Passwords and recovery codes are PBKDF2-SHA256 hashes. Accounts lock for 15 minutes after 5 failed logins.
* Staff actions on patient data are written to an append-only audit log.

Each call opens a short-lived connection — the safest pattern for SQLite under Streamlit's threads.
"""

from __future__ import annotations

import json
import sqlite3
import tempfile
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Iterator

from config.settings import DB_PATH
from utils.crypto import decrypt, encrypt, is_encrypted
from utils.security import hash_password, verify_password

MAX_FAILED_LOGINS = 5
LOCK_MINUTES = 15
STAFF_ROLES = ("admin", "clinician")

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT    NOT NULL UNIQUE COLLATE NOCASE,
    display_name  TEXT    NOT NULL,
    password_hash TEXT    NOT NULL,
    consent_at    TEXT    NOT NULL,
    created_at    TEXT    NOT NULL
);
CREATE TABLE IF NOT EXISTS screening_sessions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at  TEXT    NOT NULL,
    summary     TEXT    NOT NULL,
    notes       TEXT
);
CREATE TABLE IF NOT EXISTS test_results (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id  INTEGER NOT NULL REFERENCES screening_sessions(id) ON DELETE CASCADE,
    test_type   TEXT    NOT NULL,
    result_json TEXT    NOT NULL
);
CREATE TABLE IF NOT EXISTS contact_messages (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT    NOT NULL,
    email       TEXT    NOT NULL,
    subject     TEXT    NOT NULL,
    message     TEXT    NOT NULL,
    user_id     INTEGER,
    created_at  TEXT    NOT NULL
);
CREATE TABLE IF NOT EXISTS test_rotation (
    test_type   TEXT PRIMARY KEY,
    counter     INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS patient_records (
    session_id   TEXT PRIMARY KEY,
    record_no    INTEGER NOT NULL,
    patient_id   TEXT,
    patient_name TEXT,
    created_at   TEXT NOT NULL,
    updated_at   TEXT NOT NULL,
    summary      TEXT,
    payload      TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS app_settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS staff (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT    NOT NULL UNIQUE COLLATE NOCASE,
    display_name  TEXT    NOT NULL,
    role          TEXT    NOT NULL,
    password_hash TEXT    NOT NULL,
    active        INTEGER NOT NULL DEFAULT 1,
    failed_logins INTEGER NOT NULL DEFAULT 0,
    locked_until  TEXT,
    last_login    TEXT,
    created_at    TEXT    NOT NULL
);
CREATE TABLE IF NOT EXISTS audit_log (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    at      TEXT NOT NULL,
    actor   TEXT NOT NULL,
    action  TEXT NOT NULL,
    target  TEXT,
    detail  TEXT
);
CREATE TABLE IF NOT EXISTS validation_entries (
    session_id   TEXT PRIMARY KEY,
    clinician    TEXT NOT NULL,
    created_at   TEXT NOT NULL,
    reference    TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_sessions_user ON screening_sessions(user_id, created_at);
CREATE INDEX IF NOT EXISTS idx_results_session ON test_results(session_id);
CREATE INDEX IF NOT EXISTS idx_audit_at ON audit_log(at);
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@contextmanager
def connect(db_path: Path | str | None = None) -> Iterator[sqlite3.Connection]:
    path = Path(db_path or DB_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


# Columns added after v1.0; added to existing databases automatically.
_MIGRATIONS = {
    "users": {"recovery_hash": "TEXT", "email": "TEXT", "prefs": "TEXT", "failed_logins": "INTEGER DEFAULT 0",
              "locked_until": "TEXT"},
}


def init_db(db_path: Path | str | None = None) -> None:
    with connect(db_path) as conn:
        conn.executescript(SCHEMA)
        for table, cols in _MIGRATIONS.items():
            have = {r["name"] for r in conn.execute(f"PRAGMA table_info({table})")}
            for col, typ in cols.items():
                if col not in have:
                    conn.execute(f"ALTER TABLE {table} ADD COLUMN {col} {typ}")
        # v1 single staff password -> admin staff account (same password)
        old = conn.execute("SELECT value FROM app_settings WHERE key='staff_password'").fetchone()
        if old and not conn.execute("SELECT 1 FROM staff LIMIT 1").fetchone():
            conn.execute("INSERT INTO staff (username, display_name, role, password_hash, created_at) "
                         "VALUES ('admin','Administrator','admin',?,?)", (old["value"], _now()))


def migrate_encryption(db_path=None) -> int:
    """Encrypt any legacy plaintext personal data in place. Returns the number of rows changed."""
    init_db(db_path)
    changed = 0
    with connect(db_path) as conn:
        for r in conn.execute("SELECT session_id, patient_name, payload FROM patient_records").fetchall():
            if not is_encrypted(r["payload"]) or (r["patient_name"] and not is_encrypted(r["patient_name"])):
                conn.execute("UPDATE patient_records SET payload=?, patient_name=? WHERE session_id=?",
                             (encrypt(r["payload"]), encrypt(r["patient_name"]) if r["patient_name"] else None,
                              r["session_id"]))
                changed += 1
        for r in conn.execute("SELECT id, result_json FROM test_results").fetchall():
            if not is_encrypted(r["result_json"]):
                conn.execute("UPDATE test_results SET result_json=? WHERE id=?", (encrypt(r["result_json"]), r["id"]))
                changed += 1
        for r in conn.execute("SELECT id, name, email, message FROM contact_messages").fetchall():
            if not is_encrypted(r["message"]):
                conn.execute("UPDATE contact_messages SET name=?, email=?, message=? WHERE id=?",
                             (encrypt(r["name"]), encrypt(r["email"]), encrypt(r["message"]), r["id"]))
                changed += 1
    return changed


# --- audit log ---------------------------------------------------------------------------------
def audit(actor: str, action: str, target: str = "", detail: str = "", db_path=None) -> None:
    """Append an audit entry (who did what to which record). Never stores health data itself."""
    init_db(db_path)
    with connect(db_path) as conn:
        conn.execute("INSERT INTO audit_log (at, actor, action, target, detail) VALUES (?,?,?,?,?)",
                     (_now(), actor, action, target, detail))


def list_audit(limit: int = 500, db_path=None) -> list[dict]:
    init_db(db_path)
    with connect(db_path) as conn:
        rows = conn.execute("SELECT * FROM audit_log ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in rows]


# --- lockout helpers -----------------------------------------------------------------------------
def _is_locked(row) -> bool:
    lu = row["locked_until"] if "locked_until" in row.keys() else None
    return bool(lu) and datetime.fromisoformat(lu) > datetime.now(timezone.utc)


def _register_failure(conn, table: str, row_id: int, failed: int) -> None:
    failed += 1
    lock = (datetime.now(timezone.utc) + timedelta(minutes=LOCK_MINUTES)).isoformat(timespec="seconds") \
        if failed >= MAX_FAILED_LOGINS else None
    conn.execute(f"UPDATE {table} SET failed_logins=?, locked_until=? WHERE id=?",
                 (0 if lock else failed, lock, row_id))


# --- users -------------------------------------------------------------------
class UserExistsError(Exception):
    pass


class AccountLockedError(Exception):
    pass


def create_user(username: str, display_name: str, password: str, db_path=None, *, email: str = "",
                recovery_code: str | None = None) -> int:
    init_db(db_path)
    try:
        with connect(db_path) as conn:
            cur = conn.execute(
                "INSERT INTO users (username, display_name, password_hash, consent_at, created_at, email, recovery_hash)"
                " VALUES (?,?,?,?,?,?,?)",
                (username.strip(), display_name.strip() or username.strip(), hash_password(password), _now(), _now(),
                 email.strip(), hash_password(recovery_code) if recovery_code else None),
            )
            return int(cur.lastrowid)
    except sqlite3.IntegrityError as exc:
        raise UserExistsError(username) from exc


def authenticate(username: str, password: str, db_path=None) -> dict | None:
    """Check a patient login. Raises AccountLockedError while the account is locked."""
    init_db(db_path)
    with connect(db_path) as conn:
        row = conn.execute("SELECT * FROM users WHERE username = ?", (username.strip(),)).fetchone()
        if not row:
            return None
        if _is_locked(row):
            raise AccountLockedError(username)
        if verify_password(password, row["password_hash"]):
            conn.execute("UPDATE users SET failed_logins=0, locked_until=NULL WHERE id=?", (row["id"],))
            return {"id": row["id"], "username": row["username"], "display_name": row["display_name"]}
        _register_failure(conn, "users", row["id"], row["failed_logins"] or 0)
    return None


def delete_user(user_id: int, db_path=None) -> None:
    """Delete the account and, via ON DELETE CASCADE, all of its results."""
    with connect(db_path) as conn:
        conn.execute("DELETE FROM users WHERE id = ?", (user_id,))


# --- screening history ---------------------------------------------------------
def save_session(user_id: int, results: dict, summary: str, notes: str = "", db_path=None) -> int:
    init_db(db_path)
    with connect(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO screening_sessions (user_id, created_at, summary, notes) VALUES (?,?,?,?)",
            (user_id, _now(), summary, notes),
        )
        session_id = int(cur.lastrowid)
        conn.executemany(
            "INSERT INTO test_results (session_id, test_type, result_json) VALUES (?,?,?)",
            [(session_id, t, encrypt(json.dumps(r))) for t, r in results.items() if r],
        )
    return session_id


def list_sessions(user_id: int, db_path=None) -> list[dict]:
    """Sessions (newest first) with their results decoded."""
    init_db(db_path)
    with connect(db_path) as conn:
        sessions = conn.execute(
            "SELECT * FROM screening_sessions WHERE user_id = ? ORDER BY created_at DESC, id DESC", (user_id,)
        ).fetchall()
        out = []
        for s in sessions:
            rows = conn.execute(
                "SELECT test_type, result_json FROM test_results WHERE session_id = ?", (s["id"],)
            ).fetchall()
            out.append(
                {
                    "id": s["id"],
                    "created_at": s["created_at"],
                    "summary": s["summary"],
                    "notes": s["notes"],
                    "results": {r["test_type"]: json.loads(decrypt(r["result_json"])) for r in rows},
                    "source": "account",
                }
            )
    return out


def delete_session(user_id: int, session_id: int, db_path=None) -> None:
    with connect(db_path) as conn:
        conn.execute("DELETE FROM screening_sessions WHERE id = ? AND user_id = ?", (session_id, user_id))


def delete_all_sessions(user_id: int, db_path=None) -> None:
    with connect(db_path) as conn:
        conn.execute("DELETE FROM screening_sessions WHERE user_id = ?", (user_id,))


# --- account management -------------------------------------------------------------
def get_user(user_id: int, db_path=None) -> dict | None:
    init_db(db_path)
    with connect(db_path) as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if not row:
        return None
    return {"id": row["id"], "username": row["username"], "display_name": row["display_name"],
            "email": row["email"] or "", "created_at": row["created_at"], "consent_at": row["consent_at"],
            "prefs": json.loads(row["prefs"]) if row["prefs"] else {}, "has_recovery": bool(row["recovery_hash"])}


def update_profile(user_id: int, display_name: str, email: str, db_path=None) -> None:
    with connect(db_path) as conn:
        conn.execute("UPDATE users SET display_name = ?, email = ? WHERE id = ?",
                     (display_name.strip(), email.strip(), user_id))


def update_prefs(user_id: int, prefs: dict, db_path=None) -> None:
    with connect(db_path) as conn:
        conn.execute("UPDATE users SET prefs = ? WHERE id = ?", (json.dumps(prefs), user_id))


def change_password(user_id: int, current: str, new: str, db_path=None) -> bool:
    with connect(db_path) as conn:
        row = conn.execute("SELECT password_hash FROM users WHERE id = ?", (user_id,)).fetchone()
        if not row or not verify_password(current, row["password_hash"]):
            return False
        conn.execute("UPDATE users SET password_hash = ? WHERE id = ?", (hash_password(new), user_id))
    return True


def set_recovery_code(user_id: int, code: str, db_path=None) -> None:
    with connect(db_path) as conn:
        conn.execute("UPDATE users SET recovery_hash = ? WHERE id = ?", (hash_password(code), user_id))


def reset_password_with_code(username: str, code: str, new_password: str, db_path=None) -> bool:
    """Password recovery without email: verify the one-time recovery code shown at registration."""
    init_db(db_path)
    with connect(db_path) as conn:
        row = conn.execute("SELECT id, recovery_hash FROM users WHERE username = ?", (username.strip(),)).fetchone()
        if not row or not row["recovery_hash"] or not verify_password(code.strip().upper(), row["recovery_hash"]):
            return False
        conn.execute("UPDATE users SET password_hash = ?, recovery_hash = NULL, failed_logins = 0, locked_until = NULL "
                     "WHERE id = ?", (hash_password(new_password), row["id"]))
    return True


# --- contact messages -------------------------------------------------------------------------
def save_message(name: str, email: str, subject: str, message: str, user_id: int | None = None, db_path=None) -> int:
    init_db(db_path)
    with connect(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO contact_messages (name, email, subject, message, user_id, created_at) VALUES (?,?,?,?,?,?)",
            (encrypt(name.strip()), encrypt(email.strip()), subject.strip(), encrypt(message.strip()), user_id, _now()),
        )
        return int(cur.lastrowid)


def list_messages(db_path=None) -> list[dict]:
    init_db(db_path)
    with connect(db_path) as conn:
        rows = conn.execute("SELECT * FROM contact_messages ORDER BY id DESC").fetchall()
    return [{**dict(r), "name": decrypt(r["name"]), "email": decrypt(r["email"]), "message": decrypt(r["message"])}
            for r in rows]


# --- question rotation -------------------------------------------------------------------
ROTATION_SIZE = 25


def next_variant(test_type: str, db_path=None) -> int:
    """Return the next question-set number (0-24) for a test type.

    Each new test takes the next set, so no question set repeats until all 25 have been used.
    """
    init_db(db_path)
    with connect(db_path) as conn:
        conn.execute("INSERT OR IGNORE INTO test_rotation (test_type, counter) VALUES (?, 0)", (test_type,))
        row = conn.execute("SELECT counter FROM test_rotation WHERE test_type = ?", (test_type,)).fetchone()
        conn.execute("UPDATE test_rotation SET counter = counter + 1 WHERE test_type = ?", (test_type,))
    return int(row["counter"]) % ROTATION_SIZE


# --- patient records (all visitors) -------------------------------------------------------
def upsert_record(session_id: str, payload: dict, db_path=None) -> int:
    """Create or update the patient record for one screening session. Returns the record number."""
    init_db(db_path)
    patient = (payload.get("results") or {}).get("patient") or {}
    name = encrypt(patient.get("full_name")) if patient.get("full_name") else None
    body = encrypt(json.dumps(payload))
    with connect(db_path) as conn:
        row = conn.execute("SELECT record_no FROM patient_records WHERE session_id = ?", (session_id,)).fetchone()
        if row:
            conn.execute(
                "UPDATE patient_records SET patient_id=?, patient_name=?, updated_at=?, summary=?, payload=? "
                "WHERE session_id=?",
                (patient.get("patient_id"), name, _now(), payload.get("summary"), body, session_id),
            )
            return int(row["record_no"])
        nxt = conn.execute("SELECT COALESCE(MAX(record_no), 0) + 1 FROM patient_records").fetchone()[0]
        conn.execute(
            "INSERT INTO patient_records (session_id, record_no, patient_id, patient_name, created_at, updated_at, "
            "summary, payload) VALUES (?,?,?,?,?,?,?,?)",
            (session_id, nxt, patient.get("patient_id"), name, _now(), _now(), payload.get("summary"), body),
        )
        return int(nxt)


def list_records(db_path=None) -> list[dict]:
    init_db(db_path)
    with connect(db_path) as conn:
        rows = conn.execute("SELECT * FROM patient_records ORDER BY created_at DESC, record_no DESC").fetchall()
    return [{**dict(r), "patient_name": decrypt(r["patient_name"]), "payload": json.loads(decrypt(r["payload"]))}
            for r in rows]


def delete_record(session_id: str, db_path=None) -> None:
    with connect(db_path) as conn:
        conn.execute("DELETE FROM patient_records WHERE session_id = ?", (session_id,))
        conn.execute("DELETE FROM validation_entries WHERE session_id = ?", (session_id,))


def purge_older_than(days: int, db_path=None) -> int:
    """Data retention: delete patient records (and their validation entries) older than ``days``."""
    if days <= 0:
        return 0
    init_db(db_path)
    cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat(timespec="seconds")
    with connect(db_path) as conn:
        ids = [r["session_id"] for r in conn.execute(
            "SELECT session_id FROM patient_records WHERE created_at < ?", (cutoff,)).fetchall()]
        conn.executemany("DELETE FROM validation_entries WHERE session_id = ?", [(i,) for i in ids])
        conn.execute("DELETE FROM patient_records WHERE created_at < ?", (cutoff,))
    return len(ids)


# --- settings ---------------------------------------------------------------------------
def get_setting(key: str, db_path=None) -> str | None:
    init_db(db_path)
    with connect(db_path) as conn:
        row = conn.execute("SELECT value FROM app_settings WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else None


def set_setting(key: str, value: str, db_path=None) -> None:
    init_db(db_path)
    with connect(db_path) as conn:
        conn.execute("INSERT OR REPLACE INTO app_settings (key, value) VALUES (?, ?)", (key, value))


# --- staff accounts (roles: admin, clinician) -------------------------------------------------
class StaffLockedError(Exception):
    pass


def staff_count(db_path=None) -> int:
    init_db(db_path)
    with connect(db_path) as conn:
        return conn.execute("SELECT COUNT(*) FROM staff").fetchone()[0]


def create_staff(username: str, display_name: str, role: str, password: str, db_path=None) -> int:
    if role not in STAFF_ROLES:
        raise ValueError(f"role must be one of {STAFF_ROLES}")
    init_db(db_path)
    try:
        with connect(db_path) as conn:
            cur = conn.execute(
                "INSERT INTO staff (username, display_name, role, password_hash, created_at) VALUES (?,?,?,?,?)",
                (username.strip(), display_name.strip() or username.strip(), role, hash_password(password), _now()))
            return int(cur.lastrowid)
    except sqlite3.IntegrityError as exc:
        raise UserExistsError(username) from exc


def bootstrap_admin(username: str, password: str, db_path=None) -> bool:
    """Create the administrator from deployment secrets when no staff account exists yet.

    Used on hosted deployments, where the database can be reset on restart: the admin is re-created at
    every start, so the open "create first administrator" form is never offered to the public.
    """
    if not username or not password or staff_count(db_path) > 0:
        return False
    create_staff(username, "Administrator", "admin", password, db_path)
    audit("system", "staff_created", username, "administrator from deployment secrets", db_path)
    return True


def authenticate_staff(username: str, password: str, db_path=None) -> dict | None:
    init_db(db_path)
    with connect(db_path) as conn:
        row = conn.execute("SELECT * FROM staff WHERE username = ?", (username.strip(),)).fetchone()
        if not row or not row["active"]:
            return None
        if _is_locked(row):
            raise StaffLockedError(username)
        if verify_password(password, row["password_hash"]):
            conn.execute("UPDATE staff SET failed_logins=0, locked_until=NULL, last_login=? WHERE id=?",
                         (_now(), row["id"]))
            return {"id": row["id"], "username": row["username"], "display_name": row["display_name"],
                    "role": row["role"]}
        _register_failure(conn, "staff", row["id"], row["failed_logins"] or 0)
    return None


def list_staff(db_path=None) -> list[dict]:
    init_db(db_path)
    with connect(db_path) as conn:
        rows = conn.execute("SELECT id, username, display_name, role, active, last_login, locked_until, created_at "
                            "FROM staff ORDER BY id").fetchall()
    return [dict(r) for r in rows]


def set_staff_active(staff_id: int, active: bool, db_path=None) -> None:
    with connect(db_path) as conn:
        conn.execute("UPDATE staff SET active=? WHERE id=?", (1 if active else 0, staff_id))


def reset_staff_password(staff_id: int, new_password: str, db_path=None) -> None:
    with connect(db_path) as conn:
        conn.execute("UPDATE staff SET password_hash=?, failed_logins=0, locked_until=NULL WHERE id=?",
                     (hash_password(new_password), staff_id))


# Backwards-compatible single-password API (v1). Now backed by the 'admin' staff account.
def set_staff_password(password: str, db_path=None) -> None:
    init_db(db_path)
    with connect(db_path) as conn:
        row = conn.execute("SELECT id FROM staff WHERE username='admin'").fetchone()
    if row:
        reset_staff_password(row["id"], password, db_path)
    else:
        create_staff("admin", "Administrator", "admin", password, db_path)


def check_staff_password(password: str, db_path=None) -> bool:
    try:
        return authenticate_staff("admin", password, db_path) is not None
    except StaffLockedError:
        return False


# --- clinical validation study --------------------------------------------------------------
def save_validation(session_id: str, clinician: str, reference: dict, db_path=None) -> None:
    init_db(db_path)
    with connect(db_path) as conn:
        conn.execute("INSERT OR REPLACE INTO validation_entries (session_id, clinician, created_at, reference) "
                     "VALUES (?,?,?,?)", (session_id, clinician, _now(), encrypt(json.dumps(reference))))


def list_validation(db_path=None) -> list[dict]:
    init_db(db_path)
    with connect(db_path) as conn:
        rows = conn.execute("SELECT * FROM validation_entries ORDER BY created_at").fetchall()
    return [{**dict(r), "reference": json.loads(decrypt(r["reference"]))} for r in rows]


# --- backup ---------------------------------------------------------------------------------------
def backup_bytes(db_path=None) -> bytes:
    """A consistent copy of the database (SQLite online backup). Encrypted fields stay encrypted."""
    init_db(db_path)
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "backup.db"
        with connect(db_path) as src:
            dst = sqlite3.connect(target)
            src.backup(dst)
            dst.close()
        return target.read_bytes()
