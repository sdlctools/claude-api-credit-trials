// Each trial's cover shows what the trial does, as one of these (`covers.mjs` draws it as ../NN-<slug>/cover.png):
// - `flow`: boxes left to right, a label on each arrow; a box may be filled (`pick`) or a pile (`stack: n`); `cloud`
//   frames the boxes `from` one `to` another; `rows` sets two flows one under the other, for a comparison;
// - `fork`: one box, labelled arrows to its `branches`, the `pick` filled;
// - `grid`: rows by columns, the cells that `ran` outlined, the `picks` filled with a mark and a key;
// - `bars`: labelled values on one scale, the `pick` filled, the `unit` under;
// - `lists`: side by side, each a title, a mark and its items;
// - `stat`: one big number, only when it is the trial's general finding (Batch's −50%), never one run's cost or score.
// Each also has a caption (its finding, in words), its group (its topic on the site) and tags shared with another
// trial. `sync-trials.mjs` makes the cover the article's `image`, with `coverAlt` as its words.

/**
 * The groups, in order: each a **topic** of the site, a folder `articles/<slug>/` written by `sync-trials.mjs` (what a
 * trial is about), and a colour pair for its covers. A trial is in the group its cover names.
 */
export const GROUPS = {
  setup: { slug: "getting-set-up", name: "Getting set up", from: "#1e3a8a", to: "#2563eb",
    summary: "What the credit covers, how to reach it without touching your plan's own login, and how to make headless Claude Code lean." },
  jobs: { slug: "batches-and-real-jobs", name: "Batches and real jobs", from: "#4c1d95", to: "#7c3aed",
    summary: "The Batch API's half price, then a real job on the credit: a whole codebase reviewed, and its findings fixed headless." },
  agents: { slug: "agents", name: "Agents", from: "#134e4a", to: "#0d9488",
    summary: "Agents on the credit: Anthropic's hosted Managed Agents, the Agent SDK in your own code, and a chat you drive by hand." },
  models: { slug: "models-and-tools", name: "Models and tools", from: "#78350f", to: "#d97706",
    summary: "Which model and effort for which job, and what web search, code execution, vision and merged reviews cost." },
  scale: { slug: "scale-and-speed", name: "Scale and speed", from: "#831843", to: "#db2777",
    summary: "Thousands of small requests, long conversations and fast mode: where the limits and the costs really are." },
};

