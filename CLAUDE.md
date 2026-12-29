# Claude API credit trials

Small, measured trials of what the monthly API credit of Claude Max, Ultra and Team plans pays for, and how to spend it
well. The trials are the content; `site/` publishes them as a website.

## Layout

| Path                     | What                                                                         |
| ------------------------ | ---------------------------------------------------------------------------- |
| `README.md`              | Index of trials: one line each, with status                                  |
| `NN-<slug>/README.md`    | One trial: question and short answer first, setup, commands, results, findings |
| `NN-<slug>/raw/`         | Raw outputs (API responses, `claude -p --output-format json`)                |
| `NN-<slug>/screenshots/` | Console screenshots, with the account's name painted over                    |
| `NN-<slug>/cover.png`    | Its cover (1200 × 630): over its page, on its card, its share image; drawn by `site/scripts/covers.mjs` |
| `site/`                  | The website (react-mdx-blog template); its own `CLAUDE.md` explains it      |
| `.github/workflows/`     | `pages.yml`: builds `site/` and deploys it to GitHub Pages on a push to `main` |

A trial's README is the one source of its page: `site/scripts/sync-trials.mjs` turns it into the site's article.
It starts with `<!-- date: YYYY-MM-DD -->` (the day it first ran; GitHub hides the line), `<!-- updated: YYYY-MM-DD -->`
if it was repeated or changed in substance later, and its `# ` title. Each README:
the question and the short answer first, then setup, the exact commands, a results table (tokens, time, cost),
findings, spend, and what's next, with Mermaid diagrams where a flow helps. Then add its line to `README.md`, and its
cover in `site/scripts/trial-covers.mjs`: a caption, a group (its topic on the site; it joins the series of all trials
by its number) and tags shared with at least one other trial. **A cover shows what the trial does** (a `flow`, `fork`,
`grid`, `bars` or `lists`); a big number (`stat`) only when it is the trial's general finding (Batch's −50%), never
one run's cost or score. Then `node site/scripts/covers.mjs NN-<slug>` (needs a local Chrome), look at the PNG at full
size and at card size, and commit it.

## Rules

- **Neutral, for any reader.** No account or org names, emails, keys, local paths (`/home/<name>`), or notes about
  who decided what. Screenshots of the Console get the account box (bottom left) painted over before they're added.
  The example project of the code review trials is [dream-cli](https://github.com/sdlctools/dream-cli).
- **Credentials.** The credit's Console org is reached through an `ant` profile (here `maxcredits`), never a key in
  the repo:
  - `ant --profile maxcredits …` for the API; `env -i HOME=$HOME PATH=$PATH ANTHROPIC_PROFILE=maxcredits claude -p …`
    for headless Claude Code, plus an empty `CLAUDE_CONFIG_DIR=$(mktemp -d)` so a missing profile fails instead of
    falling back to a claude.ai login (trial 08).
  - Never export `ANTHROPIC_PROFILE` or `ANTHROPIC_API_KEY` in a shell or settings file, and never make the profile
    the active one: an interactive Claude Code session would then bill the credit's org.
  - No key, token or `.env` in the repo (`.gitignore`).
- **Cost control.** Every `claude -p` run gets `--max-budget-usd`, `--no-session-persistence` and a tight
  `--allowedTools`. Log the cost of every run from the response (`usage`, `total_cost_usd`) and check the Console's
  Billing page after a trial (it updates within minutes; Cost and Claude Code usage lag by hours).
- **Commit after each trial or other logical change.** The subject says what was learned; the body says why.

## Models (list prices per 1M tokens, input / output, December 2026)

Fable 5.2 $8/$40 · Opus 5.6 and 5.5 $4/$20 · Sonnet 5.6 and 5.5 $2/$10 · Haiku 5.5 $0.10/$0.50 (there is no Haiku 5.6).
Cache reads 5% of input on Opus and Sonnet, 2.5% on Fable 5.2, 10% on Haiku; cache writes 1.25×; Batch API 50% off. Opus
5.6 and Sonnet 5.6 always think; thinking tokens are billed as output. Fast mode: Opus 5.5, not 5.6 (Claude API).

## Two rounds

The trials first ran on 2026-12-05 on the 5.5 models; those that use Opus or Sonnet were repeated on 2026-12-29 on 5.6. An
article leads with the 5.6 results and compares them with 5.5. First-round files are in `raw/`, `runs/`, `out/` and
`outputs/`, second-round ones in the same names with `-5.6`. When a model is compared with its predecessor, keep the prompts,
the inputs and the judge the same, and rerun the old model the same day where the tool around it has changed.
