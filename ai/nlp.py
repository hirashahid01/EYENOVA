"""Clinical natural-language processing of free-text eye symptoms.

Pipeline (all pure Python, no internet, no external model):

1. Normalise   lower-case, expand contractions ("can't" -> "can not"), keep only words.
2. Segment     split into clauses at . ; ! ? and contrast words ("but", "however").
3. Spell-fix   map close misspellings to the clinical vocabulary (difflib ratio >= 0.84).
4. Match       longest-phrase-first dictionary matching of ~120 lay and clinical phrases to 16 concepts.
5. Negation    NegEx algorithm: negation triggers ("no", "not", "without", "denies" ...) negate concepts
               within a 6-token window in the same clause (Chapman et al., J Biomed Inform 2001).
6. Context     onset (sudden / gradual), duration ("for 3 days"), laterality (left / right / both), severity.
7. Triage      rule set from published eye-care triage guidance -> emergency / urgent / routine / none.

The output feeds the patient intake (suggested symptom tick-boxes) and the report. It is a decision aid,
not a diagnosis.
"""

from __future__ import annotations

import difflib
import re
from dataclasses import asdict, dataclass, field

# --- concept lexicon --------------------------------------------------------------------------------
# concept: (label, urgency weight, intake symptom it maps to or None, phrases)
CONCEPTS: dict[str, tuple[str, str, str | None, tuple[str, ...]]] = {
    "vision_loss": ("Loss of vision", "emergency", None, (
        "lost my vision", "loss of vision", "vision loss", "lost vision", "can not see anything", "can not see at all",
        "can not see out of", "went blind",
        "gone blind", "blind", "black out", "blacked out", "vision went dark", "sight loss", "lost sight")),
    "curtain": ("Curtain or shadow over vision", "emergency", None, (
        "curtain", "shadow over", "veil", "dark shadow", "grey shadow", "shade over")),
    "flashes": ("Flashes of light", "urgent", "Flashes or new floaters", (
        "flashes", "flash", "flashing lights", "sparks", "lightning", "flickering lights", "photopsia")),
    "floaters": ("Floaters", "urgent", "Flashes or new floaters", (
        "floaters", "floater", "spots floating", "cobwebs", "black spots", "specks", "dots floating")),
    "distortion": ("Distorted or wavy vision", "urgent", "Distorted or wavy vision", (
        "wavy", "distorted", "distortion", "bent lines", "crooked lines", "lines look bent", "metamorphopsia")),
    "double": ("Double vision", "urgent", "Double vision", (
        "double vision", "seeing double", "see double", "two images", "diplopia", "ghost image")),
    "pain": ("Eye pain", "urgent", "Eye pain or redness", (
        "eye pain", "painful eye", "painful", "eye hurts", "eyes hurt", "pain in my eye", "pain", "aching eye", "sore eye",
        "sore eyes", "stabbing")),
    "red": ("Red eye", "routine", "Eye pain or redness", (
        "red eye", "red eyes", "redness", "bloodshot", "pink eye", "eye is red", "eyes are red")),
    "light_sensitivity": ("Light sensitivity", "routine", None, (
        "light sensitivity", "sensitive to light", "photophobia", "light hurts", "bright light hurts")),
    "injury": ("Eye injury or chemical", "emergency", None, (
        "chemical", "bleach", "acid", "splash", "hit in the eye", "injury", "injured", "trauma", "scratched")),
    "blur_distance": ("Blurred distance vision", "routine", "Blurred distance vision", (
        "blurry far", "blurred distance", "can not see far", "can not see the board", "can not see clearly",
        "can not read signs", "hazy", "cloudy", "fuzzy", "misty", "far away blurry", "distance blurry", "board blurry",
        "road signs blurry", "tv blurry", "blur far", "blurry vision", "blurred vision", "blurry", "blurred", "blur",
        "fuzzy vision", "hazy vision", "cloudy vision")),
    "blur_near": ("Blurred near / reading vision", "routine", "Blurred near / reading vision", (
        "reading blurry", "blurry when reading", "difficulty reading", "hard to read", "trouble reading",
        "small print", "phone blurry", "near vision", "close up blurry", "arms are too short")),
    "strain": ("Eye strain or headaches", "routine", "Eye strain or headaches", (
        "eye strain", "strain", "tired eyes", "eyes tired", "headache", "headaches", "eye fatigue", "heavy eyes")),
    "dry": ("Dry, gritty or burning eyes", "routine", "Dry, gritty or burning eyes", (
        "dry eyes", "dry eye", "dry", "gritty", "sandy", "burning", "itchy", "itching", "watery", "watering",
        "tearing", "stinging")),
    "night": ("Difficulty seeing at night", "routine", "Difficulty seeing at night", (
        "night vision", "at night", "night driving", "in the dark", "dim light", "night blindness")),
    "glare": ("Glare or halos around lights", "routine", "Glare or halos around lights", (
        "halos", "halo", "glare", "starbursts", "rings around lights", "dazzled")),
}

NEG_PRE = ("no", "not", "without", "denies", "deny", "denied", "never", "none", "neither", "nor", "free of",
           "absence of", "negative for", "do not have", "does not have", "did not have", "no sign of", "no longer")
