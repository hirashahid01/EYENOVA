import streamlit as st

from components.ui import footer, page_header, page_theme
from config.settings import DISCLAIMER, PRESCRIPTION_NOTICE, URGENT_CARE

page_theme("amber")
page_header("Safety & medical disclaimer", "Please read before using any screening test.", "shield", "amber",
            variant="amber", art="badge:shield")

with st.container(key="clinic_disclaimer_main"):
    st.markdown("### Medical disclaimer")
    st.markdown(f"**{DISCLAIMER}**")
    st.markdown("EyeNova AI is **not a replacement for a professional eye examination** by an optometrist or "
                "ophthalmologist.")

st.error(URGENT_CARE, title="When to seek urgent care — today", icon=":material/emergency:")

c1, c2 = st.columns(2)
with c1, st.container(key="clinic_limits", height="stretch"):
    st.markdown("#### Screening limitations")
    st.markdown(
        '- **Screen:** size, colour and brightness affect results.\n- **Room:** lighting and distance matter.\n- **Your answers:** some tests rely on what you report.\n- **Not validated:** a normal result does not prove healthy eyes.'
    )
with c2, st.container(key="clinic_use", height="stretch"):
    st.markdown("#### Responsible use")
    st.markdown(
        '- Use it to decide **when** to book an eye exam.\n- Children should see an eye professional.\n- Already under care? Follow your doctor.'
    )

with st.container(key="clinic_when"):
    st.markdown("#### When to see a professional")
    st.table(
        {
            "Situation": ["Sudden vision loss, curtain or shadow, new flashes/floaters, painful red eye",
                          "New distortion on the Amsler grid", "Reduced acuity, near vision or contrast on screening",
                          "Diabetes, glaucoma in the family, or age 60+", "No eye examination in 2 years"],
            "Recommended action": ["Urgent care today", "Eye examination within days",
                                   "Book an eye examination", "Regular examinations (often yearly)",
                                   "Routine eye examination"],
        },
        hide_index=True,
    )

st.html('<div class="en-callout">Your eye health matters. When in doubt, always visit an eye care professional.</div>')
st.write("")
st.warning(PRESCRIPTION_NOTICE, title="No glasses prescriptions", icon=":material/do_not_disturb_on:")

if st.session_state.get("disclaimer_ack"):
    st.success("You have acknowledged this disclaimer.", icon=":material/check_circle:")
elif st.button("I have read and understand this disclaimer", type="primary", key="disc_ack"):
    st.session_state.disclaimer_ack = True
    st.rerun()
footer()
