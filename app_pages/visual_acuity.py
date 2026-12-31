import streamlit as st

from components.camera_guard import camera_guard
from components.graphics import etdrs_line, tumbling_e
from components.keypad import keypad
from components.theme import colour
from components.ui import (
    test_steps,
    page_theme,
    disclaimer_box,
    eye_cover_instruction,
    footer,
    nav_button,
    page_header,
    require_calibration,
    require_disclaimer,
)
from models.visual_acuity import (
    AcuityTest,
    measurable_levels,
    optotype_height_px,
    pinhole_interpretation,
    result_key,
)
from ai.quest import AdaptiveAcuityTest
from database import db
from utils.state import get_results, set_result

page_theme("glass")
page_header(
    "Visual acuity · ETDRS method",
    "Clinic-style logMAR chart with crowded lines, monocular and binocular testing, and pinhole retest.",
    "eye",
    "teal",
    art="test:acuity",
)
require_disclaimer()
cal = require_calibration("app_pages/visual_acuity.py")
ppm = cal["px_per_mm"]

_running = st.session_state.get("va_test")
camera_guard("visual_acuity",
             100 * (_running.distance_m if _running else st.session_state.get("va_distance_choice") or 3.0))

MAX_STIMULUS_PX = 420.0
KEYMAP = {"ArrowUp": "up", "ArrowRight": "right", "ArrowDown": "down", "ArrowLeft": "left", " ": "unsure"}
EYE_LABEL = {"right": "Right eye (RE / OD)", "left": "Left eye (LE / OS)", "both": "Both eyes (BE / OU)"}


def _short(eye: str) -> str:
    return {"right": "Right eye", "left": "Left eye", "both": "Both eyes"}[eye]


def _answer(direction: str) -> None:
    test: AcuityTest | None = st.session_state.get("va_test")
    if test is None or test.finished:
        return
    test.answer(direction)
    if test.finished:
        set_result("visual_acuity", test.result(), result_key(test.eye, test.pinhole))


def _start(eye: str, distance: float, correction: str, presentation: str, pinhole: bool = False) -> None:
    levels = measurable_levels(distance, ppm, MAX_STIMULUS_PX)
    common = dict(eye=eye, distance_m=distance, px_per_mm=ppm, correction=correction, levels=levels,
                  pinhole=pinhole, variant=db.next_variant("visual_acuity"))
    if presentation == "adaptive":
        st.session_state.va_test = AdaptiveAcuityTest(**common)
    else:
        st.session_state.va_test = AcuityTest(presentation=presentation, **common)


def _pinhole(test: AcuityTest) -> None:
    _start(test.eye, test.distance_m, test.correction, test.presentation, pinhole=True)


def _reset() -> None:
    st.session_state.va_test = None


def _undo() -> None:
    t: AcuityTest | None = st.session_state.get("va_test")
    if t is not None:
        t.undo()


test: AcuityTest | None = st.session_state.get("va_test")
done = get_results().get("visual_acuity", {})

