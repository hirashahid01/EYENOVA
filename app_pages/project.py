"""Presentation page: how the system works, which AI it uses, the data behind it and how good the predictions are."""

import altair as alt
import pandas as pd
import streamlit as st

from ai.dataset_models import chance_curve, metrics, predict_refraction
from components.theme import colour
from components.ui import disclaimer_box, footer, nav_button, page_header, page_theme

page_theme("dark")
page_header("How EyeNova works", "The system, its AI models, the real data behind them and how well they predict.", "chart", "teal",
            variant="dark", art="badge:chart")

m = metrics()
if not m:
    st.warning("The trained models are not installed. Run scripts/train_models.py.")
    footer()
    st.stop()
r, child = m["refraction"], m["child"]
MAIN, GREY, INK = colour("primary", "titanium_aqua"), colour("highlight", "titanium_aqua"), colour("text")
PCT = alt.Axis(format="%")


def bars(df: pd.DataFrame, x: str, y: str, x_title: str, y_title: str, *, sort=None, pct=False, height=260, highlight=None):
    """One-colour columns with the value on top; ``highlight`` keeps the colour for one bar and greys the rest."""
    fill = alt.value(MAIN) if highlight is None else alt.condition(alt.datum[x] == highlight, alt.value(MAIN), alt.value(GREY))
    fmt = ".0%" if pct else ","
    base = alt.Chart(df).encode(
        x=alt.X(f"{x}:N", sort=sort or list(df[x]), title=x_title, axis=alt.Axis(labelAngle=0)),
        y=alt.Y(f"{y}:Q", title=y_title, axis=PCT if pct else alt.Axis(tickCount=5), scale=alt.Scale(domainMax=float(df[y].max()) * 1.12)),
        tooltip=[alt.Tooltip(f"{x}:N", title=x_title), alt.Tooltip(f"{y}:Q", title=y_title, format=fmt)])
    return (base.mark_bar(cornerRadiusEnd=4, size=26).encode(color=fill)
            + base.mark_text(dy=-8, color=INK).encode(text=alt.Text(f"{y}:Q", format=fmt))).properties(height=height)


def ranked(rows: list[dict], label: str, value: str, title: str, best: str | None = None, fmt=".3f", ascending=False):
    """Horizontal bars, best first."""
    df = pd.DataFrame(rows).sort_values(value, ascending=ascending)
    fill = alt.value(MAIN) if best is None else alt.condition(alt.datum[label] == best, alt.value(MAIN), alt.value(GREY))
    base = alt.Chart(df).encode(y=alt.Y(f"{label}:N", sort=list(df[label]), title=None, axis=alt.Axis(labelLimit=240)),
                                x=alt.X(f"{value}:Q", title=title), tooltip=[label, alt.Tooltip(f"{value}:Q", format=fmt)])
    return (base.mark_bar(cornerRadiusEnd=4, size=16).encode(color=fill)
            + base.mark_text(align="left", dx=5, color=INK).encode(text=alt.Text(f"{value}:Q", format=fmt))).properties(height=30 * len(df) + 40)


t = r["myopia"]["test"]
st.html(
    '<div class="en-dark"><div class="en-stats" style="margin-top:0">'
    + "".join(f'<div class="en-stat"><div class="k">{k}</div><div class="v">{v}</div></div>' for k, v in (
        ("People in the data", f"{r['train']['people'] + r['test']['people'] + child['children']:,}"),
        ("Trained models", "4"), ("Pre-trained AI models", "3"),
        ("Short sight ROC AUC", f"{t['roc_auc']:.2f}"), ("Short-sighted eyes found", f"{t['recall'] * 100:.0f}%")))
    + "</div></div>")

view = st.segmented_control("Section", ["System", "AI models", "Data", "Results", "Try a prediction"], default="System", required=True,
                            key="project_view", label_visibility="collapsed")

