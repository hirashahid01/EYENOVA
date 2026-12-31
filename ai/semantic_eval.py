"""Does MiniLM help the symptom reader? Sentences that avoid the rule dictionary's own wording.

DEV was used to choose the similarity threshold. TEST was written at the same time and not used for any choice.
All sentences were written by the developers. They are not patient data and do not prove clinical accuracy.
"""

from __future__ import annotations

from ai import nlp, semantic

Case = tuple[str, set[str]]

DEV: list[Case] = [
    ("part of my view is covered by something black", {"curtain"}),
    ("I notice bright zigzags at the side of my eye", {"flashes"}),
    ("little flies seem to move about whenever I look at a white wall", {"floaters"}),
    ("the window frame seems bent when I look at it", {"distortion"}),
    ("I see each car twice", {"double"}),
    ("there is a throbbing feeling in my eyeball", {"pain"}),
    ("a ball struck my eye during cricket", {"injury"}),
    ("I can't recognise people on the other side of the road", {"blur_distance"}),
    ("I need to stretch my arm to see the newspaper", {"blur_near"}),
    ("my eyes are exhausted after a day at the computer", {"strain"}),
    ("it feels as if grit is stuck under my eyelids", {"dry"}),
    ("I find it hard to see on unlit roads in the evening", {"night"}),
    ("street lamps look like they have big rings", {"glare"}),
    ("I came for my yearly check", set()),
    ("my father had an operation on his knee", set()),
    ("I bought my glasses three years ago", set()),
    ("I like to watch cricket on weekends", set()),
    ("I take tablets for blood pressure", set()),
]

TEST: list[Case] = [
    ("the lower half of what I see has turned black", {"curtain"}),
    ("I keep noticing quick bright streaks when I move my head", {"flashes"}),
    ("squiggly threads drift about when I look at the sky", {"floaters"}),
    ("the lines on my notebook seem to bend in the middle", {"distortion"}),
    ("there are two moons when I look up", {"double"}),
    ("it feels like a knife behind my eye", {"pain"}),
    ("a twig poked me in the eye", {"injury"}),
    ("I can't tell which bus is coming until it is very near", {"blur_distance"}),
    ("I struggle to thread a needle these days", {"blur_near"}),
    ("after hours on my laptop my eyes ache and feel heavy", {"strain"}),
    ("my eyelids feel scratchy when I wake up", {"dry"}),
    ("I bump into things when the lights are low", {"night"}),
    ("car headlights look like big stars", {"glare"}),
    ("sunshine makes me close my eyes", {"light_sensitivity"}),
    ("one eye stopped seeing this afternoon", {"vision_loss"}),
    ("the white part of my eye looks like blood", {"red"}),
    ("I would like a certificate for my driving licence", set()),
    ("my sister also wears glasses", set()),
    ("I am a teacher and I have two children", set()),
    ("I had lunch before coming here", set()),
    ("I have had asthma since childhood", set()),
    ("please send the report to my email", set()),
]


def score(cases: list[Case], reader) -> dict:
    tp = fp = fn = 0
    errors = []
    for text, want in cases:
        got = {f.concept for f in reader(text).present}
        tp, fp, fn = tp + len(got & want), fp + len(got - want), fn + len(want - got)
        if got != want:
            errors.append({"text": text, "expected": sorted(want), "found": sorted(got)})
    p, r = tp / (tp + fp) if tp + fp else 0.0, tp / (tp + fn) if tp + fn else 0.0
    return {"n": len(cases), "precision": p, "recall": r, "f1": 2 * p * r / (p + r) if p + r else 0.0, "errors": errors}


def compare(cases: list[Case]) -> dict:
    return {"rules": score(cases, nlp.analyse), "with_minilm": score(cases, semantic.analyse)}
