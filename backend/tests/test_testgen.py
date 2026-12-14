"""Generated tests: connected sources, generation (fake LLM), review, attempts with and without the tool, grading,
the between-group results, CSV, and the lock while an attempt runs."""

import json
import re
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.api.deps import chunk_index_dep, embedder_dep, llm_dep, workspace_dep
from app.api.tests import connected_dep
from app.config import Settings
from app.connectors.scenario import DISCORD_GUILD_ID, GITHUB_REPO_URL, NOTION_URL, ScenarioConnector
from app.db.models import EvalSession, TestAttempt
from app.db.session import get_session
from app.embeddings.hashing import HashingEmbedder
from app.evaluation import testgen as tg
from app.ingest.pipeline import ingest_documents
from app.llm.fake import FakeProvider
from app.main import app
from app.qa.workspace import WorkspaceExport
from app.retrieval.hybrid import ChunkIndex

# The practice scenario stands in for the team's own connected sources in these tests.
CONNECTED = {"github": GITHUB_REPO_URL + "/", "notion": NOTION_URL + "/",
             "discord": f"https://discord.com/channels/{DISCORD_GUILD_ID}/"}


def fake_questions(system, user):
    """Answer every generation call with true/false and multiple-selection questions that cite the given documents,
    plus invalid ones that must be dropped."""
    if "standardized tests" not in system:
        ids = re.findall(r"^\[(S\d+)\]", user, flags=re.M)
        return json.dumps({"sections": [{"text": "答案", "sources": ids[:1]}], "unanswerable": False,
                           "confidence": "high", "missing": ""})
    doc_ids = re.findall(r"^\[(D\d+)\]", user, flags=re.M)
    count = int(re.search(r"Write (\d+) questions", user).group(1))
    salt = abs(hash(user)) % 10_000
    qs = []
    for i in range(count):
        common = {"explanation": "見來源。", "sources": doc_ids[i % len(doc_ids):][:2],
                  "difficulty": ["easy", "medium", "hard"][i % 3]}
        if i % 2:
            qs.append({"type": "multi_select", "question": f"問題 {salt}-{i}：哪些正確？",
                       "options": [f"對{i}a", f"錯{i}b", f"對{i}c", f"錯{i}d"], "correct": [0, 2], **common})
        else:
            qs.append({"type": "true_false", "question": f"敘述 {salt}-{i}", "is_true": i % 4 == 0, **common})
    qs.append({"type": "true_false", "question": "沒有來源", "is_true": True, "explanation": "",
               "sources": ["D999"], "difficulty": "easy"})  # dropped: cites nothing real
    qs.append({"type": "multiple_choice", "question": "舊題型", "options": ["a", "b", "c", "d"], "correct": [0],
               "sources": ["D1"], "difficulty": "easy"})  # dropped: not one of the two types
    return "```json\n" + json.dumps({"questions": qs}, ensure_ascii=False) + "\n```"


@pytest.fixture
def connected():
    return dict(CONNECTED)


@pytest.fixture
def client(db_session, scenario_paths, tmp_path, connected):
    embedder = HashingEmbedder()
    ingest_documents(db_session, ScenarioConnector(scenario_paths).fetch(), embedder)
    index, provider, workspace = ChunkIndex(), FakeProvider(fake_questions), WorkspaceExport(tmp_path / "ws")
    app.dependency_overrides.update({
        get_session: lambda: db_session, embedder_dep: lambda: embedder, chunk_index_dep: lambda: index,
        llm_dep: lambda: provider, workspace_dep: lambda: workspace, connected_dep: lambda: connected,
    })
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


ALL = ["github", "notion", "discord"]


def make_test(client, **body):
    return client.post("/api/tests", json={"sources": ALL, **body})


def answer(client, attempt_id, question_id, choice=None, dont_know=False):
    body = {"question_id": question_id, "choice": choice or [], "dont_know": dont_know}
    return client.post(f"/api/attempts/{attempt_id}/answer", json=body)


def test_pages_served(client):
    page = client.get("/tests").text
    assert "1. 出題" in page and "2. 審查題目" in page and "3. 開始測驗" in page
    assert "練習情境" not in page and "專案標示" not in page and "A 卷" not in page
    assert "專案脈絡測驗" in client.get("/tests/take/1").text
    assert 'href="/tests"' in client.get("/").text  # nav link on the other pages