export const COVERS = {
  "00-initial-research": { group: "setup", tags: [],
    lists: [
      { title: "Pays for", mark: "✓", items: ["Messages and Batch API", "Console Playground", "Managed Agents", "Agent SDK", "claude -p, run yourself"] },
      { title: "Doesn't", mark: "✗", items: ["Interactive Claude Code", "Claude Code in an IDE, app, CI", "Extra usage", "Bedrock, Vertex, Foundry", "Third-party apps"] },
    ],
    caption: "A Claude plan's monthly API credit pays for the API and headless tools, not interactive Claude Code" },
  "01-ant-sign-in": { group: "setup", tags: [],
    flow: { nodes: [{ title: "ant auth login", sub: "--profile maxcredits" }, { title: "Browser", sub: "pick the Console org" }, { title: "Named profile", sub: "8-hour token, no key" }, { title: "--profile calls", sub: "the API credit pays" }],
      links: ["", "", ""] },
    caption: "Sign in with the ant CLI, no API key: calls with the profile spend the credit, on Billing within minutes" },
  "02-claude-p": { group: "setup", tags: ["headless", "sonnet", "opus"],
    fork: { from: { title: "claude -p", sub: "headless Claude Code" },
      branches: [{ label: "ANTHROPIC_PROFILE set", title: "Console org", sub: "the API credit pays", pick: true }, { label: "nothing set", title: "claude.ai login", sub: "your plan's own limits" }] },
    caption: "Headless Claude Code spends the API credit when the ant profile is set on the command; no key needed" },
  "03-lean-claude-p": { group: "setup", tags: ["headless", "cost"],
    bars: { unit: "tokens of fixed context per run", items: [
      { label: "default", value: 18399 },
      { label: "--tools Read,Edit,Bash", value: 6580, pick: true },
      { label: "+ 4 more flags", value: 6581 },
      { label: "+ own system prompt", value: 3569 },
    ] },
    caption: "Limiting its built-in tools cuts most of claude -p's fixed context; the same fix costs 30–40% less" },
  "04-batch-api": { group: "jobs", stat: "−50%", caption: "the same 40 requests as a batch: $0.36 → $0.18", tags: ["batch", "cost"] },
  "05-code-review": { group: "jobs", tags: ["review", "batch", "caching", "opus", "fable"],
    flow: { nodes: [{ title: "The codebase", sub: "one cached prompt" }, { title: "Review", sub: "9 areas × 2 models", stack: 18 }, { title: "Merge", sub: "one list" }, { title: "Verify", sub: "claude -p runs code" }],
      links: ["", "", ""], cloud: { from: 1, to: 3, label: "Batch API" } },
    caption: "A whole codebase reviewed in batches by two models, merged, then checked by running code" },
  "06-code-fix-pilot": { group: "jobs", tags: ["headless", "opus"],
    flow: { nodes: [{ title: "A finding", sub: "from the review" }, { title: "Failing test", sub: "written first" }, { title: "The fix", sub: "code, docs, commit" }, { title: "Your review", sub: "then merge" }],
      links: ["", "", ""], cloud: { from: 1, to: 3, label: "claude -p, unattended" } },
    caption: "Headless Claude Code fixes a finding test-first, unattended; you review it and merge" },
  "07-managed-agents": { group: "agents", tags: ["agents", "sandbox", "opus"],
    flow: { nodes: [{ title: "Your code", sub: "sends a task and files" }, { title: "Hosted agent", sub: "runs the loop" }, { title: "Sandbox", sub: "bash · read · write" }],
      links: ["task", "tools"], cloud: { from: 1, label: "Anthropic's cloud" } },
    caption: "Anthropic runs the agent and a sandbox for its tools; you send the task and read the events" },
  "08-agent-sdk": { group: "agents", tags: ["agents", "haiku", "opus"],
    flow: { nodes: [{ title: "Your program", sub: "Python, the Agent SDK" }, { title: "Agent loop", sub: "Claude Code inside" }, { title: "Your tools", sub: "in-process, hook-guarded" }, { title: "Typed result", sub: "JSON your code reads" }],
      links: ["", "", ""], cloud: { from: 0, to: 3, label: "your machine" } },
    caption: "The Agent SDK runs Claude Code inside your program, with your own tools, rules and typed output" },
  "09-model-ladder": { group: "models", tags: ["haiku", "opus", "sonnet", "fable"],
    grid: { rows: ["Fable 5.2", "Opus 5.6", "Sonnet 5.6", "Haiku 5.5"], cols: ["low", "medium", "high"],
      ran: ["Haiku 5.5 low", "Haiku 5.5 high", "Sonnet 5.6 low", "Sonnet 5.6 high", "Opus 5.6 low", "Opus 5.6 medium", "Opus 5.6 high", "Fable 5.2 high"],
      picks: [{ cell: "Haiku 5.5 low", mark: "✓", note: "well-specified work" }, { cell: "Sonnet 5.6 low", mark: "★", note: "reviewing a small module" }] },
    caption: "Go to the bottom of the ladder for well-specified work; Sonnet at low effort reviews a small module of real code" },
  "10-web-research": { group: "models", tags: ["haiku", "opus"],
    flow: { nodes: [{ title: "A question", sub: "with sources, please" }, { title: "Web search", sub: "finds pages" }, { title: "Web fetch", sub: "reads them" }, { title: "Cited answer", sub: "every claim sourced" }],
      links: ["", "", ""], cloud: { from: 1, to: 3, label: "run by Anthropic" } },
    caption: "Claude searches, reads and cites the web; three cheap runs find as much as one dear one, for less" },
  "11-code-exec-skills": { group: "models", tags: ["sandbox", "haiku", "opus"],
    flow: { nodes: [{ title: "Your files", sub: "uploaded once" }, { title: "Claude runs code", sub: "analysis, xlsx, pptx skills" }, { title: "Results", sub: "answers, a workbook, a deck" }],
      links: ["", ""], cloud: { from: 1, to: 2, label: "Anthropic's sandbox" } },
    caption: "Claude turns uploaded files into answers, a workbook or a deck in a free sandbox; Haiku is enough" },
  "12-vision-pdf": { group: "models", tags: ["haiku", "opus"],
    flow: { nodes: [{ title: "Screenshot or PDF", sub: "charts, tables, scans" }, { title: "Haiku 5.5", sub: "reads the image" }, { title: "Typed fields", sub: "JSON, schema-checked" }],
      links: ["image", "schema"] },
    caption: "Screenshots, charts and PDFs, scans too, read into typed JSON fields by a small model" },
  "13-haiku-merge": { group: "models", tags: ["review", "haiku", "opus"],
    flow: { rows: [
      { label: "Breadth", nodes: [{ title: "Haiku review", sub: "the same code", stack: 6 }, { title: "Merge", sub: "by Haiku" }, { title: "One list", sub: "deduplicated" }], links: ["", ""] },
      { label: "Depth", nodes: [{ title: "Opus review", sub: "one run" }, { title: "Its list", sub: "often one fewer" }], links: [""] },
    ] },
    caption: "Six Haiku reviews merged by Haiku find as much as one Opus review or more, for half its price" },
  "14-haiku-scale": { group: "scale", tags: ["batch", "haiku"],
    flow: { rows: [
      { label: "Live", nodes: [{ title: "Your requests", sub: "small, many", stack: "1000s" }, { title: "25 in flight", sub: "per org, all models", pick: true }, { title: "Answers", sub: "~1,250 a minute" }], links: ["", ""] },
      { label: "Batch", nodes: [{ title: "One batch", sub: "any size" }, { title: "No cap", sub: "half the price" }, { title: "Answers", sub: "within minutes" }], links: ["", ""] },
    ] },
    caption: "At scale the limit is requests in flight, not tokens; a batch has no cap and costs half" },
  "15-long-conversations": { group: "scale", stat: "7–9×", caption: "cheaper long conversations with prompt caching", tags: ["caching", "opus"] },
  "16-fast-mode": { group: "scale", stat: "2.8×", caption: "faster output from Opus 5.5 in fast mode, for twice the price", tags: ["opus"] },
  "17-hand-driven-sessions": { group: "agents", tags: ["agents", "headless", "caching", "opus"],
    flow: { nodes: [{ title: "You", sub: "one message at a time" }, { title: "The chat", sub: "one session, kept" }, { title: "Asks you first", sub: "edits, commands" }, { title: "Your folder", sub: "code, tests, commits" }],
      links: ["", "", ""], cloud: { from: 1, to: 3, label: "the API credit pays" } },
    caption: "Work by hand on the credit, message by message; keep the cache for an hour, or every break costs" },
};

