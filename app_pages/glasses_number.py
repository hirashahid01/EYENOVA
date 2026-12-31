import streamlit as st

from ai.quest import AdaptiveAcuityTest
from components.camera_guard import camera_guard
from components.graphics import tumbling_e
from components.keypad import keypad
from components.refraction_ai import refraction_card
from components.ui import (
    disclaimer_box,
    eye_cover_instruction,
    footer,
    nav_button,
    page_header,
    page_theme,
    require_calibration,
    require_disclaimer,
    test_steps,
)
from config.settings import PRESCRIPTION_NOTICE
from database import db
from models.glasses_number import (
    FAR_POINT_CM,
    check_current_glasses,
    drawable_levels,
    estimate,
    format_number,
    needs_clear_point,
    reading_add,
    result_key,
)
from utils.state import get_results, set_result

page_theme("glass")
page_header("Glasses number check", "Estimate your minus number, or check if your current glasses still work.",
            "eye", "teal", art="test:glasses")
require_disclaimer()
cal = require_calibration("app_pages/glasses_number.py")
ppm = cal["px_per_mm"]

_running = st.session_state.get("gn_test")
if _running is not None and _running.finished:
    camera_guard("glasses_clear_point")  # no fixed distance: shows the live distance
else:
    camera_guard("glasses_number", 100 * (_running.distance_m if _running else st.session_state.get("gn_distance") or 3.0))

MAX_STIMULUS_PX = 420.0
STEP_LABELS = ("Far letters", "Clear point", "Result")
KEYMAP = {"ArrowUp": "up", "ArrowRight": "right", "ArrowDown": "down", "ArrowLeft": "left", " ": "unsure"}


def _name(key: str) -> str:
    eye = key.replace("_glasses", "")
    return f"{eye.title()} eye" + (" with glasses" if key.endswith("_glasses") else "")


def _save(result: dict) -> None:
    key = result_key(result["eye"], result["with_glasses"])
    st.session_state.gn_result = result
    set_result("glasses_number", result, key)


def _start(eye: str, distance: float, with_glasses: bool) -> None:
    st.session_state.gn_result = None
    st.session_state.gn_with_glasses = with_glasses
    st.session_state.gn_test = AdaptiveAcuityTest(
        eye=eye, distance_m=distance, px_per_mm=ppm, levels=drawable_levels(distance, ppm, MAX_STIMULUS_PX),
        correction="Glasses (cc)" if with_glasses else "Unaided (sc)", variant=db.next_variant("glasses_number"))


def _answer(direction: str) -> None:
    t: AdaptiveAcuityTest | None = st.session_state.get("gn_test")
    if t is None or t.finished:
        return
    t.answer(direction)
    if t.finished:
        acuity = t.result()
        if st.session_state.get("gn_with_glasses"):
            _save(check_current_glasses(t.eye, acuity))
        elif not needs_clear_point(acuity):
            _save(estimate(t.eye, acuity))


def _undo() -> None:
    t = st.session_state.get("gn_test")
    if t is not None:
        t.undo()


def _reset() -> None:
    st.session_state.gn_test = None
    st.session_state.gn_result = None


def _save_clear_point() -> None:
    choice = st.session_state.get("gn_clear_choice")
    if choice is None:
        st.session_state.gn_error = "Choose one answer first."
        return
    t = st.session_state.gn_test
    _save(estimate(t.eye, t.result(), choice, st.session_state.get("gn_far_cm")))


test: AdaptiveAcuityTest | None = st.session_state.get("gn_test")
result: dict | None = st.session_state.get("gn_result")
done = get_results().get("glasses_number", {})

