"""Train and evaluate EyeNova's models on the public datasets.

    python scripts/download_datasets.py
    python scripts/train_models.py

Protocol
* Refraction (NHANES): every choice (algorithm, threshold, range width) uses only the 2005-06 survey, with 5-fold
  cross-validation that keeps both eyes of a person in the same fold. The 2007-08 survey, which covers different
  people, is used once at the end as the test set.
* Child myopia (Orinda subset): stratified 80/20 split; choices by cross-validation on the 80 %.
* A small neural network is one of the candidates and is also shown on the test set for comparison.
* A do-nothing baseline is always reported, because accuracy alone looks good on unbalanced data.
"""

from __future__ import annotations

import json
import sys
import time
import warnings
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
warnings.filterwarnings("ignore")

import joblib  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import sklearn  # noqa: E402
from sklearn.base import clone  # noqa: E402
from sklearn.dummy import DummyClassifier, DummyRegressor  # noqa: E402
from sklearn.ensemble import (  # noqa: E402
    HistGradientBoostingClassifier,
    HistGradientBoostingRegressor,
    RandomForestClassifier,
    RandomForestRegressor,
)
from sklearn.impute import SimpleImputer  # noqa: E402
from sklearn.inspection import permutation_importance  # noqa: E402
from sklearn.linear_model import LogisticRegression, Ridge  # noqa: E402
from sklearn.metrics import (  # noqa: E402
    accuracy_score,
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    mean_absolute_error,
    mean_squared_error,
    precision_score,
    r2_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)
from sklearn.model_selection import GroupKFold, StratifiedKFold, cross_val_predict, train_test_split  # noqa: E402
from sklearn.neural_network import MLPClassifier, MLPRegressor  # noqa: E402
from sklearn.pipeline import make_pipeline  # noqa: E402
from sklearn.preprocessing import StandardScaler  # noqa: E402
from sklearn.tree import DecisionTreeClassifier  # noqa: E402

from ai import dataset_models as dm  # noqa: E402
from models.glasses_number import defocus_from_logmar  # noqa: E402

SEED, RECALL_GOAL = 42, 0.80


def prep(model, scale=False):
    steps = [SimpleImputer(strategy="median", add_indicator=True)] + ([StandardScaler()] if scale else [])
    return make_pipeline(*steps, model)


def neural_net(regression=False):
    """Two hidden layers (16 and 8 neurons), trained with Adam; stops when held-back rows no longer improve."""
    kind = MLPRegressor if regression else MLPClassifier
    return prep(kind(hidden_layer_sizes=(16, 8), alpha=1e-3, early_stopping=True, n_iter_no_change=12, max_iter=200, random_state=SEED), scale=True)


def classifiers() -> dict:
    return {
        "Baseline (always the most common answer)": DummyClassifier(strategy="prior"),
        "Logistic regression": prep(LogisticRegression(max_iter=2000), scale=True),
        "Decision tree": prep(DecisionTreeClassifier(max_depth=5, min_samples_leaf=40, random_state=SEED)),
        "Random forest": prep(RandomForestClassifier(200, max_depth=9, min_samples_leaf=15, n_jobs=4, random_state=SEED)),
        "Gradient boosting": HistGradientBoostingClassifier(max_depth=4, learning_rate=0.06, max_iter=150,
                                                            min_samples_leaf=40, random_state=SEED),
        "Neural network": neural_net(),
    }


