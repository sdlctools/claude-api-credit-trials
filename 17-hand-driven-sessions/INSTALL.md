# Installing the chat

A terminal chat with Claude that edits files and runs commands in one folder, paid from the monthly **API credit** of a Claude Max,
Ultra or Team plan (or from any Claude Console organization with credit). What it costs and why: [README.md](README.md).

These steps are written so that an agent can follow them too. **Two steps need a person:** claiming the credit and signing in. An
agent asks the person to do them, and never asks for a key, a code or a token.

Tested on Linux. It should work on macOS 12.3 or later; on Windows use WSL.

## 1. Get it

```bash
git clone --depth 1 https://github.com/sdlctools/claude-api-credit-trials.git
cd claude-api-credit-trials/17-hand-driven-sessions
```

The chat is four files: `run.sh`, `common.py`, `sdk_chat.py` and `cli_chat.py`. Keep them together.

## 2. Install what it needs

| Needs | Check | Install |
| ----- | ----- | ------- |
| `uv`, which fetches Python and the Agent SDK by itself | `uv --version` | [docs.astral.sh/uv](https://docs.astral.sh/uv/getting-started/installation/) |
| `ant`, Anthropic's command line, for the sign-in | `ant --version` | `curl -fsSL https://platform.claude.com/install/ant.sh \| sh`, or `brew install anthropics/tap/ant` |
| Claude Code, only for the `cli` version | `claude --version` | [code.claude.com/docs](https://code.claude.com/docs) |

An agent asks before it installs anything.

## 3. Sign in (a person does this)

1. **Claim the credit**, if that hasn't been done: claude.ai → Settings → Billing → API credits
   ([Anthropic's article](https://support.claude.com/en/articles/17154008-monthly-api-credits-for-max-ultra-and-team-plans)).
2. **Sign in** in your own terminal. A browser opens; choose the organization that holds the credit:

   ```bash
   ant auth login --profile maxcredits
   ```

3. **Turn off the "active" profile** this sets. Otherwise your normal Claude Code can switch to it without asking when its own login
   runs out, and interactive Claude Code isn't covered by the credit:

   ```bash
   mv ~/.config/anthropic/active_config ~/.config/anthropic/active_config.disabled
   ```

   If you use `ant` for other work and want an active profile, choose that one instead: `ant profile activate <name>`.

Another profile name works too: set `CREDIT_PROFILE=<name>` when you start the chat. **Don't export `ANTHROPIC_PROFILE` or
`ANTHROPIC_API_KEY`** in your shell: everything started from it would then bill that organization. The chat sets the profile for
itself alone.

## 4. Check

```bash
./run.sh check
```

It looks for each part, sends one tiny request (about $0.001) and ends with `READY`, exit code 0. Otherwise it names what is
missing.

| It says | Do this |
| ------- | ------- |
| `MISSING uv` | Step 2 |
| `MISSING ant profile` | Step 3 |
| `WARNING: an ant profile is active` | Step 3, part 3. The chat works anyway |
| `Not logged in`, or `invalid_grant` | The sign-in has run out: the person repeats step 3 |
| `credit balance is too low` | The month's credit is used up, or the sign-in went to another organization |

## 5. Use it

```bash
./run.sh sdk <name> --cwd <folder>
```

Or link it once and use it in the folder you are in:

```bash
mkdir -p ~/.local/bin && ln -s "$PWD/run.sh" ~/.local/bin/credit-chat
cd ~/some/project && credit-chat <name>
```

- **Enter** sends, **Alt+Enter** starts a new line, **Ctrl-C** stops the running turn, `/cost` shows the total, `q` leaves.
- Before an edit or a command it asks: `y` once, `a` always, anything else is a no with your reason.
- The same name goes on with the same session.
- `--session-cap 6` raises the $3 limit of a session, `--model claude-sonnet-5-6` changes the model.

## For an agent that uses the chat

An agent can't answer the prompts, so it sends one message per command. The session goes on under the same name:

```bash
./run.sh sdk job1 --cwd /path/to/project --say "Look at the project and propose a plan. Don't change anything."
./run.sh sdk job1 --say "Do step 1." --allow Edit --allow Write --allow "Bash:python3 -m unittest"
```

- **Without a terminal nobody can approve, so everything that would be asked is refused**, shown as `refused, nobody to ask`.
  Allow what the job needs with `--allow`: `Edit`, `Write`, or `Bash:` and the exact command. It stays allowed in that session.
- The exit code is 0 when the turn succeeded. Each turn ends with a line that gives its cost and the session's total.
- `--script turns.json` sends many messages and **approves every edit and command**. Use it only in a folder you can throw away.
- Every message spends the person's credit. Agree on the job and on a `--session-cap` first.
- What a session said, did and cost is in `~/.local/state/credit-chat/sdk-<name>/log.jsonl`.

## Removing it

Delete the link, the cloned folder and `~/.local/state/credit-chat`. That last folder holds your conversations in plain text. To sign
out: `ant auth logout --profile maxcredits`.
