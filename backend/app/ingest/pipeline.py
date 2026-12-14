"""Store normalized documents: upsert by (source, external_id), re-chunk and re-embed.

An import from a connected tool *replaces* that tool's data (`replace_source`): whatever the latest import did not
return (a deleted issue, a page no longer shared, another repo or Discord server, the practice scenario) is deleted,
so answers, search and tests only use the latest data of the sources that are connected now. `prune_unconnected`
applies the same rule to data left from sources that were disconnected or switched.
"""

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field

from sqlalchemy import delete, or_, select, update
from sqlalchemy.orm import Session

from ..config import Settings
from ..connectors.base import NormalizedDocument
from ..connectors.scenario import DISCORD_GUILD_ID, GITHUB_REPO_URL, NOTION_URL
from ..db.models import Chunk, Document
from ..embeddings.base import Embedder
from .chunker import chunk_document


@dataclass
class IngestStats:
    documents: int = 0
    chunks: int = 0
    by_source: Counter = field(default_factory=Counter)
    removed: int = 0  # outdated documents deleted by replace_source
    external_ids: set = field(default_factory=set, repr=False)  # (source, external_id) of this import

    def as_dict(self) -> dict:
        return {"documents": self.documents, "chunks": self.chunks, "by_source": dict(self.by_source),
                "removed": self.removed}


def ingest_documents(
    session: Session, docs: Iterable[NormalizedDocument], embedder: Embedder, *, max_chars: int = 1200,
    commit: bool = True,
) -> IngestStats:
    stats = IngestStats()
    for doc in docs:
        row = session.scalar(
            select(Document).where(Document.source == doc.source, Document.external_id == doc.external_id)
        )
        if row is None:
            row = Document(source=doc.source, external_id=doc.external_id)
            session.add(row)
        row.url = doc.url
        row.title = doc.title
        row.author = doc.author
        row.created_at = doc.created_at
        row.raw_json = doc.raw

        texts = chunk_document(doc, max_chars=max_chars)
        vectors = embedder.embed(texts)
        pairs = zip(texts, vectors, strict=True)
        row.chunks = [
            Chunk(ordinal=i, text=t, embedding=v, embedding_model=embedder.model_id)
            for i, (t, v) in enumerate(pairs)
        ]

        stats.documents += 1
        stats.chunks += len(texts)
        stats.by_source[doc.source] += 1
        stats.external_ids.add((doc.source, doc.external_id))
    if commit:
        session.commit()
    return stats


SCENARIO_SOURCES = ("github", "notion", "discord")  # the tools a connector imports (not decisions)
SCENARIO_PREFIXES = (GITHUB_REPO_URL + "/", NOTION_URL + "/", f"https://discord.com/channels/{DISCORD_GUILD_ID}/")


def is_scenario(url: str | None) -> bool:
    return any((url or "").startswith(p) for p in SCENARIO_PREFIXES)


def delete_documents(session: Session, ids: list[int]) -> int:
    """Delete documents with their chunks (no commit)."""
    for start in range(0, len(ids), 500):
        batch = ids[start : start + 500]
        session.execute(update(Document).where(Document.parent_id.in_(batch)).values(parent_id=None))
        session.execute(delete(Chunk).where(Chunk.document_id.in_(batch)))
        session.execute(delete(Document).where(Document.id.in_(batch)))
    session.expire_all()
    return len(ids)


def delete_source(session: Session, source: str, *, commit: bool = True) -> int:
    """Delete everything imported from one tool (it was disconnected, or another repo / server / token chosen)."""
    removed = delete_documents(session, list(session.scalars(select(Document.id).where(Document.source == source))))
    if commit:
        session.commit()
    return removed


def delete_scenario(session: Session, *, commit: bool = True) -> int:
    """Delete the practice scenario: once a real tool is connected it would mix a made-up project into answers."""
    rows = session.execute(select(Document.id, Document.url).where(Document.source.in_(SCENARIO_SOURCES))).all()
    removed = delete_documents(session, [i for i, url in rows if is_scenario(url)])
    if commit:
        session.commit()
    return removed


def replace_source(
    session: Session, source: str, docs: Iterable[NormalizedDocument], embedder: Embedder, *, max_chars: int = 1200
) -> IngestStats:
    """Import one tool and keep only what this import returned: older documents of that tool are deleted, and so
    is the practice scenario. Nothing is deleted if the import fails part-way (the caller rolls back)."""
    stats = ingest_documents(session, docs, embedder, max_chars=max_chars, commit=False)
    keep = {external_id for src, external_id in stats.external_ids if src == source}
    rows = session.execute(select(Document.id, Document.source, Document.external_id, Document.url)
                           .where(Document.source.in_(SCENARIO_SOURCES))).all()
    stale = [i for i, src, external_id, url in rows
             if is_scenario(url) or (src == source and external_id not in keep)]
    stats.removed = delete_documents(session, stale)
    session.commit()
    return stats


def connected_prefixes(settings: Settings) -> dict[str, list[str] | None]:
    """The tools connected now, each with the URL prefixes of its documents (None: any document of that tool).
    The seeded evaluation workspace (SEED_* settings, imported with `ingest.py --seed-workspace`) counts too."""
    from ..github_account import configured_repo

    out: dict[str, list[str] | None] = {}
    repos = [r for r in (configured_repo(settings), settings.seed_github_repo.strip()) if "/" in r]
    if repos:
        out["github"] = [f"https://github.com/{r}/".lower() for r in repos]
    if settings.notion_token or settings.seed_notion_token:
        out["notion"] = None
    guilds = [g for g in (settings.discord_guild_id if settings.discord_bot_token else "",
                          settings.seed_discord_guild_id.strip()) if g]
    if guilds:
        out["discord"] = [f"https://discord.com/channels/{g}/" for g in guilds]
    return out


def prune_unconnected(session: Session, settings: Settings) -> int:
    """Delete documents of tools that are not connected now, of another repo or Discord server than the connected
    one, and the practice scenario once any tool is connected. With nothing connected, only the practice scenario
    is kept (it is the data a new user tries the app with). Run on start."""
    connected = connected_prefixes(settings)
    stale = []
    for doc_id, source, url in session.execute(select(Document.id, Document.source, Document.url)
                                               .where(Document.source.in_(SCENARIO_SOURCES))):
        if is_scenario(url):
            if connected:
                stale.append(doc_id)
        elif source not in connected:
            stale.append(doc_id)
        elif connected[source] and not (url or "").lower().startswith(tuple(connected[source])):
            stale.append(doc_id)
    removed = delete_documents(session, stale)
    session.commit()
    return removed


def reembed_stale(session: Session, embedder: Embedder, *, batch_size: int = 64) -> int:
    """Re-embed chunks made with a different (or no) model, e.g. after installing fastembed. Returns the count."""
    stale = session.scalars(
        select(Chunk).where(or_(Chunk.embedding_model.is_(None), Chunk.embedding_model != embedder.model_id))
    ).all()
    for start in range(0, len(stale), batch_size):
        batch = stale[start : start + batch_size]
        for chunk, vector in zip(batch, embedder.embed([c.text for c in batch]), strict=True):
            chunk.embedding = vector
            chunk.embedding_model = embedder.model_id
    session.commit()
    return len(stale)
