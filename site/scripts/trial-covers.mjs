// Each trial's cover: its headline number, what that number means, and the group of trials it belongs to. The
// numbers are the trials' own (their line in ../README.md). `covers.mjs` draws them as ../NN-<slug>/cover.png;
// `sync-trials.mjs` gives the trial's article that image, with `coverAlt` as its words.

/** The groups, in order, each with its two gradient colours. */
export const GROUPS = {
  setup: { name: "Getting set up", from: "#1e3a8a", to: "#2563eb" },
  jobs: { name: "Batches and real jobs", from: "#4c1d95", to: "#7c3aed" },
  agents: { name: "Agents", from: "#134e4a", to: "#0d9488" },
  models: { name: "Models and tools", from: "#78350f", to: "#d97706" },
  scale: { name: "Scale and speed", from: "#831843", to: "#db2777" },
};

export const COVERS = {
  "00-initial-research": { group: "setup", stat: "$100", caption: "a month of API credit with a Max plan ($200 on Ultra, per seat on Team)" },
  "01-ant-sign-in": { group: "setup", stat: "$0.01", caption: "the first calls, on the Billing page within minutes" },
  "02-claude-p": { group: "setup", stat: "$0.05–0.07", caption: "a bug fix by headless Claude Code (claude -p)" },
  "03-lean-claude-p": { group: "setup", stat: "20K → 6.4K", caption: "tokens of fixed context: the same fix 39–50% cheaper" },
  "04-batch-api": { group: "jobs", stat: "−50%", caption: "the same 40 requests as a batch: $0.33 → $0.16" },
  "05-code-review": { group: "jobs", stat: "$35.31", caption: "a whole codebase reviewed by two models: 106 findings" },
  "06-code-fix-pilot": { group: "jobs", stat: "$0.65", caption: "a finding fixed test-first by claude -p" },
  "07-managed-agents": { group: "agents", stat: "$0.08/h", caption: "a hosted sandbox, only while it works; idle is free" },
  "08-agent-sdk": { group: "agents", stat: "$0.0015", caption: "a bug fix by the Agent SDK on Haiku 5.5 ($0.055 on Opus)" },
  "09-model-ladder": { group: "models", stat: "3%", caption: "of Opus high's cost: Haiku 5.5 low passes well-specified work" },
  "10-web-research": { group: "models", stat: "41", caption: "real tools found by web search across 5 runs, none invented" },
  "11-code-exec-skills": { group: "models", stat: "$0.003", caption: "an analysis in the code sandbox on Haiku 5.5; a deck $0.07" },
  "12-vision-pdf": { group: "models", stat: "486.5/489", caption: "fields read right from screenshots and PDFs on Haiku 5.5 low" },
  "13-haiku-merge": { group: "models", stat: "9/9", caption: "findings from six Haiku reviews merged, for $0.15" },
  "14-haiku-scale": { group: "scale", stat: "20,000", caption: "small extractions for $1, at most 25 requests in flight" },
  "15-long-conversations": { group: "scale", stat: "7–9×", caption: "cheaper long conversations with prompt caching" },
  "16-fast-mode": { group: "scale", stat: "2.8×", caption: "faster output from Opus 5.5 in fast mode, for twice the price" },
};

/** The cover's words for a reader who can't see it. */
export const coverAlt = (folder) => {
  const cover = COVERS[folder];
  return cover === undefined ? "" : `Trial ${folder.slice(0, 2)}, ${GROUPS[cover.group].name.toLowerCase()}: ${cover.stat}, ${cover.caption}.`;
};
