<!-- date: 2026-12-29 -->
# Trial 17: a hand-driven session on the credit

**Question.** The credit doesn't pay for interactive Claude Code. Can you still work with it the same way, typing one message
at a time and deciding as you go? Two tools are covered: `claude -p --resume`, one headless run per message, and a small chat
on the Agent SDK. What does such a session cost, and what does a break in the middle do to it?

**Short answer.** Yes, both work and both are paid from the credit. An eight-message coding session on Opus 5.6 cost **about
$0.70** either way, and Billing confirmed it. All three sessions built a working command that passed 9 of 9 checks.

- **Resuming costs nothing extra.** Every message is a new `claude -p` process, yet 94–99% of its first request came from the
  cache, the same as in the chat that stays open.
- **A break is what costs.** After six minutes away, a two-line question cost **$0.14**, because the 5-minute cache had expired
  and the whole conversation was written again. With the 1-hour cache it cost **$0.012**.
- **For a person, use the 1-hour cache.** Its writes cost more ($8 per million tokens instead of $5), and at this size one break
  pays that back. People take breaks; the default on the API is 5 minutes.
- **Used by hand for a real job, it held up:** a working terminal app for Docker, 789 lines, in six messages for **$0.72**. The person
  who tried it kept it, for multi-step work on the credit.
- **The Agent SDK chat is the better one to work in.** It asks before it edits or runs a command, takes your reason when you
  say no, and starts answering 1–4 seconds sooner. `claude -p` can't ask: what isn't allowed is refused, and you allow it for
  the next message.

| Session, 8 messages, Opus 5.6 | Cost | The message after the break | Built tool |
| ----------------------------- | ---- | --------------------------- | ---------- |
| `claude -p --resume`, 5-minute cache | $0.721 | $0.137 | 9/9 |
| Agent SDK chat, 5-minute cache | $0.694 | $0.144 | 9/9 |
| `claude -p --resume`, **1-hour cache** | $0.685 | **$0.012** | 9/9 |

One session each, so the totals differ partly by chance: how much each wrote, and one command that hung (below).

## Use it yourself

The chat is in this trial's folder, under the MIT license. **[INSTALL.md](INSTALL.md) has the full steps**, written so that an agent can
follow them too. In short:

```bash
git clone --depth 1 https://github.com/sdlctools/claude-api-credit-trials.git
cd claude-api-credit-trials/17-hand-driven-sessions
ant auth login --profile maxcredits     # you, once, in your own terminal: the organization with the credit
./run.sh check                          # says what is missing, or READY
./run.sh sdk <name> --cwd <folder>
```

It needs [`uv`](https://docs.astral.sh/uv/) and Anthropic's `ant` command line. After the sign-in, turn off the active profile as INSTALL.md says, or
your normal Claude Code may end up billing that organization. An agent can use the chat with one message per command (`--say`); what
it hasn't been allowed is then refused.

## The two tools

```mermaid
flowchart LR
    Y[You type a message] --> A{which tool}
    A -->|run.sh cli| P[a new claude -p --resume<br/>for every message]
    A -->|run.sh sdk| O[one Claude Code child<br/>stays open]
    P --> C[(session folder<br/>transcript, id, log)]
    O --> C
    P --> M[Claude API<br/>the credit pays]
    O --> M
    O -->|edit or command| Q[asks you: y, a, or why not]
```

```bash
./run.sh sdk <name> --cwd <folder>      # the Agent SDK chat
./run.sh cli <name> --cwd <folder>      # claude -p --resume
```

To have the SDK chat at hand in any folder, link it once; it then works where you are:

```bash
ln -s "$PWD/run.sh" ~/.local/bin/credit-chat
cd ~/some/project && credit-chat <name>
```

The same name later goes on with the same session. After each message both print its cost, time, context size and how much came
from the cache. `/cost` shows the session's total and `/quit` leaves. Enter sends; Alt+Enter starts a new line, and a pasted text stays one message. Options: `--model`, `--ttl 5m|1h` (1 hour by default since
this trial), `--session-cap` ($3 by default).

