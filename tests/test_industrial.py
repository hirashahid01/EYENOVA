"""Tests for the production features: encryption, lockout, roles, audit, retention, backup, validation, reliability."""

import sqlite3

import pytest

from database import db
from models import validation as val
from models.reliability import assess
from utils import crypto


def test_encryption_roundtrip_and_legacy_plaintext():
    token = crypto.encrypt("secret health data")
    assert token.startswith(crypto.PREFIX) and "secret" not in token
    assert crypto.decrypt(token) == "secret health data"
    assert crypto.decrypt("plain legacy") == "plain legacy"
    assert crypto.encrypt(token) == token  # idempotent


def test_records_are_encrypted_on_disk_and_migrated(tmp_path):
    path = tmp_path / "enc.db"
    db.upsert_record("s1", {"summary": "x", "results": {"patient": {"full_name": "Zara Khan"}}}, db_path=path)
    raw = sqlite3.connect(path).execute("SELECT patient_name, payload FROM patient_records").fetchone()
    assert "Zara" not in raw[0] and "Zara" not in raw[1]
    assert db.list_records(db_path=path)[0]["patient_name"] == "Zara Khan"
    # legacy plaintext row gets encrypted by the migration
    con = sqlite3.connect(path)
    con.execute("INSERT INTO patient_records VALUES ('s2', 2, NULL, 'Old Name', '2020-01-01', '2020-01-01', '', '{}')")
    con.commit(); con.close()
    assert db.migrate_encryption(db_path=path) == 1
    raw2 = sqlite3.connect(path).execute("SELECT patient_name FROM patient_records WHERE session_id='s2'").fetchone()
    assert crypto.is_encrypted(raw2[0])


def test_patient_lockout_after_failed_logins(tmp_path):
    path = tmp_path / "lock.db"
    db.create_user("lee", "Lee", "password123", db_path=path)
    for _ in range(db.MAX_FAILED_LOGINS):
        assert db.authenticate("lee", "wrong", db_path=path) is None
    with pytest.raises(db.AccountLockedError):
        db.authenticate("lee", "password123", db_path=path)


def test_staff_roles_lockout_and_legacy_migration(tmp_path):
    path = tmp_path / "staff.db"
    db.init_db(path)
    db.set_setting("staff_password", __import__("utils.security", fromlist=["x"]).hash_password("oldpass123"), db_path=path)
    con = sqlite3.connect(path); con.execute("DELETE FROM staff"); con.commit(); con.close()
    db.init_db(path)  # v1 single password becomes an 'admin' account
    assert db.authenticate_staff("admin", "oldpass123", db_path=path)["role"] == "admin"
    db.create_staff("nina", "Dr Nina", "clinician", "clinpass123", db_path=path)
    with pytest.raises(ValueError):
        db.create_staff("x", "X", "superuser", "pass12345", db_path=path)
    for _ in range(db.MAX_FAILED_LOGINS):
        db.authenticate_staff("nina", "bad", db_path=path)
    with pytest.raises(db.StaffLockedError):
        db.authenticate_staff("nina", "clinpass123", db_path=path)
    sid = next(s["id"] for s in db.list_staff(db_path=path) if s["username"] == "nina")
    db.reset_staff_password(sid, "newpass123", db_path=path)  # also unlocks
    assert db.authenticate_staff("nina", "newpass123", db_path=path)
    db.set_staff_active(sid, False, db_path=path)
    assert db.authenticate_staff("nina", "newpass123", db_path=path) is None


def test_audit_retention_and_backup(tmp_path):
    path = tmp_path / "ops.db"
    db.audit("admin", "record_viewed", "R-00001", db_path=path)
    assert db.list_audit(db_path=path)[0]["action"] == "record_viewed"
    db.upsert_record("new", {"summary": "n", "results": {}}, db_path=path)
    con = sqlite3.connect(path)
    con.execute("INSERT INTO patient_records VALUES ('old', 9, NULL, NULL, '2000-01-01T00:00:00+00:00', '2000-01-01', '', '{}')")
    con.commit(); con.close()
    assert db.purge_older_than(365, db_path=path) == 1
    assert [r["session_id"] for r in db.list_records(db_path=path)] == ["new"]
    data = db.backup_bytes(db_path=path)
    assert data.startswith(b"SQLite format 3")


