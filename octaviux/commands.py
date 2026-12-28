"""What you said -> one action from a closed list, with a confidence score.

Same idea as Kev and Jev: the answer is always picked from known choices, so it can never
invent an action. Clear match: do it. Close call: ask. Anything else: ignore.
"""
import configparser
import os
import re
import shlex
import subprocess
from pathlib import Path

from rapidfuzz import fuzz

from .apps import IN_APP, family, keys
from .device import e

C, A, S, M = e.KEY_LEFTCTRL, e.KEY_LEFTALT, e.KEY_LEFTSHIFT, e.KEY_LEFTMETA

# phrase(s): (what happens, keys). "!" marks actions that lose work or lock you out: those ask first.
KEYS = {
    "close window|close this window|close this|close it": ("!Close window", (A, e.KEY_F4)),
    "reopen tab|reopen closed tab": ("Reopen tab", (C, S, e.KEY_T)),
    "next tab": ("Next tab", (C, e.KEY_TAB)),
    "previous tab|last tab": ("Previous tab", (C, S, e.KEY_TAB)),
    "go back|back": ("Back", (A, e.KEY_LEFT)),
    "go forward|forward": ("Forward", (A, e.KEY_RIGHT)),
    "reload|refresh|reload page|refresh page": ("Reload", (e.KEY_F5,)),
    "full screen|exit full screen": ("Full screen", (e.KEY_F11,)),
    "find|find on page": ("Find", (C, e.KEY_F)),
    "cut": ("Cut", (C, e.KEY_X)),
    "undo": ("Undo", (C, e.KEY_Z)),
    "redo": ("Redo", (C, S, e.KEY_Z)),
    "save|save file": ("Save", (C, e.KEY_S)),
    "select all": ("Select all", (C, e.KEY_A)),
    "enter|press enter": ("Enter", (e.KEY_ENTER,)),
    "escape|press escape": ("Escape", (e.KEY_ESC,)),
    "delete that|press delete|backspace": ("Backspace", (e.KEY_BACKSPACE,)),
    "scroll down|page down": ("Page down", (e.KEY_PAGEDOWN,)),
    "scroll up|page up": ("Page up", (e.KEY_PAGEUP,)),
    "go to top|scroll to top": ("Top", (C, e.KEY_HOME)),
    "go to bottom|scroll to bottom": ("Bottom", (C, e.KEY_END)),
    "zoom in": ("Zoom in", (C, e.KEY_EQUAL)),
    "zoom out": ("Zoom out", (C, e.KEY_MINUS)),
    "next workspace": ("Next workspace", (M, e.KEY_PAGEDOWN)),
    "previous workspace": ("Previous workspace", (M, e.KEY_PAGEUP)),
    "overview|show windows|show all windows": ("Overview", (M,)),
    "show desktop|minimize everything|minimize all windows|hide everything": ("Show desktop", (M, e.KEY_D)),
    "show apps|show all apps": ("All apps", (M, e.KEY_A)),
    "switch window|next window": ("Switch window", (A, e.KEY_TAB)),
    "minimize|minimize window|hide window": ("Minimize", (M, e.KEY_H)),
    "maximize|maximize window": ("Maximize", (M, e.KEY_UP)),
    "snap left|window left|left half": ("Left half", (M, e.KEY_LEFT)),
    "snap right|window right|right half": ("Right half", (M, e.KEY_RIGHT)),
    "volume up|louder|turn it up": ("Volume up", (e.KEY_VOLUMEUP,)),
    "volume down|quieter|turn it down": ("Volume down", (e.KEY_VOLUMEDOWN,)),
    "mute|unmute": ("Mute", (e.KEY_MUTE,)),
    "play|pause|play music|pause music|pause video|play video": ("Play or pause", (e.KEY_PLAYPAUSE,)),
    "next song|next track|skip": ("Next track", (e.KEY_NEXTSONG,)),
    "previous song|previous track": ("Previous track", (e.KEY_PREVIOUSSONG,)),
    "brightness up|brighter": ("Brighter", (e.KEY_BRIGHTNESSUP,)),
    "brightness down|darker|dimmer": ("Dimmer", (e.KEY_BRIGHTNESSDOWN,)),
    "screenshot|take a screenshot|take screenshot": ("Screenshot", (e.KEY_SYSRQ,)),
}
RUN = {
    "lock screen|lock the screen|lock computer|lock the laptop": ("!Lock screen", ["loginctl", "lock-session"]),
    "log out": ("!Log out", ["gnome-session-quit", "--logout", "--no-prompt"]),
    "restart computer|restart the laptop|reboot": ("!Restart", ["systemctl", "reboot"]),
    "shut down|shut down the laptop|power off": ("!Shut down", ["systemctl", "poweroff"]),
}
CLICKS = {"click|left click|click it|click that|click this|click here|press this|select this": ("Click", e.BTN_LEFT, 1), "double click|open this|open that|open it": ("Double click", e.BTN_LEFT, 2),
          "right click|right click this|show options": ("Right click", e.BTN_RIGHT, 1), "middle click": ("Middle click", e.BTN_MIDDLE, 1)}
