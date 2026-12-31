import streamlit as st

from components import art
from components.ui import footer, page_theme

page_theme("glass")

left, right = st.columns([2, 1], vertical_alignment="center")
with left:
    st.html(
        '<div class="en-404"><div class="digits"><span>4</span>'
        f"{art.eye_zero(96)}<span>4</span></div>"
        "<h3>Page Not Found</h3>"
        "<p>The page you are looking for doesn't exist or has been moved.</p></div>"
    )
with right:
    st.html(f'<div class="en-robot">{art.robot(170)}</div>')

with st.container(horizontal=True, horizontal_alignment="center"):
    if st.button("Go Back Home", type="primary", icon=":material/home:", key="nf_home"):
        st.switch_page("app_pages/home.py")
    if st.button("Start Eye Test", icon=":material/visibility:", key="nf_test"):
        st.switch_page("app_pages/instructions.py")
footer()