def test_connected_sources():
    assert tg.connected_sources(Settings(_env_file=None, github_repo="owner/repo")) == {}  # placeholder repo
    full = Settings(_env_file=None, github_repo="team/app", notion_token="secret", discord_bot_token="bot",
                    discord_guild_id="42")
    assert tg.connected_sources(full) == {"github": "https://github.com/team/app/", "notion": None,
                                          "discord": "https://discord.com/channels/42/"}
    # Discord needs the server too.
    assert "discord" not in tg.connected_sources(Settings(_env_file=None, discord_bot_token="bot"))


def test_only_connected_sources_are_used(client, connected):
    # Discord was disconnected: it is not offered, and its imported messages are not used.
    del connected["discord"]
    listed = client.get("/api/tests/sources").json()["sources"]
    assert [s["source"] for s in listed] == ["github", "notion"] and all(s["documents"] > 0 for s in listed)
    test = make_test(client, count=4).json()
    assert test["settings"]["sources"] == ["github", "notion"]
    assert {s["source"] for q in test["questions"] for s in q["sources"]} <= {"github", "notion"}
    r = client.post("/api/tests", json={"count": 4, "sources": ["discord"]})
    assert r.status_code == 400 and "is connected" in r.json()["detail"]
    # Another GitHub repo is connected now: the old repo's documents are not used.
    connected.clear()
    connected["github"] = "https://github.com/team/other/"
    r = make_test(client, count=4)
    assert r.status_code == 400 and "no imported documents" in r.json()["detail"]


def test_scenario_notion_is_not_the_teams_notion(db_session, scenario_paths):
    ingest_documents(db_session, ScenarioConnector(scenario_paths).fetch(), HashingEmbedder())
    overview = tg.source_overview(db_session, {"notion": None})
    assert overview == [{"source": "notion", "documents": 0, "usable": 0}]


def test_question_types_and_time_limit(client):
    only_tf = make_test(client, count=4, types=["true_false"], time_limit_min=7).json()
    assert {q["type"] for q in only_tf["questions"]} == {"true_false"}
    assert only_tf["settings"]["types"] == ["true_false"] and only_tf["time_limit_min"] == 7
    assert make_test(client, count=4, types=[]).status_code == 422
    assert make_test(client, count=4, time_limit_min=0).status_code == 422
    assert client.post("/api/tests", json={"count": 4, "sources": []}).status_code == 422


