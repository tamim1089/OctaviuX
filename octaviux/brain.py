"""A small language model, for orders that no rule covers, for writing code and text, and for talking.

It runs on this laptop, or on a rented graphics card when host/host.sh is on. Then the words of such an order go
to that machine, with the kind of window that is in front ("web page"). Sound, pictures and what is on the screen never do.

It never acts by itself. It rewrites an order into short commands that he already knows, and each one
goes through the same parser and the same safety questions as your own words (compare SayCan, Ahn et
al., CoRL 2022: the model proposes, a fixed list of skills decides what can run)."""
import json
import os
import re
import shutil
import subprocess
import threading
import time
import urllib.request
from pathlib import Path

HOST = "127.0.0.1:11539"
MODEL = "qwen2.5-coder:1.5b"
DECIDE = """You are Octavius, on an Ubuntu laptop. Decide fast.
To act, write only commands, one per line, each after ">". To talk, write one or two plain sentences.
> open APP
> open SITE on BROWSER
> close NAME
> maximize, minimize, left half, right half, show desktop, new tab, scroll down, volume up, volume down, mute, play, screenshot, save, copy, paste, select all
> search youtube for WORDS
> search google for WORDS on BROWSER
> press NAME / NAME / NAME (three likely names of the one button, link or menu in the window in front that does it)
> type WORDS
> compose WHAT (an email or other text)
> code WHAT
> bash COMMAND (files, folders, disk, memory, processes, system settings)
The window in front is given in brackets. On a web page, "my", "me" and "this" are about that website, so press.
Do only what was asked and nothing more. A remark is not an order, so talk. Answer questions about the world yourself."""
CASES = [("put the calculator on the right and firefox on the left", "> open calculator\n> right half\n> open firefox\n> left half"),
         ("[web page] i want to leave my account", "> press sign out / log out / account"), ("[web page] what did they send me", "> press messages / inbox / chat"), ("he told me about the game", "Nice. Which game was it?"),
         ("[web page] make a folder called trips on my desktop", "> bash mkdir -p ~/Desktop/trips"), ("is my memory full", "> bash free -h"), ("what is slowing this laptop down", "> bash ps -eo comm,%cpu,%mem --sort=-%cpu | head -6"),
         ("get everything out of the way", "> show desktop"), ("write down that the bank opens at nine", "> open text editor\n> type the bank opens at nine"),
         ("why is the sky blue", "Air scatters blue light more than red light, so blue reaches you from every side."),
         ("start a document with a poem about the sea", "> open text editor\n> compose a poem about the sea"), ("find a cheap laptop in brave", "> search google for cheap laptop on brave")]

WORLD = re.compile(r"(?:who|what|why|when|how)\b(?!.*\b(?:my|me|i|this|here)\b)", re.I)


class Brain:
    def __init__(self, folder, threads=4):
        self.threads, self.folder, self.p, self.hot = threads, folder, None, -9e9
        self.local = bool(shutil.which("ollama")) and (Path(folder) / "manifests").is_dir()
        self.busy, self.down = threading.Lock(), -9e9

    @property
    def host(self):
        """The rented machine: {"url", "key"} written by host/host.sh, or None. After a failure it is left alone for 30 s."""
        try:
            return json.loads((Path(self.folder) / "host.json").read_text()) if time.monotonic() - self.down > 30 else None
        except (OSError, ValueError):
            return None

    @property
    def on(self):
        return bool(self.local or self.host)

    def _start(self):
        """Its own small server, started on the first need and again if it is gone. After 10 quiet minutes it frees the memory."""
        if self._up():
            return
        if self.p is None or self.p.poll() is not None:
            env = dict(os.environ, OLLAMA_HOST=HOST, OLLAMA_MODELS=str(self.folder), OLLAMA_KEEP_ALIVE="10m", OLLAMA_NUM_PARALLEL="1")
            self.p = subprocess.Popen(["ollama", "serve"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        end = time.monotonic() + 5
        while not self._up() and time.monotonic() < end:
            time.sleep(0.1)

    @staticmethod
    def _up():
        try:
            return urllib.request.urlopen(f"http://{HOST}/api/version", timeout=0.3).status == 200
        except OSError:
            return False

    def _ask(self, messages, limit, form=None):
        body = {"model": MODEL, "messages": messages, "stream": False,
                "options": {"temperature": 0, "num_predict": limit, "num_thread": self.threads, "num_ctx": 2048}}
        if form:
            body["format"] = form
        h = self.host
        if h:
            try:
                q = urllib.request.Request(h["url"] + "/api/chat", json.dumps(body).encode(),
                                           {"Authorization": "Bearer " + h["key"], "Content-Type": "application/json", "User-Agent": "octaviux"})
                return json.load(urllib.request.urlopen(q, timeout=6 if limit < 200 else 40))["message"]["content"]
            except (OSError, ValueError, KeyError):
                self.down = time.monotonic()
        if not self.local:
            raise OSError("no model")
        with self.busy:
            self._start()
            r = urllib.request.urlopen(urllib.request.Request(f"http://{HOST}/api/chat", json.dumps(body).encode()), timeout=60)
            self.hot = time.monotonic()
            return json.load(r)["message"]["content"]

    def warm(self):
        """Load it when your name for him is heard, so it is ready when the order ends."""
        if self.local and not self.host and time.monotonic() - self.hot > 500 and not self.busy.locked():
            self.hot = time.monotonic()
            threading.Thread(target=self._quiet, args=(self._ask, self._shown(DECIDE, CASES, [], "hello"), 1), daemon=True).start()

    @staticmethod
    def _quiet(f, *a):
        try:
            f(*a)
        except (OSError, ValueError, KeyError):
            pass

    @staticmethod
    def _shown(rules, pairs, past, text):
        return ([{"role": "system", "content": rules}] + [{"role": r, "content": c} for q, a in pairs for r, c in (("user", q), ("assistant", a))]
                + past + [{"role": "user", "content": text}])

    def decide(self, text, past=(), place=""):
        """An order or a remark -> ([commands], what he says back). One of the two is empty."""
        if WORLD.match(text):
            place = ""                                       # with a web page named, a small model looks for a button in place of answering
        try:
            out = self._ask(self._shown(DECIDE, CASES, list(past), f"[{place}] {text}" if place else text), 150).strip()
        except (OSError, ValueError, KeyError):
            return [], ""
        steps = [ln.lstrip("> ").strip().removesuffix(" on BROWSER") for ln in out.splitlines() if ln.startswith(">")]
        steps = [s if s.startswith("bash ") else s.replace('"', "") for s in steps]
        return steps[:6], "" if steps else out

    def write(self, what, code):
        """The code or text itself, with nothing around it."""
        how = ("You write code. Answer with one complete code block and nothing else." if code else
               "You write short, plain texts for the user, in the user's voice. Answer with the text only. No notes and no placeholders in brackets.")
        out = self._ask([{"role": "system", "content": how}, {"role": "user", "content": what}], 600)
        m = re.search(r"```(\w*)\n(.*?)(?:```|$)", out, re.S)
        return (m[2].rstrip() + "\n", m[1]) if m else (out.strip() + "\n", "")

    def close(self):
        if self.p:
            self.p.terminate()
