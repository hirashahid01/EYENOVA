import time

import streamlit as st

from components.ui import footer, icon_svg, nav_button, page_header, page_theme
from models.lab import FLAG_TEXT, lab_rows
from models.patient import risk_notes
from models.report import build_report, overall_summary
from utils.state import get_results, session_payload


def _ml_stage() -> str:
    from ai import referral_model

    bundle = referral_model.load()
    if not bundle:
        return "No trained model yet (needs real clinician-labelled cases) — rule-based result used"
    pred = referral_model.predict(bundle, session_payload())
    top = ", ".join(e["label"].split(" (")[0].lower() for e in pred["effects"][:2])
    return f"Referral probability {pred['probability'] * 100:.0f}% ({pred['band']}) · main factors: {top}"


def _refraction_stage() -> str:
    from ai.dataset_models import describe, refraction_from_session

    out = refraction_from_session(results, patient)
    return " ".join(describe(e, p) for e, p in out["eyes"].items()) or out["reason"]


def _nlp_stage() -> str:
    ai = (patient or {}).get("symptom_ai") or {}
    found = ", ".join(ai.get("present") or []) or "no symptoms"
    neg = f" · ruled out: {', '.join(ai['negated'])}" if ai.get("negated") else ""
    return f"{found}{neg} · triage {ai.get('triage', 'none').upper()}"


def _va_method() -> str:
    va = results.get("visual_acuity") or {}
    ai = [f"{k}: {r['logmar']:+.2f} (95% {r['ci95'][0]:+.2f}…{r['ci95'][1]:+.2f})" for k, r in va.items() if r.get("ci95")]
    return " · ".join(ai)

page_theme("dark")
page_header("AI analysis", "The EyeNova scoring engine evaluates your screening responses, stage by stage.",
            "chart", "teal", variant="dark", art="badge:chart")

results = get_results()
patient = st.session_state.get("patient")
calibration = st.session_state.get("calibration")
rows = lab_rows(results)


def _flag_summary(prefix: str) -> str:
    sel = [r for r in rows if r["test"].startswith(prefix)]
    if not sel:
        return ""
    return " · ".join(f"{r['eye']}: {r['result']} ({FLAG_TEXT[r['flag']]})" for r in sel)


# Each stage = (title, method, key in results or None, function producing the real output text)
STAGES = [
    ("Session validation", "Checks which tests were completed and how the screen was calibrated.", None,
     lambda: f"{sum(1 for k in ('visual_acuity', 'near_vision', 'colour_vision', 'amsler', 'astigmatism', 'contrast', 'glasses_number') if results.get(k))} "
             f"clinical tests found · calibration: "
             + ("none" if not calibration else "approximate" if calibration.get("approximate") else
                f"{calibration['px_per_mm']:.2f} px/mm (bank card)")),
    ("Distance visual acuity", "ETDRS letter-by-letter scoring or Bayesian QUEST+ posterior, pinhole comparison.",
     "visual_acuity", lambda: " · ".join(x for x in (_flag_summary("Distance"), _va_method()) if x)),
    ("Near vision", "N-notation threshold at 40 cm, M-unit and logMAR conversion.", "near_vision",
     lambda: _flag_summary("Near")),
    ("Colour vision", "Control-plate validity check, red-green and blue-yellow plate rules.", "colour_vision",
     lambda: results["colour_vision"]["summary"]),
    ("Amsler grid", "Per-eye distortion, missing-area, blur and dark-patch findings.", "amsler",
     lambda: _flag_summary("Amsler")),
    ("Astigmatism", "Clock-hour to meridian mapping, consistent-meridian rule.", "astigmatism",
     lambda: _flag_summary("Astigmatism")),
    ("Contrast sensitivity", "Pelli-Robson 2-of-3 rule on gamma-corrected achieved contrast.", "contrast",
     lambda: _flag_summary("Contrast")),
    ("Glasses number check", "Acuity-to-blur model cross-checked with the measured clear point.", "glasses_number",
     lambda: " · ".join(x for x in (_flag_summary("Approximate glasses"), _flag_summary("Current glasses")) if x)),
    ("Computer-vision summaries", "On-device MediaPipe distance and blink measurements.", "cv",
     lambda: " · ".join(x for x in [
         f"mean distance {results['distance']['avg_distance_cm']} cm" if (results.get("distance") or {}).get("avg_distance_cm") else "",
         f"{results['blink']['blink_rate_per_min']} blinks/min" if (results.get("blink") or {}).get("blink_rate_per_min") is not None else "",
     ] if x)),
    ("Clinical NLP of symptom text", "Phrase matching, NegEx negation, onset and laterality, triage rules.", "nlp",
     _nlp_stage),
    ("Refraction models trained on NHANES", "Short sight, astigmatism and power range learned from a US health survey.", "refraction",
     _refraction_stage),
    ("Machine-learning referral model", "Calibrated scikit-learn classifier trained on clinician decisions.", None,
     _ml_stage),
    ("Clinical history cross-check", "Matches intake answers with screening findings for risk-aware advice.", "patient",
     lambda: f"{len(risk_notes(patient))} clinical reminder(s) generated"),
    ("Report compilation", "Builds the explained findings, recommendations and laboratory table.", None,
     lambda: overall_summary(build_report(results))[1]),
]


