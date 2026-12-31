import streamlit as st

from components.browser_storage import browser_store, queue_clear, queue_delete
import pandas as pd

from components.ui import disclaimer_box, footer, level_badge, nav_button, page_header, page_theme
from models.report import build_report
from database import db
from utils.pdf_report import build_pdf
from utils.history import METRIC_LABELS, compare, to_frame
from utils.state import current_user

page_theme("premium")
page_header("Screening history", "Calendar, timeline, search, comparisons and past reports.", "clock", "teal", art="badge:clock")

user = current_user()
sources = ["browser"] + (["account"] if user else [])
source = st.segmented_control(
    "History source",
    sources,
    default="account" if user else "browser",
    format_func={"browser": "This browser (no account)", "account": "My account (database)"}.get,
    required=True,
    key="history_source",
)

if source == "browser":
    st.caption(
        'Saved in this browser only. Clearing browser data deletes it.'
    )
    sessions = browser_store()
    for s in sessions:
        s.setdefault("source", "browser")
else:
    st.caption("Account history is stored in the EyeNova database and is available wherever you log in.")
    sessions = db.list_sessions(user["id"])

if not user:
    st.info("Create a free account to keep history across devices.", icon=":material/person_add:")

df = to_frame(sessions)
if df.empty:
    st.info("No saved sessions yet. Complete some tests, then save them from the Results dashboard.", icon=":material/info:")
    nav_button("app_pages/results.py", "Go to results dashboard", ":material/monitoring:")
    st.stop()

st.metric("Saved sessions", len(df))

# --- calendar -----------------------------------------------------------------------------
day_counts = df.assign(day=df["date"].dt.strftime("%Y-%m-%d")).groupby("day").size().reset_index(name="sessions")
year = int(df["date"].max().year)
with st.container(key="premium_calendar"):
    st.markdown(f"**Screening calendar {year}** — darker days have more saved sessions")
    st.echarts_chart(
        {
            "tooltip": {"position": "top"},
            "visualMap": {"min": 0, "max": max(int(day_counts["sessions"].max()), 1), "show": False,
                          "inRange": {"color": ["#ECEEF0", "#7D848C", "#3A3F45"]}},
            "calendar": {"range": str(year), "cellSize": ["auto", 16], "left": 40, "right": 10, "top": 30,
                         "itemStyle": {"borderColor": "#fff", "borderWidth": 2}, "yearLabel": {"show": False},
                         "dayLabel": {"firstDay": 1, "nameMap": "en"}, "monthLabel": {"nameMap": "en"}},
            "series": [{"type": "heatmap", "coordinateSystem": "calendar",
                        "data": day_counts[["day", "sessions"]].values.tolist()}],
        },
        height=200,
        alt="Calendar heatmap showing the days on which screening sessions were saved.",
    )

# --- search and filter --------------------------------------------------------------------
f1, f2 = st.columns([1.4, 1])
query = f1.text_input("Search sessions", type="search", placeholder="e.g. Amsler, examination", live=True,
                      key="hist_search", icon=":material/search:")
dmin, dmax = df["date"].min().date(), df["date"].max().date()
span = f2.date_input("Date range", value=(dmin, dmax), min_value=dmin, max_value=dmax, key="hist_range",
                     format="DD/MM/YYYY")
start, end = (span if isinstance(span, tuple) and len(span) == 2 else (dmin, dmax))
mask = (df["date"].dt.date >= start) & (df["date"].dt.date <= end)
if query:
    mask &= df["summary"].str.contains(query, case=False, na=False)
filtered = df[mask].sort_values("date", ascending=False)
by_id = {s["id"]: s for s in sessions}


@st.dialog("Session details", width="large")
def show_details(session_id) -> None:
    sess = by_id[session_id]
    st.caption(f"Saved {pd.to_datetime(sess['created_at']):%d %b %Y, %H:%M} UTC")
    st.markdown(sess.get("summary", ""))
    for sec in build_report({k: v for k, v in sess.get("results", {}).items() if k != "patient"}):
        st.html(f"<div>{level_badge(sec['level'])}</div>")
        st.markdown(f"**{sec['title']}** — {sec['result']}")
    st.download_button("Download PDF report", build_pdf(sess), file_name=f"EyeNova_report_{str(session_id)[:8]}.pdf",
                       mime="application/pdf", type="primary", icon=":material/picture_as_pdf:",
                       key=f"dlg_pdf_{session_id}")


st.subheader(f"Timeline ({len(filtered)} of {len(df)} sessions)")
if filtered.empty:
    st.info("No sessions match your search or date range.", icon=":material/search_off:")
for row in filtered.itertuples():
    with st.container(key=f"glass_tl_{row.id}"):
        c1, c2 = st.columns([4, 1], vertical_alignment="center")
        va_txt = " · ".join(x for x in [
            f"R {row.va_right:.2f}" if pd.notna(row.va_right) else "", f"L {row.va_left:.2f}" if pd.notna(row.va_left) else ""
        ] if x)
        c1.markdown(f"**{row.date:%d %b %Y · %H:%M}** — {row.summary}"
                    + (f" · Visual acuity (logMAR): {va_txt}" if va_txt else ""))
        if c2.button("View details", icon=":material/visibility:", key=f"view_{row.id}", width="stretch"):
            show_details(row.id)

