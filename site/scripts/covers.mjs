// Draws the covers (`trial-covers.mjs`), 1200 × 630 (a share image's size, and the card's shape), by screenshotting an
// HTML page in headless Chrome: each trial's as ../NN-<slug>/cover.png (its headline number), each topic's as
// covers/topic-<slug>.png and the series' as covers/series.png (their names). Run by hand after a change to the
// covers; the PNGs are committed, so neither the build nor CI needs a browser.
//
//   node scripts/covers.mjs [name ...]        # all of them, or the ones named (NN-slug, topic-<slug>, series)
//   CHROME_PATH=/path/to/chrome node scripts/covers.mjs
import { execFileSync } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { delimiter, join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

import { COVERS, GROUPS, SERIES } from "./trial-covers.mjs";

const SITE = fileURLToPath(new URL("..", import.meta.url));
const REPO = join(SITE, "..");
const MONO = join(SITE, "node_modules/@fontsource-variable/jetbrains-mono/files/jetbrains-mono-latin-wght-normal.woff2");

const chrome = () => {
  const names = ["google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome"];
  const found = [process.env.CHROME_PATH, ...(process.env.PATH ?? "").split(delimiter).flatMap((dir) => names.map((name) => join(dir, name)))].find(
    (path) => path !== undefined && existsSync(path),
  );
  if (found === undefined) throw new Error("covers: no Chrome found; set CHROME_PATH");
  return found;
};

const escape = (text) => text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

/** A diagram in place of the big line: boxes left to right, a labelled arrow between each two, a dashed frame round some. */
const flowHtml = ({ nodes, links, cloud, rows }) => {
  // Two or more flows, one under the other, each with a small label: a comparison.
  if (rows !== undefined) {
    return `<div class="flow rows">${rows.map((one) => `<div class="row"><span class="row-label">${escape(one.label)}</span>${flowHtml(one).replace('class="flow"', 'class="flow-row"')}</div>`).join("")}</div>`;
  }
  // A box with `stack: n` is n of the same, drawn as a pile with its count.
  const node = ({ title, sub, stack, pick }) =>
    `<div class="node${stack ? " stack" : ""}${pick ? " pick" : ""}">${stack ? `<span class="count">×${stack}</span>` : ""}<div class="title">${escape(title)}</div><div class="sub">${escape(sub)}</div></div>`;
  const link = (text) => `<div class="link"><span>${escape(text ?? "")}</span><i></i></div>`;
  const row = (from, to) => nodes.slice(from, to).map((n, i) => (i === 0 ? "" : link(links[from + i - 1])) + node(n)).join("");
  if (cloud === undefined) return `<div class="flow">${row(0, nodes.length)}</div>`;
  const to = cloud.to ?? nodes.length;
  const before = cloud.from === 0 ? "" : `${row(0, cloud.from)}${link(links[cloud.from - 1])}`;
  const after = to >= nodes.length ? "" : `${link(links[to - 1])}${row(to, nodes.length)}`;
  return `<div class="flow">${before}<div class="cloud"><span class="cloud-label">${escape(cloud.label)}</span>${row(cloud.from, to)}</div>${after}</div>`;
};

/** Lists side by side in place of the big line: each a title and its items, every item behind the list's mark. */
const listsHtml = (lists) =>
  `<div class="flow lists">${lists
    .map((list, i) => `<div class="l-col${i === 0 ? " first" : ""}"><div class="l-title"><span class="l-mark">${escape(list.mark)}</span>${escape(list.title)}</div>${list.items.map((item) => `<div class="l-item">${escape(item)}</div>`).join("")}</div>`)
    .join("")}</div>`;

/** Bars in place of the big line: one per item, on one scale, its value at its end, the pick filled, the unit under. */
const barsHtml = ({ unit, items }) => {
  const max = Math.max(...items.map((item) => item.value));
  const short = (value) => (value >= 1000 ? `${(value / 1000).toFixed(1)}K` : String(value));
  const rows = items
    .map((item) => `<div class="b-label">${escape(item.label)}</div><div class="b-track"><div class="b-bar${item.pick ? " pick" : ""}" style="width: ${Math.round((item.value / max) * 100)}%"></div><span class="b-value">${short(item.value)}</span></div>`)
    .join("");
  return `<div class="flow bars"><div class="b-table">${rows}</div><div class="b-unit">${escape(unit)}</div></div>`;
};

/** A fork in place of the big line: one box on the left, a labelled arrow to each branch on the right, the pick filled. */
const forkHtml = ({ from, branches }) => {
  const box = ({ title, sub }, extra = "") => `<div class="node${extra}"><div class="title">${escape(title)}</div><div class="sub">${escape(sub)}</div></div>`;
  const rows = branches
    .map((branch, i) => `<div class="f-link" style="grid-row: ${i + 1}"><span>${escape(branch.label)}</span><i></i></div><div class="f-end" style="grid-row: ${i + 1}">${box(branch, branch.pick ? " pick" : "")}</div>`)
    .join("");
  return `<div class="flow fork"><div class="f-from" style="grid-row: 1 / span ${branches.length}">${box(from)}</div>${rows}</div>`;
};

/** A grid in place of the big line: rows by columns, the cells tried outlined, the picks filled with a mark and a key. */
const gridHtml = ({ rows, cols, ran, picks }) => {
  const pickOf = (cell) => picks.find((pick) => pick.cell === cell);
  const head = `<div class="g-corner"></div>${cols.map((col) => `<div class="g-col">${escape(col)}</div>`).join("")}`;
  const body = rows
    .map((row) => `<div class="g-row">${escape(row)}</div>${cols.map((col) => {
      const cell = `${row} ${col}`;
      const pick = pickOf(cell);
      return `<div class="g-cell ${pick ? "pick" : ran.includes(cell) ? "ran" : "none"}">${pick ? escape(pick.mark) : ""}</div>`;
    }).join("")}`)
    .join("");
  const key = picks.map((pick) => `<div class="g-key"><span class="g-mark">${escape(pick.mark)}</span><span><b>${escape(pick.cell)}</b><br>${escape(pick.note)}</span></div>`).join("");
  return `<div class="flow grid"><div class="g-table" style="grid-template-columns: 190px repeat(${cols.length}, 112px)">${head}${body}</div><div class="g-keys">${key}<div class="g-key faint"><span class="g-mark ran"></span><span>tried</span></div></div></div>`;
};

/** One cover: a pill and a label at the top, the big line (a number in mono, a name, or a diagram), a caption, a faded watermark. */
const page = ({ pill, label, big, mono, flow, grid, fork, bars, lists, caption, watermark, from, to }) => {
  return `<!doctype html><html><head><meta charset="utf-8"><style>
@font-face { font-family: "Mono"; src: url("${pathToFileURL(MONO)}") format("woff2"); font-weight: 100 800; }
* { margin: 0; box-sizing: border-box; }
html, body { width: 1200px; height: 630px; overflow: hidden; }
body { position: relative; font-family: "Noto Sans", "DejaVu Sans", sans-serif; color: #fff;
  background: radial-gradient(circle at 85% 20%, rgba(255,255,255,.18), transparent 45%), linear-gradient(135deg, ${from}, ${to}); }
body::before { content: ""; position: absolute; inset: 0;
  background-image: radial-gradient(rgba(255,255,255,.10) 1.5px, transparent 1.5px); background-size: 28px 28px; }
.watermark { position: absolute; right: -24px; bottom: -110px; font: 700 420px/1 "Mono"; color: rgba(255,255,255,.08); letter-spacing: -.04em; }
.top { position: absolute; left: 72px; top: 64px; display: flex; gap: 16px; align-items: center; }
.pill { font: 700 24px/1 "Mono"; letter-spacing: .12em; padding: 12px 18px; border-radius: 999px; background: rgba(255,255,255,.18); }
.group { font-size: 24px; letter-spacing: .14em; text-transform: uppercase; opacity: .85; }
.stat { position: absolute; left: 68px; top: 190px; font: 800 160px/1 "Mono"; letter-spacing: -.03em; white-space: nowrap; }
.stat.name { font: 800 120px/1.05 "Noto Sans", "DejaVu Sans", sans-serif; letter-spacing: -.02em; }
.stat.name ~ .caption { top: 350px; }
.flow { position: absolute; left: 72px; top: 170px; display: flex; align-items: center; }
.node { border: 3px solid rgba(255,255,255,.9); border-radius: 22px; background: rgba(255,255,255,.12); padding: 20px 24px; min-width: 220px; }
.node .title { font-size: 36px; font-weight: 700; line-height: 1.1; white-space: nowrap; }
.node .sub { font-size: 22px; opacity: .85; margin-top: 8px; white-space: nowrap; }
.link { display: flex; flex-direction: column; align-items: center; width: 110px; font-size: 20px; letter-spacing: .06em; opacity: .9; }
.link span { margin-bottom: 6px; }
.link i { display: block; position: relative; width: 84px; height: 3px; background: #fff; }
.link i::after { content: ""; position: absolute; right: -2px; top: -7px; border: 8.5px solid transparent; border-left: 14px solid #fff; border-right: 0; }
.cloud { position: relative; display: flex; align-items: center; border: 3px dashed rgba(255,255,255,.55); border-radius: 28px; padding: 28px 22px; }
.cloud-label { position: absolute; left: 24px; top: -15px; padding: 0 10px; font-size: 18px; letter-spacing: .14em; text-transform: uppercase; background: rgba(0,0,0,.18); border-radius: 8px; }
.flow ~ .caption { top: 420px; }
.rows { flex-direction: column; align-items: flex-start; gap: 26px; top: 150px; }
.row { display: flex; align-items: center; }
.row-label { width: 150px; font-size: 20px; letter-spacing: .14em; text-transform: uppercase; opacity: .8; }
.flow-row { display: flex; align-items: center; }
.rows .node { padding: 14px 20px; border-radius: 18px; }
.rows .node .title { font-size: 30px; }
.rows .node .sub { font-size: 19px; margin-top: 4px; }
.rows .link { width: 90px; }
.rows .link i { width: 66px; }
.stack { position: relative; box-shadow: 9px -9px 0 -3px rgba(255,255,255,.18), 9px -9px 0 0 rgba(255,255,255,.55), 18px -18px 0 -3px rgba(255,255,255,.12), 18px -18px 0 0 rgba(255,255,255,.35); margin: 18px 18px 0 0; }
.count { position: absolute; right: -30px; top: -34px; font: 700 22px/1 "Mono"; padding: 8px 12px; border-radius: 999px; background: #fff; color: ${from}; }
.rows ~ .caption { top: 430px; }
.grid { gap: 56px; align-items: center; }
.g-table { display: grid; gap: 8px; align-items: center; }
.g-col { text-align: center; font-size: 20px; letter-spacing: .14em; text-transform: uppercase; opacity: .8; }
.g-row { font-size: 26px; font-weight: 700; }
.g-cell { height: 42px; border-radius: 12px; display: flex; align-items: center; justify-content: center; font: 700 26px/1 "Noto Sans", sans-serif; }
.g-cell.ran { border: 3px solid rgba(255,255,255,.75); }
.g-cell.none { border: 2px dashed rgba(255,255,255,.22); }
.g-cell.pick { background: #fff; color: ${from}; }
.g-keys { display: flex; flex-direction: column; gap: 18px; }
.g-key { display: flex; align-items: center; gap: 16px; font-size: 24px; line-height: 1.25; }
.g-key.faint { opacity: .8; }
.g-mark { flex: none; width: 46px; height: 38px; border-radius: 10px; background: #fff; color: ${from}; display: flex; align-items: center; justify-content: center; font-weight: 700; font-size: 24px; }
.g-mark.ran { background: transparent; border: 3px solid rgba(255,255,255,.75); }
.grid ~ .caption { top: 430px; }
.fork { display: grid; grid-template-columns: auto 300px auto; row-gap: 14px; align-items: center; }
.fork .node { padding: 14px 22px; border-radius: 18px; }
.fork .node .title { font-size: 32px; }
.fork .node .sub { font-size: 20px; margin-top: 4px; }
.f-from { grid-column: 1; align-self: center; position: relative; }
.f-link { grid-column: 2; display: flex; flex-direction: column; align-items: center; font: 600 20px/1.2 "Mono"; opacity: .95; }
.f-link span { margin-bottom: 8px; }
.f-link i { display: block; position: relative; width: 260px; height: 3px; background: #fff; }
.f-link i::after { content: ""; position: absolute; right: -2px; top: -7px; border: 8.5px solid transparent; border-left: 14px solid #fff; border-right: 0; }
.f-end { grid-column: 3; }
.node.pick { background: #fff; color: ${from}; }
.node.pick .sub { opacity: 1; }
.fork ~ .caption { top: 430px; }
.bars { flex-direction: column; align-items: flex-start; }
.b-table { display: grid; grid-template-columns: 330px 640px; row-gap: 12px; align-items: center; }
.b-label { font: 600 22px/1.2 "Mono"; opacity: .95; }
.b-track { display: flex; align-items: center; gap: 14px; }
.b-bar { height: 34px; border-radius: 8px; background: rgba(255,255,255,.35); border: 2px solid rgba(255,255,255,.8); }
.b-bar.pick { background: #fff; border-color: #fff; }
.b-value { font: 700 26px/1 "Mono"; white-space: nowrap; }
.b-unit { margin-top: 14px; margin-left: 330px; font-size: 20px; letter-spacing: .1em; text-transform: uppercase; opacity: .8; }
.bars ~ .caption { top: 430px; }
.lists { align-items: flex-start; gap: 36px; }
.l-col { width: 470px; padding: 14px 24px 16px; border-radius: 20px; border: 3px solid rgba(255,255,255,.35); }
.l-col.first { background: rgba(255,255,255,.14); border-color: rgba(255,255,255,.9); }
.l-title { display: flex; align-items: center; gap: 12px; font-size: 22px; letter-spacing: .14em; text-transform: uppercase; margin-bottom: 6px; }
.l-mark { width: 34px; height: 34px; border-radius: 9px; background: #fff; color: ${from}; display: flex; align-items: center; justify-content: center; font-weight: 700; letter-spacing: 0; }
.l-col:not(.first) .l-mark { background: transparent; color: #fff; border: 2px solid rgba(255,255,255,.7); }
.l-item { font-size: 23px; line-height: 1.38; white-space: nowrap; }
.l-col:not(.first) .l-item { opacity: .8; }
.lists ~ .caption { top: 440px; }
.caption { position: absolute; left: 72px; top: 400px; width: 900px; font-size: 40px; line-height: 1.25; opacity: .95; }
.nb { white-space: nowrap; }
.brand { position: absolute; left: 72px; bottom: 48px; font-size: 24px; opacity: .7; }
</style></head><body>
<div class="watermark">${escape(watermark)}</div>
<div class="top"><span class="pill">${escape(pill)}</span><span class="group">${escape(label)}</span></div>
${lists !== undefined ? listsHtml(lists) : bars !== undefined ? barsHtml(bars) : fork !== undefined ? forkHtml(fork) : grid !== undefined ? gridHtml(grid) : flow === undefined ? `<div class="stat${mono ? "" : " name"}" id="stat">${escape(big)}</div>` : flowHtml(flow)}
<div class="caption">${escape(caption).replace(/claude -p/g, '<span class="nb">claude -p</span>')}</div>
<div class="brand">Claude API credit trials</div>
<script>
  // The headline number as large as fits beside the watermark.
  const stat = document.getElementById("stat");
  for (let size = 160; stat !== null && stat.scrollWidth > 1000 && size > 60; size -= 4) stat.style.fontSize = size + "px";
  // A caption longer than two lines shrinks until it takes two, clear of the brand line.
  const caption = document.querySelector(".caption");
  for (let size = 40; caption.offsetHeight > 2.6 * size * 1.25 && size > 26; size -= 2) caption.style.fontSize = size + "px";
  // A diagram wider than the cover shrinks to fit it.
  const flow = document.querySelector(".flow");
  if (flow !== null && flow.scrollWidth > 1056) { flow.style.transformOrigin = "left center"; flow.style.transform = "scale(" + 1056 / flow.scrollWidth + ")"; }
  // ... and stands in the middle of the band between the top line and the caption.
  if (flow !== null) {
    const band = { top: 140, bottom: caption.offsetTop - 20 };
    flow.style.top = Math.round(band.top + (band.bottom - band.top - flow.getBoundingClientRect().height) / 2) + "px";
  }
</script>
</body></html>`;
};

/** Every cover: where it goes, and what it says. */
const range = (folders) => (folders.length === 1 ? folders[0].slice(0, 2) : `${folders[0].slice(0, 2)}–${folders.at(-1).slice(0, 2)}`);
const trials = Object.keys(COVERS).sort();
const jobs = [
  ...Object.entries(COVERS).map(([folder, { group, stat, flow, grid, fork, bars, lists, caption }]) => ({
    ...GROUPS[group], name: folder, out: join(REPO, folder, "cover.png"),
    pill: `TRIAL ${folder.slice(0, 2)}`, label: GROUPS[group].name, big: stat, mono: true, flow, grid, fork, bars, lists, caption, watermark: folder.slice(0, 2),
  })),
  ...Object.entries(GROUPS).map(([key, group]) => {
    const folders = trials.filter((folder) => COVERS[folder].group === key);
    return { ...group, name: `topic-${group.slug}`, out: join(SITE, "covers", `topic-${group.slug}.png`),
      pill: "TOPIC", label: `Trials ${range(folders)}`, big: group.name, mono: false, caption: group.summary, watermark: folders[0].slice(0, 2) };
  }),
  { ...SERIES, name: "series", out: join(SITE, "covers", "series.png"), pill: "SERIES", label: `Trials ${range(trials)}`, big: "All the trials",
    mono: false, caption: "in the order they ran: each one builds on those before it", watermark: "→" },
];

const only = process.argv.slice(2);
const browser = chrome();
const work = mkdtempSync(join(tmpdir(), "trial-covers-"));
mkdirSync(join(SITE, "covers"), { recursive: true });
try {
  for (const job of jobs) {
    if (only.length > 0 && !only.includes(job.name)) continue;
    const html = join(work, `${job.name}.html`);
    writeFileSync(html, page(job));
    execFileSync(browser, ["--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run", `--user-data-dir=${join(work, "profile")}`,
      "--window-size=1200,630", "--virtual-time-budget=2000", `--screenshot=${job.out}`, pathToFileURL(html).href], { stdio: "ignore" });
    console.log(`covers: ${job.out.slice(REPO.length + 1)}`);
  }
} finally {
  rmSync(work, { recursive: true, force: true });
}
