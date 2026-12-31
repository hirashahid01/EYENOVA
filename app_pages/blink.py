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
page_header("Blink tracker", "Approximate blink rate and 20-20-20 break reminders, on your device.", "blink", "emerald", art="test:camera")

st.info(
    "Video never leaves your browser. EyeNova only keeps a numeric summary when you press *Stop & save summary*.",
    title="Privacy",
    icon=":material/lock:",
)

steps(
    [
        "Press **Start camera** and look at the screen normally for a few seconds while the open-eye baseline is set.",
        "Keep working; blinks are counted and your eye openness is drawn as a line (the red dashed line is the "
        "blink threshold).",
        'You get a break reminder: look 6 m (20 ft) away for 20 seconds.',
    ]
)

c1, c2 = st.columns(2)
with c1:
    interval = st.select_slider(
        "Break reminder interval",
        options=[1, 5, 10, 15, 20, 30],
        value=_user_pref("break_minutes", 20),
        format_func=lambda m: f"{m} min",
        help="20 minutes follows the 20-20-20 rule. Shorter intervals are useful for trying the feature.",
    )
with c2:
    ratio = st.slider(
        "Blink sensitivity (threshold as % of open-eye value)",
        55,
        85,
        72,
        1,
        help="Raise it if blinks are missed; lower it if blinks are counted when you are not blinking.",
    )

KEY = "blink_monitor"


def _save_summary() -> None:
    summary = component_value(KEY, "summary")
    if summary:
        set_result("blink", summary)


face_monitor("blink", key=KEY, break_minutes=interval, ear_ratio=ratio / 100, min_distance_cm=35, on_summary=_save_summary)

saved = get_results().get("blink")
if saved:
    with st.container(key="glass_blink_summary"):
        st.subheader("Last saved summary")
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Blinks", saved.get("blinks", 0))
        m2.metric("Blinks / minute", saved["blink_rate_per_min"] if saved.get("blink_rate_per_min") is not None else "—")
        m3.metric("Long eye closures", saved.get("long_closures", 0))
        m4.metric("Break reminders", saved.get("breaks_prompted", 0))
        rate = saved.get("blink_rate_per_min")
        if rate is not None:
            if rate < 8:
                st.warning(
                    'Your blink rate was low. Try slow, full blinks and take regular breaks.',
                    icon=":material/visibility:",
                )
            else:
                st.success("Your blink rate was in a commonly reported range for screen work.", icon=":material/check_circle:")
        st.caption(f"Session length {saved['duration_s']} s. Short sessions give unreliable rates — aim for 3+ minutes.")

with st.expander("How it works"):
    st.markdown("""- Counts blinks from your eyelid landmarks.
- Normal rate is often 15–20 per minute, lower during screen use.
- Not a medical test for dry eye.""")
footer()