def test_full_flow(client):
    test = make_test(client, title="Onboarding", count=8, time_limit_min=20).json()
    qs = test["questions"]
    assert len(qs) == 8 and test["question_count"] == 8
    assert [q["type"] for q in qs].count("true_false") == 4  # half of each type
    assert all("form" not in q for q in qs)
    assert all(q["sources"] and q["sources"][0]["url"].startswith("https://") for q in qs)
    for q in qs:
        if q["type"] == "true_false":
            assert q["options"] == ["正確", "錯誤"] and len(q["answer"]) == 1
        else:
            assert len(q["options"]) == 4 and sorted(q["options"][i][0] for i in q["answer"]) == ["對", "對"]
    assert {"沒有來源", "舊題型"}.isdisjoint(q["question"] for q in qs)
    assert {q["id"] for q in qs} == {f"q{i}" for i in range(1, 9)}

    # Review: disable one question, edit others.
    tid = test["id"]
    tf = next(q for q in qs if q["type"] == "true_false")
    ms = next(q for q in qs if q["type"] == "multi_select")
    off = [q for q in qs if q["type"] == "true_false"][1]
    assert client.patch(f"/api/tests/{tid}/questions/{off['id']}", json={"enabled": False}).status_code == 200
    assert client.patch(f"/api/tests/{tid}/questions/{tf['id']}", json={"options": list("abcd")}).status_code == 400
    assert client.patch(f"/api/tests/{tid}/questions/{tf['id']}", json={"answer": [0, 1]}).status_code == 400
    assert client.patch(f"/api/tests/{tid}/questions/{ms['id']}", json={"options": ["x", "y"]}).status_code == 400
    assert client.patch(f"/api/tests/{tid}/questions/{ms['id']}", json={"answer": [0, 1, 2, 3]}).status_code == 400
    dup = {"options": ["same", "Same", "c", "d"]}
    assert client.patch(f"/api/tests/{tid}/questions/{ms['id']}", json=dup).status_code == 400
    assert client.patch(f"/api/tests/{tid}/questions/nope", json={"enabled": True}).status_code == 404
    # A reviewer may cut a "select all" question down to 3 options.
    three = {"options": ms["options"][:3], "answer": [i for i in ms["answer"] if i < 3] or [0]}
    if len(three["answer"]) == 3:
        three["answer"] = [0]
    cut = client.patch(f"/api/tests/{tid}/questions/{ms['id']}", json=three)
    assert cut.status_code == 200 and len(cut.json()["options"]) == 3
    ms = cut.json()
    enabled = [q for q in client.get(f"/api/tests/{tid}").json()["questions"] if q["enabled"]]
    assert len(enabled) == 7

    # Everyone takes the same test: P01 without the tool, P02 with it.
    assert client.post(f"/api/tests/{tid}/attempts", json={"participant": "P0", "method": "ai"}).status_code == 422
    base = client.post(f"/api/tests/{tid}/attempts", json={"participant": "P01", "method": "baseline"}).json()
    assert base["url"] == f"/tests/take/{base['id']}"
    paper = client.get(f"/api/attempts/{base['id']}").json()
    assert paper["questions"] == [] and paper["question_count"] == 7 and paper["time_limit_min"] == 20
    assert answer(client, base["id"], "q1", [0]).status_code == 400  # not started
    paper = client.post(f"/api/attempts/{base['id']}/start").json()
    assert paper["questions"] and "answer" not in paper["questions"][0]  # no answer key before submitting
    assert paper["attempt"]["deadline"]
    assert answer(client, base["id"], tf["id"], [0, 1]).status_code == 400  # true and false at once
    assert answer(client, base["id"], tf["id"], [9]).status_code == 400
    assert answer(client, base["id"], off["id"], [0]).status_code == 400  # disabled question
    answer(client, base["id"], tf["id"], tf["answer"])
    partial = [ms["answer"][0]] if len(ms["answer"]) > 1 else [i for i in range(3) if i not in ms["answer"]][:1]
    answer(client, base["id"], ms["id"], partial)  # not exactly the key: wrong
    other = next(q for q in enabled if q["id"] not in (tf["id"], ms["id"]))
    answer(client, base["id"], other["id"], [0])
    assert answer(client, base["id"], other["id"]).json()["answered"] == 2  # an empty choice clears it
    answer(client, base["id"], other["id"], dont_know=True)
    done = client.post(f"/api/attempts/{base['id']}/submit", json={"confidence": 4}).json()
    assert done["result"]["correct"] == 1 and done["result"]["dont_know"] == 1 and done["result"]["total"] == 7
    assert done["result"]["dont_know_percent"] == 14.3
    assert "answer" in done["questions"][0]
    assert answer(client, base["id"], tf["id"], [1]).status_code == 400  # locked

    tool = client.post(f"/api/tests/{tid}/attempts", json={"participant": "P02", "method": "tool"}).json()
    client.post(f"/api/attempts/{tool['id']}/start")
    # The participant's questions and searches in the embedded tool are logged against the attempt's session.
    sid = tool["eval_session_id"]
    assert client.post("/ask", json={"question": "付款失敗？", "session_id": sid}).status_code == 200
    assert client.get("/search", params={"q": "退款", "session_id": sid}).status_code == 200
    for q in enabled:
        answer(client, tool["id"], q["id"], q["answer"])
    client.post(f"/api/attempts/{tool['id']}/submit", json={})

    r = client.get(f"/api/tests/{tid}/results").json()
    assert r["by_method"]["tool"]["score"]["mean"] == 100.0
    assert r["by_method"]["tool"]["dont_know_rate"]["mean"] == 0.0
    assert r["comparison"]["score"] == round(100.0 - 14.3, 1) and r["comparison"]["n"] == {"baseline": 1, "tool": 1}
    assert r["comparison"]["dont_know_rate"] == -14.3
    assert "paired" not in r
    # Baseline was rated 4/5 sure: 1 right and 1 wrong real answer (the "I don't know" does not count).
    base_stats = r["by_method"]["baseline"]
    assert base_stats["confident_wrong"] == 1 and base_stats["confident_answers"] == 2
    item = next(i for i in r["items"] if i["id"] == ms["id"])
    assert item["baseline"] == {"n": 1, "correct": 0, "dont_know": 0, "asked": 0} and item["tool"]["correct"] == 1
    row = next(a for a in r["attempts"] if a["method"] == "tool")
    assert row["ai_questions"] == 1 and row["searches"] == 1 and row["status"] == "submitted"
    # The attempt also shows up as an observation session with its score.
    obs = client.get(f"/api/eval/sessions/{tool['eval_session_id']}").json()
    assert obs["round"] == "tool" and obs["mode"] == "" and obs["score"] == 100.0

    csv_text = client.get(f"/api/tests/{tid}/export.csv").text
    assert csv_text.startswith("\ufeffid,test_id,participant,method") and "P01" in csv_text
    assert ",idk" in csv_text and ",form" not in csv_text

    # Fixing the key re-grades: the baseline's partial answer becomes the whole key.
    client.patch(f"/api/tests/{tid}/questions/{ms['id']}", json={"answer": partial})
    r = client.get(f"/api/tests/{tid}/results").json()
    assert next(a for a in r["attempts"] if a["method"] == "baseline")["correct"] == 2
    assert r["by_method"]["baseline"]["confident_wrong"] == 0

    assert client.delete(f"/api/tests/{tid}").status_code == 200
    assert client.get(f"/api/tests/{tid}").status_code == 404
    assert client.get("/api/attempts/999").status_code == 404


