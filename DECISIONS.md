# Decisions Log

## 2026-09-21 — Initial code steward

**What:** Nathan is the initial code steward for the team. \
**Why:** Volunteered for this part.

## 2026-11-21 — MVP 技術選型（提案，待組內確認）

**What:** 後端用 Python + FastAPI；資料庫用 PostgreSQL 16 + pgvector + pg_trgm；embedding 預設用本地的 `BAAI/bge-m3`；前端用 Jinja2 + HTMX。 \
**Why:** 全組只需要會 Python；一個資料庫就能放文件、向量、決策和評估紀錄；bge-m3 支援中英文、免費，而且訂閱制 LLM 本來就不提供 embedding。 \
**Status:** 已確認（見下方〈2026-11-21 小組討論結果〉）。之後資料庫、embedding 的部分被〈降低外部依賴〉取代，pg_trgm 被〈M2 檢索與連接器〉取代，前端改為純 HTML + JavaScript（〈完整版〉提案）。 \
**What the mainly change/improve** : 初版技術選型：後端、資料庫、embedding、前端（[#9](https://github.com/TTT426/Group16/pull/9)） \
**Led by:** @boanhsu1213

## 2026-11-21 — LLM 介面抽象化、可以切換（提案，待組內確認）

**What:** 所有 LLM 呼叫都透過 `LLMProvider` 介面，用 `LLM_PROVIDER` 環境變數切換：`claude_cli`（Claude 訂閱）、`anthropic_api`（API 按量計費）、`fake`（離線開發 / 測試）；`openai_api`、`ollama`、`codex_cli` 留到 M5。 \
**Why:** 開發和 demo 可以用訂閱額度省錢；正式評估如果有額度或使用條款上的疑慮，可以直接改用 API，程式不用改。 \
**Status:** 已確認（見下方〈2026-11-21 小組討論結果〉）。`LLMProvider` 介面保留；〈完整版〉提案改為只使用 Claude CLI（待確認）。 \
**What the mainly change/improve** : `LLMProvider` 介面，用 `LLM_PROVIDER` 切換 LLM（[#9](https://github.com/TTT426/Group16/pull/9)） \
**Led by:** @boanhsu1213

## 2026-11-21 — M2 檢索與連接器實作方式（提案，待組內確認）

**What:** 關鍵字搜尋改用 Python 內的 BM25（中文用單字＋雙字詞切分），不用 `pg_trgm`；Discord 改用 REST API，不用 `discord.py`；加入 `ruff` 當 linter；DB 測試用 `pgserver` 內嵌 Postgres。 \
**Why:** `pg_trgm` 對中文不可靠；只讀歷史訊息不需要 gateway 連線；AI_GUIDELINES 要求通過 linter 才能合併，但原本沒有 linter；組員不一定有 Docker。 \
**Status:** 提案（小組討論尚未表決這筆）。「DB 測試用 pgserver」已被〈降低外部依賴〉取代（改用暫存 SQLite）。細節見 `docs/PROJECT_PLAN.md` §9。 \
**What the mainly change/improve** : M2 檢索與連接器：BM25 關鍵字搜尋、Discord REST API、加入 ruff（[#9](https://github.com/TTT426/Group16/pull/9)） \
**Led by:** @boanhsu1213

## 2026-11-21 — 降低外部依賴：SQLite、fastembed、一鍵啟動（提案，待組內確認）

**What:** 資料庫只用 SQLite 檔案（不保留 PostgreSQL 選項，不再需要 pgvector / Docker）；embedding 改成 fastembed + `BAAI/bge-small-zh-v1.5`（不需要 torch，裝不起來時自動退回 hashing），移除 sentence-transformers；`LLM_PROVIDER` 預設 `auto`；新增 `start.bat` / `start.sh` 一鍵啟動。這筆取代前面「PostgreSQL + pgvector、bge-m3」的提案內容。 \
**Why:** 組員的電腦環境不同（沒有 Docker、Windows 中文路徑、Mac / Linux），原本的依賴容易裝不起來；在兩個評估情境的檢索測試中，小模型（命中 21/24）比 bge-m3（17/24）好，而且快約 10 倍。 \
**Status:** 已確認（見下方〈2026-11-21 小組討論結果〉；Code steward 已核准 PR #10）。`LLM_PROVIDER` 預設 `auto` 由〈完整版〉提案改為只用 Claude CLI（待確認）。細節見 `docs/PROJECT_PLAN.md` §10。 \
**What the mainly change/improve** : 降低外部依賴：SQLite、fastembed、一鍵啟動（[#10](https://github.com/TTT426/Group16/pull/10)） \
**Led by:** @boanhsu1213

## 2026-11-21 — Code steward 審閱：PR #10

**What:** @gdpps1028 以 code steward 身分審閱 [#10](https://github.com/TTT426/Group16/pull/10) \
**Outcome**：approved \
**What the mainly change/improve** : 降低外部依賴：SQLite、fastembed、一鍵啟動 \
**PR author** : @boanhsu1213 \
**Led by:** @gdpps1028

## 2026-11-21 小組討論結果

MVP 技術選型 -> 可執行並實作 \
LLM 介面抽象化、可以切換 -> 可執行並實作 \
降低外部依賴：SQLite、fastembed、一鍵啟動 -> 可執行並實作: \
Mac 環境上的部署由 @hojinpongcs09-lab 完成並測試

## 2026-11-21 — 完整版 MVP：PR #11（提案，待組內確認）

**What:** 提案 [#11](https://github.com/TTT426/Group16/pull/11)：LLM 只用 Claude Code CLI（移除 `anthropic_api`）；AI 問答預設 `rag`（rag / full / agent 三種模式在評估情境上準確度幾乎相同，98% / 98% / 100%，rag 最快，見 `docs/EVAL_MODES.md`）；網頁介面用純 HTML + JavaScript（不用 Jinja2 / HTMX）；決策紀錄要所有參與者確認後才存檔；資料庫新欄位在啟動時自動補上。 \
**What the mainly change/improve** : 完整版 MVP：AI 問答、評估工具、決策紀錄、seed 腳本 \
**Led by:** @boanhsu1213

## 2026-11-21 — Code steward 審閱：PR #11

**What:** TTT426 以 code steward 身分審閱 [#11](https://github.com/TTT426/Group16/pull/11) \
**Outcome**：approved \
**What the mainly change/improve** : 完整版 MVP 功能串接、修關於 System Prompt 的穩定性問題 \
**More comment** : should use PR templatement and avoid plug in too much infomation in a same \  
**PR author** : @boanhsu1213 \
**Led by:** @TTT426

## 2026-11-21 — Connect tools from the browser; separate seed repo (proposal, pending team confirmation)

**What:** New "Connect tools" page (`/connect`). GitHub is set up in three steps (sign in → choose a repo → import), and the page writes the settings to `.env`, so nobody edits it by hand. Sign-in options: OAuth device flow (needs one GitHub OAuth App registered by the team; `GITHUB_CLIENT_ID` is public), the existing `gh` CLI login, or a fine-grained token. These routes only accept localhost requests, refuse cross-site requests, and never send tokens to the browser. GitHub document ids now include the repo (`owner/repo#issue:1`). The seed script writes to a new `SEED_GITHUB_REPO`; `GITHUB_REPO` is only read, and seeding refuses to run when the two are the same. \ 
**Why:** Connecting real tools meant editing `.env` and working out token permissions by hand, which is too hard for new members. `GITHUB_REPO` meant both "the repo to read" and "the empty test repo the seed script writes into", so after connecting the team's real repo, seeding would have written fake content into it (including commits to main). GitHub items from different repos with the same number overwrote each other. \
**What the mainly change/improve** : Connect tools page (GitHub), separate seed repo \
**Led by:** @gdpps1028

## 2026-11-22 — Connect Notion from the browser; separate seed connection (proposal, pending team confirmation)

**What:** "Connect tools" gets a Notion flow (`/connect/notion`): a workspace owner creates an internal connection in Notion's Developer portal, the user pastes its API token, shares pages, and imports. The seed script writes Notion pages with a separate connection (`SEED_NOTION_TOKEN`) and refuses to run when it equals `NOTION_TOKEN`. `ingest.py --seed-repo` is renamed `--seed-workspace` and reads every configured seed setting. \
**Why:** The app imports every page its connection can see, so seeding with the same connection would mix fake scenario pages into the team's real workspace. Notion has no sign-in a local app can use without a server-side secret, so a guided "paste the API token" flow is the simplest option. \
**What the mainly change/improve** : Connect tools page (Notion), separate seed connection \
**Led by:** @gdpps1028

## 2026-11-22 — Connect Discord from the browser; separate seed server (proposal, pending team confirmation)

**What:** "Connect tools" gets a Discord flow (`/connect/discord`): create one bot for the team, switch on Message Content Intent, paste its token, invite it with read-only permissions (View Channels, Read Message History), choose the server, import. The seed script posts into a separate test server (`SEED_DISCORD_GUILD_ID`) and refuses to run when it equals `DISCORD_GUILD_ID`. \
**Why:** Seeding creates channels and threads in its server and reuses existing channels with matching names, so seeding into the team's server would post fake threads into real channels. Discord has no sign-in a local app can use without a server-side secret, so a guided "paste the bot token" flow is the simplest option; the page derives everything else from the token. \
**What the mainly change/improve** : Connect tools page (Discord), separate seed server \
**Led by:** @gdpps1028 

## 2026-11-22 — Code steward reviews : PR #13

**What:** TTT426 以 code steward 身分審閱 [#13](https://github.com/TTT426/Group16/pull/13) \
**Outcome:** approved \
**What the mainly change/improve:** 
  1. Add more readable GUI interface 
  2. Connect GitHub from the browser 
**PR author** : @gdpps1028 \
**Led by:** : @TTT426

## 2026-11-22 — Follow-up to the PR #11 steward review

**What:** Correction and follow-up to the 2026-11-21 entry. TTT426 reviewed #11 as code steward and merged it. The feedback was first left as a comment; the formal GitHub approval was submitted afterwards, on 2026-11-22. After the merge, @hojinpongcs09-lab reported that `test_config_lists_modes_and_scenarios` fails on a clean checkout (`/api/config` uses `get_session_factory()` instead of the injected session). \
**Follow-up:** : Just record this bug now. \
**Process note (proposal, pending team confirmation):** Submit reviews as formal GitHub reviews before merging, and run the tests on a clean checkout before approving. \
**Led by:** @TTT426


## 2026-11-22 — Code steward reviews: PR #14 and PR #15
**What:** At @hojinpongcs09-lab's request, Codex inspected both PRs, ran related tests on macOS, and submitted English substantive reviews with formal Approve under @hojinpongcs09-lab's account before merging. PR #14 (Notion) was merged first, then PR #15 (Discord), both into main rather than their old stacked base branches. \
**Outcome:** Approved and merged. Notion: 33 related tests passed; Discord: 41 related tests passed; Ruff passed for both. DECISIONS.md conflicts were resolved by preserving both branches' records; no application code was changed during conflict resolution. \
**Review comments:** Verified token validation and exclusion from responses, seed/real workspace separation, and Discord server membership checks and read-only invite permissions. Suggested additional import success and ConnectorError rollback/502 tests as non-blocking follow-up. Real-account validation was not repeated by this reviewer; Discord thread imports remain unverified. \
**Evidence:** [PR #14](https://github.com/TTT426/Group16/pull/14), merge a51518f; [PR #15](https://github.com/TTT426/Group16/pull/15), merge 5d39fe8. Formal reviews and comments are recorded in GitHub. \
**PR author** : @gdpps1028 \
**Led by:** @hojinpongcs09-lab (AI-assisted; authorized review and merge).

## 2026-11-22 — Sync PR #12 after Notion and Discord merges
**What:** Updated the original [PR #12](https://github.com/TTT426/Group16/pull/12) branch hjp-macos-setup with main at 5d39fe8. Retained --dev installation, minimal-mode compatibility, install-stamp behavior and fallback preserving development tools, alongside the new Notion and Discord connection flows. \
**Why:** Keep the macOS development setup compatible with the current product without replacing teammates' connection features. \
**Validation:** Apple Silicon macOS / Python 3.14: EMBEDDING_PROVIDER=hashing pytest: 126 passed, 1 skipped (opt-in real embedding test not enabled); Ruff and git diff --check passed. Existing environment/database were reused; this is not a clean-machine or real-account validation. \
**Status:** Proposed update in PR #12; not yet merged. Detailed update log: docs/updates/2026-11-22-pr12-sync.md. \
**Led by:** @hojinpongcs09-lab (Codex-assisted).

## 2026-11-22 — Code steward reviews: PR #12

**What:** @boanhsu1213 以 code steward 身分審閱並合併 [#12](https://github.com/TTT426/Group16/pull/12)（merge 18b49a9） \
**Outcome:** approved \
**What the mainly change/improve:** `start.sh` / `start.bat` 加上 `--dev`，一次安裝 pytest、ruff 等開發工具，可與 `--minimal` 搭配 \
**More comment:** 在乾淨環境（合併最新 main 6ea3a4f）測試：125 passed、1 skipped、1 failed。失敗的 `test_config_lists_modes_and_scenarios` 是 main 原本就有的 bug（見〈Follow-up to the PR #11 steward review〉，之後由 #19 修正），不是這個 PR 造成的；ruff 通過。Review 由 Claude Code 協助準備。 \
**PR author** : @hojinpongcs09-lab \
**Led by:** @boanhsu1213

## 2026-11-22 — Choose the AI model on the web page (proposal, pending team confirmation)

**What:** The AI model that writes answers can be chosen in the browser: an "AI model" section below the tools on `/connect`, a setup page `/connect/llm`, and a model picker on the ask page (locked during evaluation sessions). Providers: Claude Code (still the default), Anthropic API, OpenAI or an OpenAI-compatible server, and Ollama for local models. The page saves `LLM_PROVIDER` / `LLM_MODEL` and the API keys to `.env`, under the same rules as the tool tokens. `agent` mode stays Claude Code only; other providers answer `agent` questions in `rag` mode with a notice. If no model is set up, every page warns right away; errors that need a real call (bad key, server down, timeout) appear when a question is asked, and there is no automatic switch to another provider. This replaces the pending part of the #11 proposal that limited the LLM to the Claude CLI. \
**Why:** Not every member (or user of the product) has a Claude subscription; API keys suit a shared setup, and Ollama runs free and fully local. The `LLMProvider` interface the team confirmed on 2026-11-21 already allowed switching, but only by editing `.env`, and only to the Claude CLI. \
**What the mainly change/improve** : AI model choice on the Connect tools page and the ask page \
**Led by:** @gdpps1028

## 2026-11-22 — Code steward reviews: PR #19

**What:** @boanhsu1213 以 code steward 身分審閱並合併 [#19](https://github.com/TTT426/Group16/pull/19)（merge fe0d32f） \
**Outcome:** approved \
**What the mainly change/improve:** `/api/config` 改用注入的 `get_session`，修正〈Follow-up to the PR #11 steward review〉記錄的乾淨環境測試失敗 \
**More comment:** 乾淨環境（合併最新 main 18b49a9，`DATABASE_PATH` 指向不存在的檔案）：127 passed、1 skipped，沒有建立本機資料庫；把 `main.py` 換回修正前的版本時，新測試會失敗；ruff 通過。審閱紀錄沒有在 Approve 前放進 PR，所以在這裡補記。Review 由 Claude Code 協助準備。 \
**PR author** : @hojinpongcs09-lab \
**Led by:** @boanhsu1213

## 2026-11-22 — PR 處理順序：先審閱、記錄，再合併（提案，待組內確認）

**What:** 每個 PR 依這個順序進 main：1) 從最新 main 開 `<name>-<topic>` 分支，一個 PR 一個主題，不堆疊在還沒合併的分支上；2) 作者同步 main，在乾淨環境（新的 clone 或 worktree，不沿用本機資料庫）跑 pytest + ruff，揭露 AI 使用並加 `docs/prompts/` 紀錄；3) 由作者以外的組員擔任 code steward，看過所有改動的檔案、在乾淨環境重跑測試，並送出正式 GitHub review（只留言不算）；4) AI 只能起草 review，核准與合併要 steward 針對該 PR 下指示；5) steward 審閱紀錄在最後 Approve 前 commit 進同一個 PR，寫成合併後的狀態；6) 先 Approve 再合併，沒有作者以外的人 Approve 就不合併；7) 所有改動（包含 DECISIONS.md）都不直接推 main；8) 同步用原本的 PR，不開重複 PR，關閉 PR 時留言說明原因。 \
**Why:** 回顧 #9–#19：#9 沒有 review 就合併；#11 合併時沒有任何核准，review 都在合併之後；#12、#14、#15 都是 AI 準備的核准，並在一兩分鐘內就合併；steward 紀錄在合併後才直接推 main 或另開 PR 補；#16 是 #12 的重複 PR。main 有分支保護，必須透過 PR，所以合併後才補紀錄會多一輪審閱。 \
**What the mainly change/improve** : 固定 PR 從開分支到合併的順序，讓審閱在合併前完成、紀錄跟著改動一起進 main \
**Led by:** @boanhsu1213

## 2026-11-28 — Preserve the current ask view during navigation (proposal)

**What:** Keep the current question and successful answer/search response in browser `sessionStorage`, keyed by evaluation session. Returning to the ask page redraws it without another request. \
**Why:** Issue #23 reports lost answers when switching app pages; session-scoped storage keeps separate evaluation runs apart and avoids a server schema change. \
**Status:** 已核准（Code steward @boanhsu1213 已審閱並核准 PR #28）。 \
**Led by:** @TTT426 (Codex-assisted).

## 2026-11-28 — Code steward reviews: PR #28

**What:** @boanhsu1213 以 code steward 身分審閱並合併 [#28](https://github.com/TTT426/Group16/pull/28) \
**Outcome:** approved \
**What the mainly change/improve:** 在 `backend/app/web/index.html` 以 `sessionStorage`（依評估場次 `sessionId` 分鍵）保存與還原查詢頁面的問題、回答、引用與搜尋結果，切換頁面返回時不重跑模型；同時補上 `decisionForm(data)` 為 null 時不推入 DOM 的防呆 \
**More comment:** 檢閱所有改動檔案（`backend/app/web/index.html`、`DECISIONS.md`、`docs/prompts/2026-11-28-issue23.md`），確認：1) `group16.ask.${sessionId || "general"}` 隔離不同評估場次且 `?session=` 鎖定模式不會被 `savedState.kind` 覆蓋；2) 還原時直接重繪既有回應，不重送 `/ask`；3) 送出新查詢前會先清空舊回應，避免失敗時殘留過時結果；4) 建議後續（non-blocking）可將還原流程包在 `try/catch` 並檢查 `Array.isArray(savedState.response.warnings)`，提升未來回應欄位變動時的容錯性。乾淨 worktree 環境（未設 `ANTHROPIC_API_KEY`、`EMBEDDING_PROVIDER=hashing`、指向不存在的 `DATABASE_PATH`）實測：167 passed、1 skipped，`ruff check` 全數通過。Review 由 AI 協助準備並經 @boanhsu1213 授權核准與合併。 \
**PR author** : @TTT426 \
**Led by:** @boanhsu1213

