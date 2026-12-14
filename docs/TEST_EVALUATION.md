# Evaluation plan: generated standardized tests

**Question.** Does the Context Engine help a newcomer find correct answers about a project spread across GitHub,
Notion and Discord, compared with the tools the team already uses?

**Measure.** For each project, the AI writes one standardized test from the data of the connected sources. Every
participant takes the **same test**. Half of them may use our tool (**tool group**: AI answers and integrated search
beside the questions); the other half may only use the original GitHub, Notion and Discord (**baseline group**).
The primary result is the **score difference between the two groups**. The share of **"I don't know"** answers is
the second key result: it shows how often a participant could not find an answer at all. Time, confidence and
confident wrong answers are secondary results.

Everything below runs on the `/tests` page (測驗 in the navigation). Code: `backend/app/evaluation/testgen.py`
(tests, attempts, scores), `backend/app/api/tests.py`, `backend/app/api/test_lock.py` (the lock during an attempt),
`backend/app/web/tests.html`, `backend/app/web/take-test.html`.

This plan replaces the timed observation study on `/observer`. That page and the decision log are hidden by
default; `SHOW_LEGACY_PAGES=true` in `.env` brings them back. Test attempts still create observation sessions, so
the tool group's AI questions, searches and opened sources are logged the same way.

## 1. Test material (per project)

A *project* is what is connected on `/connect`: one GitHub repo, the Notion pages shared with the connection, and
one Discord server. For each project:

1. Connect the project's GitHub, Notion and Discord on `/connect` and import them.
2. On `/tests` → **1. 出題**, the page lists only the sources that are connected now, with the number of documents
   imported from each. Tick the sources to use, and set the test name, the number of questions (**12–20**), the
   time limit (about **1 minute per question**), the question types and the language.

   Only documents of the sources that are connected now are used. Data left over from a source that was
   disconnected, or from another repo or Discord server, is ignored, and so is the built-in practice scenario.
3. The generator writes two question types only:
   - **True / false:** one statement about the project. About half are false; a false statement changes one
     specific detail (a name, number, reason, decision, date, PR or module) to another value that is plausible for
     this project.
   - **Multiple selection:** "select all that apply", with 4–6 options of which at least one is right and at least
     one is wrong. The number of right options varies.

   A question counts as correct only when the chosen options equal the key exactly. Every question also offers
   **"I don't know / could not find it"**, which is never correct and is counted separately.
4. Further rules the generator follows:
   - it deals the documents into batches, so each batch mixes all the chosen tools;
   - it asks about things a newcomer needs to know, such as owners, reasons, current status, requirements and
     which PR fixed what, and prefers questions that combine two tools;
   - it rejects any question that has no valid source citation, an invalid key, duplicate options, or a key that is
     "all options" or "none";
   - it shuffles the options of multiple-selection questions;
   - one extra model call finds questions that ask the same fact (written by different batches from different
     documents) and keeps one of each group, so no fact is counted twice and no question gives away another.
5. **Human review (required)**, on `/tests` → **2. 審查題目**. A team member who knows the project opens every
   question's sources and checks:
   - the key is correct and current (for true / false: the statement is clearly true or clearly false);
   - for multiple selection, every option is clearly right or clearly wrong;
   - the question cannot be answered from general knowledge.

   Questions are collapsed by default, so a participant nearby does not see the key; 全部展開 / 全部收合 opens or
   closes all of them. Edit (a true / false key is a 正確 / 錯誤 toggle; a multiple-selection question can be cut
   down to 3 options) or untick questions that fail, or add a question by hand. Record how many were edited, dropped or added; this is
   itself a result about AI-generated tests. Freeze the test before the first participant.

The same procedure on every project keeps the tests standardized: same generator, same question types, same review
checklist and same scoring.

## 2. Participants and design

- **Participants:** students who did **not** work on the project being tested (true newcomers), at least **10 per
  project, 5 in each group**. Group members of the project may only review questions.
