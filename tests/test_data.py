"""Database, security, report and history tests."""

import pytest

from database import db
from models.report import build_report, overall_summary
from utils import security
from utils.history import compare, to_frame


def test_hash_and_verify():
    h = security.hash_password("s3cretpass")
    assert h.startswith("pbkdf2_sha256$")
    assert security.verify_password("s3cretpass", h)
    assert not security.verify_password("wrong", h)
    assert not security.verify_password("x", "garbage")


def test_validators():
    assert security.validate_username("ok_user") is None
    assert security.validate_username("a") is not None
    assert security.validate_password("short1") is not None
    assert security.validate_password("onlyletters") is not None
    assert security.validate_password("letters123") is None


def test_user_lifecycle_and_sessions(tmp_path):
    path = tmp_path / "t.db"
    uid = db.create_user("alice", "Alice", "password123", db_path=path)
    with pytest.raises(db.UserExistsError):
        db.create_user("ALICE", "Dup", "password123", db_path=path)  # case-insensitive
    assert db.authenticate("alice", "password123", db_path=path)["id"] == uid
    assert db.authenticate("alice", "nope", db_path=path) is None

    results = {"visual_acuity": {"right": {"logmar": 0.1}}, "contrast": {}}
    sid = db.save_session(uid, results, "summary", db_path=path)
    sessions = db.list_sessions(uid, db_path=path)
    assert len(sessions) == 1 and sessions[0]["id"] == sid
    assert sessions[0]["results"] == {"visual_acuity": {"right": {"logmar": 0.1}}}  # empty results skipped

    db.save_session(uid, results, "second", db_path=path)
    db.delete_session(uid, sid, db_path=path)
    assert len(db.list_sessions(uid, db_path=path)) == 1

    # Another user cannot delete someone else's session
    other = db.create_user("bob", "", "password123", db_path=path)
    remaining = db.list_sessions(uid, db_path=path)[0]["id"]
    db.delete_session(other, remaining, db_path=path)
    assert len(db.list_sessions(uid, db_path=path)) == 1

    db.delete_user(uid, db_path=path)
    assert db.authenticate("alice", "password123", db_path=path) is None
    with db.connect(path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM screening_sessions WHERE user_id=?", (uid,)).fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM test_results").fetchone()[0] == 0


def test_sql_injection_is_harmless(tmp_path):
    path = tmp_path / "inj.db"
    db.create_user("carol", "C", "password123", db_path=path)
    assert db.authenticate("carol' OR '1'='1", "x", db_path=path) is None


SAMPLE = {
    "visual_acuity": {
        "right": {"logmar": 0.0, "snellen_metric": "6/6", "snellen_imperial": "20/20", "category": "Within typical range",
                  "distance_m": 3.0, "correction": "No correction"},
        "left": {"logmar": 0.4, "snellen_metric": "6/15", "snellen_imperial": "20/50", "category": "Mild visual impairment range",
                 "distance_m": 3.0, "correction": "No correction"},
    },
    "colour_vision": {"status": "no_difficulty_detected", "summary": "ok", "red_green_correct": 4, "red_green_total": 4,
                      "blue_yellow_correct": 2, "blue_yellow_total": 2, "control_correct": True},
}


def test_report_levels_and_no_score():
    sections = build_report(SAMPLE)
    va = next(s for s in sections if s["key"] == "visual_acuity")
    assert va["level"] == "prompt"
    assert "differ by two lines" in va["result"]
    for s in sections:
        assert {"tested", "result", "limitations", "next_step"} <= s.keys()
    level, text = overall_summary(sections)
    assert level == "prompt" and "score" not in text.lower()


def test_empty_report():
    assert overall_summary([])[0] == "info"


def test_history_frame_and_compare():
    a = {"id": "a", "created_at": "2026-01-01T10:00:00+00:00", "summary": "x", "results": SAMPLE}
    later = {**SAMPLE, "visual_acuity": {"right": {"logmar": -0.1}, "left": {"logmar": 0.5}}}
    b = {"id": "b", "created_at": "2026-02-01T10:00:00+00:00", "summary": "y", "results": later}
    df = to_frame([b, a])
    assert list(df["id"]) == ["a", "b"]  # sorted by date
    cmp = compare(a, b)
    right = cmp[cmp["Measure"].str.contains("right")].iloc[0]
    assert right["Change"].startswith("better")
    left = cmp[cmp["Measure"].str.contains("left")].iloc[0]
    assert left["Change"].startswith("worse")


def test_recovery_password_and_prefs(tmp_path):
    from utils.security import new_recovery_code

    path = tmp_path / "acct.db"
    code = new_recovery_code()
    uid = db.create_user("dana", "Dana", "password123", db_path=path, email="d@example.com", recovery_code=code)
    assert db.get_user(uid, db_path=path)["has_recovery"]
    assert not db.reset_password_with_code("dana", "WRONG-CODE-0000", "newpass123", db_path=path)
    assert db.reset_password_with_code("dana", code.lower(), "newpass123", db_path=path)  # case-insensitive
    assert db.authenticate("dana", "newpass123", db_path=path)
    assert not db.reset_password_with_code("dana", code, "again12345", db_path=path)  # one-time use
    assert not db.change_password(uid, "bad", "x1234567", db_path=path)
    assert db.change_password(uid, "newpass123", "final1234", db_path=path)
    db.update_prefs(uid, {"break_minutes": 10}, db_path=path)
    db.update_profile(uid, "Dana L", "dana@example.com", db_path=path)
    u = db.get_user(uid, db_path=path)
    assert u["prefs"]["break_minutes"] == 10 and u["display_name"] == "Dana L"


def test_contact_message_and_migration(tmp_path):
    import sqlite3

    path = tmp_path / "old.db"
    # A database created by v1.0 (without the new user columns) is migrated automatically.
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE users (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT NOT NULL UNIQUE COLLATE NOCASE,"
                " display_name TEXT NOT NULL, password_hash TEXT NOT NULL, consent_at TEXT NOT NULL, created_at TEXT NOT NULL)")
    con.commit()
    con.close()
    db.init_db(path)
    uid = db.create_user("eve", "Eve", "password123", db_path=path)
    assert db.get_user(uid, db_path=path)["email"] == ""
    ref = db.save_message("Eve", "eve@example.com", "Feedback", "Great screening tool!", uid, db_path=path)
    assert ref == 1
