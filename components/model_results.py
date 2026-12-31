"""AI Lab tab: the public datasets, the models trained on them, and how well they did on people they had not seen."""

from __future__ import annotations

import altair as alt
import pandas as pd
import streamlit as st

from ai.dataset_models import metrics
from components.theme import colour

DATASETS = [
    ("NHANES 2005-06 and 2007-08, vision exam", "US CDC / NCHS", "Short sight, astigmatism, power range"),
    ("Orinda Longitudinal Study of Myopia (subset)", "aplore3 package", "Child myopia risk"),
]
PRETRAINED = [
    ("MediaPipe Face Landmarker", "Google", "Distance, blinks, camera check"),
    ("YuNet", "OpenCV Zoo", "Face in the room photo check"),
    ("all-MiniLM-L6-v2", "sentence-transformers", "Symptoms in unusual wording"),
]


def _classification(r: dict, what: str) -> None:
    t, b = r["test"], r["baseline_test"]
    st.dataframe(pd.DataFrame([
        {"Model": r["algorithm"], **{k: t[k] for k in ("roc_auc", "accuracy", "precision", "recall", "f1")}},
        {"Model": "Baseline (always 'no')", **{k: b[k] for k in ("roc_auc", "accuracy", "precision", "recall", "f1")}},
    ]).rename(columns={"roc_auc": "ROC AUC", "accuracy": "Accuracy", "precision": "Precision", "recall": "Recall", "f1": "F1"}),
        hide_index=True)
    tn, fp, fn, tp = t["confusion"]
    st.caption(f"Of {tp + fn:,} with {what}, it found {tp:,} and missed {fn:,}. It also flagged {fp:,} of {tn + fp:,} without it. "
               "The baseline can have higher accuracy but finds nobody, so judge by recall, precision and ROC AUC.")


def _choice(cv: dict, column: str, key: str) -> None:
    st.markdown("**How the algorithm was chosen** (cross-validation on the training people only)")
    st.dataframe(pd.DataFrame([{"Algorithm": n, column: v[key]} for n, v in cv.items()]), hide_index=True)


def _importance(rows: list[dict]) -> None:
    st.markdown("**What the model relies on**")
    st.altair_chart(alt.Chart(pd.DataFrame(rows)).mark_bar(color=colour("primary")).encode(
        x=alt.X("importance:Q", title="Loss of quality when this answer is shuffled"),
        y=alt.Y("feature:N", sort="-x", title=None)).properties(height=28 * len(rows) + 30), width="stretch")


def model_results() -> None:
    m = metrics()
    st.markdown("**Models trained on real public data**")
    c1, c2 = st.columns(2)
    c1.dataframe(pd.DataFrame(DATASETS, columns=["Dataset", "Source", "Used for"]), hide_index=True)
    c2.dataframe(pd.DataFrame(PRETRAINED, columns=["Pre-trained model", "Source", "Used for"]), hide_index=True)
    if not m:
        st.warning("No trained models found. Run scripts/download_datasets.py and then scripts/train_models.py.")
        return
    r, child = m["refraction"], m["child"]
    st.caption(f"Adult models: trained on {r['train']['eyes']:,} eyes ({r['train']['people']:,} people, {r['train']['years']}) and tested "
               f"once on {r['test']['eyes']:,} eyes of {r['test']['people']:,} different people ({r['test']['years']}).")
    pick = st.segmented_control("Model", ["Short sight", "Astigmatism", "Power range", "Child myopia"], default="Short sight",
                                required=True, key="lab_trained_pick")
    if pick in ("Short sight", "Astigmatism"):
        d = r["myopia" if pick == "Short sight" else "astigmatism"]
        _classification(d, "short sight (-1.00 or stronger)" if pick == "Short sight" else "astigmatism (1.00 or more)")
        st.markdown("**Can its percentages be trusted?** Points close to the dashed line mean yes.")
        cal = pd.DataFrame(d["calibration"])
        line = alt.Chart(pd.DataFrame({"x": [0, 1], "y": [0, 1]})).mark_line(color="grey", strokeDash=[4, 4]).encode(x="x:Q", y="y:Q")
        pts = alt.Chart(cal).mark_line(point=True, color=colour("primary")).encode(
            x=alt.X("predicted:Q", title="Predicted chance"), y=alt.Y("actual:Q", title="Actual share"), tooltip=["predicted", "actual", "eyes"])
        st.altair_chart((line + pts).properties(height=260), width="stretch")
        _choice(d["cv"], "ROC AUC", "roc_auc")
        _importance(d["importance"])
    elif pick == "Power range":
        p = r["power"]
        cols = {"mae": "MAE (D)", "rmse": "RMSE (D)", "r2": "R²", "within_0.50": "Within 0.50 D", "within_1.00": "Within 1.00 D"}
        st.dataframe(pd.DataFrame([{"Model": p["algorithm"], **p["test"]}, {"Model": "Baseline (average)", **p["baseline_test"]}])
                     .rename(columns=cols), hide_index=True)
        st.caption(f"R² {p['test']['r2']:.2f} is weak: eyesight alone does not determine the power. That is why the app shows a range. "
                   f"The range was built to contain 80% of people and contained {p['range_covers'] * 100:.0f}% in the test.")
        st.dataframe(pd.DataFrame(p["by_eyesight"]).rename(columns={"eyesight": "Eyesight", "eyes": "Eyes", "mae": "MAE (D)",
                                                                    "range_covers": "Share inside range"}), hide_index=True)
        s = p["short_sighted_blurred_eyes"]
        st.markdown(f"**Check of the Glasses number formula on real people:** for {s['eyes']:,} short-sighted eyes with blurred distance "
                    f"vision, its letter formula was wrong by {s['blur_formula_mae']:.2f} D on average (trained model: {s['model_mae']:.2f} D).")
        _choice(p["cv"], "MAE (D)", "mae")
        _importance(p["importance"])
    else:
        _classification(child, "later short sight")
        st.caption(f"With only {child['test_children']} test children the true ROC AUC could be {child['test_auc_95ci'][0]:.2f} to "
                   f"{child['test_auc_95ci'][1]:.2f}. Adding a clinic's refraction measurement raises cross-validated ROC AUC to "
                   f"{child['cv_auc_with_clinic_refraction']:.2f}, which shows how much an eye exam matters.")
        _choice(child["cv"], "ROC AUC", "roc_auc")
        _importance(child["importance"])
