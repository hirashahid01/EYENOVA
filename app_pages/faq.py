import streamlit as st

from components.ui import disclaimer_box, footer, nav_button, page_header, page_theme, urgent_care_box

page_theme("glass")
page_header("Frequently asked questions", "Search answers about the tests, your results, reports and privacy.",
            "info", "teal", variant="clinic", art="badge:question")

FAQ = {
    "About the service": [
        ("What is EyeNova AI?",
         "An online vision screening centre. It runs standard eye-clinic screening procedures on your own screen and "
         "produces a laboratory-style report."),
        ("Is this a diagnosis or a prescription?",
         'No. It only flags results to check. It cannot diagnose or prescribe glasses.'),
        ("Who should not rely on it?",
         "Children, anyone with sudden symptoms, and people already under care for an eye condition should see an eye "
         "care professional instead."),
    ],
    "The tests": [
        ("Why do I need to calibrate my screen?",
         'Letters must be the right size. A bank card tells EyeNova your screen size.'),
        ("Why test each eye separately?",
         "One eye can compensate for the other. Clinics always measure each eye (RE/OD and LE/OS), then both together."),
        ("What is the pinhole test?",
         'Looking through a tiny hole removes blur. If vision improves 2+ lines, glasses will likely help.'),
        ("Can it tell me my glasses number?",
         "Only roughly, and only for short sight (minus numbers). The Glasses number check gives a likely range. It cannot "
         "measure plus numbers, cylinder or axis, so never order glasses from it."),
        ("What does logMAR mean?",
         'A vision score. 0.00 = 6/6 (20/20). Lower is better.'),
        ("What is N5 or N8?",
         'Print size. N5 is small print, N8 is newspaper size.'),
    ],
    "Results and reports": [
        ("What do the flags mean?",
         'Normal · Borderline (slightly off) · Abnormal (check advised) · Inconclusive (unclear).'),
        ("How do I get the PDF report?",
         "Open Results & PDF report and press Download PDF medical report. Saved sessions can be downloaded again from "
         "Report history."),
        ("Why does the report say 'AI generated'?",
         "The report is produced automatically by the software and is not reviewed or signed by a clinician."),
    ],
    "Privacy": [
        ("Is my camera video recorded?",
         'No. Video stays in your browser and is never saved.'),
        ("Where are my results stored?",
         "In your browser, in your account if you save it, and in the clinic's patient records."),
    ],
}

query = st.text_input("Search the FAQ", type="search", placeholder="e.g. pinhole, PDF, camera", live=True,
                      key="faq_search", icon=":material/search:")
category = st.pills("Category", ["All", *FAQ], default="All", key="faq_cat")
q = (query or "").strip().lower()
shown = 0
for group, items in FAQ.items():
    if category not in (None, "All") and group != category:
        continue
    matches = [(qq, a) for qq, a in items if not q or q in qq.lower() or q in a.lower()]
    if not matches:
        continue
    st.subheader(group)
    for qq, a in matches:
        shown += 1
        with st.expander(qq, expanded=bool(q)):
            st.markdown(a)
if not shown:
    st.info("No questions match your search. Try another word, or contact us.", icon=":material/search_off:")

with st.container(horizontal=True):
    nav_button("app_pages/contact.py", "Contact support", ":material/mail:", primary=False)
nav_button("app_pages/patient.py", "Start with patient intake", ":material/assignment_ind:")
urgent_care_box()
disclaimer_box()
footer()
