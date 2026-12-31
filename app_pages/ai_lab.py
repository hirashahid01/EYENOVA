"""AI Lab: live demonstrations and evaluation of every AI model in EyeNova (all pure Python)."""

import html

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

from ai import nlp, quest, referral_model, semantic, vision_check
from ai.features import FEATURE_LABELS
from ai.nlp_eval import HELD_OUT, evaluate, evaluate_set
from components.model_results import model_results
from components.staff_auth import current_staff
from components.theme import colour
from components.ui import footer, page_header, page_theme
from database import db
from utils.state import session_payload

page_theme("dark")
page_header("AI Lab", "The Python AI inside EyeNova — try each model and see how well it works.",
            "chart", "teal", variant="dark", art="badge:chart")

LEVELS = [round(1.0 - 0.1 * i, 1) for i in range(12)]   # standard 1.0 ... -0.1 logMAR range

t_trained, t_quest, t_nlp, t_ml, t_cam, t_cards = st.tabs(
    ["Trained models", "Adaptive testing", "Symptom NLP", "Referral ML", "Camera check", "Model cards"])

with t_trained:
    model_results()

# --- 1. Bayesian adaptive testing ---------------------------------------------------------------
with t_quest:
    st.markdown("""**Bayesian adaptive acuity (QUEST+)**
- Keeps a probability map of the patient's acuity.
- Picks the letter size that teaches it the most (minimum expected entropy).
- Updates with Bayes' rule after every answer and stops when confident.""")
    st.caption("Below: virtual patients (simulation) used only to test the algorithm.")
    c1, c2 = st.columns([1, 2], gap="large")
    with c1:
        true_t = st.slider("Virtual patient's true acuity (logMAR)", -0.1, 0.9, 0.30, 0.05)
        seed = st.number_input("Random seed", 0, 9999, 7)
        test = quest.run_simulation(true_t, LEVELS, seed=int(seed))
        r = test.result()
        st.metric("AI estimate", f"{test.q.mean():+.2f} logMAR", f"{test.q.mean() - true_t:+.2f} error",
                  delta_color="off")
        st.metric("Letters needed", r["presented"])
        st.metric("95% credible range", f"{r['ci95'][0]:+.2f} … {r['ci95'][1]:+.2f}")
    with c2:
        df = pd.DataFrame(test.history)
        band = alt.Chart(df).mark_area(opacity=0.25, color="#6FB3B6").encode(
            x=alt.X("trial:Q", title="Letter number"), y=alt.Y("ci_low:Q", title="logMAR"), y2="ci_high:Q")
        line = alt.Chart(df).mark_line(point=True, color=colour("primary")).encode(x="trial:Q", y="estimate:Q")
        truth = alt.Chart(pd.DataFrame({"y": [true_t]})).mark_rule(strokeDash=[6, 4], color="#C65353").encode(y="y:Q")
        st.altair_chart(band + line + truth, width="stretch")
        st.caption("Line = AI estimate · band = 95% range · dashed red = true value.")
        post = pd.DataFrame({"logMAR": [float(v) for v in quest.THRESHOLDS],
                             "probability": [float(v) for v in test.q.threshold_marginal()]})
        st.markdown("**Final posterior distribution** (where the AI believes the acuity is)")
        st.altair_chart(alt.Chart(post).mark_area(color="#6FB3B6", line={"color": colour("primary")}).encode(
            x=alt.X("logMAR:Q", scale=alt.Scale(domain=[-0.4, 1.4])),
            y=alt.Y("probability:Q", title="Probability")).properties(height=170), width="stretch")

    st.subheader("Benchmark: AI adaptive vs standard ETDRS chart")

    @st.cache_data(show_spinner="Simulating 150 virtual patients…")
    def _bench():
        b = quest.benchmark(LEVELS, n=150, seed=1)
        return {k: v for k, v in b.items() if k != "rows"}, pd.DataFrame(b["rows"])

    if st.button("Run benchmark (150 virtual patients)", icon=":material/science:", key="bench"):
        st.session_state.bench_on = True
    if st.session_state.get("bench_on"):
        s, rows = _bench()
        table = pd.DataFrame({
            "Method": ["AI adaptive (QUEST+)", "ETDRS chart"],
            "Error (RMSE, logMAR)": [s["quest_rmse"], s["chart_rmse"]],
            "Bias (logMAR)": [s["quest_bias"], s["chart_bias"]],
            "Letters per eye": [s["quest_trials"], s["chart_trials"]],
        })
        st.dataframe(table, hide_index=True, column_config={
            c: st.column_config.NumberColumn(format="%.3f") for c in table.columns[1:3]} | {
            "Letters per eye": st.column_config.NumberColumn(format="%.1f")})
        k1, k2 = st.columns(2)
        k1.metric("Error reduction", f"{(1 - s['quest_rmse'] / s['chart_rmse']) * 100:.0f}%")
        k2.metric("Fewer letters", f"{(1 - s['quest_trials'] / s['chart_trials']) * 100:.0f}%")
        long = pd.concat([rows.assign(method="AI adaptive", estimate=rows.quest_est),
                          rows.assign(method="ETDRS chart", estimate=rows.chart_est)])
        pts = alt.Chart(long).mark_circle(opacity=0.6).encode(
            x=alt.X("true:Q", title="True acuity"), y=alt.Y("estimate:Q", title="Estimated acuity"),
            color=alt.Color("method:N", scale=alt.Scale(range=[colour("primary"), "#C9A65F"])))
        ident = alt.Chart(pd.DataFrame({"x": [-0.1, 0.9]})).mark_line(color="grey", strokeDash=[4, 4]).encode(x="x:Q", y="x:Q")
        st.altair_chart(pts + ident, width="stretch")
        st.caption("Simulation of observers with a logistic psychometric function. Real-patient accuracy needs a clinical study.")

