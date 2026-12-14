"""Generated standardized tests: the score-based evaluation (see docs/TEST_EVALUATION.md).

1. `generate_test` asks the LLM for questions grounded in the documents of the sources that are connected now and
   ticked by the facilitator (GitHub, Notion, Discord). There are two question types: true / false (one statement)
   and multiple selection (4-6 options, one or more of them correct: "select all that apply"). Every question
   cites the documents that hold its answer. A test also has a time limit.
2. A team member who knows the project reviews the questions (edit, disable, add) on /tests.
3. Every participant takes the same test, either with the tool (`tool`: AI answers and integrated search beside the
   questions) or without it (`baseline`: only the original GitHub / Notion / Discord). The two groups are compared.
   An attempt also creates an observation session (EvalSession), so a tool participant's questions, searches and
   opened sources are logged through the existing /ask, /search and /go. While an attempt runs, the rest of the
   app is locked (`active_attempts`, used by api/test_lock.py).
4. Every question also has a "I asked someone" tick (a senior or anyone who knows the project), counted per group
   and per question; scores are also reported without the questions people asked about.
   Every question also offers "I don't know". A question counts as correct only when the chosen options equal the
   key exactly; "I don't know" is never correct but is counted separately, because how often people cannot find
   an answer is itself a result. Scores are computed against the current key, so fixing a question re-grades.
5. A test can be exported to a file and imported on other computers, so several people take it at the same time;
   each computer's submitted results are exported in turn and merged into one data set (`import_results`).
"""

import asyncio
import csv
import io
import math
import random
import re
import socket
import statistics
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import Settings
from ..connectors.scenario import NOTION_URL as SCENARIO_NOTION_URL
from ..db.models import Document, EvalSession, Event, GeneratedTest, TestAttempt
from ..github_account import configured_repo
from ..llm.base import LLMError, LLMProvider
from ..llm.json_utils import extract_json_object
from ..qa.documents import FullDocument, load_documents
from .service import EvalError

METHODS = ("baseline", "tool")
SOURCES = ("github", "notion", "discord")
TYPES = ("true_false", "multi_select")
DONT_KNOW = -1  # stored instead of a list of chosen options
GEN_MIN_OPTIONS, MIN_OPTIONS, MAX_OPTIONS = 4, 3, 6  # multiple selection: generated 4-6; a reviewer may cut to 3
BATCH_SIZE = 5  # questions per LLM call
BATCH_CHARS = 24_000  # source text per LLM call
DOC_CHARS = 6_000  # longest excerpt of one document
MIN_DOC_CHARS = 120  # shorter documents rarely hold a testable fact
ANSWER_GRACE = timedelta(seconds=30)  # answers saved this long after the time limit still count (network delay)
LOCK_GRACE = timedelta(minutes=2)  # an attempt that was never submitted stops locking the app this long after time

LANGUAGES = {"zh-Hant": "Traditional Chinese (繁體中文, Taiwan)", "en": "English"}
TRUE_FALSE = {"zh-Hant": ["正確", "錯誤"], "en": ["True", "False"]}  # option 0 = the statement is true

QUESTIONS_SCHEMA = {
    "type": "object",
    "properties": {
        "questions": {"type": "array", "items": {
            "type": "object",
            "properties": {
                "type": {"type": "string", "enum": list(TYPES)},
                "question": {"type": "string"},
                "is_true": {"type": "boolean"},
                "options": {"type": "array", "items": {"type": "string"}},
                "correct": {"type": "array", "items": {"type": "integer"}},
                "explanation": {"type": "string"},
                "sources": {"type": "array", "items": {"type": "string"}},
                "difficulty": {"type": "string", "enum": ["easy", "medium", "hard"]},
            },
            "required": ["type", "question", "explanation", "sources", "difficulty"],
        }},
    },
    "required": ["questions"],
}

SYSTEM_PROMPT = """You write standardized tests that measure whether a newcomer to a software project can FIND
specific facts in the team's GitHub, Notion and Discord. You are given numbered documents ([D1], [D2], ...) from one
project. Write questions whose answers are stated in those documents. Use only these two question types:

- "true_false": "question" is ONE statement about the project; "is_true" says whether the documents support it.
  Make about half of the statements false. A false statement changes one specific detail (a name, number, reason,
  decision, date, PR or module) to another plausible value for THIS project, so it cannot be spotted without
  checking the documents. Never write a statement that is only half true or depends on interpretation.
- "multi_select": "question" asks which of the "options" are correct (select all that apply). Give 4 to 6 options;
  "correct" lists the indexes (0-based) of every correct option. At least one option must be correct and at least
  one wrong; vary how many are correct. Wrong options must be plausible for THIS project, not obviously silly.

Rules for every question:
1. The answer must be stated (or follow directly) from the cited documents. Never rely on general knowledge.
2. Ask about things a newcomer actually needs: who owns or decided something, why something was done, what the
   current status / agreed approach / deadline / requirement is, which PR or issue fixed something, what a value is.
3. The question must make sense on its own and have one unambiguous key. Name the feature or topic, but do not
   copy a long unique phrase from the document, so the question tests finding the information, not string matching.
4. Prefer questions that need two documents from DIFFERENT tools (e.g. reason in Discord + fix in a GitHub PR);
   cite every document needed in "sources" using the given ids (e.g. ["D2", "D5"]).
5. Mix difficulties: easy = one document, stated plainly; medium = needs some reading; hard = combines documents
   or needs the latest of several conflicting statements.
6. "explanation": one or two sentences saying where the answer is and what is wrong in the wrong parts.
7. Do not write two questions about the same fact.
{types}
Write the questions, options and explanations in {language}.
Output only one JSON object:
{{"questions": [
  {{"type": "true_false", "question": "...", "is_true": false, "explanation": "...", "sources": ["D1"],
    "difficulty": "easy | medium | hard"}},
  {{"type": "multi_select", "question": "...", "options": ["...", "...", "...", "..."], "correct": [0, 2],
    "explanation": "...", "sources": ["D2", "D4"], "difficulty": "easy | medium | hard"}}]}}"""

