"""While a participant is taking a test, lock the rest of the app.

The app runs on the participant's computer (localhost), so during an attempt everything a participant should not
use is blocked: the ask / search page and its APIs, Connect tools, the AI model choice, the facilitator's /tests
page (it shows the answer key) and the hidden pages. A participant **with** the tool still uses the ask page that
is embedded beside the questions: requests that carry the evaluation session of a running tool attempt pass.
The lock ends when the attempt is submitted, or a couple of minutes after its time limit (evaluation/testgen.py).
"""

import json
from pathlib import Path
from typing import Annotated

from fastapi import Depends, Request
from fastapi.responses import HTMLResponse, JSONResponse
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from ..db.session import get_session
from ..evaluation import testgen as tg

ALWAYS = ("/tests/take/", "/api/attempts/")  # the participant's own test page and its API
ALWAYS_EXACT = {"/api/config", "/health", "/api/llm/status"}  # read-only status used by every page
TOOL_PATHS = ("/ask", "/search", "/go", "/api/eval/sessions/", "/api/eval/answers/")  # the embedded ask page
MESSAGE = "測驗進行中：交卷或時間到之前，這個頁面暫時不能使用。"


class TestLocked(Exception):
    __test__ = False


async def _session_ids(request: Request) -> set[int]:
    """Evaluation session ids a request carries: ?session=, ?session_id=, /{session_id}, or "session_id" in JSON."""
    values = [request.query_params.get("session"), request.query_params.get("session_id"),
              request.path_params.get("session_id")]
    if request.method == "POST" and request.headers.get("content-type", "").startswith("application/json"):
        try:
            body = json.loads(await request.body() or b"{}")
            values.append(body.get("session_id") if isinstance(body, dict) else None)
        except ValueError:
            pass
    out = set()
    for v in values:
        try:
            out.add(int(v))
        except (TypeError, ValueError):
            continue
    return out


def _active(session: Session) -> list:
    """Running attempts. A database file that does not exist yet (or predates the test tables) has none, and
    looking must not create the file."""
    database = session.get_bind().url.database
    if database and database != ":memory:" and not Path(database).exists():
        return []
    try:
        return tg.active_attempts(session)
    except OperationalError:
        session.rollback()  # the route shares this session
        return []


async def test_lock(request: Request, session: Annotated[Session, Depends(get_session)]) -> None:
    path = request.url.path
    if path.startswith(ALWAYS) or path in ALWAYS_EXACT:
        return
    active = _active(session)
    if not active:
        return
    if path == "/" or path.startswith(TOOL_PATHS):
        tool_sessions = {a.eval_session_id for a in active if a.method == "tool" and a.eval_session_id}
        if path.startswith("/api/eval/answers/") and tool_sessions:
            return  # reporting a wrong answer paragraph from the embedded page
        if tool_sessions & await _session_ids(request):
            return
    raise TestLocked()


def locked_response(request: Request, _exc: TestLocked):
    if request.url.path.startswith("/api/") or request.method != "GET" or request.url.path in ("/ask", "/search"):
        return JSONResponse({"detail": MESSAGE}, status_code=423)
    page = """<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8"><title>測驗進行中</title>
<link rel="stylesheet" href="/static/app.css"></head><body><main class="stack narrow" style="margin:3rem auto">
<h1>測驗進行中</h1><p>交卷或時間到之前，這個頁面暫時不能使用。</p>
<p class="muted">請回到測驗的分頁繼續作答。</p></main></body></html>"""
    return HTMLResponse(page, status_code=423)
