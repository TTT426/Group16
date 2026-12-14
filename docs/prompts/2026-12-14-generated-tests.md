# Generated standardized tests (/tests) and hiding the timed evaluation

**Tool/model:** Claude (Opus 5.5): two sessions in the Claude app, then Claude Code to merge them.

**Prompt summary:**
- Session A was asked to hide the timed evaluation without deleting it, and to build a web page where a test can be created and run at once against the imported data.
- Session B was asked to build an evaluation in which the AI generates a standardized test for each project (repo + Discord + Notion). Users answer it with both methods, and the scores measure the tool's effect.
- Claude Code was then asked to merge both into one branch and PR and fix any issues. During the merge, the user asked for true / false and multiple-selection questions only, with an "I don't know" option on every question that also serves as a metric.
- After trying it on the team's data, the user asked for a simpler design:
  - one test for everyone (no forms A / B), with some people allowed to use the tool and some not, and the two groups compared;
  - the create step lists only the connected sources, with a checkbox each, plus the test name, number of questions, time limit and question types (no practice-scenario option, no project label);
  - the AI dry run removed;
  - starting an attempt asks only for the name and whether the tool is allowed, and the rest of the app (search, Connect tools, model switch) is blocked during the attempt;
  - in review, a 正確 / 錯誤 toggle (green / red) for true / false keys, and multiple-selection questions that can be cut to 3 options.
- Then: a test picker in step 3; questions collapsed by default with expand / collapse all; export / import of tests so several computers can run one test at once; a fourth section with the results of one chosen test (group sizes, highest / lowest scores, "I don't know" counts, charts); and export / import of one test's results, merged with the results already there.
- Then: a per-question tick for "I asked a senior (or someone who knows the project)", added to the analytics.
- Then: a stop button on the test page that needs two clicks (立刻停止測驗 → 確定？) and does not add the attempt to the results.

**AI output:**
- **From session A:**
  - `SHOW_LEGACY_PAGES`, which hides `/observer`, `/decisions` and the decision-draft box;
  - a run engine that let the AI answer a test in several modes; it was adapted as an "AI dry run" and later removed at the user's request.

  Not kept from A: hand-written question suites with free-text answer points and JSON file storage. The generated test, its review step and manual questions cover these, and the database keeps tests and attempts together.
- **From session B:**
  - test generation with sources, review, participant attempts with timer, autosave and logging (its forms A / B and paired analysis were later replaced by one test and two groups);
  - per-method results, item analysis and CSV;
  - the plan in `docs/TEST_EVALUATION.md`.
- **Added during the merge:**
  - the UI moved to Chinese;
  - the true / false and multiple-selection types with exact-match scoring;
  - the "I don't know" share as a metric;
  - an extra model call that removes questions asking the same fact;
  - confident wrong answers per method, manual questions, and 404 for missing items;
  - in the redesign: connected-source detection, the time limit with countdown and automatic submission, the between-group results, and the lock during an attempt (`api/test_lock.py`);
  - test and results files with stable ids, so merging skips duplicates, and the charts drawn in plain SVG with a colour-blind-checked pair of colours.

**Verification by AI:**
- `pytest` and `ruff` pass at every commit.
- Ran in a sandbox (separate `.env` and database) with the real Claude CLI on the practice scenario:
  - with GitHub and Discord marked as connected (Notion not), generated a 6-question test with a 6-minute limit from those two sources only, with 4 same-fact duplicates removed;
  - completed sample attempts in both groups and checked the lock;
  - stopped an attempt with 立刻停止測驗 → 確定？ in headless Chromium: one click only arms it (and it resets after 4 s), the second deletes the attempt and unlocks the app;
  - checked the pages in headless Chromium.

Not tested with the team's real project data or with real participants.

**Decision:** Proposed; the steward reviews the method and the code before merge. The method change is recorded in `DECISIONS.md`.