TYPE_NOTES = {
    ("true_false", "multi_select"): "8. Write about half true_false and half multi_select questions.\n",
    ("true_false",): "8. Write only true_false questions.\n",
    ("multi_select",): "8. Write only multi_select questions.\n",
}

RETRY_NOTE = "\n\n(Your previous reply was not valid JSON. Output only the JSON object.)"

DEDUPE_SYSTEM = """You check a test for repeated content. Two questions are duplicates when knowing the
answer to one gives away the answer to the other (the same fact, decision, cause or value, even if worded differently
or taken from different documents). Questions about different facts of the same topic are not duplicates.
Output only one JSON object: {"groups": [[1, 4], [2, 7, 9]]}: each group lists the numbers of questions that are
duplicates of each other. Leave out questions that have no duplicate; output {"groups": []} if there are none."""

DEDUPE_SCHEMA = {
    "type": "object",
    "properties": {"groups": {"type": "array", "items": {"type": "array", "items": {"type": "integer"}}}},
    "required": ["groups"],
}


class TestGenError(EvalError):
    __test__ = False


class NotFound(TestGenError):
    """Shown as HTTP 404."""


# ------------------------------------------------------------------------------------------------ documents


def connected_sources(settings: Settings) -> dict[str, str | None]:
    """The sources that are connected now, each with the URL prefix of its documents (None: any document of that
    source except the practice scenario). Documents of a source that was disconnected or switched (another repo or
    Discord server) are not used."""
    out: dict[str, str | None] = {}
    repo = configured_repo(settings)
    if repo:
        out["github"] = f"https://github.com/{repo}/"
    if settings.notion_token:
        out["notion"] = None
    if settings.discord_bot_token and settings.discord_guild_id:
        out["discord"] = f"https://discord.com/channels/{settings.discord_guild_id}/"
    return out


def _belongs(doc, prefix: str | None) -> bool:
    url = doc.url or ""
    if prefix is None:
        return not url.startswith(SCENARIO_NOTION_URL + "/")
    return url.startswith(prefix)


def available_documents(session: Session, connected: dict[str, str | None],
                        sources: list[str] | None = None) -> list[FullDocument]:
    """Documents of the chosen sources that are connected now, long enough to hold a testable fact."""
    chosen = {s: connected[s] for s in (sources or connected) if s in connected}
    return [d for d in load_documents(session)
            if d.source in chosen and _belongs(d, chosen[d.source]) and len(d.text) >= MIN_DOC_CHARS]


def source_overview(session: Session, connected: dict[str, str | None]) -> list[dict]:
    """For the create form: each connected source and how many of its imported documents a test can use."""
    counts = {s: 0 for s in connected}
    usable = {s: 0 for s in connected}
    for d in load_documents(session):
        if d.source in connected and _belongs(d, connected[d.source]):
            counts[d.source] += 1
            usable[d.source] += len(d.text) >= MIN_DOC_CHARS
    return [{"source": s, "documents": counts[s], "usable": usable[s]} for s in SOURCES if s in connected]


def _batches(docs: list[FullDocument], n_batches: int, rng: random.Random) -> list[list[FullDocument]]:
    """Give each LLM call its own mix of documents from every tool (round-robin), within BATCH_CHARS."""
    by_source: dict[str, list[FullDocument]] = {}
    for d in docs:
        by_source.setdefault(d.source, []).append(d)
    for group in by_source.values():
        rng.shuffle(group)
    order: list[FullDocument] = []
    while any(by_source.values()):
        for key in sorted(by_source):
            if by_source[key]:
                order.append(by_source[key].pop())
    batches: list[list[FullDocument]] = [[] for _ in range(n_batches)]
    sizes = [0] * n_batches
    i = 0
    for doc in order:  # deal documents out like cards until every batch is full
        for _ in range(n_batches):
            b = i % n_batches
            i += 1
            cost = min(len(doc.text), DOC_CHARS)
            if sizes[b] + cost <= BATCH_CHARS or not batches[b]:
                batches[b].append(doc)
                sizes[b] += cost
                break
        if all(s >= BATCH_CHARS * 0.9 for s in sizes):
            break
    return [b for b in batches if b]


def _documents_prompt(docs: list[FullDocument], count: int) -> str:
    blocks = []
    for i, d in enumerate(docs, 1):
        text = d.text if len(d.text) <= DOC_CHARS else d.text[:DOC_CHARS] + "\n…(truncated)"
        meta = f"{d.source} | {d.title}" + (f" | author: {d.author}" if d.author else "")
        if d.created_at:
            meta += f" | {d.created_at.date().isoformat()}"
        blocks.append(f"[D{i}] {meta}\n{text.strip()}")
    return "Documents:\n\n" + "\n\n".join(blocks) + f"\n\nWrite {count} questions."


# ------------------------------------------------------------------------------------------------ generation


def _norm(text: str) -> str:
    return re.sub(r"\W+", "", text.lower())


def _key_text(q: dict) -> str:
    return "; ".join(q["options"][i] for i in q["answer"])


def is_correct(q: dict, choice) -> bool:
    """Correct only when exactly the keyed options were chosen; "I don't know" and no answer are never correct."""
    return isinstance(choice, list) and sorted(choice) == sorted(q["answer"])


def _name_documents(text: str, docs: list[FullDocument]) -> str:
    """The model refers to documents by their prompt ids (D3); readers need the document's title instead."""
    def title(m: re.Match) -> str:
        i = int(m.group(1))
        return f"「{docs[i - 1].title}」" if 1 <= i <= len(docs) else m.group(0)
    return re.sub(r"\[?\bD(\d+)\b\]?", title, text)


