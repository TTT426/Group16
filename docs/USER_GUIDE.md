# User guide

How to use every page of Context Engine. To install and start the app, see the [README](../README.md).

**Contents:** [Ask and search](#ask-and-search-) · [Answer modes](#answer-modes) · [Connect tools](#connect-tools-connect) · [AI model](#ai-model-connectllm) · [Tests](#tests-tests) · [Legacy pages](#legacy-pages-hidden-by-default)

## Ask and search (`/`)

![ask_and_search](ask_and_search.png)

The ask page [ 查詢 ] has two ways to look something up:

**AI answer [ AI 回答 ]**:

- The AI writes an answer from the imported documents. Each paragraph ends with numbers that link to the source cards on the right. 

- A paragraph that no source supports is marked. When the documents don't hold the answer, the AI says so and suggests who to ask.

**Combined search [ 整合搜尋 ]**: 

- Lists the matching passages from all three tools, without AI. It works even when no AI model is set up.

- Under each answer paragraph, **report this paragraph** [ 回報這段 ] records that a paragraph is 
  1. unsupported by its sources [ 來源不支持 ], 
  2. incorrect [ 內容不正確 ] or 
  3. has another problem [ 其他問題 ].
  
  Reports are stored with the answer and shown to evaluators.


The question and answer stay on screen when you switch to another page and come back, without asking the model again. 

The model picker next to the ask button switches the AI model for the next question.

## Answer modes

`QA_MODE` in `.env` chooses how AI answers are made. A comparison on the practice scenario is in [EVAL_MODES.md](EVAL_MODES.md).

| Mode | How it works |
|---|---|
| `rag` (default) | Hybrid search (keywords + embeddings) finds the most relevant passages; the model writes the answer from them. |
| `full` | All imported content goes into the model's context. Falls back to `rag` when the project is too large. |
| `agent` | The project is exported as a folder of Markdown files, and the model searches it itself with read-only Grep / Glob / Read. Needs Claude Code; with any other model, `agent` questions are answered in `rag` mode, with a notice. |

## Connect tools (`/connect`)

<img src="connect_tools.png" alt="connect_tools" width="50%"/>

Until a tool is connected, the app uses the built-in practice scenario. Each step explains what is needed, with illustrations; settings are saved to `.env` and apply immediately, so `.env` never needs editing by hand.

**GitHub**
1. **Sign in**: "Sign in with GitHub" (type a short code on github.com; needs `GITHUB_CLIENT_ID`), the GitHub CLI login already on this computer (`gh auth login`), or a personal access token. Public repos also work without signing in.
2. **Choose a repo** from your repo list, or paste any repo URL.
3. **Import**: reads issues, pull requests (with comments and reviews) and Markdown files. Press re-import later to update.

**Notion**
1. **Create a connection**: the page opens Notion's developer portal, where a workspace owner creates an internal connection (authentication method *API token*) and pastes its token.
2. **Choose pages**: share the team's pages with the connection (its *Content access* tab, or *••• → Connections* on a page). The page lists what the connection can see.
3. **Import**: reads every shared page, including sub-pages and database entries.

**Discord**
1. **Create a bot** (one per team; teammates can share its token privately): the page walks through the developer portal, copying the token and switching on *Message Content Intent*, and checks the intent for you.
2. **Add it to the server**: the page generates the invite link (read-only: View Channels and Read Message History) and picks the server, or lets you choose when the bot is in several.
3. **Import**: reads threads (including forum posts and archived threads) and the channel messages the bot can see.

**Only the latest data of connected tools is kept.**
- Each import replaces what was imported from that tool before. An issue, page or thread that the latest import no longer returns is deleted. A failed import deletes nothing.
- Disconnecting a tool deletes its imported data. Choosing another repo, Discord server or Notion connection deletes the old one's data until you import the new one.
- Once any tool is connected, the practice scenario is removed. On start, data from tools that are no longer connected is removed too.

**Security.** The connect pages and their API only answer requests addressed to this computer (`127.0.0.1` / `localhost`) and refuse requests from other websites. Tokens are stored only in `.env` (readable only by you on macOS / Linux) and are never sent back to the browser.

## AI model (`/connect/llm`)

<img src="connect_llm.png" alt="connect_llm" width="60%"/>

Below the line on `/connect`: the model that writes AI answers and generates tests. Search and import don't use a model, and changing it needs no re-import.

| Provider | What you need | Notes |
|---|---|---|
| Claude Code (default) | Claude Code installed and logged in (`claude`) | Uses your Claude subscription; the only one that supports `agent` mode |
| Anthropic API | An API key from console.anthropic.com (`ANTHROPIC_API_KEY`) | Billed per token; default model `claude-opus-5-5` |
| OpenAI API | An API key from platform.openai.com (`OPENAI_API_KEY`), or the URL of an OpenAI-compatible server (`OPENAI_BASE_URL`: OpenRouter, LM Studio, vLLM, ...) | Billed per token by that service |
| Ollama | Ollama running, with a model pulled (`ollama pull qwen3:8b`) | Free and local; quality depends on the model size |

The page checks each provider (CLI login, key or server), lists the models it offers, has a **test** button that asks the model one short question, and saves the choice to `.env` (`LLM_PROVIDER`, `LLM_MODEL`). Keys are never sent back to the browser. The top bar of every page shows the model in use, with a button to switch it; it is locked while a test attempt runs.

When something is wrong:
- **No model set up** (no key, no model chosen, Claude Code missing or logged out): the top bar, the ask page and `/connect` warn right away, with a link to `/connect/llm`. Search keeps working.
- **A model is set up but fails** (invalid key, server down, timeout, rate limit): the error appears when a question is asked, or with test. Errors that asking again won't fix are not retried. The app never switches to another provider on its own, so it never moves from a local model to a paid or cloud one without you.

## Tests (`/tests`)

The team's evaluation method: the AI writes one standardized test from the connected sources, everyone takes the same test, one group with this tool and one group with the original tools only, and the two groups' results are compared. The full plan and success criteria are in [TEST_EVALUATION.md](TEST_EVALUATION.md).

1. **Generate** [ 出題 ]. The page lists only the sources that are connected now, with their document counts. Tick the sources, set the title, number of questions, time limit, question types and language, and press generate [ 產生測驗 ]. There are two question types: true / false, and "select all that apply". Every question cites the documents that hold its answer, and duplicates of the same fact are removed. Data left from disconnected sources is never used.
2. **Review** [ 審查題目 ]. Questions are collapsed by default, so a participant looking at the screen doesn't see the answers. Check each question against its sources, then edit it (true / false keys are a 正確 / 錯誤 toggle; a multiple-selection question can be cut to 3 options), untick 使用 to disable it, or add your own. Changing a key re-scores every attempt. Disabled questions are not shown to participants and never count.
3. **Take the test** [ 開始測驗 ]. Choose the test, enter the participant's name, and choose with the tool [ 可以使用工具 ] or without it [ 不能使用工具 ]. The test page counts down, saves every answer, and hands in automatically when time is up.
   - Every question offers "I don't know" [ 不知道 ], which is never correct and is counted separately.
   - "I asked someone about this question" [ 這題我問了別人 ] records that the participant asked a senior or anyone else.
   - For the tool group, the ask panel sits beside the questions; their AI questions, searches and opened sources are recorded.
   - To abandon an attempt, press [ 立刻停止測驗 ] and then [ 確定？ ] within 4 seconds. The attempt is deleted and not counted.
4. **Results** [ 測驗結果 ]. Choose a test to see, per group: how many handed in, mean / highest / lowest score, "I don't know" answers, questions asked about and the score without them, time, confident-but-wrong answers, the difference between the groups, a score-distribution chart, a per-question chart, item analysis, and a CSV download.

**Scoring.** A multiple-selection question is right only when exactly the correct options are chosen. "I don't know" and blank answers are wrong.

**While an attempt runs, the rest of the app is locked**: ask and search, connect tools, the model switch, the `/tests` page and the hidden pages show [ 測驗進行中 ] (test in progress). Only the tool group's ask panel inside the test page works. The lock ends when the attempt is handed in, or two minutes after its time is up.

**Testing on several computers at once.**
1. In step 2, export the test [ 匯出測驗 ] and import it [ 匯入測驗 ] on every other computer. Each computer must have imported the same sources first.
2. After testing, export the results [ 匯出結果 ] in step 4 on every computer. The file contains only the selected test.
3. On the computer used for analysis, import and merge the results [ 匯入並合併結果 ]. Attempts of the same test are merged; importing the same file twice doesn't count anything twice.

Tests and attempts are stored in the `generated_tests` and `test_attempts` tables, created automatically on start.

## Legacy pages (hidden by default)

The timed evaluation (`/observer`) and the decision log (`/decisions`) were replaced by `/tests` in Phase 3. Their code and APIs are kept. To show them, add `SHOW_LEGACY_PAGES=true` to `.env` and restart.

**Timed evaluation (`/observer`)**, the structured observation from CP1:
1. Create a session for each participant and round (baseline, or the tool round with AI answers or combined search).
2. Press start timing [ 開始計時 ] and give the participant the page link; their searches and opened sources are recorded.
3. Press +1 each time they ask a senior. When they finish, press end [ 結束 ] and score the answer against the answer key.
4. Under 標註 AI 引用, check each citation: does the source really support the paragraph? (target: at least 80%).
5. Download the CSV with each session's time, questions asked, score, opened sources and citation support rate.

**Decision log (`/decisions`)**
- Under an AI answer, press [ 建立決策草稿 ] to have the AI draft a decision. It is saved only after every participant confirms it on the decision log page; confirmed decisions are searchable like other documents.
- Editing a draft clears earlier confirmations. Every draft has a version number: if someone else changed the draft after you opened it, saving or confirming is refused, and [ 載入最新版 ] loads the latest version (unsent edits are kept until you reload).
- Export all decisions in `DECISIONS.md` format [ 匯出 Markdown ], or one confirmed decision [ 匯出這筆決策 ] for a handoff.
