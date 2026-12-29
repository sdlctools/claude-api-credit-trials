// Turns the trial write-ups (../NN-<slug>/README.md) into the site's articles, each in its topic's folder
// (src/views/blog/articles/<topic>/NN-<slug>.mdx, the groups of trial-covers.mjs), with the topics' own pages and the
// one series of them all (articles/series/<slug>.mdx). The READMEs stay the one source: everything here is generated,
// gitignored, and rewritten whenever Vite loads its config (yarn dev, build, test), so the site never lags them.
//
// What changes on the way from Markdown to MDX:
// - the "# " title moves into the frontmatter (an article may have no h1 of its
//   own), with the trial's line from the index (../README.md) as its summary;
// - outside code, "{", "}" and "<" are escaped: MDX would read them as JSX;
// - a link to another trial becomes its page here; a link to any other file of
//   the repository goes to that file on GitHub (REPO_URL); a link outside the
//   repository keeps its text and loses the link;
// - a screenshot is copied beside the article and shown with <ArticleImage>;
// - the trial's cover.png (scripts/covers.mjs), if any, becomes the article's `image`: its card's picture and share image;
// - its tags come from trial-covers.mjs, and its old address (/blog/trials/NN-<slug>) leads to the new one.
//
// Run by hand: node scripts/sync-trials.mjs
import { execFileSync } from "node:child_process";
import { copyFileSync, existsSync, mkdirSync, readFileSync, readdirSync, rmSync, statSync, writeFileSync } from "node:fs";
import { basename, join, posix } from "node:path";
import { fileURLToPath } from "node:url";

import { COVERS, GROUPS, SERIES, coverAlt } from "./trial-covers.mjs";

const SITE = fileURLToPath(new URL("..", import.meta.url));
const REPO = join(SITE, "..");
const ARTICLES = join(SITE, "src/views/blog/articles");
/** The series' folder: the one series is generated; its `index.mdx` is written by hand. */
const SERIES_DIR = join(ARTICLES, "series");
/** The topics' and the series' covers (`covers.mjs`), copied beside their files. */
const COVER_DIR = join(SITE, "covers");
/** Where the trials sat before topics: their old addresses lead to the new ones. */
const OLD_FOLDER = "trials";
/** Where readers find the files the trials link to. */
export const REPO_URL = "https://github.com/sdlctools/claude-api-credit-trials";
const BRANCH = "main";
const TRIAL_DIR = /^(\d{2})-[a-z0-9-]+$/;

/** A trial's topic: the slug of its group in trial-covers.mjs, which every trial must have. */
export const topicOf = (folder) => {
  const group = GROUPS[COVERS[folder]?.group];
  if (group === undefined) throw new Error(`sync-trials: ${folder} has no group: add it to scripts/trial-covers.mjs`);
  return group.slug;
};

/** The repository's tracked files, so a link never points at a file GitHub doesn't have. */
const trackedFiles = () => {
  try {
    const files = new Set(execFileSync("git", ["ls-files"], { cwd: REPO, encoding: "utf8" }).split("\n").filter(Boolean));
    return files.size > 0 ? files : undefined; // nothing committed yet: link to whatever is on disk
  } catch {
    return undefined; // no git: link to whatever is on disk
  }
};

/** The trial's line in the index (README.md), as plain words. */
const indexSummaries = () => {
  const summaries = new Map();
  for (const line of readFileSync(join(REPO, "README.md"), "utf8").split("\n")) {
    const cells = line.split("|").map((cell) => cell.trim());
    const folder = /\[([^\]]+)\]/.exec(cells[1] ?? "")?.[1];
    if (folder !== undefined && TRIAL_DIR.test(folder)) summaries.set(folder, plain(cells[2]));
  }
  return summaries;
};

