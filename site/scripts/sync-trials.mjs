// Turns the trial write-ups (../NN-<slug>/README.md) into the site's articles
// (src/views/blog/articles/trials/NN-<slug>.mdx). The READMEs stay the one
// source: the articles are generated, gitignored, and rewritten whenever Vite
// loads its config (yarn dev, build, test), so the site never lags them.
//
// What changes on the way from Markdown to MDX:
// - the "# " title moves into the frontmatter (an article may have no h1 of its
//   own), with the trial's line from the index (../README.md) as its summary;
// - outside code, "{", "}" and "<" are escaped: MDX would read them as JSX;
// - a link to another trial becomes its page here; a link to any other file of
//   the repository goes to that file on GitHub (REPO_URL); a link outside the
//   repository keeps its text and loses the link;
// - a screenshot is copied beside the article and shown with <ArticleImage>;
// - the trial's cover.png (scripts/covers.mjs), if any, becomes the article's `image`: its card's picture and share image.
//
// Run by hand: node scripts/sync-trials.mjs
import { execFileSync } from "node:child_process";
import { copyFileSync, existsSync, mkdirSync, readFileSync, readdirSync, rmSync, statSync, writeFileSync } from "node:fs";
import { basename, dirname, join, posix } from "node:path";
import { fileURLToPath } from "node:url";

import { COVERS, GROUPS, coverAlt } from "./trial-covers.mjs";

const SITE = fileURLToPath(new URL("..", import.meta.url));
const REPO = join(SITE, "..");
const OUT = join(SITE, "src/views/blog/articles/trials");
/** The series (`articles/series/`): one per group of `trial-covers.mjs`; its `index.mdx` is written by hand. */
const SERIES = join(SITE, "src/views/blog/articles/series");
/** Where readers find the files the trials link to. */
export const REPO_URL = "https://github.com/sdlctools/claude-api-credit-trials";
const BRANCH = "main";
const TRIAL_DIR = /^(\d{2})-[a-z0-9-]+$/;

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

/** Where a link in folder/README.md should go on the site, or undefined to drop the link. */
const linkTarget = (href, folder, tracked) => {
  if (/^[a-z][a-z0-9+.-]*:/i.test(href) || href.startsWith("#")) return href;
  const [path, anchor] = href.split("#");
  const target = posix.normalize(posix.join(folder, path)).replace(/\/$/, "");
  const hash = anchor === undefined ? "" : `#${anchor}`;
  if (target.startsWith("..")) return undefined;
  const trial = /^(\d{2}-[a-z0-9-]+)(\/README\.md)?$/.exec(target);
  if (trial !== null && TRIAL_DIR.test(trial[1]) && existsSync(join(REPO, trial[1], "README.md"))) return `/blog/trials/${trial[1]}${hash}`;
  if (target === "README.md" || target === ".") return "/blog/trials";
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

/**
 * The series: one per group, its trials in trial order (`/blog/series/<slug>`). Every other `.mdx` in `series/` but
 * the hand-written `index.mdx` (and its translations) is removed: the groups are the one source.
 */
const writeSeries = (folders) => {
  mkdirSync(SERIES, { recursive: true });
  const written = new Set();
  Object.entries(GROUPS).forEach(([key, group], index) => {
    const parts = folders.filter((folder) => COVERS[folder]?.group === key);
    if (parts.length === 0) return;
    const range = parts.length === 1 ? parts[0].slice(0, 2) : `${parts[0].slice(0, 2)}–${parts.at(-1).slice(0, 2)}`;
    const text = [
      "---",
      `title: ${JSON.stringify(group.name)}`,
      `summary: ${JSON.stringify(group.summary)}`,
      `order: ${(index + 1) * 10}`,
      "articles:",
      ...parts.map((folder) => `  - trials/${folder}`),
      "---",
      "",
      `Trials ${range}, in the order they ran. Each page opens with its question and the short answer; the parts below link to them in turn.`,
      "",
    ].join("\n");
    writeIfChanged(join(SERIES, `${group.slug}.mdx`), text);
    written.add(`${group.slug}.mdx`);
  });
  for (const name of readdirSync(SERIES)) if (!written.has(name) && !/^index(\.[a-z]{2})?\.mdx$/.test(name)) rmSync(join(SERIES, name));
};

/** Writes the articles; a file is only rewritten when its text changed, so watchers stay quiet. */
export function syncTrials() {
  mkdirSync(OUT, { recursive: true });
  const tracked = trackedFiles();
  const summaries = indexSummaries();
  const written = new Set(["index.mdx"]);
  const folders = readdirSync(REPO).filter((name) => TRIAL_DIR.test(name) && existsSync(join(REPO, name, "README.md"))).sort();
  for (const folder of folders) {
    const markdown = readFileSync(join(REPO, folder, "README.md"), "utf8");
    const { heading, body, images } = convert(markdown, folder, tracked);
    const summary = summaries.get(folder) ?? titleOf(heading);
    const frontmatter = [
      "---",
      `title: ${JSON.stringify(`${folder.slice(0, 2)} — ${titleOf(heading)}`)}`,
      `summary: ${JSON.stringify(summary)}`,
      `order: ${Number(folder.slice(0, 2)) + 1}`,
      `date: ${dateOf(folder, markdown)}`,
      // Its cover (`covers.mjs`): the picture on its card and its share image.
      ...(existsSync(join(REPO, folder, "cover.png")) ? [`image: ./${folder}--cover.png`, `imageAlt: ${JSON.stringify(coverAlt(folder))}`] : []),
      "---",
      "",
    ];
    const imports = images.filter(({ id }) => id !== undefined).map(({ id, name }) => `import ${id} from "./${name}";`);
    const text = [...frontmatter, ...(imports.length > 0 ? [...imports, ""] : []), body.trimEnd(), ""].join("\n");
    if (existsSync(join(REPO, folder, "cover.png"))) images.push({ from: join(REPO, folder, "cover.png"), name: `${folder}--cover.png`, id: undefined });
    for (const { from, name } of images) {
      if (!existsSync(join(OUT, name)) || !readFileSync(join(OUT, name)).equals(readFileSync(from))) copyFileSync(from, join(OUT, name));
      written.add(name);
    }
    const file = join(OUT, `${folder}.mdx`);
    if (!existsSync(file) || readFileSync(file, "utf8") !== text) writeFileSync(file, text);
    written.add(`${folder}.mdx`);
  }
  for (const name of readdirSync(OUT)) if (!written.has(name)) rmSync(join(OUT, name));
  writeSeries(folders);
  return folders;
}

if (process.argv[1] !== undefined && fileURLToPath(import.meta.url) === process.argv[1]) {
  const folders = syncTrials();
  console.log(`sync-trials: ${folders.length} articles in ${posix.relative(posix.join(REPO), OUT) || dirname(OUT)}`);
}
