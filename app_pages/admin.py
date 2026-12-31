from datetime import datetime, timezone

import pandas as pd
import streamlit as st

from components.staff_auth import require_staff, staff_bar
from components.ui import footer, page_header, page_theme
from config.settings import APP_VERSION, DB_PATH
from database import db
from utils import crypto
from utils.security import validate_password, validate_username

page_theme("premium")
page_header("Administration", "Staff accounts, audit log, data retention, backups and security status.",
            "shield", "teal", art="badge:shield")
admin = require_staff(("admin",))
staff_bar(admin)

t_staff, t_audit, t_inbox, t_data, t_sec = st.tabs(["Staff", "Audit log", "Contact inbox", "Data & backups", "Security"])

with t_staff:
    staff = db.list_staff()
    if staff:
        st.dataframe(pd.DataFrame(staff).drop(columns=["id"]), hide_index=True,
                     alt="Staff accounts with role, active status, last login and lock status.")
    else:
        st.caption("No staff accounts in the database yet.")
    c1, c2 = st.columns(2)
    with c1, st.container(key="glass_add_staff"):
        st.markdown("**Add staff member**")
        with st.form("add_staff", clear_on_submit=True):
            u = st.text_input("Username")
            n = st.text_input("Full name")
            role = st.segmented_control("Role", ["clinician", "admin"], default="clinician", required=True)
            pw = st.text_input("Temporary password", type="password", autocomplete="new-password")
            if st.form_submit_button("Add", type="primary", icon=":material/person_add:"):
                err = validate_username(u) or validate_password(pw)
                if err:
                    st.error(err)
                else:
                    try:
                        db.create_staff(u, n, role, pw)
                        db.audit(admin["username"], "staff_created", u, role)
                        st.success(f"Added {u} ({role}).")
                        st.rerun()
                    except db.UserExistsError:
                        st.error("That username already exists.")
    with c2, st.container(key="glass_manage_staff"):
        st.markdown("**Manage staff member**")
        if not staff:
            st.caption("Add a staff member first.")
        else:
            others = {s["id"]: f"{s['username']} ({s['role']}{', disabled' if not s['active'] else ''})" for s in staff}
            sid = st.selectbox("Staff member", list(others), format_func=others.get, key="adm_sel")
            sel = next(s for s in staff if s["id"] == sid)
            new_pw = st.text_input("New password", type="password", key="adm_pw", autocomplete="new-password")
            b1, b2 = st.columns(2)
            if b1.button("Reset password", key="adm_reset", icon=":material/lock_reset:"):
                if err := validate_password(new_pw):
                    st.error(err)
                else:
                    db.reset_staff_password(sid, new_pw)
                    db.audit(admin["username"], "staff_password_reset", sel["username"])
                    st.success("Password reset and account unlocked.")
            is_self = sel["username"].lower() == admin["username"].lower()
            if b2.button("Disable" if sel["active"] else "Enable", key="adm_toggle", disabled=is_self,
                         icon=":material/toggle_on:", help="You cannot disable your own account."):
                db.set_staff_active(sid, not sel["active"])
                db.audit(admin["username"], "staff_disabled" if sel["active"] else "staff_enabled", sel["username"])
                st.rerun()

with t_audit:
    log = pd.DataFrame(db.list_audit(1000))
    if log.empty:
        st.caption("No audit entries yet.")
    else:
        actions = sorted(log["action"].unique())
        pick = st.multiselect("Filter actions", actions, key="adm_audit_filter")
        view = log[log["action"].isin(pick)] if pick else log
        st.dataframe(view.drop(columns=["id"]), hide_index=True, alt="Audit log of staff and system actions.")
        st.download_button("Export audit log (CSV)", view.to_csv(index=False).encode(), "eyenova_audit_log.csv",
                           "text/csv", icon=":material/download:", key="adm_audit_csv",
                           on_click=db.audit, args=(admin["username"], "audit_exported"))

with t_inbox:
    msgs = db.list_messages()
    st.caption(f"{len(msgs)} message(s). Messages are stored encrypted.")
    for m in msgs[:100]:
        with st.expander(f"#{m['id']:05d} · {m['subject']} · {m['name']} · {m['created_at'][:16]}"):
            st.markdown(f"**From:** {m['name']} <{m['email']}>")
            st.text(m["message"])

with t_data:
    days = int(db.get_setting("retention_days") or 0)
    with st.container(key="glass_retention"):
        st.markdown("**Data retention**")
        new_days = st.number_input("Delete patient records older than (days, 0 = keep forever)", 0, 3650, days, 30)
        c1, c2 = st.columns(2)
        if c1.button("Save retention rule", key="adm_ret_save", icon=":material/save:"):
            db.set_setting("retention_days", str(int(new_days)))
            db.audit(admin["username"], "retention_changed", detail=f"{int(new_days)} days")
            st.success("Saved. The rule runs automatically every time the app starts.")
        if c2.button("Run retention now", key="adm_ret_run", disabled=new_days == 0, icon=":material/auto_delete:"):
            n = db.purge_older_than(int(new_days))
            db.audit(admin["username"], "retention_purge", detail=f"{n} records")
            st.success(f"Deleted {n} old record(s).")
    with st.container(key="glass_backup"):
        st.markdown("**Backup**")
        st.caption("A consistent copy of the database. Patient data inside stays encrypted — keep the data key "
                   "safe and separate, or the backup cannot be read.")
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M")
        st.download_button("Download database backup", db.backup_bytes(), f"eyenova_backup_{stamp}.db",
                           "application/octet-stream", type="primary", icon=":material/backup:", key="adm_backup",
                           on_click=db.audit, args=(admin["username"], "backup_downloaded"))

with t_sec:
    recs = db.list_records()
    st.table(pd.DataFrame([
        {"Control": "Encryption at rest", "Status": f"On (Fernet / AES) · key from {crypto.key_source()}"},
        {"Control": "Password hashing", "Status": "PBKDF2-HMAC-SHA256, salted"},
        {"Control": "Login lockout", "Status": f"{db.MAX_FAILED_LOGINS} failures → {db.LOCK_MINUTES} min lock (staff and patients)"},
        {"Control": "Staff roles", "Status": "admin, clinician"},
        {"Control": "Staff session timeout", "Status": "30 minutes idle"},
        {"Control": "Audit log", "Status": "Sign-ins, record views, downloads, deletes, exports, admin changes"},
        {"Control": "Data retention", "Status": f"{db.get_setting('retention_days') or 0} days (0 = keep)"},
        {"Control": "Patient records", "Status": f"{len(recs)} stored"},
        {"Control": "Database file", "Status": str(DB_PATH)},
        {"Control": "Version", "Status": APP_VERSION},
    ]), hide_index=True)
    st.warning("Before going live: serve over HTTPS, set EYENOVA_DATA_KEY as a secret, back up daily, and complete "
               "the checklist in docs/SECURITY.md.", icon=":material/policy:")
footer()
