import json

import streamlit as st

from components.ui import footer, nav_button, page_header, page_theme
from database import db
from utils.security import new_recovery_code, validate_email, validate_password

page_theme("aqua")
page_header("Profile & settings", "Manage your profile, security, preferences and data.", "user", "teal", art="badge:user")

user = st.session_state.get("user")
if not user:
    st.info("Log in to manage your profile and settings.", icon=":material/login:")
    nav_button("app_pages/login.py", "Log in", ":material/login:")
    footer()
    st.stop()

record = db.get_user(user["id"])
if record is None:
    st.session_state.user = None
    st.error("This account no longer exists.")
    st.stop()
prefs = record["prefs"]

tab_profile, tab_security, tab_prefs, tab_privacy, tab_data = st.tabs(
    ["Profile", "Security", "Notifications & preferences", "Privacy", "Data management"]
)

with tab_profile, st.container(key="glass_profile"):
    st.markdown(f"**Username:** {record['username']}  \nMember since {record['created_at'][:10]}")
    with st.form("profile_form"):
        display = st.text_input("Display name", value=record["display_name"], max_chars=40)
        email = st.text_input("Email (optional)", value=record["email"], type="email", max_chars=120)
        if st.form_submit_button("Save profile", type="primary", icon=":material/save:"):
            if email.strip() and (err := validate_email(email)):
                st.error(err)
            elif not display.strip():
                st.error("Display name cannot be empty.")
            else:
                db.update_profile(user["id"], display, email)
                st.session_state.user = {**user, "display_name": display.strip()}
                st.success("Profile saved.", icon=":material/check_circle:")

with tab_security, st.container(key="glass_security"):
    st.markdown("#### Change password")
    with st.form("password_form", clear_on_submit=True):
        cur = st.text_input("Current password", type="password", autocomplete="current-password")
        new = st.text_input("New password", type="password", autocomplete="new-password")
        new2 = st.text_input("Confirm new password", type="password", autocomplete="new-password")
        if st.form_submit_button("Change password", type="primary", icon=":material/lock:"):
            if err := validate_password(new):
                st.error(err)
            elif new != new2:
                st.error("New passwords do not match.")
            elif not db.change_password(user["id"], cur, new):
                st.error("Current password is incorrect.")
            else:
                st.success("Password changed.", icon=":material/check_circle:")
    st.markdown("#### Recovery code")
    st.caption("Recovery code status: " + ("active" if record["has_recovery"] else "none — create one now"))
    if st.button("Generate a new recovery code", icon=":material/key:", key="new_code"):
        code = new_recovery_code()
        db.set_recovery_code(user["id"], code)
        st.session_state.shown_code = code
    if st.session_state.get("shown_code"):
        st.code(st.session_state.shown_code, language=None)
        st.caption("Shown once. Your previous code (if any) no longer works.")

with tab_prefs, st.container(key="glass_prefs"):
    st.markdown("EyeNova AI sends no email or push notifications. These **in-app reminders** are used by the camera tools.")
    with st.form("prefs_form"):
        brk = st.select_slider("20-20-20 break reminder interval", options=[5, 10, 15, 20, 30],
                               value=prefs.get("break_minutes", 20), format_func=lambda m: f"{m} min")
        near = st.slider("Warn me when I sit closer than (cm)", 30, 90, prefs.get("min_distance_cm", 50), 5)
        if st.form_submit_button("Save preferences", type="primary", icon=":material/save:"):
            db.update_prefs(user["id"], {**prefs, "break_minutes": brk, "min_distance_cm": near})
            st.success("Preferences saved. The blink tracker and distance monitor will use them.",
                       icon=":material/check_circle:")

with tab_privacy, st.container(key="glass_privacy_settings"):
    st.markdown("- Camera video never leaves your device — there is nothing to turn off.\n"
                "- Calibration and the disclaimer acknowledgement are remembered in this browser's storage.\n"
                "- Guest history saved in this browser can be deleted on the Screening history page.")
    nav_button("app_pages/privacy.py", "Read the privacy policy", ":material/shield:", primary=False)
    nav_button("app_pages/calibration.py", "Recalibrate this screen", ":material/credit_card:", primary=False)

with tab_data, st.container(key="glass_data"):
    sessions = db.list_sessions(user["id"])
    st.markdown(f"Your account holds **{len(sessions)}** saved screening session(s).")
    export = {"profile": {k: record[k] for k in ("username", "display_name", "email", "created_at", "prefs")},
              "sessions": sessions}
    st.download_button("Export my data (JSON)", json.dumps(export, indent=2, default=str),
                       file_name=f"eyenova_{record['username']}_export.json", mime="application/json",
                       icon=":material/download:", key="export_data")
    st.divider()
    st.markdown("#### Delete history")
    ok_hist = st.checkbox(f"Permanently delete all {len(sessions)} saved sessions", key="del_hist_ok")
    if st.button("Delete all history", disabled=not ok_hist, icon=":material/delete:", key="del_hist"):
        db.delete_all_sessions(user["id"])
        st.success("All saved sessions deleted.")
        st.rerun()
    st.markdown("#### Delete account")
    confirm = st.text_input(f"Type your username **{record['username']}** to confirm", key="del_acct_confirm")
    if st.button("Delete my account and all data", type="primary", disabled=confirm != record["username"],
                 icon=":material/delete_forever:", key="del_acct"):
        db.delete_user(user["id"])
        st.session_state.user = None
        st.switch_page("app_pages/home.py")
footer()