# --- 2. Clinical NLP ---------------------------------------------------------------------------------
with t_nlp:
    st.markdown("""**Clinical NLP** — reads symptoms in plain words.
- Finds 16 eye symptoms from ~150 phrases, fixes typos.
- Understands negation (*"no pain"*) with the NegEx algorithm.
- Detects onset, duration and which eye, then sets the urgency.
- The pre-trained **MiniLM** model reads parts the rules do not understand, by meaning.""")
    examples = ["Suddenly I see flashes and floaters in my right eye, no pain",
                "Reading is blurry for 2 years and I get headaches",
                "A dark curtian came over my left eye this morning",
                "Itchy watery eyes but no redness"]
    pick = st.pills("Examples", examples, key="nlp_example")
    text = st.text_area("Describe the symptoms", value=pick or examples[0], max_chars=600, key="nlp_text")
    a = semantic.analyse(text)
    if a.by_meaning:
        st.caption("Added by MiniLM from the meaning: " + ", ".join(a.by_meaning))
    # Highlighted text
    marked = html.escape(nlp.normalise(text))
    for wrong, right in a.corrected_words.items():
        marked = marked.replace(wrong, right)
    for f in sorted(a.findings, key=lambda f: -len(f.text)):
        cls = "neg" if f.negated else "pos"
        marked = marked.replace(f.text, f'<mark class="{cls}">{f.text}</mark>', 1)
    st.html('<style>.en-nlp mark.pos{background:#B7C9BE;color:#1E2226;padding:0 .2em;border-radius:4px}'
            '.en-nlp mark.neg{background:#e8e3d8;color:#1E2226;text-decoration:line-through;padding:0 .2em;border-radius:4px}'
            '.en-nlp{font-size:1.05rem;line-height:1.8;padding:.8rem 1rem;border-radius:12px;'
            'border:1px solid rgba(127,127,127,.25)}</style>'
            f'<div class="en-nlp">{marked}</div>')
    show = {"emergency": st.error, "urgent": st.warning}.get(a.triage, st.info)
    show(f"**Triage: {a.triage.upper()}** — {nlp.TRIAGE_TEXT[a.triage]}", icon=":material/neurology:")
    if a.findings:
        st.dataframe(pd.DataFrame([{"Symptom": f.label, "Words": f.text, "Status": "ruled out" if f.negated else "present",
                                    "Eye": f.laterality or "—"} for f in a.findings]), hide_index=True)
    ctx = {"Onset": a.onset or "—", "Duration (days)": a.duration_days if a.duration_days is not None else "—",
           "Severity": a.severity or "—", "Spelling fixed": ", ".join(f"{k}→{v}" for k, v in a.corrected_words.items()) or "—"}
    st.dataframe(pd.DataFrame([ctx]), hide_index=True)
    if a.reasons:
        st.caption("Why: " + "; ".join(a.reasons))

    st.subheader("How accurate is it?")
    dev, held = evaluate(), evaluate_set(HELD_OUT)
    ev = pd.DataFrame({
        "Test set": [f"Development ({dev['n']} sentences, used for tuning)", f"Held-out ({held['n']} new sentences)"],
        "Precision": [dev["precision"], held["precision"]], "Recall": [dev["recall"], held["recall"]],
        "F1": [dev["f1"], held["f1"]], "Negation": [dev["negation_accuracy"], held["negation_accuracy"]],
        "Triage": [dev["triage_accuracy"], held["triage_accuracy"]],
    })
    st.dataframe(ev, hide_index=True, column_config={c: st.column_config.NumberColumn(format="percent")
                                                    for c in ev.columns[1:]})
    st.caption("Held-out = honest estimate. Sentences were written by the developers, not taken from patients.")
    from ai import semantic_eval

    if semantic.available():
        cmp = semantic_eval.compare(semantic_eval.TEST)
        st.markdown(f"**Does MiniLM help?** {cmp['rules']['n']} separate test sentences with unusual wording:")
        st.dataframe(pd.DataFrame([{"Reader": n, "Precision": cmp[k]["precision"], "Recall": cmp[k]["recall"], "F1": cmp[k]["f1"]}
                                   for n, k in (("Rules only", "rules"), ("Rules + MiniLM", "with_minilm"))]), hide_index=True,
                     column_config={c: st.column_config.NumberColumn(format="percent") for c in ("Precision", "Recall", "F1")})
    if held["errors"]:
        with st.expander(f"Held-out mistakes ({len(held['errors'])})"):
            st.dataframe(pd.DataFrame(held["errors"]), hide_index=True)

