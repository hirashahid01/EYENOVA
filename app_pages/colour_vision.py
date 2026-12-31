import random

import numpy as np
import streamlit as st

from components.camera_guard import camera_guard
from components.ui import test_steps, page_theme, nav_button, disclaimer_box, footer, page_header, require_disclaimer, steps
from database import db
from models.colour_vision import NO_NUMBER, evaluate, plate_set
from utils.plates import generate_plate
from utils.state import get_results, set_result

page_theme("glass")
page_header(
    "Colour vision",
    "Read the number hidden in each dot plate. Both eyes open.",
    "drop",
    "rose",
    art="test:colour",
)
require_disclaimer()
camera_guard("colour_vision", 62)


@st.cache_data(show_spinner="Rendering plate…", max_entries=16)
def plate_image(answer: str, kind: str, seed: int) -> np.ndarray:
    return generate_plate(answer, kind, seed, size=440)


def _plates():
    return plate_set(st.session_state.get("cv_variant", 0))


def _answer(plate_id: int, value: str) -> None:
    st.session_state.cv_responses[plate_id] = value
    st.session_state.cv_index += 1
    if st.session_state.cv_index >= len(_plates()):
        res = evaluate(st.session_state.cv_responses, _plates())
        res["question_set"] = st.session_state.cv_variant + 1
        set_result("colour_vision", res)


def _start() -> None:
    st.session_state.cv_variant = db.next_variant("colour_vision")
    st.session_state.cv_index = 0
    st.session_state.cv_responses = {}


def _previous() -> None:
    if st.session_state.get("cv_index", 0) > 0:
        st.session_state.cv_index -= 1
        st.session_state.cv_responses.pop(_plates()[st.session_state.cv_index].plate_id, None)


def _reset() -> None:
    st.session_state.pop("cv_index", None)
    st.session_state.pop("cv_responses", None)


idx = st.session_state.get("cv_index")

if idx is None:
    test_steps(1)
    with st.container(key="glass_cv_setup"):
        st.subheader("Before you start")
        steps(
            [
                "Turn screen brightness up and switch **off** night mode, True Tone, blue-light or colour filters.",
                "Sit at a normal reading distance (about 50–75 cm). Keep both eyes open; wear your usual glasses.",
                "You will see 8 plates. Choose the number you see, or **I can't see a number**.",
                "Take about 3 seconds per plate — answer with your first impression.",
            ]
        )
        st.button("Start colour vision test", type="primary", icon=":material/play_arrow:", on_click=_start)
    if get_results().get("colour_vision"):
        st.success("Colour vision test completed this session.", icon=":material/check_circle:")
elif idx < len(_plates()):
    test_steps(2)
    with st.container(key="testscreen_cv"):
        plates = _plates()
        plate = plates[idx]
        st.progress(idx / len(plates), text=f"Plate {idx + 1} of {len(plates)} · question set {st.session_state.cv_variant + 1} of 25")
        _, mid, _ = st.columns([1, 2, 1])
        with mid:
            st.image(plate_image(plate.answer, plate.kind, plate.seed), width=380, alt=f"Colour dot plate {idx + 1} of {len(plates)}")
        options = list(plate.options)
        random.Random(plate.seed).shuffle(options)
        st.markdown("**What number do you see?**", text_alignment="center")
        with st.container(horizontal=True, horizontal_alignment="center"):
            for opt in options + [NO_NUMBER]:
                st.button(opt, on_click=_answer, args=(plate.plate_id, opt), key=f"cv_{plate.plate_id}_{opt}")
        with st.container(horizontal=True):
            st.button("Previous plate", icon=":material/undo:", on_click=_previous, key="cv_prev", disabled=idx == 0)
            st.button("Restart test", icon=":material/restart_alt:", on_click=_reset, key="cv_restart")

else:
    test_steps(3)
    res = get_results().get("colour_vision") or evaluate(st.session_state.cv_responses, _plates())
    with st.container(key="glass_cv_result"):
        st.subheader("Your colour vision screening result")
        if res["status"] == "invalid":
            st.warning(res["summary"], icon=":material/warning:")
        elif res["status"] == "possible_difficulty":
            st.warning(res["summary"], icon=":material/palette:")
        else:
            st.success(res["summary"], icon=":material/check_circle:")
        c1, c2, c3 = st.columns(3)
        c1.metric("Control plates", "Correct" if res["control_correct"] else "Missed")
        c2.metric("Red-green plates", f"{res['red_green_correct']} / {res['red_green_total']}")
        c3.metric("Blue-yellow plates", f"{res['blue_yellow_correct']} / {res['blue_yellow_total']}")
        st.caption(
            "This is a screening result, not a diagnosis. If a difficulty is suggested, an optometrist can confirm it "
            "with standardised clinical tests."
        )
    with st.container(horizontal=True):
        st.button("Repeat test", icon=":material/restart_alt:", on_click=_reset)
        nav_button("app_pages/amsler.py", "Next: Amsler grid", ":material/arrow_forward:")

with st.expander("How it works"):
    st.markdown("""- Original EyeNova plates, made for screens.
- Not official Ishihara plates; not clinically validated.
- Screen colours and filters can change the result.""")
disclaimer_box()
footer()