def _validate(raw: dict, docs: list[FullDocument], rng: random.Random, language: str = "zh-Hant") -> list[dict]:
    out = []
    for item in raw.get("questions") or []:
        if not isinstance(item, dict):
            continue
        kind = item.get("type")
        question = str(item.get("question") or "").strip()
        if not question or kind not in TYPES:
            continue
        if kind == "true_false":
            if not isinstance(item.get("is_true"), bool):
                continue
            options, answer = list(TRUE_FALSE.get(language, TRUE_FALSE["en"])), [0 if item["is_true"] else 1]
        else:
            options = [str(o).strip() for o in (item.get("options") or []) if str(o).strip()]
            correct = item.get("correct")
            if not GEN_MIN_OPTIONS <= len(options) <= MAX_OPTIONS or len({_norm(o) for o in options}) != len(options):
                continue
            if not isinstance(correct, list) or not all(isinstance(i, int) and 0 <= i < len(options) for i in correct):
                continue
            correct = sorted(set(correct))
            if not 1 <= len(correct) < len(options):  # "all of them" or "none" is not a usable key
                continue
            # Shuffle so the keyed options are not always the first ones.
            keyed = {options[i] for i in correct}
            rng.shuffle(options)
            answer = [i for i, o in enumerate(options) if o in keyed]
        cited = []
        for sid in item.get("sources") or []:
            m = re.fullmatch(r"\[?D?(\d+)\]?", str(sid).strip(), flags=re.I)
            if m and 1 <= int(m.group(1)) <= len(docs):
                d = docs[int(m.group(1)) - 1]
                if all(c["document_id"] != d.id for c in cited):
                    cited.append({"document_id": d.id, "source": d.source, "title": d.title, "url": d.url})
        if not cited:  # an answer we cannot trace back to a document is not usable as an answer key
            continue
        difficulty = item.get("difficulty") if item.get("difficulty") in ("easy", "medium", "hard") else "medium"
        out.append({
            "type": kind, "question": question, "options": options, "answer": answer,
            "explanation": _name_documents(str(item.get("explanation") or "").strip(), docs), "sources": cited,
            "difficulty": difficulty, "cross_source": len({c["source"] for c in cited}) > 1, "enabled": True,
        })
    return out


async def _generate_batch(provider: LLMProvider, docs: list[FullDocument], count: int, language: str,
                          types: tuple[str, ...], rng: random.Random) -> tuple[list[dict], str, str, str | None]:
    system = SYSTEM_PROMPT.format(language=LANGUAGES.get(language, language), types=TYPE_NOTES[types])
    user = _documents_prompt(docs, count)
    error = None
    for attempt in range(2):
        try:
            result = await provider.generate(system, user + (RETRY_NOTE if attempt else ""), max_tokens=6000,
                                             json_schema=QUESTIONS_SCHEMA)
        except LLMError as exc:
            error = str(exc)
            if not exc.retryable:
                raise
            continue
        try:
            questions = _validate(extract_json_object(result.text), docs, rng, language)
            return [q for q in questions if q["type"] in types], result.provider, result.model, None
        except ValueError:
            error = "The model did not return valid JSON."
    return [], provider.name, "", error


async def _drop_same_fact(provider: LLMProvider, questions: list[dict]) -> tuple[list[dict], int, str | None]:
    """Keep one question per fact. Batches are written independently, so two of them can ask the same fact from
    different documents, which would count that fact twice and give away one answer through the other."""
    if len(questions) < 2:
        return questions, 0, None
    listed = "\n".join(f"{i}. {q['question']} (" + (f"options: {' / '.join(q['options'])}; " if
                                                      q["type"] == "multi_select" else "") + f"key: {_key_text(q)})"
                       for i, q in enumerate(questions, 1))
    try:
        result = await provider.generate(DEDUPE_SYSTEM, f"Questions:\n{listed}", max_tokens=1000,
                                         json_schema=DEDUPE_SCHEMA)
        groups = extract_json_object(result.text).get("groups") or []
    except (LLMError, ValueError) as exc:
        return questions, 0, f"Duplicate check skipped: {exc}"
    drop: set[int] = set()
    for group in groups:
        members = sorted({i - 1 for i in group if isinstance(i, int) and 1 <= i <= len(questions)})
        if len(members) > 1:  # keep a cross-tool question if there is one, else the first
            keep = next((i for i in members if questions[i]["cross_source"]), members[0])
            drop.update(i for i in members if i != keep)
    return [q for i, q in enumerate(questions) if i not in drop], len(drop), None


def _select(questions: list[dict], count: int, kinds: tuple[str, ...], rng: random.Random) -> list[dict]:
    """Keep `count` questions: cross-tool ones first, and with both types about half of each."""
    rng.shuffle(questions)
    questions.sort(key=lambda q: not q["cross_source"])
    if len(kinds) == 1:
        return questions[:count]
    by_type = {k: [q for q in questions if q["type"] == k] for k in kinds}
    picked = by_type["true_false"][: math.ceil(count / 2)]
    picked += by_type["multi_select"][: count - len(picked)]
    picked += [q for q in questions if q not in picked][: count - len(picked)]  # one type ran short
    return picked


def _select(questions: list[dict], count: int, kinds: tuple[str, ...], rng: random.Random) -> list[dict]:
    """Keep `count` questions: cross-tool ones first, and with both types about half of each."""
    rng.shuffle(questions)
    questions.sort(key=lambda q: not q["cross_source"])
    if len(kinds) == 1:
        return questions[:count]
    by_type = {k: [q for q in questions if q["type"] == k] for k in kinds}
    picked = by_type["true_false"][: math.ceil(count / 2)]
    picked += by_type["multi_select"][: count - len(picked)]
    picked += [q for q in questions if q not in picked][: count - len(picked)]  # one type ran short
    return picked


