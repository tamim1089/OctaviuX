"""Talk to the desktop. Listens, decides (act, ask or ignore), and runs actions in order.

Act when the match is clear, ask when it is close or could lose work, stay quiet otherwise
(Horvitz, Principles of Mixed-Initiative User Interfaces, CHI 1999). All on this computer.
"""
import json
import os
import queue
import random
import subprocess
import textwrap
import threading
import time
from collections import deque
from pathlib import Path
from urllib.parse import quote

import numpy as np
import sherpa_onnx

from . import shell
from .apps import family
from .brain import Brain
from .commands import ANSWERS, LOSES, NAMES, REVERSE, Action, Commands, after_name, clean, squash
from .desk import Desk, front, look
from .device import LEFT
from .hear import Net, Phrases, greedy
from .meaning import Meaning
from .mic import BLOCK, RATE, Mic

LEARNED = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")) / "octaviux/learned.json"
LEAD = ("hello", "hi", "i want you to", "i want to", "would you", "will you", "and", "then", "and then", "please", "can you", "could you", "okay", "now", "hey", "um", "uh", "so", *NAMES)
OPEN_ENDED = ("open", "launch", "start", "go to", "show me", "switch to", "and", "then", "for", "the", "to", "search",
              "type", "write", "google", "my", "click", "press", "find", "a", "with", "that", " in", " on", " using")
HELP = ["open files, open youtube", "next workspace, show desktop", "scroll down, keep scrolling", "click, right click, hold, drop",
        "volume up three times", "search youtube for ...", "type ...", "again, wrong, stop", "show grid, stop listening"]


FREE = ("type ", "write ", "dictate ", "search ", "google ", "look up ", "press ", "click ", "tap ", "find ", "code ", "compose ", "draft ",
        "create ", "make me ", "build ", "put ", "maximize ", "minimize ")
SILENCE = {"done": 60, "call": 20}                          # s, he does not say these more often than this