def test_lock_while_an_attempt_runs(client, db_session):
    tid = make_test(client, count=4, time_limit_min=10).json()["id"]
    base = client.post(f"/api/tests/{tid}/attempts", json={"participant": "P01", "method": "baseline"}).json()
    assert client.get("/").status_code == 200  # created but not started: nothing locked yet
    client.post(f"/api/attempts/{base['id']}/start")

    blocked = [("get", "/"), ("get", "/connect"), ("get", "/tests"), ("get", "/api/tests"),
               ("get", f"/api/tests/{tid}"), ("get", "/search?q=x"), ("get", "/api/connections"),
               ("post", "/api/llm/select"), ("get", "/go?url=https://github.com/x")]
    for method, url in blocked:
        r = getattr(client, method)(url)
        assert r.status_code == 423, url
    assert "測驗進行中" in client.get("/connect").text
    assert client.post("/ask", json={"question": "x"}).json()["detail"].startswith("測驗進行中")
    # The participant's own page, its API and the shared status calls still work.
    for url in (f"/tests/take/{base['id']}", f"/api/attempts/{base['id']}", "/api/config", "/health",
                "/static/app.css"):
        assert client.get(url).status_code == 200, url
    # A baseline participant cannot use the tool through someone's session id either.
    sid = base["eval_session_id"]
    assert client.post("/ask", json={"question": "x", "session_id": sid}).status_code == 423
    client.post(f"/api/attempts/{base['id']}/submit", json={})
    assert client.get("/connect").status_code == 200  # unlocked after submitting

    tool = client.post(f"/api/tests/{tid}/attempts", json={"participant": "P02", "method": "tool"}).json()
    client.post(f"/api/attempts/{tool['id']}/start")
    sid = tool["eval_session_id"]
    # The embedded ask page works with the attempt's session; everything else stays locked.
    assert client.get(f"/?session={sid}&embed=1").status_code == 200
    assert client.get(f"/api/eval/sessions/{sid}").status_code == 200
    assert client.post("/ask", json={"question": "x", "session_id": sid}).status_code == 200
    assert client.get("/search", params={"q": "x", "session_id": sid}).status_code == 200
    assert client.get("/search", params={"q": "x", "session_id": sid + 999}).status_code == 423
    assert client.get("/").status_code == 423 and client.get("/connect").status_code == 423
    assert client.post("/api/llm/select", json={"session_id": sid}).status_code == 423

    # Past the time limit (plus a grace period) a forgotten attempt stops locking the app and takes no answers.
    attempt = db_session.get(TestAttempt, tool["id"])
    attempt.started_at = datetime.now(UTC) - timedelta(minutes=10) - tg.ANSWER_GRACE - timedelta(seconds=1)
    db_session.commit()
    assert answer(client, tool["id"], "q1", [0]).status_code == 400
    assert client.get("/connect").status_code == 423  # still within the lock grace
    attempt.started_at = datetime.now(UTC) - timedelta(minutes=10) - tg.LOCK_GRACE - timedelta(seconds=1)
    db_session.commit()
    assert client.get("/connect").status_code == 200
    assert client.post(f"/api/attempts/{tool['id']}/submit", json={}).status_code == 200  # it can still be handed in