/** The two-digit ranges of some trial folders: "07–08", "05" alone, or "07–08, 17" where a topic skips some. */
export const rangeOf = (parts) => {
  const runs = [];
  for (const number of parts.map((part) => part.slice(0, 2))) {
    const run = runs.at(-1);
    if (run !== undefined && Number(run.at(-1)) + 1 === Number(number)) run.push(number);
    else runs.push([number]);
  }
  return runs.map((run) => (run.length === 1 ? run[0] : `${run[0]}–${run.at(-1)}`)).join(", ");
};

/** The cover's words for a reader who can't see it. */
export const coverAlt = (folder) => {
  const cover = COVERS[folder];
  if (cover === undefined) return "";
  const flowText = (flow) => flow.nodes.map((node) => (node.stack ? `${node.stack} × ${node.title}` : node.title)).join(" → ");
  if (cover.lists !== undefined) {
    const lists = cover.lists.map((list) => `${list.title.toLowerCase()}: ${list.items.join(", ")}`).join("; ");
    return `Trial ${folder.slice(0, 2)}, ${GROUPS[cover.group].name.toLowerCase()}: two lists, ${lists}. ${cover.caption}.`;
  }
  if (cover.bars !== undefined) {
    const items = cover.bars.items.map((item) => `${item.label} ${item.value.toLocaleString("en")}`).join(", ");
    return `Trial ${folder.slice(0, 2)}, ${GROUPS[cover.group].name.toLowerCase()}: a bar chart of ${cover.bars.unit}: ${items}. ${cover.caption}.`;
  }
  if (cover.fork !== undefined) {
    const ways = cover.fork.branches.map((branch) => `${branch.label}, ${branch.title} (${branch.sub})`).join("; ");
    return `Trial ${folder.slice(0, 2)}, ${GROUPS[cover.group].name.toLowerCase()}: a fork from ${cover.fork.from.title}: ${ways}. ${cover.caption}.`;
  }
  if (cover.grid !== undefined) {
    const picks = cover.grid.picks.map((pick) => `${pick.cell} effort for ${pick.note}`).join(", ");
    return `Trial ${folder.slice(0, 2)}, ${GROUPS[cover.group].name.toLowerCase()}: a grid of models by effort, ${cover.grid.ran.length} of them tried; the picks: ${picks}. ${cover.caption}.`;
  }
  const what = cover.flow === undefined ? cover.stat
    : cover.flow.rows === undefined ? `a diagram, ${flowText(cover.flow)}`
    : `a diagram comparing ${cover.flow.rows.map((row) => `${row.label.toLowerCase()} (${flowText(row)})`).join(" with ")}`;
  // A number's caption goes on after it; a diagram's caption is a sentence of its own.
  return `Trial ${folder.slice(0, 2)}, ${GROUPS[cover.group].name.toLowerCase()}: ${what}${cover.flow === undefined ? "; " : ". "}${cover.caption}.`;
};

/** The one **series**: every trial, in the order they ran, since each builds on the ones before (`/blog/series/<slug>`). */
export const SERIES = {
  slug: "all-the-trials",
  name: "All the trials, in order",
  summary: "Every trial from the first sign-in to a session driven by hand, in the order they ran: each one builds on those before it.",
  from: "#0f172a",
  to: "#334155",
};
