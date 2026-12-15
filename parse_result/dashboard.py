"""Test result dashboard: merge every results file exported from /tests (step 4) and show them in one page.

    python parse_result/dashboard.py            # serve http://127.0.0.1:8770 and open it
    python parse_result/dashboard.py --out x.html   # write a static page instead

Every *.json under parse_result/results/ (subfolders too) is read again on each page load, so dropping in a new
file and refreshing the page is enough. Files that can't be used are listed in the terminal. Attempts are merged
by their id, so the same attempt in two files counts once. Disabled questions are never counted. Only the
standard library is used.
"""
from __future__ import annotations

import argparse
import json
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
APP_CSS = HERE.parent / "backend" / "app" / "web" / "app.css"
PAGE = {"/": ("dashboard.html", "text/html"), "/dashboard.css": ("dashboard.css", "text/css"),
        "/dashboard.js": ("dashboard.js", "text/javascript")}
DONT_KNOW = -1


def load(results_dir: Path) -> dict:
    """Read and grade every results file. Returns the tests, the graded attempts and notes on skipped files."""
    tests: dict[str, dict] = {}
    attempts: list[dict] = []
    seen: set[str] = set()
    notes = []
    paths = sorted(p for p in results_dir.rglob("*.json")
                   if "__MACOSX" not in p.parts and not p.name.startswith("._"))
    for path in paths:
        rel = str(path.relative_to(results_dir))
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            notes.append(f"{rel}：無法讀取（{exc.__class__.__name__}）")
            continue
        if not isinstance(data, dict) or data.get("format") != "group16-results" \
                or not isinstance(data.get("test"), dict):
            notes.append(f"{rel}：不是 /tests 匯出的結果檔，略過")
            continue
        t = data["test"]
        uid = str(t.get("uid") or rel)
        if uid not in tests:
            questions = [q for q in t.get("questions") or [] if isinstance(q, dict) and q.get("id")
                         and q.get("enabled", True)]
            tests[uid] = {"uid": uid, "title": t.get("title") or "（沒有名稱）", "questions": [
                {"id": q["id"], "type": q.get("type"), "answer": q.get("answer") or []} for q in questions]}
        test = tests[uid]
        for a in data.get("attempts") or []:
            if not isinstance(a, dict) or a.get("method") not in ("tool", "baseline") or not a.get("submitted_at"):
                continue
            if a.get("uid") in seen:
                continue
            seen.add(a.get("uid"))
            row = grade(test, a)
            if row is None:
                notes.append(f"{rel}：{a.get('participant')} 的測驗沒有啟用的題目，略過")
                continue
            row["file"] = rel
            attempts.append(row)
    for t in tests.values():
        for q in t["questions"]:
            q.pop("answer", None)  # the page doesn't need the key
    used = {a["test"] for a in attempts}
    return {"tests": [t for t in tests.values() if t["uid"] in used], "attempts": attempts, "notes": notes}


def grade(test: dict, a: dict) -> dict | None:
    """Same rules as the app: exactly the keyed options is correct; "I don't know" and no answer are wrong."""
    qs = test["questions"]
    if not qs:
        return None
    answers = a.get("answers") if isinstance(a.get("answers"), dict) else {}
    asked = set(a.get("asked") or [])
    items, correct, dont_know, n_asked, unaided_ok, unaided_n = {}, 0, 0, 0, 0, 0
    for q in qs:
        choice = (answers.get(q["id"]) or {}).get("choice")
        ok = isinstance(choice, list) and sorted(choice) == sorted(q["answer"])
        correct += ok
        dont_know += choice == DONT_KNOW
        was_asked = q["id"] in asked
        n_asked += was_asked
        if not was_asked:
            unaided_n += 1
            unaided_ok += ok
        mark = "" if choice is None else "idk" if choice == DONT_KNOW else str(int(ok))
        items[q["id"]] = mark + ("+asked" if was_asked else "")
    total = len(qs)
    try:
        secs = (datetime.fromisoformat(a["submitted_at"]) - datetime.fromisoformat(a["started_at"])).total_seconds()
    except (KeyError, TypeError, ValueError):
        secs = None
    activity = a.get("activity") or {}
    pct = lambda x, n: round(100 * x / n, 1) if n else None  # noqa: E731
    return {"uid": a.get("uid"), "test": test["uid"], "participant": str(a.get("participant") or "?"),
            "method": a["method"], "correct": correct, "total": total, "percent": pct(correct, total),
            "dont_know": dont_know, "dont_know_percent": pct(dont_know, total),
            "asked": n_asked, "asked_percent": pct(n_asked, total), "unaided_percent": pct(unaided_ok, unaided_n),
            "duration_s": round(secs, 1) if secs is not None else None,
            "minutes": round(secs / 60, 2) if secs is not None else None,
            "confidence": a.get("confidence"), "ai_questions": int(activity.get("ai_questions") or 0),
            "searches": int(activity.get("searches") or 0), "source_clicks": int(activity.get("source_clicks") or 0),
            "submitted_at": a.get("submitted_at"), "items": items}


def read(name: str) -> str:
    return (HERE / name).read_text(encoding="utf-8")


def app_css() -> str:
    return APP_CSS.read_text(encoding="utf-8") if APP_CSS.exists() else ""


def data_json(results_dir: Path) -> str:
    data = load(results_dir)
    for note in data.pop("notes"):
        print(f"  skipped: {note}")
    return json.dumps(data, ensure_ascii=False)


def single_page(results_dir: Path) -> str:
    """One self-contained HTML file: the CSS, the data and the script inlined."""
    payload = data_json(results_dir).replace("<", "\\u003c")
    return (read("dashboard.html")
            .replace('<link rel="stylesheet" href="app.css">', f"<style>\n{app_css()}</style>")
            .replace('<link rel="stylesheet" href="dashboard.css">', f"<style>\n{read('dashboard.css')}</style>")
            .replace('<script src="dashboard.js" defer></script>',
                     f"<script>window.DASHBOARD_DATA = {payload};</script>\n"
                     f"<script defer>\n{read('dashboard.js')}</script>"))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", type=Path, default=HERE / "results", help="folder with the results files")
    ap.add_argument("--port", type=int, default=8770)
    ap.add_argument("--out", type=Path, help="write a static HTML page here instead of serving")
    ap.add_argument("--no-open", action="store_true", help="don't open the browser")
    args = ap.parse_args()
    results_dir = args.dir.resolve()
    if not results_dir.is_dir():
        raise SystemExit(f"No folder {results_dir}")
    if args.out:
        args.out.write_text(single_page(results_dir), encoding="utf-8")
        print(f"Wrote {args.out}")
        return

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            path = self.path.split("?")[0]
            if path in PAGE:
                name, kind = PAGE[path]
                text = read(name)
            elif path == "/app.css":
                text, kind = app_css(), "text/css"
            elif path == "/data.json":
                text, kind = data_json(results_dir), "application/json"
            else:
                self.send_error(404)
                return
            body = text.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", f"{kind}; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    url = f"http://127.0.0.1:{args.port}/"
    print(f"Reading {results_dir}\nDashboard: {url}  (Ctrl+C to stop)")
    if not args.no_open:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