# --- progress charts --------------------------------------------------------
st.subheader("Progress")
va = df[["date", "va_right", "va_left"]].dropna(subset=["va_right", "va_left"], how="all").copy()
if not va.empty:
    va["date"] = va["date"].dt.strftime("%Y-%m-%d %H:%M")
    st.echarts_chart(
        {
            "title": {"text": "Visual acuity (logMAR, lower is better)", "textStyle": {"fontSize": 14}},
            "tooltip": {"trigger": "axis"},
            "legend": {"bottom": 0},
            "dataset": {"source": va.rename(columns={"va_right": "Right eye", "va_left": "Left eye"})},
            "xAxis": {"type": "category"},
            "yAxis": {"type": "value", "inverse": True, "min": -0.2, "max": 1.2, "name": "logMAR"},
            "series": [
                {"type": "line", "name": "Right eye", "encode": {"x": "date", "y": "Right eye"}, "symbol": "circle",
                 "symbolSize": 9, "connectNulls": True},
                {"type": "line", "name": "Left eye", "encode": {"x": "date", "y": "Left eye"}, "symbol": "diamond",
                 "symbolSize": 10, "lineStyle": {"type": "dashed"}, "connectNulls": True},
            ],
        },
        height=320,
        alt="Visual acuity in logMAR for each saved session, right and left eye; lower values mean sharper vision.",
    )
cs = df[["date", "contrast"]].dropna().copy()
if not cs.empty:
    cs["date"] = cs["date"].dt.strftime("%Y-%m-%d %H:%M")
    st.echarts_chart(
        {
            "title": {"text": "Contrast sensitivity (log CS, higher is better)", "textStyle": {"fontSize": 14}},
            "tooltip": {"trigger": "axis"},
            "dataset": {"source": cs.rename(columns={"contrast": "log CS"})},
            "xAxis": {"type": "category"},
            "yAxis": {"type": "value", "min": 0, "max": 2.4},
            "series": [{"type": "line", "name": "log CS", "encode": {"x": "date", "y": "log CS"}, "symbolSize": 9}],
        },
        height=280,
        alt="Contrast sensitivity in log CS for each saved session; higher values are better.",
    )
if va.empty and cs.empty:
    st.caption("Charts appear once saved sessions include visual acuity or contrast results.")

# --- table -----------------------------------------------------------------------
st.subheader("All sessions")
table = df.sort_values("date", ascending=False).rename(columns=METRIC_LABELS)
st.dataframe(
    table.drop(columns=["id", "source"]),
    hide_index=True,
    column_config={"date": st.column_config.DatetimeColumn("Date", format="D MMM YYYY, HH:mm"), "summary": "Summary"},
    alt="Table of saved screening sessions with headline results.",
)

# --- compare ---------------------------------------------------------------------
if len(df) >= 2:
    st.subheader("Compare two sessions")
    labels = {row.id: f"{row.date:%d %b %Y %H:%M}" for row in df.itertuples()}
    ids = list(labels)
    c1, c2 = st.columns(2)
    a_id = c1.selectbox("Earlier session", ids, index=0, format_func=labels.get)
    b_id = c2.selectbox("Later session", ids, index=len(ids) - 1, format_func=labels.get)
    by_id = {s["id"]: s for s in sessions}
    if a_id == b_id:
        st.caption("Choose two different sessions.")
    else:
        st.table(compare(by_id[a_id], by_id[b_id]), hide_index=True)

# --- PDF report for a saved session ----------------------------------------------------
st.subheader("Medical report for a saved session")
by_id_all = {s["id"]: s for s in sessions}
rep_labels = {row.id: f"{row.date:%d %b %Y %H:%M} — {row.summary[:60]}" for row in df.itertuples()}
rep_id = st.selectbox("Session", list(rep_labels)[::-1], format_func=rep_labels.get, key="history_pdf_choice")
st.download_button(
    "Download PDF medical report",
    build_pdf(by_id_all[rep_id]),
    file_name=f"EyeNova_report_{str(rep_id)[:8]}.pdf",
    mime="application/pdf",
    type="primary",
    icon=":material/picture_as_pdf:",
    key="history_pdf_download",
)

# --- privacy controls ------------------------------------------------------------
st.subheader("Privacy controls")
with st.container(key="glass_privacy_controls"):
    labels = {row.id: f"{row.date:%d %b %Y %H:%M} — {row.summary[:60]}" for row in df.itertuples()}
    del_id = st.selectbox("Delete one session", list(labels), format_func=labels.get, key="history_delete_choice")
    if st.button("Delete selected session", icon=":material/delete:"):
        if source == "browser":
            queue_delete(del_id)
        else:
            db.delete_session(user["id"], int(del_id))
        st.rerun()
    confirm = st.checkbox(f"I want to permanently delete all {len(df)} sessions from {'this browser' if source == 'browser' else 'my account'}.")
    if st.button("Delete all history", type="primary", disabled=not confirm, icon=":material/delete_forever:"):
        if source == "browser":
            queue_clear()
        else:
            db.delete_all_sessions(user["id"])
        st.rerun()

disclaimer_box()
footer()