NEG_POST = ("not present", "absent", "ruled out", "gone now", "resolved")
TERMINATORS = ("but", "however", "although", "though", "except", "yet", "apart from", "aside from")
SUDDEN = ("sudden", "suddenly", "all of a sudden", "overnight", "abrupt", "abruptly", "this morning", "just now",
          "out of nowhere", "came on fast", "within minutes", "today", "an hour ago", "few hours", "yesterday",
          "last night", "since yesterday")
GRADUAL = ("gradual", "gradually", "slowly", "over years", "over months", "getting worse", "for years",
           "for months", "worse over time", "over time", "progressively")
SEVERE = ("severe", "very bad", "really bad", "terrible", "worst", "unbearable", "extreme", "intense", "excruciating")
MILD = ("mild", "slight", "slightly", "a bit", "a little", "minor", "occasional", "sometimes")
NUMBER_WORDS = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
                "eight": 8, "nine": 9, "ten": 10, "few": 3, "couple": 2, "several": 4}
UNIT_DAYS = {"hour": 1 / 24, "day": 1, "week": 7, "month": 30, "year": 365}
CONTRACTIONS = {"can't": "can not", "cannot": "can not", "won't": "will not", "don't": "do not",
                "doesn't": "does not", "didn't": "did not", "isn't": "is not", "aren't": "are not",
                "haven't": "have not", "hasn't": "has not", "wasn't": "was not", "i'm": "i am", "it's": "it is",
                "i've": "i have", "couldn't": "could not"}

# Phrase index: token tuple -> concept, longest first
_PHRASES = sorted(((tuple(p.split()), c) for c, (_, _, _, ps) in CONCEPTS.items() for p in ps),
                  key=lambda x: -len(x[0]))
# Everyday words that must never be "spell-corrected" into a clinical word (e.g. right -> bright).
COMMON = set("""right left both eyes morning night light sight bright eight might tight weeks month months years
years hours since there their about after again always around because before being better could every first
having little never often other really since still these thing think those three today under until where which
while would years reading phone print close drive driving computer screen worse better since started""".split())
_VOCAB = sorted({w for toks, _ in _PHRASES for w in toks} | {w for p in NEG_PRE + SUDDEN + GRADUAL for w in p.split()})
_KNOWN = set(_VOCAB) | COMMON
GENERIC_BLUR = {"blurry vision", "blurred vision", "blurry", "blurred", "blur", "fuzzy vision", "hazy vision", "hazy",
                "cloudy", "fuzzy", "misty"}
NEAR_CONTEXT = {"reading", "read", "print", "phone", "book", "books", "near", "close", "menu", "text", "sewing"}


@dataclass
class Finding:
    concept: str
    label: str
    text: str
    negated: bool
    laterality: str | None = None


@dataclass
class Analysis:
    text: str
    findings: list[Finding] = field(default_factory=list)
    onset: str | None = None          # "sudden" / "gradual"
    duration_days: float | None = None
    severity: str | None = None       # "severe" / "mild"
    laterality: str | None = None
    triage: str = "none"              # emergency / urgent / routine / none
    reasons: list[str] = field(default_factory=list)
    corrected_words: dict[str, str] = field(default_factory=dict)
    by_meaning: list[str] = field(default_factory=list)   # labels added by the sentence model (ai.semantic)

    @property
    def present(self) -> list[Finding]:
        return [f for f in self.findings if not f.negated]

    @property
    def negated(self) -> list[Finding]:
        return [f for f in self.findings if f.negated]

    def intake_symptoms(self) -> list[str]:
        """Intake tick-box labels suggested by the free text."""
        out = []
        for f in self.present:
            s = CONCEPTS[f.concept][2]
            if s and s not in out:
                out.append(s)
        return out

    def to_dict(self) -> dict:
        d = asdict(self)
        d["present"] = [f.label for f in self.present]
        d["negated_labels"] = [f.label for f in self.negated]
        return d


# --- pipeline steps --------------------------------------------------------------------------------
def normalise(text: str) -> str:
    t = text.lower().replace("’", "'")
    for k, v in CONTRACTIONS.items():
        t = re.sub(rf"\b{re.escape(k)}\b", v, t)
    t = re.sub(r"n't\b", " not", t)
    return t


def clauses(text: str) -> list[str]:
    parts = re.split(r"[.;!?\n]+", text)
    out = []
    for p in parts:
        out.extend(re.split(r"\b(?:" + "|".join(TERMINATORS) + r")\b|,\s*(?=and\b)", p))
    return [c.strip() for c in out if c and c.strip()]


def tokens(text: str) -> list[str]:
    return re.findall(r"[a-z]+|\d+", text)


def spell_fix(toks: list[str], fixes: dict[str, str]) -> list[str]:
    out = []
    for w in toks:
        if len(w) >= 5 and w not in _KNOWN and not w.isdigit():
            m = difflib.get_close_matches(w, _VOCAB, n=1, cutoff=0.84)
            if m:
                fixes[w] = m[0]
                w = m[0]
        out.append(w)
    return out


