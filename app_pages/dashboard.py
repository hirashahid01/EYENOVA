import pandas as pd
import streamlit as st

from components.browser_storage import browser_store
from components.ui import footer, nav_button, page_theme
from models.lab import FLAG_TEXT, lab_rows
from utils.history import to_frame
from utils.state import current_user, get_results

page_theme("dark")
user = current_user()
results = get_results()
name = user["display_name"] if user else "Guest"

CORE = {
    "visual_acuity": ("Visual acuity", "app_pages/visual_acuity.py", ":material/visibility:"),
    "colour_vision": ("Colour vision", "app_pages/colour_vision.py", ":material/palette:"),
    "amsler": ("Amsler grid", "app_pages/amsler.py", ":material/grid_on:"),
    "astigmatism": ("Astigmatism", "app_pages/astigmatism.py", ":material/radar:"),
}
EXTRA = ("near_vision", "contrast", "glasses_number", "distance", "blink")

# History source: account database if logged in, otherwise this browser.
if user:
    from database import db

    sessions = db.list_sessions(user["id"])
else:
    sessions = browser_store(show_status=False)
df = to_frame(sessions)
rows = lab_rows(results)
flags = pd.Series([r["flag"] for r in rows]).value_counts().to_dict() if rows else {}
done_core = sum(1 for k in CORE if results.get(k))
done_all = done_core + sum(1 for k in EXTRA if results.get(k))
last = f"{df['date'].max():%d %b %Y}" if len(df) else "—"

side, main = st.columns([1, 3.2], gap="medium")

with side, st.container(key="darkside"):
    st.markdown("**EyeNova control centre**")
    st.caption(("Account: " + user["username"]) if user else "Guest mode")
    for label, page, icon in [
        ("Start eye test", "app_pages/instructions.py", ":material/play_circle:"),
        ("AI analysis", "app_pages/analysis.py", ":material/neurology:"),
        ("Results", "app_pages/results.py", ":material/monitoring:"),
        ("Medical report", "app_pages/report.py", ":material/lab_profile:"),
        ("History", "app_pages/history.py", ":material/history:"),
        ("Patient intake", "app_pages/patient.py", ":material/assignment_ind:"),
        ("Profile & settings" if user else "Log in", "app_pages/profile.py" if user else "app_pages/login.py",
         ":material/manage_accounts:"),
    ]:
        if st.button(label, icon=icon, key=f"side_{page}", width="stretch"):
            st.switch_page(page)

with main:
    st.html(
        '<div class="en-dark"><span class="en-ai-chip">CONTROL CENTRE</span>'
        f"<h3 style='margin-top:.5rem'>Welcome back, {name}</h3>"
        "<p>Your screening activity at a glance. All numbers come from your real test results.</p>"
        '<div class="en-stats">'
        f'<div class="en-stat"><div class="k">Core tests this session</div><div class="v">{done_core}<small> / 4</small></div></div>'
        f'<div class="en-stat"><div class="k">All tests this session</div><div class="v">{done_all}<small> / 9</small></div></div>'
        f'<div class="en-stat"><div class="k">Saved sessions</div><div class="v">{len(df)}</div></div>'
        f'<div class="en-stat"><div class="k">Last saved</div><div class="v" style="font-size:1.15rem">{last}</div></div>'
        "</div></div>"
    )

    st.markdown("#### Quick access")
    qcols = st.columns(4)
    for col, (key, (label, page, icon)) in zip(qcols, CORE.items()):
        with col, st.container(key=f"glasshover_q_{key}", height="stretch"):
            st.markdown(f"**{label}**")
            st.badge("Completed" if results.get(key) else "Not started",
                     icon=":material/check:" if results.get(key) else ":material/schedule:",
                     color="green" if results.get(key) else "gray")
            if st.button("Open", icon=icon, key=f"q_{key}", width="stretch"):
                st.switch_page(page)

    c1, c2 = st.columns(2)
    with c1, st.container(key="glass_dash_results", height="stretch"):
        st.markdown("#### Results overview")
        if rows:
            for f in ("N", "B", "A", "I"):
                if flags.get(f):
                    st.markdown(f"- **{FLAG_TEXT[f]}:** {flags[f]} result(s)")
            nav_button("app_pages/results.py", "Open results dashboard", ":material/monitoring:", primary=False)
        else:
            st.caption("No results in this session yet.")
            nav_button("app_pages/instructions.py", "Start screening", ":material/play_circle:")
    with c2, st.container(key="glass_dash_activity", height="stretch"):
        st.markdown("#### Recent activity")
        if len(df):
            for row in df.sort_values("date", ascending=False).head(4).itertuples():
                st.markdown(f"- **{row.date:%d %b %Y, %H:%M}** — {str(row.summary)[:70]}")
        else:
            st.caption("No saved sessions yet. Save a session from the results dashboard.")

    st.markdown("#### Screening history preview")
    va = df[["date", "va_right", "va_left"]].dropna(subset=["va_right", "va_left"], how="all").copy() if len(df) else df
    if len(va):
        va["date"] = va["date"].dt.strftime("%d %b %H:%M")
        st.echarts_chart(
            {
                "tooltip": {"trigger": "axis"},
                "legend": {"bottom": 0},
                "dataset": {"source": va.rename(columns={"va_right": "Right eye", "va_left": "Left eye"})},
                "xAxis": {"type": "category"},
                "yAxis": {"type": "value", "inverse": True, "name": "logMAR"},
                "series": [
                    {"type": "line", "name": "Right eye", "encode": {"x": "date", "y": "Right eye"}, "smooth": True,
                     "symbolSize": 8, "connectNulls": True},
                    {"type": "line", "name": "Left eye", "encode": {"x": "date", "y": "Left eye"}, "smooth": True,
                     "symbolSize": 8, "connectNulls": True, "lineStyle": {"type": "dashed"}},
                ],
            },
            height=260,
            alt="Visual acuity in logMAR for each saved session; lower is better.",
        )
    else:
        st.caption("Your acuity trend appears here after you save sessions that include visual acuity.")

footer()
