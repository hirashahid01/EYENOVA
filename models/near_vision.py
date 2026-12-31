"""Near visual acuity with an N-notation reading card (clinic reading test).

Method
* Reading passages are printed in a Times-style serif font at standard
  N-point sizes (N48 ... N5). N-notation is the point size of the type, so the
  body height is ``N x 0.3528 mm`` (1 pt = 0.3528 mm), drawn with the screen
  calibration at a 40 cm reading distance.
* Passages are shown largest first. For each one the user reports whether it
  reads easily, with difficulty, or not at all. Near acuity is the smallest
  passage read easily (clinical recording "N5 at 40 cm"); if a smaller one was
  read only with difficulty it is recorded as well.
* Approximate M-units (N8 ~ 1.0 M) and logMAR at 40 cm are shown for
  reference: logMAR = log10(M / 0.40).

The passages are original EyeNova text.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

N_SIZES = (48, 36, 24, 18, 14, 12, 10, 8, 6, 5)
POINT_MM = 0.3528
READING_DISTANCE_M = 0.40

PASSAGES = {
    48: "The sun rose slowly.",
    36: "A small boat crossed the lake.",
    24: "Fresh bread was sold at the corner shop.",
    18: "The children walked home along the quiet river path after school.",
    14: "Every morning the gardener watered the roses before the day grew too warm for the flowers.",
    12: "She wrote a short letter to her friend, folded it twice and walked down to the post office.",
    10: "The old clock in the hallway had kept perfect time for many years, until one winter evening it simply stopped.",
    8: "Read the instructions on the label carefully, take one tablet with water after meals, and keep the bottle in a cool dry place.",
    6: "Small print is common on medicine labels, bus timetables and contracts, which is why comfortable near vision matters in daily life.",
    5: "When the market closed, the traders packed their stalls, counted their coins and shared the last of the warm tea before going home.",
}


# --- 25 rotating passage sets (250 unique sentences) ---------------------------------------
_SUBJECTS = ("The old farmer", "A young girl", "My neighbour", "The baker", "Our teacher", "A tall man",
             "The little boy", "My aunt", "The pilot", "A busy nurse", "The postman", "My brother", "The artist",
             "A quiet student", "The shopkeeper", "Her grandmother", "The fisherman", "A friendly guide",
             "The driver", "My cousin", "The doctor", "A careful painter", "The gardener", "Our captain",
             "The musician")
_VERBS = ("smiled", "waited", "laughed", "rested", "listened", "arrived", "sang", "slept", "returned", "walked")
_ACTIONS = ("carried a basket of apples", "painted the wooden fence", "read a long letter", "bought fresh bread",
            "fixed the broken chair", "watered the green plants", "opened the heavy door", "wrote a short note",
            "cleaned the kitchen table", "packed a small bag")
_PLACES = ("near the river", "in the town square", "behind the school", "at the train station",
           "beside the old bridge", "in the quiet garden", "on the busy street", "at the corner shop",
           "under the tall trees", "inside the library")
_TIMES = ("early in the morning", "after lunch", "before the rain started", "late at night",
          "on a sunny afternoon", "during the holiday", "after the long meeting", "before breakfast",
          "on a cold evening", "at the end of the week")
_CLAUSES = ("and then went home to rest", "while the children played nearby", "because the weather was pleasant",
            "and everyone said thank you", "as the clock struck six", "while birds sang in the trees",
            "and shared tea with friends", "before the shops closed for the day", "as a gentle wind blew",
            "and wrote it down in a notebook")


def passages(variant: int) -> dict[int, str]:
    """Reading passages for question set ``variant`` (0-24); longer sentences for smaller print."""
    variant %= 25
    out = {}
    for i, n in enumerate(N_SIZES):
        idx = variant * len(N_SIZES) + i          # 0..249, unique per passage
        subj, r = _SUBJECTS[idx % 25], idx // 25  # (subject, r) pair is unique for every idx
        if n >= 48:
            text = f"{subj} {_VERBS[r]}."
        elif n >= 36:
            text = f"{subj} {_VERBS[r]} {_TIMES[(r + i) % 10]}."
        elif n >= 24:
            text = f"{subj} {_ACTIONS[r]}."
        elif n >= 18:
            text = f"{subj} {_ACTIONS[r]} {_PLACES[(r + i) % 10]}."
        elif n >= 12:
            text = f"{subj} {_ACTIONS[r]} {_PLACES[(r + i) % 10]} {_TIMES[(r + 2 * i) % 10]}."
        else:
            text = (f"{subj} {_ACTIONS[r]} {_PLACES[(r + i) % 10]} {_TIMES[(r + 2 * i) % 10]}, "
                    f"{_CLAUSES[(r + 3 * i) % 10]}.")
        out[n] = text
    return out


def font_px(n: int, px_per_mm: float) -> float:
    """CSS font-size for an N-size passage (the font size is the body/point size)."""
    return n * POINT_MM * px_per_mm


def m_units(n: int) -> float:
    return round(n / 8.0, 2)


def logmar_at_40cm(n: int) -> float:
    return round(math.log10(m_units(n) / READING_DISTANCE_M), 2)


def classify(n: int | None) -> tuple[str, str]:
    if n is None:
        return "Not measurable", "Even the largest print could not be read comfortably."
    if n <= 6:
        return "Within typical range", "Comfortable reading of small print (N5–N6) at 40 cm."
    if n == 8:
        return "Adequate", "Newspaper-size print (about N8) is readable; the smallest print may be difficult."
    if n <= 12:
        return "Reduced", "Ordinary print is difficult; reading correction or an update may help."
    return "Markedly reduced", "Only large print is readable at 40 cm."


@dataclass
class NearTest:
    eye: str
    correction: str
    variant: int = 0
    index: int = 0
    responses: dict[int, str] = field(default_factory=dict)
    finished: bool = False

    @property
    def current_passage(self) -> str:
        return passages(self.variant)[self.current_n]

    @property
    def current_n(self) -> int:
        return N_SIZES[self.index]

    @property
    def progress(self) -> float:
        return 1.0 if self.finished else self.index / len(N_SIZES)

    def answer(self, response: str) -> None:
        """``response`` is 'easy', 'difficult' or 'cannot'."""
        if self.finished:
            return
        self.responses[self.current_n] = response
        if response == "cannot" or self.index == len(N_SIZES) - 1:
            self.finished = True
            return
        self.index += 1

    def result(self) -> dict:
        easy = [n for n, r in self.responses.items() if r == "easy"]
        hard = [n for n, r in self.responses.items() if r == "difficult"]
        best = min(easy) if easy else None
        best_hard = min(hard) if hard else None
        category, meaning = classify(best)
        return {
            "eye": self.eye,
            "correction": self.correction,
            "question_set": self.variant + 1,
            "n_size": best,
            "n_with_difficulty": best_hard if best_hard and (best is None or best_hard < best) else None,
            "m_units": m_units(best) if best else None,
            "logmar_40cm": logmar_at_40cm(best) if best else None,
            "distance_cm": int(READING_DISTANCE_M * 100),
            "category": category,
            "meaning": meaning,
        }
