import html
from datetime import datetime

import streamlit as st

from components.printer import print_button
from components.ui import footer, nav_button, page_header, page_theme
from config.settings import DISCLAIMER, PRESCRIPTION_NOTICE, URGENT_CARE
from models.lab import FLAG_TEXT, lab_rows
from models.patient import risk_notes
from models.report import build_report, overall_summary
from utils.pdf_report import build_pdf
from utils.state import get_results, session_payload

page_theme("premium")
page_header("Medical report", "A professional screening document you can download, print or share with your optometrist.",
            "chart", "teal", art="badge:chart")

results = get_results()
patient = st.session_state.get("patient") or {}
rows = lab_rows(results)
if not rows:
    st.info("There are no results in this session yet. Complete a test to generate a report.", icon=":material/info:")
    nav_button("app_pages/instructions.py", "Start eye tests", ":material/play_circle:")
    footer()
    st.stop()

payload = session_payload()
created = datetime.fromisoformat(payload["created_at"])
report_no = f"ENR-{created:%Y%m%d}-{str(payload['id'])[:6].upper()}"
sections = build_report(results)
_, summary = overall_summary(sections)
cal = st.session_state.get("calibration")
e = html.escape

with st.container(horizontal=True, key="noprint_actions"):
    name = (patient.get("full_name") or "patient").strip().replace(" ", "_")
    st.download_button("Download PDF", build_pdf(payload, cal), file_name=f"EyeNova_report_{name}_{created:%Y%m%d}.pdf",
                       mime="application/pdf", type="primary", icon=":material/picture_as_pdf:", key="report_pdf")
    print_button()
    nav_button("app_pages/results.py", "Back to results", ":material/arrow_back:", primary=False)

grid = [
    ("Patient name", patient.get("full_name") or "Not provided"), ("Patient ID", patient.get("patient_id", "—")),
    ("Age / Sex", f"{patient.get('age', '—') if patient.get('age') is not None else '—'} / {patient.get('sex', '—')}"),
    ("Report number", report_no), ("Report date", f"{created:%d %b %Y, %H:%M} UTC"),
    ("Calibration", "—" if not cal else ("Approximate" if cal.get("approximate") else f"{cal['px_per_mm']:.3f} px/mm")),
]
table_rows, dept = [], None
for r in rows:
    if r["department"] != dept:
        dept = r["department"]
        table_rows.append(f'<tr class="dept"><td colspan="6">{e(dept)}</td></tr>')
    cls = r["flag"].lower()
    table_rows.append(
        f"<tr><td>{e(r['test'])}</td><td>{e(r['eye'])}</td><td>{e(r['result'])}</td><td>{e(r['unit'])}</td>"
        f'<td>{e(r["reference"])}</td><td class="{cls}">{FLAG_TEXT[r["flag"]]}</td></tr>'
    )
interp = "".join(
    f"<p><b>{e(s['title'])}.</b> {e(s['result'])} <i>Recommendation:</i> {e(s['next_step'])}</p>" for s in sections
)
notes = "".join(f"<li>{e(n)}</li>" for n in risk_notes(patient))

st.html(
    '<div class="en-doc">'
    f'<div class="bar"><span>EyeNova AI · Vision Screening Report</span><span>{report_no}</span></div>'
    '<div class="sec"><h4>Patient details</h4><div class="grid">'
    + "".join(f"<div><span>{e(k)}:</span> <b>{e(str(v))}</b></div>" for k, v in grid)
    + "</div></div>"
    '<div class="sec"><h4>Investigation results</h4><table><tr><th>Investigation</th><th>Eye</th><th>Result</th>'
    "<th>Unit</th><th>Reference interval</th><th>Flag</th></tr>" + "".join(table_rows) + "</table></div>"
    f'<div class="sec"><h4>Interpretation</h4>{interp}</div>'
    f'<div class="sec"><h4>Recommendations</h4><p><b>Overall impression:</b> {e(summary)}</p>'
    + (f"<ul>{notes}</ul>" if notes else "")
    + f"<p><b>Urgent care:</b> {e(URGENT_CARE)}</p></div>"
    f'<div class="sec"><h4>Limitations & disclaimer</h4><p>{e(PRESCRIPTION_NOTICE)}</p><p>{e(DISCLAIMER)}</p>'
    "<p><b>Report status:</b> automated screening report, not reviewed or signed by a clinician.</p></div>"
    '<div class="foot">AI generated</div></div>'
)
footer()
