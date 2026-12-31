import json
from datetime import datetime

import pandas as pd
import streamlit as st

from components.browser_storage import browser_store, queue_save
from components.refraction_ai import refraction_card
from components.ui import disclaimer_box, footer, level_badge, nav_button, page_header, page_theme, urgent_care_box
from config.settings import PRESCRIPTION_NOTICE
from database import db
from models.lab import FLAG_TEXT, lab_rows
from models.patient import risk_notes
from models.report import build_report, overall_summary
from utils.pdf_report import build_pdf
from utils.state import current_user, get_results, new_screening_session, session_payload

page_theme("premium")
page_header("Results dashboard", "Laboratory-style results, clinical interpretation and a downloadable PDF report.",
            "chart", "teal", art="badge:check")

results = get_results()
patient = st.session_state.get("patient")
sections = build_report(results)
level, summary = overall_summary(sections)
started = datetime.fromisoformat(st.session_state.session_started)
CORE = ("visual_acuity", "near_vision", "colour_vision", "amsler", "astigmatism", "contrast", "glasses_number")

# --- Patient banner -----------------------------------------------------------
with st.container(key="glass_patient_banner"):
    if patient:
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Patient", patient.get("full_name") or "Name not given")
        c2.metric("Patient ID", patient["patient_id"])
        c3.metric("Age / Sex", f"{patient.get('age') if patient.get('age') is not None else '—'} / {patient.get('sex', '—')}")
        c4.metric("Screening date", f"{started:%d %b %Y}")
    else:
        st.markdown("**Patient details not recorded.** Add your clinical history so the report includes demographics "
                    "and history-based recommendations.")
        nav_button("app_pages/patient.py", "Complete patient intake", ":material/assignment_ind:")

# --- Summary -----------------------------------------------------------------------
with st.container(key="glass_overall"):
    st.html(f"<div>{level_badge(level)}</div>")
    st.subheader("Overall screening impression")
    st.markdown(summary)
    done = sum(1 for k in CORE if results.get(k))
    st.caption(f"Session started {started:%d %b %Y, %H:%M} UTC · {done} of {len(CORE)} clinical tests completed")
    for n in risk_notes(patient):
        st.markdown(f"- {n}")

# --- Result reliability (test quality) -----------------------------------------------------
if sections:
    from models.reliability import assess

    rel = assess(session_payload())
    icon = {"High": ":material/verified:", "Medium": ":material/info:", "Low": ":material/warning:"}[rel["level"]]
    with st.container(key="glass_reliability"):
        st.markdown(f"#### Result reliability: **{rel['level']}** · test-quality index {rel['index']}/100")
        st.caption("How well the tests were done (calibration, distance, consistent answers). Not a measure of eye health.")
        for g in rel["good"]:
            st.markdown(f":material/check_circle: {g}")
        for i in rel["issues"]:
            st.markdown(f":material/error: {i}")
        if rel["level"] != "High":
            st.info("To improve reliability, calibrate with a bank card, test at 3 m, and repeat any unsure tests.",
                    icon=icon)

if not sections:
    nav_button("app_pages/instructions.py", "Start screening", ":material/play_circle:")

# --- Visual overview ------------------------------------------------------------------------
rows = lab_rows(results)
if rows:
    st.subheader("Visual overview")
    flag_counts = pd.Series([FLAG_TEXT[r["flag"]] for r in rows]).value_counts()
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Investigations", len(rows))
    k2.metric("Normal", int(flag_counts.get("Normal", 0)))
    k3.metric("Borderline", int(flag_counts.get("Borderline", 0)))
    k4.metric("Abnormal", int(flag_counts.get("Abnormal", 0)))
    ch1, ch2 = st.columns(2)
    va = results.get("visual_acuity") or {}
    va_df = pd.DataFrame([
        {"Eye": {"right": "Right", "left": "Left", "both": "Both"}[k.replace("_pinhole", "")]
                + (" (pinhole)" if k.endswith("_pinhole") else ""), "logMAR": v["logmar"]}
        for k, v in va.items() if v
    ])
    with ch1, st.container(key="premium_chart_va", height="stretch"):
        st.markdown("**Distance acuity by eye** (logMAR · lower is better · 0.00 = 6/6)")
        if len(va_df):
            st.echarts_chart(
                {
                    "tooltip": {"trigger": "axis"},
                    "dataset": {"source": va_df},
                    "xAxis": {"type": "category"},
                    "yAxis": {"type": "value", "min": -0.2, "max": 1.2, "inverse": True, "name": "logMAR"},
                    "series": [{"type": "bar", "encode": {"x": "Eye", "y": "logMAR"}, "barMaxWidth": 46,
                                "itemStyle": {"color": "#7D848C", "borderRadius": [6, 6, 0, 0]},
                                "label": {"show": True, "position": "top"},
                                "markLine": {"symbol": "none", "data": [{"yAxis": 0, "name": "6/6"}],
                                             "lineStyle": {"color": "#C8B48A", "type": "dashed"}}}],
                },
                height=260,
                alt="Bar chart of distance visual acuity in logMAR for each tested eye, with a dashed line at 0.00 (6/6).",
            )
        else:
            st.caption("Visual acuity not tested yet.")
    with ch2, st.container(key="premium_chart_flags", height="stretch"):
        st.markdown("**Findings by flag**")
        flag_colours = {"Normal": "#2E9E6B", "Borderline": "#E8A23A", "Abnormal": "#C65353", "Inconclusive": "#BFC4CA"}
        slices = [{"name": k, "value": int(flag_counts[k]), "itemStyle": {"color": c}}
                  for k, c in flag_colours.items() if flag_counts.get(k)]  # colour belongs to the flag, not to its position
        st.echarts_chart(
            {
                "tooltip": {"trigger": "item"},
                "legend": {"bottom": 0},
                "series": [{"type": "pie", "radius": ["45%", "70%"], "data": slices,
                            "label": {"formatter": "{b}: {c}"}}],
            },
            height=260,
            alt="Donut chart counting screening findings flagged Normal, Borderline, Abnormal or Inconclusive.",
        )

