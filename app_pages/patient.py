from datetime import date

import streamlit as st

from components.ui import page_theme, footer, nav_button, page_header
from models.patient import (
    CORRECTION,
    FAMILY_HISTORY,
    LAST_EXAM,
    MEDICAL_HISTORY,
    OCULAR_HISTORY,
    SEX,
    SYMPTOMS,
    URGENT_SYMPTOMS,
    Patient,
    risk_notes,
)

page_theme("glass")
page_header(
    "Patient intake",
    "Your clinical history — the same questions an eye clinic asks before testing.",
    "user",
    "teal", art="badge:user"
)

st.caption(
    'All fields are optional. They appear on your report.'
)

current = Patient.from_dict(st.session_state.get("patient"))
user = st.session_state.get("user")

with st.form("intake_form"):
    st.subheader("1 · Personal details")
    c1, c2, c3 = st.columns(3)
    name = c1.text_input("Full name (as it should appear on the report)",
                         value=current.full_name or (user["display_name"] if user else ""), max_chars=60)
    dob = c2.date_input("Date of birth", value=current.date_of_birth, min_value=date(1900, 1, 1),
                        max_value=date.today(), format="DD/MM/YYYY")
    sex = c3.selectbox("Sex", SEX, index=SEX.index(current.sex) if current.sex in SEX else len(SEX) - 1)
    c4, c5 = st.columns(2)
    occupation = c4.text_input("Occupation (optional)", value=current.occupation, max_chars=60)
    screen_hours = c5.slider("Daily screen time (hours)", 0, 16, current.screen_hours)

    st.subheader("2 · Current symptoms")
    symptoms = st.pills("Select any you have now", SYMPTOMS, selection_mode="multi", default=current.symptoms,
                        key="intake_symptoms")
    symptom_text = st.text_area(
        "Or describe them in your own words — AI reads this",
        value=current.symptom_text, max_chars=600, key="intake_symptom_text",
        placeholder="e.g. Blurry when reading for 2 years, no pain. Sometimes headaches in the evening.",
        help="Clinical NLP finds symptoms, understands 'no …' (negation), onset and which eye, then sets the urgency.",
    )

    st.subheader("3 · Eye history")
    ocular = st.pills("Diagnosed eye conditions or treatment", OCULAR_HISTORY, selection_mode="multi",
                      default=current.ocular_history, key="intake_ocular")
    e1, e2 = st.columns(2)
    correction = e1.selectbox("Current vision correction", CORRECTION,
                              index=CORRECTION.index(current.correction) if current.correction in CORRECTION else 0)
    last_exam = e2.selectbox("Last full eye examination", LAST_EXAM,
                             index=LAST_EXAM.index(current.last_exam) if current.last_exam in LAST_EXAM else 3)

    st.subheader("4 · General health and family history")
    medical = st.pills("General medical conditions", MEDICAL_HISTORY, selection_mode="multi",
                       default=current.medical_history, key="intake_medical")
    family = st.pills("Family history of eye disease", FAMILY_HISTORY, selection_mode="multi",
                      default=current.family_history, key="intake_family")
    meds = st.text_input("Regular medications (optional)", value=current.medications, max_chars=200)
    notes = st.text_area("Anything else you want on the report (optional)", value=current.notes, max_chars=400)

    consent = st.checkbox(
        "I agree this is saved in my patient record and used for my report. EyeNova AI does not diagnose disease.",
        value=bool(st.session_state.get("patient")),
    )
    saved = st.form_submit_button("Save patient record", type="primary", icon=":material/save:")

if saved:
    if not consent:
        st.error("Please tick the consent box to save your intake.")
    else:
        from ai.semantic import analyse  # rules plus the pre-trained MiniLM model

        nlp = analyse(symptom_text or "")
        merged = list(dict.fromkeys(list(symptoms or []) + nlp.intake_symptoms()))
        p = Patient(
            full_name=name.strip(),
            date_of_birth=dob,
            sex=sex,
            occupation=occupation.strip(),
            screen_hours=screen_hours,
            symptoms=merged,
            symptom_text=(symptom_text or "").strip(),
            symptom_ai={"triage": nlp.triage, "reasons": nlp.reasons, "present": [f.label for f in nlp.present],
                        "negated": [f.label for f in nlp.negated], "onset": nlp.onset,
                        "duration_days": nlp.duration_days, "laterality": nlp.laterality,
                        "by_meaning": nlp.by_meaning} if symptom_text else {},
            ocular_history=list(ocular or []),
            medical_history=list(medical or []),
            family_history=list(family or []),
            correction=correction,
            last_exam=last_exam,
            medications=meds.strip(),
            notes=notes.strip(),
        )
        st.session_state.patient = p.to_dict()
        from utils.records import record_session

        record_session()
        st.success(f"Patient record saved · Patient ID {p.patient_id()}", icon=":material/check_circle:")

record = st.session_state.get("patient")
if record:
    ai = record.get("symptom_ai") or {}
    if ai:
        from ai.nlp import TRIAGE_TEXT

        with st.container(key="glass_nlp_result"):
            st.subheader("AI symptom reading")
            c1, c2 = st.columns(2)
            c1.markdown("**Found:** " + (", ".join(ai["present"]) or "none"))
            c2.markdown("**Ruled out (you said no):** " + (", ".join(ai["negated"]) or "none"))
            ctx = [x for x in (ai.get("onset") and f"onset: {ai['onset']}",
                               ai.get("duration_days") and f"duration: {ai['duration_days']:g} days",
                               ai.get("laterality") and f"eye: {ai['laterality']}") if x]
            if ctx:
                st.caption(" · ".join(ctx))
            if ai.get("by_meaning"):
                st.caption("Understood from meaning, please check: " + ", ".join(ai["by_meaning"]))
            show = {"emergency": st.error, "urgent": st.warning}.get(ai["triage"], st.info)
            show(f"**Triage: {ai['triage'].upper()}** — {TRIAGE_TEXT[ai['triage']]}", icon=":material/neurology:")
    if set(record.get("symptoms", [])) & URGENT_SYMPTOMS:
        st.error(
            'You reported a symptom that can be urgent. If it is new or sudden, get eye care today.',
            title="Possible urgent symptoms",
            icon=":material/emergency:",
        )
    notes = risk_notes(record)
    if notes:
        with st.container(key="glass_risk_notes"):
            st.subheader("Clinical reminders from your history")
            st.markdown("\n".join(f"- {n}" for n in notes))
    nav_button("app_pages/calibration.py", "Continue to screen calibration")
footer()
