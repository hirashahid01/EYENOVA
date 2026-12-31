"""EyeNova AI — entry point.

Run with:  streamlit run app.py
"""

from __future__ import annotations

import os

import streamlit as st

# Deployment secrets (Streamlit Cloud "Secrets", or .streamlit/secrets.toml) become environment variables,
# so the rest of the code reads one place. Must run before the modules below read their settings.
try:
    for _k, _v in st.secrets.items():
        if _k.startswith("EYENOVA_") and isinstance(_v, (str, int, float)) and _k not in os.environ:
            os.environ[_k] = str(_v)
except Exception:  # noqa: BLE001 - no secrets file locally is normal
    pass

from components.prefs import sync_prefs
from components.ui import inject_css, topbar
from config.settings import APP_NAME, ASSETS_DIR
from database.db import init_db
from utils.state import current_user, init_state

st.set_page_config(page_title=APP_NAME, page_icon=":material/visibility:", layout="wide")


@st.cache_resource
def _bootstrap_database() -> bool:
    """Runs once per server start: schema migrations, encryption of legacy data, data-retention purge."""
    from database import db as _db
    from utils.logging_setup import get_logger

    log = get_logger()
    init_db()
    migrated = _db.migrate_encryption()
    if migrated:
        log.info("encrypted %s legacy rows", migrated)
    created = _db.bootstrap_admin(os.environ.get("EYENOVA_ADMIN_USERNAME", ""),
                                  os.environ.get("EYENOVA_ADMIN_PASSWORD", ""))
    if created:
        log.info("administrator account created from deployment secrets")
    days = int(_db.get_setting("retention_days") or 0)
    purged = _db.purge_older_than(days)
    if purged:
        log.info("retention: purged %s records older than %s days", purged, days)
        _db.audit("system", "retention_purge", detail=f"{purged} records older than {days} days")
    log.info("EyeNova AI started")
    return True


_bootstrap_database()
init_state()
inject_css()

user = current_user()


def P(path: str, title: str, icon: str, help: str, **kw) -> st.Page:  # noqa: N802 - short factory
    return st.Page(f"app_pages/{path}.py", title=title, icon=f":material/{icon}:", help=help, **kw)


if user:
    account = [
        P("dashboard", "My dashboard", "space_dashboard", "Your AI control centre: statistics, activity and shortcuts."),
        P("profile", "Profile & settings", "manage_accounts", "Profile, security, preferences and data management."),
        P("login", "Log in", "login", "Log in to your EyeNova account.", visibility="hidden"),
        P("register", "Create account", "person_add", "Create a free EyeNova account.", visibility="hidden"),
        P("recover", "Password recovery", "lock_reset", "Reset your password with your recovery code.", visibility="hidden"),
    ]
else:
    account = [
        P("login", "Log in", "login", "Log in to save results to your EyeNova account."),
        P("register", "Create account", "person_add", "Create a free account to keep screening history."),
        P("recover", "Password recovery", "lock_reset", "Reset your password with your recovery code."),
        P("dashboard", "Guest dashboard", "space_dashboard", "Overview of this screening session and shortcuts."),
        P("profile", "Profile & settings", "manage_accounts", "Account settings (log in first).", visibility="hidden"),
    ]

pages = {
    "": [
        P("home", "Home", "home", "EyeNova AI: smart eye care, powered by AI.", default=True),
        P("assistant", "AI assistant", "forum", "Ask about your eyes, the tests or your results."),
    ],
    "Tests": [
        P("patient", "Patient intake", "assignment_ind", "Clinical history form: symptoms, eye and medical history."),
        P("instructions", "Test instructions", "menu_book", "How to set up your room, screen and distance."),
        P("calibration", "Screen calibration", "credit_card", "Match a bank card to calibrate real sizes on your screen."),
        P("visual_acuity", "Visual acuity", "visibility", "ETDRS logMAR chart with crowded lines and pinhole retest."),
        P("near_vision", "Near vision", "chrome_reader_mode", "N-notation reading card at 40 cm."),
        P("colour_vision", "Colour vision", "palette", "Pseudoisochromatic plates for red-green and blue-yellow screening."),
        P("amsler", "Amsler grid", "grid_on", "Check the central 20° of vision for distortion or missing areas."),
        P("astigmatism", "Astigmatism", "radar", "Radial clock-dial chart: do some lines look darker than others?"),
        P("contrast", "Contrast sensitivity", "contrast", "Pelli-Robson triplet method with true on-screen contrast."),
        P("glasses_number", "Glasses number check", "eyeglasses", "Estimate your minus number or check your current glasses."),
        P("distance", "Screen distance (camera)", "straighten", "On-device camera estimate of your viewing distance."),
        P("blink", "Blink tracker (camera)", "visibility_off", "On-device blink counting with 20-20-20 reminders."),
        P("child_myopia", "Child myopia risk", "child_care", "Experimental risk group for children aged 5 to 9, answered by a parent."),
        P("system_check", "System check", "fact_check", "Check the camera and every function on this laptop."),
    ],
    "Results": [
        P("analysis", "AI analysis", "neurology", "Run the scoring engine over your answers, stage by stage."),
        P("ai_lab", "AI Lab", "science", "Bayesian adaptive testing, clinical NLP, machine learning and computer vision."),
        P("results", "Results dashboard", "monitoring", "Explained results with charts and recommendations."),
        P("report", "Medical report", "lab_profile", "Printable medical document and PDF download."),
        P("history", "Screening history", "history", "Calendar, timeline, search and comparison of past sessions."),
    ],
    "About": [
        P("project", "How EyeNova works", "schema", "System, AI models, real data, results and a live prediction."),
        P("about", "About EyeNova AI", "local_hospital", "Mission, vision, values and technology."),
        P("faq", "FAQ", "help", "Searchable answers about tests, results, reports and privacy."),
        P("contact", "Contact us", "mail", "Send a message to the EyeNova AI team."),
    ],
    "Safety": [
        P("disclaimer", "Safety & disclaimer", "health_and_safety", "Limits of screening and when to seek care."),
        P("privacy", "Privacy policy", "shield", "What data EyeNova AI stores, where, and how to delete it."),
    ],
    "Account": account,
    "Staff": [
        P("records", "Patient records", "folder_shared", "All visitor records with PDF reports. Staff sign-in."),
        P("validation", "Validation study", "fact_check", "Compare EyeNova with clinician exams: accuracy statistics."),
        P("admin", "Administration", "admin_panel_settings", "Staff, audit log, retention, backups, security."),
    ],
    "System": [
        P("not_found", "Page not found", "error", "This page doesn't exist.", url_path="404", visibility="hidden"),
    ],
}

page = st.navigation(pages, position="top")
from components.theme import is_dark  # noqa: E402

st.logo(str(ASSETS_DIR / ("logo_dark.svg" if is_dark() else "logo.svg")), size="large")

st.session_state["_page_theme"] = "glass"
topbar()
sync_prefs()  # remembers calibration + disclaimer across page reloads (localStorage)
page.run()
