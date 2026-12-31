"""EyeNova AI assistant: a chat that finds the right checked answer by meaning (retrieval with MiniLM).

1. Safety first. The symptom reader (ai.semantic) checks every message. Urgent symptoms get care advice before anything else.
2. Personal questions ("what do my results mean?") are answered from this session's own results.
3. Otherwise the question is compared, as a sentence vector, with example questions for every answer in KNOWLEDGE.
   The closest answer is returned if it is similar enough. If not, the assistant says it does not know.

It never writes its own medical text, so it cannot invent an answer. Everything runs on this computer.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from functools import lru_cache

import numpy as np

from ai import nlp, semantic

THRESHOLD = 0.35  # chosen on DEV in ai/assistant_eval.py
UNKNOWN = ("I don't have a checked answer for that. I can explain the eye tests, your results, how EyeNova's AI works, "
           "and when to see an eye doctor.")


@dataclass
class Reply:
    text: str
    topic: str
    score: float = 0.0
    page: str | None = None
    page_label: str | None = None
    urgent: str | None = None              # "emergency" / "urgent" when care advice comes first
    symptoms: list[str] = field(default_factory=list)


# topic: (example questions, answer, page to open, its label)
KNOWLEDGE: dict[str, tuple[tuple[str, ...], str, str | None, str | None]] = {
    "what_is": (("What is EyeNova?", "What can this app do?", "Tell me about this project"),
                "EyeNova AI is an eye-screening web app. It runs clinic-style tests on your screen, uses AI to analyse the answers, "
                "and makes a PDF report. It is a screening tool, not a diagnosis.", "project", "See how EyeNova works"),
    "start": (("How do I start?", "Which test should I do first?", "What is the order of the tests?"),
              "Fill in Patient intake, calibrate your screen with a bank card, then start with Visual acuity. "
              "All the main tests together take about 15 minutes.", "instructions", "Open test instructions"),
    "calibrate": (("Why do I need a bank card?", "How do I calibrate my screen?", "The letters look the wrong size"),
                  "Every screen has a different size. Matching a bank card tells EyeNova how many pixels make one millimetre, "
                  "so the letters are drawn at their true size.", "calibration", "Calibrate the screen"),
    "acuity": (("How does the visual acuity test work?", "What does the E test measure?", "How do I check my distance vision?"),
               "You say which way the letter E points while it gets smaller. The smallest size you can read is your visual acuity. "
               "Each eye is tested alone.", "visual_acuity", "Start visual acuity"),
    "logmar": (("What does logMAR mean?", "What does 6/6 mean?", "What is 20/20 vision?", "What does 20/20 mean?"),
               "They are scores for sharpness. 6/6, 20/20 and 0.00 logMAR all mean normal sharpness. In logMAR, a lower number is better. "
               "6/12 means you must be at 6 metres to read what others read at 12.", None, None),
    "near": (("How do I test my reading vision?", "What is N5 or N8?", "I have trouble with small print"),
             "The near vision test shows smaller and smaller print at 40 cm. N5 is very small print and N8 is about newspaper size. "
             "Needing larger print after about 40 is common and reading glasses usually help.", "near_vision", "Start near vision"),
    "colour": (("Am I colour blind?", "How does the colour vision test work?", "What are the dot plates?"),
               "You look for numbers hidden in coloured dots. Missing certain plates can suggest difficulty with red-green or blue-yellow. "
               "Screens change colours, so only a clinic can confirm it.", "colour_vision", "Start colour vision"),
    "amsler": (("What is the Amsler grid?", "Why should I look at a grid?", "How do I check my central vision?"),
               "It is a square grid with a dot in the middle. Wavy, blurred or missing lines can be a sign of a problem in the macula, "
               "the centre of the retina. New distortion needs an eye doctor within days.", "amsler", "Open Amsler grid"),
    "astigmatism": (("What is astigmatism?", "Why do some lines look darker?", "What is a cylinder number?", "What does CYL mean?"),
                    "Astigmatism means the eye focuses lines in one direction better than in another, so some lines look darker. "
                    "It is the cylinder (CYL) part of a glasses prescription. EyeNova can suggest it but cannot measure its power.",
                    "astigmatism", "Start astigmatism test"),
    "contrast": (("What is contrast sensitivity?", "Why do the letters fade?", "What does the contrast test show?"),
                 "It measures how faint a letter you can still see. Letters get lighter after every three answers. "
                 "A low score can have several causes, such as cataract, and is worth an eye exam.", "contrast", "Start contrast test"),
    "number": (("What is my glasses number?", "Can you tell me my prescription?", "How is the lens power estimated?"),
               "The Glasses number check gives a rough range for short sight only. It combines how blurred far letters look with how far "
               "away print stays sharp. It cannot measure plus numbers, cylinder or axis, so never order glasses from it.",
               "glasses_number", "Open glasses number check"),
    "myopia": (("What is short sight?", "What is myopia?", "Why are distant things blurry?"),
               "Short sight (myopia) means near things are clear and far things are blurred. The number on the glasses is minus. "
               "It is very common and glasses or contact lenses correct it.", "glasses_number", "Open glasses number check"),
    "hyperopia": (("What is long sight?", "What is hyperopia?", "What does a plus number mean?"),
                  "Long sight (hyperopia) means the eye has to work harder, especially for near things. The number is plus. "
                  "Young eyes can hide it, so EyeNova cannot measure it. An optometrist can.", None, None),
    "presbyopia": (("Why can't I read up close after 40?", "What is presbyopia?", "Do I need reading glasses at my age?"),
                   "From about 40 the lens inside the eye gets stiffer, so near focus becomes harder. This is presbyopia. "
                   "It is normal and reading glasses help.", "near_vision", "Start near vision"),
    "child": (("Will my child need glasses?", "Can I check my son's risk of short sight?", "Is there a test for children?"),
              "Parents can try the experimental Child myopia risk page for ages 5 to 9. It is a weak model, so use it as a teaching example. "
              "Children should have regular eye exams.", "child_myopia", "Open child myopia risk"),
    "protect_child": (("How can I stop my child's eyes getting worse?", "Does playing outside help the eyes?"),
                      "Studies link more time outdoors with less short sight in children. Regular breaks from close work are sensible too. "
                      "Ask an optometrist about treatments if the number is rising.", None, None),
    "strain": (("My eyes get tired at the computer", "How do I rest my eyes?", "What is the 20-20-20 rule?"),
               "Every 20 minutes, look at something about 6 metres (20 feet) away for 20 seconds. Blink fully, keep the screen about an "
               "arm's length away, and reduce glare. The blink tracker can remind you.", "blink", "Open blink tracker"),
    "dry": (("Why are my eyes dry?", "How often should I blink?", "What helps with gritty eyes?"),
            "People blink less at screens, which dries the eyes. Take breaks, blink fully and avoid air blowing at your face. "
            "If it continues, ask a pharmacist or optometrist.", "blink", "Open blink tracker"),
    "distance": (("How far should I sit from the screen?", "What is a good screen distance?"),
                 "About 50 to 75 cm, or an arm's length, is commonly advised. The screen distance page can measure it with your camera.",
                 "distance", "Open screen distance"),
    "camera": (("How does the camera check work?", "What does the webcam measure?", "The camera does not start"),
               "The camera finds your face and checks your distance, the light and whether another person is in view. If it does not start, "
               "allow the camera in your browser and close other apps that use it.", "system_check", "Open system check"),
    "exam": (("How often should I have an eye exam?", "When should I see an eye doctor?", "Do I need a real eye test?"),
             "Every two years suits many adults. Go every year, or as your doctor advises, if you have diabetes, a family history of "
             "glaucoma, or are over 60. Go sooner if your sight changes.", "disclaimer", "When to seek care"),
    "emergency": (("What eye symptoms are an emergency?", "Which signs are dangerous for the eyes?"),
                  "Get care today for: sudden loss of vision, a dark curtain, new flashes or floaters, sudden wavy lines, "
                  "a painful red eye, sudden double vision, or a chemical in the eye.", "disclaimer", "When to seek care"),
    "diabetes": (("Does diabetes affect the eyes?", "I have diabetes, what should I do about my eyes?"),
                 "Yes. High blood sugar can damage the retina before you notice anything. People with diabetes need a retinal check, "
                 "usually every year. EyeNova cannot see the retina.", None, None),
    "glaucoma": (("What is glaucoma?", "Can this app find glaucoma?", "What is eye pressure?"),
                 "Glaucoma damages the optic nerve, often with raised eye pressure and no early symptoms. EyeNova cannot detect it. "
                 "An eye exam with a pressure check can.", None, None),
    "cataract": (("What is a cataract?", "Why is my grandmother's vision cloudy?"),
                 "A cataract is clouding of the lens inside the eye, mostly with age. Sight becomes hazy and lights glare. "
                 "An eye doctor can diagnose it, and surgery treats it.", None, None),
    "ai_used": (("Which AI is used in this project?", "How does the artificial intelligence work?", "Is this machine learning?"),
                "EyeNova uses machine learning trained on real survey data, a Bayesian model that picks the next letter size, a language model "
                "for symptoms and this chat, and neural networks that find faces. The eye tests are scored by clinical rules.",
                "project", "See the AI models"),
    "datasets": (("What dataset did you use?", "Where does the training data come from?", "How many people is the model trained on?"),
                 "The adult models use NHANES, a US health survey: 3,913 people for training and 3,595 different people for testing. "
                 "The child model uses 618 children from the Orinda myopia study.", "project", "See the data"),
    "accuracy": (("How accurate is the AI?", "Can I trust the prediction?", "What is the ROC AUC?"),
                 "On people it had never seen, the short-sight model scored ROC AUC {myopia_auc:.2f} and found {myopia_recall:.0f}% of "
                 "short-sighted eyes. The power estimate is weak, so it is shown as a range. None of it is clinically validated.",
                 "project", "See all results"),
    "assistant": (("Are you ChatGPT?", "How do you answer questions?", "Are you a real person?", "Who are you?"),
                  "I am a small AI that runs on this computer. I turn your question into numbers with the MiniLM language model and find the "
                  "closest checked answer. I don't write new text, so I can't make things up.", "project", "See how it works"),
    "privacy": (("Is my data safe?", "Where are my results stored?", "Do you record my video?"),
                "Camera video stays in your browser and is never saved. Results are encrypted in a local database. "
                "This chat is not saved.", "privacy", "Read the privacy policy"),
    "report": (("How do I download my report?", "Can I print my results?", "Where is the PDF?"),
               "Finish at least one test, open Results dashboard and press Download PDF medical report.", "results", "Open results"),
    "keyboard": (("How do I answer from three metres away?", "Can I use the arrow keys?"),
                 "Use the arrow keys on a wireless keyboard, or ask a helper to press for you. Space means not sure.", None, None),
    "hello": (("Hello", "Hi there", "Good morning"), "Hello! Ask me about the eye tests, your results or how the AI works.", None, None),
    "thanks": (("Thank you", "Thanks a lot", "That was helpful"), "You're welcome. Is there anything else you want to know?", None, None),
}
_PERSONAL = re.compile(r"\bmy (?:own |last |latest )?(?:test |eye )?(?:results?|report|scores?|summary)\b|\bhow did i do\b|\bare my eyes (?:ok|okay|fine|good)\b", re.I)
_HOWTO = re.compile(r"\b(?:download|print|save|stored?|safe|private|delete|pdf)\b", re.I)
_FIRST_PERSON = re.compile(r"\b(?:i|i'm|i've|my|me)\b", re.I)


@lru_cache(maxsize=1)
def _bank() -> tuple[list[str], np.ndarray]:
    topics = [t for t, k in KNOWLEDGE.items() for _ in k[0]]
    return topics, semantic.embed([q for k in KNOWLEDGE.values() for q in k[0]])


def _words(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]{3,}", text.lower())) - {"what", "the", "how", "does", "for", "and", "this", "can", "you", "are"}


def match(question: str) -> tuple[str, float]:
    """Best topic and its similarity (0-1). Falls back to shared words when MiniLM is not installed."""
    if semantic.available():
        topics, bank = _bank()
        sims = bank @ semantic.embed([question])[0]
        i = int(np.argmax(sims))
        return topics[i], float(sims[i])
    want = _words(question)
    scored = [(len(want & _words(q)) / max(len(want | _words(q)), 1), t) for t, k in KNOWLEDGE.items() for q in k[0]]
    score, topic = max(scored)
    return topic, score


def _facts() -> dict:
    from ai.dataset_models import metrics

    m = (metrics().get("refraction") or {}).get("myopia", {}).get("test", {})
    return {"myopia_auc": m.get("roc_auc", float("nan")), "myopia_recall": 100 * m.get("recall", float("nan"))}


def _my_results(results: dict, patient: dict | None) -> Reply:
    from ai.dataset_models import describe, refraction_from_session
    from models.report import build_report, overall_summary

    sections = build_report(results)
    if not sections:
        return Reply("You have no results in this session yet. Do a test first and ask me again.", "my_results", 1.0,
                     "instructions", "Start eye tests")
    lines = [overall_summary(sections)[1], *(f"- **{s['title']}:** {s['result']}" for s in sections)]
    lines += [f"- **AI estimate:** {describe(e, p)}" for e, p in refraction_from_session(results, patient)["eyes"].items()]
    return Reply("\n".join(lines) + "\n\nThis is screening, not a diagnosis.", "my_results", 1.0, "results", "Open results")


def answer(question: str, results: dict | None = None, patient: dict | None = None, threshold: float = THRESHOLD) -> Reply:
    question = question.strip()[:500]
    if _PERSONAL.search(question) and not _HOWTO.search(question):
        reply = _my_results(results or {}, patient)
    else:
        topic, score = match(question)
        if score < threshold:
            reply = Reply(UNKNOWN, "unknown", score)
        else:
            _, text, page, label = KNOWLEDGE[topic]
            reply = Reply(text.format(**_facts()) if "{" in text else text, topic, score, page, label)
    if _FIRST_PERSON.search(question):  # someone describing themselves, not asking what a word means
        reading = semantic.analyse(question)
        if reading.triage in ("emergency", "urgent"):
            reply.urgent, reply.symptoms = reading.triage, [f.label for f in reading.present]
            if reply.topic != "my_results":  # nothing else next to urgent advice: a tip could make it look harmless
                reply.topic, reply.text = "urgent", nlp.TRIAGE_TEXT[reading.triage]
                reply.page, reply.page_label = "disclaimer", "When to seek care"
    return reply
