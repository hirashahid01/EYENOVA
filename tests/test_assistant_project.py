"""AI assistant, project page and the laptop layout rules."""

import re
from pathlib import Path

import pytest

from ai import assistant, assistant_eval, semantic
from ai.dataset_models import chance_curve, metrics, predict_refraction
from tests.test_app import _app, _click

ROOT = Path(__file__).resolve().parent.parent


def test_assistant_scores_on_unseen_questions():
    s = assistant_eval.score(assistant_eval.TEST)
    assert s["right"] >= 0.85 and s["refused"] == 1.0


def test_every_answer_is_complete_and_links_to_a_real_page():
    for topic, (questions, text, page, label) in assistant.KNOWLEDGE.items():
        assert questions and text, topic
        assert page is None or ((ROOT / "app_pages" / f"{page}.py").exists() and label), topic
    assert "nan" not in assistant.answer("How accurate is the AI?").text


@pytest.mark.parametrize("text,level", [
    ("a dark curtain came over my left eye today", "emergency"), ("my eye is very painful", "urgent"),
    ("what is double vision", None), ("how do I start", None)])
def test_assistant_puts_safety_first(text, level):
    assert assistant.answer(text).urgent == level


def test_urgent_messages_get_care_advice_only():
    r = assistant.answer("I suddenly see flashes in my right eye")  # used to add screen-break tips below the warning
    assert r.urgent and r.topic == "urgent" and r.page == "disclaimer" and "20 minutes" not in r.text


def test_assistant_uses_this_sessions_results():
    assert assistant.answer("what do my results mean?").page == "instructions"  # nothing tested yet
    results = {"contrast": {"both": {"eye": "both", "logcs": 1.8, "category": "Within typical range", "ceiling_reached": False}}}
    r = assistant.answer("what do my results mean?", results)
    assert r.topic == "my_results" and "Contrast sensitivity" in r.text
    assert assistant.answer("Where are my results stored?", results).topic == "privacy"


def test_assistant_works_without_the_language_model(monkeypatch):
    monkeypatch.setattr(semantic, "available", lambda: False)
    assert assistant.answer("What is astigmatism?").topic == "astigmatism"


def test_chat_page_flow():
    at = _app()
    at.switch_page("app_pages/assistant.py").run()
    at.chat_input[0].set_value("What is glaucoma?").run()
    assert not at.exception and any("optic nerve" in m.value for m in at.markdown)
    at.chat_input[0].set_value("I suddenly lost vision in my right eye").run()
    assert any("Seek eye care today" in e.value for e in at.error)
    _click(at, "Clear chat")
    assert not any("optic nerve" in m.value for m in at.markdown)


@pytest.mark.parametrize("view", ["System", "AI models", "Data", "Results", "Try a prediction"])
def test_project_page_sections(view):
    at = _app()
    at.switch_page("app_pages/project.py").run()
    at.segmented_control(key="project_view").set_value(view).run()
    assert not at.exception, at.exception


def test_chart_numbers_match_the_models():
    r = metrics()["refraction"]
    assert set(r["myopia"]["cv"]) >= {"Neural network", "Random forest", "Gradient boosting"}
    assert sum(b["eyes"] for b in r["charts"]["power"]) == r["train"]["eyes"]
    assert sum(a["people"] for a in r["charts"]["ages"] if a["set"] == "Test") == r["test"]["people"]
    one = predict_refraction(0.301, 21, 0.301, diabetes=0.0, wears_glasses=0.0)["p_myopia"]
    assert chance_curve([0.301], 21, False)[0] == pytest.approx(one, abs=1e-3)


def test_layout_never_scales_the_eye_test_letters():
    css = re.sub(r"/\*.*?\*/", "", (ROOT / "assets" / "styles.css").read_text(encoding="utf-8"), flags=re.S)
    assert not re.search(r"\bzoom\s*:", css) and css.count("{") == css.count("}")
    for rule in re.findall(r"([^{}]*eyenova-stimulus[^{}]*)\{([^{}]*)\}", css):
        assert "scale" not in rule[1] and "max-width: 100%" not in rule[1] or "overflow" in rule[1], rule


def test_dark_theme_is_the_default_and_pages_use_the_full_width():
    import tomllib

    theme = tomllib.loads((ROOT / ".streamlit" / "config.toml").read_text(encoding="utf-8"))["theme"]
    assert theme["base"] == "dark" and "light" not in theme  # two themes would follow the visitor's Windows setting
    from components.theme import MODES

    assert theme["backgroundColor"] == MODES["obsidian_pearl"]["bg"]
    css = (ROOT / "assets" / "styles.css").read_text(encoding="utf-8")
    assert "max-width: 1400px" not in css and "max-width: 2400px" in css