| | [`cli_chat.py`](cli_chat.py) | [`sdk_chat.py`](sdk_chat.py) |
| --- | --- | --- |
| A command it may not run | Refused, then shown. `/allow Bash(python3:*)` allows it from the next message | Asks: `y` once, `a` always for this exact command, anything else is a no with your reason |
| Edits | Allowed inside the folder | Shows the change and asks |
| Stop a running turn | Ctrl-C ends the process | Ctrl-C interrupts, the session stays open |
| First output, 5-minute sessions (median) | 4.9 s | 2.7 s |
| Needs | `uv` and Claude Code | `uv` |

## Setup

- [`run.sh`](run.sh) starts either tool under `env -i` with `ANTHROPIC_PROFILE=maxcredits` on that one command
  (`CREDIT_PROFILE` names another profile).
- **Each session has its own config folder**, under `~/.local/state/credit-chat/`. It starts empty and lives as long as the session,
  because `--resume` needs the saved transcript. No claude.ai login is in it: without the profile Claude Code answers "Not logged
  in" (tested). It holds the conversation in plain text, so delete the folder when you no longer need it.
- Both tools get Read, Edit, Write and Bash, and no user settings, plugins or MCP servers. The SDK chat uses Claude Code's own
  system prompt, so the two behave alike.
- **The task** ([`turns.json`](turns.json)), the same eight messages in each session, sent by a script: look at the raw outputs of
  two trials; plan a small `spend.py` that adds up their cost; build it, tests first; add `--json`; **a six-minute break**, then
  "remind me what we decided"; a change of mind about an exit code; review your own code; write a README and commit.
- In the scripted runs every edit and command was approved, as no one was there to ask.
- [`check.py`](check.py) tests the result: the right total on 24 runs of another trial that the session never saw, both file
  formats, the exit codes, its own tests, the README and the commit.

## Commands

```bash
./workspace.sh /tmp/t17-cli                                   # a fresh git folder with the data
./run.sh cli m5m --cwd /tmp/t17-cli --ttl 5m --session-cap 2 --script turns.json --allow Bash
./run.sh sdk m5m --cwd /tmp/t17-sdk --ttl 5m --session-cap 2 --script turns.json
./run.sh cli m1h --cwd /tmp/t17-1h  --ttl 1h --session-cap 2 --script turns.json --allow Bash
python3 check.py /tmp/t17-cli
```

## Results

**Cost of each message:**

| Message | `--resume`, 5 min | SDK chat, 5 min | `--resume`, 1 hour |
| ------- | ----------------- | --------------- | ------------------ |
| 1. Look at the data | $0.096 | $0.120 | $0.149 |
| 2. Plan | $0.027 | $0.020 | $0.023 |
| 3. Build, tests first | $0.118 | $0.104 | $0.139 |
| 4. Add `--json` | $0.114 | $0.090 | $0.118 |
| **5. After a 6-minute break: "remind me"** | **$0.137** | **$0.144** | **$0.012** |
| 6. Change of mind | $0.070 | $0.049 | $0.066 |
| 7. Review your own code | $0.116 | $0.116 | $0.133 |
| 8. README and commit | $0.043 | $0.050 | $0.046 |
| **Total** | **$0.721** | **$0.694** | **$0.685** |
| Written to the cache | 63.7K tokens, 26K of them again after the break | 65.2K, 28K again | 33.4K |
| Context at the end | 41K | 37K | 37K |

```mermaid
xychart-beta
    title "Cost of each message, 5-minute cache against 1-hour cache (cents, claude -p --resume)"
    x-axis ["1", "2", "3", "4", "5: after a break", "6", "7", "8"]
    y-axis "cents" 0 --> 16
    line [9.6, 2.7, 11.8, 11.4, 13.7, 7.0, 11.6, 4.3]
    line [14.9, 2.3, 13.9, 11.8, 1.2, 6.6, 13.3, 4.6]
```

- **All three remembered the decisions after the break** and answered the question right.
- **All three reviews found real problems in their own code**, such as a folder that was skipped without a word, and fixed them with
  a failing test first.
