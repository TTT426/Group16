# Group16 — Context Engine

跨工具 AI 整合層：剛接手專案的工程師可以一次問遍 GitHub、Notion、Discord 裡的專案資訊。AI 回答的**每一段都附原始來源連結**，查證過的結論可以存成團隊的決策紀錄。

- 規劃與里程碑：[docs/PROJECT_PLAN.md](docs/PROJECT_PLAN.md)
- 問答模式比較（rag / full / agent）：[docs/EVAL_MODES.md](docs/EVAL_MODES.md)
- 決策紀錄：[DECISIONS.md](DECISIONS.md)
- AI 使用規範與互動紀錄：[AI_GUIDELINES.md](AI_GUIDELINES.md)、[docs/prompts/](docs/prompts/)

## 一鍵啟動

需要事先安裝：
- **Python 3.11 以上**（[下載](https://www.python.org/downloads/)；Windows 安裝時請勾選「Add python.exe to PATH」）
- **Claude Code CLI**，並執行一次 `claude` 登入（AI 回答使用你的 Claude 訂閱額度）。沒有安裝的話，整合搜尋還是能用
- Or, instead of Claude Code: an Anthropic or OpenAI API key, or a local model through [Ollama](https://ollama.com), chosen on the Connect tools page (see [AI model](#ai-model-connectllm))

| 系統 | 啟動方式 |
|---|---|
| Windows | 雙擊 `start.bat` |
| macOS / Linux | 終端機執行 `./start.sh`（或 `sh start.sh`） |

腳本會自動：建立虛擬環境 → 安裝套件 → 建立 `.env` → 建立資料庫並匯入兩個評估情境 → 啟動 → 開啟瀏覽器。
第一次需要網路，大約幾分鐘（套件加上約 90 MB 的 embedding 模型）；之後再啟動只要幾秒。按 `Ctrl+C` 停止。

選項（Windows 寫成 `start.bat --port 9000`，macOS / Linux 寫成 `./start.sh --port 9000`）：

| 選項 | 用途 |
|---|---|
| `--port 9000` | 指定 port（預設 8001；被佔用時會自動換下一個） |
| `--dev` | 同時安裝 pytest、ruff 等開發工具；可與 `--minimal` 搭配 |
| `--minimal` | 最精簡安裝：不下載 embedding 模型，搜尋只比對字詞 |
| `--reset` | 刪除本機資料庫，重新匯入情境 |
| `--no-browser` | 不自動開啟瀏覽器 |
| `--reload` | 改程式碼時自動重啟（開發用） |

## 怎麼用

### 查詢（`/`）
- **AI 回答**：輸入問題，Claude 會整理答案，每一段後面的編號連到右側的來源卡片，點開就是原始的 GitHub、Notion 或 Discord 頁面。沒有來源支持的段落會被標出來；資料不足時會明講，並建議可以問誰
- **整合搜尋**：不經過 AI，直接列出三個工具裡的相關內容（評估時的對照組）

AI 回答有三種模式，用 `.env` 的 `QA_MODE` 設定，比較結果見 [docs/EVAL_MODES.md](docs/EVAL_MODES.md)：

| 模式 | 做法 |
|---|---|
| `rag` | 混合搜尋（關鍵字 + 語意）找出相關段落，再交給 Claude 整理 |
| `full` | 整個專案的內容都放進 Claude 的 context（專案太大時自動改用 rag） |
| `agent` | 專案匯出成 markdown 資料夾，Claude 用唯讀的 Grep / Glob / Read 自己搜尋 |

`agent` needs Claude Code (it searches the files itself). With any other model, `agent` questions are answered in `rag` mode, with a notice.

### 測驗（`/tests`）
目前的評估方法：AI 依照目前連接的資料來源出一份標準化測驗，所有受試者寫同一份，一組可以用這個工具、另一組只能用原本的工具，比較兩組的分數。完整計畫見 [docs/TEST_EVALUATION.md](docs/TEST_EVALUATION.md)。
1. **出題**：頁面只列出目前已連接的來源和各自匯入的文件數，勾選要用的來源，設定測驗名稱、題數、作答時間、題型和語言，按「產生測驗」。只有兩種題型：是非題，以及選出所有正確選項的複選題。每題都附上答案所在的文件；問同一件事的重複題目會自動去掉。已中斷連接的來源留下的資料不會拿來出題
2. **審查題目**：題目預設收合（避免受試者看到答案），可以全部展開或收合。逐題對照來源確認答案，可以修改（是非題用「正確／錯誤」切換，複選題最少可以刪到 3 個選項）、取消使用，或自己新增一題（修改答案會重新計算所有分數）
3. **開始測驗**：選測驗、輸入受試者姓名，選「可以使用工具」或「不能使用工具」。作答頁會倒數、自動儲存，時間到自動交卷（按「立刻停止測驗」再按「確定？」可以中止並刪除這次作答，不列入結果），每題都有「不知道」，也可以勾選「這題我問了別人」（問了學長姐或其他熟悉專案的人）。可以用工具的人，查詢面板放在題目旁邊，他們的 AI 提問、搜尋和點開的來源都會記錄
4. **測驗結果**：選一份測驗，看兩組各有幾人交卷、平均／最高／最低分、「不知道」次數、問了別人的題數和不算這些題目的分數、時間、有把握卻答錯的次數、兩組的差距、分數分布圖和每一題的答對率圖、逐題分析、下載 CSV

**多台電腦同時施測**：在第 2 部分「匯出測驗」，到其他電腦「匯入測驗」（每台電腦要先匯入同樣的資料來源）。測完後在每台電腦的第 4 部分「匯出結果」（只包含選的那一份測驗），再到做分析的電腦「匯入並合併結果」，同一份測驗的作答會合併，重複匯入不會重複計算。

**結果總覽（不用啟動 app）**：把各台電腦「匯出結果」的 JSON 放進 `parse_result/results/`，執行 `python3 parse_result/dashboard.py`，就會打開一頁合併所有測驗的總覽：兩組的平均分數、「不知道」比例、問了別人的比例和作答時間中位數（不能使用工具 → 可以使用工具），以及和第 4 部分一樣的圖表和作答表。結果檔不會進 git。說明見 [parse_result/README.md](parse_result/README.md)。

**作答期間其他頁面會鎖住**：查詢、整合搜尋、連接工具、切換 AI 模型、測驗管理頁和隱藏的頁面都會顯示「測驗進行中」，交卷或時間到兩分鐘後恢復；只有可以用工具的人在作答頁裡的查詢面板能用。

複選題要選對全部正確選項、而且沒有多選才算答對；「不知道」不算答對，另外統計。測驗和作答存在資料庫（`generated_tests`、`test_attempts` 兩個資料表，啟動時自動建立）。

### 評估（`/observer`）— 預設隱藏
已由上面的測驗取代。這個頁面和決策紀錄頁預設不顯示（程式碼和 API 都保留），在 `.env` 加上 `SHOW_LEGACY_PAGES=true` 後重新啟動就會出現。

對應 CP1 的結構化觀察：
1. 每位受試者的每一輪各建立一個場次（對照輪，或工具輪的 AI 回答 / 整合搜尋）
2. 按「開始計時」，把頁面上的連結給受試者，他們的查詢和點開的來源會自動記錄
3. 受試者問資深成員時按「+1」；完成後按「結束」，依答案 key 給分
4. 在「標註 AI 引用」逐一確認來源是否真的支持回答（門檻：至少 80%）
5. 「下載 CSV」取得每個場次的時間、詢問次數、得分、是否點開來源、引用支持率

### 決策紀錄（`/decisions`）— 預設隱藏（同上，`SHOW_LEGACY_PAGES=true`）
在 AI 回答下方按「建立決策草稿」，Claude 會起草；所有參與者在決策紀錄頁按下確認後才會存檔，之後的查詢也搜得到它。草稿修改後，之前的確認會失效。可以匯出成 `DECISIONS.md` 的格式。

### Connect tools (`/connect`)
Connect the team's own tools so that search and AI answers use your real data (until then, they use the built-in practice scenario). No need to edit `.env` by hand; every step explains what is needed and shows illustrations.

**GitHub**
1. **Sign in to GitHub**: "Sign in with GitHub" (type a short code on github.com), the GitHub CLI login already on this computer (`gh`), or a personal access token. Public repos also work without signing in.
2. **Choose a repo**: pick one from your repo list, or paste the URL of any repo.
3. **Import**: reads issues, pull requests (with comments and reviews) and Markdown files. Press "re-import" later to update.

**Notion**
1. **Create a connection**: the page opens Notion's Developer portal; a workspace owner creates an internal connection (authentication method *API token*) and pastes its API token.
2. **Choose pages**: share the team's pages with the connection (its *Content access* tab, or *••• → Connections* on a page). The page lists what the connection can see.
3. **Import**: reads every shared page, including sub-pages and database entries.

**Discord**
1. **Create a bot** (one per team; teammates can share its token privately): the page walks through the Developer Portal, copying the token and switching on *Message Content Intent*, and checks the intent automatically.
2. **Add it to the server**: the page generates the invite link (read-only permissions: View Channels and Read Message History) and picks the server, or lets you choose if the bot is in several.
3. **Import**: reads threads (including forum posts and archived threads) and channel messages the bot can see.

Settings are saved to `.env` and apply immediately.

**Only the latest data of connected tools is kept.** Each import replaces what was imported from that tool before: an issue, page or thread that the latest import no longer returns is deleted. Disconnecting a tool deletes its imported data; choosing another repo, Discord server or Notion connection deletes the old one's data until you import the new one. Once any tool is connected, the built-in practice scenario is removed, and on start the app also removes data left from tools that are no longer connected (the seeded test workspace, `SEED_*`, counts as connected). With nothing connected, the practice scenario stays so the app can be tried.

#### AI model (`/connect/llm`)
Below the line on `/connect`: choose the model that writes AI answers. Search and import don't use a model, and changing it needs no re-import.

| Provider | What you need | Notes |
|---|---|---|
| Claude Code (default) | Claude Code installed and logged in (`claude`) | Uses your Claude subscription; the only one that supports `agent` mode |
| Anthropic API | An API key from console.anthropic.com | Billed per token; default model `claude-opus-5-5` |
| OpenAI API | An API key from platform.openai.com, or the URL of an OpenAI-compatible server (OpenRouter, LM Studio, ...) | Billed per token (by that service) |
| Ollama | Ollama running, with a model pulled (`ollama pull qwen3:8b`) | Free and local; quality depends on the model size |

The page checks each provider (CLI login, key, server), lists the models it offers, has a "test" button that asks the model one short question, and saves the choice to `.env` (`LLM_PROVIDER`, `LLM_MODEL`; keys are never sent back to the browser). The ask page (`/`) also has a model picker next to the "ask" button, and the top bar of every page shows the model in use with a button to switch it; both are locked during an evaluation session.

When something is wrong:
- **No model set up** (no key, no model chosen, Claude Code missing or logged out): known without calling anything, so the top bar, the ask page and `/connect` warn right away, with a link to `/connect/llm`. Search keeps working.
- **A model is set up but fails** (invalid key, server down, timeout, rate limit): this only shows up by calling it, so the error appears when a question is asked (or with "test"). Errors that asking again won't fix are not retried. There is no automatic switch to another provider, so the app never moves from a local model to a paid or cloud one on its own.

> "Sign in with GitHub" needs the client id of a GitHub OAuth App (`GITHUB_CLIENT_ID`, public). Until it is set, that button is hidden and the other two sign-in options work as usual.

## 建立評估用的真實工作區
> The seed script **writes** the scenarios into a separate test workspace, never into the tools the app reads:
> - GitHub: `SEED_GITHUB_REPO`, an empty test repo (it creates issues, merges pull requests and commits files), not `GITHUB_REPO`.
> - Notion: `SEED_NOTION_TOKEN`, a separate connection that can see `NOTION_PARENT_PAGE_ID`, not `NOTION_TOKEN` (everything the app's connection can see is imported).
> - Discord: `SEED_DISCORD_GUILD_ID`, a separate test server (the same bot can be in both), not `DISCORD_GUILD_ID` (seeding creates channels and threads, and reuses existing channels with matching names).
>
> Seeding refuses to run when a seed setting equals the one the app reads.

評估的對照輪需要受試者在真的 GitHub、Notion、Discord 上找資料。先在 `.env` 填好 token（設定方式見 `.env.example` 的註解），然後：

```bash
python scripts/seed_workspace/seed.py --dry-run               # 先看會建立什麼
python scripts/seed_workspace/seed.py github notion discord   # 建立（可中斷後重跑，不會重複）
python scripts/ingest.py --reset --seed-workspace github notion discord   # index the seeded test workspace
```

## 開發

macOS / Linux 可直接準備開發環境並啟動：

```bash
./start.sh --dev
# 不需要語意模型時：./start.sh --dev --minimal
```

一般啟動不安裝測試工具。執行上方命令後，可在另一個終端機執行：

```bash
.venv/bin/python -m pytest -q -rs
.venv/bin/python -m ruff check .
# 包含真實 embedding 模型的測試（需安裝 embeddings 並可取得模型）
GROUP16_TEST_EMBEDDER=fastembed .venv/bin/python -m pytest -q -rs
```

`--dev` 也支援 Windows 的 `start.bat`。切換安裝選項會更新套件；它不會移除先前已安裝的選用套件。

手動安裝方式：

```bash
.venv\Scripts\activate              # macOS/Linux: source .venv/bin/activate
pip install -e ".[dev,embeddings]"

pytest                              # 測試（暫存 SQLite 檔，LLM 用 fake，不需要任何服務）
ruff check .                        # lint（合併前必須通過）
```

- `GROUP16_TEST_EMBEDDER=fastembed pytest -k real_embedder`：用真實的 embedding 模型測檢索
- `python scripts/eval_modes.py`：用真的 Claude 比較三種問答模式，結果寫到 `docs/EVAL_MODES.md`（會用到訂閱額度）
- `python -m app.llm "你好"`：測試 Claude CLI 是否可用
- `python -m app.llm "你好" --provider ollama --model qwen3:8b`: test another provider from the command line (keys and URLs come from `.env`)

### API
| 路徑 | 用途 |
|---|---|
| `POST /ask` | AI 回答（附來源） |
| `GET /search?q=` | 整合搜尋（不經過 AI） |
| `GET /go?url=` | 開啟來源並記錄點擊（只允許已索引的網址） |
| `/api/tests/...`、`/api/attempts/...` | 測驗：可用的來源、出題、審查、作答、結果、`export.csv`、測驗和結果的匯出／匯入 |
| `/api/eval/...` | 評估場次、引用標註、`export.csv` |
| `/api/decisions/...` | 決策草稿、修改、確認、`export.md` |
| `POST /ingest` | 從真實工具匯入 |
| `/connect`, `/api/github/...`, `/api/notion/...`, `/api/discord/...` | Connect tools: sign-in, choices, import (localhost only) |
| `/connect/llm`, `/api/llm/...` | AI model: provider status, API keys, choice, test call (localhost only) |
| `GET /api/config`、`GET /health` | 目前設定 |

完整說明在 `/docs`。

### 相容性設計
- 資料庫只用 SQLite（`data/group16.db` 一個檔案）；新版本增加的欄位會在啟動時自動補上
- Embedding 預設用 fastembed（不需要 torch）；裝不起來或沒有網路時，自動退回不需要任何套件的 hashing
- 網頁介面是純 HTML + JavaScript，不需要 Node.js 或任何前端套件