async def generate_test(session: Session, provider: LLMProvider, *, connected: dict[str, str | None], title: str,
                        count: int = 12, time_limit_min: int = 15, language: str = "zh-Hant",
                        sources: list[str] | None = None, types: list[str] | None = None,
                        seed: int | None = None) -> GeneratedTest:
    if not 2 <= count <= 60:
        raise TestGenError("Ask for between 2 and 60 questions.")
    if not 1 <= time_limit_min <= 180:
        raise TestGenError("The time limit must be between 1 and 180 minutes.")
    kinds = tuple(t for t in TYPES if t in (types or TYPES))
    if not kinds:
        raise TestGenError(f"Choose at least one question type: {', '.join(TYPES)}.")
    sources = [s for s in (sources or list(connected)) if s in connected]
    if not sources:
        raise TestGenError("None of the chosen sources is connected. Connect GitHub, Notion or Discord on /connect.")
    docs = available_documents(session, connected, sources)
    if not docs:
        raise TestGenError("The chosen sources have no imported documents yet. Import them on /connect first.")
    rng = random.Random(seed)
    n_batches = max(1, math.ceil(count * 1.5 / BATCH_SIZE))  # ask for ~50% extra: some get rejected or deduped
    batches = _batches(docs, n_batches, rng)
    per_batch = math.ceil(count * 1.5 / len(batches))
    results = await asyncio.gather(*(_generate_batch(provider, b, per_batch, language, kinds,
                                                     random.Random(rng.random())) for b in batches))
    questions, seen, errors = [], set(), []
    provider_name, model = provider.name, ""
    for qs, p_name, m, err in results:
        provider_name, model = p_name or provider_name, m or model
        if err:
            errors.append(err)
        for q in qs:
            key = _norm(q["question"])
            if key not in seen:
                seen.add(key)
                questions.append(q)
    if not questions:
        raise TestGenError("The model produced no usable questions. " + (errors[0] if errors else ""))
    questions, duplicates, dedupe_error = await _drop_same_fact(provider, questions)
    if dedupe_error:
        errors.append(dedupe_error)
    questions = _select(questions, count, kinds, rng)
    order = {"easy": 0, "medium": 1, "hard": 2}
    questions.sort(key=lambda q: order[q["difficulty"]])
    for i, q in enumerate(questions, 1):
        q["id"] = f"q{i}"
    test = GeneratedTest(
        uid=str(uuid.uuid4()), title=title.strip() or f"Test {datetime.now(UTC):%Y-%m-%d %H:%M}", language=language,
        provider=provider_name, model=model or None, time_limit_min=time_limit_min, questions=questions,
        settings_json={"sources": sources, "types": list(kinds), "documents_available": len(docs),
                       "requested": count, "duplicates_removed": duplicates, "warnings": errors},
    )
    session.add(test)
    session.commit()
    return test


# ------------------------------------------------------------------------------------------------ editing


def get_test(session: Session, test_id: int) -> GeneratedTest:
    test = session.get(GeneratedTest, test_id)
    if test is None:
        raise NotFound(f"Test {test_id} not found.")
    return test


def _clean_options(options) -> list[str]:
    options = [str(o).strip() for o in options or []]
    if not MIN_OPTIONS <= len(options) <= MAX_OPTIONS or not all(options):
        raise TestGenError(f"A multiple-selection question needs {MIN_OPTIONS}-{MAX_OPTIONS} non-empty options.")
    if len({_norm(o) for o in options}) != len(options):
        raise TestGenError("The options must be different.")
    return options


def _clean_answer(answer, n_options: int, kind: str) -> list[int]:
    if isinstance(answer, int):
        answer = [answer]
    if not isinstance(answer, list) or not all(isinstance(i, int) and 0 <= i < n_options for i in answer):
        raise TestGenError("The key must list option numbers of this question.")
    answer = sorted(set(answer))
    if kind == "true_false" and len(answer) != 1:
        raise TestGenError("A true / false question has exactly one key: true or false.")
    if kind == "multi_select" and not 1 <= len(answer) < n_options:
        raise TestGenError("Mark at least one option as correct and leave at least one wrong.")
    return answer


def _source_from_url(session: Session, url: str) -> dict:
    doc = session.scalar(select(Document).where(Document.url == url))
    if doc is not None:
        return {"document_id": doc.id, "source": doc.source, "title": doc.title, "url": doc.url}
    host = next((s for s in SOURCES if s in url), "other")
    return {"document_id": None, "source": host, "title": url, "url": url}


def add_question(session: Session, test_id: int, data: dict) -> dict:
    """A question written by the reviewer (e.g. a fact the generator missed). Same format as generated ones."""
    test = get_test(session, test_id)
    kind = data.get("type")
    if kind not in TYPES:
        raise TestGenError(f"The type must be one of {', '.join(TYPES)}.")
    question = str(data.get("question") or "").strip()
    if not question:
        raise TestGenError("The question cannot be empty.")
    if kind == "true_false":
        options = list(TRUE_FALSE.get(test.language or "", TRUE_FALSE["en"]))
    else:
        options = _clean_options(data.get("options"))
    answer = _clean_answer(data.get("answer"), len(options), kind)
    difficulty = data.get("difficulty") if data.get("difficulty") in ("easy", "medium", "hard") else "medium"
    sources = [_source_from_url(session, u.strip()) for u in data.get("source_urls") or [] if u and u.strip()]
    numbers = [int(q["id"][1:]) for q in test.questions if re.fullmatch(r"q\d+", q["id"])]
    q = {"id": f"q{max(numbers, default=0) + 1}", "type": kind, "question": question, "options": options,
         "answer": answer, "explanation": str(data.get("explanation") or "").strip(), "sources": sources,
         "difficulty": difficulty, "cross_source": len({s["source"] for s in sources}) > 1, "enabled": True,
         "manual": True}
    test.questions = [*test.questions, q]
    session.commit()
    return q


def update_question(session: Session, test_id: int, question_id: str, changes: dict) -> dict:
    test = get_test(session, test_id)
    questions = [dict(q) for q in test.questions]
    for q in questions:
        if q["id"] != question_id:
            continue
        if changes.get("options") is not None:
            if q["type"] == "true_false":
                raise TestGenError("The options of a true / false question cannot be changed.")
            options = _clean_options(changes["options"])
            if changes.get("answer") is None and any(i >= len(options) for i in q["answer"]):
                raise TestGenError("The key points at an option that was removed: set the key too.")
            q["options"] = options
        if changes.get("answer") is not None:
            q["answer"] = _clean_answer(changes["answer"], len(q["options"]), q["type"])
        if changes.get("question") is not None:
            if not str(changes["question"]).strip():
                raise TestGenError("The question cannot be empty.")
            q["question"] = str(changes["question"]).strip()
        if changes.get("explanation") is not None:
            q["explanation"] = str(changes["explanation"]).strip()
        if changes.get("enabled") is not None:
            q["enabled"] = bool(changes["enabled"])
        test.questions = questions  # reassign so SQLAlchemy sees the JSON change
        session.commit()
        return q
    raise NotFound(f"Question {question_id} not found.")


