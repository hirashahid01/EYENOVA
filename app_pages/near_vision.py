import html

import streamlit as st

from components.camera_guard import camera_guard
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
    steps,
)
from models.near_vision import N_SIZES, NearTest, font_px, logmar_at_40cm, m_units
from database import db
from utils.state import get_results, set_result

page_theme("glass")
page_header("Near vision · reading card", "N-notation reading test at 40 cm, as used in eye clinics.", "book", "amber", art="test:reading")
require_disclaimer()
cal = require_calibration("app_pages/near_vision.py")
ppm = cal["px_per_mm"]
camera_guard("near_vision", 40)


def _answer(resp: str) -> None:
    t: NearTest | None = st.session_state.get("nv_test")
    if t is None:
        return
    t.answer(resp)
    if t.finished:
        set_result("near_vision", t.result(), t.eye)


def _start(eye: str, correction: str) -> None:
    st.session_state.nv_test = NearTest(eye=eye, correction=correction, variant=db.next_variant("near_vision"))


def _reset() -> None:
    st.session_state.nv_test = None


test: NearTest | None = st.session_state.get("nv_test")
done = get_results().get("near_vision", {})

if test is None:
    test_steps(1)
    with st.container(key="glass_nv_setup"):
        steps([
            "Hold or place the screen **40 cm** (about 16 inches) from your eyes — measure it.",
            "Wear your **reading glasses** if you normally use them for reading.",
            "Passages get smaller. For each one, say whether you can read it **easily**, **with difficulty**, or **not at all**.",
        ])
        c1, c2 = st.columns(2)
        with c1:
            eye = st.segmented_control("Eyes", ["both", "right", "left"], default="both", required=True, key="nv_eye",
                                       format_func={"both": "Both eyes", "right": "Right eye", "left": "Left eye"}.get)
        with c2:
            correction = st.segmented_control("Correction", ["Unaided", "Reading glasses", "Varifocals / bifocals"],
                                              default="Unaided", required=True, key="nv_corr")
        eye_cover_instruction(eye)
        st.button("Start reading test", type="primary", icon=":material/play_arrow:", on_click=_start,
                  args=(eye, correction))
    for e, r in done.items():
        st.success(f"{e.title()}: {('N' + str(r['n_size'])) if r['n_size'] else 'not measurable'} at 40 cm — {r['category']}.",
                   icon=":material/check_circle:")
    if done:
        nav_button("app_pages/colour_vision.py", "Next: colour vision")
elif not test.finished:
    test_steps(2)
    with st.container(key="testscreen_nv"):
        n = test.current_n
        st.progress(test.progress, text=f"Passage {test.index + 1} of {len(N_SIZES)} · N{n}")
        size = font_px(n, ppm)
        st.html(
            '<div class="eyenova-stimulus" style="max-width:100%;padding:22px 26px">'
            f'<p style="margin:0;color:#000;font-family:\'Times New Roman\',Times,serif;font-size:{size:.2f}px;'
            f'line-height:1.25;max-width:640px">{html.escape(test.current_passage)}</p></div>'
        )
        st.caption(f"N{n} · ≈ {m_units(n):.2f} M · ≈ {logmar_at_40cm(n):+.2f} logMAR at 40 cm", text_alignment="center")
        with st.container(horizontal=True, horizontal_alignment="center"):
            st.button("I read it easily", type="primary", icon=":material/check:", on_click=_answer, args=("easy",), key="nv_easy")
            st.button("With difficulty", icon=":material/remove:", on_click=_answer, args=("difficult",), key="nv_hard")
            st.button("Cannot read it", icon=":material/close:", on_click=_answer, args=("cannot",), key="nv_cannot")
        st.button("Cancel", icon=":material/close:", on_click=_reset, key="nv_cancel")

else:
    test_steps(3)
    r = test.result()
    with st.container(key="glass_nv_result"):
        st.subheader("Near vision result")
        c1, c2, c3 = st.columns(3)
        c1.metric("Near acuity", f"N{r['n_size']}" if r["n_size"] else "—")
        c2.metric("M-units", f"{r['m_units']:.2f} M" if r["m_units"] else "—")
        c3.metric("logMAR (40 cm)", f"{r['logmar_40cm']:+.2f}" if r["logmar_40cm"] is not None else "—")
        st.markdown(f"**{r['category']}.** {r['meaning']}")
        if r["n_with_difficulty"]:
            st.caption(f"N{r['n_with_difficulty']} was read with difficulty.")
        age = (st.session_state.get("patient") or {}).get("age")
        if age and age >= 40 and (r["n_size"] or 99) > 6:
            st.info("Reduced near vision after age 40 is most often presbyopia, which reading glasses correct. "
                    "An eye examination can confirm the right strength.", icon=":material/info:")
    with st.container(horizontal=True):
        st.button("Test again", on_click=_reset, icon=":material/restart_alt:")
        nav_button("app_pages/colour_vision.py", "Next: colour vision")

with st.expander("How it works"):
    st.markdown("""- Print size uses the clinic N-scale (N5 = small print, N8 = newspaper).
- Recorded as the smallest print you read easily at 40 cm.
- Distance is measured by you.""")
disclaimer_box()
footer()
