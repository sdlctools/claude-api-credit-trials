<!-- date: 2026-12-05 -->
<!-- updated: 2026-12-29 -->
# 01 — `ant` sign-in: first calls on the credits

First run 2026-12-05, calls repeated 2026-12-29 on Opus 5.6. Question: do API calls made through the `ant` CLI sign-in spend the Max plan's promotional credit?

**Answer: yes, and immediately.** Two small calls took the "API credit (Max)" from $100.00 to $99.99 within minutes.
Purchased credits stayed at $0.00.

## Setup

| Step | Who | What |
| ---- | --- | ---- |
| 1 | User | Installed `ant` 2.16.0 (`/home/user/go/bin/ant`) |
| 2 | User, own terminal | `ant auth login --profile maxcredits` → chose the Max plan's Console org, workspace "Default" |
| 3 | Claude | **Turned off the active profile** (see below); every call passes `--profile maxcredits` |

What the sign-in gave us (`ant --profile maxcredits auth status`):

- Credential type `user_oauth`, token `sk-ant-oat01-…`, **expires after 8 hours**; `ant` refreshes it on the next call.
- Scopes: `user:developer user:inference user:profile` (no admin scope).
- Files: `~/.config/anthropic/configs/maxcredits.json` and `~/.config/anthropic/credentials/maxcredits.json` (0600).

### Why the active profile was turned off

`ant auth login` made `maxcredits` the **active profile** (`~/.config/anthropic/active_config`). If Claude Code's own
`/login` lapses, Claude Code can fall back to the active `ant` profile without asking, and our interactive sessions would
then be sent to, and billed to, the credits org (interactive Claude Code isn't covered by the credits). So:

```sh
mv ~/.config/anthropic/active_config ~/.config/anthropic/active_config.disabled-by-claude
```

Now plain `ant auth status` shows nobody signed in, and only `--profile maxcredits` (or `ANTHROPIC_PROFILE=maxcredits`
for one command) reaches the org. To undo: `ant profile activate maxcredits`.

## The calls

```sh
ant --profile maxcredits messages create --model claude-haiku-5-5 --max-tokens 1024 \
  --message '{"role":"user","content":"In one sentence: what is the Batch API good for?"}'
```

Raw responses: [`raw-5.6/`](raw-5.6/) (2026-12-29) and [`raw/`](raw/) (2026-12-05).

| Model      | Wall time | Input | Output (of which thinking) | Cost at list price |
| ---------- | --------- | ----- | -------------------------- | ------------------ |
| Haiku 5.5  | 1.6 s     | 24    | 61 (0)                     | $0.00003           |
| Opus 5.6   | 3.5 s     | 24    | 75 (0)                     | $0.0016            |
| Opus 5.5 (2026-12-05) | 2.3 s | 24 | 170 (90)                 | $0.0035            |

Notes:

- Thinking can't be turned off on Opus 5.5 or 5.6, and its tokens are **billed as output** even though the text of the
  thinking block is empty by default (`display: "omitted"`). The model decides how much: on this question Opus 5.6 spent
  none, while over half of the Opus 5.5 answer's cost was thinking. One call each, so don't read a trend into it.
- Both responses report `service_tier: standard`, `inference_geo: global`, `speed: standard`.

## What the Console shows

![Billing after the calls](screenshots/01-billing-after-calls.png)

| Page | Update delay |
| ---- | ------------ |
| Billing → promotional credit | **Within minutes** ($99.99 of $100.00; shown rounded to the cent) |
| Cost | Not yet: "Data as of 12:58 UTC… recent usage can take a few hours to appear" |

So: watch **Billing** for the live balance, and **Cost** (or the response's `usage`) for detail later.

## Findings

1. The `ant` sign-in is a working, keyless way to spend the credits from this machine.
2. The credit moves in near real time; the Cost breakdown lags by hours.
3. For cost tracking per job, log `usage` from every response ourselves rather than wait for the Console.
4. Thinking tokens are a hidden cost on Opus; for simple jobs, Haiku 5.5 is ~50× cheaper here even when Opus doesn't
   think.

## Next

- Trial 02: an API key with a short expiry, and `claude -p` on a small task. Also test whether `claude -p` accepts the
  `ant` profile (`ANTHROPIC_PROFILE=maxcredits claude -p …`) and whether that is billed to the credit.
