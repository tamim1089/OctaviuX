"""Orders in your own words. A small language model turns a sentence into 384 numbers, and sentences
that mean the same get similar numbers (Reimers and Gurevych, Sentence-BERT, EMNLP 2019). So "make it
louder" finds "volume up" although they share no word. Runs on the CPU in a few milliseconds."""
import re

import numpy as np
import openvino as ov

from .commands import NUM, Action, clean

# Ways people say it that share few words with the command. The first part is the action's name.
SAY = {
    "Page down": "move down the page|show me what is below|read further down|scroll the page down a bit|go lower on the page",
    "Page up": "move up the page|show me what is above|scroll the page back up|go higher on the page",
    "Top": "take me to the beginning of the page|go all the way up|go to the top of this page", "Bottom": "take me to the end of the page|go all the way down|go to the bottom of this page",
    "Volume up": "make it louder|i can't hear it|raise the sound|increase the volume|turn the sound up",
    "Volume down": "make it quieter|it is too loud|lower the sound|decrease the volume|turn the sound down",
    "Mute": "turn off the sound|silence the laptop|no sound please|turn the sound back on",
    "Brighter": "make the screen brighter|the screen is too dark|increase the brightness",
    "Dimmer": "make the screen darker|the screen is too bright|lower the brightness|decrease the brightness",
    "Close tab": "get rid of this tab|i am done with this tab|close the page i am on", "New tab": "give me an empty tab|open another tab",
    "Reopen tab": "bring back the tab i closed|open the last closed tab again",
    "Next tab": "go to the tab on the right|move to the next tab", "Previous tab": "go to the tab on the left|go back to the other tab",
    "Back": "go back to the previous page|take me back one page|return to the last page", "Forward": "go forward one page",
    "Reload": "load the page again|refresh this website", "Full screen": "make this fill the whole screen|make it full screen",
    "Zoom in": "make the text bigger|make everything larger|i can't read this it is too small", "Zoom out": "make the text smaller|make everything smaller",
    "Next workspace": "move to the workspace on the right|go to the other workspace", "Previous workspace": "move to the workspace on the left|go back to the first workspace",
    "Overview": "show me all my open windows|let me see everything that is open", "Show desktop": "hide all the windows|clear the screen and show the desktop",
    "All apps": "show me all my applications|list my programs", "Switch window": "go to the other window|switch to the other app",
    "Minimize": "put this window away|hide this window for now", "Maximize": "make this window bigger|make the window as large as possible",
    "Left half": "put this window on the left side|move the window to the left", "Right half": "put this window on the right side|move the window to the right",
    "Play or pause": "stop the music|stop the video|continue the video|resume the song", "Next track": "play the next song|i don't like this song",
    "Previous track": "play the song before this one", "Screenshot": "take a picture of the screen|capture the screen",
    "Copy": "copy the selected text", "Paste": "paste what i copied|put the copied text here", "Undo": "undo the last change|reverse what i just did",
    "Select all": "select everything on the page|highlight all the text", "Save": "save my work|save this document", "Find": "look for a word on this page",
    "Lock screen": "lock my computer i am leaving", "Shut down": "turn off the computer|switch off the laptop", "Restart": "restart my computer",
    "Close window": "get rid of this window|shut this window", "Click": "press the button i am pointing at", "sleep": "stop listening to me for now|be quiet and do not listen",
    "quit": "you can end your program now|i want you to quit|please quit now|you can stop working now|turn yourself off please|close your own program", "help": "what are you able to do|tell me what i can say", "roll down": "keep moving down slowly while i read", "started": "what did you open so far|show me the list of things you opened",
}
OPEN = re.compile(r"^(?:open|launch|start|run|go|show|bring|pull|take|get|put|load|fire|see|visit|switch|check|use|give|need|want|flip|jump|return)\b")
CLOSE = re.compile(r"^(?:close|quit|exit|kill|shut|remove|get rid of|done with|finished with|finish with)\b")
SEARCH = re.compile(r"^(?:please )?(?:search|look|find|google|play|show me)(?: (?:up|for|me|about|some|a|the|videos?|video))* (.+?) (?:on|in|from|using) (youtube|google|wikipedia)$")
TIMES = re.compile(r" (?:(\w+) times?|(twice)|a (lot|bit|little)(?: more)?)$")
OPPOSITE = [{"left", "right"}, {"up", "down"}, {"top", "bottom"}, {"next", "previous"}, {"louder", "quieter"}, {"bigger", "smaller"}, {"in", "out"}]
SPLIT = re.compile(r"\b(?:and then|after that|then|and also|and)\b")


