// Test result dashboard: every attempt from every results file, baseline (no tool) vs tool.
// Data comes from data.json, which dashboard.py builds from parse_result/results/ on each load.

const METHOD = { tool: "可以使用工具", baseline: "不能使用工具" };
const COLOR = { tool: "#257de0", baseline: "#f47230" };
const TYPE = { true_false: "是非", multi_select: "複選" };
const GROUPS = ["tool", "baseline"];

// ---------------------------------------------------------------- helpers

const $ = (id) => document.getElementById(id);

function h(tag, attrs = {}, ...children) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v !== null && v !== undefined && v !== false) el.setAttribute(k, v === true ? "" : v);
  }
  for (const c of children.flat()) {
    if (c !== null && c !== undefined && c !== false) el.append(c instanceof Node ? c : document.createTextNode(String(c)));
  }
  return el;
}

const round1 = (v) => (v === null ? null : Math.round(v * 10) / 10);
const mean = (xs) => (xs.length ? round1(xs.reduce((a, b) => a + b, 0) / xs.length) : null);
function median(xs) {
  if (!xs.length) return null;
  const s = [...xs].sort((a, b) => a - b);
  const m = s.length >> 1;
  return round1(s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2);
}
const fmt = (v, unit = "") => (v === null || v === undefined ? "—" : `${v}${unit}`);
function formatDuration(seconds) {
  if (seconds === null) return "—";
  const s = Math.round(seconds);
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}
const byGroup = (rows, g) => rows.filter((r) => r.method === g);

// ---------------------------------------------------------------- the four metrics

// `higher`: whether a bigger number is better. Values are per group, over all attempts.
const METRICS = [
  { name: "平均分數", sub: "滿分 100", unit: "", delta: " 分", higher: true, max: 100,
    of: (rs) => mean(rs.map((r) => r.percent)) },
  { name: "「不知道」", sub: "佔作答的百分比", unit: "%", delta: " 個百分點", higher: false, max: 100,
    of: (rs) => mean(rs.map((r) => r.dont_know_percent)) },
  { name: "問了別人", sub: "佔作答的百分比", unit: "%", delta: " 個百分點", higher: false, max: 100,
    of: (rs) => mean(rs.map((r) => r.asked_percent)) },
  { name: "作答時間中位數", sub: "分鐘", unit: " 分", delta: " 分鐘", higher: false, max: null,
    of: (rs) => median(rs.filter((r) => r.minutes !== null).map((r) => r.minutes)) },
];

function verdict(m, d) {
  if (d === null) return h("span", { class: "flat" }, "—");
  if (d === 0) return h("span", { class: "flat" }, "持平");
  const better = m.higher ? d > 0 : d < 0;
  return h("span", { class: better ? "ok" : "bad" }, better ? "改善" : "變差");
}

function metricCard(m, rows) {
  const v = { tool: m.of(byGroup(rows, "tool")), baseline: m.of(byGroup(rows, "baseline")) };
  const d = v.tool === null || v.baseline === null ? null : round1(v.tool - v.baseline);
  const max = m.max ?? Math.max(1, v.tool ?? 0, v.baseline ?? 0);
  const line = (g) => [
    h("span", { class: "small" }, METHOD[g]),
    h("div", { class: "track" }, h("div", { class: `fill ${g}`, style: `width:${v[g] === null ? 0 : (100 * v[g]) / max}%` })),
    h("span", { class: "small" }, fmt(v[g], m.unit)),
  ];
  return h("div", { class: "panel metric" },
    h("div", {}, h("span", { class: "name" }, m.name), h("span", { class: "sub small muted" }, m.sub)),
    h("div", { class: "big-num" }, `${fmt(v.baseline)} → ${fmt(v.tool)}`),
    h("div", { class: "pair" }, line("baseline"), line("tool")),
    h("div", { class: "change" },
      h("span", { class: "delta" }, d === null ? "—" : `${d > 0 ? "+" : ""}${d}`),
      h("span", { class: "small muted" }, d === null ? "兩組都有人才會比較" : m.delta),
      verdict(m, d)));
}

// ---------------------------------------------------------------- charts (same drawing as /tests step 4)

const SVG = "http://www.w3.org/2000/svg";
function s(tag, attrs = {}, ...children) {
  const el = document.createElementNS(SVG, tag);
  for (const [k, v] of Object.entries(attrs)) if (v !== null && v !== undefined) el.setAttribute(k, v);
  for (const c of children.flat()) if (c !== null && c !== undefined) el.append(c instanceof Node ? c : document.createTextNode(String(c)));
  return el;
}

// A bar anchored to the baseline with a 4px rounded top.
function bar(x, y, w, hgt, color) {
  if (hgt <= 0) return null;
  const r = Math.min(4, w / 2, hgt);
  return s("path", { fill: color,
    d: `M${x},${y + hgt}V${y + r}Q${x},${y} ${x + r},${y}H${x + w - r}Q${x + w},${y} ${x + w},${y + r}V${y + hgt}Z` });
}

