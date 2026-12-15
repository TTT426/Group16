# Results dashboard over every exported test result

**Tool/model:** Claude Code (Claude Opus 5.5)

**Prompt summary:** The user asked for a simple script that parses every `.json` results file in a `results` folder and shows a website matching the current `/tests` step 4 UI, with the change from not using the tool to using it on four metrics: mean score (out of 100), "I don't know" (percentage of answers), asked someone (percentage of answers) and median time (minutes). Follow-ups: put it in a `parse_result` folder with the existing results; ignore disabled questions in every case (a test with every question disabled was briefly scored on all its questions, then that was removed); drop the header, title, heading, test picker and the two collapsible sections; split the page into HTML, CSS and JS.

**AI output:**
- `parse_result/dashboard.py`: reads and grades the files, serves the page and `data.json` on 127.0.0.1, or writes one HTML file with `--out`; lists unusable files in the terminal.
- `parse_result/dashboard.html`, `dashboard.css`, `dashboard.js`: the page; it loads the app's `app.css` and reuses step 4's chart drawing.
- `parse_result/README.md`, a pointer in `README.md`, and a `.gitignore` rule for `parse_result/results/`.
- `backend/tests/test_results_dashboard.py`: checks the dashboard's grading against `testgen.grade`, de-duplication, skipped files, and that the page carries no answer key.

**Verification by AI:** `pytest` and `ruff` pass. Rendered the page in headless Chromium, served and as a single file, with the P01 / P02 pilot results: the numbers match their READMEs (60 → 60, "I don't know" 20% → 0%, asked 20% → 20%, median time 3.5 → 10.9 minutes). Also checked two tests at once and a duplicate file.

**Decision:** Proposed; the steward reviews before merge. Recorded in `DECISIONS.md`.