def delete_test(session: Session, test_id: int) -> None:
    test = get_test(session, test_id)
    for attempt in session.scalars(select(TestAttempt).where(TestAttempt.test_id == test_id)):
        session.delete(attempt)
    session.flush()  # attempts first: their rows reference the test
    session.delete(test)
    session.commit()


def questions_for(test: GeneratedTest) -> list[dict]:
    return [q for q in test.questions if q.get("enabled", True)]


def public_test(test: GeneratedTest, with_key: bool = True) -> dict:
    out = {"id": test.id, "title": test.title, "language": test.language, "provider": test.provider,
           "model": test.model, "time_limit_min": test.time_limit_min, "settings": test.settings_json or {},
           "created_at": test.created_at.isoformat() if test.created_at else None,
           "question_count": len(questions_for(test))}
    if with_key:
        out["questions"] = test.questions
    return out


# ------------------------------------------------------------------------------------------------ attempts


def create_attempt(session: Session, test_id: int, *, participant: str, method: str) -> TestAttempt:
    test = get_test(session, test_id)
    if method not in METHODS:
        raise TestGenError(f"Method must be one of {METHODS}.")
    if not questions_for(test):
        raise TestGenError("This test has no enabled questions.")
    participant = participant.strip()
    if not participant:
        raise TestGenError("Enter the participant's name or code.")
    # The observation session makes /ask, /search and /go log this participant's activity (see api/ask.py).
    # mode None: a tool participant may use both AI answers and integrated search.
    obs = EvalSession(pair_id=f"T{test_id}", participant=participant, role="newcomer",
                      round="tool" if method == "tool" else "baseline", mode=None, scenario=f"test-{test_id}")
    session.add(obs)
    session.flush()
    attempt = TestAttempt(test_id=test_id, uid=str(uuid.uuid4()), participant=participant, method=method,
                          eval_session_id=obs.id, answers={})
    session.add(attempt)
    session.commit()
    return attempt


def get_attempt(session: Session, attempt_id: int) -> TestAttempt:
    attempt = session.get(TestAttempt, attempt_id)
    if attempt is None:
        raise NotFound(f"Attempt {attempt_id} not found.")
    return attempt


def start_attempt(session: Session, attempt_id: int) -> TestAttempt:
    attempt = get_attempt(session, attempt_id)
    if attempt.submitted_at:
        raise TestGenError("This attempt was already submitted.")
    if attempt.started_at is None:
        now = datetime.now(UTC)
        attempt.started_at = now
        obs = session.get(EvalSession, attempt.eval_session_id) if attempt.eval_session_id else None
        if obs:
            obs.started_at = now
            session.add(Event(session_id=obs.id, type="start", payload={"test_attempt": attempt.id}))
        session.commit()
    return attempt


def deadline(attempt: TestAttempt, test: GeneratedTest) -> datetime | None:
    if not attempt.started_at or not test.time_limit_min:
        return None
    return _aware(attempt.started_at) + timedelta(minutes=test.time_limit_min)


def active_attempts(session: Session) -> list[TestAttempt]:
    """Attempts that are running now: started, not submitted, and not long past their time limit."""
    now = datetime.now(UTC)
    out = []
    for attempt in session.scalars(select(TestAttempt).where(TestAttempt.started_at.is_not(None),
                                                             TestAttempt.submitted_at.is_(None))):
        test = session.get(GeneratedTest, attempt.test_id)
        end = deadline(attempt, test) if test else None
        if end is None or now < end + LOCK_GRACE:
            out.append(attempt)
    return out


def record_answer(session: Session, attempt_id: int, question_id: str, choice: list[int] | int) -> TestAttempt:
    """`choice` is the list of chosen options, DONT_KNOW, or an empty list to clear the answer."""
    attempt = get_attempt(session, attempt_id)
    if attempt.started_at is None:
        raise TestGenError("Start the test first.")
    if attempt.submitted_at:
        raise TestGenError("This attempt was already submitted.")
    test = get_test(session, attempt.test_id)
    end = deadline(attempt, test)
    if end and datetime.now(UTC) > end + ANSWER_GRACE:
        raise TestGenError("The time is up: submit the test.")
    q = next((q for q in questions_for(test) if q["id"] == question_id), None)
    if q is None:
        raise TestGenError("This question is not part of the test.")
    if choice != DONT_KNOW:
        if not isinstance(choice, list) or not all(isinstance(i, int) and 0 <= i < len(q["options"]) for i in choice):
            raise TestGenError("Invalid choice.")
        choice = sorted(set(choice))
        if q["type"] == "true_false" and len(choice) > 1:
            raise TestGenError("Choose true or false, not both.")
    answers = dict(attempt.answers or {})
    if choice == []:
        answers.pop(question_id, None)
    else:
        answers[question_id] = {"choice": choice, "t": round(_elapsed(attempt), 1)}
    attempt.answers = answers
    session.commit()
    return attempt


def record_asked(session: Session, attempt_id: int, question_id: str, asked: bool) -> TestAttempt:
    """The participant ticks that they asked a senior (or anyone who knows the project) about this question."""
    attempt = get_attempt(session, attempt_id)
    if attempt.started_at is None:
        raise TestGenError("Start the test first.")
    if attempt.submitted_at:
        raise TestGenError("This attempt was already submitted.")
    test = get_test(session, attempt.test_id)
    end = deadline(attempt, test)
    if end and datetime.now(UTC) > end + ANSWER_GRACE:
        raise TestGenError("The time is up: submit the test.")
    if not any(q["id"] == question_id for q in questions_for(test)):
        raise TestGenError("This question is not part of the test.")
    ids = set(attempt.asked or [])
    if asked:
        ids.add(question_id)
    else:
        ids.discard(question_id)
    attempt.asked = sorted(ids, key=lambda x: (len(x), x))
    session.commit()
    return attempt


