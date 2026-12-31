"""Bayesian adaptive visual-acuity testing (QUEST+ method).

Idea
----
Instead of walking down a fixed chart line by line, the computer keeps a *probability distribution*
(the posterior) over the patient's acuity threshold and, before every trial, chooses the letter size whose
answer is expected to reduce uncertainty the most (minimum expected entropy). After each answer the
posterior is updated with Bayes' rule.

Model
-----
4-alternative forced choice (Tumbling E: up/right/down/left).

    P(correct | x, t, s) = g + (1 - g - lam) * F(x; t, s)
    F(x; t, s)           = 1 / (1 + exp(-(x - t) / s))

x = letter size in logMAR (bigger = easier), t = threshold (unknown), s = slope (unknown),
g = 0.25 guess rate, lam = 0.02 lapse rate. t and s are estimated jointly (QUEST+, Watson 2017).

References
----------
* Watson AB (2017) QUEST+: a general multidimensional Bayesian adaptive psychometric method. J Vis 17(3):10.
* Watson AB, Pelli DG (1983) QUEST: a Bayesian adaptive psychometric method. Percept Psychophys 33:113-120.
* Bach M (1996) The Freiburg Visual Acuity Test. Optom Vis Sci 73:49-53 (adaptive acuity on screens).
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

import numpy as np

from models.visual_acuity import (
    DIRECTIONS,
    classify_logmar,
    decimal_acuity,
    optotype_height_px,
    snellen_imperial,
    snellen_metric,
)

GUESS = 0.25          # 4AFC
LAPSE = 0.02          # occasional finger slip / blink
THRESHOLDS = np.round(np.arange(-0.40, 1.41, 0.01), 2)   # logMAR grid for t
SLOPES = np.array([0.03, 0.05, 0.08, 0.12])              # logMAR, psychometric spread
PRIOR_MEAN, PRIOR_SD = 0.20, 0.45                        # weak population prior (most adults near 0.0-0.3)
MIN_TRIALS, MAX_TRIALS = 12, 30
TARGET_SD = 0.05      # stop when posterior SD of threshold <= 0.05 logMAR (half a chart line)
STIM_STEP = 0.05


def p_correct(x: np.ndarray | float, t: np.ndarray | float, s: np.ndarray | float) -> np.ndarray:
    """Psychometric function (probability of a correct answer)."""
    z = np.clip((np.asarray(x) - t) / s, -50, 50)
    return GUESS + (1 - GUESS - LAPSE) / (1 + np.exp(-z))


def _entropy(p: np.ndarray) -> float:
    p = p[p > 0]
    return float(-(p * np.log(p)).sum())


class QuestPlus:
    """Joint posterior over (threshold, slope) with expected-entropy stimulus selection."""

    def __init__(self, stimuli: np.ndarray, prior_mean: float = PRIOR_MEAN, prior_sd: float = PRIOR_SD):
        self.stimuli = np.asarray(stimuli, dtype=float)
        tt, ss = np.meshgrid(THRESHOLDS, SLOPES, indexing="ij")
        self.t, self.s = tt, ss
        prior = np.exp(-0.5 * ((tt - prior_mean) / prior_sd) ** 2)
        self.posterior = prior / prior.sum()
        # Pre-compute likelihood of "correct" for every stimulus x parameter pair: shape (n_stim, n_t, n_s)
        self._pc = np.stack([p_correct(x, tt, ss) for x in self.stimuli])

    def update(self, x: float, correct: bool) -> None:
        i = int(np.argmin(np.abs(self.stimuli - x)))
        like = self._pc[i] if correct else 1 - self._pc[i]
        post = self.posterior * like
        self.posterior = post / post.sum()

    def next_stimulus(self) -> float:
        """Stimulus with the minimum expected posterior entropy (maximum information gain)."""
        best, best_h = self.stimuli[0], math.inf
        for i, x in enumerate(self.stimuli):
            pc = self._pc[i]
            p_yes = float((self.posterior * pc).sum())
            post_yes = self.posterior * pc
            post_no = self.posterior * (1 - pc)
            h = 0.0
            if p_yes > 0:
                h += p_yes * _entropy(post_yes.ravel() / post_yes.sum())
            if p_yes < 1:
                h += (1 - p_yes) * _entropy(post_no.ravel() / post_no.sum())
            if h < best_h - 1e-12:
                best, best_h = x, h
        return float(best)

    # -- summaries ----------------------------------------------------------------------------
    def threshold_marginal(self) -> np.ndarray:
        return self.posterior.sum(axis=1)

    def mean(self) -> float:
        return float((THRESHOLDS * self.threshold_marginal()).sum())

    def sd(self) -> float:
        m = self.threshold_marginal()
        mu = (THRESHOLDS * m).sum()
        return float(math.sqrt(max(((THRESHOLDS - mu) ** 2 * m).sum(), 0.0)))

    def credible_interval(self, level: float = 0.95) -> tuple[float, float]:
        c = np.cumsum(self.threshold_marginal())
        lo = THRESHOLDS[int(np.searchsorted(c, (1 - level) / 2))]
        hi = THRESHOLDS[min(int(np.searchsorted(c, 1 - (1 - level) / 2)), len(THRESHOLDS) - 1)]
        return float(lo), float(hi)

    def slope_mean(self) -> float:
        return float((SLOPES * self.posterior.sum(axis=0)).sum())


def stimulus_grid(levels: list[float]) -> np.ndarray:
    """Letter sizes the screen can draw accurately (from the ETDRS level range), in 0.05 logMAR steps."""
    hi, lo = max(levels), min(levels)
    return np.round(np.arange(lo, hi + 1e-9, STIM_STEP), 2)


@dataclass
class AdaptiveAcuityTest:
    """One eye's adaptive test; same public interface as ``models.visual_acuity.AcuityTest``."""

    eye: str
    distance_m: float
    px_per_mm: float
    correction: str
    levels: list[float]
    pinhole: bool = False
    variant: int | None = None
    presentation: str = "adaptive"
    seed: int = field(default_factory=lambda: random.SystemRandom().randint(0, 2**31))
    trials: list[dict] = field(default_factory=list)
    finished: bool = False
    history: list[dict] = field(default_factory=list)   # posterior mean / CI after each trial (for charts)

    def __post_init__(self) -> None:
        if not self.levels:
            raise ValueError("No measurable acuity levels for this screen and distance.")
        if self.variant is not None:
            self.seed = 6271 * (self.variant + 1) + (0 if not self.pinhole else 15485863)
        self._rng = random.Random(self.seed)
        self._rebuild()

    # -- internal ------------------------------------------------------------------------------
    def _rebuild(self) -> None:
        self.q = QuestPlus(stimulus_grid(self.levels))
        self.history = []
        for tr in self.trials:
            self.q.update(tr["logmar"], tr["correct"])
            self._log()
        self._choose()

    def _log(self) -> None:
        lo, hi = self.q.credible_interval()
        self.history.append({"trial": len(self.history) + 1, "estimate": round(self.q.mean(), 3),
                             "ci_low": lo, "ci_high": hi, "sd": round(self.q.sd(), 3)})

    def _choose(self) -> None:
        self._x = self.q.next_stimulus()
        prev = self.trials[-1]["shown"] if self.trials else None
        # Direction is deterministic per (seed, trial number) so Previous/undo shows the same E again.
        r = random.Random(self.seed * 31 + len(self.trials))
        self._dir = r.choice([d for d in DIRECTIONS if d != prev])

    # -- current stimulus ---------------------------------------------------------------------
    @property
    def current_logmar(self) -> float:
        return self._x

    @property
    def current_direction(self) -> str:
        return self._dir

    def current_height_px(self) -> float:
        return optotype_height_px(self._x, self.distance_m, self.px_per_mm)

    @property
    def progress(self) -> float:
        if self.finished:
            return 1.0
        n = len(self.trials)
        by_count = n / MAX_TRIALS
        by_precision = 0.0 if n == 0 else min(1.0, TARGET_SD / max(self.q.sd(), 1e-6)) * (n / MIN_TRIALS if n < MIN_TRIALS else 1)
        return float(min(0.99, max(by_count, by_precision)))

    # -- answering -----------------------------------------------------------------------------
    def answer(self, response: str) -> None:
        if self.finished:
            return
        correct = response == self._dir
        self.trials.append({"logmar": self._x, "shown": self._dir, "response": response, "correct": correct})
        self.q.update(self._x, correct)
        self._log()
        n = len(self.trials)
        if n >= MAX_TRIALS or (n >= MIN_TRIALS and self.q.sd() <= TARGET_SD):
            self.finished = True
            return
        self._choose()

    def undo(self) -> bool:
        if not self.trials:
            return False
        self.trials.pop()
        self.finished = False
        self._rebuild()
        return True

    # -- scoring -------------------------------------------------------------------------------
    @property
    def responses(self) -> list[dict]:   # same name as the chart test, for shared UI code
        return self.trials

    def result(self) -> dict:
        est = self.q.mean()
        lo, hi = self.q.credible_interval()
        best, worst = min(self.levels), max(self.levels)
        ceiling = est <= best + 0.02
        floor = est >= worst
        lm = round(min(max(est, best), worst + 0.1), 2)
        category, meaning = classify_logmar(lm)
        correct = sum(t["correct"] for t in self.trials)
        inconsistent = sum(1 for t in self.trials if not t["correct"] and t["logmar"] >= est + 0.3)
        return {
            "method": "Bayesian adaptive (QUEST+)",
            "inconsistent_misses": inconsistent,
            "eye": self.eye,
            "pinhole": self.pinhole,
            "question_set": None if self.variant is None else self.variant + 1,
            "presentation": "adaptive",
            "logmar": lm,
            "ci95": [round(lo, 2), round(hi, 2)],
            "posterior_sd": round(self.q.sd(), 3),
            "slope_estimate": round(self.q.slope_mean(), 3),
            "snellen_metric": f"< {snellen_metric(worst)}" if floor else snellen_metric(lm),
            "snellen_imperial": f"< {snellen_imperial(worst)}" if floor else snellen_imperial(lm),
            "decimal": decimal_acuity(lm),
            "category": category,
            "meaning": meaning,
            "correct": correct,
            "presented": len(self.trials),
            "distance_m": self.distance_m,
            "correction": self.correction,
            "ceiling_reached": ceiling,
            "worse_than_chart": floor,
            "smallest_line": best,
            "largest_line": worst,
        }


