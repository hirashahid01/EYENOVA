import streamlit as st

from components.graphics import bank_card, ruler
from components.ui import page_theme, nav_button, footer, page_header, steps
from config.settings import CARD_WIDTH_MM, DEFAULT_PX_PER_MM
from models.calibration import MAX_CARD_PX, MIN_CARD_PX, calibrate_from_card

page_theme("glass")
page_header(
    "Screen calibration",
    "Match the rectangle to a real bank card so EyeNova can draw true physical sizes.",
    "card",
    "sky",
    art="test:calibration",
)

steps(
    [
        "Hold a bank card (or any standard ID-1 card: credit, debit, ID, library card) flat against the screen.",
        "Line up the **left edge** of the card with the left edge of the blue rectangle.",
        "Adjust the slider (use the − / + buttons for fine steps) until the rectangle is **exactly** as wide as the card.",
        "Press **Save calibration**. Don't change browser zoom afterwards — if you do, calibrate again.",
    ]
)

if "cal_width" not in st.session_state:
    saved = st.session_state.get("calibration")
    st.session_state.cal_width = float(round(saved["card_width_px"] if saved else CARD_WIDTH_MM * DEFAULT_PX_PER_MM))


def _nudge(delta: float) -> None:
    st.session_state.cal_width = float(min(max(st.session_state.cal_width + delta, MIN_CARD_PX), MAX_CARD_PX))


with st.container(key="glass_calibration"):
    st.html(bank_card(st.session_state.cal_width))
    with st.container(horizontal=True, vertical_alignment="bottom"):
        st.button("", icon=":material/remove:", on_click=_nudge, args=(-1,), help="Make narrower by 1 pixel", key="cal_minus")
        st.slider(
            "Rectangle width (CSS pixels)",
            min_value=float(MIN_CARD_PX),
            max_value=float(MAX_CARD_PX),
            step=0.5,
            key="cal_width",
            width="stretch",
        )
        st.button("", icon=":material/add:", on_click=_nudge, args=(1,), help="Make wider by 1 pixel", key="cal_plus")

    cal = calibrate_from_card(st.session_state.cal_width)
    c1, c2, c3 = st.columns(3)
    c1.metric("Pixels per mm", f"{cal.px_per_mm:.3f}")
    c2.metric("Implied CSS pixels per inch", f"{cal.px_per_mm * 25.4:.0f}")
    c3.metric("Card width", f"{CARD_WIDTH_MM} mm")

    if st.button("Save calibration", type="primary", icon=":material/check:"):
        st.session_state.calibration = cal.to_dict()
        st.toast("Calibration saved")
        st.rerun()

saved = st.session_state.get("calibration")
if saved:
    st.success(
        f"Calibration saved: {saved['px_per_mm']:.3f} px/mm. You can check it with a ruler below.",
        icon=":material/check_circle:",
    )
    st.markdown("**Optional check:** this ruler should measure 10 cm with a real ruler.")
    st.html(ruler(saved["px_per_mm"]))
    back = st.session_state.get("cal_return")
    if back:
        nav_button(back, "Continue to the test")
    else:
        nav_button("app_pages/visual_acuity.py", "Next: visual acuity test")

with st.expander("Why calibrate?"):
    st.markdown("""- Every screen has a different pixel size.
- Without calibration, letters can be the wrong size.
- Calibrate again if you change zoom or screen.""")
footer()
