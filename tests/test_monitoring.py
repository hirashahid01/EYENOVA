"""Camera check, reliability link, system check and VS Code configuration."""

import json
from pathlib import Path

import pytest

from models.reliability import assess
from tests.test_app import _click, _ready
from utils import selftest

ROOT = Path(__file__).resolve().parent.parent


@pytest.mark.parametrize("area,name,fn", selftest.CHECKS, ids=[c[1] for c in selftest.CHECKS])
def test_every_system_check_passes(area, name, fn):
    assert isinstance(fn(), str)


def test_system_check_reports_failures_and_continues(monkeypatch):
    def broken():
        raise RuntimeError("boom")

    monkeypatch.setattr(selftest, "CHECKS", [("A", "bad", broken), ("A", "good", lambda: "fine")])
    rows = selftest.run_all()
    assert [r["ok"] for r in rows] == [False, True] and "boom" in rows[0]["detail"]


def test_system_check_page_runs():
    at = _ready("system_check")
    _click(at, "Check every function")
    assert any("checks passed" in s.value for s in at.success) and not at.error


def _payload(**check):
    base = {"seconds": 40, "face_pct": 95, "in_range_pct": 90, "avg_distance_cm": 300, "target_cm": 300.0,
            "several_faces_pct": 0}
    return {"calibration": {"px_per_mm": 4}, "results": {"camera_check": {"visual_acuity": {**base, **check}}}}


def test_camera_check_changes_reliability():
    good = assess(_payload())
    assert any("camera confirmed" in g for g in good["good"])
    wrong = assess(_payload(in_range_pct=10, avg_distance_cm=150))
    assert wrong["index"] < good["index"] and any("the test needs 300 cm" in i for i in wrong["issues"])
    absent = assess(_payload(face_pct=20))
    assert any("saw a face only 20%" in i for i in absent["issues"])
    assert assess(_payload(seconds=3, face_pct=0))["index"] == assess({**_payload(), "results": {}})["index"]


@pytest.mark.parametrize("page", ["visual_acuity", "near_vision", "colour_vision", "amsler", "astigmatism", "contrast",
                                  "glasses_number", "system_check"])
def test_camera_check_is_on_every_test_page(page):
    assert "camera_guard(" in (ROOT / "app_pages" / f"{page}.py").read_text(encoding="utf-8")
    at = _ready(page)
    assert any("Uses your laptop camera" in c.value for c in at.caption)


def test_vscode_files_are_valid():
    for name in ("settings", "launch", "tasks", "extensions"):
        json.loads((ROOT / ".vscode" / f"{name}.json").read_text(encoding="utf-8"))


def test_closed_camera_cover_is_recognised():
    import cv2
    import numpy as np

    from ai.vision_check import cover_closed

    grey = np.full((480, 640, 3), 140, np.uint8)
    cv2.rectangle(grey, (290, 215), (350, 270), (255, 255, 255), 3)  # the small icon
    assert cover_closed(grey)
    rng = np.random.default_rng(0)
    room = np.clip(np.linspace(60, 200, 640)[None, :, None] + rng.normal(0, 6, (480, 640, 3)), 0, 255).astype(np.uint8)
    assert not cover_closed(room) and not cover_closed(np.zeros((480, 640, 3), np.uint8))  # a dark room is not a cover
