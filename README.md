# Spending a Claude plan's monthly API credit

Small, measured trials of what that credit pays for and how to spend it well, one experiment at a time: the API,
the Batch API, headless Claude Code (`claude -p`), the Agent SDK, Managed Agents, web search, code execution,
vision, caching, fast mode. Our trials spent a Max plan's $100 a month; the findings hold for any plan's credit.

**Which credit.** Claude's Max, Ultra and Team plans include a monthly **API credit**: $100 a month on Max, $200 on
Ultra, $20–100 per seat on Team ([Anthropic's support
article](https://support.claude.com/en/articles/17154008-monthly-api-credits-for-max-ultra-and-team-plans)). It is
neither the plan's own usage (claude.ai and Claude Code, which run on the plan's limits) nor credit you buy: it is a
promotional credit, granted each month to one Claude Console organization linked to the plan, listed on that
organization's Billing page under *Promotional credits*, and gone at the end of the billing cycle if unspent. It pays
for the API, the Batch API, the Playground, Managed Agents, the Agent SDK and headless Claude Code (`claude -p`), but
not for interactive Claude Code.

Each folder is one trial. Its `README.md` opens with the question and the short answer, then the setup, the exact
commands, a table of tokens, time and cost, the findings and what it spent; the scripts and raw outputs sit beside it.
The trials were driven from an interactive Claude Code session on a separate subscription, which the credit doesn't
cover; the credit was spent only through the tools it does cover. Prices are the list prices of December 2026.

The same trials as a website, by topic and as one series in the order they ran, each with a cover that shows what it
does: https://sdlctools.github.io/claude-api-credit-trials/ (source in [`site/`](site/), deployed to GitHub Pages).

| Folder                                         | What                                                        | Status |
| ---------------------------------------------- | ----------------------------------------------------------- | ------ |
| [00-initial-research](00-initial-research/)    | What the credits cover, our org, prices, which credential, plan | Done   |
| [01-ant-sign-in](01-ant-sign-in/)              | `ant` sign-in works; credit moves within minutes ($100 → $99.99) | Done   |
| [02-claude-p](02-claude-p/)                    | `claude -p` runs on the credit via the `ant` profile, no key; a bug fix costs $0.05–0.07 | Done   |
| [03-lean-claude-p](03-lean-claude-p/)          | `--tools` + 4 flags cut fixed context 20K → 6.4K tokens; same bug fix 39–50% cheaper | Done   |
| [04-batch-api](04-batch-api/)                  | Same 40 requests: $0.33 as normal calls, $0.16 as a batch (Billing confirms); batch done in 114 s | Done   |
| [05-code-review](05-code-review/)              | Code review of a whole codebase (one of our Python projects as the example) by Opus 5.5 + Fable 5.2 (batches, cached 233K prefix), merged, verified by `claude -p`; $35.31, 106 findings, 56/57 confirmed | Done   |
| [06-code-fix-pilot](06-code-fix-pilot/)        | Headless fix pilot: `claude -p` Opus 5.5 fixed 2 of trial 05's review findings test-first for $1.30 ($0.65 each), merged after a short review; the rest deferred | Done   |
| [07-managed-agents](07-managed-agents/)        | Hosted agent + sandbox: trial 02's bug fix $0.065 (≈ `claude -p`), runtime $0.08/h only while working (17 s = $0.0004), idle free; a follow-up after the 5-min cache costs 5× a warm one; session 13¢ = Billing | Done   |
| [08-agent-sdk](08-agent-sdk/)                  | Agent SDK via the profile bills the credit; empty `CLAUDE_CONFIG_DIR` makes the Pro login unreachable; custom agent (in-process tool, hook, typed output) fixed trial 02 for $0.055 on Opus, $0.0015 on Haiku | Done   |
| [09-model-ladder](09-model-ladder/)            | Model/effort ladder, 13 graded tasks × 8 configs: Haiku 5.5 low passes well-specified work for 3% of Opus high's cost; on a real code review only Opus 5.5 high found all 5 findings every run ($0.20); low effort worst; Fable no better; $9.42 | Done   |
| [10-web-research](10-web-research/)            | Web search + fetch: a 4-search fact check 5¢ on Haiku (all models 4/4); a cited survey found 41 real tools across 5 runs, Haiku 5.5 high most (19) for $0.07 vs Opus 15 for $0.75; dynamic filtering drops API citations; caching cut Opus's loop cost ~4.5×; $2.40 | Done   |
| [11-code-exec-skills](11-code-exec-skills/)    | Code execution + Files API + xlsx/pptx Skills on our own run data: all outputs correct (5/5 answers, 40/40 workbook values, clean decks); Haiku 5.5 $0.003–0.07 a job vs Opus $0.06–3.12; image-viewing loops are the cost trap; files return only from `$OUTPUT_DIR`; $3.80 | Done   |
| [12-vision-pdf](12-vision-pdf/)                | Vision + PDF + structured outputs on 13 inputs of our own (screenshots, unlabelled chart, 288-cell table, deck PDF and its scan): Haiku 5.5 low 486.5/489 for $0.006 a pass, Opus 5.5 489/489 for $0.23; Haiku fills in fields it can't see; scans read as well as text PDFs; $0.27 | Done   |
| [13-haiku-merge](13-haiku-merge/)              | N × Haiku 5.5 high reviews merged vs one Opus 5.5 high: on a 1,200-line review 6 Haiku runs + a Haiku merge found 9/9 verified findings for $0.15, Opus high 7–8/9 for $0.49 a run; Haiku merger = Opus merger; longer list (21 vs 12) with 3 new real bugs; research: separate runs find different tools; $2.04 | Done   |
| [14-haiku-scale](14-haiku-scale/)              | Haiku 5.5 at scale: $1 buys ~20,000 small extractions live (cached, $0.05/1K) or 40,000 in a batch, all 8,278 correct; the binding limit is 25 requests in flight per org (not on the Rate limits page), ~1,250/min; token limits never bind on Haiku; $0.64 | Done   |
| [15-long-conversations](15-long-conversations/) | Long sessions, 35 turns to 76K tokens: caching makes them 7–9× cheaper (Opus 5.5 $0.62 vs $5.46); message threads change neither price nor speed; on-demand compaction ~one turn's cost, saves on later turns, forgets raw details; threshold compaction lost the question it fired on; a >5-min pause rewrites the context (1-hour cache pays after one pause); the cache is shared org-wide by content; $1.51 | Done   |
| [16-fast-mode](16-fast-mode/)                  | Fast mode on Opus 5.5: open to our org as is (`speed: "fast"`), 2.8× the output speed (380 vs 136 tok/s), a long answer 2.4× sooner, first token ~0.5 s; exactly 2× per token incl. cache (Billing to the cent), 2.3× per answer; separate caches per speed; works in `claude -p --settings '{"fastMode": true}'` (fix 6.8 s vs 10 s, 2.7× the cost); not for unattended work; $1.43 | Done   |