if test is None:
    test_steps(1)
    with st.container(key="glass_va_setup"):
        st.subheader("Test set-up")
        default_eye = next((e for e in ("right", "left", "both") if e not in done), "right")
        eye = st.segmented_control("Eye to test", ["right", "left", "both"], default=default_eye,
                                   format_func=EYE_LABEL.get, required=True, key="va_eye_choice")
        c1, c2 = st.columns(2)
        with c1:
            distance = st.segmented_control(
                "Test distance", [4.0, 3.0, 2.0, 1.5, 1.0], default=3.0, format_func=lambda d: f"{d:g} m",
                required=True, help="ETDRS charts are used at 4 m; 3 m is a common clinic distance.",
                key="va_distance_choice",
            )
        with c2:
            correction = st.segmented_control(
                "Correction worn", ["Unaided (sc)", "Glasses (cc)", "Contact lenses (cc)"], default="Unaided (sc)",
                required=True, key="va_correction_choice",
                help="sc = sine correctione (without correction), cc = cum correctione (with correction).",
            )
        presentation = st.segmented_control(
            "Test method", ["line", "adaptive", "single"], default="line", required=True, key="va_presentation",
            format_func={"line": "ETDRS chart (clinical standard)", "adaptive": "AI adaptive (Bayesian QUEST+)",
                         "single": "Single optotype"}.get,
            help="ETDRS = clinic chart. AI adaptive = the computer picks each letter size to learn your acuity "
                 "fastest and gives a 95% range. Single optotype can overestimate acuity.",
        )
        if presentation == "adaptive":
            st.caption("AI adaptive: about 12–30 letters. Each answer updates a probability model of your acuity.")
        if distance < 2:
            st.warning("Short distances are less standard: long-sighted and presbyopic people may score worse, "
                       "short-sighted people better, than at 3–6 m.", icon=":material/info:")
        levels = measurable_levels(distance, ppm, MAX_STIMULUS_PX)
        if not levels:
            st.error("This screen cannot draw the optotypes accurately at this distance. Choose another distance.")
        else:
            big = optotype_height_px(levels[0], distance, ppm)
            st.caption(f"Chart range on this screen: {levels[0]:+.1f} to {levels[-1]:+.1f} logMAR "
                       f"({len(levels)} lines, largest E {big:.0f} px). Five optotypes per line, 0.1 log steps.")
            st.markdown(
                "**How to answer:** pick the direction of the marked E, left to right. Guess if unsure. "
                f"From {distance:g} m, use a helper or the **arrow keys** (space = not sure)."
            )
            eye_cover_instruction(eye)
            st.button(f"I'm {distance:g} m away and ready — start {_short(eye).lower()}", type="primary",
                      icon=":material/play_arrow:", on_click=_start,
                      args=(eye, distance, correction, presentation))
    for key, r in done.items():
        tag = " with pinhole" if r.get("pinhole") else ""
        st.success(f"{_short(r['eye'])}{tag}: {r['logmar']:.2f} logMAR ({r['snellen_metric']}, {r['snellen_imperial']}).",
                   icon=":material/check_circle:")
    if "right" in done and "left" in done:
        nav_button("app_pages/near_vision.py", "Next: near vision test")
elif not test.finished:
    test_steps(2)
    with st.container(key="testscreen_va"):
        keypad(list(KEYMAP), key="va_keys", hint="Keyboard: ← ↑ → ↓ to answer, space = not sure",
               on_press=lambda k: _answer(KEYMAP[k]))
        tag = " · PINHOLE" if test.pinhole else ""
        if test.presentation == "adaptive":
            st.progress(test.progress, text=f"{_short(test.eye)}{tag} · AI adaptive · letter {len(test.trials) + 1} · "
                                            f"size {test.current_logmar:+.2f} logMAR")
        else:
            st.progress(test.progress, text=f"{_short(test.eye)}{tag} · line {test.line_index + 1} of {len(test.levels)} "
                                            f"({test.current_logmar:+.1f} logMAR) · optotype {test.letter_index + 1} of 5")
        if test.presentation == "line":
            st.html(etdrs_line(test.orientations[test.line_index], test.current_height_px(), test.letter_index))
            st.caption("Which way does the **marked** E point?", text_alignment="center")
        else:
            st.html(tumbling_e(test.current_direction, test.current_height_px()))
            st.caption("Which way is the open side of the E pointing?", text_alignment="center")

        with st.container(width=440, key="va_pad"):
            r1 = st.columns(3)
            r1[1].button("Up", icon=":material/arrow_upward:", on_click=_answer, args=("up",), width="stretch", key="va_up")
            r2 = st.columns(3)
            r2[0].button("Left", icon=":material/arrow_back:", on_click=_answer, args=("left",), width="stretch", key="va_left")
            r2[1].button("Not sure", on_click=_answer, args=("unsure",), width="stretch", key="va_unsure")
            r2[2].button("Right", icon=":material/arrow_forward:", on_click=_answer, args=("right",), width="stretch", key="va_right")
            r3 = st.columns(3)
            r3[1].button("Down", icon=":material/arrow_downward:", on_click=_answer, args=("down",), width="stretch", key="va_down")
        with st.container(horizontal=True):
            st.button("Previous", icon=":material/undo:", on_click=_undo, key="va_prev", disabled=not test.responses,
                      help="Go back and change your last answer")
            st.button("Cancel this test", icon=":material/close:", on_click=_reset, key="va_cancel")