- **Design:** between groups. Everyone takes the same test once:

  | Group | May use |
  |---|---|
  | Tool | This app, embedded beside the questions (AI answers and integrated search) |
  | Baseline | Only the original GitHub repo, Notion pages and Discord server |

  Assign people to the groups **alternately** in the order they arrive (P01 tool, P02 baseline, P03 tool, …), so
  the groups stay the same size and arrival order cannot favour one group.
- Each person takes the test only once: someone who has seen the questions cannot be a fair participant again.

## 3. Procedure (about 20 minutes per participant)

1. Explain the task (2 min): find the answers in the project; choose "I don't know" instead of guessing; a
   multiple-selection question needs all right options and no wrong one; if you ask a senior or anyone else who
   knows the project about a question, tick **「這題我問了別人」** on that question.
2. The facilitator goes to `/tests` → **3. 開始測驗**, picks the test, enters the participant's name or code and
   chooses whether they may use the tool. The test opens in a new tab; the participant presses 開始.
3. **While the attempt runs, the rest of the app is locked** on that computer: the ask / search page, Connect tools,
   switching the AI model, the facilitator's `/tests` page (it shows the key) and the hidden pages all answer
   "測驗進行中". The tool group can still use the ask panel embedded beside the questions; the baseline group cannot
   reach this app at all and uses the GitHub, Notion and Discord tabs. The lock ends when the attempt is submitted,
   or two minutes after the time limit if it was never submitted.
4. The test counts down the time limit and **submits automatically** when time is up. To abandon an attempt (wrong
   participant or group, a broken session), press 立刻停止測驗 and then 確定？: the attempt is deleted, is not counted
   in the results, and the lock ends at once.
5. Before submitting, the participant may rate "how sure are you overall" (1–5).
6. One open question afterwards: "When did the tool (or the original tools) help or mislead you?"

Facilitator rules: give no hints, and note any technical problem. If a participant asks someone, make sure they
tick it on that question; asking is recorded, not forbidden, because in a real team a newcomer would ask too. Unanswered questions count as wrong (they are not
counted as "I don't know").

## 4. Metrics

| Metric | Source | Role |
|---|---|---|
| **Score %** (correct / questions in the test), per group | automatic | **Primary** |
| Difference between groups: tool mean − baseline mean | automatic (results) | **Primary** |
| **"I don't know" %** per attempt, and its difference between groups | automatic | **Key secondary**: the answer could not be found |
| **Asked someone %** (questions ticked 「這題我問了別人」) per attempt, and its difference between groups | automatic | Secondary: does the tool reduce how often newcomers need to ask a senior? |
| Score without the questions the participant asked about ("unaided" score), and its difference between groups | automatic | Robustness: is the score gain the tool's, not the senior's? |
| Time to submit (minutes) | automatic | Secondary |
| Confident wrong answers: wrong answers (not "I don't know") in attempts rated 4–5 | automatic | Secondary: was the participant misled? |
| AI questions, searches, sources opened (tool group) | event log | Process: did people check the citations? |
| Per-question correct, "I don't know" and "asked someone" counts by group | results → item analysis | Test quality |
| Questions edited, dropped or added in review | review notes | Quality of AI-generated tests |

## 5. Success criteria (fixed before testing)

The tool counts as effective on a project if **all** of the following hold:

1. At least **5 participants in each group** submit the test.
2. The tool group's **mean score is at least 20 points higher** than the baseline group's, and the difference is
   significant in a one-sided **Mann–Whitney U** test at p < 0.05.
3. The tool group's mean **"I don't know" share is lower** than the baseline group's. A lower score with fewer
   "I don't know" answers would mean the tool makes people guess, so criteria 2 and 4 must hold as well.
4. **Confident wrong answers** (attempts rated 4–5) are no more frequent in the tool group: the AI must not mislead
   people.
5. The tool group's median time is **not longer** than the baseline group's.
6. After review, **at least 80% of the generated questions** were kept without changes to the key.

