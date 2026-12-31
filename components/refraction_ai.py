"""Shows what the models trained on NHANES predict from this session's eyesight results."""

from __future__ import annotations

import streamlit as st

from ai.dataset_models import metrics, refraction_from_session


def refraction_card(results: dict, patient: dict | None) -> None:
    out = refraction_from_session(results, patient)
    with st.container(key="glass_refraction_ai"):
        st.markdown("#### AI estimate from real survey data")
        if not out["eyes"]:
            st.caption(out["reason"])
            if "Patient intake" in (out["reason"] or ""):
                st.page_link("app_pages/patient.py", label="Open patient intake", icon=":material/assignment_ind:")
            return
        for eye, p in out["eyes"].items():
            st.markdown(f"**{eye.title()} eye**")
            c1, c2, c3 = st.columns(3)
            c1.metric("Chance of short sight", f"{p['p_myopia'] * 100:.0f}%", help="-1.00 D or stronger")
            c2.metric("Chance of astigmatism", f"{p['p_astigmatism'] * 100:.0f}%", help="Cylinder 1.00 D or more")
            c3.metric("Typical power range", f"{p['power_low']:+.1f} to {p['power_high']:+.1f}",
                      help="8 in 10 similar people in the survey were inside this range (dioptres)")
        flags = [f"{e} eye: " + " and ".join(n for n, k in (("short sight", "flag_myopia"), ("astigmatism", "flag_astigmatism")) if p[k])
                 for e, p in out["eyes"].items() if p["flag_myopia"] or p["flag_astigmatism"]]
        if flags:
            st.info("Worth checking at an eye exam. " + "; ".join(flags).capitalize() + ".", icon=":material/neurology:")
        r = metrics()["refraction"]
        st.caption(f"Learned from {r['train']['people']:,} people in a US health survey and tested on {r['test']['people']:,} others. "
                   f"It finds {r['myopia']['test']['recall'] * 100:.0f}% of short-sighted eyes, but only "
                   f"{r['myopia']['test']['precision'] * 100:.0f}% of the eyes it flags are short-sighted. Not a prescription.")
