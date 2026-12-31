import streamlit as st

from components import art
from components.ui import footer, icon_svg, page_theme

page_theme("home")

# --- Hero ----------------------------------------------------------------------------------
st.html(
    '<section class="en-hero"><div class="en-hero-text">'
    '<span class="en-pill">Smart Eye Care. Powered by AI.</span>'
    "<h1>Take Control of<br/>Your Eye Health with<br/><span>EyeNova AI</span></h1>"
    "<p>Clinic-style eye tests on your own screen. Simple steps, clear results, and a report you can share "
    "with your optometrist.</p></div>"
    '<div class="en-hero-art"><div class="ring"></div><div class="ring"></div><div class="ring"></div>'
    f"{art.hero_eye(330)}</div></section>"
)

st.write("")
with st.container(horizontal=True):
    if st.button("Start Eye Test", type="primary", icon=":material/play_arrow:", key="home_start"):
        st.switch_page("app_pages/instructions.py")
    if st.button("Learn More", icon=":material/info:", key="home_learn"):
        st.switch_page("app_pages/about.py")


def chip(icon: str, title: str, text: str) -> str:
    return (f'<div class="en-chip"><div class="ic">{icon_svg(icon, 20)}</div>'
            f"<div><b>{title}</b><span>{text}</span></div></div>")


st.html(
    '<div class="en-chips">'
    + chip("clock", "Fast & Easy", "Each test takes 1–4 minutes")
    + chip("chart", "Reliable Insights", "Clinical scoring methods")
    + chip("shield", "Your Privacy First", "Camera stays on your device")
    + chip("eye", "Better Eye Care", "Know when to see a doctor")
    + "</div>"
)

# --- Our eye tests ---------------------------------------------------------------------------
st.html('<div class="en-section"><h3>Our Eye Tests</h3><p>Choose a test to check your eye health</p></div>')
TESTS = [
    ("acuity", "Visual Acuity Test", "How clearly you see at a distance.", "app_pages/visual_acuity.py", "va"),
    ("colour", "Color Vision Test", "Spot numbers hidden in coloured dots.", "app_pages/colour_vision.py", "cv"),
    ("grid", "Amsler Grid Test", "Check for wavy or missing lines.", "app_pages/amsler.py", "am"),
    ("fan", "Astigmatism Screening", "See if some lines look darker.", "app_pages/astigmatism.py", "as"),
]
cols = st.columns(4)
for col, (kind, title, desc, target, key) in zip(cols, TESTS):
    with col, st.container(key=f"glasshover_test_{key}", height="stretch"):
        st.html(f'<div class="en-testcard"><div class="pic">{art.test_art(kind, 104)}</div>'
                f"<h4>{title}</h4><p>{desc}</p></div>")
        if st.button("Start", icon=":material/arrow_forward:", key=f"home_go_{key}", width="stretch"):
            st.switch_page(target)

more = st.columns(3)
for col, (kind, title, desc, target, key) in zip(more, [
    ("reading", "Near Vision (Reading)", "Smallest print you can read at 40 cm.", "app_pages/near_vision.py", "nv"),
    ("contrast", "Contrast Sensitivity", "How faint a letter you can see.", "app_pages/contrast.py", "cs"),
    ("glasses", "Glasses Number Check", "Estimate your minus number.", "app_pages/glasses_number.py", "gn"),
]):
    with col, st.container(key=f"glasshover_more_{key}"):
        a, b = st.columns([1, 2.2], vertical_alignment="center")
        a.html(art.test_art(kind, 60))
        with b:
            st.markdown(f"**{title}**  \n{desc}")
            if st.button("Start", icon=":material/arrow_forward:", key=f"home_go_{key}"):
                st.switch_page(target)

# --- How it works ----------------------------------------------------------------------------
st.html('<div class="en-section"><h3>How It Works</h3><p>Four simple steps</p></div>')
st.html(
    '<div class="en-journey">'
    "<div><b>Prepare</b>Read the tips and calibrate your screen.</div>"
    "<div><b>Test</b>Follow the guided steps for each test.</div>"
    "<div><b>Analyse</b>EyeNova scores your answers.</div>"
    "<div><b>Report</b>See results and download a PDF.</div>"
    "</div>"
)

st.write("")
with st.container(horizontal=True, vertical_alignment="center", key="glass_home_note"):
    st.markdown(":material/info: **Note:** EyeNova AI is a screening tool, not a diagnosis. It does not replace an eye exam.")
    if st.button("Read More", icon=":material/arrow_forward:", key="home_safety"):
        st.switch_page("app_pages/disclaimer.py")
footer()
