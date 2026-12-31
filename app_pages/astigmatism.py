import streamlit as st

from components.camera_guard import camera_guard
from components.graphics import clock_dial
from components.ui import (
    test_steps,
    page_theme,
    nav_button,
    disclaimer_box,
    eye_cover_instruction,
    footer,
    page_header,
    require_calibration,
    require_disclaimer,
)
from config.settings import PRESCRIPTION_NOTICE
from models.astigmatism import HOURS, evaluate
from utils.state import get_results, set_result

page_theme("glass")
page_header("Astigmatism screening", "Do some lines on the clock dial look darker or sharper?", "dial", "violet", art="test:fan")
require_disclaimer()
cal = require_calibration("app_pages/astigmatism.py")
camera_guard("astigmatism", 100)
done = get_results().get("astigmatism", {})

test_steps(1 + sum(1 for _e in ("right", "left") if _e in done), ("Set up", "First eye", "Both eyes"))
eye = st.segmented_control(
    "Eye to test",
    ["right", "left"],
    default="left" if "right" in done and "left" not in done else "right",
    format_func=lambda e: f"{e.title()} eye",
    required=True,
    key="as_eye",
)
eye_cover_instruction(eye)
st.markdown(
    'Wear your distance glasses. Sit 1 metre away. Look at the centre dot and compare the lines.'
)

diameter_px = min(90 * cal["px_per_mm"], 520)  # ~9 cm dial (≈5° at 1 m)
with st.container(key="testscreen_as"):
    st.html(clock_dial(diameter_px))

with st.form(key=f"as_form_{eye}"):
    st.subheader(f"{eye.title()} eye")
    choice = st.segmented_control(
        "How do the lines look?",
        ["equal", "different", "unsure"],
        format_func={
            "equal": "All equally dark and sharp",
            "different": "Some look darker or sharper",
            "unsure": "Not sure",
        }.get,
        key=f"as_{eye}_choice",
    )
    hours = st.pills(
        "If some look darker, which numbers? (select all that apply)",
        list(HOURS),
        selection_mode="multi",
        key=f"as_{eye}_hours",
    )
    submitted = st.form_submit_button("Save answer for this eye", type="primary")

if submitted:
    if choice is None:
        st.error("Please choose how the lines look.")
    else:
        set_result("astigmatism", evaluate(choice, hours or []), eye)
        done = get_results().get("astigmatism", {})

for e in ("right", "left"):
    r = done.get(e)
    if r:
        box = st.warning if r["status"] in ("possible_astigmatism", "irregular_pattern") else st.info if r["status"] == "inconclusive" else st.success
        box(f"**{e.title()} eye:** {r['summary']}")

st.caption(PRESCRIPTION_NOTICE)
if "right" in done and "left" in done:
    nav_button("app_pages/contrast.py", "Next: contrast sensitivity", ":material/arrow_forward:")

with st.expander("How it works"):
    st.markdown("""- Astigmatism makes lines in one direction look darker.
- This test cannot measure astigmatism power.
- Strong blur from other causes can hide it.""")
disclaimer_box()
footer()