def class_scores(y, p, threshold) -> dict:
    pred = (np.asarray(p) >= threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
    return {k: round(float(v), 3) for k, v in {
        "roc_auc": roc_auc_score(y, p), "average_precision": average_precision_score(y, p),
        "accuracy": accuracy_score(y, pred), "precision": precision_score(y, pred, zero_division=0),
        "recall": recall_score(y, pred), "specificity": tn / (tn + fp), "f1": f1_score(y, pred),
        "brier": brier_score_loss(y, p)}.items()} | {"confusion": [int(tn), int(fp), int(fn), int(tp)]}


def threshold_for_recall(y, p, goal=RECALL_GOAL) -> float:
    """Highest cut-off that still finds ``goal`` of the positives."""
    pos = np.sort(np.asarray(p)[np.asarray(y) == 1])
    return float(pos[int(np.floor((1 - goal) * len(pos)))])


def with_gaps(df: pd.DataFrame) -> pd.DataFrame:
    """Add a copy of the training rows with random optional answers removed, as happens in the app."""
    rng, gap = np.random.default_rng(SEED), df.copy()
    for c in ("logmar_other", "female", "diabetes", "wears_glasses"):
        gap.loc[rng.random(len(gap)) < 0.5, c] = np.nan
    return pd.concat([df, gap], ignore_index=True)


def grouped_oof(model, df, y, proba: bool) -> np.ndarray:
    """Out-of-fold predictions for the complete rows; both eyes and both copies of a person stay together."""
    out = np.zeros(len(df))
    for tr, va in GroupKFold(5).split(df, groups=df.person):
        fit = with_gaps(df.iloc[tr].assign(_y=np.asarray(y)[tr]))
        m = clone(model).fit(fit[dm.VISION_FEATURES], fit._y)
        x = df.iloc[va][dm.VISION_FEATURES]
        out[va] = m.predict_proba(x)[:, 1] if proba else m.predict(x)
    return out


def importance(model, X, y, scoring, labels) -> list[dict]:
    r = permutation_importance(model, X, y, scoring=scoring, n_repeats=3, random_state=SEED, max_samples=min(3000, len(X)))
    rows = [{"feature": labels[f], "importance": round(float(v), 4)} for f, v in zip(X.columns, r.importances_mean)]
    return sorted(rows, key=lambda d: -d["importance"])


def roc_points(y, p) -> list[dict]:
    fpr, tpr, _ = roc_curve(y, p)
    keep = np.unique(np.linspace(0, len(fpr) - 1, 45).astype(int))
    return [{"false_alarms": round(float(fpr[i]), 4), "found": round(float(tpr[i]), 4)} for i in keep]


def data_charts(train, test) -> dict:
    """Small summaries of the real data for the project page (no individual people)."""
    names = [f"20/{s}" for s in dm.SNELLEN] + ["worse"]
    ages = [(12, 19), (20, 29), (30, 39), (40, 49), (50, 59), (60, 69), (70, 85)]
    edges = np.arange(-6.25, 3.26, .5)
    counts, _ = np.histogram(train.se.clip(-6, 3), edges)
    return {
        "by_eyesight": [{"eyesight": n, "eyes": int(len(g)), "short_sight": round(float((g.se <= dm.MYOPIA_SE).mean()), 3),
                         "astigmatism": round(float((g.cyl >= dm.ASTIG_CYL).mean()), 3)}
                        for n, lm in zip(names, dm.LINES) if len(g := train[train.logmar == lm]) >= 30],
        "ages": [{"age": f"{a}-{b}", "set": s, "people": int(d[d.age.between(a, b)].person.nunique())}
                 for s, d in (("Training", train), ("Test", test)) for a, b in ages],
        "power": [{"power": round(float(e + .25), 2), "eyes": int(c)} for e, c in zip(edges, counts)]}


def train_refraction() -> tuple[dict, dict]:
    train, test = dm.load_nhanes("D"), dm.load_nhanes("E")
    assert not set(train.person) & set(test.person)
    X_test = test[dm.VISION_FEATURES]
    bundle, report = {}, {"train": {"eyes": len(train), "people": int(train.person.nunique()), "years": "2005-06"},
                          "test": {"eyes": len(test), "people": int(test.person.nunique()), "years": "2007-08"}}
    full = with_gaps(train)
    report["charts"] = data_charts(train, test)
    for task, target in (("myopia", lambda d: (d.se <= dm.MYOPIA_SE).astype(int)),
                         ("astigmatism", lambda d: (d.cyl >= dm.ASTIG_CYL).astype(int))):
        y, y_test, cv = target(train).values, target(test).values, {}
        oof = {n: grouped_oof(m, train, y, True) for n, m in classifiers().items()}
        for n, p in oof.items():
            cv[n] = {"roc_auc": round(roc_auc_score(y, p), 3), "average_precision": round(average_precision_score(y, p), 3)}
        best = max(cv, key=lambda n: cv[n]["roc_auc"])
        cut = threshold_for_recall(y, oof[best])
        model = clone(classifiers()[best]).fit(full[dm.VISION_FEATURES], target(full))
        p = model.predict_proba(X_test)[:, 1]
        eye_only = X_test.assign(logmar_other=np.nan, female=np.nan, diabetes=np.nan, wears_glasses=np.nan)
        base = np.full(len(y_test), y.mean())
        report[task] = {
            "algorithm": best, "threshold": round(cut, 3), "positives_train": round(float(y.mean()), 3),
            "positives_test": round(float(y_test.mean()), 3), "cv": cv, "test": class_scores(y_test, p, cut),
            "test_only_eyesight_and_age": class_scores(y_test, model.predict_proba(eye_only)[:, 1], cut),
            "baseline_test": class_scores(y_test, base, 1.0),
            "calibration": [{"predicted": round(float(p[g].mean()), 3), "actual": round(float(y_test[g].mean()), 3), "eyes": int(g.sum())}
                            for lo, hi in zip(np.arange(0, 1, .1), np.arange(.1, 1.1, .1)) if (g := (p >= lo) & (p < hi)).sum() >= 30],
            "importance": importance(model, X_test, y_test, "roc_auc", dm.VISION_LABELS)}
        # Shown for comparison only; the algorithm was already chosen by cross-validation above.
        net = neural_net().fit(full[dm.VISION_FEATURES], target(full))
        report[task]["roc"] = roc_points(y_test, p)
        report[task]["neural_network"] = {
            "test": class_scores(y_test, net.predict_proba(X_test)[:, 1], threshold_for_recall(y, oof["Neural network"])),
            "loss": dm.as_float(net[-1].loss_curve_), "weights": int(sum(w.size for w in (*net[-1].coefs_, *net[-1].intercepts_)))}
        if task == "myopia":
            grid = pd.DataFrame([(lm, a) for lm in dm.LINES for a in range(12, 81, 4)], columns=["logmar", "age"])
            grid["p"] = model.predict_proba(grid.assign(logmar_other=grid.logmar, female=np.nan, diabetes=0.0, wears_glasses=np.nan)[dm.VISION_FEATURES])[:, 1]
            report["charts"]["grid"] = [{"eyesight": f"20/{round(20 * 10 ** r.logmar)}" if r.logmar < 1.2 else "worse", "age": int(r.age),
                                         "chance": round(float(r.p), 3)} for r in grid.itertuples()]
        bundle[task] = {"model": model, "threshold": cut}
        print(f"{task}: {best} {report[task]['test']}", flush=True)

    # --- power (spherical equivalent, dioptres)
    regs = {"Baseline (always the average)": DummyRegressor(strategy="median"),
            "Linear regression (ridge)": prep(Ridge(1.0), scale=True),
            "Random forest": prep(RandomForestRegressor(150, max_depth=9, min_samples_leaf=15, n_jobs=4, random_state=SEED)),
            "Gradient boosting": HistGradientBoostingRegressor(loss="absolute_error", max_depth=4, learning_rate=0.06, max_iter=150,
                                                               min_samples_leaf=40, random_state=SEED),
            "Neural network": neural_net(regression=True)}
    y, y_test = train.se.values, test.se.values

    def reg_scores(t, p):
        return {"mae": round(mean_absolute_error(t, p), 3), "rmse": round(float(np.sqrt(mean_squared_error(t, p))), 3),
                "r2": round(r2_score(t, p), 3), "within_0.50": round(float((np.abs(t - p) <= .5).mean()), 3),
                "within_1.00": round(float((np.abs(t - p) <= 1).mean()), 3)}

    cv = {n: reg_scores(y, grouped_oof(m, train, y, False)) for n, m in regs.items()}
    best = min(cv, key=lambda n: cv[n]["mae"])

    def quantile(q):
        return HistGradientBoostingRegressor(loss="quantile", quantile=q, max_depth=4, learning_rate=0.06, max_iter=120,
                                             min_samples_leaf=40, random_state=SEED)

    lo, hi = grouped_oof(quantile(.1), train, y, False), grouped_oof(quantile(.9), train, y, False)
    widen = float(max(np.quantile(np.maximum(lo - y, y - hi), .8), 0))  # conformal correction for an 80 % range
    models = {"mid": clone(regs[best]), "low": quantile(.1), "high": quantile(.9)}
    for m in models.values():
        m.fit(full[dm.VISION_FEATURES], full.se)
    mid, lo, hi = (models[k].predict(X_test) for k in ("mid", "low", "high"))
    inside = (y_test >= lo - widen) & (y_test <= hi + widen)
    formula = np.array([-defocus_from_logmar(v) for v in test.logmar])
    blurred_myopes = (test.logmar.values > .1) & (y_test <= -.5)
    report["power"] = {
        "algorithm": best, "cv": cv, "test": reg_scores(y_test, mid),
        "baseline_test": reg_scores(y_test, np.full(len(y_test), np.median(y))),
        "range_target": 0.8, "range_covers": round(float(inside.mean()), 3),
        "range_width_median": round(float(np.median(hi - lo + 2 * widen)), 2),
        "by_eyesight": [{"eyesight": label, "eyes": int(g.sum()), "mae": round(mean_absolute_error(y_test[g], mid[g]), 2),
                         "range_covers": round(float(inside[g].mean()), 2)}
                        for label, g in (("20/20 to 20/25", test.logmar.values < .12),
                                         ("20/30 to 20/40", (test.logmar.values >= .12) & (test.logmar.values < .35)),
                                         ("20/50 or worse", test.logmar.values >= .35))],
        "short_sighted_blurred_eyes": {"eyes": int(blurred_myopes.sum()),
                                       "model_mae": round(mean_absolute_error(y_test[blurred_myopes], mid[blurred_myopes]), 2),
                                       "blur_formula_mae": round(mean_absolute_error(y_test[blurred_myopes], formula[blurred_myopes]), 2)},
        "importance": importance(models["mid"], X_test, y_test, "neg_mean_absolute_error", dm.VISION_LABELS)}
    bundle["power"] = {**models, "widen": widen}
    print("power:", best, report["power"]["test"], "covers", report["power"]["range_covers"], report["power"]["short_sighted_blurred_eyes"], flush=True)
    return bundle, report


def train_child() -> tuple[dict, dict]:
    df = dm.load_child()
    models = {
        "Baseline (always the most common answer)": DummyClassifier(strategy="prior"),
        "Logistic regression": prep(LogisticRegression(C=0.1, class_weight="balanced", max_iter=2000), scale=True),
        "Decision tree": prep(DecisionTreeClassifier(max_depth=3, min_samples_leaf=15, class_weight="balanced", random_state=SEED)),
        "Random forest": prep(RandomForestClassifier(200, max_depth=4, min_samples_leaf=8, class_weight="balanced", random_state=SEED))}
    tr, te = train_test_split(df, test_size=.2, stratify=df.myopic, random_state=SEED)
    folds = [StratifiedKFold(5, shuffle=True, random_state=s) for s in range(4)]

    def oof(m, cols, d):
        return np.mean([cross_val_predict(m, d[cols], d.myopic, cv=f, method="predict_proba")[:, 1] for f in folds], axis=0)

    preds = {n: oof(m, dm.CHILD_FEATURES, tr) for n, m in models.items()}
    cv = {n: {"roc_auc": round(roc_auc_score(tr.myopic, p), 3), "average_precision": round(average_precision_score(tr.myopic, p), 3)} for n, p in preds.items()}
    best = max(cv, key=lambda n: cv[n]["roc_auc"])
    cut = threshold_for_recall(tr.myopic, preds[best])
    model = clone(models[best]).fit(tr[dm.CHILD_FEATURES], tr.myopic)
    p = model.predict_proba(te[dm.CHILD_FEATURES])[:, 1]
    high = preds[best] >= cut
    rng, y_te = np.random.default_rng(SEED), te.myopic.values
    boots = [roc_auc_score(y_te[i], p[i]) for i in (rng.integers(0, len(te), len(te)) for _ in range(1000)) if 0 < y_te[i].sum() < len(te)]
    clinic = roc_auc_score(tr.myopic, oof(models["Logistic regression"], [*dm.CHILD_FEATURES, "spheq"], tr))
    report = {"algorithm": best, "threshold": round(cut, 3), "children": len(df), "became_myopic": int(df.myopic.sum()),
              "train": len(tr), "test_children": len(te), "cv": cv, "test": class_scores(te.myopic, p, cut),
              "baseline_test": class_scores(te.myopic, np.full(len(te), tr.myopic.mean()), 1.0),
              "test_auc_95ci": [round(float(v), 2) for v in np.quantile(boots, [.025, .975])],
              "rate_high": round(float(tr.myopic[high].mean()), 3), "rate_low": round(float(tr.myopic[~high].mean()), 3),
              "cv_auc_with_clinic_refraction": round(float(clinic), 3), "roc": roc_points(te.myopic, p),
              "by_parents": [{"parents": n, "children": int(len(g)), "rate": round(float(g.myopic.mean()), 3)}
                             for n in (0, 1, 2) if len(g := df[df.mommy + df.dadmy == n])],
              "importance": importance(model, tr[dm.CHILD_FEATURES], tr.myopic, "roc_auc", dm.CHILD_LABELS)}
    print("child:", best, report["test"], report["test_auc_95ci"], "with clinic refraction", report["cv_auc_with_clinic_refraction"], flush=True)
    return {"model": model, "threshold": cut, "rate_high": report["rate_high"], "rate_low": report["rate_low"]}, report


def main() -> None:
    t = time.time()
    refraction, r_report = train_refraction()
    child, c_report = train_child()
    dm.MODEL_FILE.parent.mkdir(exist_ok=True)
    joblib.dump({"refraction": refraction, "child": child}, dm.MODEL_FILE, compress=3)
    dm.METRICS_FILE.write_text(json.dumps({"trained_on": date.today().isoformat(), "sklearn": sklearn.__version__,
                                           "refraction": r_report, "child": c_report}, indent=2) + "\n", "utf-8")
    print(f"saved {dm.MODEL_FILE.name} ({dm.MODEL_FILE.stat().st_size / 1024:.0f} KB) in {time.time() - t:.0f} s")


if __name__ == "__main__":
    main()
