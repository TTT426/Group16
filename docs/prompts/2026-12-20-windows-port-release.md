# Windows launcher port release

**Tool and model** OpenAI Codex (GPT-6).

**Prompt** Start a PR branch from `main`. Fix Windows shutdown and verify that Ctrl+C frees the original port and the next startup can reuse it. Record the decision in `DECISIONS.md`.

**AI output** Run Uvicorn in the foreground after environment setup, let Uvicorn manage its worker in reload mode, and bound the graceful request drain. Add a launcher regression test for both modes.

**Verification** Two Windows Ctrl+C cycles each with normal startup and `--reload` released and reused port 8001. Pytest reported 190 passed and 1 skipped. Ruff and `git diff --check` passed. Human verification and code steward review are pending.

**Decision** Proposed for team review.