# His name, the ways people say it and the ways the model may write it.
NAMES = ["octavius", "octavious", "octaviux", "octavia", "octavias", "octavio", "octavian", "octavius x", "octavia x", "octavy us",
         "octavy ux", "octave us", "octavus", "octaves", "octavios", "octa vius", "octa vias", "octavia is", "octavia us"]
CONTROL = {"yes|yeah|yep|do it|confirm|sure": "yes", "no|nope|don't": "no",
           "cancel|stop|never mind|cancel that|stop that": "cancel",
           "stop listening|go to sleep": "sleep", "start listening|wake up": "wake",
           "terminate yourself|terminate|terminate now|terminate octavius|turn yourself off|shut yourself down|stop yourself|close yourself|goodbye octavius|quit|quit now|quit yourself|exit|exit now|quit the program|exit the program|stop the program|stop running|quit octavius|exit octavius|close octavius|shut down octavius|turn off octavius|kill octavius": "quit",
           "wrong|not that|take it back|undo that": "no", "again|repeat|once more|do it again|one more time": "again",
           "hold|grab|grab it|grab this|pick it up|start dragging|move this|take this": "hold", "drop|drop it|let go|release|put it there|put it here|drop it here": "drop",
           "keep scrolling|keep scrolling down": "roll down", "keep scrolling up": "roll up", "faster": "faster",
           "slower": "slower", "show grid|grid": "grid", "hide grid": "cancel",
           "what did you start|what did you open|show what you started|show your list": "started",
           "what can i say|help|show commands": "help"}
CONTROL |= dict.fromkeys(NAMES, "name")
ANSWERS = ["yes", "yeah", "yep", "do it", "confirm", "sure", "no", "nope", "don't", "cancel", "stop", "never mind",
           "wrong", "not that", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "the first one", "the second one", "the third one"]
CONTROL |= {"the first one": "1", "the second one": "2", "the third one": "3", "one": "1", "two": "2", "three": "3",
            "four": "4", "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9"}
COUNT = {w: n for w, n in CONTROL.items() if n.isdigit() and " " not in w} | {"zero": "0"}
SITES = {"youtube": "youtube.com", "google": "google.com", "gmail": "mail.google.com", "github": "github.com",
         "chat gpt": "chatgpt.com", "whatsapp": "web.whatsapp.com", "linkedin": "linkedin.com",
         "twitter": "x.com", "reddit": "reddit.com", "wikipedia": "wikipedia.org", "netflix": "netflix.com",
         "google maps": "maps.google.com", "google drive": "drive.google.com", "instagram": "instagram.com",
         "stack overflow": "stackoverflow.com", "hugging face": "huggingface.co"}
# What takes an action back, for "no" right after it.
REVERSE = {"Next workspace": "Previous workspace", "Previous workspace": "Next workspace", "Volume up": "Volume down",
           "Volume down": "Volume up", "Zoom in": "Zoom out", "Zoom out": "Zoom in", "Brighter": "Dimmer", "Dimmer": "Brighter",
           "Close tab": "Reopen tab", "New tab": "Close tab", "Overview": "Overview", "All apps": "Escape", "Mute": "Mute",
           "Show desktop": "Show desktop", "Play or pause": "Play or pause", "Next tab": "Previous tab",
           "Previous tab": "Next tab", "Back": "Forward", "Forward": "Back", "Page down": "Page up", "Page up": "Page down",
           "Undo": "Redo", "Redo": "Undo", "Cut": "Undo", "Paste": "Undo", "Full screen": "Full screen",
           "Next track": "Previous track", "Switch window": "Switch window", "Backspace": "Undo"}
