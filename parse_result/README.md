# Test result dashboard

Merges every results file exported from `/tests` (step 4, 匯出結果) and shows them in one page, in the app's style.

```
parse_result/
├── dashboard.py     # reads and grades the files, serves the page (Python standard library only)
├── dashboard.html   # the page
├── dashboard.css    # its styles, on top of the app's backend/app/web/app.css
├── dashboard.js     # draws the cards, charts and table from data.json
└── results/         # put the exported .json files here (subfolders are fine)
```

```bash
python3 parse_result/dashboard.py              # serves http://127.0.0.1:8770 and opens it
python3 parse_result/dashboard.py --out x.html # or write one self-contained HTML file
```

Options: `--dir` another results folder, `--port`, `--no-open`.

- The files are read again on every page load: add a file, refresh the page.
- The same attempt in two files counts once (matched by its id). Files that can't be used are listed in the
  terminal.
- Grading is the same as the app: a question is right only when exactly the keyed options were chosen; only enabled
  questions count. Disabled questions are never counted; a test with every question disabled is skipped
  (listed under 讀取的檔案).
- The page always covers every test. With several tests, a table also compares the groups within each test,
  because different tests aren't equally hard.

The four headline metrics, baseline (不能使用工具) → tool (可以使用工具):

| Metric | How it's computed | Better when |
|---|---|---|
| 平均分數 (out of 100) | mean of each attempt's percent correct | higher |
| 「不知道」 (% of answers) | mean of each attempt's share of "I don't know" answers | lower |
| 問了別人 (% of answers) | mean of each attempt's share of questions they asked someone about | lower |
| 作答時間中位數 (minutes) | median of submit time − start time | lower |

The results files contain the answer key and participants' answers: keep them out of git and away from people who
haven't taken the test.