def test_stop_discards_the_attempt(client, db_session):
    tid = make_test(client, count=4, time_limit_min=10).json()["id"]
    q = client.get(f"/api/tests/{tid}").json()["questions"][0]
    a = client.post(f"/api/tests/{tid}/attempts", json={"participant": "P01", "method": "tool"}).json()
    client.post(f"/api/attempts/{a['id']}/start")
    answer(client, a["id"], q["id"], q["answer"])
    assert client.get("/connect").status_code == 423
    assert client.post(f"/api/attempts/{a['id']}/abort").json() == {"ok": True}
    assert client.get("/connect").status_code == 200  # unlocked at once
    assert db_session.get(TestAttempt, a["id"]) is None
    r = client.get(f"/api/tests/{tid}/results").json()
    assert r["attempts"] == [] and r["submitted"] == 0
    obs = db_session.get(EvalSession, a["eval_session_id"])
    assert obs.ended_at is not None  # the log keeps that a test was stopped
    # A handed-in attempt cannot be discarded.
    done = _take(client, tid, "P02", "baseline")
    assert client.post(f"/api/attempts/{done['id']}/abort").status_code == 400
    assert client.get(f"/api/tests/{tid}/results").json()["submitted"] == 1


def _take(client, tid, participant, method, right=True, dont_know=False, confidence=None):
    """One submitted attempt: every enabled question right, wrong, or "I don't know"."""
    questions = client.get(f"/api/tests/{tid}").json()["questions"]  # read before starting: the app locks then
    a = client.post(f"/api/tests/{tid}/attempts", json={"participant": participant, "method": method}).json()
    client.post(f"/api/attempts/{a['id']}/start")
    for q in questions:
        wrong = [i for i in range(len(q["options"])) if i not in q["answer"]][:1]
        answer(client, a["id"], q["id"], q["answer"] if right else wrong, dont_know=dont_know)
    client.post(f"/api/attempts/{a['id']}/submit", json={"confidence": confidence})
    return a


def test_export_import_and_merge_results(client, db_session):
    from app.db.models import GeneratedTest

    tid = make_test(client, title="Shared", count=4, time_limit_min=9).json()["id"]
    exported = client.get(f"/api/tests/{tid}/export")
    assert "attachment" in exported.headers["content-disposition"]
    file = exported.json()
    assert file["format"] == "group16-test" and file["test"]["uid"] and len(file["test"]["questions"]) == 4
    assert "attempts" not in file

    # Importing the same test again (e.g. on the computer it came from) does not copy it.
    again = client.post("/api/tests/import", json=file).json()
    assert again["created"] is False and again["id"] == tid
    # "Another computer": the same file with the test missing locally.
    other = db_session.get(GeneratedTest, tid)
    _take(client, tid, "P01", "tool")
    results_a = client.get(f"/api/tests/{tid}/results/export").json()
    assert results_a["format"] == "group16-results" and [a["participant"] for a in results_a["attempts"]] == ["P01"]
    assert results_a["attempts"][0]["activity"] == {"ai_questions": 0, "searches": 0, "source_clicks": 0}
    other.uid = "elsewhere"  # pretend this computer never had the test
    db_session.commit()
    imported = client.post("/api/tests/import", json=file).json()
    assert imported["created"] is True and imported["id"] != tid and imported["time_limit_min"] == 9
    new_id = imported["id"]
    assert client.get(f"/api/tests/{new_id}").json()["questions"] == client.get(f"/api/tests/{tid}").json()["questions"]

    # Results of the new copy merge in; the same file twice is not counted twice.
    _take(client, new_id, "P02", "baseline", right=False, dont_know=True)
    merged = client.post("/api/tests/import-results", json=results_a).json()
    assert merged == {"test_id": new_id, "title": "Shared", "test_created": False, "added": 1, "skipped": 0}
    assert client.post("/api/tests/import-results", json=results_a).json()["skipped"] == 1
    r = client.get(f"/api/tests/{new_id}/results").json()
    assert r["submitted"] == 2 and r["dont_know_total"] == 4
    assert r["by_method"]["tool"]["highest"]["participant"] == "P01" and r["comparison"]["score"] == 100.0
    row = next(a for a in r["attempts"] if a["participant"] == "P01")
    assert row["origin"] and row["eval_session_id"] is None and row["duration_s"] is not None
    assert next(a for a in r["attempts"] if a["participant"] == "P02")["origin"] == ""
    # Exporting results covers only the chosen test.
    only = client.get(f"/api/tests/{new_id}/results/export").json()
    assert only["test"]["uid"] == file["test"]["uid"] and len(only["attempts"]) == 2
    assert client.get(f"/api/tests/{tid}/results/export").json()["test"]["uid"] == "elsewhere"
    # A results file for a test this computer does not have adds the test too.
    client.delete(f"/api/tests/{new_id}")
    fresh = client.post("/api/tests/import-results", json=only).json()
    assert fresh["test_created"] and fresh["added"] == 2
    listed = next(t for t in client.get("/api/tests").json() if t["id"] == fresh["test_id"])
    assert listed["submitted"] == 2

    for bad in ({"format": "x"}, {**file, "test": {**file["test"], "uid": "u2", "questions": [{"id": "q1"}]}},
                {**file, "test": {**file["test"], "uid": "u3", "questions": [
                    {**file["test"]["questions"][0], "answer": [9]}]}}):
        assert client.post("/api/tests/import", json=bad).status_code == 400
    assert client.post("/api/tests/import-results", json=file).status_code == 400  # a test file, not results
    broken = {**only, "attempts": [{**only["attempts"][0], "uid": "new", "method": "ai"}]}
    assert client.post("/api/tests/import-results", json=broken).status_code == 400