# --- 3. Machine-learning referral model -------------------------------------------------------------
with t_ml:
    st.markdown("""**Referral model (scikit-learn)** — learns the clinician's *refer / don't refer* decision.
- Compares logistic regression, random forest and gradient boosting with cross-validation.
- Calibrates the best one so the output is a real probability.
- Explains each prediction: which results pushed the risk up or down.""")
    X, y, _ = referral_model.dataset_from_db()
    info = referral_model.readiness(y)
    bundle = referral_model.load()
    k1, k2, k3 = st.columns(3)
    k1.metric("Labelled real cases", f"{info['cases']} / {referral_model.MIN_CASES}")
    k2.metric("Referred", f"{info['referred']} / {referral_model.MIN_PER_CLASS}")
    k3.metric("Not referred", f"{info['not_referred']} / {referral_model.MIN_PER_CLASS}")
    st.progress(min(1.0, info["cases"] / referral_model.MIN_CASES),
                text="Real data ready for training" if info["ready"] else
                "Collect clinician references on Staff → Validation study to train the real model")

    def _show_card(card: dict, title: str) -> None:
        st.markdown(f"**{title}** · chosen: **{card['algorithm']}** · {card['cv_folds']}-fold cross-validation · "
                    f"{card['data']['cases']} cases")
        cv = pd.DataFrame(card["cv_results"]).T.reset_index().rename(columns={"index": "Model"})
        cv.columns = ["Model", "ROC-AUC", "Balanced acc.", "Sensitivity", "Specificity", "Brier (lower = better)"]
        st.dataframe(cv, hide_index=True, column_config={c: st.column_config.NumberColumn(format="%.3f")
                                                        for c in cv.columns[1:]})
        imp = pd.DataFrame([{"Feature": FEATURE_LABELS[k], "Importance": v} for k, v in card["importance"].items()])
        imp = imp.sort_values("Importance", ascending=False).head(10)
        st.altair_chart(alt.Chart(imp).mark_bar(color=colour("primary")).encode(
            x=alt.X("Importance:Q", title="Permutation importance (drop in ROC-AUC)"),
            y=alt.Y("Feature:N", sort="-x", title=None)).properties(height=280), width="stretch")

    staff = current_staff()
    if bundle:
        _show_card(bundle["card"], "Trained model (real clinic data)")
        st.caption(f"Trained {bundle['card']['trained_at']} · version {bundle['card']['version']}")
    if staff and info["ready"]:
        if st.button("Train / retrain on real data", type="primary", icon=":material/model_training:"):
            with st.spinner("Training and cross-validating…"):
                card = referral_model.train_from_db()
            db.audit(staff["username"], "model_trained", "referral_model", card["algorithm"])
            st.success(f"Model trained: {card['algorithm']}.")
            st.rerun()
    elif not staff:
        st.caption("Staff sign in (Staff → Patient records) to train the model.")

    payload = session_payload()
    if bundle and (payload.get("results") or {}):
        pred = referral_model.predict(bundle, payload)
        st.subheader("This session")
        st.metric("Predicted chance a clinician would refer", f"{pred['probability'] * 100:.0f}%", pred["band"],
                  delta_color="off")
        st.dataframe(pd.DataFrame([{"Result": e["label"], "Value": round(e["value"], 2),
                                    "Effect on risk": f"{e['effect'] * 100:+.0f} pts"} for e in pred["effects"]]),
                     hide_index=True)
        st.caption("Decision support only. Safety rules (urgent symptoms) always apply first.")

    with st.expander("Demo: train on simulated patients (teaching only)"):
        st.caption("SIMULATION — virtual patients labelled by screening rules + 8% disagreement noise. "
                   "Not clinical data. Nothing is saved or used for real patients.")
        if st.button("Run demo training (200 virtual patients)", icon=":material/science:", key="ml_demo"):
            @st.cache_data(show_spinner="Training 3 models with cross-validation…")
            def _demo():
                Xs, ys = referral_model.simulated_dataset(200, seed=0)
                return referral_model.train(Xs, ys, force=True)["card"]

            st.session_state.ml_demo_card = _demo()
        if st.session_state.get("ml_demo_card"):
            _show_card(st.session_state.ml_demo_card, "SIMULATION result")