If a criterion is missed, report the result as inconclusive or negative with the observed causes. Do not change
thresholds or drop questions after seeing the scores. Exception: a question that turns out to have a wrong key is
fixed for everyone, which re-grades all attempts automatically, and the fix is reported.

## 6. Analysis

- `/tests` → **4. 測驗結果** shows, for the chosen test: how many people in each group submitted, each group's
  mean, median, highest and lowest score, "I don't know" answers, questions asked about and the unaided score,
  time and confident wrong answers, the
  difference between the groups, a chart of the score distribution and a chart of each question's correct rate
  per group.
- Download the **CSV** per test: one row per attempt, with the group in the `method` column (`tool` or
  `baseline`). Each question column holds `1` (correct), `0` (wrong), `idk` ("I don't know") or empty (not
  answered); `+asked` is appended when the participant asked someone about that question.
- Main test: **Mann–Whitney U** on the two groups' scores (small groups, not normally distributed). Report both
  medians, the difference of the means, and the effect size (rank-biserial correlation). Report the "I don't know"
  share the same way.
- Groups are small, so a difference between the people in the two groups can matter. Note anything that could
  favour one group (for example, someone who had seen the repo before) and report it.
- Report the score difference both with and without the questions people asked about. If the gain only holds
  with them, it comes from the people asked, not from the tool.
- Report results separately for true / false and multiple-selection questions. True / false has a 50% guessing
  rate, so a gain that only appears there is weaker evidence.
- Compare across projects: does the gain hold for every project, or only for some (e.g. Discord-heavy ones)?
- Item analysis:
  - a question that **everyone answers correctly in both groups** or **nobody answers correctly in either** does
    not separate the groups; report it and fix it in the next test version;
  - a question that the tool group gets right but the baseline group gets wrong (or answers "I don't know") is
    evidence for the cross-tool value;
  - check whether these are mostly the cross-tool questions.

## 7. Threats to validity and how the design handles them

| Threat | Mitigation |
|---|---|
| The AI writes questions that favour the AI | Answers must be stated in a cited document; human review; the same documents are reachable by the baseline group |
| The two groups differ in skill | Alternate assignment; report group sizes and anything unusual; compare across several projects |
| Small groups | At least 5 per group; non-parametric test; effect size and per-question results, not only a p-value |
| Guessing (50% on true / false) | "I don't know" on every question, reported separately; exact-match scoring on multiple selection; per-type analysis; confidence rating |
| Baseline participants use the tool anyway | The app is locked during their attempt (`api/test_lock.py`) |
| Participants know the project | Recruit only non-members |
| Baseline participants lack access to the data | Give read access to the repo, Notion pages and Discord channels before the session, and check it with a warm-up question |
| Questions come from stale data | Only sources connected now are used; data from disconnected sources is ignored |
| Generated key is wrong | Required review; editing the key re-grades every attempt |

## 8. How to run it

```bash
./start.sh            # Windows: start.bat   (opens http://127.0.0.1:8001)
```

1. `/connect`: connect GitHub, Notion, Discord, and an AI model (Claude Code, an API key or Ollama). Then import.
2. `/tests`, step 1: choose the sources and settings, then generate the test (under a minute with Claude).
3. `/tests`, step 2: review every question.
4. `/tests`, step 3: start an attempt for each participant, alternating the groups. The results below the form
   update as people submit; download the CSV for analysis.

The lock is per app, so run one attempt at a time on each computer, with the app running on that computer.

**Several computers at once.** Generate and review the test on one computer, then **匯出測驗** (step 2) and
**匯入測驗** on every other computer. Each computer must have the same sources imported, or the tool group cannot
find the answers there. After testing, on each computer choose the test in step 4 and **匯出結果**: the file holds
only that test and its submitted attempts. On the computer used for the analysis, **匯入並合併結果** with each file.
Attempts of the same test are merged into one data set (a file imported twice is not counted twice), and a test
that is not there yet is added from the results file. Scores always use the key on the computer doing the analysis,
so fix keys there before reporting.

The results stay in the app's database: keep it until the analysis is done, and download each test's CSV when
testing ends.
