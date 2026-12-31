import streamlit as st

from components.graphics import svg_img
from components.ui import disclaimer_box, footer, page_header, page_theme, urgent_care_box

page_theme("glass")
page_header("Test instructions", "Five minutes of preparation makes every result more reliable.", "book", "teal", art="badge:book")

st.html(
    '<div class="en-progress"><span class="on">1 · Instructions</span><span>2 · Calibration</span>'
    "<span>3 · Eye tests</span><span>4 · Analysis</span><span>5 · Report</span></div>"
)


def pic(body: str) -> str:
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="44" height="44" viewBox="0 0 48 48" fill="none" '
           f'stroke="#2A4041" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round">{body}</svg>')
    return f'<div class="pic">{svg_img(svg, 44, 44, "")}</div>'


ILLUSTRATIONS = [
    ("Position your screen",
     "Place the screen at eye level, straight in front of you. Keep the browser zoom at 100% and don't pinch-zoom.",
     '<rect x="6" y="8" width="36" height="24" rx="3"/><path d="M18 40h12M24 32v8"/>'),
    ("Lighting",
     'Good light, no glare. Screen brightness up, night mode off.',
     '<circle cx="24" cy="22" r="8"/><path d="M24 6v4M24 34v4M8 22h4M36 22h4M12.7 10.7l2.8 2.8M32.5 30.5l2.8 2.8M35.3 10.7l-2.8 2.8M15.5 30.5l-2.8 2.8"/>'),
    ("Viewing distance",
     'Each test tells you its distance. Use a tape measure.',
     '<path d="M6 30h36M6 26v8M42 26v8"/><circle cx="12" cy="16" r="4"/><rect x="30" y="10" width="10" height="12" rx="1.5"/>'),
    ("Device calibration",
     "Match an on-screen card to a real bank card so letters are drawn at their true physical size.",
     '<rect x="6" y="12" width="36" height="24" rx="3"/><path d="M6 19h36"/><rect x="11" y="25" width="9" height="6" rx="1"/>'),
    ("Covering an eye",
     "Cover the eye not being tested with your palm. Don't press on it — keep both eyes open behind your hand.",
     '<path d="M4 24s7-12 20-12 20 12 20 12-7 12-20 12S4 24 4 24z"/><circle cx="24" cy="24" r="5"/><path d="M8 40L40 8"/>'),
    ("Glasses",
     "Wear your usual distance glasses or contact lenses (and reading glasses for near tests), and record it when asked.",
     '<circle cx="14" cy="26" r="7"/><circle cx="34" cy="26" r="7"/><path d="M21 26h6M7 26L4 18M41 26l3-8"/>'),
]
c1, c2 = st.columns(2)
for i, (title, text, body) in enumerate(ILLUSTRATIONS):
    with (c1 if i % 2 == 0 else c2):
        st.html(f'<div class="en-illus">{pic(body)}<div><b>{i + 1}. {title}</b><p>{text}</p></div></div>')

with st.container(key="clinic_order"):
    st.markdown("#### Recommended test order (about 15 minutes)")
    st.markdown(
        'Intake → Calibration → Visual acuity → Near vision → Colour → Amsler → Astigmatism → Contrast → Glasses number (optional) → Analysis'
    )

with st.container(horizontal=True):
    if st.button("I understand — start the test", type="primary", icon=":material/play_arrow:", key="instructions_continue"):
        st.session_state.disclaimer_ack = True
        st.switch_page("app_pages/calibration.py")
    if st.button("Fill in patient intake first", icon=":material/assignment_ind:", key="instructions_intake"):
        st.switch_page("app_pages/patient.py")
st.caption("Screening only, not a diagnosis. Your results are saved in the clinic's patient records.")

disclaimer_box()
with st.expander("When to seek urgent care"):
    urgent_care_box()
footer()