if test is None:
    test_steps(1, STEP_LABELS)
    st.warning(PRESCRIPTION_NOTICE, title="An estimate, not a prescription", icon=":material/info:")
    with st.container(key="glass_gn_setup"):
        mode = st.segmented_control(
            "What do you want to check?", ["estimate", "current"], default="estimate", required=True, key="gn_mode",
            format_func={"estimate": "Estimate my number (no glasses)", "current": "Check my current glasses"}.get)
        with_glasses = mode == "current"
        c1, c2 = st.columns(2)
        with c1:
            suffix = "_glasses" if with_glasses else ""
            first = "left" if f"right{suffix}" in done and f"left{suffix}" not in done else "right"
            eye = st.segmented_control("Eye to test", ["right", "left"], default=first, required=True,
                                       format_func=_name, key=f"gn_eye_{mode}")
        with c2:
            distance = st.segmented_control("Distance from screen", [3.0, 2.0], default=3.0, required=True,
                                            format_func=lambda d: f"{d:g} m", key="gn_distance",
                                            help="3 m finds smaller numbers. Measure it with a tape.")
        if with_glasses:
            st.markdown("**Wear your distance glasses.** Say which way each E points. Guess if unsure.")
        else:
            st.markdown(
                "**Take off glasses and contact lenses.** You need a **measuring tape**.\n"
                "1. Say which way each E points. Guess if unsure, and don't squint.\n"
                "2. If far letters are blurred, you then measure how far away print stays sharp.")
        eye_cover_instruction(eye)
        if not drawable_levels(distance, ppm, MAX_STIMULUS_PX):
            st.error("This screen cannot draw the letters accurately at this distance. Choose another distance.")
        else:
            st.button(f"I'm {distance:g} m away, start {_name(eye).lower()}", type="primary",
                      icon=":material/play_arrow:", on_click=_start, args=(eye, distance, with_glasses), key="gn_start")
            st.caption("From the chair, use a helper or a wireless keyboard: arrow keys to answer, space = not sure.")
    for key, r in done.items():
        box = {"clear": st.success, "glasses_ok": st.success, "estimate": st.info}.get(r["status"], st.warning)
        box(f"**{_name(key)}:** {r['summary']}")
    if done:
        nav_button("app_pages/results.py", "View results dashboard", ":material/monitoring:", primary=False)

elif not test.finished:
    test_steps(1, STEP_LABELS)
    with st.container(key="testscreen_gn"):
        keypad(list(KEYMAP), key="gn_keys", hint="Keyboard: ← ↑ → ↓ to answer, space = not sure",
               on_press=lambda k: _answer(KEYMAP[k]))
        st.progress(test.progress, text=f"{_name(result_key(test.eye, st.session_state.gn_with_glasses))} · "
                                        f"letter {len(test.trials) + 1}")
        st.html(tumbling_e(test.current_direction, test.current_height_px()))
        st.caption("Which way is the open side of the E pointing?", text_alignment="center")
        with st.container(width=440, key="gn_pad"):
            r1 = st.columns(3)
            r1[1].button("Up", icon=":material/arrow_upward:", on_click=_answer, args=("up",), width="stretch", key="gn_up")
            r2 = st.columns(3)
            r2[0].button("Left", icon=":material/arrow_back:", on_click=_answer, args=("left",), width="stretch", key="gn_left")
            r2[1].button("Not sure", on_click=_answer, args=("unsure",), width="stretch", key="gn_unsure")
            r2[2].button("Right", icon=":material/arrow_forward:", on_click=_answer, args=("right",), width="stretch", key="gn_right")
            r3 = st.columns(3)
            r3[1].button("Down", icon=":material/arrow_downward:", on_click=_answer, args=("down",), width="stretch", key="gn_down")
        with st.container(horizontal=True):
            st.button("Previous", icon=":material/undo:", on_click=_undo, key="gn_prev", disabled=not test.trials,
                      help="Go back and change your last answer")
            st.button("Cancel this test", icon=":material/close:", on_click=_reset, key="gn_cancel")

