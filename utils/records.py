"""Keep the clinic's patient record for the current screening session up to date."""

from __future__ import annotations

import streamlit as st

from database import db
from utils.state import session_payload

CORE = ("visual_acuity", "near_vision", "colour_vision", "amsler", "astigmatism", "contrast", "glasses_number", "distance",
        "blink")


def record_session() -> int | None:
    """Create/update this session's patient record. Returns the record number, or None if no tests were done."""
    if not any(st.session_state.get("results", {}).get(k) for k in CORE):
        return None
    payload = session_payload()
    payload["id"] = st.session_state.session_id
    no = db.upsert_record(st.session_state.session_id, payload)
    st.session_state.record_no = no
    return no
