"""Session-state helpers shared by every page."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

import streamlit as st

from models.report import build_report, overall_summary


def init_state() -> None:
    """Initialise per-user state once per browser session."""
    defaults = {
        "user": None,
        "disclaimer_ack": False,
        "calibration": None,
        "results": {},
        "session_id": None,
        "login_failures": 0,
        "patient": None,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v
    if st.session_state.session_id is None:
        new_screening_session()


def new_screening_session() -> None:
    st.session_state.session_id = uuid.uuid4().hex
    st.session_state.session_started = datetime.now(timezone.utc).isoformat(timespec="seconds")
    st.session_state.results = {}
    for key in list(st.session_state.keys()):
        if str(key).startswith(("va_", "cv_", "am_", "as_", "cs_", "nv_", "gn_", "analysis_")):
            del st.session_state[key]


def get_calibration() -> dict | None:
    return st.session_state.get("calibration")


def set_result(test_key: str, value: dict, sub_key: str | None = None) -> None:
    """Store a completed test result. ``sub_key`` is the eye for per-eye tests."""
    results = st.session_state.results
    if sub_key is None:
        results[test_key] = value
    else:
        results.setdefault(test_key, {})[sub_key] = value
    from utils.records import record_session  # lazy import: records depends on this module

    record_session()


def get_results() -> dict:
    return st.session_state.results


def session_payload() -> dict:
    """A JSON-serialisable snapshot of the current screening session."""
    sections = build_report(get_results())
    level, summary = overall_summary(sections)
    return {
        "id": st.session_state.session_id,
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "summary": summary,
        "level": level,
        "calibration": st.session_state.get("calibration"),
        "results": {**get_results(), **({"patient": st.session_state.patient} if st.session_state.get("patient") else {})},
    }


def current_user() -> dict | None:
    return st.session_state.get("user")
