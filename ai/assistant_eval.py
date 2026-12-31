"""How often does the assistant pick the right answer? ``None`` means it should say it does not know.

DEV was used to choose the similarity threshold. TEST was written at the same time and not used for any choice.
"""

from __future__ import annotations

from ai.assistant import answer

DEV: list[tuple[str, str | None]] = [
    ("explain what this website does", "what_is"), ("why is a credit card needed", "calibrate"),
    ("meaning of 20/20", "logmar"), ("I want to know if I see colours properly", "colour"),
    ("what is the square with lines for", "amsler"), ("what does CYL mean on my glasses", "astigmatism"),
    ("which lens power do I need", "number"), ("what does nearsighted mean", "myopia"),
    ("how long between eye check ups", "exam"), ("does sugar disease harm eyesight", "diabetes"),
    ("what data was the machine learning trained with", "datasets"), ("is the AI correct most of the time", "accuracy"),
    ("is the webcam picture saved anywhere", "privacy"), ("how to get the pdf file", "report"),
    ("who won the world cup", None), ("write me a poem about the sea", None), ("what is the capital of France", None),
    ("how do I cook rice", None), ("solve x squared equals nine", None), ("what is the price of gold today", None),
]

TEST: list[tuple[str, str | None]] = [
    ("what is this software for", "what_is"), ("where should I begin", "start"),
    ("why must I hold a card on the screen", "calibrate"), ("how does the letter E test work", "acuity"),
    ("is 6/9 good or bad", "logmar"), ("what is newspaper print size", "near"),
    ("test for colour blindness", "colour"), ("why are the letters getting lighter", "contrast"),
    ("can I buy spectacles using your estimate", "number"), ("what is farsightedness", "hyperopia"),
    ("I am 45 and hold my phone far away to read", "presbyopia"), ("chance of my daughter becoming short sighted", "child"),
    ("tips for people who use a laptop all day", "strain"), ("ideal gap between face and monitor", "distance"),
    ("webcam is not working", "camera"), ("does this detect glaucoma", "glaucoma"),
    ("what is clouding of the eye lens", "cataract"), ("what kind of AI models are inside", "ai_used"),
    ("are you a robot", "assistant"), ("who can see my information", "privacy"),
    ("tell me a joke", None), ("what will the weather be tomorrow", None), ("who is the president", None),
    ("recommend a good film", None), ("how do I fix my car engine", None), ("translate good night into Spanish", None),
]


def score(cases, threshold: float | None = None) -> dict:
    kw = {} if threshold is None else {"threshold": threshold}
    got = [(q, want, answer(q, **kw).topic) for q, want in cases]
    known = [(w, g) for _, w, g in got if w]
    other = [g for _, w, g in got if w is None]
    return {"questions": len(known), "right": sum(w == g for w, g in known) / len(known),
            "wrong_answer": sum(g not in (w, "unknown") for w, g in known) / len(known),
            "off_topic": len(other), "refused": sum(g == "unknown" for g in other) / len(other),
            "errors": [{"question": q, "expected": w or "unknown", "answered": g} for q, w, g in got if (w or "unknown") != g]}
