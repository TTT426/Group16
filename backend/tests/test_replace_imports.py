"""Only the latest import of each connected tool is kept: a re-import deletes the documents it did not return."""

import pytest
from sqlalchemy import func, select

from app.connectors.base import ConnectorError, NormalizedDocument
from app.connectors.scenario import DISCORD_GUILD_ID, GITHUB_REPO_URL, NOTION_URL
from app.db.models import Chunk, Document
from app.embeddings.hashing import HashingEmbedder
from app.ingest.pipeline import ingest_documents, replace_source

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