class Reply:
    """His voice. The lines are recorded files, so he answers at once and costs no CPU."""
    def __init__(self, folder, on):
        self.files, self.p, self.last, self.at = {}, None, None, {}
        for f in sorted(folder.glob("*.flac")) if on else []:
            self.files.setdefault(f.stem.rstrip("0123456789"), []).append(str(f))

    def __call__(self, kind):
        lines = [f for f in self.files.get(kind, []) if f != self.last] or self.files.get(kind)
        now = time.monotonic()
        if not lines or now - self.at.get(kind, -99) < SILENCE.get(kind, 0):
            return
        self.at[kind] = now
        self.hush()                                         # the newest answer wins
        self.last = random.choice(lines)
        try:
            self.p = subprocess.Popen(["paplay", self.last], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            self.files = {}

    def talking(self):
        return self.p is not None and self.p.poll() is None

    def hush(self):
        if self.p and self.p.poll() is None:
            self.p.terminate()


class Voice:
    def __init__(self, cfg, folder, dev, lock, grid=None, log=None, hand=None):
        """hand: the cursor's Output when a camera is used, so words and pointing can be matched in time."""
        self.hand, self.spoke = hand, 0.0
        self.hand_busy = lambda: False                      # True while the hand is clicking or dragging
        self.cfg, self.dev, self.lock, self.grid = cfg, dev, lock, grid
        self.log = log or (lambda *a: None)
        self.cmd = Commands()
        self.net = Net(folder / "fast", cfg["threads"])
        self.all = Phrases(self.cmd.phrases(), self.net.tokens, LEAD)
        self.short = Phrases(ANSWERS, self.net.tokens, LEAD)
        self.big, self.mean, self.folder = None, None, folder
        self.desk = Desk(dev, lock)
        self.desk.browsers, self.desk.default = self.cmd.browsers, self.cmd.browser
        self.brain = Brain(folder.parent / "llm", cfg["threads"])
        self.sure_of, self.usual, self.level_now = "", None, None                 # the phrase heard twice in a row, how loud you usually are in dB
        self.reply = Reply(folder.parent.parent / "voice", cfg["replies"])
        self.called = 0.0                                   # until when he is listening closely, after his name
        self.mic = Mic(folder / "silero_vad.onnx", cfg["echo_cancel"]) if cfg.get("mic", True) else None
        self.label, self.level = "Listening", 0.0
        self.card, self.options, self.until = [], [], 0.0    # the open question
        self.heard, self.said, self.after, self.over = "", "", 0.0, False
        self.room = deque([False] * 200, maxlen=200)        # was there speech, over the last 6.4 s
        self.awake, self.running = True, True
        self.quit = float("inf")                            # when to end the program, set by "terminate yourself"
        self.last, self.last_t, self.last_alt = None, 0.0, []
        self.held, self.roll = False, 0.0
        self.todo = queue.Queue(maxsize=8)
        self.other = {}                                      # button -> other names it may have
        self.answer, self.past = "", deque(maxlen=6)          # the full text of his last answer, and the last three turns of talk
        self.sound = queue.Queue(maxsize=200)
        try:
            self.learned = json.loads(LEARNED.read_text())
        except (OSError, ValueError):
            self.learned = {}

    def start(self):
        for f in (*((self._capture, self._listen) if self.mic else ()), self._work, self._roll, self._load_big):
            threading.Thread(target=f, daemon=True, name=f.__name__).start()

    def _load_big(self):
        """The larger model writes free text (dictation, searches) and gives a second opinion."""
        look()                                              # starts the helper early: a browser tells it which window is in front from then on
        if (self.folder.parent / "meaning/model.onnx").exists():
            self.mean = Meaning(self.folder.parent / "meaning", self.cmd)
        d = self.folder / "big"
        if not d.is_dir() or not self.cfg["second_opinion"]:
            return
        big = sherpa_onnx.OfflineRecognizer.from_transducer(
            encoder=str(d / "encoder.int8.onnx"), decoder=str(d / "decoder.int8.onnx"), joiner=str(d / "joiner.int8.onnx"),
            tokens=str(d / "tokens.txt"), model_type="nemo_transducer", num_threads=self.cfg["threads"])
        self.big = big
        self.text(np.zeros(RATE, np.float32))

    def text(self, x):
        if self.big is None:
            return ""
        s = self.big.create_stream()
        s.accept_waveform(RATE, x)
        self.big.decode_stream(s)
        return s.result.text

    # ---- listening -------------------------------------------------
    def _capture(self):
        """Only reads sound, so a slow moment elsewhere never loses a word."""
        while self.running:
            x = self.mic.read()
            if x is None:
                if not self.running:
                    return
                self.label = "Microphone lost, trying again"
                self.mic.close()
                time.sleep(1)
                try:
                    self.mic = Mic(self.folder / "silero_vad.onnx", self.cfg["echo_cancel"])
                    self.label = "Listening"
                except (RuntimeError, OSError):
                    pass
                continue
            try:
                self.sound.put_nowait(x)
            except queue.Full:
                pass

    @staticmethod
    def near(y):
        """Loudness of a block in dB with the low notes turned down. Voices through a wall or across the
        room have few high notes, so yours stands out more."""
        return 10 * float(np.log10((np.diff(y) ** 2).mean() + 1e-12))

    def far(self, loud):
        """Below this loudness it is the room and not you. The limit is low, so soft endings of words stay in.
        When something has talked for most of the last 6 s, that is the room, and the limit goes up."""
        return sorted(loud)[-3:][0] - (14 if sum(self.room) > 0.6 * len(self.room) else 22)

    def yours(self, clip, loud):
        """The last stretch of your speech, without the far-off talk before it."""
        far, start, run = self.far(loud), 0, 0
        for i, v in enumerate(loud):
            run = run + 1 if v < far else 0
            if run >= 19:                                   # 0.6 s of only the room
                start = i - 8                               # keep 0.3 s, the first sound of a word is weak
        return np.concatenate(clip[start:] if start < len(clip) - 9 else clip)

    def _listen(self):
        before, clip = deque(maxlen=12), []                 # 0.4 s kept from before the first word
        loud = deque(maxlen=12)
        quiet = spoke = 0
        tried = 0.0
        guess = None
        while self.running:
            x = self.sound.get()
            talking = self.mic.speaking(x)
            y = x[self.mic.live()].mean(0)                  # you sit in front, so your voice adds up here
            self.level = self.mic.level
            now = time.monotonic()
            loud.append(self.near(y))
            self.room.append(talking)
            if clip and talking and max(list(loud)[-4:]) < self.far(loud):
                talking = False                             # you stopped, only the room goes on
            if not clip:
                before.append(y)
                if talking:
                    clip, quiet, spoke, guess, tried = list(before), 0, 0, None, now
                    loud = deque(loud, maxlen=400)
                    self.sure_of = ""
                    self.over = self.reply.talking()        # this may be his own voice from the speakers
                    if self.options:
                        self.until = max(self.until, now + 3)      # you started answering, so wait
                continue
            clip.append(y)
            quiet = 0 if talking else quiet + 1
            spoke += talking
            ms = quiet * BLOCK / RATE * 1000
            late = self.sound.qsize() > 3                   # behind: catch up before thinking again
            if talking and now - tried > 0.16 and spoke > 8 and len(clip) < 110 and not late:
                tried = now
                guess = self.think(self.yours(clip, loud))
                if self.early(guess):                       # certain already: no need to wait for silence
                    self.decide(guess, self.yours(clip, loud), now)
                    self.after = now + 0.7                  # the end of the last word is still coming in
                    before.clear()
                    clip, loud = [], deque(maxlen=12)
                continue
            if quiet == 3:                                  # 0.1 s of silence: read the whole thing once
                guess = self.think(self.yours(clip, loud))
            if guess and ms >= self.wait(guess) or len(clip) > 375:
                if quiet > 3 and guess is None:
                    guess = self.think(self.yours(clip, loud))
                self.decide(guess or self.think(self.yours(clip, loud)), self.yours(clip, loud), now - ms / 1000)
                before.clear()
                clip, loud = [], deque(maxlen=12)

    def open_question(self):
        """True when short answers such as "no" or "two" make sense."""
        return bool(self.options or self.held or self.roll or not self.todo.empty() or (self.grid and self.grid.on)
                    or time.monotonic() - self.last_t < 6)

    def think(self, x):
        """(ranked [(phrase, action, gap)], text)"""
        p = self.net(x)
        rows = []
        for tree in (self.all, self.short) if self.open_question() else (self.all,):
            tree.reset()
            tree.feed(p)
            rows += tree.top(8)
        out, seen = [], set()
        for phrase, gap in sorted(rows, key=lambda r: -r[1]):
            a = self.cmd.exact(phrase)
            if a and (a.kind, a.name, a.times) not in seen:
                seen.add((a.kind, a.name, a.times))
                out.append((phrase, a, gap))
        return out, greedy(p, self.net.tokens)

    def enough(self, phrase):
        """Score needed to act. Short words match by accident more easily, so they need a closer match."""
        return max(self.cfg["act"], -2 - 1.2 * len(phrase))

    def early(self, g):
        top, text = g
        words = clean(text).split()
        while words and (words[0] in LEAD or squash(words[0])[:5] == "oktav"):
            words.pop(0)
        if not top or squash("".join(words)) != squash(top[0][0]):
            self.sure_of = ""
            return False                                    # part of a longer sentence: wait and see
        before, self.sure_of = self.sure_of, top[0][0]
        return bool(self.awake and before == top[0][0]      # heard the same twice, 0.16 s apart and top[0][2] > -4 and (len(top) < 2 or top[0][2] - top[1][2] > 6)
                    and self.cmd.finished(top[0][0]))

    def wait(self, g):
        """How much silence means you have finished, in ms. It depends on what you said so far."""
        top, text = g
        t = clean(text)
        if top and top[0][1].arg == "name":
            return 650                                      # his name alone: is a command coming?
        if t.endswith(OPEN_ENDED) and not (top and top[0][2] > -3):
            return 900
        if t.startswith(("type ", "write ", "search ", "google ", "code ", "compose ", "draft ", "create ", "make me ", "generate ")) or time.monotonic() < self.called:
            return 700
        return 320 if top and top[0][2] > self.enough(top[0][0]) else 650

    # ---- deciding --------------------------------------------------
    def decide(self, guess, x, ended):
        top, text = guess
        c = self.cfg
        level = self.level_now = 10 * np.log10(np.percentile((x[:len(x) // BLOCK * BLOCK].reshape(-1, BLOCK) ** 2).mean(1), 90) + 1e-12) if len(x) >= BLOCK else -99.0
        t = clean(text)
        first = top[0] if top else None
        gap = first[2] if first else -99.0
        if not self.awake:
            if first and first[1].arg in ("wake", "name", "quit") and gap > c["act"]:
                self.control("quit" if first[1].arg == "quit" else "wake")
            return
        known = self.learned.get(squash(t))
        if known and self.cmd.exact(known):
            return self.do(self.cmd.exact(known), text, ended)
        if t.startswith(FREE) and gap < -3:                 # these hold any words, so the larger model writes them down
            acts = self.cmd.every(self.text(x) or text)
            for p in acts:
                self.do(p, text, ended)
            if acts:
                return
        if t in ANSWERS and not self.open_question():
            return                                          # "yes" with nothing asked is not for us
        if first and not self.cmd.lost(t, first[0]) and gap > self.enough(first[0]) and (len(top) < 2 or gap - top[1][2] > c["margin"]):
            return self.do(first[1], text, ended, top[1:4])
        said = after_name(text)
        if said is not None:                                # his name is in it, so it is for him
            return self.addressed(said, top, x, text, ended)
        if ended < self.after:
            return                                          # the tail of what he just did
        parts = self.cmd.every(text)
        if not parts and (first and gap > c["ask"] * 1.6 and len(t.split()) < 7 or self.cmd.parse(text)):
            parts = self.cmd.every(self.text(x))            # nearly a command: the larger model listens again
        if parts and all(p.score >= 95 for p in parts):
            for p in parts:
                self.do(p, text, ended)
            return
        for r in top[:4]:                                   # both models point at the same action
            if r[2] > max(gap - 12, c["ask"]) and any((p.kind, p.name) == (r[1].kind, r[1].name) for p in parts):
                return self.do(r[1], text, ended, [q for q in top[:4] if q is not r])
        called = time.monotonic() < self.called               # after his name he tries harder
        if self.mean and len(t.split()) > 1 and (called or self.mean(t, True)):
            words = self.text(x) or text                    # said in your own words: the larger model writes it down
            for p in (acts := self.mean(words, called) or self.mean(t, called)):
                self.do(p, words, ended)
            if acts:
                return
        # He only asks when it was nearly a command, in your usual voice, and shares a word with what he heard.
        if first and (called or gap > c["ask"] * 0.6 and level > (self.usual or -99) - 10):
            rows = [r for r in top[:3] if r[2] > max(gap - 8, c["ask"]) and r[1].arg != "name" and self.alike(r[0], t)]
            if rows:
                return self.ask("Did you mean", rows, t)
            if called:
                return self.think_first(self.text(x) or text, ended)
        # Anything else is you talking to somebody. Show it only when it was nearly a command.
        if first and gap > c["ask"] * 1.6 and len(t.split()) < 5:
            self.label = "Did not catch that"
            self.log("ignored", text, f"{first[0]} {gap:.0f}")

    @staticmethod
    def alike(phrase, heard):
        """True when they share a real word. A close score alone is often just noise."""
        return bool({w for w in phrase.split() if len(w) > 3} & set(heard.split())) or squash(phrase) == squash(heard)

    def addressed(self, said, top, x, text, ended):
        """He was called by name. Do it, ask, or say it was not clear, but never stay silent."""
        if not said:
            return self.control("name")
        rows = []
        for words in (said, None):
            if words is None or words.startswith(FREE):
                words = after_name(self.text(x)) or clean(self.text(x)) or said      # the larger model's version
            order = self.cmd.order(words)
            parts = self.cmd.every(order)
            if parts and all(p.score >= 90 for p in parts):
                for p in parts:
                    self.do(p, text, ended)
                return
            acts = self.mean(order, True) if self.mean else []
            for p in acts:
                self.do(p, text, ended)
            if acts:
                return
            rows += [(words, p, 0) for p in self.cmd.parse(words)]
        if self.brain.on and len(words.split()) > 2:
            return self.think_first(words, ended)
        rows += [r for r in top if r[1].arg != "name" and r[2] > self.cfg["ask"] and self.alike(r[0], said)]
        one_each = {(r[1].kind, r[1].name): r for r in reversed(rows)}
        if one_each:
            return self.ask("Did you mean", list(one_each.values())[::-1][:3], said)
        self.label = "Say it once more"
        self.reply("again")
        self.log("did not understand", text)

    def think_first(self, words, ended):
        """The last and slowest route: the screen in front, then the language model."""
        if self.brain.on:
            self.reply("think")
        self.label = "Working it out"
        self.todo.put_nowait((Action("plan", "Plan", words), ended, []))

    def plan(self, a):
        """Runs only when every step is a command he knows. A step that can lose something asks, and it comes last."""
        item = self.desk.find(a.arg) if len(a.arg.split()) < 7 else None      # "go to pull requests" is right there in the window
        if item:
            return self.do(Action("press", "Click " + item[2], item[2], 95), a.arg, time.monotonic())
        steps, talk = self.brain.decide(a.arg, self.past, self.place()) if self.brain.on else ([], "")
        self.log("plan", a.arg, steps)
        if talk:
            self.past += [{"role": "user", "content": a.arg}, {"role": "assistant", "content": talk}]
            return self.show(talk)
        acts, self.other = [], {}
        for s in steps:
            if s.startswith("bash "):
                acts.append(self.command(s[5:].strip()))
                continue
            s, *more = s.split(" / ")                        # "press sign out / log out / account"
            acts += self.cmd.every(s) or [None]
            if more and acts[-1]:
                self.other[acts[-1].arg] = more
        if not acts or None in acts or any(p.kind == "control" for p in acts):
            self.label = "Say it once more"
            return self.reply("again")
        for p in acts:
            p.ask = p.ask or p.kind == "close" or p.name == "Enter"      # Enter can send a message or run a command
            self.do(p, a.arg, time.monotonic())
            if p.ask:
                break

    def place(self):
        w = front(look())
        return {"web": "web page", "code": "VS Code", "files": "Files", "terminal": "terminal"}.get(family(w["app"]) if w else "", "")

    def names(self, button):
        """Other names for a button that is not on the screen under this one. The model gets your words only, never the screen."""
        if button not in self.other:
            self.other = {button: [n for s in self.brain.decide(button, (), self.place())[0] if s.startswith("press ") for n in s[6:].split(" / ")]}
        return self.other[button]

    @staticmethod
    def command(cmd):
        return Action("bash", "Run " + cmd, cmd, 95, not shell.reads_only(cmd))

    def show(self, text, title=""):
        """An answer that is longer than the label: on a card for as long as it takes to read."""
        self.answer = text
        rows = [r for ln in text.splitlines() for r in textwrap.wrap(ln, 60) or [""]]
        self.label = title or rows[0]
        self.card, self.until = rows[:10], time.monotonic() + max(4, min(15, len(text) / 15))

    def ask(self, title, rows, said=""):
        if not rows:
            return
        self.said = said
        self.reply("ask")
        self.options = [r[1] for r in rows]
        self.phrases = [r[0] for r in rows]
        self.card = [title + "?"] + [f"{i + 1}   {a.name}" for i, a in enumerate(self.options)]
        self.until = time.monotonic() + self.cfg["ask_s"]
        self.label = "Say or show a number"
        self.log("ask", self.card)

    def _close(self, label):
        self.card, self.options, self.label = [], [], label

    def choose(self, n):
        """Answer the open question with 1, 2 or 3. Fingers call this too."""
        if not self.options:
            return False
        if n > len(self.options):
            return True                                     # a stray tap must not click behind the question
        a, phrase, said = self.options[n - 1], self.phrases[n - 1], self.said
        self._close("Listening")
        if said and squash(said) != squash(phrase):
            self.learned[squash(said)] = phrase             # next time this goes straight through
            self._save()
        self.do(a, said, time.monotonic(), sure=True)
        return True

    def _save(self):
        try:
            LEARNED.parent.mkdir(parents=True, exist_ok=True)
            tmp = LEARNED.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.learned, indent=1))
            tmp.replace(LEARNED)
        except OSError as x:
            self.log("could not save what I learned", x)

    def do(self, a, text, ended, others=(), sure=False):
        self.heard, self.spoke = text, ended
        if a.kind == "control":
            return self.control(a.arg)
        if a.ask and not sure:
            self.said, self.options, self.phrases = "", [a], [a.name]
            self.card = [*textwrap.wrap(f"{a.name}?", 60), "1   Yes", "Say no to cancel"]      # a command is shown whole
            self.until, self.label = time.monotonic() + self.cfg["ask_s"], "Say yes or no"
            self.reply("sure")
            return
        self._close(a.name + (f" in {a.on[1]}" if a.on else ""))
        if self.level_now is not None:                      # learn how loud you are, so far voices are not asked about
            self.usual = self.level_now if self.usual is None else 0.8 * self.usual + 0.2 * self.level_now
        try:
            self.todo.put_nowait((a, ended, list(others)))
            self.reply("done")
        except queue.Full:
            self.label = "Too many at once"

    def control(self, w):
        if self.over and (w in ("yes", "name") or w.isdigit()):
            return                                          # "Yes, master" must never confirm a shutdown
        if w == "name":
            self.called, self.label = time.monotonic() + 8, "Yes, master"
            self.brain.warm()
            self.reply("call")
        elif w == "yes":
            self.choose(1)
        elif w.isdigit():
            if self.grid and self.grid.on:
                spot = self.grid.pick(int(w))
                self.move(*spot)
            else:
                self.choose(int(w))
        elif w == "no" and self.options:
            self._close("Cancelled")
        elif w == "no" and self.last:
            self.undo()
        elif w == "cancel":
            self.stop()
            self.reply("stop")
        elif w == "again" and self.last:
            self.do(self.last, self.heard, time.monotonic(), sure=True)
        elif w in ("hold", "drop"):
            with self.lock:
                if w == "hold":
                    self.aim(self.spoke)
                self.dev.button(LEFT, w == "hold")
            self.held = w == "hold"
            self.label = "Holding, say drop" if self.held else "Dropped"
        elif w.startswith("roll"):
            self.roll, self.label = (-500.0 if w == "roll down" else 500.0), "Scrolling, say stop"
        elif w in ("faster", "slower") and self.roll:
            self.roll *= 1.6 if w == "faster" else 0.6
        elif w == "grid" and self.grid:
            self.move(*self.grid.show())
            self.label = "Say a number, then click"
        elif w == "quit":
            self.stop()                                     # nothing may stay held or keep scrolling while he says goodbye
            self._close("Goodbye")
            self.reply("quit")
            self.quit = time.monotonic() + 1.8              # time to finish the sentence
        elif w in ("sleep", "wake"):
            self.awake = w == "wake"
            self.reply(w)
            self._close("Listening" if self.awake else "Asleep, say wake up")
        elif w == "started":
            rows = self.desk.rows()[:8]
            self.card, self.until, self.options, self.phrases = ["I started"] + rows if rows else ["I started nothing yet"], time.monotonic() + 10, [None], [""]
        elif w == "help":
            self.card, self.until, self.options, self.phrases = ["You can say"] + HELP, time.monotonic() + 12, [None], [""]

    def aim(self, t):
        """Put the cursor where the hand pointed at time t. By the time a word is understood the hand
        has often moved on (Bolt, "Put-that-there", 1980)."""
        if self.hand and self.hand.active and time.monotonic() - t < 2:
            self.dev.move(*self.hand.where(t))

    def move(self, x, y):
        with self.lock:
            self.dev.move(x, y)

    def stop(self):
        while not self.todo.empty():
            try:
                self.todo.get_nowait()
            except queue.Empty:
                break
        self.roll = 0.0
        if self.held:
            with self.lock:
                self.dev.button(LEFT, False)
            self.held = False
        if self.grid and self.grid.on:
            self.grid.hide()
        self._close("Stopped")

    def undo(self):
        """"No" right after an action: take it back, then offer the runners-up."""
        back = REVERSE.get(self.last.name)
        a = next((v for v in self.cmd.fixed.values() if v.name == back), None)
        others, self.last = self.last_alt, None
        if a:
            self.perform(a)
        self.label = "Took it back" if a else "Say what you meant"
        if others:
            self.ask("Did you mean", others[:3])

    # ---- doing -----------------------------------------------------
    def _work(self):
        while self.running:
            a, ended, others = self.todo.get()
            t = time.monotonic()
            if a.kind == "click":
                while self.hand_busy() and time.monotonic() - t < 1.5:      # let the hand finish its drag first
                    time.sleep(0.01)
            self.spoke = ended
            try:
                self.perform(a)
                if a.kind == "plan":
                    continue
                self.last, self.last_t, self.last_alt = a, time.monotonic(), others
                self.log("did", a.name, f"{(t - ended) * 1000:.0f} ms after the last word", f"heard: {self.heard}")
            except Exception as x:                          # one failed action must not stop the next
                self.label = f"{a.name} did not work"
                self.reply("sorry")
                self.log("failed", a.name, type(x).__name__, x)
            finally:
                self.todo.task_done()

    def typed(self, text):
        """A line from the chat page. It takes the same way as speech: same parser, same questions. Returns (his answer, is he asking)."""
        self.answer, now = "", time.monotonic()
        words = after_name(text) or text.strip()
        acts = self.cmd.every(self.cmd.order(words))
        if not acts or any(p.score < 90 for p in acts):
            acts = self.mean(words) if self.mean else []
        for p in acts:
            self.do(p, words, now)
        if not acts:
            self.think_first(words, now)
        while self.todo.unfinished_tasks and time.monotonic() < now + 60:
            time.sleep(0.02)
        if any(self.options):
            self.until = time.monotonic() + 60               # reading and typing takes longer than saying yes
            return "\n".join(self.card[:-2]) if len(self.options) == 1 else "\n".join(self.card), len(self.options) == 1
        if self.card and not self.answer:                    # a list, such as what you can say
            return "\n".join(self.card), False
        return self.answer or self.label, False

    def reach(self, app):
        """Puts the named app in front, and opens it first when needed. False when that did not work."""
        a = Action("app", "Open " + app[1], app[2])
        if not self.desk.show(a):
            before = look()
            subprocess.Popen(["gtk-launch", a.arg], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            self.desk.arrive(before)
        w = front(look())
        return bool(w and self.desk.same(app[1], app[2], w))

    def perform(self, a):
        if a.on and a.kind not in ("url", "search", "close") and not self.reach(a.on):
            self.label = f"I cannot reach {a.on[1]}"         # keys must never land in another app
            return
        if a.kind == "keys":
            if a.name in ("Maximize", "Left half", "Right half"):       # Ubuntu undoes a snap that is asked for twice, so start fresh
                self.desk.keys("LEFTMETA", "DOWN")
                time.sleep(0.15)
            for i in range(a.times):
                with self.lock:
                    self.dev.combo(*a.arg)
                if i + 1 < a.times:
                    time.sleep(0.07)
            if a.name in ("Left half", "Right half") and not self.todo.empty():
                self.desk.settle()
        elif a.kind == "click":
            with self.lock:
                self.aim(self.spoke)
                for _ in range(a.arg[1]):
                    self.dev.button(a.arg[0], True)
                    self.dev.button(a.arg[0], False)
            self.held = False
            if self.grid and self.grid.on:
                self.grid.hide()
        elif a.kind == "type":
            self.dev.type(a.arg)
        elif a.kind == "here":
            w = front(look())
            steps = a.arg.get(family(w["app"]) if w else "", a.arg.get(""))
            if steps is None:
                self.label = f"{a.name} works in " + " or ".join({"web": "a browser", "code": "VS Code", "files": "Files", "terminal": "a terminal"}[k] for k in a.arg)
                return
            for step in steps * a.times:
                if isinstance(step, float):
                    time.sleep(step)
                    continue
                with self.lock:
                    self.dev.combo(*step)
                time.sleep(0.03)
        elif a.kind == "press":
            item = self.desk.find(a.arg, self.mean and self.mean.vectors, self.brain.on and self.names)
            w = None if item else front(look())
            if not item and not (w and family(w["app"]) == "code"):
                self.label = f"I cannot find {a.name.removeprefix('Click ')} here"
                return
            name = item[2] or item[1] if item else a.arg
            if LOSES.search(name.lower()) and not (a.ask and squash(name) == squash(a.arg)):      # you say yes to what the button really says
                while not self.todo.empty():
                    self.todo.get_nowait()                   # nothing that was planned after it runs before your answer
                    self.todo.task_done()
                return self.do(Action("press", "Click " + name, name, 95, True), self.heard, self.spoke)
            self.label = self.desk.press(item) if item else self.desk.command_list(name)
        elif a.kind == "fill":
            item = self.desk.find(a.arg[1])
            self.label = self.desk.fill(item, a.arg[0]) if item and item[1] == "box" else f"I cannot find the {a.arg[1]} here"
        elif a.kind == "bash":
            done, out = shell.run(a.arg)
            self.show(out or ("Done" if done else "It gave no reason"), "" if done else "That did not work")
        elif a.kind == "find":
            self.desk.keys("LEFTCTRL", "F")
            time.sleep(0.3)
            with self.lock:
                self.dev.type(a.arg)
            self.desk.keys("ENTER")
        elif a.kind in ("code", "text"):
            if not self.brain.on:
                self.label = "Run setup.sh to add the writing model"
                return
            self.label = "Writing"
            self.label = self.desk.put(*self.brain.write(a.arg, a.kind == "code"), a.arg)
        elif a.kind == "plan":
            self.plan(a)
        elif a.kind == "close":
            self.label = self.desk.close(a.arg, a.on)
        elif a.kind in ("app", "url") and self.desk.show(a):
            self.label = f"{a.name[5:]} was open already"
        else:
            before = self.desk.before(a)
            if a.kind == "app" and a.arg in self.desk.browsers:
                self.desk.recent = a.arg
            url = a.arg[0] + quote(a.arg[1]) if a.kind == "search" else a.arg
            app = a.on and a.on[2] if a.kind == "url" and not a.arg.startswith("http") else self.desk.browser(a.on, a.name[5:] if a.kind == "url" else "") if a.kind in ("url", "search") else None
            cmd = {"app": ["gtk-launch", url], "run": url}.get(a.kind) or (["gtk-launch", app, url] if app else ["xdg-open", url])
            p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                 start_new_session=True)
            threading.Thread(target=self._check, args=(p, a.name), daemon=True).start()
            if before:
                if not self.todo.empty():
                    self.desk.arrive(before)
                threading.Thread(target=self.desk.note_new, args=(a.name[5:], before, a.arg if a.kind == "url" else None), daemon=True).start()

    def _check(self, p, name):
        try:
            if p.wait(5):
                self.label = f"{name} did not work"
                self.reply("sorry")
                self.log("failed", name, "exit", p.returncode)
        except subprocess.TimeoutExpired:
            pass                                            # still running is fine

    def _roll(self):
        """Hands-free reading: a steady scroll until you say stop. It also puts away a card whose time is over."""
        while self.running:
            time.sleep(0.016 if self.roll else 0.1)
            if self.card and time.monotonic() > self.until:
                self._close("Listening" if self.mic else "Ready")
            if self.roll:
                with self.lock:
                    self.dev.wheel(int(self.roll * 0.016))

    def close(self):
        self.running = False
        self.reply.hush()
        self.stop()
        self.brain.close()
        if self.mic:
            self.mic.close()
