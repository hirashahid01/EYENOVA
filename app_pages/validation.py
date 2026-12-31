import pandas as pd
import streamlit as st

from components.staff_auth import require_staff, staff_bar
from components.ui import footer, page_header, page_theme
from database import db
from models.validation import MIN_RECOMMENDED, eyenova_values, kappa_label, study_summary

page_theme("premium")
page_header("Clinical validation study", "Compare EyeNova with a clinician's eye examination and measure accuracy.",
            "chart", "teal", art="badge:check")
staff = require_staff(("admin", "clinician"))
staff_bar(staff)

records = db.list_records()
by_id = {r["session_id"]: r for r in records}
entries = db.list_validation()
done_ids = {e["session_id"] for e in entries}

tab_enter, tab_results, tab_protocol = st.tabs(["Enter clinician reference", "Study results", "How to run the study"])

# --- Enter reference ------------------------------------------------------------------------------
with tab_enter:
    if not records:
        st.info("No patient records yet.", icon=":material/info:")
    else:
        labels = {r["session_id"]: f"R-{r['record_no']:05d} · {r['patient_name'] or 'Guest'} · {r['created_at'][:10]}"
                  + (" ✓" if r["session_id"] in done_ids else "") for r in records}
        ids = list(labels)
        target = st.session_state.pop("validation_target", None)
        idx = ids.index(target) if target in ids else 0
        sid = st.selectbox("Patient record", ids, index=idx, format_func=labels.get, key="val_record")
        en = eyenova_values(by_id[sid]["payload"])
        prev = next((e["reference"] for e in entries if e["session_id"] == sid), {})

        c1, c2 = st.columns(2)
        with c1, st.container(key="glass_val_eyenova", height="stretch"):
            st.markdown("**EyeNova results** (hidden from the clinician until they have examined the patient)")
            st.table(pd.DataFrame([{"Measure": k.replace("_", " ").title(), "EyeNova": "—" if v is None else v}
                                   for k, v in en.items()]), hide_index=True)
        with c2, st.container(key="glass_val_form", height="stretch"):
            st.markdown("**Clinician reference examination**")
            with st.form("val_form"):
                def va_input(eye: str):
                    measured = st.checkbox(f"{eye.title()} eye acuity measured", value=prev.get(f"va_{eye}") is not None,
                                           key=f"val_m_{eye}")
                    v = st.number_input(f"{eye.title()} eye logMAR (clinic chart)", -0.3, 2.0,
                                        float(prev.get(f"va_{eye}") or 0.0), 0.02, key=f"val_va_{eye}")
                    return round(v, 2) if measured else None

                va_r, va_l = va_input("right"), va_input("left")
                opts = ["not tested", "normal", "defect"]
                colour = st.segmented_control("Colour vision (clinical test)", opts,
                                              default=prev.get("colour") or "not tested", key="val_colour")
                am_opts = ["not tested", "normal", "abnormal"]
                am_r = st.segmented_control("Macula / Amsler — right", am_opts,
                                            default=prev.get("amsler_right") or "not tested", key="val_am_r")
                am_l = st.segmented_control("Macula / Amsler — left", am_opts,
                                            default=prev.get("amsler_left") or "not tested", key="val_am_l")
                refer = st.segmented_control("Clinician decision: refer / needs eye care?", ["yes", "no"],
                                             default={True: "yes", False: "no"}.get(prev.get("refer")), key="val_refer")
                notes = st.text_area("Clinical notes (optional)", value=prev.get("notes", ""), max_chars=500)
                if st.form_submit_button("Save reference", type="primary", icon=":material/save:"):
                    ref = {"va_right": va_r, "va_left": va_l,
                           "colour": None if colour in (None, "not tested") else colour,
                           "amsler_right": None if am_r in (None, "not tested") else am_r,
                           "amsler_left": None if am_l in (None, "not tested") else am_l,
                           "refer": None if refer is None else refer == "yes", "notes": notes.strip()}
                    db.save_validation(sid, staff["username"], ref)
                    db.audit(staff["username"], "validation_saved", labels[sid].split(" ·")[0])
                    st.success("Reference saved.", icon=":material/check_circle:")
                    st.rerun()

