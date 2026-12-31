import io
import zipfile

import pandas as pd
import streamlit as st

from components.staff_auth import require_staff, staff_bar
from components.ui import footer, nav_button, page_header, page_theme
from database import db
from models.lab import lab_rows
from models.reliability import assess
from utils.pdf_report import build_pdf

page_theme("premium")
page_header("Patient records", "All visitor screening records. Find a patient and download their PDF report.",
            "user", "teal", art="badge:folder")

staff = require_staff(("admin", "clinician"))
staff_bar(staff)

records = db.list_records()
with st.container(horizontal=True, vertical_alignment="center"):
    st.metric("Total records", len(records))
    st.metric("Named patients", sum(1 for r in records if r["patient_name"]))
    nav_button("app_pages/validation.py", "Validation study", ":material/fact_check:", primary=False)
    if staff["role"] == "admin":
        nav_button("app_pages/admin.py", "Administration", ":material/admin_panel_settings:", primary=False)

if not records:
    st.info("No records yet. A record is created automatically when a visitor completes a test.",
            icon=":material/info:")
    footer()
    st.stop()


def _row(r: dict) -> dict:
    res = r["payload"].get("results", {})
    pat = res.get("patient") or {}
    rows = lab_rows(res)
    flags = [x["flag"] for x in rows]
    rel = assess(r["payload"])
    return {
        "Record": f"R-{r['record_no']:05d}",
        "Date": pd.to_datetime(r["created_at"]),
        "Patient": r["patient_name"] or "Guest (no name)",
        "Patient ID": r["patient_id"] or "—",
        "Age / Sex": f"{pat.get('age', '—') if pat.get('age') is not None else '—'} / {pat.get('sex', '—')}",
        "Tests": len({x["test"].split(" —")[0] for x in rows}),
        "Abnormal": flags.count("A"),
        "Reliability": rel["level"],
        "Result": (r["summary"] or "")[:80],
        "_id": r["session_id"],
    }


df = pd.DataFrame([_row(r) for r in records])

c1, c2, c3 = st.columns([1.5, 1, 1])
q = c1.text_input("Search", type="search", placeholder="Name, patient ID or record number", live=True,
                  key="rec_search", icon=":material/search:")
only_abn = c2.toggle("Only abnormal results", key="rec_abn")
rel_filter = c3.pills("Reliability", ["High", "Medium", "Low"], selection_mode="multi", key="rec_rel")
view = df
if q:
    ql = q.lower()
    view = view[view[["Record", "Patient", "Patient ID"]].apply(lambda s: s.str.lower().str.contains(ql, regex=False)).any(axis=1)]
if only_abn:
    view = view[view["Abnormal"] > 0]
if rel_filter:
    view = view[view["Reliability"].isin(rel_filter)]

st.caption(f"Showing {len(view)} of {len(df)} records. Click a row to open it.")
event = st.dataframe(
    view.drop(columns=["_id"]),
    hide_index=True,
    on_select="rerun",
    selection_mode="single-row",
    key="rec_table",
    column_config={"Date": st.column_config.DatetimeColumn("Date", format="D MMM YYYY, HH:mm")},
    alt="Table of patient screening records with date, name, ID, tests, abnormal count and reliability.",
)

by_id = {r["session_id"]: r for r in records}
sel = event.selection.rows if event and event.selection else []
if sel:
    rid = view.iloc[sel[0]]["_id"]
    rec = by_id[rid]
    label = view.iloc[sel[0]]["Record"]
    if st.session_state.get("_audited_view") != rid:
        db.audit(staff["username"], "record_viewed", label)
        st.session_state["_audited_view"] = rid
    with st.container(key="premium_record_detail"):
        st.markdown(f"#### {label} · {view.iloc[sel[0]]['Patient']}")
        st.caption(rec["summary"] or "")
        rel = assess(rec["payload"])
        st.markdown(f"**Reliability:** {rel['level']} ({rel['index']}/100)" +
                    (" — " + "; ".join(rel["issues"]) if rel["issues"] else ""))
        pdf = build_pdf(rec["payload"])
        name = (rec["patient_name"] or "guest").replace(" ", "_")
        with st.container(horizontal=True):
            st.download_button("Download PDF report", pdf, file_name=f"EyeNova_R{rec['record_no']:05d}_{name}.pdf",
                               mime="application/pdf", type="primary", icon=":material/picture_as_pdf:",
                               key="rec_pdf", on_click=db.audit, args=(staff["username"], "record_pdf_downloaded", label))
            if st.button("Add clinician reference (validation)", icon=":material/fact_check:", key="rec_validate"):
                st.session_state.validation_target = rid
                st.switch_page("app_pages/validation.py")
            if staff["role"] == "admin":
                with st.popover("Delete record", icon=":material/delete:"):
                    st.caption("This permanently deletes this patient record.")
                    if st.button("Yes, delete", type="primary", key="rec_del"):
                        db.delete_record(rid)
                        db.audit(staff["username"], "record_deleted", label)
                        st.rerun()

if len(view):
    if st.button(f"Prepare ZIP of {len(view)} PDF reports", icon=":material/folder_zip:", key="rec_zip_build"):
        buf = io.BytesIO()
        with st.spinner("Building PDF reports…"), zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            for rid in view["_id"]:
                rec = by_id[rid]
                name = (rec["patient_name"] or "guest").replace(" ", "_")
                z.writestr(f"EyeNova_R{rec['record_no']:05d}_{name}.pdf", build_pdf(rec["payload"]))
        st.session_state.rec_zip = buf.getvalue()
        db.audit(staff["username"], "records_zip_exported", detail=f"{len(view)} records")
    if st.session_state.get("rec_zip"):
        st.download_button("Download ZIP", st.session_state.rec_zip, file_name="EyeNova_patient_reports.zip",
                           mime="application/zip", icon=":material/download:", key="rec_zip_dl")
footer()
