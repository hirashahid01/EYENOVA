import streamlit as st

from components.ui import disclaimer_box, footer, icon_svg, nav_button, page_header, page_theme
from config.settings import APP_VERSION, PRESCRIPTION_NOTICE

page_theme("aqua")
page_header("About EyeNova AI", "Smart Eye Care. Powered by AI.", "eye", "teal", art="badge:eye")

intro, art = st.columns([1.6, 1], vertical_alignment="center")
with intro:
    st.markdown(
        'EyeNova AI is an online eye-screening tool. It runs clinic-style tests on your screen and explains each result simply.'
    )
with art:
    st.html(
        '<div class="en-dark" style="text-align:center">'
        f'<div class="en-scan-mini"><div class="ring"></div><div class="ring"></div><div class="sweep"></div>'
        f'<div class="core">{icon_svg("eye", 40, "#DCCBA8")}</div></div>'
        "<p>Calibrated tests · explained results · private by design</p></div>"
    )

m, v = st.columns(2)
with m, st.container(key="glass_mission", height="stretch"):
    st.markdown("#### Our mission")
    st.markdown("Make early, understandable eye screening available to anyone with a browser, and guide people towards "
                "professional care when their results suggest it.")
with v, st.container(key="glass_vision", height="stretch"):
    st.markdown("#### Our vision")
    st.markdown('Make checking your eyes as easy as opening a web page.')

st.subheader("Core values")
st.html(
    '<div class="en-values">'
    "<div><b>Scientific honesty</b>Documented methods, stated limits, no invented scores, no prescriptions.</div>"
    "<div><b>Privacy first</b>On-device camera processing; you decide where results are stored.</div>"
    "<div><b>Accessibility</b>Simple controls, clear language, keyboard support and readable contrast.</div>"
    "<div><b>Safety</b>Urgent-care guidance on every result; screening never replaces an examination.</div>"
    "</div>"
)

st.subheader("Technology overview")
st.table(
    {
        "Component": ["Interface", "Screening engine", "Computer vision", "Plates", "Reports", "Storage"],
        "Technology": [
            "Python · Streamlit · custom design system",
            "ETDRS logMAR, N-notation, Pelli-Robson, Amsler and clock-dial scoring rules",
            "MediaPipe Face Landmarker (WebAssembly, runs in your browser)",
            "OpenCV-rendered plates on Machado (2009) dichromat confusion lines",
            "ReportLab PDF, laboratory-style tables with reference intervals",
            "SQLite accounts and history · browser localStorage for guests",
        ],
    },
    hide_index=True,
)

nav_button("app_pages/project.py", "See how it works, with charts", ":material/schema:")

st.subheader("Project objectives")
st.markdown(
    '1. Accurate, calibrated tests\n2. Clear, simple results\n3. Private by design\n4. Printable reports\n5. Honest about limits'
)
st.warning(PRESCRIPTION_NOTICE, title="No glasses prescriptions", icon=":material/do_not_disturb_on:")
st.caption(f"EyeNova AI version {APP_VERSION}. Not clinically validated.")
disclaimer_box()
footer()