// Grouped bars: per category a tool bar and a baseline bar, with a hover tooltip.
function groupedBars({ title, categories, values, yMax, yTicks, yFormat, xLabel, tip }) {
  const W = 520, H = 230, L = 40, R = 8, T = 10, B = 40;
  const plotW = W - L - R, plotH = H - T - B;
  const slot = plotW / categories.length;
  const bw = Math.max(3, Math.min(22, (slot - 8) / 2 - 1));
  const y = (v) => T + plotH - (v / yMax) * plotH;
  const svg = s("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": title });
  for (const t of yTicks) {
    svg.append(
      s("line", { x1: L, x2: W - R, y1: y(t), y2: y(t), stroke: t === 0 ? "#c8d3d1" : "var(--grid)", "stroke-width": 1 }),
      s("text", { x: L - 6, y: y(t) + 4, "text-anchor": "end" }, yFormat(t)));
  }
  const tipEl = h("div", { class: "tip", hidden: true });
  categories.forEach((c, i) => {
    const cx = L + slot * i + slot / 2;
    GROUPS.forEach((g, j) => {
      const v = values[g][i];
      svg.append(bar(j === 0 ? cx - bw - 1 : cx + 1, y(v), bw, y(0) - y(v), COLOR[g]));
    });
    if (categories.length <= 16 || i % Math.ceil(categories.length / 16) === 0) {
      svg.append(s("text", { x: cx, y: H - B + 14, "text-anchor": "middle" }, c));
    }
    const hit = s("rect", { class: "hit", x: L + slot * i, y: T, width: slot, height: plotH });
    hit.addEventListener("mouseenter", () => {
      tipEl.replaceChildren(...tip(i).map((line) => h("div", {}, line)));
      tipEl.style.left = `${(cx / W) * 100}%`;
      tipEl.style.top = `${(T / H) * 100}%`;
      tipEl.hidden = false;
    });
    hit.addEventListener("mouseleave", () => (tipEl.hidden = true));
    svg.append(hit);
  });
  svg.append(s("text", { x: L + plotW / 2, y: H - 6, "text-anchor": "middle" }, xLabel));
  return h("div", { class: "viz" }, h("h3", {}, title), svg, tipEl);
}

function niceTicks(max) {
  const top = Math.max(1, max);
  const step = top <= 5 ? 1 : Math.ceil(top / 5);
  const ticks = [];
  for (let t = 0; t <= top + step - 1; t += step) ticks.push(t);
  return { ticks, max: ticks[ticks.length - 1] };
}

function scoreChart(rows) {
  const bands = Array.from({ length: 10 }, (_, i) => i);
  const label = (b) => (b === 9 ? "90–100" : `${b * 10}–${b * 10 + 9}`);
  const count = (g) => bands.map((b) => byGroup(rows, g).filter((a) => Math.min(9, Math.floor(a.percent / 10)) === b).length);
  const values = { tool: count("tool"), baseline: count("baseline") };
  const { ticks, max } = niceTicks(Math.max(...values.tool, ...values.baseline));
  return groupedBars({
    title: "分數分布（人數）", categories: bands.map(label), values, yMax: max, yTicks: ticks,
    yFormat: (t) => t, xLabel: "分數（%）",
    tip: (i) => [`${label(i)} 分`, `${METHOD.tool}：${values.tool[i]} 人`, `${METHOD.baseline}：${values.baseline[i]} 人`],
  });
}

// Per question of one test: correct / "I don't know" / asked counts per group.
function itemStats(test, rows) {
  return test.questions.map((q) => {
    const e = { ...q };
    for (const g of GROUPS) {
      const marks = byGroup(rows, g).filter((r) => r.test === test.uid).map((r) => r.items[q.id] || "");
      e[g] = {
        n: marks.length,
        correct: marks.filter((x) => x.startsWith("1")).length,
        dont_know: marks.filter((x) => x.startsWith("idk")).length,
        asked: marks.filter((x) => x.endsWith("+asked")).length,
      };
    }
    return e;
  });
}

function itemChart(test, rows, showTitle) {
  const items = itemStats(test, rows);
  const rate = (it, g) => (it[g].n ? Math.round((100 * it[g].correct) / it[g].n) : 0);
  const line = (it, g) => `${METHOD[g]}：${it[g].n ? `${it[g].correct}/${it[g].n} 答對` : "沒有人作答"}` +
    `${it[g].dont_know ? `，不知道 ${it[g].dont_know}` : ""}${it[g].asked ? `，問了別人 ${it[g].asked}` : ""}`;
  return groupedBars({
    title: showTitle ? `每一題的答對率：${test.title}` : "每一題的答對率",
    categories: items.map((it) => it.id),
    values: { tool: items.map((it) => rate(it, "tool")), baseline: items.map((it) => rate(it, "baseline")) },
    yMax: 100, yTicks: [0, 25, 50, 75, 100], yFormat: (t) => `${t}%`, xLabel: "題目",
    tip: (i) => [`${items[i].id}（${TYPE[items[i].type] || items[i].type}）`, line(items[i], "tool"), line(items[i], "baseline")],
  });
}