def test_asked_someone(client):
    tid = make_test(client, count=4).json()["id"]
    qs = client.get(f"/api/tests/{tid}").json()["questions"]
    a = client.post(f"/api/tests/{tid}/attempts", json={"participant": "P01", "method": "baseline"}).json()
    flag = lambda q, v: client.post(f"/api/attempts/{a['id']}/asked", json={"question_id": q, "asked": v})  # noqa: E731
    assert flag(qs[0]["id"], True).status_code == 400  # not started
    client.post(f"/api/attempts/{a['id']}/start")
    assert flag("nope", True).status_code == 400
    # Asked about q1 (and got it right) and q2 (still wrong); unticked q3 again; q4 right on their own.
    for q, ok in zip(qs, (True, False, False, True), strict=True):
        wrong = [i for i in range(len(q["options"])) if i not in q["answer"]][:1]
        answer(client, a["id"], q["id"], q["answer"] if ok else wrong)
    flag(qs[0]["id"], True)
    flag(qs[1]["id"], True)
    flag(qs[2]["id"], True)
    assert flag(qs[2]["id"], False).json()["asked"] == 2
    paper = client.get(f"/api/attempts/{a['id']}").json()
    assert [q["asked"] for q in paper["questions"]] == [True, True, False, False]
    done = client.post(f"/api/attempts/{a['id']}/submit", json={}).json()
    assert done["result"]["asked"] == 2 and done["result"]["correct"] == 2
    assert flag(qs[3]["id"], True).status_code == 400  # submitted

    r = client.get(f"/api/tests/{tid}/results").json()
    row = r["attempts"][0]
    assert row["asked"] == 2 and row["asked_percent"] == 50.0 and row["unaided_percent"] == 50.0  # q3 wrong, q4 right
    base = r["by_method"]["baseline"]
    assert base["asked"] == 2 and base["asked_people"] == 1 and base["asked_rate"]["mean"] == 50.0
    assert base["unaided_score"]["mean"] == 50.0 and r["asked_total"] == 2
    assert [i["baseline"]["asked"] for i in r["items"]] == [1, 1, 0, 0]
    csv_text = client.get(f"/api/tests/{tid}/export.csv").text
    assert ",asked,asked_percent,unaided_percent," in csv_text and "1+asked" in csv_text and "0+asked" in csv_text
    # The ticks travel with exported results.
    file = client.get(f"/api/tests/{tid}/results/export").json()
    assert file["attempts"][0]["asked"] == [qs[0]["id"], qs[1]["id"]]


