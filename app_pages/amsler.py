import streamlit as st

from components.camera_guard import camera_guard
from components.graphics import amsler_grid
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
    urgent_care_box,
)
from models.amsler import QUESTIONS, REGIONS, evaluate_eye, grid_geometry
from utils.state import get_results, set_result

page_theme("glass")
page_header("Amsler grid", "Check the centre of your vision for distortion or missing areas.", "grid", "indigo", art="test:grid")
require_disclaimer()
cal = require_calibration("app_pages/amsler.py")
camera_guard("amsler", grid_geometry(
    cal["px_per_mm"], 320 if st.session_state.get("am_size") == "small" else 680)["distance_cm"])

done = get_results().get("amsler", {})

test_steps(1 + sum(1 for _e in ("right", "left") if _e in done), ("Set up", "First eye", "Both eyes"))
with st.container(key="glass_am_setup"):
    c1, c2 = st.columns(2)
    with c1:
        eye = st.segmented_control(
            "Eye to test",
            ["right", "left"],
            default="left" if "right" in done and "left" not in done else "right",
            format_func=lambda e: f"{e.title()} eye",
            required=True,
            key="am_eye",
        )
    with c2:
        size_mode = st.segmented_control(
            "Grid size",
            ["standard", "small"],
            default="standard",
            format_func=lambda m: "Standard 10 cm grid" if m == "standard" else "Fit a small screen",
            required=True,
            key="am_size",
        )

geo = grid_geometry(cal["px_per_mm"], 680 if size_mode == "standard" else 320)
eye_cover_instruction(eye)
st.markdown(
    f"Wear your **reading glasses** if you use them. Hold your eye about **{geo['distance_cm']:.0f} cm** from the "
    "screen (each square then covers 1° of vision). **Keep looking at the central dot** the whole time and, "
    "without moving your eye, notice the rest of the grid."
)
if geo["square_mm"] < 5:
    st.caption(f"Squares are {geo['square_mm']:.1f} mm here, so the viewing distance has been shortened to match.")

with st.container(key="testscreen_am"):
    st.html(amsler_grid(geo["square_px"]))

with st.form(key=f"am_form_{eye}"):
    st.subheader(f"{eye.title()} eye — what did you notice?")
    answers = {}
    for qid, text in QUESTIONS.items():
        val = st.segmented_control(text, ["Yes", "No"], key=f"am_{eye}_{qid}")
        answers[qid] = val
    regions = st.pills(
        "If you noticed anything, where was it? (optional)",
        list(REGIONS),
        selection_mode="multi",
        key=f"am_{eye}_regions",
    )
    submitted = st.form_submit_button("Save answers for this eye", type="primary")

if submitted:
    if any(v is None for v in answers.values()):
        st.error("Please answer every question with Yes or No.")
    else:
        result = evaluate_eye({k: v == "Yes" for k, v in answers.items()}, regions)
        set_result("amsler", result, eye)
        done = get_results().get("amsler", {})

for e in ("right", "left"):
    r = done.get(e)
    if not r:
        continue
    if r["status"] == "abnormality_reported":
        st.warning(f"**{e.title()} eye:** {r['summary']}", icon=":material/warning:")
    else:
        st.success(f"**{e.title()} eye:** {r['summary']}", icon=":material/check_circle:")

if any(r["status"] == "abnormality_reported" for r in done.values()):
    st.error(
        'Wavy lines or gaps can be an early sign of a macula problem. See an eye doctor within days — today if it is sudden.',
        title="Please have this checked",
        icon=":material/emergency:",
    )
    urgent_care_box()

if "right" in done and "left" in done:
    nav_button("app_pages/astigmatism.py", "Next: astigmatism screening", ":material/arrow_forward:")

with st.expander("How it works"):
    st.markdown("""- Checks the centre of your vision (the macula).
- Your brain can hide small gaps, so a normal result is not a guarantee.
- Glare or a dirty screen can look like blur.""")
disclaimer_box()
footer()
