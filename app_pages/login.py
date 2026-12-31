import streamlit as st

from components.ui import footer, icon_svg, nav_button, page_theme
from config.settings import MAX_LOGIN_ATTEMPTS
from database import db

page_theme("aqua")

if st.session_state.get("user"):
    st.success("You are already logged in.")
    nav_button("app_pages/dashboard.py", "Go to my dashboard", ":material/space_dashboard:")
    st.stop()

locked = st.session_state.login_failures >= MAX_LOGIN_ATTEMPTS
_, mid, _ = st.columns([1, 1.4, 1])
with mid, st.container(key="glass_login"):
    st.html(f'<div style="text-align:center">{icon_svg("eye", 44)}'
            '<h2 style="margin:.3rem 0 0">Welcome back</h2>'
            '<p style="color:var(--en-muted);margin:.2rem 0 0">Log in to EyeNova AI to access your screening history.</p></div>')
    with st.form("login_form"):
        username = st.text_input("Username", autocomplete="username", icon=":material/person:")
        password = st.text_input("Password", type="password", autocomplete="current-password", icon=":material/lock:")
        submitted = st.form_submit_button("Log in", type="primary", width="stretch", disabled=locked)
    if locked:
        st.error("Too many failed attempts in this session. Reload the page later to try again.")
    elif submitted:
        try:
            with st.spinner("Checking…"):
                user = db.authenticate(username, password) if username and password else None
        except db.AccountLockedError:
            user = None
            st.error(f"Too many wrong passwords. This account is locked for {db.LOCK_MINUTES} minutes.")
            st.stop()
        if user:
            st.session_state.user = user
            st.session_state.login_failures = 0
            st.switch_page("app_pages/dashboard.py")
        else:
            st.session_state.login_failures += 1
            st.error("Username or password is incorrect.")
    with st.container(horizontal=True, horizontal_alignment="center"):
        nav_button("app_pages/recover.py", "Forgot password?", ":material/lock_reset:", primary=False)
        nav_button("app_pages/register.py", "Create account", ":material/person_add:", primary=False)
    st.divider()
    if st.button("Continue as guest", icon=":material/person_off:", key="guest_access", width="stretch"):
        st.switch_page("app_pages/instructions.py")
    st.caption("Guest results stay in this browser. You can create an account later.")
footer()
