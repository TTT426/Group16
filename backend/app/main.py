"""FastAPI entry point:  uvicorn app.main:app --app-dir backend   (or just run start.bat / start.sh)

Pages:  /  (ask / search)   /tests  (generated tests: the evaluation)   /connect  (connect the team's tools)
        /docs  (API)
        Hidden unless SHOW_LEGACY_PAGES=true:  /observer  (timed evaluation sessions)   /decisions  (decision log)
"""

import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

import yaml
from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .api import (
    ask,
    connect_discord,
    connect_llm,
    connect_notion,
    decisions,
    evaluation,
    hub,
    ingest,
    search,
    test_lock,
    tests,
)
from .config import REPO_ROOT, get_settings
from .db.models import Document
from .db.session import get_session, get_session_factory, init_db
from .embeddings.factory import get_embedder
from .ingest.pipeline import prune_unconnected
from .llm import catalog as llm_catalog
from .qa.service import MODES

WEB_DIR = Path(__file__).parent / "web"
SCENARIO_DIR = REPO_ROOT / "scripts" / "seed_workspace"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()  # create tables / add new columns on start
    with get_session_factory()() as session:  # drop data of tools that were disconnected or switched meanwhile
        removed = prune_unconnected(session, get_settings())
    if removed:
        logging.getLogger("uvicorn.error").info("Removed %d documents of tools that are no longer connected.", removed)
    yield


# While a participant takes a test, every other page and API is locked (api/test_lock.py).
app = FastAPI(title="Group16 Context Engine", version="0.2.0", lifespan=lifespan,
              dependencies=[Depends(test_lock.test_lock)])
app.add_exception_handler(test_lock.TestLocked, test_lock.locked_response)
app.include_router(search.router)
app.include_router(ask.router)
app.include_router(ingest.router)
app.include_router(evaluation.router)
app.include_router(decisions.router)
app.include_router(hub.router)  # /connect: connect GitHub / Notion / Discord and import, choose the AI model
app.include_router(connect_notion.router)
app.include_router(connect_discord.router)
app.include_router(connect_llm.router)
app.include_router(tests.router)  # /tests: AI-generated standardized tests (score-based evaluation)
app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")


def _page(name: str) -> FileResponse:
    return FileResponse(WEB_DIR / name, headers={"Cache-Control": "no-cache"})


def _legacy_page(name: str) -> FileResponse:
    """Pages hidden for now (code kept): served only with SHOW_LEGACY_PAGES=true."""
    if not get_settings().show_legacy_pages:
        raise HTTPException(404, "This page is turned off (set SHOW_LEGACY_PAGES=true in .env to turn it on).")
    return _page(name)


@app.get("/", include_in_schema=False)
def index_page() -> FileResponse:
    return _page("index.html")


@app.get("/observer", include_in_schema=False)
def observer_page() -> FileResponse:
    return _legacy_page("observer.html")


@app.get("/decisions", include_in_schema=False)
def decisions_page() -> FileResponse:
    return _legacy_page("decisions.html")


@app.get("/health")
def health() -> dict:
    settings = get_settings()
    return {"status": "ok", "llm_provider": settings.llm_provider, "embedding_model": get_embedder().model_id}


@app.get("/api/config")
def config(session: Annotated[Session, Depends(get_session)]) -> dict:
    settings = get_settings()
    counts = session.execute(select(Document.source, func.count(Document.id)).group_by(Document.source))
    documents = dict(counts.all())
    scenarios = []
    for path in sorted(SCENARIO_DIR.glob("scenario_*.yaml")):
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        scenarios.append({"id": data["id"], "task": data["task"].strip()})
    llm = llm_catalog.current(settings)
    return {
        "llm_provider": settings.llm_provider,
        "llm_model": settings.llm_model or "(default)",
        "llm_label": llm["label"],
        "llm_problem": llm["problem"],  # the chosen provider is not set up (see llm/catalog.setup_problem)
        "qa_mode": settings.qa_mode,
        "qa_modes": list(MODES),
        "show_legacy_pages": settings.show_legacy_pages,
        "embedding_model": get_embedder().model_id,
        "documents": documents,
        "scenarios": scenarios,
    }
