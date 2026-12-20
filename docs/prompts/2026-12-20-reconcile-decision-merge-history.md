# Reconcile decision PR history

**Tool and model** OpenAI Codex (GPT-6).

**Prompt** Check the merged GitHub `main` branch and update `DECISIONS.md` to match the repository history.

**AI output** Reconciled the recorded statuses with GitHub PR and review data. Updated the single-decision export regression test to use the version returned by the create API when confirming the test decision. The final merge of PRs #36 and #35 had left that test sending the older request format.

**Verification** On the merged branch before this follow-up, the export regression failed at confirmation because the request lacked `version`. With the test updated, pytest reported 191 passed and one optional real-embedding test skipped. Ruff and `git diff --check` passed. The GitHub record was checked for PRs #32, #33, #35 and #36. Human review is pending.

**Decision** Proposed for team review.