def _available(key) -> bool:
    if key is None:
        return True
    if key == "cv":
        return bool(results.get("distance") or results.get("blink"))
    if key == "refraction":
        return bool(results.get("visual_acuity") or results.get("glasses_number"))
    if key == "patient":
        return bool(patient)
    if key == "nlp":
        return bool((patient or {}).get("symptom_ai"))
    return bool(results.get(key))


left, right = st.columns([1, 1.6], gap="large")
with left:
    st.html(
        '<div class="en-dark" style="text-align:center">'
        f'<div class="en-scan-mini {"" if st.session_state.get("analysis_done") else "idle"}">'
        '<div class="ring"></div><div class="ring"></div><div class="sweep"></div>'
        f'<div class="core">{icon_svg("eye", 42, "#DCCBA8")}</div></div>'
        '<span class="en-ai-chip">AI ENGINE</span>'
        "<p style='margin-top:.5rem'>Clinical scoring rules, Bayesian estimation, NLP, machine learning "
        "and computer vision. No diagnosis is generated.</p></div>"
    )
    has_any = any(_available(k) for _, _, k, _ in STAGES[1:8] if k is not None)
    if not has_any:
        st.info("Complete at least one eye test to analyse.", icon=":material/info:")
        nav_button("app_pages/instructions.py", "Start eye tests", ":material/play_circle:")
    run = st.button("Run analysis", type="primary", icon=":material/neurology:", key="run_analysis",
                    disabled=not has_any, width="stretch")

with right:
    stage_box = st.empty()
    progress = st.empty()

    def render(done_upto: int, outputs: dict[int, str]) -> None:
        parts = []
        for i, (title, method, key, _) in enumerate(STAGES):
            avail = _available(key)
            cls = "done" if i < done_upto and avail else "skip" if not avail else ""
            mark = "✓" if cls == "done" else "–" if cls == "skip" else str(i + 1)
            detail = outputs.get(i) if cls == "done" else ("Not completed in this session" if not avail else method)
            parts.append(f'<div class="en-stage {cls}"><div class="dot">{mark}</div>'
                         f"<div><b>{title}</b><br/><span>{detail}</span></div></div>")
        stage_box.html('<div class="en-dark"><h4>Analysis stages</h4>' + "".join(parts) + "</div>")
        total = sum(1 for _, _, k, _ in STAGES if _available(k))
        finished = sum(1 for i, (_, _, k, _) in enumerate(STAGES) if i < done_upto and _available(k))
        progress.progress(finished / total if total else 0.0, text=f"{finished} of {total} applicable stages completed")

    if run:
        outputs = {}
        for i, (_, _, key, fn) in enumerate(STAGES):
            if _available(key):
                outputs[i] = fn() or "Completed"
                render(i + 1, outputs)
                time.sleep(0.25)  # visual pacing between real stages
        st.session_state.analysis_done = True
        st.session_state.analysis_outputs = outputs
    elif st.session_state.get("analysis_done"):
        render(len(STAGES), st.session_state.get("analysis_outputs", {}))
    else:
        render(0, {})

if st.session_state.get("analysis_done"):
    st.success("Analysis complete. Your results are ready.", icon=":material/check_circle:")
    with st.container(horizontal=True):
        nav_button("app_pages/results.py", "View results dashboard", ":material/monitoring:")
        nav_button("app_pages/report.py", "Open medical report", ":material/lab_profile:", primary=False)
footer()