def test_contact_messages_encrypted(tmp_path):
    path = tmp_path / "msg.db"
    db.save_message("Ali", "ali@example.com", "Feedback", "Very helpful app", db_path=path)
    raw = sqlite3.connect(path).execute("SELECT email, message FROM contact_messages").fetchone()
    assert "ali@" not in raw[0] and "helpful" not in raw[1]
    assert db.list_messages(db_path=path)[0]["email"] == "ali@example.com"


def test_validation_statistics():
    ba = val.bland_altman([(0.1, 0.0), (0.3, 0.2), (0.0, 0.0), (0.5, 0.6)])
    assert ba["n"] == 4 and ba["bias"] == pytest.approx(0.025, abs=1e-9)
    assert ba["loa_low"] < ba["bias"] < ba["loa_high"] and ba["within_1_line"] == 1.0
    b = val.binary([(True, True)] * 8 + [(False, True)] * 2 + [(False, False)] * 9 + [(True, False)])
    assert b["sensitivity"] == 0.8 and b["specificity"] == 0.9 and b["tp"] == 8 and b["fn"] == 2
    lo, hi = b["sensitivity_ci"]
    assert 0.4 < lo < 0.8 < hi < 1.0
    assert 0.6 < b["kappa"] < 0.8 and val.kappa_label(b["kappa"]) == "good"
    assert val.wilson(0, 0) is None


def test_validation_study_end_to_end(tmp_path):
    path = tmp_path / "study.db"
    from models import colour_vision as cvm
    from models.visual_acuity import LOGMAR_LEVELS, AcuityTest

    def va(eye, until):
        t = AcuityTest(eye, 3.0, 4.0, "Unaided (sc)", LOGMAR_LEVELS, seed=3)
        while not t.finished:
            t.answer(t.current_direction if t.current_logmar >= until - 1e-9 else "unsure")
        return t.result()

    resp = {p.plate_id: p.answer for p in cvm.PLATES}
    for p in cvm.PLATES:
        if p.kind == "deutan":
            resp[p.plate_id] = cvm.NO_NUMBER
    payload = {"summary": "s", "results": {"visual_acuity": {"right": va("right", 0.3), "left": va("left", 0.0)},
                                           "colour_vision": cvm.evaluate(resp)}}
    db.upsert_record("a", payload, db_path=path)
    db.save_validation("a", "dr", {"va_right": 0.2, "va_left": 0.0, "colour": "defect", "refer": True}, db_path=path)
    recs = {r["session_id"]: r for r in db.list_records(db_path=path)}
    out = val.study_summary(db.list_validation(db_path=path), recs)
    assert out["participants"] == 1 and out["acuity"]["n"] == 2
    assert out["colour"]["tp"] == 1


def test_reliability_levels():
    good = assess({"calibration": {"px_per_mm": 3.8},
                   "results": {"patient": {"full_name": "x"}, "colour_vision": {"status": "no_difficulty_detected"},
                               "visual_acuity": {"right": {"logmar": 0.0, "distance_m": 3, "inconsistent_misses": 0}}}})
    assert good["level"] == "High" and good["index"] == 100
    poor = assess({"calibration": {"approximate": True},
                   "results": {"colour_vision": {"status": "invalid"},
                               "visual_acuity": {"right": {"logmar": 0.4, "distance_m": 1, "inconsistent_misses": 3}}}})
    assert poor["level"] == "Low" and len(poor["issues"]) >= 4


def test_admin_bootstrapped_from_deployment_secrets(tmp_path):
    from database import db

    path = tmp_path / "boot.db"
    assert not db.bootstrap_admin("", "", db_path=path)            # nothing configured
    assert db.bootstrap_admin("owner", "Str0ng-pass!", db_path=path)
    assert db.staff_count(path) == 1
    assert not db.bootstrap_admin("owner", "Str0ng-pass!", db_path=path)  # only when no staff exist
    assert db.authenticate_staff("owner", "Str0ng-pass!", db_path=path)["role"] == "admin"


def test_public_deployment_hides_first_admin_form(monkeypatch):
    from components import staff_auth

    monkeypatch.delenv("EYENOVA_PUBLIC_DEPLOYMENT", raising=False)
    assert staff_auth.setup_form_allowed()
    monkeypatch.setenv("EYENOVA_PUBLIC_DEPLOYMENT", "1")
    assert not staff_auth.setup_form_allowed()
