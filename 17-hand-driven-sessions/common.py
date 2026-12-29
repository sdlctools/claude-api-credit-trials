"""Shared by cli_chat.py and sdk_chat.py: where a session lives, what a turn cost, the log, the scripted turns."""
import asyncio, atexit, json, os, pathlib, sys, time

try:
    import termios
except ImportError:
    termios = None

from prompt_toolkit import PromptSession
from prompt_toolkit.key_binding import KeyBindings

STATE = pathlib.Path.home() / ".local/state/credit-chat"
# $ per 1M tokens: input, output, cache write 5 min, cache write 1 h, cache read
PRICES = {"claude-opus-5-6": (4, 20, 5, 8, 0.20), "claude-sonnet-5-6": (2, 10, 2.5, 4, 0.10),
          "claude-haiku-5-5": (0.10, 0.50, 0.125, 0.20, 0.01)}
TOOLS = ["Read", "Edit", "Write", "Bash"]


class Keyboard:
    """While a turn runs, typing isn't shown and is thrown away: it must not mix with the output, nor answer an
    approval question that hasn't been asked yet."""

    def __init__(self):
        self.saved = termios.tcgetattr(0) if termios and sys.stdin.isatty() else None
        if self.saved:
            atexit.register(self.on)

    def off(self):
        if self.saved:
            quiet = [*self.saved]
            quiet[3] &= ~termios.ECHO
            termios.tcsetattr(0, termios.TCSADRAIN, quiet)

    def on(self):
        if self.saved:
            termios.tcflush(0, termios.TCIFLUSH)
            termios.tcsetattr(0, termios.TCSADRAIN, self.saved)


def prompt_session():
    """The input line: a multi-line paste stays one message, Alt+Enter starts a new line, Enter sends."""
    keys = KeyBindings()

    @keys.add("escape", "enter")
    def _(event):
        event.current_buffer.insert_text("\n")

    return PromptSession(key_bindings=keys, prompt_continuation=". ", enable_suspend=True)


class Working:
    """A line that counts the seconds while nothing else is printed. Only on a terminal; any output clears it first."""

    def __init__(self):
        self.on, self.since, self.shown = sys.stdout.isatty(), None, False

    def start(self):
        self.since = time.time()

    def stop(self):
        self.since = None
        self.clear()

    def clear(self):
        if self.shown:
            print("\r\033[K", end="", flush=True)
            self.shown = False

    def say(self, text):
        self.clear()
        print(text, flush=True)
        if self.since:
            self.since = time.time()

    async def run(self):
        while True:
            await asyncio.sleep(1)
            if self.on and self.since and time.time() - self.since >= 2:
                print(f"\r\033[K\033[2m  working… {time.time() - self.since:.0f} s\033[0m", end="", flush=True)
                self.shown = True


def one_line(command, width=100):
    """A command that just runs, on one line; what is left out is marked."""
    first = " ".join(command.split())
    return first if len(first) <= width else first[:width] + " …"


def check_env():
    """Refuse to start where another login could pay: only run.sh sets this up."""
    if not os.environ.get("CREDIT_CHAT") or not os.environ.get("ANTHROPIC_PROFILE") or os.environ.get("ANTHROPIC_API_KEY"):
        sys.exit("Start this through ./run.sh: it sets the credit's profile for this one command.")


class Session:
    """One conversation: its own config folder (starts empty, so no claude.ai login is reachable), its id, its log."""

    def __init__(self, name, tool, cwd, model):
        self.dir = STATE / f"{tool}-{name}"
        self.meta_file, self.log_file = self.dir / "meta.json", self.dir / "log.jsonl"
        if self.meta_file.exists():
            self.meta = json.loads(self.meta_file.read_text())
        else:
            self.meta = {"id": None, "cwd": str(pathlib.Path(cwd).resolve()), "model": model, "turns": 0, "spent": 0.0,
                         "allow": []}
        if not pathlib.Path(self.meta["cwd"]).is_dir():
            sys.exit(f"The folder of session '{name}' is gone: {self.meta['cwd']}\nStart a new name, or delete {self.dir}.")
        self.config = self.dir / "config"
        self.config.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.save()

    def save(self):
        self.meta_file.write_text(json.dumps(self.meta, indent=1))

    def log(self, rec):
        self.meta["turns"] += 1
        self.meta["spent"] = round(self.meta["spent"] + rec["cost"], 6)
        self.save()
        rec = {"turn": self.meta["turns"], **rec, "session_spent": self.meta["spent"]}
        with self.log_file.open("a") as f:
            f.write(json.dumps(rec) + "\n")
        return rec


def cost_of(model, u):
    i, o, w5, w1, r = PRICES[model]
    c = u.get("cache_creation") or {}
    w1h = c.get("ephemeral_1h_input_tokens") or 0
    w5m = (u.get("cache_creation_input_tokens") or 0) - w1h
    return (u["input_tokens"] * i + u["output_tokens"] * o + w5m * w5 + w1h * w1
            + (u.get("cache_read_input_tokens") or 0) * r) / 1e6


def turn_record(text, model, requests, reported, t0, first, answer, denials, extra):
    """`requests`: the usage of every API request of the turn. `reported`: the tool's own total_cost_usd."""
    keys = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")
    tot = {k: sum(u.get(k) or 0 for u in requests) for k in keys}
    first_u = {k: (requests[0].get(k) or 0) for k in keys} if requests else {}
    return {"at": time.strftime("%H:%M:%S"), "prompt": text, "secs": round(time.time() - t0, 1),
            "first_output_s": round(first - t0, 1) if first else None, "requests": len(requests),
            "first_request": first_u, "context_end": sum((requests[-1].get(k) or 0) for k in keys) if requests else 0,
            **tot, "reported": reported, "answer": answer, "denials": denials, **extra}


def footer(rec):
    f = rec["first_request"]
    hit = f.get("cache_read_input_tokens", 0) / max(1, sum(f.values()))
    print(f"\033[2m[turn {rec['turn']}: ${rec['cost']:.3f}, {rec['secs']:.0f} s, {rec['requests']} requests, context "
          f"{rec['context_end'] / 1000:.0f}K, {hit:.0%} of the first request from cache | session ${rec['session_spent']:.2f}]\033[0m\n",
          flush=True)


def script_turns(path):
    for t in json.loads(pathlib.Path(path).read_text()):
        if t.get("pause"):
            print(f"(pause {t['pause']} s)", flush=True)
            time.sleep(t["pause"])
        print(f"> {t['say']}", flush=True)
        yield t["say"]
