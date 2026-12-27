"""A small language model on this laptop, for orders that no rule covers and for writing code and text.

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
RULES = """Rewrite one spoken request as short commands for a Linux desktop, one step each, in order. Allowed commands:
open NAME, close NAME, new tab, close tab, new window, maximize, minimize, left half, right half, full screen, next workspace, show desktop, scroll down, zoom in, volume up, volume down, mute, play, screenshot, copy, paste, select all, save, press KEYS, click NAME, type WORDS, search WORDS, search youtube for WORDS, search wikipedia for WORDS, code WHAT, compose WHAT.
Use as few steps as possible. If it is not a request for the computer, give no steps."""
SHOW = [("i want to hear some relaxing piano", ["search youtube for relaxing piano"]),
        ("put the calculator on the right and firefox on the left", ["open calculator", "right half", "open firefox", "left half"]),
        ("start a new document and write a poem about the sea", ["open text editor", "compose a poem about the sea"]),
        ("grab everything on this page and put it in the text editor", ["select all", "copy", "open text editor", "paste"]),
        ("what time is it in tokyo", ["search time in tokyo"]),
        ("he said the meeting was moved to monday", []),
        ("write down a note that says call the bank and keep it", ["open text editor", "type call the bank", "save"]),
        ("send my boss a message that i am sick", ["compose a message to my boss that i am sick"]),
        ("open vs code and make me a python program that sorts numbers", ["open visual studio code", "code a python program that sorts numbers"])]
STEPS = {"type": "object", "properties": {"steps": {"type": "array", "items": {"type": "string"}, "maxItems": 6}}, "required": ["steps"]}


class Brain:
    def __init__(self, folder, threads=4):
        self.threads, self.folder, self.p, self.hot = threads, folder, None, -9e9
        self.on = bool(shutil.which("ollama")) and (Path(folder) / "manifests").is_dir()
        self.busy = threading.Lock()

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
        with self.busy:
            self._start()
            r = urllib.request.urlopen(urllib.request.Request(f"http://{HOST}/api/chat", json.dumps(body).encode()), timeout=60)
            self.hot = time.monotonic()
            return json.load(r)["message"]["content"]

    def _plan_messages(self, text):
        out = [{"role": "system", "content": RULES}]
        for q, a in SHOW:
            out += [{"role": "user", "content": q}, {"role": "assistant", "content": json.dumps({"steps": a})}]
        return out + [{"role": "user", "content": text}]

    def warm(self):
        """Load it when your name for him is heard, so it is ready when the order ends."""
        if self.on and time.monotonic() - self.hot > 500 and not self.busy.locked():
            self.hot = time.monotonic()
            threading.Thread(target=self._quiet, args=(self._ask, self._plan_messages("hello"), 1), daemon=True).start()

    @staticmethod
    def _quiet(f, *a):
        try:
            f(*a)
        except (OSError, ValueError, KeyError):
            pass

    def plan(self, text):
        """An order in your own words -> [short commands]. Empty when it is not an order."""
        try:
            return [str(s) for s in json.loads(self._ask(self._plan_messages(text), 110, STEPS))["steps"]]
        except (OSError, ValueError, KeyError):
            return []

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