# --- simulation (for the AI Lab benchmark and the unit tests; never used as a patient result) ------
def simulate_observer(true_t: float, slope: float = 0.05, seed: int = 0):
    """A virtual observer that answers according to the psychometric function."""
    rng = random.Random(seed)

    def respond(x: float, shown: str) -> str:
        if rng.random() < float(p_correct(x, true_t, slope)):
            return shown
        return rng.choice([d for d in DIRECTIONS if d != shown])

    return respond


def run_simulation(true_t: float, levels: list[float], slope: float = 0.05, seed: int = 0) -> AdaptiveAcuityTest:
    test = AdaptiveAcuityTest(eye="right", distance_m=3.0, px_per_mm=4.0, correction="sim", levels=levels, seed=seed)
    observer = simulate_observer(true_t, slope, seed + 1)
    while not test.finished:
        test.answer(observer(test.current_logmar, test.current_direction))
    return test


def run_chart_simulation(true_t: float, levels: list[float], slope: float = 0.05, seed: int = 0):
    """The same virtual observer on the standard ETDRS chart, for a fair efficiency comparison."""
    from models.visual_acuity import AcuityTest

    test = AcuityTest(eye="right", distance_m=3.0, px_per_mm=4.0, correction="sim", levels=sorted(levels, reverse=True),
                      seed=seed)
    observer = simulate_observer(true_t, slope, seed + 1)
    while not test.finished:
        test.answer(observer(test.current_logmar, test.current_direction))
    return test


