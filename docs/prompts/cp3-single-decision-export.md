# Single confirmed decision Markdown export

Tool: Codex (GPT-6). User requested implementation of task B, opening a PR, and review of PR35.
Task B attachment was not available; scope follows the supplied goal: download one confirmed decision from its card while retaining export-all.

AI implemented a read-only confirmed-only download route using the existing Markdown renderer, a confirmed-card link, and regression checks for isolation, rejected drafts/missing IDs, UTF-8, attachment filename, repeat downloads, unchanged records and export-all.
No data schema or dependency change. Human code review and browser download verification remain pending; no human validation is claimed.
