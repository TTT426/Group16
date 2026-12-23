# Group16 — Context Engine

Engineers who just joined a project waste time searching GitHub, Notion and Discord for why something was built the way it was, and then ask a senior anyway. Context Engine imports the team's GitHub, Notion and Discord into one local index and answers questions across all three. **Every answer the AI gives links to its original source**, so the answer can be checked.

The app runs on your own computer (`127.0.0.1`).

**Contents:** [Requirements](#requirements) · [Quick start](#quick-start) · [First use](#first-use) · [Configuration](#configuration) · [Tests and lint](#testing-and-linting) · [Troubleshooting](#troubleshooting) · [Repository layout](#repository-layout) · [More documentation](#more-documentation)

## Requirements

| What | Needed for | Notes |
|---|---|---|
| **Python 3.11 or newer** | Everything | [python.org/downloads](https://www.python.org/downloads/). Check with `python --version`. |
| **Git** | Cloning | Or download the ZIP from GitHub. |
| **An AI model** (options listed below) | AI answers and test generation only | Search, importing and the rest of the app work without one. You can set it up after starting. |

AI model options (see [AI model](#choose-an-ai-model) for more detail):
- [Claude Code](https://docs.anthropic.com/en/docs/claude-code) installed and logged in.
- Anthropic API key;
- [OpenAI API](https://openai.com/index/openai-api/) key, or an OpenAI-compatible server;
- Local model through [Ollama](https://ollama.com).

## Quick start

```bash
git clone https://github.com/TTT426/Group16.git
cd Group16
```

Then start it:

| System | Command |
|---|---|
| macOS / Linux | `start.sh` |
| Windows | `start.bat` |

The start script does the following:
1. creates a virtual environment in `.venv/` and installs packages.
2. copies `.env.example` to `.env` if there is no `.env` yet;
3. creates the database (`data/group16.db`) and loads a built-in **practice scenario**.
4. starts the server and opens **http://127.0.0.1:8001** in your browser.

> The first start will take longer for installing packages.

### Start options

| Option | What it does |
|---|---|
| `--port <number>` | The first port to try (default `8001`, or `$PORT`). If it is taken, the next free one is used and printed |
| `--dev` | Also install the test and lint tools (pytest, ruff), needed for [testing and linting](#testing-and-linting) |
| `--minimal` | Don't install the embedding model; search matches words only |
| `--reset` | Delete the local database and load the practice scenario again |
| `--no-browser` | Don't open the browser |
| `--reload` | Restart when code changes (development) |

## First use

The app starts with the practice scenario, so you can try it before connecting anything.

0. **Search without AI.** On the ask page, choose `整合搜尋` and type your question. Results come from all three tools, each linking to its source.

1. **<a id="choose-an-ai-model"></a>Choose an AI model.** The top bar shows the model in use. To change it, open `連接工具 → AI model`. The page checks each provider, and lists its models.

   | Provider | What you need |
   |---|---|
   | Claude Code (default) | Claude Code installed and logged in. |
   | Anthropic API | `ANTHROPIC_API_KEY` |
   | OpenAI or compatible | `OPENAI_API_KEY` (and `OPENAI_BASE_URL` for a compatible server such as OpenRouter or LM Studio) |
   | Ollama | Ollama running, with a model pulled, e.g. `ollama pull qwen3:8b` |

   You can paste a key on that page (it is saved to `.env` and never sent back to the browser) or set it as an environment variable before starting, see [Configuration](#configuration).

2. **Ask with AI.** Choose `AI 回答` and ask your question. Each paragraph ends with numbers linking to the source cards on the right, with confidence value for the response.

3. **Connect your team's tools.** Open `連接工具`. Each of GitHub, Notion and Discord has a guided, illustrated setup (sign in or create a token, choose what to read, import). Once any tool is connected, the practice scenario is removed and answers use your data. Each import replaces that tool's previous data.

Step-by-step instructions for every page: [docs/USER_GUIDE.md](docs/USER_GUIDE.md).

## Configuration

Settings are read from **environment variables**, then from the `.env` file in the repository root (an environment variable wins over `.env`). The start script creates `.env` from [`.env.example`](.env.example), which describes every setting. The connect pages write `.env` for you, so you rarely need to edit it.

> **Never commit `.env`** (it is git-ignored) **and never put a key in a file that is committed.** To use an environment variable instead of `.env`:

### Setting environment variables

| Platform | Command |
|---|---|
| **macOS / Linux** | `export ANTHROPIC_API_KEY=...` |
| **Windows CMD** | `set ANTHROPIC_API_KEY=...` |
| **Windows PowerShell** | `$env:ANTHROPIC_API_KEY = "..."` |

### Variables list

| Variable | Used for | Where to get it |
|---|---|---|
| `ANTHROPIC_API_KEY` | AI model: Anthropic API | console.anthropic.com → API keys |
| `OPENAI_API_KEY` | AI model: OpenAI or a compatible server | platform.openai.com → API keys, or the compatible service |
| `GITHUB_TOKEN` | Importing a private GitHub repo | Set by "Sign in with GitHub" on `/connect`, or a fine-grained token with read access to Issues, Pull requests and Contents. Public repos need none. |
| `NOTION_TOKEN` | Importing Notion | A Notion internal connection's API token; `/connect/notion` walks through it |
| `DISCORD_BOT_TOKEN` | Importing Discord | A Discord bot token; `/connect/discord` walks through it |
| ... | ... | ... |

The full list is in [`.env.example`](.env.example) and [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md#all-settings).

## Tests and lint

The tests need no network, API key or AI model, it uses a temporary SQLite file and a fake model.

**macOS / Linux**
```bash
./start.sh --dev --no-browser
.venv/bin/python -m pytest -q
.venv/bin/python -m ruff check .
```

**Windows**
```cmd
start.bat --dev --no-browser
.venv\Scripts\python -m pytest -q
.venv\Scripts\python -m ruff check .
```

Expects `All checks passed!`. Pull requests must pass the test (see [AI_GUIDELINES.md](AI_GUIDELINES.md)).

## Repository layout

| Path | Contents |
|---|---|
| `start.sh`, `start.bat`, `scripts/dev.py` | One-command setup and start |
| `backend/app/` | FastAPI app: connectors, import pipeline, search, AI answers, tests, decision log, pages (`web/`) |
| `backend/tests/` | pytest suite |
| `scripts/` | `ingest.py` (import from the command line), <br>`seed_workspace/` (build the evaluation workspace), <br>`eval_modes.py` (compare answer modes) |
| `docs/` | User guide, development guide, evaluation plan, AI prompt records (`docs/prompts/`) |
| `DECISIONS.md` | Every significant decision and code-steward review |
| `AI_GUIDELINES.md` | How the team uses AI and reviews pull requests |

## More documentation

- [docs/USER_GUIDE.md](docs/USER_GUIDE.md): every page, step by step: asking, answer modes, the `/tests` evaluation, connecting tools, the AI model page, testing on several computers, the hidden legacy pages.
- [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md): architecture, code map, manual install, all settings, API routes, command-line import, seeding the evaluation workspace, compatibility notes.
- [docs/TEST_EVALUATION.md](docs/TEST_EVALUATION.md): the evaluation plan (AI-generated tests, groups, metrics, success criteria).
- [docs/EVAL_MODES.md](docs/EVAL_MODES.md): comparison of the three answer modes.
- [docs/PROJECT_PLAN.md](docs/PROJECT_PLAN.md): the original plan and milestones.
- [DECISIONS.md](DECISIONS.md), [AI_GUIDELINES.md](AI_GUIDELINES.md), [CONTRIBUTORS.md](CONTRIBUTORS.md).
