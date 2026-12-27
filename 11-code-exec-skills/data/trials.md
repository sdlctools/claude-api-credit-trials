# Research: spending a $100/month Max-plan API credit (Dec 2026)

Credit: $100 promotional API credit, expires Dec 23, 2026. Spent so far: $49.71; left: $50.29 (Console Billing).
Rule: this research runs from a Claude Code session on a separate Pro plan; the credit is reached only through a named `ant` profile, never mixed with the Pro login.

## Trials (folder | what was learned | status)

- **00-initial-research**: What the credits cover, our org, prices, which credential, plan (Done)
- **01-ant-sign-in**: `ant` sign-in works; credit moves within minutes ($100 → $99.99) (Done)
- **02-claude-p**: `claude -p` runs on the credit via the `ant` profile, no key; a bug fix costs $0.05–0.07 (Done)
- **03-lean-claude-p**: `--tools` + 4 flags cut fixed context 20K → 6.4K tokens; same bug fix 39–50% cheaper (Done)
- **04-batch-api**: Same 40 requests: $0.33 as normal calls, $0.16 as a batch (Billing confirms); batch done in 114 s (Done)
- **05-dream-cli-review**: Real job: dream-cli reviewed by Opus 5.5 + Fable 5.2 (batches, cached 233K prefix), merged, verified by `claude -p`; $35.31, 106 findings, 56/57 confirmed (Done)
- **06-dream-cli-fix-pilot**: Headless fix pilot: `claude -p` Opus 5.5 fixed 2 dream-cli findings test-first for $1.30 ($0.65 each), merged after a short review; the rest deferred, plan moved to dream-cli `docs/fixes/` (Done)
- **07-managed-agents**: Hosted agent + sandbox: trial 02's bug fix $0.065 (≈ `claude -p`), runtime $0.08/h only while working (17 s = $0.0004), idle free; a follow-up after the 5-min cache costs 5× a warm one; session 13¢ = Billing (Done)
- **08-agent-sdk**: Agent SDK via the profile bills the credit; empty `CLAUDE_CONFIG_DIR` makes the Pro login unreachable; custom agent (in-process tool, hook, typed output) fixed trial 02 for $0.055 on Opus, $0.0015 on Haiku (Done)
- **09-model-ladder**: T11 model/effort ladder, 13 graded tasks × 8 configs: Haiku 5.5 low passes well-specified work for 3% of Opus high's cost; on a real code review only Opus 5.5 high found all 5 findings every run ($0.20); low effort worst; Fable no better; $9.42 (Done)
- **10-web-research**: T12 web search + fetch: a 4-search fact check 5¢ on Haiku (all models 4/4); a cited survey found 41 real tools across 5 runs, Haiku 5.5 high most (19) for $0.07 vs Opus 15 for $0.75; dynamic filtering drops API citations; caching cut Opus's loop cost ~4.5×; $2.40 (Done)

## Main recommendations so far
- Well-specified work (code from a spec with tests, extraction, arithmetic): Claude Haiku 5.5 at low effort, ~3% of Opus 5.5 high's cost, same scores.
- Judgment over real code (reviews): Claude Opus 5.5 at high effort; never low effort. Fable 5.2 was not better, at 3.3x the cost.
- Bulk read-only jobs: Batch API, exactly 50% off. Repeated large context: prompt caching (cache reads 5% of input on Opus).
- Tool loops (web search, agents): always enable caching; 87-93% of input became cache reads.
- Web research that lists things: several cheap Haiku runs merged beat one Opus run.
- Headless coding: claude -p, the Agent SDK or Managed Agents all bill the credit; a small fix costs $0.05-0.07 on Opus, a real finding fixed test-first $0.65.