# --- Investigation results table --------------------------------------------------------
if rows:
    st.subheader("Investigation results")
    df = pd.DataFrame(rows)
    df["flag"] = df["flag"].map(FLAG_TEXT)
    df = df.rename(columns={"department": "Department", "test": "Investigation", "eye": "Eye", "result": "Result",
                            "unit": "Unit", "reference": "Reference interval", "flag": "Flag"})
    colours = {"Normal": "color:#35AD77;font-weight:700", "Borderline": "color:#CC8A2B;font-weight:700",
               "Abnormal": "color:#D96666;font-weight:700", "Inconclusive": "color:#8A929B;font-weight:700"}
    st.dataframe(
        df.style.map(lambda v: colours.get(v, ""), subset=["Flag"]),
        hide_index=True,
        alt="Table of screening investigations with eye, result, unit, reference interval and a Normal, Borderline, "
            "Abnormal or Inconclusive flag.",
    )
    st.caption("Flags compare each result with typical adult screening reference intervals. They are screening flags, "
               "not diagnoses.")

# --- Interpretation --------------------------------------------------------------------------
if sections:
    st.subheader("Clinical interpretation")
for sec in sections:
    with st.container(key=f"glass_sec_{sec['key']}"):
        st.html(f"<div>{level_badge(sec['level'])}</div>")
        st.markdown(f"#### {sec['title']}")
        st.markdown(f"**What was tested:** {sec['tested']}")
        st.markdown(f"**What the result indicates:** {sec['result']}")
        st.markdown(f"**Limitations:** {sec['limitations']}")
        st.markdown(f"**Recommendation:** {sec['next_step']}")
        retake = {"visual_acuity": "app_pages/visual_acuity.py", "near_vision": "app_pages/near_vision.py",
                  "colour_vision": "app_pages/colour_vision.py", "amsler": "app_pages/amsler.py",
                  "astigmatism": "app_pages/astigmatism.py", "contrast": "app_pages/contrast.py",
                  "glasses_number": "app_pages/glasses_number.py"}.get(sec["key"])
        if retake:
            nav_button(retake, "Retake test", ":material/replay:", primary=False)

if results.get("visual_acuity") or results.get("glasses_number"):
    refraction_card(results, patient)

comfort = [k for k in ("distance", "blink") if results.get(k)]
st.warning(PRESCRIPTION_NOTICE, title="About glasses prescriptions", icon=":material/do_not_disturb_on:")

# --- Report & save -----------------------------------------------------------------------------
if sections or comfort:
    st.subheader("Medical report and saving")
    payload = session_payload()
    pdf = build_pdf(payload, st.session_state.get("calibration"))
    name = (patient or {}).get("full_name", "").strip().replace(" ", "_") or "patient"
    with st.container(key="premium_report_download"):
        st.markdown('**PDF medical report** — patient details, results table, interpretation and advice.')
        st.download_button("Download PDF medical report", pdf, file_name=f"EyeNova_report_{name}_{started:%Y%m%d}.pdf",
                           mime="application/pdf", type="primary", icon=":material/picture_as_pdf:",
                           key="download_pdf")
        nav_button("app_pages/report.py", "Open printable report", ":material/print:", primary=False)
    user = current_user()
    with st.container(horizontal=True, vertical_alignment="center"):
        if user:
            fingerprint = json.dumps(payload["results"], sort_keys=True)
            already = st.session_state.get("account_saved_fingerprint") == fingerprint
            if st.button("Saved to my account" if already else "Save to my account", icon=":material/cloud_upload:",
                         disabled=already):
                db.save_session(user["id"], payload["results"], payload["summary"])
                st.session_state.account_saved_fingerprint = fingerprint
                st.rerun()
        if st.button("Save to this browser", icon=":material/save:"):
            queue_save(payload)
            st.session_state["browser_save_requested"] = True
        st.download_button("Download data (.json)", json.dumps(payload, indent=2), file_name="eyenova_session.json",
                           mime="application/json", icon=":material/data_object:")
    browser_store()
    if st.session_state.pop("browser_save_requested", False) or st.session_state.pop("browser_last_saved", False):
        st.success("Saved in this browser. See Screening history.", icon=":material/check_circle:")

    with st.popover("Start a new screening session", icon=":material/restart_alt:"):
        st.markdown("This clears the results shown here (your patient record is kept). Save them first if you want to keep them.")
        if st.button("Yes, clear and start again", type="primary"):
            new_screening_session()
            st.rerun()

disclaimer_box()
urgent_care_box()
footer()
