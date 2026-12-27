// Draws each trial's cover (`trial-covers.mjs`) as ../NN-<slug>/cover.png, 1200 × 630 (a share image's size, and
// the card's shape), by screenshotting an HTML page in headless Chrome. Run by hand after a change to the covers;
// the PNGs are committed, so neither the build nor CI needs a browser.
//
//   node scripts/covers.mjs [NN-slug ...]     # all trials, or the ones named
//   CHROME_PATH=/path/to/chrome node scripts/covers.mjs
import { execFileSync } from "node:child_process";
import { existsSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { delimiter, join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

import { COVERS, GROUPS } from "./trial-covers.mjs";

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

const page = (folder, { group, stat, caption }) => {
  const { name, from, to } = GROUPS[group];
  const number = folder.slice(0, 2);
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
.caption { position: absolute; left: 72px; top: 400px; width: 900px; font-size: 40px; line-height: 1.25; opacity: .95; }
.brand { position: absolute; left: 72px; bottom: 48px; font-size: 24px; opacity: .7; }
</style></head><body>
<div class="watermark">${number}</div>
<div class="top"><span class="pill">TRIAL ${number}</span><span class="group">${escape(name)}</span></div>
<div class="stat" id="stat">${escape(stat)}</div>
<div class="caption">${escape(caption)}</div>
<div class="brand">Claude API credit trials</div>
<script>
  // The headline number as large as fits beside the watermark.
  const stat = document.getElementById("stat");
  for (let size = 160; stat.scrollWidth > 1000 && size > 60; size -= 4) stat.style.fontSize = size + "px";
</script>
</body></html>`;
};

const only = process.argv.slice(2);
const browser = chrome();
const work = mkdtempSync(join(tmpdir(), "trial-covers-"));
try {
  for (const [folder, cover] of Object.entries(COVERS)) {
    if (only.length > 0 && !only.includes(folder)) continue;
    if (!existsSync(join(REPO, folder))) throw new Error(`covers: no folder ${folder}`);
    const html = join(work, `${folder}.html`);
    writeFileSync(html, page(folder, cover));
    const out = join(REPO, folder, "cover.png");
    execFileSync(browser, ["--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run", `--user-data-dir=${join(work, "profile")}`,
      "--window-size=1200,630", "--virtual-time-budget=2000", `--screenshot=${out}`, pathToFileURL(html).href], { stdio: "ignore" });
    console.log(`covers: ${folder}/cover.png`);
  }
} finally {
  rmSync(work, { recursive: true, force: true });
}
