"""parse_result/dashboard.py: merging exported results files and grading them the same way as /tests."""

import importlib.util
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from app.db.models import GeneratedTest, TestAttempt
from app.evaluation import testgen as tg

DASHBOARD = Path(__file__).resolve().parents[2] / "parse_result" / "dashboard.py"
spec = importlib.util.spec_from_file_location("results_dashboard", DASHBOARD)
dashboard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dashboard)

START = datetime(2026, 12, 15, 9, 0, tzinfo=UTC)
QUESTIONS = [
    {"id": "q1", "type": "true_false", "question": "A", "options": ["正確", "錯誤"], "answer": [0], "enabled": True},
    {"id": "q2", "type": "true_false", "question": "B", "options": ["正確", "錯誤"], "answer": [1], "enabled": False},
    {"id": "q3", "type": "multi_select", "question": "C", "options": ["a", "b", "c", "d"], "answer": [0, 2],
     "enabled": True},
    {"id": "q4", "type": "multi_select", "question": "D", "options": ["a", "b", "c", "d"], "answer": [1],
     "enabled": True},
    {"id": "q5", "type": "true_false", "question": "E", "options": ["正確", "錯誤"], "answer": [1], "enabled": True},
]
ATTEMPTS = [
    # right, (disabled), right order-insensitive, "I don't know", no answer; asked about q4
    {"uid": "a-tool", "participant": "T1", "method": "tool", "minutes": 10, "asked": ["q4"],
     "answers": {"q1": [0], "q2": [0], "q3": [2, 0], "q4": -1}},
    # wrong, (disabled), one option missing, right, right; asked about q1 and q5
    {"uid": "a-base", "participant": "B1", "method": "baseline", "minutes": 4, "asked": ["q1", "q5"],
     "answers": {"q1": [1], "q2": [1], "q3": [0], "q4": [1], "q5": [1]}},
]


def export(test_uid, questions, attempts):
    return {"format": "group16-results", "version": 1, "device": "x",
            "test": {"uid": test_uid, "title": f"測驗 {test_uid}", "questions": questions},
            "attempts": [{"uid": a["uid"], "participant": a["participant"], "method": a["method"],
                          "answers": {q: {"choice": c, "t": 1.0} for q, c in a["answers"].items()},
                          "started_at": START.isoformat(),
                          "submitted_at": (START + timedelta(minutes=a["minutes"])).isoformat(),
                          "confidence": 3, "asked": a["asked"], "origin": None,
                          "activity": {"ai_questions": 2, "searches": 0, "source_clicks": 1}} for a in attempts]}


@pytest.fixture
def results_dir(tmp_path):
    d = tmp_path / "results"
    (d / "sub").mkdir(parents=True)
    (d / "one.json").write_text(json.dumps(export("t1", QUESTIONS, ATTEMPTS[:1])), encoding="utf-8")
    (d / "sub" / "both.json").write_text(json.dumps(export("t1", QUESTIONS, ATTEMPTS)), encoding="utf-8")
    return d


def test_grades_like_the_app(results_dir):
    data = dashboard.load(results_dir)
    rows = {r["participant"]: r for r in data["attempts"]}
    assert set(rows) == {"T1", "B1"}  # the tool attempt is in both files and counts once
    test = GeneratedTest(questions=QUESTIONS)
    for a in ATTEMPTS:
        attempt = TestAttempt(answers={q: {"choice": c, "t": 1.0} for q, c in a["answers"].items()}, asked=a["asked"])
        expected = tg.grade(test, attempt)
        row = rows[a["participant"]]
        for key in ("correct", "total", "percent", "dont_know", "dont_know_percent", "asked", "asked_percent",
                    "unaided_percent"):
            assert row[key] == expected[key], (a["participant"], key)
        assert row["minutes"] == a["minutes"]
    assert rows["T1"]["total"] == 4  # the disabled question is not counted
    assert rows["T1"]["items"] == {"q1": "1", "q3": "1", "q4": "idk+asked", "q5": ""}
    assert (rows["T1"]["correct"], rows["B1"]["correct"]) == (2, 2)


def test_skips_tests_with_every_question_disabled_and_other_files(results_dir):
    off = [{**q, "enabled": False} for q in QUESTIONS]
    (results_dir / "off.json").write_text(json.dumps(export("t2", off, [{**ATTEMPTS[0], "uid": "a-off"}])),
                                          encoding="utf-8")
    (results_dir / "notes.json").write_text(json.dumps({"hello": 1}), encoding="utf-8")
    (results_dir / "broken.json").write_text("{", encoding="utf-8")
    data = dashboard.load(results_dir)
    assert [t["uid"] for t in data["tests"]] == ["t1"]
    assert len(data["attempts"]) == 2
    assert len(data["notes"]) == 3


def test_page_has_no_answer_key(results_dir):
    html = dashboard.single_page(results_dir)
    assert "window.DASHBOARD_DATA" in html and "dashboard.js" not in html
    data = json.loads(dashboard.data_json(results_dir))
    assert all("answer" not in q for t in data["tests"] for q in t["questions"])