class Meaning:
    def __init__(self, folder, cmd):
        self.cmd = cmd
        self.vocab = {w: i for i, w in enumerate((folder / "vocab.txt").read_text().splitlines())}
        self.net = ov.Core().compile_model(str(folder / "model.onnx"), "CPU", {"PERFORMANCE_HINT": "LATENCY", "INFERENCE_NUM_THREADS": 2}).create_infer_request()
        by_name = {a.name: a for a in cmd.fixed.values()}
        rows = [(p, a) for p, a in cmd.fixed.items() if a.arg not in ("name", "yes", "no") and not str(a.arg).isdigit()]
        rows += [(t, by_name[n]) for n, s in SAY.items() if n in by_name for t in s.split("|")]
        self.acts = [a for _, a in rows]
        self.words = [set(t.split()) for t, _ in rows]
        self.table = np.stack([self.vector(t) for t, _ in rows])

    def ids(self, text):
        out = [101]
        for w in re.findall(r"[a-z0-9]+|'", text.lower()):
            while w:                                         # longest known piece first
                n = next((n for n in range(len(w), 0, -1) if w[:n] in self.vocab), 0)
                if not n:
                    break
                out.append(self.vocab[w[:n]])
                w = "##" + w[n:] if len(w) > n and w[:n] != "##" else ""
        return out[:60] + [102]

    def vector(self, text):
        i = np.array([self.ids(text)], np.int64)
        v = self.net.infer({"input_ids": i, "attention_mask": np.ones_like(i), "token_type_ids": np.zeros_like(i)})
        v = next(iter(v.values()))[0].mean(0)
        return v / np.linalg.norm(v)

    def vectors(self, texts):
        """Many short texts in one run."""
        rows = [self.ids(t) for t in texts]
        i = np.zeros((len(rows), max(map(len, rows))), np.int64)
        for k, r in enumerate(rows):
            i[k, :len(r)] = r
        m = (i > 0).astype(np.int64)
        v = next(iter(self.net.infer({"input_ids": i, "attention_mask": m, "token_type_ids": np.zeros_like(i)}).values()))
        v = (v * m[..., None]).sum(1) / m.sum(1, keepdims=True)
        return v / np.linalg.norm(v, axis=1, keepdims=True)

    def nearest(self, text):
        """(action, likeness 0..1, lead over the next different action)"""
        s, w = self.table @ self.vector(text), set(text.split())
        for pair in OPPOSITE:                                # "left" and "right" get similar numbers, so check the word itself
            if len(w & pair) == 1:
                s[[bool(x & pair) and not x & w & pair for x in self.words]] = -1
        i = int(s.argmax())
        a = self.acts[i]
        return a, float(s[i]), float(s[i] - max(s[j] for j in range(len(s)) if self.acts[j].name != a.name))

    def place(self, t):
        """The app or site named anywhere in the sentence, the longest name first."""
        return next((v for k, v in sorted(self.cmd.places.items(), key=lambda r: -len(r[0])) if k != "desktop" and re.search(rf"\b{re.escape(k)}\b", t)), None)

    def __call__(self, text, named=False):
        """A sentence -> actions in order, or [] unless every part of it was understood.
        named: he was called, so the sentence is meant for him and a looser likeness is enough."""
        out = []
        for t in SPLIT.split(clean(text)):
            t = t.strip()
            if not t:
                continue
            rest, app = self.cmd.where(t)
            a = self.cmd.one(t) if app else None
            if a is None or not a.on:                        # in your own words, but maybe with an app: "show me youtube on chrome"
                a = self.part(rest, named)
                if a is None and out and out[-1].kind in ("app", "url"):
                    a = self.part("open " + rest, named)
                if a and app and (self.cmd.web(a) or a.kind in ("keys", "here", "close", "press", "find")):
                    a.on = app
            if a is None or not a.on and (app or a.kind in ("app", "url") and self.cmd.lost(t, a.name)):
                return []                                    # better to listen again than to drop "on chrome"
            self.cmd.add(out, a)
        return out

    def part(self, t, named):
        start = re.sub(r"^(?:\w+ ){0,5}?(?=(?:open|launch|show|bring|pull|take|close|get|done|finished|turn|see)\b)", "", t) if named else t
        a = self.cmd.one(t)
        if a and a.score >= 95 and a.kind != "search":
            return a
        m = SEARCH.match(t)
        if m:
            return self.cmd.one(f"search {m[2]} for {m[1]}")
        if a and a.kind == "search":
            return a
        p = self.place(t)
        if p and len(t.split()) < 12:
            if CLOSE.match(start):
                return self.cmd.closing(p)
            if OPEN.match(start):
                return Action(p[0], "Open " + p[1], p[2])
        n, m = 1, TIMES.search(t)
        if m:
            w = NUM.get(m[1] or m[2] or "", m[1] or "")
            n, t = (min(10, int(w)) if w.isdigit() else 3 if m[3] == "lot" else 1), t[:m.start()]
        a, like, lead = self.nearest(t)
        if like < (0.6 if named else 0.8) or lead < 0.02 or len(t.split()) > 12:
            return None
        return Action(a.kind, a.name, a.arg, 100 * like, a.ask, n if a.kind == "keys" else 1)
