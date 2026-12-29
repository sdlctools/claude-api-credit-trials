<!-- date: 2026-12-05 -->
<!-- updated: 2026-12-29 -->
# 00 — Initial research: the plans' monthly API credit

Date: 2026-12-05. Goal of the whole study: find out what we can do with the monthly API credit of a Max
subscription, and how to spend it efficiently. Each trial gets its own folder (`01-…`, `02-…`) with its findings,
screenshots and diagrams.

## 1. What the credits are (support article)

Source: [Monthly API credits for Max, Ultra and Team plans](https://support.claude.com/en/articles/17154008-monthly-api-credits-for-max-ultra-and-team-plans)
(read 2026-12-05; paraphrased).

| Topic             | Finding                                                                                                                                           |
| ----------------- | ------------------------------------------------------------------------------------------------------------------------------------------------- |
| Amount            | Max $100/month, Ultra $200/month, Team $20 (Standard) / $100 (Premium) per seat, pooled, capped at $500                                           |
| Where they land   | One Console organization, linked from claude.ai → Settings → Billing → API credits. One plan ↔ one org; only support can change the link          |
| Covered           | Messages API, Message Batches API, Console Playground, Managed Agents, Agent SDK, `claude -p` **run yourself with an API key from the linked org** |
| Not covered       | Interactive Claude Code (terminal, IDE, desktop, web); Claude Code started by the GitHub Action, an IDE extension or the desktop app (even `-p`); extra usage; Bedrock / Vertex / Foundry; third-party apps |
| Expiry            | Don't roll over: unused credits expire at the end of each billing cycle                                                                           |
| Order of spending | Monthly credits first, then purchased credits                                                                                                     |
| When used up      | With no purchased credits or auto-reload, API requests stop until the next grant. Never charged to the Claude plan                                |
| Sharing           | Everyone with an API key in the linked org spends from the same balance (spend limits per workspace can cap it)                                  |

## 2. Our Console organization (observed 2026-12-05)

Org: a personal Console organization created with the Max plan; the top-right badge shows **$100**.

![Billing page](screenshots/02-console-billing.jpg)

| Item                  | Value                                                                       |
| --------------------- | --------------------------------------------------------------------------- |
| Purchased credits     | $0.00                                                                       |
| Promotional credit    | "API credit (Max)": $100.00 of $100.00                                      |
| Applies to            | Agent SDK, API, Batch API, Playground, Managed Agents                       |
| Granted / **expires** | Nov 30, 2026 / **Dec 23, 2026, 13:54 (GMT+2)**: 18 days left from today     |
| Payment method        | None on file, so **no overspend is possible**: at $0 the API simply refuses |
| Existing API keys     | `demo-key` and `test key`, both **expired**                                 |
| Rate-limit tier       | **Start tier**                                                              |

Rate limits (Start tier, per minute, as shown on Spending & usage → Rate limits):

| Model                          | Input tokens\* | Output tokens | Requests |
| ------------------------------ | -------------- | ------------- | -------- |
| Opus 5.5+, Sonnet 5.5+, Haiku 5.5 | 2M          | 400K          | 4K       |
| Fable 5.2, Fable 5             | 500K           | 100K          | 4K       |
| Opus 5, Sonnet 5, 4.x models   | 2M             | 400K          | 1K       |

\* excluding cache reads. "5.5+" is the page's own wording: Opus 5.6 shares one limit with Opus 5.5, and Sonnet 5.6 with
Sonnet 5.5 (checked 2026-12-29). Other quotas: Batch 1K requests/min and 200K queued; web search 30 uses/s; Files API 1,000 GB.
Fast mode: Opus 5.5 800K in / 160K out per minute; Fable 5.2 200K / 40K.
Not on the page, found in trial 14: **at most 25 requests in flight per organization, across all models** (429
"Number of concurrent requests … exceeded"). On Haiku this binds long before any per-minute limit.

## 3. What $100 buys (list prices, per 1M tokens)

| Model      | ID                  | Input | Output | ≈ tokens for $100                     |
| ---------- | ------------------- | ----- | ------ | ------------------------------------- |
| Fable 5.2  | `claude-fable-5-2`  | $8    | $40    | 12.5M in, or 2.5M out                 |
| Opus 5.6   | `claude-opus-5-6`   | $4    | $20    | 25M in, or 5M out                     |
| Sonnet 5.6 | `claude-sonnet-5-6` | $2    | $10    | 50M in, or 10M out                    |
| Haiku 5.5  | `claude-haiku-5-5`  | $0.10 | $0.50  | 1B in, or 200M out (≤100K-token prompts) |

Opus 5.6 and Sonnet 5.6 came out on Dec 21, 2026 at the prices of Opus 5.5 and Sonnet 5.5, which are still served. There is
no Haiku 5.6; Haiku 5.5 is the current one. The trials that use Opus or Sonnet were repeated on 5.6 on Dec 29.

Levers that stretch the budget (measured in the trials):

- **Batch API**: 50% off, asynchronous (results within 24 h). Good for bulk, non-urgent jobs.
- **Prompt caching**: cache reads cost 5% of input on Opus and Sonnet (5.5 and 5.6), 2.5% on Fable 5.2, 10% on Haiku 5.5. Good for repeated large context (a codebase, a document).
- **Effort** (`output_config.effort`): lower effort means fewer thinking tokens. Opus 5.6, Sonnet 5.6 and Haiku
  5.5 default to `medium`. Thinking can't be turned off on Opus 5.6 and Sonnet 5.6.
- **Model choice**: Haiku 5.5 is 40× cheaper per token than Opus 5.6, for simple extraction and classification.

## 4. Which credential to use

The Console's "Connect to the Claude API" dialog offers four ways:

| Option                     | What it is                                                  | Fits us?                                                                                   |
| -------------------------- | ----------------------------------------------------------- | ------------------------------------------------------------------------------------------ |
| **Your own machine**       | `ant auth login`: browser sign-in, short-lived OAuth tokens | **Yes, start here.** SDK scripts, `ant` commands, Batches, Managed Agents. No secret on disk to leak |
| Cloud or Kubernetes        | Workload Identity Federation (AWS, GCP, Azure, K8s)         | Not now                                                                                    |
| CI pipeline                | Workload Identity Federation from CI (e.g. GitHub OIDC)     | Later, if we want scheduled jobs in CI calling the API (not the Claude Code GitHub Action, which isn't covered) |
| **Somewhere else** (API key) | Classic `sk-ant-api03-…` key                               | **Second step**, for `claude -p` and tools that only read `ANTHROPIC_API_KEY`. Give it a short expiry |

```mermaid
flowchart LR
    subgraph creds[Credentials in the linked Console org]
        A[ant auth login<br/>named profile]
        K[API key<br/>short expiry]
    end
    A --> SDK[SDK scripts<br/>Messages / Batches]
    A --> CMA[Managed Agents<br/>via ant + SDK]
    K --> CP[claude -p<br/>headless Claude Code]
    K --> ASDK[Agent SDK]
    SDK --> C[($100 credits)]
    CMA --> C
    CP --> C
    ASDK --> C
    I[Interactive Claude Code<br/>our working session] -.->|not covered| X[its own subscription<br/>a separate claude.ai login]
```

### Risks to manage

1. **This Claude Code session could start billing the other org.** If Claude Code's own `/login` expires, it can
   switch to an `ant` sign-in without asking; the conversation then goes to, and is billed to, that Console org (and
   interactive Claude Code isn't covered by the credits). Mitigations: sign `ant` in under a **named profile**, never
   export `ANTHROPIC_PROFILE` or `ANTHROPIC_API_KEY` in the shell that starts Claude Code, and run `/login` as soon as
   Claude Code warns its login is expiring.
2. **An API key overrides everything in its shell.** Pass it to one command only (`env ANTHROPIC_API_KEY=… claude -p …`
   from a file outside any repo), never in `~/.bashrc`.
3. **Use-it-or-lose-it.** Credits expire Dec 23; plan the bigger trials before then.

## 5. Local environment (2026-12-05)

| Tool        | State                                                   |
| ----------- | ------------------------------------------------------- |
| `ant` CLI   | Not installed at first; 2.16.0 installed in trial 01        |
| Claude Code | 2.1.337                                                 |
| Node, npm   | Installed (for `@anthropic-ai/sdk`)                     |
| Python 3    | Installed (for `anthropic`)                             |
| `ANTHROPIC_*` env vars | None set                                     |

## 6. Open questions for the trials

The answers below give the 5.6 models' numbers where a trial was repeated on them.

1. ~~Does a call through the `ant` sign-in draw from the promotional credit?~~ **Yes**, the Billing balance updates within
   minutes; the Cost page lags by hours (trial 01).
2. ~~Does `claude -p` draw from the credit?~~ **Yes, with the `ant` profile and no API key** (trial 02).
3. ~~What does a headless Claude Code task cost?~~ A small bug fix: Sonnet 5.6 $0.03–0.04, Opus 5.6 $0.08–0.10, which is
   more than Opus 5.5 ($0.064) at the same price per token (trial 02).
4. ~~Batch API: real discount and turnaround for a bulk job.~~ **Exactly 50%**, confirmed on Billing; 40 requests
   came back in about 1–2 minutes (trial 04).
5. ~~Prompt caching: savings on a repeated large context (e.g. a whole repo).~~ **Batch + 1h cache + a
   `max_tokens: 0` pre-warm**: 24 of 26 batch requests read a 233K-token prefix at 5% (Opus) / 2.5% (Fable) of the
   uncached batch price (trial 05).
6. ~~Managed Agents: what a session costs (tokens + runtime) for a small task.~~ **Tokens as usual, plus $0.08 per
   active hour**, which is nothing for short tool work (18 s = $0.0004; idle time is free). Trial 02's fix cost
   $0.067 on Opus 5.6. A session's `list_cost` matched Billing to the cent. A follow-up after
   the 5-minute cache expires rewrites the whole context (trial 07).
7. What happens at $0: error message, and whether anything else is affected.
8. ~~What does a headless fix of a real finding cost, and is it mergeable?~~ **About $0.70 a finding** on Opus 5.6, $0.65 on
   5.5 (failing test first, fix, docs, commit), mergeable after a short interactive review. Opus cache reads cost $0.20/M,
   5% of input (trial 06).
9. ~~Does the Agent SDK bill the credit, and can it be kept off the Pro login?~~ **Yes:** `ANTHROPIC_PROFILE` on the
   command, plus an empty `CLAUDE_CONFIG_DIR` so no claude.ai login is visible (without the profile it fails "Not
   logged in"). Trial 02's fix: $0.044 on Opus 5.6, $0.019 on Sonnet 5.6, $0.0015 on Haiku 5.5 (trial 08).
10. ~~Which model and effort for which job?~~ **Well-specified work (spec + tests, extraction, arithmetic): Haiku 5.5
    low**, 0.99 on 12 tasks for 4% of Opus 5.6 high's cost. **Reviewing a small module of real code: Sonnet 5.6 low**, all 5
    verified findings in 6 of 6 runs for $0.058; on 5.5 that took Opus at high effort ($0.20). Effort above the default bought
    nothing on 5.6, and Fable 5.2 wasn't worth its price (trial 09). For a larger review, see 14.
11. ~~What do web search and fetch cost, and which model?~~ **$10 per 1,000 searches plus tokens; fetch has no fee.**
    A 4-search fact check: 5¢ on Haiku 5.5 (all models right). A survey of tools: Opus 5.6 found 25 real ones a run for $0.69,
    three Haiku 5.5 runs together 28 for $0.29. Dynamic filtering (the default) returns no API citations; `allowed_callers:
    ["direct"]` does. Use top-level `cache_control`: 81–92% of the loop's input was cache reads (trial 10).
12. ~~What do sandbox jobs (code execution, Files, Skills) cost?~~ **Only tokens**: container time is free within
    1,550 h/month, files are free. Haiku 5.5 did analysis, an xlsx and a pptx correctly for $0.003–0.07 each; an Opus deck
    costs $3.12–3.16, because an image viewed in the sandbox is billed at about a token per base64 character of its file.
    Viewing only small JPEGs halved it. Save outputs to `$OUTPUT_DIR` (trial 11).
13. ~~Can it pull typed data out of screenshots and PDFs, and which model?~~ **Yes, Haiku 5.5 low:** 486.5 of 489
    checks per pass over 13 inputs (screenshots, an unlabelled chart, a 288-cell table, a deck PDF and its scan) for
    half a cent, with structured outputs valid every time. Sonnet 5.6 low was perfect for 21× more, Opus 5.6 for 40×; their
    only edge is returning null for fields they can't see, which Haiku fills in. A scan reads as well as a text PDF and costs
    less (trial 12).
14. ~~Do several Haiku runs, merged, match one Opus run?~~ **Yes, or beat it.** On a 1,200-line review, 6 Haiku
    5.5 high runs merged by Haiku found all 9 verified findings for $0.15; one Opus 5.6 run found 8 or 9 for $0.30 at medium
    effort, Sonnet 5.6 6 or 7. The merge needs no strong model. The merged list is longer (21 vs 12 items), and 3 of its new
    items are real bugs the $35 review missed. Give Haiku high a 64K output cap (trial 13).
15. ~~What does $1 buy at scale, and which rate limit binds?~~ **About 20,000 small extractions live, 40,000 in a
    batch** (Haiku 5.5 low, cached prompt, all correct). The binding limit is **25 requests in flight for the
    whole org, across all models**, which the Rate limits page doesn't show: ~1,250 requests a minute at 1.1 s
    each. Token limits never bind on Haiku; `max_tokens` reserves nothing; cache reads don't count toward the
    input limit. Above the cap, use a batch: no cap, cache hits without a pre-warm, half price (trial 14).
16. ~~What does a long session cost per turn, and do threads or compaction help?~~ **Caching decides it:** with the
    cache a turn costs its new content at 1.25× plus 5% (Opus) of the history; a 35-turn Opus 5.6 session to 76K
    tokens cost $0.62 against $5.47 uncached. Message threads change neither price nor speed at that size.
    On-demand compaction costs about one turn, cuts later turns by a third to a half, and loses raw details;
    threshold compaction (50K minimum) lost the question it fired on. A pause over 5 minutes rewrites the context
    ($0.23 instead of $0.02 on Opus at 45K); a 1-hour cache pays from one such pause. The cache is shared org-wide
    by content (trial 15).
17. ~~Is fast mode worth its 2× price?~~ **Only where someone waits on each answer.** On our org it works as is
    (`speed: "fast"`, also `claude -p --settings '{"fastMode": true}'`): Opus 5.5 (not 5.6, which has no fast mode on the Claude API) writes 2.8× faster (380 vs 136
    tokens a second), a long answer arrives 2.4× sooner and the first token ~0.5 s. Every token costs exactly 2×,
    cache included, and the two speeds keep separate caches, so switching mid-session rewrites the context. A long
    answer cost 2.3×, a short `claude -p` fix 2.7×. Not for unattended jobs; Batch can't use it (trial 16).
18. ~~Can multi-step work be driven by hand, like a Claude Code terminal, on the credit?~~ **Yes:** a chat on the Agent SDK that asks
    before it acts, or `claude -p --resume` for every message. About $0.70 for eight messages of coding on Opus 5.6; a real small app
    took six messages and $0.72. Resuming costs nothing extra, but a break over five minutes rewrites the conversation ($0.14, or
    $0.012 with the 1-hour cache, which a person should use) (trial 17).

## 7. Proposed trials

The plan as it stood before the first trial. The trials that actually ran, in order, are in the
[index](../README.md); their numbers differ from this table's.

| #  | Trial                                    | Credential   | Expected cost |
| -- | ---------------------------------------- | ------------ | ------------- |
| 01 | Install `ant`, sign in (named profile), one Haiku and one Opus call; check Cost page | `ant` sign-in | < $0.05 |
| 02 | API key with short expiry, `claude -p` on a small task; check the credit moved | API key | < $1 |
| 03 | Batch API: the same bulk job (e.g. 100 summaries) sync vs batch          | `ant` sign-in | < $1 |
| 04 | Prompt caching on a large repo context                                    | `ant` sign-in | < $2 |
| 05 | Managed Agents: a small agent with a sandbox                             | `ant` sign-in | < $2 |
| 06 | Real work: pick useful jobs from our projects and run them on the credits | either | rest of the budget |