def submit_attempt(session: Session, attempt_id: int, confidence: int | None = None) -> TestAttempt:
    attempt = get_attempt(session, attempt_id)
    if attempt.started_at is None:
        raise TestGenError("Start the test first.")
    if attempt.submitted_at is None:
        attempt.submitted_at = datetime.now(UTC)
    if confidence is not None:
        attempt.confidence = max(1, min(5, int(confidence)))
    obs = session.get(EvalSession, attempt.eval_session_id) if attempt.eval_session_id else None
    if obs:
        obs.ended_at = attempt.submitted_at
        obs.score = grade(get_test(session, attempt.test_id), attempt)["percent"]
        session.add(Event(session_id=obs.id, type="end", payload={"test_attempt": attempt.id}))
    session.commit()
    return attempt


def abort_attempt(session: Session, attempt_id: int) -> None:
    """Stop an attempt that is not handed in and discard it: it leaves no result and the lock ends at once.
    Its evaluation session is closed but kept, so the log shows that a test was stopped."""
    attempt = get_attempt(session, attempt_id)
    if attempt.submitted_at:
        raise TestGenError("This test was already handed in.")
    obs = session.get(EvalSession, attempt.eval_session_id) if attempt.eval_session_id else None
    if obs:
        obs.ended_at = datetime.now(UTC)
        session.add(Event(session_id=obs.id, type="end", payload={"test_attempt": attempt.id, "aborted": True}))
    session.delete(attempt)
    session.commit()


def grade(test: GeneratedTest, attempt: TestAttempt) -> dict:
    questions = questions_for(test)
    answers = attempt.answers or {}
    asked_ids = set(attempt.asked or [])
    items, correct, dont_know = [], 0, 0
    for q in questions:
        a = answers.get(q["id"])
        choice = a["choice"] if a else None
        ok = is_correct(q, choice)
        correct += ok
        dont_know += choice == DONT_KNOW
        items.append({"id": q["id"], "choice": choice, "correct": ok, "t": a["t"] if a else None,
                      "asked": q["id"] in asked_ids})
    total = len(questions)
    asked = sum(1 for i in items if i["asked"])
    unaided = [i for i in items if not i["asked"]]  # the score without the questions the participant asked about
    return {"correct": correct, "total": total, "answered": sum(1 for i in items if i["choice"] is not None),
            "dont_know": dont_know, "percent": round(100 * correct / total, 1) if total else None,
            "dont_know_percent": round(100 * dont_know / total, 1) if total else None,
            "asked": asked, "asked_percent": round(100 * asked / total, 1) if total else None,
            "unaided_percent": round(100 * sum(i["correct"] for i in unaided) / len(unaided), 1) if unaided else None,
            "items": items}


def _elapsed(attempt: TestAttempt) -> float:
    if not attempt.started_at:
        return 0.0
    end = _aware(attempt.submitted_at) if attempt.submitted_at else datetime.now(UTC)
    return (end - _aware(attempt.started_at)).total_seconds()


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def attempt_row(session: Session, attempt: TestAttempt, test: GeneratedTest | None = None) -> dict:
    test = test or get_test(session, attempt.test_id)
    g = grade(test, attempt)
    activity = _activity(session, attempt)
    end = deadline(attempt, test)
    return {
        "id": attempt.id, "test_id": attempt.test_id, "participant": attempt.participant, "method": attempt.method,
        "eval_session_id": attempt.eval_session_id, "origin": attempt.origin or "",
        "status": "submitted" if attempt.submitted_at else "in progress" if attempt.started_at else "not started",
        "started_at": _aware(attempt.started_at).isoformat() if attempt.started_at else "",
        "submitted_at": _aware(attempt.submitted_at).isoformat() if attempt.submitted_at else "",
        "deadline": end.isoformat() if end else "",
        "duration_s": round(_elapsed(attempt), 1) if attempt.started_at else None,
        "correct": g["correct"], "total": g["total"], "answered": g["answered"], "dont_know": g["dont_know"],
        "percent": g["percent"], "dont_know_percent": g["dont_know_percent"], "confidence": attempt.confidence,
        "asked": g["asked"], "asked_percent": g["asked_percent"], "unaided_percent": g["unaided_percent"],
        **activity,
    }


def _activity(session: Session, attempt: TestAttempt) -> dict:
    """How much a participant used the tool: from the event log, or as counted on the computer it came from."""
    if attempt.eval_session_id is None:
        stored = attempt.activity or {}
        return {k: int(stored.get(k) or 0) for k in ("ai_questions", "searches", "source_clicks")}
    counts: dict[str, int] = {}
    for e in session.scalars(select(Event).where(Event.session_id == attempt.eval_session_id)):
        counts[e.type] = counts.get(e.type, 0) + 1
    return {"ai_questions": counts.get("ask", 0), "searches": counts.get("search", 0),
            "source_clicks": counts.get("source_click", 0)}


RESULT_KEYS = ("correct", "total", "percent", "dont_know", "dont_know_percent", "asked")


def paper(session: Session, attempt: TestAttempt) -> dict:
    """What the participant sees: no answer key until the attempt is submitted."""
    test = get_test(session, attempt.test_id)
    submitted = attempt.submitted_at is not None
    g = grade(test, attempt) if submitted else None
    answers = attempt.answers or {}
    asked = set(attempt.asked or [])
    qs = []
    for i, q in enumerate(questions_for(test), 1):
        item = {"id": q["id"], "n": i, "type": q["type"], "question": q["question"], "options": q["options"],
                "choice": answers.get(q["id"], {}).get("choice"), "asked": q["id"] in asked}
        if submitted:
            item.update(answer=q["answer"], explanation=q.get("explanation", ""), sources=q.get("sources", []))
        qs.append(item)
    return {"attempt": attempt_row(session, attempt, test), "title": test.title, "language": test.language,
            "time_limit_min": test.time_limit_min, "questions": qs if attempt.started_at else [],
            "question_count": len(questions_for(test)),
            "result": {k: g[k] for k in RESULT_KEYS} if g else None}