def _has(phrases, joined: str) -> bool:
    return any(re.search(rf"\b{re.escape(p)}\b", joined) for p in phrases)


def _laterality(joined: str) -> str | None:
    both = re.search(r"\b(both|each|two) eyes?\b|\bboth\b", joined)
    right = re.search(r"\bright\b", joined)
    left = re.search(r"\bleft\b", joined)
    if both or (right and left):
        return "both"
    if right:
        return "right"
    if left:
        return "left"
    return None


def _duration(joined: str) -> float | None:
    m = re.search(r"\b(\d+|" + "|".join(NUMBER_WORDS) + r")\s+(hour|day|week|month|year)s?\b", joined)
    if not m:
        return None
    n = int(m.group(1)) if m.group(1).isdigit() else NUMBER_WORDS[m.group(1)]
    return round(n * UNIT_DAYS[m.group(2)], 2)


def _negated(toks: list[str], start: int, end: int) -> bool:
    """NegEx: a pre-trigger up to 6 tokens before, or a post-trigger up to 3 tokens after, in the clause."""
    before = " ".join(toks[max(0, start - 6):start])
    after = " ".join(toks[end:end + 3])
    return _has(NEG_PRE, before) or _has(NEG_POST, after)


def analyse(text: str) -> Analysis:
    """Analyse free-text symptoms and return findings, context and a triage level."""
    result = Analysis(text=text)
    if not text or not text.strip():
        return result
    norm = normalise(text)
    seen: dict[str, Finding] = {}
    for clause in clauses(norm):
        toks = spell_fix(tokens(clause), result.corrected_words)
        joined = " ".join(toks)
        lat = _laterality(joined)
        used = [False] * len(toks)
        i = 0
        while i < len(toks):
            hit = None
            for phrase, concept in _PHRASES:
                n = len(phrase)
                if tuple(toks[i:i + n]) == phrase and not any(used[i:i + n]):
                    hit = (phrase, concept, n)
                    break
            if hit:
                phrase, concept, n = hit
                for k in range(i, i + n):
                    used[k] = True
                neg = _negated(toks, i, i + n)
                # Context disambiguation: a generic "blurry" in a reading context is near blur.
                if concept == "blur_distance" and " ".join(phrase) in GENERIC_BLUR and NEAR_CONTEXT & set(toks):
                    concept = "blur_near"
                f = Finding(concept, CONCEPTS[concept][0], " ".join(phrase), neg, lat)
                prev = seen.get(concept)
                # An affirmed mention wins over a negated one elsewhere in the text.
                if prev is None or (prev.negated and not neg):
                    seen[concept] = f
                i += n
            else:
                i += 1
    result.findings = list(seen.values())
    result.onset = "sudden" if _has(SUDDEN, norm) else "gradual" if _has(GRADUAL, norm) else None
    result.duration_days = _duration(norm)
    result.severity = "severe" if _has(SEVERE, norm) else "mild" if _has(MILD, norm) else None
    result.laterality = _laterality(norm)
    _triage(result)
    return result


def _triage(a: Analysis) -> None:
    present = {f.concept for f in a.present}
    sudden = a.onset == "sudden" or (a.duration_days is not None and a.duration_days <= 2)
    reasons = []
    level = "none"

    def bump(new: str, why: str) -> None:
        nonlocal level
        order = ["none", "routine", "urgent", "emergency"]
        if order.index(new) > order.index(level):
            level = new
        reasons.append(why)

    if "vision_loss" in present:
        bump("emergency", "Loss of vision reported")
    if "curtain" in present:
        bump("emergency", "Curtain or shadow over vision (possible retinal detachment)")
    if "injury" in present:
        bump("emergency", "Eye injury or chemical exposure")
    if {"flashes", "floaters"} <= present and sudden:
        bump("emergency", "New flashes and floaters together")
    elif present & {"flashes", "floaters"}:
        bump("urgent", "Flashes or floaters")
    if "distortion" in present:
        bump("emergency" if sudden else "urgent", "Distorted vision" + (" of sudden onset" if sudden else ""))
    if "double" in present:
        bump("emergency" if sudden else "urgent", "Double vision" + (" of sudden onset" if sudden else ""))
    if "pain" in present and ("red" in present or "light_sensitivity" in present or a.severity == "severe"):
        bump("urgent", "Painful eye with redness, light sensitivity or severe pain")
    elif "pain" in present:
        bump("urgent", "Eye pain")
    if "blur_distance" in present and sudden:
        bump("urgent", "Sudden blurred vision")
    routine = present & {"blur_distance", "blur_near", "strain", "dry", "night", "glare", "red", "light_sensitivity"}
    if routine and level in ("none", "routine"):
        bump("routine", "Common symptom(s): " + ", ".join(CONCEPTS[c][0].lower() for c in sorted(routine)))
    a.triage, a.reasons = level, reasons


TRIAGE_TEXT = {
    "emergency": "Seek eye care today (emergency department or urgent eye clinic).",
    "urgent": "Book an eye examination within 1–2 days.",
    "routine": "Book a routine eye examination.",
    "none": "No symptoms detected in the text.",
}
