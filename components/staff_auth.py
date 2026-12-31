"""Staff sign-in shared by the staff pages (patient records, validation study, administration).

Roles: ``admin`` (everything) and ``clinician`` (records and validation study).
Sessions expire after STAFF_IDLE_MINUTES of inactivity. Every sign-in, sign-out and failure is audited.
"""

from __future__ import annotations

import time

import streamlit as st

import os

from config.settings import ON_STREAMLIT_CLOUD
from database import db
from utils.security import validate_password, validate_username

STAFF_IDLE_MINUTES = 30


def current_staff() -> dict | None:
    s = st.session_state.get("staff")
    if not s:
        return None
    if time.time() - s.get("_seen", 0) > STAFF_IDLE_MINUTES * 60:
        db.audit(s["username"], "staff_timeout")
        st.session_state.staff = None
        st.session_state.staff_ok = False
        st.warning("Your staff session timed out. Please sign in again.", icon=":material/timer_off:")
        return None
    s["_seen"] = time.time()
    return s


def setup_form_allowed() -> bool:
    """The open first-admin form is for a private local install only, never a public website."""
    return not (ON_STREAMLIT_CLOUD or os.environ.get("EYENOVA_PUBLIC_DEPLOYMENT"))


def _setup_first_admin() -> None:
    if not setup_form_allowed():
        st.markdown("#### Staff sign-in is not set up")
        st.info("This is a public deployment. The site owner must add EYENOVA_ADMIN_USERNAME and "
                "EYENOVA_ADMIN_PASSWORD to the app's Secrets, then reboot the app.", icon=":material/lock:")
        return
    st.markdown("#### Create the first administrator")
    st.caption("No staff accounts exist yet. This account can add other staff later.")
    with st.form("staff_setup"):
        username = st.text_input("Admin username", value="admin")
        name = st.text_input("Full name")
        p1 = st.text_input("Password", type="password", autocomplete="new-password")
        p2 = st.text_input("Confirm password", type="password", autocomplete="new-password")
        if st.form_submit_button("Create administrator", type="primary", width="stretch"):
            err = validate_username(username) or validate_password(p1) or ("Passwords do not match." if p1 != p2 else None)
            if err:
                st.error(err)
            else:
                db.create_staff(username, name or username, "admin", p1)
                db.audit(username, "staff_created", username, "first administrator")
                st.success("Administrator created. Sign in below.")
                st.rerun()


def require_staff(roles: tuple[str, ...] = ("admin", "clinician")) -> dict:
    """Return the signed-in staff member with one of ``roles``, or show the sign-in form and stop."""
    s = current_staff()
    if s and s["role"] in roles:
        return s
    if s:
        st.error("Your staff role cannot open this page.", icon=":material/block:")
        st.stop()
    _, mid, _ = st.columns([1, 1.4, 1])
    with mid, st.container(key="glass_staff_login"):
        if db.staff_count() == 0:
            _setup_first_admin()
            st.stop()
        st.markdown("#### Staff sign-in")
        st.caption("Patient data is confidential. All access is recorded in the audit log.")
        with st.form("staff_login"):
            username = st.text_input("Staff username", icon=":material/badge:")
            pw = st.text_input("Password", type="password", autocomplete="current-password", icon=":material/lock:")
            go = st.form_submit_button("Sign in", type="primary", width="stretch")
        if go:
            try:
                staff = db.authenticate_staff(username, pw)
            except db.StaffLockedError:
                db.audit(username or "?", "staff_login_locked")
                st.error(f"Account locked after {db.MAX_FAILED_LOGINS} wrong passwords. Try again in "
                         f"{db.LOCK_MINUTES} minutes.")
                st.stop()
            if staff:
                staff["_seen"] = time.time()
                st.session_state.staff = staff
                st.session_state.staff_ok = True
                db.audit(staff["username"], "staff_login")
                st.rerun()
            db.audit(username or "?", "staff_login_failed")
            st.error("Wrong username or password.")
    st.stop()


def staff_bar(s: dict) -> None:
    with st.container(horizontal=True, vertical_alignment="center", key="staff_bar"):
        st.caption(f"Signed in as **{s['display_name']}** · role: **{s['role']}** · "
                   f"auto sign-out after {STAFF_IDLE_MINUTES} min idle")
        if st.button("Sign out", icon=":material/logout:", key="staff_signout"):
            db.audit(s["username"], "staff_logout")
            st.session_state.staff = None
            st.session_state.staff_ok = False
            st.rerun()
