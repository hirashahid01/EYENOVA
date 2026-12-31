import streamlit as st

from components.ui import footer, icon_svg, page_header, page_theme

page_theme("glass")
page_header("Privacy policy", "Only the measures EyeNova AI actually implements are described here.", "shield", "slate", art="badge:lock")
st.caption("Last updated: 27 December 2026")

shield = icon_svg("shield", 46, "#DCCBA8")
lock = ('<svg xmlns="http://www.w3.org/2000/svg" width="46" height="46" viewBox="0 0 24 24" fill="none" stroke="#DCCBA8" '
        'stroke-width="1.8" stroke-linecap="round"><rect x="4" y="11" width="16" height="10" rx="2"/>'
        '<path d="M8 11V7a4 4 0 0 1 8 0v4"/><circle cx="12" cy="16" r="1.4" fill="#DCCBA8"/></svg>')
from components.graphics import svg_img  # noqa: E402

st.html(
    '<div class="en-dark"><div style="display:flex;gap:1.2rem;align-items:center;flex-wrap:wrap;position:relative">'
    f"{shield}{svg_img(lock, 46, 46, '')}"
    "<div><h4>Private by design</h4><p>No advertising, no tracking cookies, no analytics, no data selling. Camera video "
    "never leaves your device.</p></div></div></div>"
)

SECTIONS = [
    ("What we collect", "- Test results\n- Patient intake details (optional)\n- Account details (optional)\n"
     "- Contact messages\n- Camera: numbers only, never video"),
    ("Patient records", "- Every completed test is saved as a **patient record** in the clinic database.\n"
     "- Only **signed-in clinic staff** can view it, and every view is recorded.\n"
     "- Staff can download your PDF report or delete the record."),
    ("Where it is stored", "- **Your browser:** guest history, calibration\n"
     "- **Clinic database:** patient records, accounts, contact messages"),
    ("Security", "- Health data is **encrypted** in the database\n- Passwords are **securely hashed** (PBKDF2-SHA256)\n"
     "- Accounts **lock** after 5 wrong passwords\n- Staff need their own sign-in; every access is **logged**\n"
     "- Camera runs **on your device**"),
    ("How long we keep data", "- The clinic sets a **retention period**; older records are deleted automatically.\n"
     "- You can delete your own data at any time."),
    ("Deleting your data", "- **History page:** delete saved sessions\n- **Profile:** export data or delete account\n"
     "- **Patient record:** ask staff via the Contact page"),
    ("Your rights", "- See, correct and delete your data any time.\n- Testing volunteers? Get their consent first."),
]
with st.container(key="glass_privacy_list"):
    for i, (title, body) in enumerate(SECTIONS):
        with st.expander(title, expanded=i == 0):
            st.markdown(body)
footer()