# --- 4. Camera environment check ----------------------------------------------------------------------
with t_cam:
    st.markdown("""**Camera check (OpenCV)** — is the room ready for testing?
- Lighting, glare, side light, camera focus.
- Face detection: one person, centred, not too close.""")
    st.caption("The photo is analysed in memory and then discarded. It is never saved.")
    shot = st.camera_input("Take a photo sitting where you will do the test", key="env_cam")
    if shot is not None:
        try:
            img = vision_check.decode(shot.getvalue())
            if vision_check.cover_closed(img):
                raise ValueError("The camera cover is closed. Slide the small switch at the camera above the screen to open it.")
            m = vision_check.analyse_frame(img)
        except ValueError as e:
            st.error(str(e))
        else:
            c1, c2 = st.columns([1, 1.2], gap="large")
            c1.image(vision_check.annotate(img, m), caption=f"Face detector: {m['detector']}")
            with c2:
                (st.success if m["ok"] else st.warning)(
                    "Room is ready for testing." if m["ok"] else "Fix the items marked ✗, then retake.",
                    icon=":material/check_circle:" if m["ok"] else ":material/warning:")
                for c in m["checks"]:
                    st.markdown(f"{'✅' if c['ok'] else '❌'} **{c['check']}** — {c['message']}")
                st.caption(f"Brightness {m['brightness']}/100 · glare {m['glare_pct']}% · "
                           f"sharpness {m['sharpness']:.0f} · side-light {m['unevenness_pct']}%")

# --- 5. Model cards ------------------------------------------------------------------------------------
with t_cards:
    st.markdown("""
| Model | Type | Input → output | Evaluation | Main limits |
|---|---|---|---|---|
| **QUEST+ acuity** | Bayesian inference | answers → acuity + 95% range | simulation benchmark (tab 1) | assumes a logistic observer; not yet tested on patients |
| **Symptom NLP** | Rule-based NLP + NegEx | free text → symptoms, triage | dev + held-out sentence sets (tab 2) | English only; fixed vocabulary; negation scope can over-reach ("without glasses … blurry") |
| **Referral model** | Supervised ML (scikit-learn) | 15 features → referral probability | stratified cross-validation, calibration | needs ≥ 40 real labelled cases; only as good as its clinic's data |
| **Camera check** | OpenCV rules + YuNet (pre-trained) | photo → room and face checks | rule thresholds | approximate |
| **Refraction models** | Supervised ML on NHANES | eyesight, age → short sight, astigmatism, power range | tested on 3,595 other people | not a prescription; ages 12+; no eye surgery |
| **Child myopia** | Supervised ML on Orinda data | parent's answers → risk group | 124 test children | weak; ages 5–9; US children |
| **AI assistant** | Retrieval with MiniLM | question → checked answer | separate test questions (docs/AI_MODELS.md) | does not write its own text |
| **MiniLM** | Pre-trained language model | sentence → nearest symptom | separate test sentences | skips negated sentences |
""")
    st.caption("Full details: docs/AI_MODELS.md. None of these models diagnose disease or give a prescription.")
footer()