- **One command hung.** In the 1-hour session the model ran `cat > /dev/null` by itself, which waits for input. Nobody was there to
  stop it, and the turn took two minutes longer until the shell tool gave up. By hand, Ctrl-C ends it.

**What the 1-hour cache costs and saves here.** The session wrote 33K tokens, which at 1-hour prices is $0.10 more than at 5-minute
prices. The break would have cost about $0.13 to rewrite. So one break already pays, and a longer conversation makes each break
dearer.

## Findings

1. **You can work by hand on the credit, for cents a message.** Most messages cost 2–15 cents on Opus 5.6. What a message costs
   depends on what it makes the model write and read, not on how you send it.
2. **Set the 1-hour cache for anything a person drives:** `ENABLE_PROMPT_CACHING_1H=1` in the child's environment. On an API
   credential Claude Code uses 5 minutes unless you ask.
3. **`total_cost_usd` is the session's running total on a resumed run**, not the message's cost. Adding up the results of a resumed
   session counts early messages many times. Our tools price each message from its `usage`.
4. **`--max-budget-usd` counts only the current run.** A session that had spent $0.0013 went on under a $0.0010 cap. A cap for the
   whole session has to be kept by the wrapper.
5. **Pass the tool flags again on every resume.** `--tools` and `--allowedTools` aren't remembered with the session.
6. **This doesn't replace the real Claude Code.** There is no plan mode, no diff view beyond a plain one, no slash commands. It fits a
   focused job on one folder.

**Limits.** One session per arm, one task, and scripted messages. The time to the first output is to the first finished block, not
the first word.

## Trying it by hand

A person then used the Agent SDK chat for a real job of their own, not our script: *a wrapper for the Docker command line that looks
like Midnight Commander*, from a folder with no code in it, on Opus 5.6 with the 1-hour cache. The messages below are lightly edited.

| Message | Cost | Time, waiting for approvals included | Questions asked |
| ------- | ---- | ---- | --------------- |
| 1. "I want to write a wrapper for the Docker CLI…" | $0.042 | 19 s | 1 |
| 2. "Running containers, images" → **the first version, working** | **$0.587** | 7 min 48 s | 3 |
| 3. "I like it. Commit the changes." | $0.034 | 8 s | 1 |
| 4. "Run it." → it was about to start the app, not the merge; refused | $0.026 | 9 s | 1 |
| 5. "I meant: run the merge into main." | $0.024 | 5 s | 1 |
| 6. "q", meant to leave the chat | $0.010 | 2 s | – |
| **Six messages, 14 minutes** | **$0.72** | | **7** |

**The result: a working two-panel terminal app in Go, 789 lines with its tests, committed.** Four fifths of the cost was the one message
that built it, and most of that was the code itself (17.8K output tokens). Small follow-ups cost 1–3 cents, because 98–99% of their
first request came from the cache.

**What the tool got wrong.** It asked before acting, as meant, and refusing a command worked. But it showed colour codes as text, cut the
commands it listed, sent a message at the first Enter, stayed silent for a minute while code was written, and mixed what was typed
next into its output. That last one was more than looks: a letter typed ahead could have answered the next approval question. And `q`
went to the model as a message. The scripted sessions had shown none of this. All of it is fixed and tested in a terminal
emulation: the chat now counts the seconds while it works. **A chat of your own is a small terminal program, and that part took more care than the API did.**

**The verdict:** the person liked it, kept it, and finds it useful for multi-step sessions on the credit. `claude -p --resume`
wasn't tried by hand.

## Spend

| | |
| --- | --- |
| Three measured sessions, Opus 5.6 | $2.100 |
| Pilots and trying the prompts, Haiku 5.5 | $0.01 |
| **Billing:** $62.86 → $60.75 | **$2.11** |
| The session by hand, Opus 5.6 (**Billing:** $60.75 → $60.03) | $0.72 |

The estimate was $1–2; the third session put it slightly over.

## Next

- Still open: what happens when the credit reaches $0.
