import streamlit as st

from components.ui import footer, icon_svg, nav_button, page_header, page_theme
from config.settings import CONTACT_EMAIL, CONTACT_LOCATION, CONTACT_WEBSITE
from database import db
from utils.security import validate_email

page_theme("aqua")
page_header("Contact us", "Questions, feedback or data requests — send a message to the EyeNova AI team.", "info", "teal", art="badge:mail")

info, form_col = st.columns([1, 1.6], gap="large")
with info:
    def card(icon: str, title: str, value: str) -> str:
        return (f'<div class="en-info"><div class="ic">{icon_svg(icon, 22)}</div>'
                f"<div><b>{title}</b><span>{value}</span></div></div>")

    cards = ""
    if CONTACT_EMAIL:
        cards += card("info", "Email", CONTACT_EMAIL)
    if CONTACT_WEBSITE:
        cards += card("eye", "Website", CONTACT_WEBSITE)
    cards += card("shield", "Location", CONTACT_LOCATION)
    cards += card("clock", "Replies", "The team replies to the email you give")
    st.html(cards)
    st.caption("Emergency? Don't use this form — get urgent eye care.")
    nav_button("app_pages/faq.py", "Browse the FAQ first", ":material/help:", primary=False)

user = st.session_state.get("user")
with form_col, st.container(key="glass_contact_form"):
    st.markdown("#### Send a message")
    with st.form("contact_form", clear_on_submit=False):
        name = st.text_input("Name", value=(user or {}).get("display_name", ""), max_chars=80)
        email = st.text_input("Email", type="email", max_chars=120, placeholder="you@example.com")
        subject = st.selectbox("Topic", ["General question", "Test or result question", "Technical problem",
                                         "Privacy / data request", "Feedback"])
        message = st.text_area("Message", max_chars=2000, height=160)
        sent = st.form_submit_button("Send message", type="primary", icon=":material/send:")
    if sent:
        errors = []
        if len(name.strip()) < 2:
            errors.append("Please enter your name.")
        if err := validate_email(email):
            errors.append(err)
        if len(message.strip()) < 10:
            errors.append("Please write a message of at least 10 characters.")
        if errors:
            for e in errors:
                st.error(e, icon=":material/error:")
        else:
            with st.spinner("Sending…"):
                ref = db.save_message(name, email, subject, message, (user or {}).get("id"))
                from utils import emailer

                # Notification contains no message text (privacy); staff read it in Administration.
                emailer.send(f"EyeNova: new message #{ref:05d} ({subject})",
                             "A new contact message is waiting in EyeNova Administration → Contact inbox.")
            st.success(f"Thank you — your message was received (reference #{ref:05d}).", icon=":material/check_circle:")
footer()
