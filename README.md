# Spending a Claude plan's monthly API credit

Small, measured trials of what that credit pays for and how to spend it well, one experiment at a time: the API,
the Batch API, headless Claude Code (`claude -p`), the Agent SDK, Managed Agents, web search, code execution,
vision, caching, fast mode. Our trials spent a Max plan's $100 a month; the findings hold for any plan's credit.

**Which credit.** Claude's Max, Ultra and Team plans include a monthly **API credit**: $100 a month on Max, $200 on Ultra, $20 or
$100 per seat on Team ([Anthropic's help page](https://support.claude.com/en/articles/17154008-monthly-api-credits-for-max-ultra-and-team-plans)).
It is separate from the plan's own usage, and what is left at the end of the billing cycle is gone.

| ✅ The credit pays for | ❌ The credit doesn't pay for |
| --- | --- |
| Your own programs that call Claude | Claude Code as you know it: typing `claude`, in an editor, on the desktop or the web |
| Big batches of requests, at half price | Chatting on claude.ai, or in Cowork |
| Claude Code run by a command: `claude -p "do this"` | More usage when you hit your plan's limit |
| A chat in your terminal on the Agent SDK, [like ours](17-hand-driven-sessions/INSTALL.md) | Claude Code's GitHub Action, or runs started by an editor or the desktop app |
| Agents on your machine or in Anthropic's cloud | Claude on Bedrock, Vertex AI or Foundry |
| The Playground in the Claude Console | Other companies' apps that you log in to with Claude |

**If you sit in a Claude app, your plan pays. If a program or a command calls Claude, the credit can pay.** What real jobs cost, and how to
start: [the website's front page](https://sdlctools.github.io/claude-api-credit-trials/).

Each folder is one trial. Its `README.md` opens with the question and the short answer, then the setup, the exact
commands, a table of tokens, time and cost, the findings and what it spent; the scripts and raw outputs sit beside it.
The trials were driven from an interactive Claude Code session on a separate subscription, which the credit doesn't
cover; the credit was spent only through the tools it does cover. Prices are the list prices of December 2026.

The trials first ran on December 5, 2026 on the 5.5 models. Those that use Opus or Sonnet were repeated on December 29 on
Opus 5.6 and Sonnet 5.6, which cost the same per token; each article leads with the 5.6 results and compares them with 5.5.
Haiku 5.5 is still the current Haiku.

The same trials as a website, by topic and as one series in the order they ran, each with a cover that shows what it
does: https://sdlctools.github.io/claude-api-credit-trials/ (source in [`site/`](site/), deployed to GitHub Pages).

| Folder                                         | What                                                        | Status |
| ---------------------------------------------- | ----------------------------------------------------------- | ------ |
| [00-initial-research](00-initial-research/)    | What the credits cover, our org, prices, which credential, plan | Done   |
| [01-ant-sign-in](01-ant-sign-in/)              | `ant` sign-in works; credit moves within minutes ($100 → $99.99) | Done   |
| [02-claude-p](02-claude-p/)                    | `claude -p` runs on the credit via the `ant` profile, no key; a bug fix costs $0.03–0.04 on Sonnet 5.6 and $0.08–0.10 on Opus 5.6, which took more turns than Opus 5.5 ($0.064) | Done   |
| [03-lean-claude-p](03-lean-claude-p/)          | `--tools` alone cuts the fixed context 18.4K → 6.6K tokens; the same bug fix 31–43% cheaper | Done   |
| [04-batch-api](04-batch-api/)                  | Same 40 requests on Sonnet 5.6: $0.36 as normal calls, $0.18 as a batch, done in 56 s; exactly half (Billing confirmed it in the first round) | Done   |
| [05-code-review](05-code-review/)              | Code review of a whole codebase (one of our Python projects as the example) in batches over a cached 233K prefix, merged, verified by `claude -p`: with Opus 5.6 $11.82 for its half, 130 findings with Fable 5.2's, 77 of 78 high and medium confirmed; Opus 5.6 alone found all the high ones (first run, Opus 5.5 + Fable 5.2: $35.31, 106 findings) | Done   |
| [06-code-fix-pilot](06-code-fix-pilot/)        | Headless fix pilot: `claude -p` Opus 5.6 fixed 2 of trial 05's review findings test-first for $1.39 ($0.69 each; Opus 5.5 $0.65), with 23 failing-first tests that also found a gap in the 5.5 fix | Done   |
| [07-managed-agents](07-managed-agents/)        | Hosted agent + sandbox: trial 02's bug fix $0.067 on Opus 5.6, runtime $0.08/h only while working (18 s = $0.0004), idle free; a follow-up after the 5-min cache costs 4× a warm one | Done   |
| [08-agent-sdk](08-agent-sdk/)                  | Agent SDK via the profile bills the credit; empty `CLAUDE_CONFIG_DIR` makes the claude.ai login unreachable; a custom agent (in-process tool, hook, typed output) fixed trial 02 for $0.044 on Opus 5.6, $0.019 on Sonnet 5.6, $0.0015 on Haiku | Done   |
| [09-model-ladder](09-model-ladder/)            | Model/effort ladder, 13 graded tasks × 8 configs: Haiku 5.5 low passes well-specified work for 4% of Opus 5.6 high's cost; on a review of a small real module Sonnet 5.6 low found all 5 findings in 6 of 6 runs ($0.058), which took Opus 5.5 at high effort before ($0.20) | Done   |
| [10-web-research](10-web-research/)            | Web search + fetch: a 4-search fact check 5¢ on Haiku (all models 4/4); a survey of open-source tools, checked on GitHub: Opus 5.6 finds 25 real ones a run for $0.69, twice Opus 5.5, but three Haiku 5.5 runs together 28 for $0.29; dynamic filtering drops API citations; caching cuts Opus's token cost ~2.5× | Done   |
| [11-code-exec-skills](11-code-exec-skills/)    | Code execution + Files API + xlsx/pptx Skills on our own run data: all outputs correct (5/5 answers, 40/40 workbook values, clean decks); Haiku 5.5 $0.003–0.07 a job vs Opus 5.6 $0.05–3.16; an image viewed in the sandbox costs about a token per base64 character, so viewing small files halved the deck; files return only from `$OUTPUT_DIR` | Done   |
| [12-vision-pdf](12-vision-pdf/)                | Vision + PDF + structured outputs on 13 inputs of our own (screenshots, unlabelled chart, 288-cell table, deck PDF and its scan): Haiku 5.5 low 486.5/489 for $0.006 a pass, Sonnet 5.6 low 489/489 for $0.12, Opus 5.6 the same for $0.23; Haiku fills in fields it can't see; scans read as well as text PDFs | Done   |
| [13-haiku-merge](13-haiku-merge/)              | N × Haiku 5.5 high reviews merged vs one Opus review: on a 1,200-line review 6 Haiku runs + a Haiku merge found 9/9 verified findings for $0.15, Opus 5.6 medium 8–9/9 for $0.30 a run, Sonnet 5.6 6–7/9; the merged list is longer (21 vs 12) with 3 new real bugs | Done   |
| [14-haiku-scale](14-haiku-scale/)              | Haiku 5.5 at scale: $1 buys ~20,000 small extractions live (cached, $0.05/1K) or 40,000 in a batch, all 8,278 correct; the binding limit is 25 requests in flight per org (not on the Rate limits page), ~1,250/min; token limits never bind on Haiku; $0.64 | Done   |
| [15-long-conversations](15-long-conversations/) | Long sessions, 35 turns to 76K tokens: caching makes them 7–9× cheaper (Opus 5.6 $0.62 vs $5.47); message threads change neither price nor speed; on-demand compaction ~one turn's cost, saves on later turns, forgets raw details; threshold compaction lost the question it fired on; a >5-min pause rewrites the context (1-hour cache pays after one pause); the cache is shared org-wide by content | Done   |
| [16-fast-mode](16-fast-mode/)                  | Fast mode on Opus 5.5 (Opus 5.6 has none on the Claude API): `speed: "fast"`, 2.8× the output speed (380 vs 136 tok/s), a long answer 2.4× sooner, first token ~0.5 s; exactly 2× per token incl. cache, 2.3× per answer; separate caches per speed; works in `claude -p`; not for unattended work | Done   |
| [17-hand-driven-sessions](17-hand-driven-sessions/) | Working by hand on the credit, message by message: an Agent SDK chat that asks before it acts ([with install steps](17-hand-driven-sessions/INSTALL.md)), or `claude -p --resume`; about $0.70 for an 8-message coding session on Opus 5.6, and a real app in 6 messages for $0.72; a break over 5 minutes costs $0.14, or $0.012 with the 1-hour cache | Done   |
