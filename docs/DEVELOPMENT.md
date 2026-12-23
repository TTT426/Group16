# Development guide

For engineers changing the code. To install and start the app, see the [README](../README.md); to use it, see the [user guide](USER_GUIDE.md).

**Contents:** [Architecture](#architecture) · [Code map](#code-map) · [Manual install](#manual-install) · [Tests and lint](#tests-and-lint) · [All settings](#all-settings) · [API](#api) · [Command-line import](#command-line-import) · [Seeding the evaluation workspace](#seeding-the-evaluation-workspace) · [Other scripts](#other-scripts) · [Compatibility](#compatibility) · [Contributing](#contributing)

## Architecture

```
GitHub / Notion / Discord APIs -> connectors -> normalize -> chunk -> embed -> SQLite (data/group16.db)
Browser (plain HTML + JS) -> FastAPI -> hybrid retrieval -> LLM provider -> answer with citations
```

- **Backend:** Python 3.11+, FastAPI, SQLAlchemy 2, pydantic-settings, httpx. Uvicorn serves on `127.0.0.1` only.
- **Database:** one SQLite file (`DATABASE_PATH`, default `data/group16.db`). Tables: `documents`, `chunks`, `answers`, `citation_labels`, `decisions`, `decision_confirmations`, `eval_sessions`, `events`, `generated_tests`, `test_attempts`. On start, `init_db` creates missing tables and `add_missing_columns` adds columns introduced by newer versions, so an old database keeps working.
- **Import:** a connector returns normalized documents; `ingest/pipeline.py` chunks and embeds them. `replace_source` replaces one tool's data in a single transaction; `prune_unconnected` runs on start and removes data of tools that are no longer connected (and the practice scenario once a tool is connected).
- **Search:** BM25 over word and character-bigram tokens (works for Chinese) combined with embedding similarity (`retrieval/hybrid.py`).
- **Embeddings:** fastembed with `BAAI/bge-small-zh-v1.5` (~90 MB, ONNX, no torch). Without fastembed or a network, a dependency-free hashing embedder is used. Changing the model re-embeds on the next start.
- **AI answers:** `qa/service.py` builds the prompt for the chosen mode (`rag`, `full`, `agent`), the provider returns JSON paragraphs with source ids, and `qa/citations.py` checks each citation against the passages given to the model; unsupported paragraphs are marked. Every answer is stored with its citations.
- **LLM layer:** one `LLMProvider` interface (`llm/base.py`) with Claude Code CLI, Anthropic API, OpenAI(-compatible) and Ollama providers, plus `fake` for tests. Chosen by `LLM_PROVIDER` / `LLM_MODEL`; there is no automatic fallback to another provider.
- **Tests feature:** `evaluation/testgen.py` generates questions in batches from the connected sources, de-duplicates them, grades attempts (exact match; "I don't know" is never correct), and computes the results. `api/test_lock.py` locks the rest of the app while an attempt runs.
- **Frontend:** plain HTML + ES modules in `backend/app/web/`, no build step or Node.js. UI text is Chinese.

## Code map

| Path | Contents |
|---|---|
| `backend/app/main.py` | App setup, start-up (database init, pruning), page routes |
| `backend/app/config.py` | All settings (`Settings`, read from the environment and `.env`) |
| `backend/app/envfile.py` | Writes `.env` from the connect pages (`chmod 600` on macOS / Linux) |
| `backend/app/connectors/` | GitHub, Notion, Discord and practice-scenario connectors |
| `backend/app/ingest/` | Chunking, embedding, and the replace / prune rules |
| `backend/app/retrieval/` | BM25, hybrid search, link resolution |
| `backend/app/qa/` | Answer modes, prompts, citation checks, Markdown workspace for `agent` mode |
| `backend/app/llm/` | LLM providers and the model catalog (`python -m app.llm` tests a provider) |
| `backend/app/evaluation/` | `testgen.py` (tests), `service.py` (legacy timed evaluation) |
| `backend/app/decisions/` | Decision drafts, confirmations, version check, Markdown export |
| `backend/app/api/` | HTTP routes; `hub.py` + `connect_*.py` are the connect pages (local-only); `test_lock.py` is the test lock |
| `backend/app/*_account.py`, `seeding.py` | GitHub / Notion / Discord account helpers; seeding the evaluation workspace |
| `backend/app/web/` | Pages, `app.css`, `common.js` |
| `backend/tests/` | pytest suite; `conftest.py` points every test at a temporary database and the fake model |
| `scripts/` | `dev.py` (what `start.sh` / `start.bat` run), `ingest.py`, `seed_workspace/`, `eval_modes.py` |

## Manual install

The start scripts do this for you; to do it by hand:

```bash
python3 -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -e ".[dev,embeddings]"   # leave out embeddings for word-matching search only
cp .env.example .env                 # Windows: copy .env.example .env
python scripts/ingest.py --init-db --if-empty --scenario "scripts/seed_workspace/scenario_*.yaml"
uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8001
```

## Tests and lint

```bash
.venv/bin/python -m pytest -q          # 193 passed, 1 skipped on main
.venv/bin/python -m ruff check .
```

- The suite uses a temporary SQLite file and the fake LLM; it needs no network, key or running service, and never touches `data/group16.db` or your `.env` settings.
- `GROUP16_TEST_EMBEDDER=fastembed .venv/bin/python -m pytest -q -k real_embedder` also tests retrieval with the real embedding model (the one skipped test).
- Before a pull request, run both commands in a clean checkout (a fresh clone or `git worktree`) with `EMBEDDING_PROVIDER=hashing` and `DATABASE_PATH` pointing at a file that doesn't exist, so local data can't hide a failure. Ruff settings are in `pyproject.toml` (line length 120).

## All settings

Read from environment variables first, then `.env`. Defaults in brackets. Every one is optional.

| Variable | Meaning |
|---|---|
| `DATABASE_PATH` [`data/group16.db`] | SQLite file; relative to the repository root |
| `LLM_PROVIDER` [`claude_cli`] | `claude_cli`, `anthropic_api`, `openai_api`, `ollama`, `fake` |
| `LLM_MODEL` [empty] | Model id; empty = provider default (Anthropic API: `claude-opus-5-5`) |
| `LLM_TIMEOUT_S` [`180`] | Seconds before a model call times out |
| `LLM_MAX_CONCURRENCY` [`2`] | Model calls at the same time |
| `CLAUDE_CLI_PATH` [`claude`] | Path to the Claude Code CLI |
| `CLAUDE_CLI_STRIP_API_KEY` [`true`] | Remove `ANTHROPIC_API_KEY` from the CLI's environment, so Claude Code uses the subscription login, not the key |
| `ANTHROPIC_API_KEY` | Key for `anthropic_api` (secret) |
| `OPENAI_API_KEY` | Key for `openai_api` (secret) |
| `OPENAI_BASE_URL` [empty = `https://api.openai.com/v1`] | An OpenAI-compatible server's `/v1` URL |
| `OLLAMA_BASE_URL` [empty = `http://localhost:11434`] | Ollama server |
| `OLLAMA_NUM_CTX` [`16384`] | Ollama context window in tokens (its own default silently cuts long prompts) |
| `QA_MODE` [`rag`] | `rag`, `full`, `agent` |
| `QA_TOP_K` [`8`] | Passages given to the model in `rag` mode |
| `QA_FULL_CONTEXT_CHARS` [`200000`] | Above this, `full` mode falls back to `rag` |
| `WORKSPACE_DIR` [`data/workspace`] | Markdown export searched in `agent` mode |
| `SHOW_LEGACY_PAGES` [`false`] | Show `/observer` and `/decisions` |
| `EMBEDDING_PROVIDER` [`auto`] | `auto`, `fastembed`, `hashing` |
| `EMBEDDING_MODEL` [empty = `BAAI/bge-small-zh-v1.5`] | Any model fastembed supports |
| `GITHUB_TOKEN` | GitHub token (secret); written by "Sign in with GitHub" or pasted on `/connect/github` |
| `GITHUB_USE_GH_CLI` [`false`] | Use the GitHub CLI login (`gh auth login`) when no token is saved |
| `GITHUB_CLIENT_ID` | GitHub OAuth App client id for "Sign in with GitHub" (public) |
| `GITHUB_REPO` | Repo to import (`owner/repo`) |
| `GITHUB_INCLUDE_MARKDOWN` [`true`] | Also import the repo's Markdown files |
| `NOTION_TOKEN` | Notion connection token (secret); it only sees pages shared with it |
| `DISCORD_BOT_TOKEN` | Discord bot token (secret); needs Message Content Intent |
| `DISCORD_GUILD_ID` | Discord server to import |
| `SEED_GITHUB_REPO`, `SEED_NOTION_TOKEN`, `NOTION_PARENT_PAGE_ID`, `SEED_DISCORD_GUILD_ID` | Seeding only; see [below](#seeding-the-evaluation-workspace) |
| `PORT` [`8001`] | First port `start.sh` / `start.bat` try |
| `GROUP16_TEST_EMBEDDER` | `fastembed` runs the real-embedding test |

## API

Interactive documentation with every route and schema is at **http://127.0.0.1:8001/docs** while the app runs.

| Route | Purpose |
|---|---|
| `POST /ask` | AI answer with citations |
| `GET /search?q=` | Combined search, no AI |
| `GET /go?url=` | Open a source and record the click (only indexed URLs) |
| `POST /ingest` | Import from the tools configured in `.env` |
| `/api/tests/...`, `/api/attempts/...` | Tests: sources, generation, review, attempts, results, `export.csv`, export / import |
| `/connect/...`, `/api/github/...`, `/api/notion/...`, `/api/discord/...`, `/api/connections` | Connect tools (local-only) |
| `/connect/llm`, `/api/llm/...` | AI model: status, keys, choice, test call (local-only) |
| `/api/eval/...` | Legacy timed evaluation, citation labels, paragraph reports, `export.csv` |
| `/api/decisions/...` | Decision drafts, edits, confirmation, `export.md` |
| `GET /api/config`, `GET /health` | Current settings (no secrets) |

"Local-only" routes refuse requests whose host isn't `127.0.0.1` / `localhost` (DNS rebinding) and requests with another site's `Origin` (cross-site requests), and never return tokens; see `local_only` in `api/hub.py`.

## Command-line import

`scripts/ingest.py` imports without the browser (it uses the same `.env`):

```bash
python scripts/ingest.py github notion discord     # import the connected tools (replaces their old data)
python scripts/ingest.py --reset --scenario "scripts/seed_workspace/scenario_*.yaml"   # fresh database, practice scenario
```

Options: `--init-db` (create tables), `--reset` (delete the database first), `--if-empty` (skip when data exists; the start script uses this), `--seed-workspace` (read the seeded test workspace, `SEED_*`).

## Seeding the evaluation workspace

For the legacy timed evaluation, the baseline round needed the practice scenarios inside real GitHub, Notion and Discord. `scripts/seed_workspace/seed.py` **writes** them into a separate test workspace, never into the tools the app reads:

| Tool | Seed setting | Must not equal |
|---|---|---|
| GitHub | `SEED_GITHUB_REPO`: an empty test repo; the script creates issues, merges pull requests and commits files | `GITHUB_REPO` |
| Notion | `SEED_NOTION_TOKEN`: a separate connection that can see `NOTION_PARENT_PAGE_ID` (pages are created under it) | `NOTION_TOKEN` |
| Discord | `SEED_DISCORD_GUILD_ID`: a separate test server; the bot needs Manage Channels, Create Public Threads and Manage Webhooks there | `DISCORD_GUILD_ID` |

Seeding refuses to run when a seed setting equals the one the app reads. A GitHub token with write access to the seed repo and the Discord bot token are needed too.

```bash
python scripts/seed_workspace/seed.py --dry-run               # show what would be created
python scripts/seed_workspace/seed.py github notion discord   # create it (safe to re-run; progress in data/seed_state.json)
python scripts/ingest.py --reset --seed-workspace github notion discord   # index the seeded workspace
```

The scenarios are `scripts/seed_workspace/scenario_payment.yaml` and `scenario_email.yaml` (fictional project "ShopLite"); each has an answer key spread across the three tools.

## Other scripts

- `python scripts/eval_modes.py`: compares `rag`, `full` and `agent` on the scenario questions with the real model and writes [EVAL_MODES.md](EVAL_MODES.md) (uses model quota).
- `python -m app.llm "你好"` (from `backend/`, or with the package installed): asks the configured model one question. Add `--provider ollama --model qwen3:8b` to try another provider; keys and URLs come from `.env`.

## Compatibility

- Runs on Windows, macOS and Linux with Python 3.11+; core dependencies are pure Python or have wheels for every platform.
- `.gitattributes` keeps LF line endings in the repo and CRLF for `.bat` files.
- Without fastembed or a network, search falls back to hashing; nothing else needs a download.
- On Windows, `start.bat` lets Uvicorn handle `Ctrl+C` so the port is released (see `DECISIONS.md`, PR #38).

## Contributing

The team's rules are in [AI_GUIDELINES.md](../AI_GUIDELINES.md) and [DECISIONS.md](../DECISIONS.md):
- one topic per branch and pull request, using the template in `.github/pull_request_template.md`;
- tests and ruff pass in a clean checkout;
- AI use is disclosed in the PR, with a prompt record in `docs/prompts/`;
- a code steward other than the author reviews and approves before merging;
- a change to code logic gets a `DECISIONS.md` entry from the author and a review entry from the steward.
