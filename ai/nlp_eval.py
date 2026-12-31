"""Evaluation of the clinical NLP on a labelled set of developer-written sentences.

Each example lists the concepts that should be found as present, those that should be found as negated, and
the expected triage. Metrics: concept precision / recall / F1 (present), negation accuracy, triage accuracy.
These sentences test the software; they are not patient data and do not prove clinical accuracy.
"""

from __future__ import annotations

from ai.nlp import analyse

EXAMPLES: list[tuple[str, set[str], set[str], str]] = [
    ("Suddenly I see flashes and floaters in my right eye since this morning", {"flashes", "floaters"}, set(), "emergency"),
    ("A dark curtain came over my left eye an hour ago", {"curtain"}, set(), "emergency"),
    ("I lost my vision in one eye suddenly", {"vision_loss"}, set(), "emergency"),
    ("Bleach splashed in my eye", {"injury"}, set(), "emergency"),
    ("Straight lines look wavy in my right eye since yesterday", {"distortion"}, set(), "emergency"),
    ("Seeing double since this morning", {"double"}, set(), "emergency"),
    ("Lines look wavy for a few weeks", {"distortion"}, set(), "urgent"),
    ("I have some floaters for months, no flashes", {"floaters"}, {"flashes"}, "urgent"),
    ("Painful red eye and light hurts", {"pain", "red", "light_sensitivity"}, set(), "urgent"),
    ("My eye hurts a lot", {"pain"}, set(), "urgent"),
    ("Reading is blurry for 2 years, no pain", {"blur_near"}, {"pain"}, "routine"),
    ("I can not see the board, it is blurry", {"blur_distance"}, set(), "routine"),
    ("Eyes feel dry and gritty in the evening", {"dry"}, set(), "routine"),
    ("Headaches after using the computer", {"strain"}, set(), "routine"),
    ("Halos around lights when driving at night", {"glare", "night"}, set(), "routine"),
    ("Difficulty reading small print", {"blur_near"}, set(), "routine"),
    ("Itchy watery eyes but no redness", {"dry"}, {"red"}, "routine"),
    ("I do not have double vision or flashes", set(), {"double", "flashes"}, "none"),
    ("No pain, no redness, no floaters", set(), {"pain", "red", "floaters"}, "none"),
    ("Everything is fine, no problems", set(), set(), "none"),
    ("Denies eye pain. Blurry far away", {"blur_distance"}, {"pain"}, "routine"),
    ("My vision is hazy and cloudy slowly over years", {"blur_distance"}, set(), "routine"),
    ("Tired eyes and eye strain, without headache", {"strain"}, set(), "routine"),
    ("Sensitive to light", {"light_sensitivity"}, set(), "routine"),
    ("I see flashses of light", {"flashes"}, set(), "urgent"),
    ("Red eyes, no pain or discharge", {"red"}, {"pain"}, "routine"),
    ("Got hit in the eye with a ball", {"injury"}, set(), "emergency"),
    ("Blurry when reading my phone", {"blur_near"}, set(), "routine"),
]


def evaluate() -> dict:
    tp = fp = fn = 0
    neg_ok = neg_total = 0
    triage_ok = 0
    errors = []
    for text, present, negated, triage in EXAMPLES:
        a = analyse(text)
        got = {f.concept for f in a.present}
        got_neg = {f.concept for f in a.negated}
        tp += len(got & present)
        fp += len(got - present)
        fn += len(present - got)
        neg_total += len(negated)
        neg_ok += len(negated & got_neg)
        triage_ok += a.triage == triage
        if got != present or not negated <= got_neg or a.triage != triage:
            errors.append({"text": text, "expected": sorted(present), "found": sorted(got),
                           "expected_triage": triage, "triage": a.triage})
    precision = tp / (tp + fp) if tp + fp else 1.0
    recall = tp / (tp + fn) if tp + fn else 1.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"n": len(EXAMPLES), "precision": precision, "recall": recall, "f1": f1,
            "negation_accuracy": neg_ok / neg_total if neg_total else 1.0,
            "triage_accuracy": triage_ok / len(EXAMPLES), "errors": errors}


# Held-out sentences: written after tuning finished and never used to change the lexicon or rules.
# Their score is the honest estimate of how the NLP generalises to new wording.
HELD_OUT: list[tuple[str, set[str], set[str], str]] = [
    ("There is a grey shadow moving across my sight", {"curtain"}, set(), "emergency"),
    ("Words on the menu look fuzzy", {"blur_near"}, set(), "routine"),
    ("No floaters but my eyes are very itchy", {"dry"}, {"floaters"}, "routine"),
    ("Sudden double vision when I woke up", {"double"}, set(), "emergency"),
    ("My eyes burn after swimming", {"dry"}, set(), "routine"),
    ("Sparks of light in the corner of my eye for two days", {"flashes"}, set(), "emergency"),
    ("Driving at night is hard because of glare", {"night", "glare"}, set(), "routine"),
    ("Without glasses the tv is blurry", {"blur_distance"}, set(), "routine"),
    ("Sore eye and bloodshot", {"pain", "red"}, set(), "urgent"),
    ("I have no complaints", set(), set(), "none"),
    ("Strain and heavy eyes after work", {"strain"}, set(), "routine"),
    ("Acid got in my eye at work", {"injury"}, set(), "emergency"),
]


def evaluate_set(examples) -> dict:
    global EXAMPLES
    saved, EXAMPLES = EXAMPLES, examples
    try:
        return evaluate()
    finally:
        EXAMPLES = saved