ALIAS = {"browser": "web browser", "vs code": "visual studio code", "code": "visual studio code", "chrome": "google chrome",
         "file manager": "files", "editor": "text editor", "notepad": "text editor", "calc": "calculator",
         "system settings": "settings", "command line": "terminal", "console": "terminal"}
SHUT = re.compile(r"^(?:close|quit|exit|shut)\s+(?:the |my )?(.+)$")
VERB = re.compile(r"^(?:open up|open|launch|start|run|go to|show me|show|switch to|bring up)\s+(?:the |my |a |an )?(.+)$")
FILLER = re.compile(r"\b(?:please|hey|okay|ok|um|uh|now|can you|could you|would you|i want to|i want you to|let's|for me)\b")
NUM = {"one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "once": "1", "twice": "2"}


# Orders that need a written answer: code, or a text such as an email. Everything after the verb goes to the writer.
CODE = re.compile(r"^(?:code |(?:write|make|create|build|program|generate|give)(?: me)? (?=(?:\w+ ){0,6}?(?:function|script|program|code|class|algorithm|web ?page|web ?site|html|css|sql|query|regex|calculator app|game)\b))(.+)$")
TEXT = re.compile(r"^(?:compose |(?:write|draft)(?: me)? (?=(?:an? |the |some )?(?:\w+ ){0,2}?(?:email|message|letter|paragraph|essay|poem|story|reply|speech|post|report|introduction|caption)\b))(.+)$")
PRESS = re.compile(r"^(?:press|hit)(?: the)? (.+)$")
NAMED = re.compile(r"^(?:click|press|tap|choose|select|tick)(?: on)?(?: the)? (.+?)(?: (?:button|link|menu|box|option|item))?$")
FILL = re.compile(r"^(?:type|write|put|enter) (.+) (?:in|into|on)(?: the)? (.+?) (box|field|bar)$")
FINDS = re.compile(r"^(?:find|look for|search for)(?: the word)? (.+?) (?:on|in) (?:this|the) (?:page|file|document)$")
TAIL = re.compile(r" (?:in|on|using|with)(?: the| my)? (\w+(?: \w+){0,2})$")
FIND = re.compile(r"^(?:find|look for) ")
LOSES = re.compile(r"\b(?:delete|remove|send|pay|buy|order|purchase|checkout|submit|post|publish|uninstall|install|format|erase|reset|sign out|log out|discard|accept|agree|allow)\b")
STARTS = re.compile(r"^(?!.*\b(?:not|never|don't|didn't|said|told|asked)\b).+? ((?:open|close|launch|start|maximize|minimize|search|find|play|mute|show|switch to|go to|write|type|press|click)\b.+)$")
GREEDY = ("type", "fill", "search", "code", "text", "find")          # their words run on, so "and" does not end them
SIZE = r"(maximize|minimize|full screen)"
BIG = r"(?:big|bigger|large|larger|full|full size)"
CALLED = re.compile(r"\b(?:o tavi\w*|[ao]r?[ck]?ta[vf]\w*(?: (?:x|us|ux|is|you))?|oct of you)\b")       # his name as the model may write it
ENDS_HIM = re.compile(r"(?:quit|exit|close|shut down|turn off|terminate|kill|end|goodbye|bye)")
POLITE = re.compile(r"\b(?:hello|hi|for me|right now|quickly|thank you|thanks|my friend|i want to|i need you to|go ahead and)\b")
DICTATED = re.compile(r"\b(?:type|write|dictate|search|google|look up)\b.*")


def plain(text):
    t = re.sub(r"[^a-z0-9' ]+", " ", text.lower().replace("’", "'"))
    return re.sub(r"\s+", " ", t).strip()


def clean(text):
    """Without greetings and polite words. Words to type or search for stay exactly as said."""
    t = plain(text)
    m = DICTATED.search(t)
    keep = m[0] if m and not polish(t[:m.start()]) else ""
    t = keep or polish(t)
    return re.sub(r"(^|\band )lunch ", r"\1launch ", t)       # "launch" is often heard as "lunch"


def polish(t):
    return re.sub(r"\s+", " ", FILLER.sub(" ", POLITE.sub(" ", t))).strip()


def after_name(text):
    """What was said to him, without his name. None when his name is not in the sentence."""
    t = plain(text)
    m = CALLED.search(t)
    if not m:
        return None
    rest = t[m.end():].strip()
    said = re.sub(r"^opened ", "open ", clean(rest or t[:m.start()]))      # "Octavius, open" is often heard as "opened"
    # "Shut down, Octavius" ends him. "Octavius, shut down" still means the laptop, and that asks first.
    return "quit" if said in ("goodbye", "bye") or not rest and ENDS_HIM.fullmatch(said) else said


def squash(s):
    """Spelling that ignores spaces and common sound-alikes: 'fire fox' and 'firefox' become equal."""
    s = re.sub(r"[^a-z0-9]", "", s.lower())
    for a, b in (("ph", "f"), ("ck", "k"), ("qu", "kw"), ("x", "ks"), ("c", "k"), ("z", "s"), ("y", "i")):
        s = s.replace(a, b)
    return re.sub(r"(.)\1+", r"\1", s)


def default_browser():
    try:
        return subprocess.run(["xdg-settings", "get", "default-web-browser"], capture_output=True, text=True, timeout=3).stdout.strip().removesuffix(".desktop")
    except (OSError, subprocess.TimeoutExpired):
        return ""


def apps():
    """Every app in the GNOME menu: spoken name -> .desktop id."""
    home, out = Path.home(), {}
    data = os.environ.get("XDG_DATA_DIRS", "/usr/local/share:/usr/share") + ":/var/lib/snapd/desktop:/var/lib/flatpak/exports/share"
    for base in [home / ".local/share", home / ".local/share/flatpak/exports/share"] + [Path(p) for p in data.split(":") if p]:
        for f in sorted((base / "applications").glob("*.desktop")) if (base / "applications").is_dir() else []:
            p = configparser.RawConfigParser(strict=False)
            try:
                p.read(f, encoding="utf-8")
                d = p["Desktop Entry"]
            except (configparser.Error, KeyError, UnicodeDecodeError, OSError):
                continue                           # a broken menu file must not stop the rest
            if d.get("NoDisplay", "").lower() == "true" or d.get("Hidden", "").lower() == "true" or d.get("Type") != "Application":
                continue
            name = clean(d.get("Name", ""))
            if name and name not in out:
                out[name] = f.stem
                g = clean(d.get("GenericName", ""))
                if g:
                    out.setdefault("~" + g, f.stem)    # generic names lose to real ones
    real = {k: v for k, v in out.items() if k[0] != "~"}
    return real | {k[1:]: v for k, v in out.items() if k[0] == "~" and k[1:] not in real}


class Action:
    """kind, what to show, what to do it with, 0-100 confidence, and whether it must ask first."""
    __slots__ = ("kind", "name", "arg", "score", "ask", "times", "other", "on")

    def __init__(self, kind, name, arg=None, score=100, ask=False, times=1, other=None):
        self.kind, self.name, self.arg, self.score, self.ask, self.times, self.other = kind, name, arg, score, ask, times, other
        self.on = None                                       # the app to do it in, as in "new tab in chrome": ("app", name, .desktop id)

    def __repr__(self):
        return f"{self.kind}:{self.name} {self.score:.0f}{' ask' if self.ask else ''}{f' x{self.times}' if self.times > 1 else ''}"


class Commands:
    ACT, ASK = 86, 70

    def __init__(self, app_index=None):
        self.apps = apps() if app_index is None else app_index
        self.fixed, self.memo, self.joined = {}, {}, 0
        for table, kind in ((KEYS, "keys"), (RUN, "run"), (IN_APP, "here"), (CLICKS, "click"), (CONTROL, "control")):
            for phrases, v in table.items():
                for p in phrases.split("|"):
                    if kind == "control":
                        self.fixed[p] = Action(kind, v, v)
                    else:
                        self.fixed[p] = Action(kind, v[0].lstrip("!"), v[1:] if kind == "click" else v[1], ask=v[0][0] == "!")
        home = Path.home()
        self.places = {k: ("app", k.title(), v) for k, v in self.apps.items()}
        for k, v in SITES.items():
            self.places.setdefault(k, ("url", k.title(), "https://" + v))
        for d in ("Downloads", "Documents", "Pictures", "Music", "Videos", "Desktop"):
            if (home / d).is_dir():
                for n in (d.lower(), d.lower() + " folder"):
                    self.places.setdefault(n, ("url", d, str(home / d)))
        for a, b in ALIAS.items():
            hit = self.places.get(b) or next((v for k, v in self.places.items() if k.endswith(b)), None)
            if hit:
                self.places.setdefault(a, hit)
        self.browsers = {v: k for k, v in self.apps.items() if family(v) == "web" and not v.endswith("-Default") and k != "web browser"}    # web apps end in -Default
        for i, k in self.browsers.items():
            for w in k.split():
                if family(w) == "web":                       # "brave" for "brave web browser nightly"
                    self.places.setdefault(w, ("app", k.title(), i))
        self.browser = default_browser()
        if self.browser in self.browsers:
            for k in ("browser", "web browser"):
                self.places[k] = ("app", self.browsers[self.browser].title(), self.browser)
        self.sq_places = [(k, squash(k), v) for k, v in self.places.items()]
        self.sq_fixed = [(k, squash(k), v) for k, v in self.fixed.items()]
        # Words that could still grow into another command. "close" waits for "close tab".
        self.starts = [squash(k) for k in self.fixed] + [squash(v + k) for v in ("open", "launch", "start") for k in self.places]

    def phrases(self):
        """Everything you can say that is a fixed phrase, for the sound scorer. Answers such as
        "yes" are left out: they only count while a question is open (see ANSWERS)."""
        out = dict.fromkeys(p for p, a in self.fixed.items() if p not in ANSWERS)
        for v in ("open", "launch", "start", "go to", "show me", "switch to"):
            out |= dict.fromkeys(f"{v} {p}" for p in self.places)
        out |= dict.fromkeys(f"close {p}" for p in self.places if f"close {p}" not in self.fixed)
        for p, a in self.fixed.items():
            if a.kind in ("keys", "here") and not a.ask:
                out |= dict.fromkeys(f"{p} {n}" for n in ("twice", "three times", "five times"))
        return [re.sub(r"[^a-z' ]", "", p).strip() for p in out if re.fullmatch(r"[a-z' ]+", p)]

    @staticmethod
    def _best(q, table):
        s, top = squash(q), []
        if not s:
            return None, 0, None, 0
        for k, sq, v in table:
            r = 100.0 if sq == s else 0.92 * fuzz.ratio(s, sq)
            if r < 90 and len(q) > 3 and re.search(rf"\b{re.escape(q)}\b", k):   # "chrome" in "google chrome"
                r = 90 - min(6, 0.2 * (len(k) - len(q)))
            top.append((r, k, v))
        top.sort(key=lambda x: (-x[0], len(x[1])))
        first = top[0]
        rival = next((x for x in top[1:] if x[2] != first[2]), (0, None, None))
        return first[2], first[0], rival[2], rival[0]

    @staticmethod
    def closing(place, score=100):
        """Closing a whole browser takes every tab with it, so that one asks first."""
        return Action("close", "Close " + place[1], place, score, bool(re.search("brave|chrom|firefox|browser|edge", str(place[2]), re.I)) and place[0] == "app")

    def app(self, name):
        """The app with this name, or None. Sites and folders do not count."""
        p, score, _, _ = self._best(name, self.sq_places)
        return p if p and score >= 88 and p[0] == "app" else None

    def where(self, t):
        """"new tab in chrome" and "in chrome, new tab" -> ("new tab", chrome). Without an app: (t, None)."""
        m = re.fullmatch(r"(.+) (?:in|on|inside|using|with|through|via|from)(?: the| my)? ((?:\w+ ?){1,4})", t)
        p = m and (self.app(m[2]) or self.app(re.sub(r" (?:app|window|browser)$", "", m[2])))
        if not p and m and self.web(self._one(m[1])):         # only a browser can follow "open youtube in", so "brain" is "brave"
            like = max(((fuzz.ratio(squash(w), squash(x)), i) for i, k in self.browsers.items() for x in k.split() if family(x) == "web" for w in m[2].split()), default=(0, 0))
            p = ("app", self.browsers[like[1]].title(), like[1]) if like[0] >= 60 else None
        if p:
            return m[1], p
        m = re.fullmatch(r"(?:in|on|inside|using|with|use)(?: the| my)? (.+)", t)
        words = m[1].split() if m else []
        for n in range(min(4, len(words) - 1), 0, -1):       # the longest name that fits: "google chrome", then "google"
            p = self.app(" ".join(words[:n]))
            if p:
                return re.sub(r"^(?:app |window |browser )?(?:and |to |then )?", "", " ".join(words[n:])), p
        return t, None

    def one(self, t):
        """One spoken phrase -> Action or None. Any order may name the app to do it in."""
        a = self._one(t)
        if a and a.score >= 95 and a.kind not in (*GREEDY, "press"):
            return a
        rest, app = self.where(t)
        b = self._one(rest) or FIND.match(rest) and self._one(rest + " on this page") if app else None
        if not b or b.kind in ("app", "click", "run", "control") or a and a.score > b.score:
            return a
        kind = family(app[2]) or family(app[1])
        if b.kind == "search" and kind != "web":
            return a
        if b.kind == "search" and re.match(r"(?:how|what|why|where|when|who|is|can|does)\b", b.arg[1]):
            b = a                                            # "how to print in chrome" is the question itself, so it stays whole
        if b.kind == "url" and kind == "terminal" and not b.arg.startswith("http"):
            b = Action("type", b.name, f"cd {shlex.quote(b.arg)}\n")
        if b.kind in ("type", "code", "text") and not kind or b.kind == "url" and (kind == "web") != b.arg.startswith("http"):
            return a                                         # "write a script in python" names no app to write in
        b.on = app
        return b

    def _one(self, t):
        if not t:
            return None
        for rule, kind in ((CODE, "code"), (TEXT, "text")):
            m = rule.match(t)
            if m:
                return Action(kind, "Write " + ("code" if kind == "code" else "text"), m[1])
        m = FILL.match(t)
        if m:
            return Action("fill", f"Type in the {m[2]} {m[3]}", (m[1], f"{m[2]} {m[3]}"))
        m = re.match(r"^(?:type|write|dictate) (.+)$", t)
        if m:
            return Action("type", "Type", m[1])
        m = re.match(r"^(?:search|google|look up)(?: (youtube|google|wikipedia))?(?: for)? (.+)$", t)
        if m:
            u = {"youtube": "https://www.youtube.com/results?search_query=", "wikipedia": "https://en.wikipedia.org/w/index.php?search="}
            return Action("search", f"Search {m[2]}", (u.get(m[1], "https://www.google.com/search?q="), m[2]))
        m = FINDS.match(t)
        if m:
            return Action("find", f"Find {m[1]}", m[1])
        m = PRESS.match(t)
        k = keys(m[1]) if m and t not in self.fixed else None
        if k:
            return Action("keys", "Press " + m[1], k, ask=k in ((A, e.KEY_F4), (C, e.KEY_Q)))
        times = 1
        m = re.match(r"^(.+?) (\w+)(?: times?)?$", t)
        if m and (NUM.get(m[2], m[2]).isdigit()) and squash(m[1]) in {s for _, s, _ in self.sq_fixed}:
            t, times = m[1], max(1, min(10, int(NUM.get(m[2], m[2]))))
        hit, score, _, _ = self._best(t, self.sq_fixed)
        best = Action(hit.kind, hit.name, hit.arg, score, hit.ask, times) if hit else None
        m = VERB.match(t)
        if m and score < 100:
            p, ps, q, qs = self._best(m[1], self.sq_places)
            if p and (best is None or ps >= best.score):
                close = ps < 100 and ps - qs < 5
                best = Action(p[0], "Open " + p[1], p[2], ps, close, 1, Action(q[0], "Open " + q[1], q[2], qs) if close and q else None)
        m = SHUT.match(t)
        if m and score < 100:
            p, ps = max((self._best(x, self.sq_places)[:2] for x in (m[1], re.sub(r" (?:tab|window|app)$", "", m[1]))), key=lambda r: r[1])
            if p and ps >= 90 and (best is None or ps >= best.score):
                best = self.closing(p, ps)
        m = NAMED.match(t)
        if m and (best is None or best.score < 95) and len(m[1].split()) < 6 and m[1] not in ("it", "that", "this", "here", "there"):
            return Action("press", "Click " + m[1], COUNT.get(m[1], m[1]), 95)        # a risky one asks once the button is found
        if best is None or best.score < self.ASK:
            return None
        if best.score < self.ACT:
            best.ask = True
        return best

    def expand(self, t):
        """"Maximize firefox" is two known commands: bring it to the front, then maximize."""
        t = re.sub(r"\bmaximise", "maximize", re.sub(r"\bminimise", "minimize", t))
        t = re.sub(r"^(?:minimize|hide) (?:everything|all|all the windows|all windows)$", "show desktop", t)
        for rule, act in ((SIZE + r" (?:the |my )?(.+)", None), (r"make (?:the |my )?(.+?) " + BIG, "maximize"),
                          (r"(?:put|move|snap)(?: the| my)? (.+?) (?:on|to|in)(?: the)? (left|right)(?: side| half)?(?: of the screen)?", "half")):
            m = re.fullmatch(rule, t)
            if not m:
                continue
            app, what = (m[2], m[1]) if act is None else (m[1], act if act != "half" else m[2] + " half")
            p, score, _, _ = self._best(re.sub(r" (?:window|app)$", "", app), self.sq_places)
            if app in ("this", "it", "this window", "window", "the window"):
                return what
            if p and score >= 88 and app not in ("text", "font", "page", "sound", "volume", "picture", "video", "music"):
                return f"open {p[1].lower()} and {what}"
        return t

    def pieces(self, t):
        """Splits at "and" and "then", but not inside words to type, search or write about."""
        out = []
        for part in re.split(r"\b(?:and then|then|and)\b", self.expand(t)):
            part = self.expand(part.strip())
            if out and self.expand("put " + part) != "put " + part:            # "... and files on the right"
                part = self.expand("put " + part)
            before = self.one(out[-1]) if out else None
            now = self.one(part)
            if before and before.kind in GREEDY and not (now and now.score >= 95):
                out[-1] += " and " + part
            elif " and " in part:                            # an expanded part
                out += part.split(" and ")
            else:
                out.append(part)
        return [p for p in out if p]

    def add(self, out, a):
        """"Go to youtube and search for piano" is one search on YouTube, not two actions."""
        site = out[-1].name.lower()[5:] if out and out[-1].kind == "url" else ""
        if a.kind == "search" and site in ("youtube", "wikipedia", "google"):
            on = out.pop().on
            self.joined += 1
            a, was = self.one(f"search {site} for {a.arg[1]}"), a
            a.on = was.on or on
        if out and out[-1].kind == "app" and out[-1].arg in self.browsers and not a.on and self.web(a):
            p = out.pop()                                    # "open chrome and go to youtube" is one step, in chrome
            self.joined += 1
            a.on = ("app", p.name[5:], p.arg)
        if out and self.web(a) and self.web(out[-1]):        # "youtube and gmail in chrome"
            a.on = a.on or out[-1].on
            out[-1].on = out[-1].on or a.on
        out.append(a)

    @staticmethod
    def web(a):
        return bool(a) and (a.kind == "search" or a.kind == "url" and a.arg.startswith("http"))

    def lost(self, t, phrase):
        """True when the sentence ends in "on ..." or "in ..." and this phrase leaves that out."""
        m = TAIL.search(t)
        return bool(m) and squash(m[1]) not in squash(phrase)

    def parse(self, text):
        """A sentence -> list of actions. 'open files and then volume up' gives two."""
        t, self.joined = clean(text), 0
        parts = self.pieces(t)
        whole = self.one(t) if len(parts) < 2 or parts == [t] else None
        if whole and (whole.score >= 95 or whole.kind in GREEDY):
            return [whole]
        out = []
        for part in parts:
            a = self.one(part.strip())
            if a is None and out and out[-1].kind in ("app", "url"):      # "open files and firefox"
                a = self.one("open " + part.strip())
            if a:
                self.add(out, a)
        return out or ([whole] if whole else [])

    def order(self, text):
        """After his name, words before the order are skipped, as in "I am done working, close the browser"."""
        parts = self.pieces(clean(text))
        for i, p in enumerate(parts):
            m, a = STARTS.search(p), self.one(p)
            b = self.one(m[1]) if m and not (a and a.score >= 90) else None
            if b and b.score >= 90:
                parts[i] = m[1]
        return " and ".join(parts)

    def every(self, text):
        """Like parse(), but nothing unless every part of the sentence was understood."""
        t = clean(text)
        acts = self.parse(t)
        return acts if len(acts) + self.joined == len(self.pieces(t)) else []

    def exact(self, phrase):
        """A phrase from phrases() or ANSWERS -> its action, remembered after the first time."""
        if phrase not in self.memo:
            self.memo[phrase] = self.one(phrase)
        return self.memo[phrase]

    def finished(self, text):
        """True if this half-heard sentence is already one certain, harmless command that cannot
        grow into a different one. Then there is no need to wait for silence."""
        t = clean(text)
        a = self.one(t)
        if not a or a.score < 100 or a.ask or a.kind in (*GREEDY, "control", "click", "press", "url"):      # "open youtube" may go on with "in chrome"
            return None
        s = squash(t)
        return None if any(x != s and x.startswith(s) for x in self.starts) else a