# --- Study results ----------------------------------------------------------------------------------
with tab_results:
    stats = study_summary(entries, by_id)
    n = stats["participants"]
    st.progress(min(n / MIN_RECOMMENDED, 1.0), text=f"{n} of {MIN_RECOMMENDED} recommended participants")
    if n < 30:
        st.warning("Too few participants for reliable accuracy numbers. Results below are preliminary.",
                   icon=":material/hourglass_top:")

    def pct(v):
        return "—" if v is None else f"{v * 100:.0f}%"

    def f2(v):
        return "—" if v is None else "%.2f" % v

    def ci(c):
        return "" if not c else f" ({c[0] * 100:.0f}–{c[1] * 100:.0f}%)"

    ref = stats["referral"]
    st.markdown("#### Referral decision (main study outcome)")
    if ref:
        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Sensitivity", pct(ref["sensitivity"]), help="Of people the clinician referred, how many EyeNova flagged")
        k2.metric("Specificity", pct(ref["specificity"]), help="Of people the clinician did not refer, how many EyeNova cleared")
        k3.metric("Accuracy", pct(ref["accuracy"]))
        k4.metric("Agreement (kappa)", "—" if ref["kappa"] is None else f"{ref['kappa']:.2f}", kappa_label(ref["kappa"]),
                  delta_color="off")
        st.caption(f"95% CI — sensitivity{ci(ref['sensitivity_ci'])}, specificity{ci(ref['specificity_ci'])}. "
                   f"TP {ref['tp']} · FP {ref['fp']} · TN {ref['tn']} · FN {ref['fn']} · PPV {pct(ref['ppv'])} · "
                   f"NPV {pct(ref['npv'])}")
    else:
        st.caption("No referral decisions entered yet.")

    st.markdown("#### Visual acuity agreement (Bland–Altman)")
    ba = stats["acuity"]
    if ba:
        a1, a2, a3, a4 = st.columns(4)
        a1.metric("Bias (EyeNova − clinic)", f"{ba['bias']:+.2f} logMAR")
        a2.metric("95% limits of agreement", f"{ba['loa_low']:+.2f} to {ba['loa_high']:+.2f}")
        a3.metric("Within 1 line", pct(ba["within_1_line"]))
        a4.metric("Within 2 lines", pct(ba["within_2_lines"]))
        pts = pd.DataFrame([{"Mean": (a + b) / 2, "Difference": a - b} for a, b in stats["va_pairs"]])
        st.echarts_chart(
            {
                "tooltip": {"trigger": "item"},
                "dataset": {"source": pts},
                "xAxis": {"type": "value", "name": "Mean logMAR"},
                "yAxis": {"type": "value", "name": "EyeNova − clinic"},
                "series": [{"type": "scatter", "encode": {"x": "Mean", "y": "Difference"}, "symbolSize": 9,
                            "itemStyle": {"color": "#7D848C"},
                            "markLine": {"symbol": "none", "data": [
                                {"yAxis": round(ba["bias"], 3), "name": "Bias"},
                                {"yAxis": round(ba["loa_low"], 3), "name": "Lower LoA"},
                                {"yAxis": round(ba["loa_high"], 3), "name": "Upper LoA"}],
                                "lineStyle": {"type": "dashed", "color": "#C8B48A"}}}],
            },
            height=300,
            alt="Bland-Altman plot of EyeNova minus clinic visual acuity against their mean, with bias and limits.",
        )
        st.caption(f"{ba['n']} eyes · mean absolute error {ba['mae']:.2f} logMAR · Pearson r "
                   f"{f2(ba['pearson_r'])}")
    else:
        st.caption("Needs at least 2 eyes with both EyeNova and clinic acuity.")

    st.markdown("#### Colour vision and Amsler grid")
    for title, m in (("Colour vision", stats["colour"]), ("Amsler grid (per eye)", stats["amsler"])):
        if m:
            st.markdown(f"**{title}:** sensitivity {pct(m['sensitivity'])}{ci(m['sensitivity_ci'])}, specificity "
                        f"{pct(m['specificity'])}{ci(m['specificity_ci'])}, kappa "
                        f"{f2(m['kappa'])} ({kappa_label(m['kappa'])}), n={m['n']}")
        else:
            st.markdown(f"**{title}:** no paired data yet.")

    if stats["rows"]:
        csv = pd.DataFrame(stats["rows"]).to_csv(index=False).encode()
        st.download_button("Export study data (CSV)", csv, "eyenova_validation_study.csv", "text/csv",
                           icon=":material/download:", key="val_csv",
                           on_click=db.audit, args=(staff["username"], "validation_exported"))

with tab_protocol:
    st.markdown(
        "1. Get **ethics approval** and each participant's **written consent**.\n"
        f"2. Recruit **{MIN_RECOMMENDED}+ adults**, including people with and without eye problems "
        "(aim for 35+ who need referral).\n"
        "3. Each person does EyeNova first, then a **full eye examination** by an optometrist who does **not** see the "
        "EyeNova results (masking).\n"
        "4. Enter the clinician's findings on the first tab.\n"
        "5. Report the numbers on the *Study results* tab and export the CSV for your report.\n\n"
        "Full protocol: `docs/VALIDATION_PROTOCOL.md`."
    )
footer()