def test_manual_question(client, db_session):
    from app.db.models import Document

    test = make_test(client, count=4).json()
    doc = db_session.query(Document).filter(Document.source == "notion").first()
    body = {"type": "multi_select", "question": "哪些人參與了重試次數的決定？", "options": ["甲", "乙", "丙"],
            "answer": [1, 2], "source_urls": [doc.url, "https://example.com/elsewhere"]}
    q = client.post(f"/api/tests/{test['id']}/questions", json=body).json()
    assert q["id"] == "q5" and q["manual"] and q["answer"] == [1, 2] and len(q["options"]) == 3
    assert q["sources"][0] == {"document_id": doc.id, "source": "notion", "title": doc.title, "url": doc.url}
    assert q["sources"][1]["document_id"] is None
    tf = client.post(f"/api/tests/{test['id']}/questions",
                     json={"type": "true_false", "question": "重試上限是三次。", "answer": [1]}).json()
    assert tf["id"] == "q6" and tf["options"] == ["正確", "錯誤"] and tf["answer"] == [1]
    assert client.get(f"/api/tests/{test['id']}").json()["question_count"] == 6
    for bad in ({**body, "options": ["甲", "甲", "丙", "丁"]}, {**body, "options": ["甲", "乙"]},
                {**body, "answer": [0, 1, 2]}, {"type": "true_false", "question": "x", "answer": [0, 1]}):
        assert client.post(f"/api/tests/{test['id']}/questions", json=bad).status_code in (400, 422)
    assert client.post("/api/tests/999/questions", json=body).status_code == 404


def test_validation_shuffles_and_rejects():
    import random

    from app.qa.documents import FullDocument

    docs = [FullDocument(1, "github", "x#1", "https://github.com/x/1", "t", None, None, "text" * 50),
            FullDocument(2, "discord", "d", "https://discord.com/channels/1/2", "d", None, None, "text" * 50)]
    good_ms = {"type": "multi_select", "question": "Q", "options": ["a", "b", "c", "d", "e"], "correct": [0, 1],
               "sources": ["D1", "[D2]"], "difficulty": "hard"}
    raw = {"questions": [
        good_ms,
        {"type": "true_false", "question": "S", "is_true": False, "sources": ["D2"],
         "explanation": "D1 和 [D2] 都說了，D9 沒有。"},
        {**good_ms, "question": "dup options", "options": ["a", "a", "c", "d"]},
        {**good_ms, "question": "3 options", "options": ["a", "b", "c"]},  # generated questions have 4-6
        {**good_ms, "question": "all correct", "options": ["a", "b", "c", "d"], "correct": [0, 1, 2, 3]},
        {**good_ms, "question": "none correct", "correct": []},
        {**good_ms, "question": "bad index", "correct": [7]},
        {"type": "true_false", "question": "no verdict", "sources": ["D1"]},
    ]}
    positions = set()
    for seed in range(20):
        out = tg._validate(raw, docs, random.Random(seed), "en")
        assert [q["question"] for q in out] == ["Q", "S"]
        ms, tf = out
        assert ms["cross_source"] and sorted(ms["options"][i] for i in ms["answer"]) == ["a", "b"]
        assert tf["options"] == ["True", "False"] and tf["answer"] == [1] and tf["difficulty"] == "medium"
        assert tf["explanation"] == "「t」 和 「d」 都說了，D9 沒有。"  # prompt ids become document titles
        positions.add(tuple(ms["answer"]))
    assert len(positions) > 1  # the keyed options are not always first


def test_grading_needs_exactly_the_key():
    q = {"type": "multi_select", "answer": [0, 2]}
    assert tg.is_correct(q, [2, 0]) and not tg.is_correct(q, [0]) and not tg.is_correct(q, [0, 1, 2])
    assert not tg.is_correct(q, tg.DONT_KNOW) and not tg.is_correct(q, None)


def test_questions_about_the_same_fact_are_dropped():
    import asyncio

    def q(text, cross=False):
        return {"type": "true_false", "question": text, "options": ["正確", "錯誤"], "answer": [0],
                "cross_source": cross}

    questions = [q("why emails twice"), q("what decided"), q("cause of duplicate emails", cross=True), q("who owns")]
    provider = FakeProvider(lambda s, u: json.dumps({"groups": [[1, 3], [2], [9]]}))
    kept, dropped, err = asyncio.run(tg._drop_same_fact(provider, questions))
    assert dropped == 1 and err is None  # the cross-tool one of the pair stays; single or unknown numbers are ignored
    assert [x["question"] for x in kept] == ["what decided", "cause of duplicate emails", "who owns"]
    kept, dropped, err = asyncio.run(tg._drop_same_fact(FakeProvider(lambda s, u: "no json"), questions))
    assert kept == questions and dropped == 0 and "skipped" in err