if view == "System":
    st.subheader("From your answer to the report")
    st.html(
        '<div class="en-flow">'
        "<div><b>1. You</b><span>Answer on screen, type symptoms, or use the camera</span></div>"
        "<div><b>2. Interface</b><span>Streamlit pages draw letters at their true size</span></div>"
        "<div><b>3. Tests</b><span>Clinical rules score every answer</span></div>"
        "<div><b>4. AI</b><span>Models read symptoms, find faces and predict short sight</span></div>"
        "<div><b>5. Storage</b><span>Results are encrypted in a local database</span></div>"
        "<div><b>6. Report</b><span>Table, advice and PDF</span></div></div>")
    a, b = st.columns(2)
    with a, st.container(key="glass_project_example", height="stretch"):
        st.markdown("#### One answer, step by step")
        st.markdown("1. The screen shows an E for 3 metres and you press **Right**.\n2. The answer is marked right or wrong.\n"
                    "3. QUEST+ updates its belief about your eyesight and picks the most useful next size.\n"
                    "4. After 12 to 30 letters it is sure enough and stops.\n5. The score, your age and other answers go to the trained models.\n"
                    "6. They return a chance of short sight and a likely power range.\n7. The result is saved and added to your report.")
    with b, st.container(key="glass_project_code", height="stretch"):
        st.markdown("#### Where it is in the code")
        st.dataframe(pd.DataFrame([
            ("app.py, app_pages/", "Pages and menu", "Python"), ("components/", "Camera, keyboard, charts", "Python, JavaScript"),
            ("models/", "Scoring rules of the eye tests", "Python"), ("ai/", "All AI", "Python"),
            ("scripts/train_models.py", "Training and testing", "Python"), ("datasets/, trained_models/", "Real data and trained models", "—"),
            ("database/", "Encrypted records", "Python, SQL"), ("assets/styles.css", "Design", "CSS"),
        ], columns=["Folder", "What it does", "Language"]), hide_index=True)
    nav_button("app_pages/assistant.py", "Ask the AI assistant about it", ":material/forum:")

elif view == "AI models":
    st.subheader("Eight kinds of AI, one job each")
    st.dataframe(pd.DataFrame([
        ("Random forest", "Machine learning, trained here", "Chance of short sight and of astigmatism", "NHANES"),
        ("Gradient boosting", "Machine learning, trained here", "Likely power range", "NHANES"),
        ("Random forest (children)", "Machine learning, trained here", "Child myopia risk group", "Orinda study"),
        ("QUEST+", "Bayesian statistics", "Picks the next letter size", "No training needed"),
        ("MiniLM", "Language model, pre-trained", "Understands symptoms; finds answers in the chat", "By sentence-transformers"),
        ("MediaPipe Face Landmarker", "Neural network, pre-trained", "Distance, blinks, camera check", "By Google"),
        ("YuNet", "Neural network, pre-trained", "Face in the room photo", "By OpenCV Zoo"),
        ("NegEx rules", "Rule-based language AI", "Understands “no pain”", "Written rules"),
    ], columns=["AI", "Type", "What it does", "Learned from"]), hide_index=True)
    st.subheader("Which algorithm predicts best?")
    task = st.segmented_control("Task", ["Short sight", "Astigmatism", "Power"], default="Short sight", required=True, key="project_task")
    d = r[{"Short sight": "myopia", "Astigmatism": "astigmatism", "Power": "power"}[task]]
    rows = [{"Algorithm": "Baseline" if n.startswith("Baseline") else n, "score": v["mae" if task == "Power" else "roc_auc"]}
            for n, v in d["cv"].items()]
    st.altair_chart(ranked(rows, "Algorithm", "score", "Average error in dioptres (lower is better)" if task == "Power"
                           else "ROC AUC in cross-validation (0.5 = guessing, 1 = perfect)", best=d["algorithm"], ascending=task == "Power"),
                    width="stretch")
    st.caption(f"{d['algorithm']} was chosen, using the training people only. The coloured bar is the one the app uses.")
    if task != "Power":
        nn = d["neural_network"]
        a, b = st.columns(2)
        with a:
            st.markdown("**The neural network while it learned**")
            loss = pd.DataFrame({"Round": range(1, len(nn["loss"]) + 1), "Error": nn["loss"]})
            st.altair_chart(alt.Chart(loss).mark_line(color=MAIN, strokeWidth=2, point=alt.OverlayMarkDef(size=60, color=MAIN)).encode(
                x=alt.X("Round:Q", title="Training round", axis=alt.Axis(tickMinStep=1)),
                y=alt.Y("Error:Q", title="Training error (log loss)", scale=alt.Scale(zero=False)), tooltip=["Round", "Error"])
                .properties(height=240), width="stretch")
        with b:
            st.markdown("**On unseen people**")
            st.dataframe(pd.DataFrame([{"Model": n, "ROC AUC": s["roc_auc"], "Recall": s["recall"], "Precision": s["precision"], "F1": s["f1"]}
                                       for n, s in ((f"{d['algorithm']} (used)", d["test"]), ("Neural network", nn["test"]))]), hide_index=True)
            st.caption(f"The network has two hidden layers (16 and 8 neurons) and {nn['weights']} weights. With only six inputs, "
                       "a bigger network has little to gain.")

