import streamlit as st

from components.ui import footer, icon_svg, nav_button, page_theme
from database import db
from utils.security import validate_password

page_theme("aqua")

_, mid, _ = st.columns([1, 1.4, 1])
with mid, st.container(key="glass_recover"):
    st.html(f'<div style="text-align:center">{icon_svg("shield", 44)}'
            '<h2 style="margin:.3rem 0 0">Password recovery</h2>'
            '<p style="color:var(--en-muted);margin:.2rem 0 0">Use the recovery code you saved when you created your account.</p></div>')
    st.html('<div class="en-progress"><span class="on">1 · Username</span><span class="on">2 · Recovery code</span>'
            "<span class=\"on\">3 · New password</span></div>")
    with st.form("recover_form"):
        username = st.text_input("Username", autocomplete="username", icon=":material/person:")
        code = st.text_input("Recovery code", placeholder="XXXX-XXXX-XXXX", icon=":material/key:")
        new = st.text_input("New password", type="password", autocomplete="new-password", icon=":material/lock:")
        new2 = st.text_input("Confirm new password", type="password", autocomplete="new-password")
        submitted = st.form_submit_button("Reset password", type="primary", width="stretch")
    if submitted:
        if err := validate_password(new):
            st.error(err)
        elif new != new2:
            st.error("Passwords do not match.")
        else:
            with st.spinner("Verifying…"):
                ok = db.reset_password_with_code(username, code, new)
            if ok:
                st.success("Password changed. Your old recovery code no longer works — create a new one in "
                           "Profile & settings after you log in.", icon=":material/check_circle:")
                nav_button("app_pages/login.py", "Go to log in", ":material/login:")
            else:
                st.error("The username or recovery code is not correct.")
    st.caption('No email is used. Without your recovery code, create a new account.')
    nav_button("app_pages/login.py", "Back to log in", ":material/arrow_back:", primary=False)
footer()