elif result is None:
    test_steps(2, STEP_LABELS)
    st.subheader(f"{_name(test.eye)}: find your clear point")
    st.markdown(
        "Far letters looked blurred. Now measure how far away print stays sharp, **still without glasses**.\n"
        "1. Keep the other eye covered. Move close to the screen until the print below is **sharp**.\n"
        "2. Move back slowly. **Stop as soon as it starts to blur.**\n"
        "3. Measure from your eye to the screen with the tape.")
    size_px = 4.0 * ppm  # 4 mm type: small enough to show blur, large enough for a normal eye at 1 m
    with st.container(key="testscreen_gn_print"):
        st.html(f'<div class="eyenova-stimulus" style="padding:22px 26px"><p style="font:400 {size_px:.2f}px/1.5 '
                'Arial,Helvetica,sans-serif;margin:0">The small boat crossed the river before noon.<br>'
                "Seven birds sat along the garden wall.</p></div>")
    choice = st.radio(
        "What happened?", ["measured", "far", "never"], index=None, key="gn_clear_choice",
        format_func={"measured": "It was sharp, then started to blur. I measured the distance",
                     "far": "It stayed sharp even 1 metre away",
                     "never": "It was blurry at every distance"}.get)
    if choice == "measured":
        st.number_input("Distance where blur starts (cm)", min_value=FAR_POINT_CM[0], max_value=FAR_POINT_CM[1],
                        value=40, step=1, key="gn_far_cm")
    if st.session_state.pop("gn_error", None):
        st.error("Choose one answer first.")
    with st.container(horizontal=True):
        st.button("Show my result", type="primary", icon=":material/check:", on_click=_save_clear_point, key="gn_show")
        st.button("Cancel this test", icon=":material/close:", on_click=_reset, key="gn_cancel2")

else:
    test_steps(3, STEP_LABELS)
    r = result
    with st.container(key="glass_gn_result"):
        st.subheader(f"{_name(result_key(r['eye'], r['with_glasses']))} result")
        c1, c2, c3 = st.columns(3)
        if r["with_glasses"]:
            c1.metric("With your glasses", {"glasses_ok": "Clear", "glasses_weak": "Slightly blurred"}.get(r["status"], "Blurred"))
        elif r["status"] == "no_number":
            c1.metric("Approximate number", "Can't tell")
        else:
            c1.metric("Approximate number", "None found" if r["status"] == "clear" else format_number(r["number"]))
        if r["status"] == "estimate":
            c2.metric("Likely range", f"{format_number(r['low'])} to {format_number(r['high'])}")
        c3.metric("Distance vision", r["snellen_metric"])
        st.markdown(f"**{r['summary']}**")
        (st.info if r["status"] in ("clear", "glasses_ok", "estimate") else st.warning)(r["advice"])
        if not r["with_glasses"]:
            age = (st.session_state.get("patient") or {}).get("age")
            add = reading_add(age)
            if add:
                st.markdown(f"**Reading glasses:** people aged {age} typically need about **+{add:.2f}** added for "
                            "reading. This is typical for your age, not measured.")
            else:
                st.caption("Over 40? Reading usually needs a separate plus number. Try the near vision test.")
            ast = (get_results().get("astigmatism") or {}).get(r["eye"]) or {}
            if ast.get("status") in ("possible_astigmatism", "irregular_pattern"):
                st.warning("Your astigmatism test showed a possible cylinder number. This check cannot measure it, "
                           "so the estimate is less reliable.", icon=":material/warning:")
            st.warning(PRESCRIPTION_NOTICE, title="Do not order glasses from this", icon=":material/do_not_disturb_on:")
    if not r["with_glasses"]:
        refraction_card(get_results(), st.session_state.get("patient"))
    with st.container(horizontal=True):
        st.button("Test the other eye or repeat", type="primary", on_click=_reset, icon=":material/arrow_forward:",
                  key="gn_again")
        nav_button("app_pages/results.py", "View results dashboard", ":material/monitoring:", primary=False)

with st.expander("How it works"):
    st.markdown("""- **Far letters:** more blur at a distance means a higher minus number.
- **Clear point:** a short-sighted eye sees sharply only up to a certain distance. 100 ÷ that distance in cm ≈ the number. Example: 50 cm ≈ -2.00.
- You get a number only if both methods agree.
- It cannot measure plus numbers, cylinder (astigmatism) or axis.
- It has not been clinically validated.""")
disclaimer_box()
footer()
