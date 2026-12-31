import streamlit as st

from components.ui import footer, nav_button, page_header, page_theme
from database import db
from utils.security import new_recovery_code, validate_email, validate_password, validate_username

page_theme("aqua")
page_header("Create your account", "Free and optional — keep your screening history across devices.", "user", "teal")

_, mid, _ = st.columns([1, 1.6, 1])

# After registration: show the one-time recovery code before continuing.
code = st.session_state.get("new_recovery_code")
if code and st.session_state.get("user"):
    with mid, st.container(key="glass_recovery_code"):
        st.success("Account created.", icon=":material/check_circle:")
        st.markdown("#### Save your recovery code")
        st.markdown('Use this code if you forget your password. It is shown only once — save it.')
        st.code(code, language=None)
        if st.button("I have saved my code — continue", type="primary", icon=":material/arrow_forward:",
                     key="reg_continue", width="stretch"):
            st.session_state.pop("new_recovery_code", None)
            st.switch_page("app_pages/dashboard.py")
    footer()
    st.stop()

if st.session_state.get("user"):
    st.success("You are already logged in.")
    nav_button("app_pages/dashboard.py", "Go to my dashboard", ":material/space_dashboard:")
    st.stop()

with mid, st.container(key="glass_register"):
    with st.form("register_form"):
        username = st.text_input("Username", help="3–32 letters, numbers, dot, dash or underscore.", autocomplete="username")
        display = st.text_input("Display name (optional)", max_chars=40)
        email = st.text_input("Email (optional)", type="email", max_chars=120,
                              help="Only shown in your profile; EyeNova AI does not send email.")
        pw = st.text_input("Password", type="password", help="At least 8 characters, mixing letters and numbers.",
                           autocomplete="new-password")
        pw2 = st.text_input("Confirm password", type="password", autocomplete="new-password")
        consent = st.checkbox(
            'I agree that EyeNova AI stores my account and saved results. I can delete them any time.'
        )
        understood = st.checkbox("I understand EyeNova AI is a screening tool, not a medical diagnosis.")
        submitted = st.form_submit_button("Create account", type="primary", width="stretch")
    if submitted:
        errors = [e for e in (validate_username(username), validate_password(pw)) if e]
        if email.strip() and (err := validate_email(email)):
            errors.append(err)
        if pw != pw2:
            errors.append("Passwords do not match.")
        if not consent or not understood:
            errors.append("Please tick both boxes to continue.")
        if errors:
            for e in errors:
                st.error(e)
        else:
            code = new_recovery_code()
            try:
                with st.spinner("Creating your account…"):
                    uid = db.create_user(username, display, pw, email=email, recovery_code=code)
            except db.UserExistsError:
                st.error("That username is taken. Please choose another.")
            else:
                st.session_state.user = {"id": uid, "username": username, "display_name": display or username}
                st.session_state.disclaimer_ack = True
                st.session_state.new_recovery_code = code
                st.rerun()
    with st.container(horizontal=True):
        nav_button("app_pages/login.py", "Already registered? Log in", ":material/login:", primary=False)
        nav_button("app_pages/privacy.py", "Privacy policy", ":material/shield:", primary=False)
footer()