# ------------------------------------------------------------------------------------------------ export / import

TEST_FORMAT, RESULTS_FORMAT, FILE_VERSION = "group16-test", "group16-results", 1


def _ensure_uid(session: Session, row) -> str:
    if not row.uid:  # tests and attempts made before uids existed
        row.uid = str(uuid.uuid4())
        session.commit()
    return row.uid


def export_test(session: Session, test_id: int) -> dict:
    """The test as a file for other computers: questions, keys and settings (no results)."""
    test = get_test(session, test_id)
    return {"format": TEST_FORMAT, "version": FILE_VERSION, "test": {
        "uid": _ensure_uid(session, test), "title": test.title, "language": test.language,
        "provider": test.provider, "model": test.model, "time_limit_min": test.time_limit_min,
        "settings": test.settings_json or {}, "questions": test.questions,
        "created_at": _aware(test.created_at).isoformat() if test.created_at else None}}


def _check_question(q) -> dict:
    if not isinstance(q, dict) or q.get("type") not in TYPES or not str(q.get("question") or "").strip():
        raise TestGenError("The file has a question without a valid type or text.")
    options = q.get("options")
    if not isinstance(options, list) or not all(isinstance(o, str) for o in options):
        raise TestGenError(f"Question {q.get('id')}: invalid options.")
    if q["type"] == "multi_select" and not MIN_OPTIONS <= len(options) <= MAX_OPTIONS:
        raise TestGenError(f"Question {q.get('id')}: a multiple-selection question needs 3-6 options.")
    answer = q.get("answer")
    if (not isinstance(answer, list) or not answer
            or not all(isinstance(i, int) and 0 <= i < len(options) for i in answer)):
        raise TestGenError(f"Question {q.get('id')}: invalid key.")
    if not re.fullmatch(r"q\d+", str(q.get("id") or "")):
        raise TestGenError("The file has a question without an id like q1.")
    return {**q, "sources": [s for s in q.get("sources") or [] if isinstance(s, dict)],
            "enabled": bool(q.get("enabled", True))}


def import_test(session: Session, data: dict) -> tuple[GeneratedTest, bool]:
    """Add an exported test. Returns (test, created); a test that is already here (same uid) is not copied again."""
    if not isinstance(data, dict) or data.get("format") not in (TEST_FORMAT, RESULTS_FORMAT):
        raise TestGenError("This is not a test file exported from /tests.")
    t = data.get("test")
    if not isinstance(t, dict) or not t.get("uid") or not isinstance(t.get("questions"), list) or not t["questions"]:
        raise TestGenError("The file has no test in it.")
    existing = session.scalar(select(GeneratedTest).where(GeneratedTest.uid == str(t["uid"])))
    if existing:
        return existing, False
    questions = [_check_question(q) for q in t["questions"]]
    if len({q["id"] for q in questions}) != len(questions):
        raise TestGenError("The file has two questions with the same id.")
    limit = t.get("time_limit_min")
    test = GeneratedTest(uid=str(t["uid"])[:36], title=str(t.get("title") or "Imported test")[:200],
                         language=t.get("language"), provider=t.get("provider"), model=t.get("model"),
                         time_limit_min=int(limit) if isinstance(limit, int) and 1 <= limit <= 180 else None,
                         settings_json=t.get("settings") if isinstance(t.get("settings"), dict) else {},
                         questions=questions)
    session.add(test)
    session.commit()
    return test, True


def export_results(session: Session, test_id: int) -> dict:
    """The submitted attempts of ONE test (with the test itself), to merge on another computer."""
    out = export_test(session, test_id)
    attempts = session.scalars(select(TestAttempt).where(TestAttempt.test_id == test_id,
                                                         TestAttempt.submitted_at.is_not(None))
                               .order_by(TestAttempt.id))
    out.update(format=RESULTS_FORMAT, device=socket.gethostname(), attempts=[{
        "uid": _ensure_uid(session, a), "participant": a.participant, "method": a.method,
        "answers": a.answers or {}, "started_at": _aware(a.started_at).isoformat(),
        "submitted_at": _aware(a.submitted_at).isoformat(), "confidence": a.confidence, "asked": a.asked or [],
        "origin": a.origin, "activity": _activity(session, a)} for a in attempts])
    return out


def _time(value) -> datetime:
    try:
        return _aware(datetime.fromisoformat(str(value)))
    except ValueError as exc:
        raise TestGenError("The file has an attempt with an invalid time.") from exc


def import_results(session: Session, data: dict) -> dict:
    """Merge exported results into this computer's copy of the test (added if missing). Attempts that are already
    here (same uid, e.g. a file imported twice) are skipped. Scores use this computer's key."""
    if not isinstance(data, dict) or data.get("format") != RESULTS_FORMAT:
        raise TestGenError("This is not a results file exported from /tests (step 4).")
    test, created = import_test(session, data)
    known = set(session.scalars(select(TestAttempt.uid).where(TestAttempt.test_id == test.id)))
    added = skipped = 0
    for a in data.get("attempts") or []:
        if not isinstance(a, dict) or not a.get("uid") or a.get("method") not in METHODS:
            raise TestGenError("The file has an attempt without a valid id or group.")
        if a["uid"] in known:
            skipped += 1
            continue
        answers = a.get("answers") if isinstance(a.get("answers"), dict) else {}
        for v in answers.values():
            choice = v.get("choice") if isinstance(v, dict) else None
            if choice != DONT_KNOW and not (isinstance(choice, list) and all(isinstance(i, int) for i in choice)):
                raise TestGenError("The file has an attempt with an invalid answer.")
        confidence = a.get("confidence")
        asked = a.get("asked") or []
        if not isinstance(asked, list) or not all(isinstance(x, str) for x in asked):
            raise TestGenError("The file has an attempt with an invalid \"asked\" list.")
        session.add(TestAttempt(asked=asked,
            test_id=test.id, uid=str(a["uid"])[:36], participant=str(a.get("participant") or "?")[:255],
            method=a["method"], answers=answers, started_at=_time(a.get("started_at")),
            submitted_at=_time(a.get("submitted_at")),
            confidence=confidence if isinstance(confidence, int) and 1 <= confidence <= 5 else None,
            origin=str(a.get("origin") or data.get("device") or "imported")[:255],
            activity=a.get("activity") if isinstance(a.get("activity"), dict) else {}))
        known.add(a["uid"])
        added += 1
    session.commit()
    return {"test_id": test.id, "title": test.title, "test_created": created, "added": added, "skipped": skipped}


