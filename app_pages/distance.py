import streamlit as st

from components.face_monitor import face_monitor
from components.keypad import component_value
from components.ui import footer, page_header, page_theme, steps
from utils.state import get_results, set_result


def _user_pref(name: str, default):
    u = st.session_state.get("user")
    if not u:
        return default
    from database import db

    rec = db.get_user(u["id"]) or {}
    return (rec.get("prefs") or {}).get(name, default)

page_theme("dark")
page_header(
    "Screen distance monitoring",
    "On-device face tracking estimates how far you sit from the screen.",
    "camera",
    "sky",
    art="test:camera",
)

st.info(
    'Video stays **in your browser**. Nothing is uploaded or saved.',
    title="Privacy",
    icon=":material/lock:",
)

steps(
    [
        "Press **Start camera** and allow camera access when your browser asks.",
        'Sit at a measured distance (e.g. 50 cm), type it in, and press **Calibrate**.',
        "Work normally. A red warning appears when you are closer than the minimum distance.",
    ]
)

min_cm = st.slider(
    "Warn me when I'm closer than (cm)",
    30,
    90,
    _user_pref("min_distance_cm", 50),
    5,
    help="Common ergonomic guidance for desktop monitors is about 50–75 cm (an arm's length).",
)

KEY = "distance_monitor"


def _save_summary() -> None:
    summary = component_value(KEY, "summary")
    if summary:
        set_result("distance", summary)


face_monitor("distance", key=KEY, min_distance_cm=min_cm, on_summary=_save_summary)

saved = get_results().get("distance")
if saved:
    with st.container(key="glass_distance_summary"):
        st.subheader("Last saved summary")
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Average distance", f"{saved['avg_distance_cm']} cm" if saved.get("avg_distance_cm") else "—")
        c2.metric("Closest", f"{saved['min_distance_cm']} cm" if saved.get("min_distance_cm") else "—")
        c3.metric("Time too close", f"{saved['too_close_pct']} %" if saved.get("too_close_pct") is not None else "—")
        c4.metric("Calibrated", "Yes" if saved.get("calibrated") else "No (rough)")
        st.caption(f"Session length {saved['duration_s']} s · face detected {saved['face_detected_pct']} % of frames.")

with st.expander("How it works"):
    st.markdown("""- Uses the size of your iris (about 11.7 mm) in the camera image.
- Calibrate for better accuracy (about ±10%).
- Needs internet the first time to load the face model.""")
footer()
