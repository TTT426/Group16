"""Only the latest import of each connected tool is kept: re-importing, disconnecting or switching to another repo,
Discord server or Notion connection deletes the outdated documents, and start-up prunes what is left over."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app import discord_account as discord
from app import github_account as gh
from app.api import connect_discord, connect_notion, hub
from app.config import Settings
from app.connectors.base import ConnectorError, NormalizedDocument
from app.connectors.scenario import DISCORD_GUILD_ID, GITHUB_REPO_URL, NOTION_URL
from app.db.models import Chunk, Document
from app.db.session import get_session
from app.embeddings.hashing import HashingEmbedder
from app.ingest.pipeline import ingest_documents, prune_unconnected, replace_source
from app.main import app

EMBEDDER = HashingEmbedder()


def doc(source, external_id, url, text="內容 " * 20):
    return NormalizedDocument(source=source, external_id=external_id, url=url, title=external_id, text=text)


def seed(session):
    """Team data from two repos, Notion, two Discord servers, the practice scenario and a confirmed decision."""
    ingest_documents(session, [
        doc("github", "team/app#1", "https://github.com/team/app/issues/1"),
        doc("github", "team/app#2", "https://github.com/team/app/issues/2"),
        doc("github", "old/repo#1", "https://github.com/old/repo/issues/1"),
        doc("notion", "page-a", "https://www.notion.so/team/page-a"),
        doc("discord", "thread:1", "https://discord.com/channels/555/1"),
        doc("discord", "thread:9", "https://discord.com/channels/999/9"),
        doc("github", "example/shoplite#1", f"{GITHUB_REPO_URL}/issues/1"),
        doc("notion", "shoplite-page", f"{NOTION_URL}/page-1"),
        doc("discord", "thread:100", f"https://discord.com/channels/{DISCORD_GUILD_ID}/100"),
        doc("decision", "decision:1", "http://127.0.0.1:8001/decisions#1"),
    ], EMBEDDER)


def ids(session, source=None):
    query = select(Document.external_id)
    if source:
        query = query.where(Document.source == source)
    return set(session.scalars(query))


def test_reimport_keeps_only_what_the_latest_import_returned(db_session):
    seed(db_session)
    stats = replace_source(db_session, "github", [
        doc("github", "team/app#1", "https://github.com/team/app/issues/1", "更新後的內容 " * 10),
        doc("github", "team/app#3", "https://github.com/team/app/issues/3"),
    ], EMBEDDER)
    # Issue #2 is gone from the repo, old/repo is another repo, and the practice scenario is not the team's data.
    assert ids(db_session, "github") == {"team/app#1", "team/app#3"}
    assert stats.as_dict()["removed"] == 5  # old/repo#1, team/app#2 and the 3 scenario documents
    # Other tools' own data and decisions are untouched.
    assert ids(db_session, "notion") == {"page-a"} and ids(db_session, "discord") == {"thread:1", "thread:9"}
    assert ids(db_session, "decision") == {"decision:1"}
    orphans = db_session.scalar(select(func.count()).select_from(Chunk)
                                .where(~Chunk.document_id.in_(select(Document.id))))
    assert orphans == 0


def test_a_failed_import_deletes_nothing(db_session):
    seed(db_session)
    before = ids(db_session)

    def broken():
        yield doc("github", "team/app#1", "https://github.com/team/app/issues/1")
        raise ConnectorError("github: rate limited")

    with pytest.raises(ConnectorError):
        replace_source(db_session, "github", broken(), EMBEDDER)
    db_session.rollback()  # what the import routes do
    assert ids(db_session) == before


def test_prune_on_start(db_session):
    seed(db_session)
    # Nothing connected: only the practice scenario (and decisions) stay, so a new user can still try the app.
    nothing = Settings(_env_file=None)
    prune_unconnected(db_session, nothing)
    assert ids(db_session) == {"example/shoplite#1", "shoplite-page", "thread:100", "decision:1"}

    db_session.query(Document).delete()
    db_session.commit()
    seed(db_session)
    # GitHub team/app and Discord server 555 connected, Notion disconnected.
    removed = prune_unconnected(db_session, Settings(_env_file=None, github_repo="Team/App", discord_bot_token="b",
                                                     discord_guild_id="555"))
    assert ids(db_session) == {"team/app#1", "team/app#2", "thread:1", "decision:1"} and removed == 6

    # The seeded evaluation workspace (SEED_*) counts as connected too.
    ingest_documents(db_session, [doc("github", "me/seed#1", "https://github.com/me/seed/issues/1")], EMBEDDER)
    prune_unconnected(db_session, Settings(_env_file=None, github_repo="team/app", seed_github_repo="me/seed"))
    assert ids(db_session, "github") == {"team/app#1", "team/app#2", "me/seed#1"}


@pytest.fixture
def client(monkeypatch, db_session):
    saved: list[dict] = []
    for module in (hub, connect_notion, connect_discord):
        monkeypatch.setattr(module, "update_env", saved.append)
    app.dependency_overrides[get_session] = lambda: db_session
    seed(db_session)
    yield TestClient(app), saved
    app.dependency_overrides.pop(get_session, None)


def test_disconnect_deletes_that_tools_data(client, db_session, monkeypatch):
    c, saved = client
    monkeypatch.setattr(connect_discord, "get_settings", lambda: Settings(_env_file=None))
    assert c.post("/api/discord/disconnect").json() == {"ok": True, "removed": 3}  # incl. the scenario's thread
    assert ids(db_session, "discord") == set()
    assert c.post("/api/notion/disconnect").json()["removed"] == 2
    assert c.post("/api/github/disconnect").json()["removed"] == 4
    assert ids(db_session) == {"decision:1"}
    assert {"DISCORD_BOT_TOKEN": "", "DISCORD_GUILD_ID": ""} in saved


def test_switching_repo_server_or_connection_deletes_the_old_data(client, db_session, monkeypatch):
    c, _ = client
    monkeypatch.setattr(gh, "check_repo", lambda repo, token: {"full_name": "team/app", "private": False, "url": ""})
    # The same repo again keeps its documents.
    monkeypatch.setattr(hub, "get_settings", lambda: Settings(_env_file=None, github_repo="team/app"))
    assert c.post("/api/github/repo", json={"repo": "team/app"}).json()["removed"] == 0
    assert "old/repo#1" in ids(db_session, "github")
    # Another repo: everything from GitHub and the practice scenario goes until the new repo is imported.
    monkeypatch.setattr(hub, "get_settings", lambda: Settings(_env_file=None, github_repo="old/repo"))
    assert c.post("/api/github/repo", json={"repo": "team/app"}).json()["removed"] == 6
    assert ids(db_session, "github") == set() and "thread:100" not in ids(db_session, "discord")

    # Discord: choosing another server drops the old server's messages.
    monkeypatch.setattr(connect_discord, "get_settings",
                        lambda: Settings(_env_file=None, discord_bot_token="b", discord_guild_id="999"))
    monkeypatch.setattr(discord, "check", lambda token, client=None: {"bot": {}, "guilds": [{"id": "555"}]})
    assert c.post("/api/discord/guild", json={"guild_id": "555"}).status_code == 200
    assert ids(db_session, "discord") == set()

    # Notion: saving the same token keeps the pages, another token drops them.
    monkeypatch.setattr(connect_notion, "get_settings", lambda: Settings(_env_file=None, notion_token="same"))
    monkeypatch.setattr(connect_notion.notion, "check", lambda token, client=None: {"bot": {}, "pages": []})
    c.post("/api/notion/token", json={"token": "same"})
    assert ids(db_session, "notion") == {"page-a"}
    c.post("/api/notion/token", json={"token": "other"})
    assert ids(db_session, "notion") == set()
    assert ids(db_session) == {"decision:1"}