// ---------------------------------------------------------------- page

function tiles(rows, tests) {
  const tile = (label, value, note) => h("div", { class: "tile" },
    h("div", { class: "small muted" }, label), h("div", { class: "big-num" }, value), h("div", { class: "small muted" }, note));
  const sum = (k) => rows.reduce((a, r) => a + r[k], 0);
  return [
    tile("作答", rows.length, `${tests.length} 份測驗`),
    tile(METHOD.tool, byGroup(rows, "tool").length, "人交卷"),
    tile(METHOD.baseline, byGroup(rows, "baseline").length, "人交卷"),
    tile("選「不知道」", sum("dont_know"), "次（合計）"),
    tile("問了別人", sum("asked"), "題（合計）"),
  ];
}

function note(rows, tests) {
  const oneGroup = tests.filter((t) => {
    const rs = rows.filter((r) => r.test === t.uid);
    return !rs.some((r) => r.method === "tool") || !rs.some((r) => r.method === "baseline");
  });
  return [
    tests.length > 1 ? "不同測驗的作答放在一起算；各測驗難度不同，下面另列每份測驗各自的比較。" : "",
    oneGroup.length ? `只有一組作答的測驗：${oneGroup.map((t) => t.title).join("、")}。` : "",
    rows.length < 10 ? "人數很少，數字只能參考，不代表有顯著差異。" : "",
  ].filter(Boolean).join(" ");
}

function perTestTable(rows, tests) {
  if (tests.length < 2) return [];
  const header = ["測驗", "人數（工具 / 對照）", "平均分數", "「不知道」 %", "問了別人 %", "作答時間中位數（分）"];
  const body = tests.map((t) => {
    const rs = rows.filter((r) => r.test === t.uid);
    return h("tr", {},
      h("td", {}, t.title),
      h("td", { class: "num-cell" }, `${byGroup(rs, "tool").length} / ${byGroup(rs, "baseline").length}`),
      ...METRICS.map((m) => h("td", { class: "num-cell" }, `${fmt(m.of(byGroup(rs, "baseline")))} → ${fmt(m.of(byGroup(rs, "tool")))}`)));
  });
  return [
    h("h3", {}, "每份測驗各自的比較（不能使用工具 → 可以使用工具）"),
    h("div", { class: "table-wrap" }, h("table", {},
      h("thead", {}, h("tr", {}, header.map((x) => h("th", {}, x)))), h("tbody", {}, body))),
  ];
}

function attemptsTable(rows, testsById) {
  const header = ["受試者", "工具", "測驗", "分數", "不算求助的分數", "不知道", "問了別人", "時間", "AI 提問", "搜尋", "點開來源", "把握度", "檔案"];
  const toolOnly = (a, k) => h("td", { class: "num-cell" }, a.method === "tool" ? a[k] : "—");
  const body = rows.length ? rows.map((a) => h("tr", {},
    h("td", {}, a.participant),
    h("td", {}, METHOD[a.method]),
    h("td", {}, testsById[a.test].title),
    h("td", { class: "num-cell" }, `${a.correct}/${a.total}（${fmt(a.percent, "%")}）`),
    h("td", { class: "num-cell" }, fmt(a.unaided_percent, "%")),
    h("td", { class: "num-cell" }, `${a.dont_know}（${fmt(a.dont_know_percent, "%")}）`),
    h("td", { class: "num-cell" }, `${a.asked}（${fmt(a.asked_percent, "%")}）`),
    h("td", { class: "num-cell" }, formatDuration(a.duration_s)),
    toolOnly(a, "ai_questions"), toolOnly(a, "searches"), toolOnly(a, "source_clicks"),
    h("td", { class: "num-cell" }, fmt(a.confidence, "/5")),
    h("td", { class: "small" }, a.file)))
    : [h("tr", {}, h("td", { colspan: header.length, class: "muted" }, "沒有作答。"))];
  return [h("thead", {}, h("tr", {}, header.map((x) => h("th", {}, x)))), h("tbody", {}, body)];
}

function render(data) {
  const rows = data.attempts;
  const tests = data.tests;
  const testsById = Object.fromEntries(tests.map((t) => [t.uid, t]));
  $("tiles").replaceChildren(...tiles(rows, tests));
  $("metrics").replaceChildren(...METRICS.map((m) => metricCard(m, rows)));
  $("note").textContent = note(rows, tests);
  $("charts").replaceChildren(...(rows.length ? [scoreChart(rows), ...tests.map((t) => itemChart(t, rows, tests.length > 1))] : []));
  $("per-test").replaceChildren(...perTestTable(rows, tests));
  $("attempts").replaceChildren(...attemptsTable(rows, testsById));
}

// Data is inlined by `dashboard.py --out`; otherwise fetched from the local server.
function start() {
  const data = window.DASHBOARD_DATA
    ? Promise.resolve(window.DASHBOARD_DATA)
    : fetch("data.json", { cache: "no-store" }).then((r) => r.json());
  data.then(render).catch((err) => { $("note").textContent = `讀不到資料：${err.message}`; });
}
if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
else start();