# ------------------------------------------------------------------------------------------------ results


def _stats(values: list[float]) -> dict:
    if not values:
        return {"n": 0, "mean": None, "median": None, "sd": None}
    return {"n": len(values), "mean": round(statistics.fmean(values), 1), "median": round(statistics.median(values), 1),
            "sd": round(statistics.stdev(values), 1) if len(values) > 1 else None}


def _who(row: dict) -> dict:
    return {"participant": row["participant"], "percent": row["percent"], "correct": row["correct"],
            "total": row["total"]}


def results(session: Session, test_id: int) -> dict:
    test = get_test(session, test_id)
    attempts = list(session.scalars(select(TestAttempt).where(TestAttempt.test_id == test_id)
                                    .order_by(TestAttempt.id)))
    rows = [attempt_row(session, a, test) for a in attempts]
    done = [r for r in rows if r["status"] == "submitted"]

    by_method = {}
    for m in METHODS:
        mine = [r for r in done if r["method"] == m]
        # "Confidently wrong": a wrong answer (not "I don't know") in an attempt rated 4-5 for confidence.
        sure = [r for r in mine if (r["confidence"] or 0) >= 4]
        sure_answers = sum(r["answered"] - r["dont_know"] for r in sure)
        sure_wrong = sum(r["answered"] - r["dont_know"] - r["correct"] for r in sure)
        ranked = sorted((r for r in mine if r["percent"] is not None), key=lambda r: r["percent"])
        by_method[m] = {"score": _stats([r["percent"] for r in mine if r["percent"] is not None]),
                        "lowest": _who(ranked[0]) if ranked else None,
                        "highest": _who(ranked[-1]) if ranked else None,
                        "dont_know_rate": _stats([r["dont_know_percent"] for r in mine
                                                  if r["dont_know_percent"] is not None]),
                        "minutes": _stats([r["duration_s"] / 60 for r in mine if r["duration_s"] is not None]),
                        "dont_know": sum(r["dont_know"] for r in mine),
                        "asked": sum(r["asked"] for r in mine),
                        "asked_people": sum(1 for r in mine if r["asked"]),
                        "asked_rate": _stats([r["asked_percent"] for r in mine if r["asked_percent"] is not None]),
                        "unaided_score": _stats([r["unaided_percent"] for r in mine
                                                 if r["unaided_percent"] is not None]),
                        "confident_wrong": sure_wrong, "confident_answers": sure_answers,
                        "confident_wrong_rate": round(100 * sure_wrong / sure_answers, 1) if sure_answers else None}

    # Between-group comparison: the tool group's mean minus the baseline group's mean.
    def diff(key: str) -> float | None:
        a, b = by_method["tool"][key]["mean"], by_method["baseline"][key]["mean"]
        return None if a is None or b is None else round(a - b, 1)
    comparison = {"score": diff("score"), "dont_know_rate": diff("dont_know_rate"), "minutes": diff("minutes"),
                  "asked_rate": diff("asked_rate"), "unaided_score": diff("unaided_score"),
                  "n": {m: by_method[m]["score"]["n"] for m in METHODS}}

    # Item analysis: correct and "I don't know" answers per question and group (flags broken or too-easy questions).
    attempt_by_id = {a.id: a for a in attempts}
    items = []
    for q in questions_for(test):
        entry = {"id": q["id"], "type": q["type"], "question": q["question"], "difficulty": q["difficulty"]}
        for m in METHODS:
            mine = [attempt_by_id[r["id"]] for r in done if r["method"] == m]
            choices = [(a.answers or {}).get(q["id"], {}).get("choice") for a in mine]
            entry[m] = {"n": len(choices), "correct": sum(1 for c in choices if is_correct(q, c)),
                        "dont_know": sum(1 for c in choices if c == DONT_KNOW),
                        "asked": sum(1 for a in mine if q["id"] in (a.asked or []))}
        items.append(entry)
    return {"test": public_test(test, with_key=False), "attempts": rows, "by_method": by_method,
            "dont_know_total": sum(r["dont_know"] for r in done), "asked_total": sum(r["asked"] for r in done),
            "submitted": len(done),
            "comparison": comparison, "items": items}


def export_csv(session: Session, test_id: int) -> str:
    data = results(session, test_id)
    test = get_test(session, test_id)
    q_ids = [q["id"] for q in questions_for(test)]
    attempts = {a.id: a for a in session.scalars(select(TestAttempt).where(TestAttempt.test_id == test_id))}
    out = io.StringIO()
    fields = ["id", "test_id", "participant", "method", "status", "duration_s", "correct", "total", "percent",
              "dont_know", "dont_know_percent", "confidence", "ai_questions", "searches", "source_clicks",
              "asked", "asked_percent", "unaided_percent", "eval_session_id", "origin"]
    writer = csv.writer(out)
    # Per question: 1 correct, 0 wrong, idk = "I don't know", empty = no answer; "+asked" when they asked someone.
    writer.writerow(fields + q_ids)
    by_id = {q["id"]: q for q in test.questions}
    for r in data["attempts"]:
        answers = attempts[r["id"]].answers or {}
        per_q = []
        for q in q_ids:
            choice = answers.get(q, {}).get("choice")
            value = "" if choice is None else "idk" if choice == DONT_KNOW else str(int(is_correct(by_id[q], choice)))
            per_q.append(value + ("+asked" if q in (attempts[r["id"]].asked or []) else ""))
        writer.writerow([r[f] for f in fields] + per_q)
    return out.getvalue()