else:
    test_steps(3)
    r = test.result()
    with st.container(key="glass_va_result"):
        st.subheader(f"{_short(test.eye)} result{' — pinhole' if test.pinhole else ''}")
        c1, c2, c3, c4 = st.columns(4)
        prefix = "≤ " if r["ceiling_reached"] else ""
        c1.metric("logMAR", f"{prefix}{r['logmar']:.2f}")
        c2.metric("Snellen (6 m)", r["snellen_metric"])
        c3.metric("Snellen (20 ft)", r["snellen_imperial"])
        c4.metric("Decimal", f"{r['decimal']:.2f}")
        st.markdown(f"**{r['category']}.** {r['meaning']}")
        if r["ceiling_reached"]:
            st.caption("You read every line this screen can draw; your acuity may be even better.")
        if r["worse_than_chart"]:
            st.warning("The largest line could not be read. Arrange an eye examination.", icon=":material/warning:")
        if test.presentation == "adaptive":
            lo, hi = r["ci95"]
            if r["ceiling_reached"]:
                st.markdown("**AI confidence:** your acuity is better than the smallest letter this screen can "
                            f"draw ({r['smallest_line']:+.1f} logMAR).")
            elif r["worse_than_chart"]:
                st.markdown("**AI confidence:** your acuity is worse than the largest letter on this screen.")
            else:
                st.markdown(f"**AI confidence:** 95% range **{lo:+.2f} to {hi:+.2f} logMAR** "
                            f"(±{r['posterior_sd']:.2f}).")
            hist = test.history
            if hist:
                import altair as alt
                import pandas as pd

                df = pd.DataFrame(hist)
                band = alt.Chart(df).mark_area(opacity=0.25, color="#6FB3B6").encode(
                    x=alt.X("trial:Q", title="Letter number"),
                    y=alt.Y("ci_low:Q", title="Acuity estimate (logMAR)"), y2="ci_high:Q")
                line = alt.Chart(df).mark_line(point=True, color=colour("primary")).encode(x="trial:Q", y="estimate:Q")
                st.altair_chart((band + line).properties(height=240), width="stretch")
                st.caption("How the AI's estimate (line) and its 95% range (band) narrowed with each answer.")
            st.caption(f"{r['correct']} of {r['presented']} letters correct · {r['distance_m']:g} m · {r['correction']} · "
                       "Bayesian adaptive estimate (QUEST+, posterior mean).")
        else:
            st.caption(f"{r['correct']} of {r['presented']} optotypes correct · {r['distance_m']:g} m · {r['correction']} · "
                       f"{'crowded ETDRS line' if test.presentation == 'line' else 'single optotype'} · "
                       "letter-by-letter scoring (0.02 logMAR per optotype).")
        if test.pinhole:
            msg = pinhole_interpretation(done.get(test.eye), r)
            if msg:
                st.info(msg, title="Pinhole interpretation", icon=":material/lens:")
    with st.container(horizontal=True):
        if not test.pinhole and r["logmar"] > 0.2 and test.eye != "both":
            st.button("Retest with pinhole", type="primary", on_click=_pinhole, args=(test,),
                      icon=":material/lens:", key="va_pinhole_btn")
        st.button("Test another eye", type="secondary" if r["logmar"] > 0.2 else "primary",
                  on_click=_reset, icon=":material/arrow_forward:")
        st.button("Repeat this test", on_click=_reset, icon=":material/restart_alt:")
        nav_button("app_pages/results.py", "View results dashboard", ":material/monitoring:", primary=False)
    if not test.pinhole and r["logmar"] > 0.2 and test.eye != "both":
        st.markdown(
            "**Pinhole test:** poke a 1–2 mm hole in card, hold it close to the tested eye, and retest. "
            "Better by 2+ lines = glasses will likely help."
        )

with st.expander("How it works"):
    st.markdown("""- Uses the clinic E chart (ETDRS method): 5 letters per line.
- Each correct letter counts: 0.00 logMAR = 6/6 (20/20).
- **AI adaptive mode:** a Bayesian model (QUEST+) picks the most informative letter size each time.
- The pinhole test checks if glasses could help.
- Cannot give a glasses prescription.""")
disclaimer_box()
footer()
