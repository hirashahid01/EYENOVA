"""Patient intake (clinical history) used to personalise the screening report.

Mirrors the history an optometry clinic takes before testing: demographics,
symptoms, ocular and general medical history, and current correction. These
answers do not change any test score; they are printed on the report and drive
risk-aware recommendations (e.g. diabetes -> annual retinal examination).
"""

from __future__ import annotations

import hashlib
from dataclasses import asdict, dataclass, field
from datetime import date

SYMPTOMS = (
    "Blurred distance vision",
    "Blurred near / reading vision",
    "Eye strain or headaches",
    "Dry, gritty or burning eyes",
    "Double vision",
    "Flashes or new floaters",
    "Distorted or wavy vision",
    "Difficulty seeing at night",
    "Glare or halos around lights",
    "Eye pain or redness",
)
URGENT_SYMPTOMS = {"Double vision", "Flashes or new floaters", "Distorted or wavy vision", "Eye pain or redness"}

OCULAR_HISTORY = (
    "Glaucoma",
    "Cataract",
    "Macular degeneration",
    "Diabetic eye disease",
    "Lazy eye (amblyopia) / squint",
    "Eye surgery or laser",
    "Eye injury",
    "Keratoconus",
)
MEDICAL_HISTORY = (
    "Diabetes",
    "High blood pressure",
    "High cholesterol",
    "Thyroid disease",
    "Migraine",
    "Autoimmune disease",
)
FAMILY_HISTORY = ("Glaucoma", "Macular degeneration", "Colour vision deficiency", "None known")
CORRECTION = ("None", "Distance glasses", "Reading glasses", "Bifocal / varifocal glasses", "Contact lenses")
LAST_EXAM = ("Within 1 year", "1–2 years ago", "More than 2 years ago", "Never / don't know")
SEX = ("Female", "Male", "Other", "Prefer not to say")


@dataclass
class Patient:
    full_name: str = ""
    date_of_birth: date | None = None
    sex: str = "Prefer not to say"
    occupation: str = ""
    screen_hours: int = 0
    symptoms: list[str] = field(default_factory=list)
    symptom_text: str = ""                                   # free text, read by the clinical NLP (ai.nlp)
    symptom_ai: dict = field(default_factory=dict)           # NLP output: triage, present, negated
    ocular_history: list[str] = field(default_factory=list)
    medical_history: list[str] = field(default_factory=list)
    family_history: list[str] = field(default_factory=list)
    correction: str = "None"
    last_exam: str = "Never / don't know"
    medications: str = ""
    notes: str = ""

    def age(self, today: date | None = None) -> int | None:
        if not self.date_of_birth:
            return None
        today = today or date.today()
        dob = self.date_of_birth
        return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))

    def patient_id(self) -> str:
        """Stable pseudonymous ID (no personal data is encoded readably)."""
        seed = f"{self.full_name.strip().lower()}|{self.date_of_birth}"
        return "EN-" + hashlib.sha256(seed.encode()).hexdigest()[:8].upper()

    def to_dict(self) -> dict:
        d = asdict(self)
        d["date_of_birth"] = self.date_of_birth.isoformat() if self.date_of_birth else None
        d["age"] = self.age()
        d["patient_id"] = self.patient_id()
        return d

    @classmethod
    def from_dict(cls, d: dict | None) -> "Patient":
        if not d:
            return cls()
        d = dict(d)
        d.pop("age", None)
        d.pop("patient_id", None)
        dob = d.get("date_of_birth")
        d["date_of_birth"] = date.fromisoformat(dob) if isinstance(dob, str) and dob else None
        known = {k: v for k, v in d.items() if k in cls.__dataclass_fields__}
        return cls(**known)


def risk_notes(p: dict | None) -> list[str]:
    """Clinically motivated reminders derived from the intake (not diagnoses)."""
    if not p:
        return []
    notes = []
    age = p.get("age")
    med, ocular, fam = set(p.get("medical_history", [])), set(p.get("ocular_history", [])), set(p.get("family_history", []))
    sym = set(p.get("symptoms", []))
    if "Diabetes" in med or "Diabetic eye disease" in ocular:
        notes.append("Diabetes: a dilated retinal (diabetic eye) examination is recommended at least every year.")
    if "Glaucoma" in fam or "Glaucoma" in ocular:
        notes.append("Glaucoma risk: regular eye-pressure and optic-nerve checks are recommended; screening tests cannot detect glaucoma.")
    if "Macular degeneration" in fam or "Macular degeneration" in ocular:
        notes.append("Macular risk: use the Amsler grid weekly and report any new distortion promptly.")
    if "High blood pressure" in med:
        notes.append("High blood pressure can affect the retina; mention it at your eye examination.")
    if age is not None and age >= 40 and "Blurred near / reading vision" in sym:
        notes.append("Age over 40 with near blur is typical of presbyopia; reading correction is commonly needed.")
    if age is not None and age >= 60:
        notes.append("Age 60+: eye examinations every 1–2 years are commonly advised (cataract, AMD, glaucoma).")
    if sym & URGENT_SYMPTOMS:
        notes.append("Reported symptom(s) " + ", ".join(sorted(sym & URGENT_SYMPTOMS)) +
                     " can need prompt or urgent assessment, especially if new or sudden.")
    ai = p.get("symptom_ai") or {}
    if ai.get("triage") == "emergency":
        notes.insert(0, "AI symptom reading: " + "; ".join(ai.get("reasons") or []) +
                     ". Seek eye care TODAY (urgent eye clinic or emergency department).")
    elif ai.get("triage") == "urgent":
        notes.insert(0, "AI symptom reading: " + "; ".join(ai.get("reasons") or []) +
                     ". Book an eye examination within 1–2 days.")
    if p.get("last_exam") in ("More than 2 years ago", "Never / don't know"):
        notes.append("No eye examination in the last 2 years: a routine examination is recommended.")
    return notes