elif view == "Data":
    ch = r["charts"]
    st.subheader("Worse eyesight, more short sight")
    st.caption(f"NHANES 2005-06, {r['train']['eyes']:,} eyes tested without glasses. This is the pattern the models learn.")
    e = pd.DataFrame(ch["by_eyesight"])
    a, b = st.columns(2)
    a.markdown("**Share that is short-sighted (-1.00 or stronger)**")
    a.altair_chart(bars(e, "eyesight", "short_sight", "Eyesight", "Short-sighted", pct=True), width="stretch")
    b.markdown("**Share with astigmatism (1.00 or more)**")
    b.altair_chart(bars(e, "eyesight", "astigmatism", "Eyesight", "With astigmatism", pct=True), width="stretch")
    a, b = st.columns(2)
    a.markdown("**Measured power of the eyes**")
    a.altair_chart(alt.Chart(pd.DataFrame(ch["power"])).mark_bar(color=MAIN, cornerRadiusEnd=3, size=16).encode(
        x=alt.X("power:Q", title="Power in dioptres (minus = short sight)"), y=alt.Y("eyes:Q", title="Eyes"), tooltip=["power", "eyes"])
        .properties(height=250), width="stretch")
    a.caption("Most eyes are close to 0. The end bars include everything beyond them.")
    b.markdown("**People by age**")
    b.altair_chart(alt.Chart(pd.DataFrame(ch["ages"])).mark_bar(cornerRadiusEnd=3).encode(
        x=alt.X("age:N", title="Age", axis=alt.Axis(labelAngle=0)), xOffset=alt.XOffset("set:N", sort=["Training", "Test"]),
        y=alt.Y("people:Q", title="People"),
        color=alt.Color("set:N", sort=["Training", "Test"], scale=alt.Scale(domain=["Training", "Test"], range=[MAIN, GREY]),
                        legend=alt.Legend(orient="top", title=None)), tooltip=["set", "age", "people"]).properties(height=250), width="stretch")
    b.caption("Training and test are different people from different years.")
    st.subheader("Children: parents matter")
    p = pd.DataFrame(child["by_parents"])
    p["parents"] = p["parents"].map({0: "None", 1: "One", 2: "Both"})
    a, b = st.columns([1, 1])
    a.altair_chart(bars(p, "parents", "rate", "Short-sighted parents", "Became short-sighted", pct=True, height=230), width="stretch")
    b.markdown(f"In the Orinda study, {child['became_myopic']} of {child['children']} children became short-sighted within five years. "
               "The share was higher when parents were short-sighted.")
    st.caption("Sources, terms and method: docs/DATASETS.md")

elif view == "Results":
    st.subheader("How good are the predictions?")
    st.caption(f"Tested on {r['test']['people']:,} people from other years whom the models had never seen.")
    pick = st.segmented_control("Prediction", ["Short sight", "Astigmatism", "Child myopia"], default="Short sight", required=True, key="project_result")
    d = {"Short sight": r["myopia"], "Astigmatism": r["astigmatism"], "Child myopia": child}[pick]
    s = d["test"]
    tn, fp, fn, tp = s["confusion"]
    c = st.columns(4)
    c[0].metric("ROC AUC", f"{s['roc_auc']:.2f}", help="0.5 is guessing, 1 is perfect")
    c[1].metric("Found (recall)", f"{s['recall'] * 100:.0f}%")
    c[2].metric("Right when it flags (precision)", f"{s['precision'] * 100:.0f}%")
    c[3].metric("F1", f"{s['f1']:.2f}")
    a, b = st.columns(2)
    with a:
        st.markdown("**ROC curve**")
        line = alt.Chart(pd.DataFrame(d["roc"])).mark_line(color=MAIN, strokeWidth=2).encode(
            x=alt.X("false_alarms:Q", title="False alarms", axis=PCT), y=alt.Y("found:Q", title="Found", axis=PCT),
            tooltip=[alt.Tooltip("false_alarms:Q", format=".0%", title="False alarms"), alt.Tooltip("found:Q", format=".0%", title="Found")])
        guess = alt.Chart(pd.DataFrame({"x": [0, 1], "y": [0, 1]})).mark_line(color=GREY, strokeDash=[4, 4]).encode(x="x:Q", y="y:Q")
        st.altair_chart((guess + line).properties(height=280), width="stretch")
        st.caption("The closer the line is to the top left corner, the better. The dashed line is guessing.")
    with b:
        st.markdown("**Right and wrong answers**")
        who = "children" if pick == "Child myopia" else "eyes"
        cells = pd.DataFrame([("Has it", "Flagged", tp, "found"), ("Has it", "Not flagged", fn, "missed"),
                              ("Does not", "Flagged", fp, "false alarm"), ("Does not", "Not flagged", tn, "correctly cleared")],
                             columns=["Truth", "AI", "n", "what"])
        cells["share"] = cells.n / cells.groupby("Truth").n.transform("sum")
        cells["label"] = cells.n.map("{:,}".format) + " " + cells.what
        base = alt.Chart(cells).encode(x=alt.X("AI:N", sort=["Flagged", "Not flagged"], title="AI says", axis=alt.Axis(labelAngle=0)),
                                       y=alt.Y("Truth:N", sort=["Has it", "Does not"], title="Truth"))
        heat = base.mark_rect(stroke=colour("surface"), strokeWidth=3).encode(
            color=alt.Color("share:Q", scale=alt.Scale(range=[colour("soft", "titanium_aqua"), MAIN], domain=[0, 1]), legend=None),
            tooltip=["Truth", "AI", alt.Tooltip("n:Q", title=who.title(), format=","), alt.Tooltip("share:Q", format=".0%", title="Share of row")])
        text = base.mark_text(fontSize=14, fontWeight=600).encode(
            text="label:N", color=alt.condition(alt.datum.share > .55, alt.value(colour("on", "titanium_aqua")), alt.value(INK)))
        st.altair_chart((heat + text).properties(height=280), width="stretch")
        st.caption(f"Number of {who}. A stronger colour means a larger share of that row.")
    st.markdown("**What the model looks at most**")
    st.altair_chart(ranked(d["importance"], "feature", "importance", "Loss of quality when this answer is shuffled"), width="stretch")
    if pick == "Child myopia":
        st.info(f"This model is weak. With {child['test_children']} test children, the true ROC AUC could be anywhere from "
                f"{child['test_auc_95ci'][0]:.2f} to {child['test_auc_95ci'][1]:.2f}.")
    else:
        st.info(f"Accuracy is {s['accuracy'] * 100:.0f}%, but always answering “no” would score {d['baseline_test']['accuracy'] * 100:.0f}% and find nobody. "
                "That is why recall and ROC AUC matter more here.")
    nav_button("app_pages/ai_lab.py", "More tests in the AI Lab", ":material/science:", primary=False)

