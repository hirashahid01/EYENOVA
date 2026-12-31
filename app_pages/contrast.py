import streamlit as st

from components.camera_guard import camera_guard
from components.graphics import contrast_letter
from components.keypad import keypad
from components.ui import test_steps, page_theme, nav_button, disclaimer_box, footer, page_header, require_calibration, require_disclaimer, steps
from models.contrast import SLOAN_LETTERS, VIEWING_DISTANCE_M, ContrastTest, build_levels, letter_height_mm
from database import db
from utils.state import get_results, set_result

page_theme("glass")
page_header("Contrast sensitivity", "Name the letters as they fade. Pelli-Robson style.", "contrast", "slate", art="test:contrast")
require_disclaimer()
cal = require_calibration("app_pages/contrast.py")
camera_guard("contrast", 100 * VIEWING_DISTANCE_M)

UNSURE = "Can't see"
KEYS = list(SLOAN_LETTERS) + [" "]


def _answer(letter: str) -> None:
    test: ContrastTest | None = st.session_state.get("cs_test")
    if test is None or test.finished:
        return
    test.answer(letter)
    if test.finished:
        set_result("contrast", test.result(), test.eye)


def _start(eye: str) -> None:
    st.session_state.cs_test = ContrastTest(eye=eye, variant=db.next_variant("contrast"))


def _reset() -> None:
    st.session_state.cs_test = None


height_px = letter_height_mm(VIEWING_DISTANCE_M) * cal["px_per_mm"]
test: ContrastTest | None = st.session_state.get("cs_test")
done = get_results().get("contrast", {})

if test is None:
    test_steps(1)
    levels = build_levels()
    with st.container(key="glass_cs_setup"):
        steps(
            [
                f"Sit **{VIEWING_DISTANCE_M:g} metre** from the screen, wearing your usual glasses.",
                "Set screen brightness to maximum and avoid reflections on the screen.",
                'Letters get fainter every 3 letters. Pick the letter you see — guess if unsure. A keyboard works too.',
            ]
        )
        eye = st.segmented_control(
            "Eyes", ["both", "right", "left"], default="both", required=True, key="cs_eye_choice",
            format_func=lambda e: "Both eyes" if e == "both" else f"{e.title()} eye only",
        )
        st.caption(
            f"This display can show {len(levels)} distinct contrast levels, from 100 % down to "
            f"{levels[-1]['achieved_contrast'] * 100:.2f} % (log CS {levels[-1]['achieved_logcs']:.2f}). "
            f"Letters are {height_px:.0f} px high (2.8° at 1 m)."
        )
        st.button("Start contrast test", type="primary", icon=":material/play_arrow:", on_click=_start, args=(eye,))
    for e, r in done.items():
        who = "Both eyes" if e == "both" else e.title() + " eye"
        value = "not measurable" if r["logcs"] is None else "{:.2f} log CS".format(r["logcs"])
        st.success(f"{who}: {r['category']} ({value}).", icon=":material/check_circle:")
elif not test.finished:
    test_steps(2)
    with st.container(key="testscreen_cs"):
        keypad(KEYS, key="cs_keys", hint="Keyboard: type the letter, space = can't see",
               on_press=lambda k: _answer(UNSURE if k == " " else k))
        lvl = test.current_level
        st.progress(test.progress, text=f"Level {test.level_index + 1} of {len(test.levels)} · letter {test.letter_index + 1} of 3")
        st.html(contrast_letter(test.current_letter, lvl["grey"], height_px))
        st.markdown("**Which letter is this?**", text_alignment="center")
        with st.container(horizontal=True, horizontal_alignment="center"):
            for letter in SLOAN_LETTERS:
                st.button(letter, on_click=_answer, args=(letter,), key=f"cs_{letter}")
            st.button(UNSURE, on_click=_answer, args=(UNSURE,), key="cs_unsure")
        st.button("Cancel test", icon=":material/close:", on_click=_reset, key="cs_cancel")

else:
    test_steps(3)
    r = test.result()
    with st.container(key="glass_cs_result"):
        st.subheader("Contrast sensitivity result")
        c1, c2, c3 = st.columns(3)
        c1.metric("log CS", "—" if r["logcs"] is None else f"{'≥ ' if r['ceiling_reached'] else ''}{r['logcs']:.2f}")
        c2.metric("Faintest contrast read", "—" if r["logcs"] is None else f"{10 ** -r['logcs'] * 100:.1f} %")
        c3.metric("Letters correct", f"{r['correct']} / {r['presented']}")
        st.markdown(f"**{r['category']}.** {r['meaning']}")
        if r["ceiling_reached"]:
            st.caption(f"You reached this screen's limit (log CS {r['screen_limit_logcs']:.2f}); true sensitivity may be higher.")
    with st.container(horizontal=True):
        st.button("Test again", on_click=_reset, icon=":material/restart_alt:")
        nav_button("app_pages/results.py", "View results dashboard", ":material/monitoring:")

with st.expander("Screen limits"):
    st.markdown("""- Use full brightness and avoid glare.
- Most screens can show contrast down to about 1%.
- Treat the result as approximate.""")
disclaimer_box()
footer()
