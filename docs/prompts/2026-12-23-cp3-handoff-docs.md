# CP3 handoff README and Phase 3 decisions

**Tool/model:** Claude Code (Claude Opus 5.5)

**Prompt summary:** For CP3, the user asked for a handoff README that lets a new engineer clone the repository and run the project without asking anyone ("API keys are set as environment variables: the README names the variable, never a key"), and for `DECISIONS.md` to be complete through Phase 3, including refinements after CP2 feedback. The user chose English, a split into the README plus linked guides, and pointed to the CP2 feedback in the GitHub issues, asking to also evaluate the open one (#24). The results dashboard was left out.

**AI output:**
- `README.md` rewritten in English: requirements, quick start with the expected result, first use on the practice scenario, choosing an AI model, configuration by environment variable (names only), tests and lint with the expected result, troubleshooting, repository layout, links.
- `docs/USER_GUIDE.md`: every page, moved and translated from the old README.
- `docs/DEVELOPMENT.md`: architecture, code map, manual install, all settings, API, command-line import, seeding, scripts, contributing.
- `DECISIONS.md`: one entry per CP2 peer-review issue, placed where each was resolved (#23 and #22 on 2026-11-28, #25 on 2026-11-29), and the audit for the still-open issue #24 (2026-12-23). Each says it was recorded on 2026-12-23. The user split an earlier combined CP2 entry into these and removed draft entries for PR #37.

**Verification by AI:** A fresh clone of `main` (`311e6e6`) started with `./start.sh --dev --no-browser` on Linux: packages and the embedding model installed, the practice scenario loaded (13 documents), `/health`, `/`, `/tests`, `/connect` and search returned 200; `pytest` gave 193 passed, 1 skipped, and `ruff check .` passed. Every UI label, setting and command named in the new docs was checked against the code. The issue #24 cross-site check sent a `text/plain` `POST /ingest` with a foreign `Origin` through FastAPI's test client (rejected, 422).

**Decision:** Documentation-only change: reviewed by a steward before merge (team rule of 2026-11-29). The `DECISIONS.md` entries record decisions made during Phase 3.