else:
    st.subheader("Try a prediction")
    lines = {"6/6 (20/20)": 0.0, "6/7.5 (20/25)": .097, "6/9 (20/30)": .176, "6/12 (20/40)": .301, "6/15 (20/50)": .398, "6/18 (20/60)": .477,
             "6/24 (20/80)": .602, "6/60 (20/200)": 1.0}
    a, b = st.columns([1, 1.5], gap="large")
    with a:
        sight = st.select_slider("Eyesight without glasses, both eyes", list(lines), value="6/12 (20/40)", key="project_sight")
        age = st.slider("Age", 12, 80, 21, key="project_age")
        wears = st.toggle("Uses distance glasses", key="project_wears")
        with st.spinner("Asking the trained models..."):
            p = predict_refraction(lines[sight], age, lines[sight], diabetes=0.0, wears_glasses=float(wears))
    with b:
        if p is None:
            st.error("The trained model could not be loaded. Run scripts/train_models.py.")
        else:
            c = st.columns(3)
            c[0].metric("Chance of short sight", f"{p['p_myopia'] * 100:.0f}%")
            c[1].metric("Chance of astigmatism", f"{p['p_astigmatism'] * 100:.0f}%")
            c[2].metric("Likely power range", f"{p['power_low']:+.1f} to {p['power_high']:+.1f}")
            curve = pd.DataFrame({"Eyesight": list(lines), "Chance": chance_curve(list(lines.values()), age, wears)})
            st.markdown(f"**Chance of short sight at age {age}**")
            st.altair_chart(bars(curve, "Eyesight", "Chance", "Eyesight", "Chance", pct=True, height=250, highlight=sight), width="stretch")
    st.markdown("**The whole pattern: eyesight and age together**")
    g = pd.DataFrame(r["charts"]["grid"])
    st.altair_chart(alt.Chart(g).mark_rect(stroke=colour("surface"), strokeWidth=2).encode(
        x=alt.X("age:O", title="Age", axis=alt.Axis(labelAngle=0)), y=alt.Y("eyesight:N", sort=list(dict.fromkeys(g.eyesight)), title="Eyesight"),
        color=alt.Color("chance:Q", title="Chance of short sight", scale=alt.Scale(range=[colour("soft", "titanium_aqua"), MAIN]),
                        legend=alt.Legend(format=".0%", orient="top")),
        tooltip=["age", "eyesight", alt.Tooltip("chance:Q", format=".0%")]).properties(height=300), width="stretch")
    st.caption("Predictions of the trained random forest. They describe groups of similar people and are not a prescription.")

disclaimer_box()
footer()