/** Markdown inline markup dropped: for frontmatter, which is text, not MDX. */
const plain = (text) =>
  text
    .replace(/\[([^\]]*)\]\([^)]*\)/g, "$1")
    .replace(/[`*]/g, "")
    .replace(/\s+/g, " ")
    .trim();

/** "05 — Code review: …", "Trial 09 (T11): the model …" → "Code review: …", "The model …". */
const titleOf = (heading) => {
  const strip = (text) => text.replace(/^Trial\s+/i, "").replace(/^\d{2}\s*(\(T\d+\))?\s*[—:.-]\s*/, "");
  const raw = strip(heading.replace(/^#\s+/, ""));
  const rest = strip(plain(heading.replace(/^#\s+/, "")));
  // A title that opens with code (`ant` sign-in) keeps its case: the code is a name.
  return raw.startsWith("`") ? rest : rest.charAt(0).toUpperCase() + rest.slice(1);
};

/** The trial's date: its README's `<!-- date: YYYY-MM-DD -->` line, else its first commit, else today. */
const dateOf = (folder, markdown) => {
  const stated = /^<!--\s*date:\s*(\d{4}-\d{2}-\d{2})\s*-->\s*$/m.exec(markdown)?.[1];
  if (stated !== undefined) return stated;
  try {
    const days = execFileSync("git", ["log", "--follow", "--format=%as", "--", `${folder}/README.md`], { cwd: REPO, encoding: "utf8" })
      .split("\n")
      .filter(Boolean);
    if (days.length > 0) return days.at(-1);
  } catch {
    /* no git */
  }
  return new Date().toISOString().slice(0, 10);
};

/** The day a trial last changed in substance: its README's `<!-- updated: YYYY-MM-DD -->` line, if it has one. */
const updatedOf = (markdown) => /^<!--\s*updated:\s*(\d{4}-\d{2}-\d{2})\s*-->\s*$/m.exec(markdown)?.[1];

/** Where a link in folder/README.md should go on the site, or undefined to drop the link. */
const linkTarget = (href, folder, tracked) => {
  if (/^[a-z][a-z0-9+.-]*:/i.test(href) || href.startsWith("#")) return href;
  const [path, anchor] = href.split("#");
  const target = posix.normalize(posix.join(folder, path)).replace(/\/$/, "");
  const hash = anchor === undefined ? "" : `#${anchor}`;
  if (target.startsWith("..")) return undefined;
  const trial = /^(\d{2}-[a-z0-9-]+)(\/README\.md)?$/.exec(target);
  if (trial !== null && TRIAL_DIR.test(trial[1]) && existsSync(join(REPO, trial[1], "README.md"))) return `/blog/${topicOf(trial[1])}/${trial[1]}${hash}`;
  if (target === "README.md" || target === ".") return "/blog";
  const isDir = existsSync(join(REPO, target)) && statSync(join(REPO, target)).isDirectory();
  if (tracked !== undefined && !isDir && !tracked.has(target)) return undefined;
  return `${REPO_URL}/${isDir ? "tree" : "blob"}/${BRANCH}/${target}${hash}`;
};

/** Escapes what MDX would read as JSX, in prose only (code spans stay as they are). */
const escapeProse = (text) => text.replace(/[{}<]/g, (c) => `\\${c}`);

/** One stretch of Markdown outside fenced code: links rewritten, images replaced, prose escaped. */
const convertProse = (text, folder, tracked, images) => {
  // One pass, left to right: a code span stays as it is; a link or an image (its text may hold code spans) is
  // rewritten; a backslash escape is kept; anything else is prose and escaped.
  const TOKEN = /(`+)[\s\S]*?[^`]\1(?!`)|(!?)\[((?:`+[^`]*`+|[^\]`])*)\]\(([^)\s]+)\)|\\[\s\S]|[^`![\\]+|[\s\S]/g;
  return text.replace(TOKEN, (match, ticks, bang, label, href) => {
    if (ticks !== undefined) return match;
    if (href === undefined) return match.startsWith("\\") ? match : escapeProse(match);
    if (bang === "!") {
      const from = join(REPO, folder, href);
      if (!existsSync(from)) return escapeProse(label);
      const id = `image${images.length + 1}`;
      images.push({ from, name: `${folder}--${basename(href)}`, id });
      return `\n<ArticleImage src={${id}} alt=${JSON.stringify(label)} />\n`;
    }
    const to = linkTarget(href, folder, tracked);
    const words = convertProse(label, folder, tracked, images);
    return to === undefined ? words : `[${words}](${to})`;
  });
};

/** A README as an MDX body: its h1 dropped, fenced blocks kept as they are, the rest converted. */
const convert = (markdown, folder, tracked) => {
  // HTML comments (the date line among them) are for the generator and GitHub hides them: they don't reach the page.
  const lines = markdown.split("\n").filter((line) => !/^\s*<!--.*-->\s*$/.test(line));
  const h1 = lines.findIndex((line) => line.startsWith("# "));
  const heading = h1 === -1 ? folder : lines[h1];
  const body = h1 === -1 ? lines : lines.slice(h1 + 1);
  const images = [];
  const out = [];
  let prose = [];
  let fence;
  let section = titleOf(heading);
  let mermaid = false;
  const flush = () => {
    if (prose.length > 0) out.push(convertProse(prose.join("\n"), folder, tracked, images));
    prose = [];
  };
  for (const [index, line] of body.entries()) {
    const marker = /^\s*(`{3,}|~{3,})/.exec(line)?.[1];
    if (fence === undefined && marker !== undefined) {
      flush();
      fence = marker;
      mermaid = /^\s*(`{3,}|~{3,})mermaid\s*$/.test(line);
      out.push(line);
    } else if (fence !== undefined) {
      out.push(line);
      if (marker !== undefined && marker[0] === fence[0] && marker.length >= fence.length && line.trim() === marker) fence = undefined;
      else if (mermaid) {
        // The diagram's type comes first; a screen reader's name for it (accTitle) right after, unless it has one.
        mermaid = false;
        const indent = /^\s*/.exec(line)[0];
        const block = body.slice(index);
        const end = block.findIndex((l) => l.trim() === fence);
        if (!block.slice(0, end).some((l) => /^\s*accTitle\s*:/.test(l))) out.push(`${indent}    accTitle: ${plain(section).replace(/[:#;]/g, " ").replace(/\s+/g, " ")}`);
      }
    } else {
      const h = /^#{2,6}\s+(.*)$/.exec(line);
      if (h !== null) section = h[1];
      prose.push(line);
    }
  }
  flush();
  return { heading, body: out.join("\n").replace(/^\n+/, ""), images };
};

/** A file written only when its text changed, so watchers stay quiet. */
const writeIfChanged = (file, text) => {
  if (!existsSync(file) || readFileSync(file, "utf8") !== text) writeFileSync(file, text);
};

/** A file copied only when its bytes changed. */
const copyIfChanged = (from, to) => {
  if (!existsSync(to) || !readFileSync(to).equals(readFileSync(from))) copyFileSync(from, to);
};

/** The two-digit range of some trial folders: "07–08", or "05" alone. */
const rangeOf = (parts) => (parts.length === 1 ? parts[0].slice(0, 2) : `${parts[0].slice(0, 2)}–${parts.at(-1).slice(0, 2)}`);

/** A topic's own page (`<topic>/index.mdx`): its name, summary, place and cover, and a line on its trials. */
const topicIndex = (group, order, parts, cover) =>
  [
    "---",
    `title: ${JSON.stringify(group.name)}`,
    `summary: ${JSON.stringify(group.summary)}`,
    `order: ${order}`,
    ...(cover ? ["image: ./folder-cover.png", `imageAlt: ${JSON.stringify(`Topic: ${group.name}, trials ${rangeOf(parts)}.`)}`] : []),
    "---",
    "",
    `This topic holds trials ${rangeOf(parts)}. To read every trial in the order they ran, follow the series [${SERIES.name}](/blog/series/${SERIES.slug}).`,
    "",
  ].join("\n");

/**
 * The one series, every trial in the order they ran (`series/<slug>.mdx`). Every other `.mdx` and picture in
 * `series/` but the hand-written `index.mdx` (and its translations) is removed: trial-covers.mjs is the one source.
 */
const writeSeries = (folders) => {
  mkdirSync(SERIES_DIR, { recursive: true });
  const written = new Set();
  const cover = join(COVER_DIR, "series.png");
  if (existsSync(cover)) {
    copyIfChanged(cover, join(SERIES_DIR, `${SERIES.slug}.png`));
    written.add(`${SERIES.slug}.png`);
  }
  const text = [
    "---",
    `title: ${JSON.stringify(SERIES.name)}`,
    `summary: ${JSON.stringify(SERIES.summary)}`,
    "order: 10",
    ...(existsSync(cover) ? [`image: ./${SERIES.slug}.png`, `imageAlt: ${JSON.stringify(`The series ${SERIES.name}: trials ${rangeOf(folders)}.`)}`] : []),
    "articles:",
    ...folders.map((folder) => `  - ${topicOf(folder)}/${folder}`),
    "---",
    "",
    `Trials ${rangeOf(folders)}, in the order they ran. Each page opens with its question and the short answer, and later trials build on what earlier ones found.`,
    "",
  ].join("\n");
  writeIfChanged(join(SERIES_DIR, `${SERIES.slug}.mdx`), text);
  written.add(`${SERIES.slug}.mdx`);
  for (const name of readdirSync(SERIES_DIR)) if (!written.has(name) && !/^index(\.[a-z]{2})?\.mdx$/.test(name)) rmSync(join(SERIES_DIR, name));
};

/** Writes the topics, their articles and the series; a file is only rewritten when it changed, so watchers stay quiet. */
export function syncTrials() {
  const tracked = trackedFiles();
  const summaries = indexSummaries();
  const folders = readdirSync(REPO).filter((name) => TRIAL_DIR.test(name) && existsSync(join(REPO, name, "README.md"))).sort();
  /** Every file written, per topic folder: anything else in those folders is stale and goes. */
  const written = new Map(Object.values(GROUPS).map((group) => [group.slug, new Set()]));
  Object.values(GROUPS).forEach((group, index) => {
    const parts = folders.filter((folder) => topicOf(folder) === group.slug);
    const dir = join(ARTICLES, group.slug);
    if (parts.length === 0) return;
    mkdirSync(dir, { recursive: true });
    const cover = join(COVER_DIR, `topic-${group.slug}.png`);
    if (existsSync(cover)) {
      copyIfChanged(cover, join(dir, "folder-cover.png"));
      written.get(group.slug).add("folder-cover.png");
    }
    writeIfChanged(join(dir, "index.mdx"), topicIndex(group, (index + 1) * 10, parts, existsSync(cover)));
    written.get(group.slug).add("index.mdx");
  });
  for (const folder of folders) {
    const topic = topicOf(folder);
    const dir = join(ARTICLES, topic);
    const markdown = readFileSync(join(REPO, folder, "README.md"), "utf8");
    const { heading, body, images } = convert(markdown, folder, tracked);
    const summary = summaries.get(folder) ?? titleOf(heading);
    const hasCover = existsSync(join(REPO, folder, "cover.png"));
    const tags = COVERS[folder]?.tags ?? [];
    const updated = updatedOf(markdown);
    const frontmatter = [
      "---",
      `title: ${JSON.stringify(`${folder.slice(0, 2)} — ${titleOf(heading)}`)}`,
      `summary: ${JSON.stringify(summary)}`,
      `order: ${Number(folder.slice(0, 2)) + 1}`,
      `date: ${dateOf(folder, markdown)}`,
      ...(updated !== undefined ? [`updated: ${updated}`] : []),
      ...(tags.length > 0 ? [`tags: [${tags.join(", ")}]`] : []),
      // Its cover (`covers.mjs`): over its text, on its card and as its share image.
      ...(hasCover ? [`image: ./${folder}--cover.png`, `imageAlt: ${JSON.stringify(coverAlt(folder))}`] : []),
      `redirectFrom: [${OLD_FOLDER}/${folder}]`,
      "---",
      "",
    ];
    const imports = images.filter(({ id }) => id !== undefined).map(({ id, name }) => `import ${id} from "./${name}";`);
    const text = [...frontmatter, ...(imports.length > 0 ? [...imports, ""] : []), body.trimEnd(), ""].join("\n");
    if (hasCover) images.push({ from: join(REPO, folder, "cover.png"), name: `${folder}--cover.png`, id: undefined });
    for (const { from, name } of images) {
      copyIfChanged(from, join(dir, name));
      written.get(topic).add(name);
    }
    writeIfChanged(join(dir, `${folder}.mdx`), text);
    written.get(topic).add(`${folder}.mdx`);
  }
  for (const [topic, names] of written) {
    const dir = join(ARTICLES, topic);
    if (existsSync(dir)) for (const name of readdirSync(dir)) if (!names.has(name)) rmSync(join(dir, name));
  }
  // Before topics, the trials sat in one generated folder: nothing of it may stay.
  rmSync(join(ARTICLES, OLD_FOLDER), { recursive: true, force: true });
  writeSeries(folders);
  return folders;
}

if (process.argv[1] !== undefined && fileURLToPath(import.meta.url) === process.argv[1]) {
  const folders = syncTrials();
  console.log(`sync-trials: ${folders.length} articles in ${Object.keys(GROUPS).length} topics, and the series ${SERIES.slug}`);
}
