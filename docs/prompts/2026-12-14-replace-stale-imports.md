# Keep only the latest data of connected tools

**Tool/model:** Claude Code (Claude Opus 5.5)

**Prompt summary:** While testing the generated-test feature, the user saw questions about Discord although Discord was disconnected. They asked that, for the connections tab, only sources that are connected now are kept, and that the data of disconnected sources is not saved. Then: "even connected, we should only use the latest imported data, don't keep the old and outdated one", as its own branch.

**AI output:**
- `ingest/pipeline.py`: `replace_source` (an import keeps only what it returned, plus deletes the practice scenario), `delete_source`, `delete_scenario`, `prune_unconnected` and `connected_prefixes`.
- The import routes and `POST /ingest` replace instead of add; the disconnect routes delete the tool's documents; choosing another repo, Discord server or Notion connection deletes the old data; the app prunes leftovers on start.
- `scripts/ingest.py`: real-tool imports replace too; `--if-empty --scenario` does not load the practice scenario when a tool is already connected in `.env`.
- The connect pages show how many outdated documents an import removed, and the disconnect / switch prompts say the data will be deleted.
- Tests in `backend/tests/test_replace_imports.py`. The connect route tests now use the test database and test settings instead of the real `.env`.

**Verification by AI:** `pytest` and `ruff` pass. Ran the start-up pruning on a copy of the user's database (GitHub and Notion connected, Discord disconnected): the team's 20 GitHub and 1 Notion documents stayed; the 51 Discord documents and the practice scenario's GitHub and Notion documents were removed, with no orphaned chunks.

**Decision:** Proposed; the steward reviews before merge. Recorded in `DECISIONS.md`.