## 2026-11-28 — CP2 peer review: issue #23 resolved by PR #28

**Finding:** Group 4's CP2 peer review was filed as issues #22–#25 on 2026-11-24, each with an owner, a target date and a "done when" condition. [Issue #23](https://github.com/TTT426/Group16/issues/23): switching away from the ask tab and back cleared both the question and the answer. \
**Decision:** Keep the ask view in `sessionStorage` per evaluation session, so returning redraws the question, answer and citations without calling the model again (entries above). PR #28 was merged and the issue closed on 2026-11-28. \
**Issue owner:** @boanhsu1213 \
**Led by:** @TTT426 \
**Recorded:** 2026-12-23, by @gdpps1028.

## 2026-11-28 — CP2 peer review: issue #22 closed without a code change

**Finding:** Group 4's CP2 peer review was filed as issues #22–#25 on 2026-11-24, each with an owner, a target date and a "done when" condition. [Issue #22](https://github.com/TTT426/Group16/issues/22): the demo used data that was not imported from the team's real tools. \
**Decision:** No code change. Connecting and importing real GitHub, Notion and Discord data was already implemented (PRs #13–#15, the connect pages); the demo had used the practice scenario. The issue was closed on 2026-11-28 with an explanation ([PR #26 comment](https://github.com/TTT426/Group16/pull/26#issuecomment-7220233206)). Since PR #33 (2026-12-14), connecting a tool also removes the practice scenario, so a demo with connected tools can no longer show it. \
**Led by:** @gdpps1028 \
**Recorded:** 2026-12-23.

## 2026-11-28 — Record paragraph feedback as evaluation events (PR #29)

**What:** For [issue #25](https://github.com/TTT426/Group16/issues/25), store a reported answer paragraph in the existing `events` table as `paragraph_feedback`, with its answer ID, paragraph index, reason, and cited source IDs derived by the server. \
**Why:** The observer already groups events by evaluation session. This lets evaluators see the report beside the saved answer without adding a separate table or trusting source IDs sent by the browser. \
**Status:** Proposed; code steward review pending. \
**Led by:** @TTT426 (Codex-assisted). \
**Evidence:** [PR #29](https://github.com/TTT426/Group16/pull/29).

## 2026-11-29 — Code steward reviews: PR #29

**What:** @gdpps1028 reviewed and merged [PR #29](https://github.com/TTT426/Group16/pull/29) as code steward. \
**Outcome:** Approved. \
**Main changes and improvements:** Added a way to report individual answer paragraphs as unsupported, incorrect, or another issue. Each report is saved as a `paragraph_feedback` event with the answer ID, paragraph index, reason, and source IDs taken from the saved answer. The observer page displays the reports beside the relevant paragraphs, and the evaluation summary and CSV export include a report count. \
**PR author:** @TTT426 \
**Led by:** @gdpps1028

## 2026-11-29 — CP2 peer review: issue #25 resolved by PR #29

**Finding:** Group 4's CP2 peer review was filed as issues #22–#25 on 2026-11-24, each with an owner, a target date and a "done when" condition. [Issue #25](https://github.com/TTT426/Group16/issues/25): users could tell an answer came from AI but could not mark a wrong paragraph. \
**Decision:** A per-paragraph report (unsupported / incorrect / other), stored as a `paragraph_feedback` event with source ids taken from the saved answer, shown to evaluators and counted in the CSV (entries above). PR #29 was merged and the issue closed on 2026-11-29. \
**Issue owner:** @TTT426 \
**Led by:** @TTT426 \
**Recorded:** 2026-12-23, by @gdpps1028.

## 2026-11-29 — Team decision: When to add entries to DECISIONS.md

Changes to code and documentation vary in scope, so the team agreed on these rules to make the record keeping consistent:

1. Documentation-only changes still require a pull request. A reviewer may approve after a brief review, and no separate entry in `DECISIONS.md` is required.
2. For a pull request that changes code logic, the author must describe the change in `DECISIONS.md`, and the reviewer must record their review in the same file.

## 2026-12-14 — Evaluate with AI-generated standardized tests (PR #32)

**What:** The `/tests` page replaces the timed observation study as the evaluation method; the plan is in `docs/TEST_EVALUATION.md`.
- The AI writes one test per project from the sources that are connected now (GitHub, Notion, Discord; the facilitator ticks which). It uses true / false statements and "select all that apply" questions only, each citing the documents that hold its answer, with duplicates of the same fact removed. The test has a time limit. Data left over from disconnected sources and the practice scenario are not used.
- A team member reviews every question (true / false keys are a 正確 / 錯誤 toggle; multiple-selection questions can be cut to 3 options).
- Everyone takes the same test once, either with our tool beside the questions or with the original tools only; the two groups are compared (between groups, alternate assignment, at least 5 per group).
- Every question offers "I don't know", which is never correct and is reported as its own metric.
- Every question also has a 「這題我問了別人」 tick (asked a senior or anyone who knows the project). Asking is recorded, not forbidden; results show how often each group asked and the score without those questions.
- While an attempt runs, the rest of the app (ask and search page, Connect tools, model switch, the `/tests` page and the hidden pages) is locked; only the tool group's embedded ask panel works. The test counts down and submits itself when time is up; 立刻停止測驗 (clicked twice) discards an attempt so it is not counted.
- A results section shows, per test, the number of people in each group, mean / highest / lowest scores, "I don't know" answers, confident wrong answers, the difference between the groups, a score-distribution chart, a per-question chart, item analysis and a CSV.
- Tests can be exported and imported, so several computers run the same test at once; each computer's submitted results for one test are exported and merged on one computer (duplicates skipped).
- `/observer` and `/decisions` are hidden unless `SHOW_LEGACY_PAGES=true`; their code and APIs are kept. Tests and attempts are stored in two new tables. \

**Why:** Time to an answer depended on hand-made scenarios and a facilitator's judgement. A generated test gives every project the same kind of material, an automatic score and a per-question record, and the "I don't know" share shows when people cannot find an answer at all. One test for everyone (instead of two forms per person) keeps the material identical for both groups, and the lock keeps the baseline group from using the tool. True / false and multiple-selection questions with exact-match scoring and an explicit "I don't know" make guessing visible. \

**What the mainly change/improve** : new evaluation method and its `/tests` page; timed evaluation and decision log pages hidden \

**Led by:** @gdpps1028

**GitHub status:** @TTT426 approved [PR #32](https://github.com/TTT426/Group16/pull/32) and merged it into `main` on 2026-12-14 (`5cb03ed`).

## 2026-12-14 — Keep only the latest data of connected tools (PR #33)

**What:** An import of GitHub, Notion or Discord now replaces that tool's data instead of adding to it.
- After a complete import, documents of that tool that the import did not return are deleted (deleted issues, pages no longer shared, another repo or server). A failed import deletes nothing.
- Disconnecting a tool deletes its imported documents. Choosing another repo, Discord server or Notion connection deletes the old one's documents.
- Once any tool is connected, the practice scenario is deleted; on start, documents of tools that are no longer connected are deleted. The seeded evaluation workspace (`SEED_*`) counts as connected. With nothing connected, the practice scenario stays, and first-run seeding skips it when a tool is already connected in `.env`.
- Confirmed decisions are never touched. \

**Why:** Data from a disconnected Discord server still showed up in answers, search and generated test questions, and re-imports kept items that no longer exist. The tool should answer from what the team's tools contain now. \

**What the mainly change/improve** : imports replace instead of accumulate; disconnecting or switching a tool removes its data \

**Led by:** @gdpps1028

**GitHub status:** @TTT426 approved [PR #33](https://github.com/TTT426/Group16/pull/33) and merged it into `main` on 2026-12-14 (`d3371ba`).

## 2026-12-20 — 決策草稿版本檢查與衝突處理（PR #35）

**What:** 為 `Decision` 加入整數 `version` 欄位（新草稿從 `1` 起算），並對待確認草稿的修改與確認加入樂觀鎖版本檢查：
- 舊資料庫升級時，由 `add_missing_columns()` 補上 `decisions.version` 並回填既有資料為 `1`，確保舊草稿可正常讀取、修改與確認。
- `PATCH /api/decisions/{id}` 與 `POST /api/decisions/{id}/confirm` 皆要求帶入畫面上的 `version`。後端在同一筆交易中先以帶 `id`、`status = 'pending'`、`version = expected_version` 條件的 `UPDATE` 取得寫入權，再更新內容或寫入確認紀錄；版本不符回傳 `409 Conflict` 且保留目前內容與確認紀錄。修改成功時版本加一並清除舊確認。
- 共用 `api()` 拋錯時保留 `err.status`；`decisions.html` 的 `renderPending()` 顯示目前版本，收到 `409` 時停留在原畫面顯示衝突提示與「載入最新版」按鈕，保存衝突時在使用者選擇載入前保留未送出的輸入。 \

**Why:** 兩人同時開啟同一筆待確認草稿時，若其中一人修改內容並儲存，另一人若仍停留在舊畫面直接確認或儲存，會導致對錯誤版本按下確認或靜默覆蓋他人修改。使用整數版本號與條件式 `UPDATE` 可在不引入額外鎖表的情況下避免遺失更新與誤確認。 \

**Verification:** 原 PR 的 API 流程測試（13 passed）與後端 Ruff 通過，涵蓋舊版儲存和確認回 `409`、改版清除舊確認，以及舊版 SQLite 資料庫版本回填。雙視窗驗收見下方 GitHub 審閱紀錄。 \

**What the mainly change/improve** : 決策草稿版本檢查、舊資料庫版本回填與前端衝突提示 \

**Led by:** @boanhsu1213

## 2026-12-20 — Code steward review and merge for PR #35

**Outcome:** @hojinpongcs09-lab 的 GitHub 帳號於 17:10 核准 [PR #35](https://github.com/TTT426/Group16/pull/35)。@TTT426 於 17:28 合併至 `main`（`2949ceb`）。時間為台灣時間。

**Review evidence:** GitHub review 記載由 Codex 協助檢查 `409` 處理、條件式更新及遷移，並在隔離資料庫以兩個瀏覽器分頁重現 `v1` 確認遭拒、重新載入 `v2` 後可共同確認。該 review 明確說明，這些檢查由 Codex 執行，未記錄審閱者親自操作的驗收。

## 2026-12-20 — Single confirmed decision handoff export (PR #36)

**Led by:** @hojinpongcs09-lab

**What:** Add a confirmed-card download at `/api/decisions/{id}/export.md`, reusing the existing Markdown content renderer and appending the ID, creator, actual confirmers and timestamps. Preserve export-all unchanged.

**Why:** A handoff may need just one agreed decision. Reject pending records so the individual handoff artifact does not present a draft as agreed; return 404 for missing records. Use a deterministic ASCII attachment filename and UTF-8 content for Chinese text.

**Alternatives:** Client-side reconstruction would duplicate the server renderer; exporting every decision would require manual removal of unrelated records.

**AI use:** Codex (GPT-6) assisted with implementation and tests. The prompt/output summary is in `docs/prompts/cp3-single-decision-export.md`. The GitHub approval is recorded below. The change did not add database columns or dependencies.

**Verification:** The PR records API regression tests, backend lint, and browser download against an isolated database.

## 2026-12-20 — Code steward reviews: PR #36

**What:** @boanhsu1213 以 code steward 身分於 17:14 審閱並核准 [PR #36](https://github.com/TTT426/Group16/pull/36)，於 17:24 合併至 `main`（`9181dbb`）。時間為台灣時間。 \
**Outcome:** Approved and merged. \
**What the mainly change/improve:** 新增單筆已確認決策的 Markdown 匯出路由 `GET /api/decisions/{decision_id}/export.md`，於已確認決策卡片加入「匯出這筆決策」按鈕，並補齊單筆隔離、未確認拒絕（400）、不存在（404）與相容既有全部匯出的回歸測試 \
**More comment:** 檢閱所有改動檔案（`backend/app/api/decisions.py`、`backend/app/web/decisions.html`、`backend/tests/test_api_flows.py`、`DECISIONS.md`、`docs/prompts/cp3-single-decision-export.md`），確認：1) 未確認草稿回 `400`、不存在回 `404`，不影響既有 `/api/decisions/export.md`；2) 重用 `ds.to_markdown([decision])` 並補上 ID、建立者、實際確認者與 UTC 時間戳，以 UTF-8 與 `decision-{id}.md` 下載且不改動資料庫；3) 前端下載連結僅出現在 `renderConfirmed()`；4) 提醒（non-blocking）：`replace(tzinfo=UTC)` 假設資料皆為 UTC，且與 PR #35 合併時後合併者需於測試中的 `/confirm` 呼叫補上 `"version": 1`。 \
**PR author:** @hojinpongcs09-lab \
**Led by:** @boanhsu1213

**Integration follow-up:** PR #35 隨後合併，使確認 API 必須帶 `version`。單筆匯出的測試資料從建立決策的 API 回應取得版本，再帶入確認請求。

## 2026-12-20 — Let Uvicorn handle launcher shutdown on Windows

**What:** Run Uvicorn in the launcher process and let its reload supervisor manage the worker when `--reload` is enabled. Allow up to ten seconds for outstanding requests during graceful shutdown.

**Why:** The launcher previously used `terminate()` on a separate Uvicorn process after Ctrl+C. That could race Uvicorn's shutdown or interrupt its reload supervisor before it released the listening socket. Keeping shutdown under Uvicorn's control also preserves FastAPI's shutdown hooks.

**Verification:** On Windows, `start.bat --no-browser --port 8001` and the same command with `--reload` each passed two startup and shutdown cycles against an isolated database. `/health` returned HTTP 200 on port 8001 each time. A Windows console Ctrl+C event triggered Uvicorn's normal shutdown and left no listener on port 8001 after each stop.

**Led by:** @TTT426 with Codex assistance. Code steward review pending.

## 2026-12-21 — Code steward reviews: PR #38

**What:** @gdpps1028 reviewed and approved [PR #38](https://github.com/TTT426/Group16/pull/38) as code steward at 00:34. \
**Outcome:** Approved and merged. \
**What the mainly change/improve:** The test setup runs `Uvicorn` with its own process instead of terminating another server process, so `Ctrl+C` frees the port properly. \
**More comment:** Reviewed all changed files. Tested on Windows 11: two runs in normal mode and two runs with `--reload`. All runs successfully freed the port. \
**PR author:** @TTT426 \
**Led by:** @gdpps1028

## 2026-12-23 — Audit of connector credentials and access control (issue #24)

**Finding:** Group 4's CP2 peer review was filed as issues #22–#25 on 2026-11-24, each with an owner, a target date and a "done when" condition. [Issue #24](https://github.com/TTT426/Group16/issues/24): risk of leaking Notion and Discord credentials or imported private content. It is the only one of the four still open. \
**What:** Checked the current `main` (`311e6e6`) against the checklist in issue #24.

| Check | Result |
|---|---|
| Connect routes only answer this computer | Pass. Every route in `api/hub.py` and `api/connect_*.py` depends on `local_only`: the host must be `127.0.0.1`, `localhost` or `::1` (blocks DNS rebinding), and a request with another site's `Origin` is refused. The server itself binds to `127.0.0.1`. Covered by tests in `test_hub.py`, `test_connect_notion.py`, `test_connect_discord.py` and `test_connect_llm.py`. |
| Tokens never returned to the browser | Pass. Status routes return only whether a token is set and the account it belongs to; the tests above assert the token text is absent from responses. `/api/config` returns no secrets. |
| `.env` permissions | Partly. On macOS / Linux, every write by the app sets `.env` to `600`. On Windows nothing is changed; the file relies on the user-profile folder's default access rights. `.env` is git-ignored. |
| Tokens in logs and errors | Pass, not automated. The app logs no tokens; tokens are only sent in request headers, and error messages are built from the API's status and message. No test checks error texts for tokens. |
| Connector permissions | Pass. Discord: read-only (View Channels, Read Message History). GitHub: read access to Issues, Pull requests and Contents. Notion: only pages explicitly shared with the connection. Write access is needed only by the separate seed workspace, which refuses to run against the app's own repo, connection or server. |
| Other routes that change data (`POST /ingest`, `/api/tests`, `/api/decisions`) | Not exploitable cross-site, but not local-only. They accept JSON bodies only, so another website cannot send them without a CORS preflight, which the app does not allow (checked: a cross-site `text/plain` `POST /ingest` is rejected with 422). They do not check `Origin` the way the connect routes do. |

**Decision:** No code change before CP3. The leak-related items pass, and the two gaps need neither a fix before the evaluation nor a database change. Follow-ups, kept in issue #24: apply `local_only` (or an `Origin` check) to every route that changes data; restrict `.env` with an ACL on Windows; add a test that connector error messages never contain a token. \
**Why:** The tool runs only on the participant's own computer, and the checks that protect tokens are already enforced and tested. The remaining gaps are defense in depth. \
**AI use:** Claude Code (Claude Opus 5.5) read the code and ran the cross-site check; the findings are confirmed in the review of the PR that adds this entry. \
**Led by:** @gdpps1028
