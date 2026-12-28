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

/** One cover: a pill and a label at the top, the big line (a number in mono, or a name), a caption, a faded watermark. */
const page = ({ pill, label, big, mono, caption, watermark, from, to }) => {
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
.caption { position: absolute; left: 72px; top: 400px; width: 900px; font-size: 40px; line-height: 1.25; opacity: .95; }
.brand { position: absolute; left: 72px; bottom: 48px; font-size: 24px; opacity: .7; }
</style></head><body>
<div class="watermark">${escape(watermark)}</div>
<div class="top"><span class="pill">${escape(pill)}</span><span class="group">${escape(label)}</span></div>
<div class="stat${mono ? "" : " name"}" id="stat">${escape(big)}</div>
<div class="caption">${escape(caption)}</div>
<div class="brand">Claude API credit trials</div>
<script>
  // The headline number as large as fits beside the watermark.
  const stat = document.getElementById("stat");
  for (let size = 160; stat.scrollWidth > 1000 && size > 60; size -= 4) stat.style.fontSize = size + "px";
</script>
</body></html>`;
};

/** Every cover: where it goes, and what it says. */
const range = (folders) => (folders.length === 1 ? folders[0].slice(0, 2) : `${folders[0].slice(0, 2)}–${folders.at(-1).slice(0, 2)}`);
const trials = Object.keys(COVERS).sort();
const jobs = [
  ...Object.entries(COVERS).map(([folder, { group, stat, caption }]) => ({
    ...GROUPS[group], name: folder, out: join(REPO, folder, "cover.png"),
    pill: `TRIAL ${folder.slice(0, 2)}`, label: GROUPS[group].name, big: stat, mono: true, caption, watermark: folder.slice(0, 2),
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