def benchmark(levels: list[float], n: int = 100, seed: int = 0) -> dict:
    """Monte-Carlo comparison of QUEST+ vs the ETDRS chart on simulated observers."""
    rng = random.Random(seed)
    rows = []
    lo, hi = min(levels) + 0.05, max(levels) - 0.05
    for i in range(n):
        t = rng.uniform(lo, hi)
        s = rng.choice([0.04, 0.05, 0.07])
        a = run_simulation(t, levels, s, seed=seed * 1000 + i)
        c = run_chart_simulation(t, levels, s, seed=seed * 1000 + i)
        rows.append({"true": t, "quest_est": a.q.mean(), "quest_trials": len(a.trials),
                     "chart_est": c.logmar_score(), "chart_trials": len(c.responses)})

    def rmse(key):
        return math.sqrt(sum((r[key] - r["true"]) ** 2 for r in rows) / len(rows))

    def bias(key):
        return sum(r[key] - r["true"] for r in rows) / len(rows)

    return {
        "n": n,
        "quest_rmse": rmse("quest_est"), "chart_rmse": rmse("chart_est"),
        "quest_bias": bias("quest_est"), "chart_bias": bias("chart_est"),
        "quest_trials": sum(r["quest_trials"] for r in rows) / n,
        "chart_trials": sum(r["chart_trials"] for r in rows) / n,
        "rows": rows,
    }
