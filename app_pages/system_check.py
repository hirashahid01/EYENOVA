import pandas as pd
import streamlit as st

from components.camera_guard import camera_guard
from components.ui import footer, page_header, page_theme
from utils.selftest import CHECKS, run_all

page_theme("glass")
page_header("System check", "Check that the camera and every EyeNova function work on this laptop.", "check", "teal",
            art="badge:check")

st.subheader("1. Camera")
st.markdown("Turn on the camera and choose **Allow**. All marks should turn green when you sit in front of the laptop.")
camera_guard("system_check")

st.subheader("2. Every function")
st.markdown(f"Runs {len(CHECKS)} checks with made-up answers and compares each result with the correct one. "
            "Patient records are not touched.")
if st.button("Check every function", type="primary", icon=":material/play_arrow:", key="sys_run"):
    bar = st.progress(0.0)
    st.session_state.sys_rows = run_all(lambda i, n, name: bar.progress(i / n, text=f"Checking {name}…"))
    bar.empty()

rows = st.session_state.get("sys_rows")
if rows:
    failed = [r for r in rows if not r["ok"]]
    if failed:
        st.error(f"{len(failed)} of {len(rows)} checks failed: {', '.join(r['name'] for r in failed)}.", icon=":material/error:")
    else:
        st.success(f"All {len(rows)} checks passed.", icon=":material/check_circle:")
    st.dataframe(
        pd.DataFrame([{"Area": r["area"], "Function": r["name"], "Result": "✅ Works" if r["ok"] else "❌ Failed",
                       "Detail": r["detail"], "Seconds": r["seconds"]} for r in rows]),
        hide_index=True, height="content")
    st.caption("This shows the software works as designed. It does not show that the eye tests are medically accurate.")
footer()
