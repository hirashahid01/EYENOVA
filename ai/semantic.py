"""Symptom matching by meaning, with the pre-trained MiniLM sentence model (runs on this computer).

The rule-based reader (ai.nlp) stays in charge: it is transparent and handles "no pain". MiniLM only looks at
parts of the text where the rules found nothing, compares their meaning with example sentences for each symptom,
and adds the closest symptom if it is similar enough. Parts with a negation are skipped, because sentence models
do not reliably tell "I have pain" from "I have no pain".

Model: sentence-transformers/all-MiniLM-L6-v2 (Apache-2.0), quantised ONNX file by Xenova.
"""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

import numpy as np

from ai import nlp

MODEL_DIR = Path(__file__).resolve().parent.parent / "pretrained" / "minilm"
THRESHOLD = 0.45  # chosen on DEV sentences in ai/semantic_eval.py
MIN_WORDS = 3

EXAMPLES: dict[str, tuple[str, ...]] = {
    "vision_loss": ("I suddenly cannot see with one eye", "my sight has completely gone", "everything went dark in my eye"),
    "curtain": ("something dark is covering part of what I see", "the side of my view is blocked by a dark patch",
                "it is like a blind being pulled down over my eye"),
    "flashes": ("I see bright flickers that are not there", "little bursts of light at the edge of my sight",
                "it looks like a camera going off in my eye"),
    "floaters": ("small dark dots drift across my view", "I see little threads or insects moving when I look at the sky",
                 "tiny bits swim around in my sight"),
    "distortion": ("straight edges look bent", "door frames look curved to me", "faces look twisted or warped"),
    "double": ("I see two of everything", "objects have a second copy next to them"),
    "pain": ("my eye is very sore", "there is a sharp ache behind my eye", "my eyeball is throbbing"),
    "red": ("the white of my eye has turned red", "my eyes look very pink"),
    "light_sensitivity": ("I have to squint in sunshine because it bothers my eyes", "bright rooms are uncomfortable for my eyes"),
    "injury": ("something hit my eye", "a cleaning liquid got into my eye", "a piece of metal flew into my eye"),
    "blur_distance": ("I cannot make out faces across the street", "things far away are not sharp",
                      "I struggle to see the screen at the front of the class"),
    "blur_near": ("I have to hold books further away to read them", "I cannot focus on things close to me",
                  "tiny letters on labels are difficult to see"),
    "strain": ("my eyes feel worn out after computer work", "my head aches after I use a screen for a long time"),
    "dry": ("it feels like there is sand in my eyes", "my eyes sting and keep running with tears", "my eyes feel scratchy"),
    "night": ("I struggle to see once it gets dark", "I avoid driving after sunset because I see badly"),
    "glare": ("oncoming headlights spread out into big circles", "lamps have rings around them"),
    # Sentences that are not symptoms; matching one of these adds nothing.
    "_none": ("I am here for a routine check", "my eyes are fine", "I wear glasses", "I want new glasses",
              "I have diabetes", "my mother has glaucoma", "thank you for your help", "I work in an office",
              "I would like to book an appointment", "it started last week", "I use my phone every day"),
}


@lru_cache(maxsize=1)
def _model():
    import onnxruntime as ort
    from tokenizers import Tokenizer

    tok = Tokenizer.from_file(str(MODEL_DIR / "tokenizer.json")).compile()  # the file sets padding and length (128)
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 2
    return tok, ort.InferenceSession(str(MODEL_DIR / "model_quantized.onnx"), opts, providers=["CPUExecutionProvider"])


def available() -> bool:
    try:
        return (MODEL_DIR / "model_quantized.onnx").exists() and _model() is not None
    except Exception:  # noqa: BLE001 - the rule-based reader must keep working without the extra model
        return False


def embed(texts: list[str]) -> np.ndarray:
    """Unit-length sentence vectors (mean of the word vectors)."""
    tok, session = _model()
    enc = tok.encode_batch(texts)
    ids = np.array([e.ids for e in enc], dtype=np.int64)
    mask = np.array([e.attention_mask for e in enc], dtype=np.int64)
    feed = {"input_ids": ids, "attention_mask": mask, "token_type_ids": np.zeros_like(ids)}
    names = {i.name for i in session.get_inputs()}
    hidden = session.run(None, {k: v for k, v in feed.items() if k in names})[0]
    m = mask[..., None].astype(np.float32)
    v = (hidden * m).sum(1) / np.maximum(m.sum(1), 1)
    return v / np.linalg.norm(v, axis=1, keepdims=True)


@lru_cache(maxsize=1)
def _bank() -> tuple[list[str], np.ndarray]:
    labels = [c for c, ex in EXAMPLES.items() for _ in ex]
    return labels, embed([s for ex in EXAMPLES.values() for s in ex])


def nearest(text: str) -> tuple[str, float]:
    labels, bank = _bank()
    sims = bank @ embed([text])[0]
    i = int(np.argmax(sims))
    return labels[i], float(sims[i])


def _is_negated(clause: str) -> bool:
    # "can not see the road signs" describes a problem; it does not deny one.
    rest = re.sub(r"\b(?:can|could) not\b|\bnot (?:sharp|clear|clearly|in focus)\b|\bno longer\b", " ", clause)
    return nlp._has(nlp.NEG_PRE, rest) or nlp._has(nlp.NEG_POST, rest)


def analyse(text: str, threshold: float = THRESHOLD) -> nlp.Analysis:
    """Rules first, then MiniLM for the parts the rules did not understand."""
    result = nlp.analyse(text)
    if not text or not text.strip() or not available():
        return result
    found = {f.concept for f in result.findings}
    for clause in nlp.clauses(nlp.normalise(text)):
        toks = nlp.tokens(clause)
        if len(toks) < MIN_WORDS or nlp.analyse(clause).findings or _is_negated(clause):
            continue
        concept, score = nearest(clause)
        if concept == "_none" or score < threshold or concept in found:
            continue
        found.add(concept)
        result.findings.append(nlp.Finding(concept, nlp.CONCEPTS[concept][0], clause, False, nlp._laterality(clause)))
        result.by_meaning.append(nlp.CONCEPTS[concept][0])
    if result.by_meaning:
        nlp._triage(result)
    return result
