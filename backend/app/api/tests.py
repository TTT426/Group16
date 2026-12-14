"""/tests — generate a standardized test from the connected sources, review it, run attempts with and without the
tool, and compare the two groups.

Pages:  /tests  (create + review tests, start attempts, results)   /tests/take/{attempt_id}  (participant)
"""

from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, Body, Depends, HTTPException
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import github_account as gh
from ..config import get_settings
from ..db.models import GeneratedTest, TestAttempt
from ..db.session import get_session
from ..evaluation import testgen as tg
from ..llm.base import LLMError, LLMProvider
from .deps import llm_dep

WEB_DIR = Path(__file__).resolve().parents[1] / "web"
router = APIRouter(tags=["tests"])
DB = Annotated[Session, Depends(get_session)]


def connected_dep() -> dict[str, str | None]:
    """The sources connected now (overridden in tests)."""
    return tg.connected_sources(get_settings())


Connected = Annotated[dict, Depends(connected_dep)]


def _page(name: str) -> FileResponse:
    return FileResponse(WEB_DIR / name, headers={"Cache-Control": "no-cache"})


def _run(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except tg.NotFound as exc:
        raise HTTPException(404, str(exc)) from exc
    except tg.EvalError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.get("/tests", include_in_schema=False)
def tests_page() -> FileResponse:
    return _page("tests.html")


@router.get("/tests/take/{attempt_id}", include_in_schema=False)
def take_page(attempt_id: int) -> FileResponse:
    return _page("take-test.html")


# ------------------------------------------------------------------------------------------------ tests


class GenerateIn(BaseModel):
    title: str = Field(default="", max_length=200)
    count: int = Field(default=12, ge=2, le=60)
    time_limit_min: int = Field(default=15, ge=1, le=180)
    language: Literal["zh-Hant", "en"] = "zh-Hant"
    sources: list[Literal["github", "notion", "discord"]] = Field(min_length=1)
    types: list[Literal["true_false", "multi_select"]] = Field(default=["true_false", "multi_select"], min_length=1)


@router.get("/api/tests/sources")
def sources(session: DB, connected: Connected) -> dict:
    """The connected sources and how many imported documents each has, for the create form."""
    settings = get_settings()
    return {"sources": tg.source_overview(session, connected), "github_repo": gh.configured_repo(settings) or "",
            "discord_guild_id": settings.discord_guild_id or ""}


@router.post("/api/tests")
async def generate(body: GenerateIn, session: DB, connected: Connected,
                   provider: Annotated[LLMProvider, Depends(llm_dep)]) -> dict:
    try:
        test = await tg.generate_test(session, provider, connected=connected, **body.model_dump())
    except LLMError as exc:
        raise HTTPException(503, f"The AI model ({provider.name}) is not available: {exc}") from exc
    except tg.EvalError as exc:
        raise HTTPException(400, str(exc)) from exc
    return tg.public_test(test)


@router.get("/api/tests")
def list_tests(session: DB) -> list[dict]:
    tests = session.scalars(select(GeneratedTest).order_by(GeneratedTest.id.desc()))
    out = []
    for t in tests:
        row = tg.public_test(t, with_key=False)
        done = list(session.scalars(select(TestAttempt.submitted_at).where(TestAttempt.test_id == t.id)))
        row["attempts"], row["submitted"] = len(done), sum(1 for d in done if d is not None)
        out.append(row)
    return out


def _download(data: dict, name: str) -> JSONResponse:
    return JSONResponse(data, headers={"Content-Disposition": f'attachment; filename="{name}"'})


@router.post("/api/tests/import")
def import_test(session: DB, data: Annotated[dict, Body()]) -> dict:
    """A test file exported on another computer (same questions and key, no results)."""
    test, created = _run(tg.import_test, session, data)
    return {**tg.public_test(test, with_key=False), "created": created}


@router.post("/api/tests/import-results")
def import_results(session: DB, data: Annotated[dict, Body()]) -> dict:
    """Merge the submitted results of one test exported on another computer."""
    return _run(tg.import_results, session, data)


@router.get("/api/tests/{test_id}/export")
def export_test(test_id: int, session: DB) -> JSONResponse:
    return _download(_run(tg.export_test, session, test_id), f"test-{test_id}.json")


@router.get("/api/tests/{test_id}/results/export")
def export_results(test_id: int, session: DB) -> JSONResponse:
    return _download(_run(tg.export_results, session, test_id), f"test-{test_id}-results.json")


@router.get("/api/tests/{test_id}")
def get_test(test_id: int, session: DB) -> dict:
    return tg.public_test(_run(tg.get_test, session, test_id))


@router.delete("/api/tests/{test_id}")
def delete_test(test_id: int, session: DB) -> dict:
    _run(tg.delete_test, session, test_id)
    return {"ok": True}


class QuestionPatch(BaseModel):
    question: str | None = None
    options: list[str] | None = None
    answer: list[int] | None = None  # indexes of the correct options
    explanation: str | None = None
    enabled: bool | None = None


class QuestionIn(BaseModel):
    type: Literal["true_false", "multi_select"]
    question: str = Field(min_length=1, max_length=1000)
    options: list[str] = Field(default_factory=list, max_length=6)  # multi_select only
    answer: list[int] = Field(min_length=1, max_length=6)  # true_false: [0] = true, [1] = false
    explanation: str = Field(default="", max_length=2000)
    difficulty: Literal["easy", "medium", "hard"] = "medium"
    source_urls: list[str] = Field(default_factory=list, max_length=10)


@router.post("/api/tests/{test_id}/questions")
def add_question(test_id: int, body: QuestionIn, session: DB) -> dict:
    return _run(tg.add_question, session, test_id, body.model_dump())


@router.patch("/api/tests/{test_id}/questions/{question_id}")
def patch_question(test_id: int, question_id: str, body: QuestionPatch, session: DB) -> dict:
    return _run(tg.update_question, session, test_id, question_id, body.model_dump())


@router.get("/api/tests/{test_id}/results")
def results(test_id: int, session: DB) -> dict:
    return _run(tg.results, session, test_id)


@router.get("/api/tests/{test_id}/export.csv", response_class=PlainTextResponse)
def export(test_id: int, session: DB) -> PlainTextResponse:
    text = _run(tg.export_csv, session, test_id)
    return PlainTextResponse("﻿" + text, media_type="text/csv; charset=utf-8",
                             headers={"Content-Disposition": f'attachment; filename="test-{test_id}-results.csv"'})


# ------------------------------------------------------------------------------------------------ attempts


class AttemptIn(BaseModel):
    participant: str = Field(min_length=1, max_length=255)
    method: Literal["baseline", "tool"]  # baseline: the original tools only; tool: this app beside the questions


@router.post("/api/tests/{test_id}/attempts")
def create_attempt(test_id: int, body: AttemptIn, session: DB) -> dict:
    attempt = _run(tg.create_attempt, session, test_id, **body.model_dump())
    return {**tg.attempt_row(session, attempt), "url": f"/tests/take/{attempt.id}"}


@router.get("/api/attempts/{attempt_id}")
def get_attempt(attempt_id: int, session: DB) -> dict:
    data = tg.paper(session, _run(tg.get_attempt, session, attempt_id))
    settings = get_settings()
    data["links"] = {"github_repo": gh.configured_repo(settings) or "",
                     "discord_guild_id": settings.discord_guild_id or ""}
    return data


@router.post("/api/attempts/{attempt_id}/start")
def start(attempt_id: int, session: DB) -> dict:
    return tg.paper(session, _run(tg.start_attempt, session, attempt_id))


class AnswerIn(BaseModel):
    question_id: str
    choice: list[int] = Field(default_factory=list, max_length=6)  # chosen options; empty clears the answer
    dont_know: bool = False  # "I don't know" (overrides choice)


@router.post("/api/attempts/{attempt_id}/answer")
def answer(attempt_id: int, body: AnswerIn, session: DB) -> dict:
    choice = tg.DONT_KNOW if body.dont_know else body.choice
    attempt = _run(tg.record_answer, session, attempt_id, body.question_id, choice)
    return {"ok": True, "answered": len(attempt.answers or {})}


class AskedIn(BaseModel):
    question_id: str
    asked: bool  # the participant asked a senior (or anyone who knows the project) about this question


@router.post("/api/attempts/{attempt_id}/asked")
def asked(attempt_id: int, body: AskedIn, session: DB) -> dict:
    attempt = _run(tg.record_asked, session, attempt_id, body.question_id, body.asked)
    return {"ok": True, "asked": len(attempt.asked or [])}


class SubmitIn(BaseModel):
    confidence: int | None = Field(default=None, ge=1, le=5)


@router.post("/api/attempts/{attempt_id}/submit")
def submit(attempt_id: int, body: SubmitIn, session: DB) -> dict:
    return tg.paper(session, _run(tg.submit_attempt, session, attempt_id, body.confidence))


@router.post("/api/attempts/{attempt_id}/abort")
def abort(attempt_id: int, session: DB) -> dict:
    """Stop the test at once and discard the attempt, so it is not counted in the results."""
    _run(tg.abort_attempt, session, attempt_id)
    return {"ok": True}

