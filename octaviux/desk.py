"""What he started, and which windows are open.

Wayland lets no program list or raise windows. The accessibility service does tell their titles and
which one is in front, so everything here is done with ordinary shortcuts and then checked by title."""
import json
import os
import re
import select
import shutil
import subprocess
import threading
import time
from pathlib import Path

from .apps import family
from .pick import counted, pick

TABLE = Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp")) / "octaviux-started.json"     # gone after a log-out, like the windows
BROWSER = re.compile(r"brave|chrom\w*|edge|vivaldi", re.I)
VAGUE = {"google", "twitter"}                                # too many tabs match "google.com" and "x.com"


def squeeze(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


class Helper:
    """screen.py as one process that stays open. If it dies or hangs it is started again for the next question."""
    def __init__(self):
        self.p, self.lock = None, threading.Lock()

    def __call__(self, *order, wait=3.0):
        with self.lock:
            try:
                if self.p is None or self.p.poll() is not None:
                    self.p = subprocess.Popen(["/usr/bin/python3", "-I", str(Path(__file__).with_name("screen.py"))], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                              stderr=subprocess.DEVNULL, text=True)
                self.p.stdin.write(json.dumps(order) + "\n")
                self.p.stdin.flush()
                if select.select([self.p.stdout], [], [], wait)[0]:
                    r = json.loads(self.p.stdout.readline())
                    return None if isinstance(r, dict) else r
            except (OSError, ValueError):
                pass
            if self.p:
                self.p.kill()                                # a late answer must not be taken for the next one
                self.p.wait()
                self.p = None


screen = Helper()


def look(was=None, word="", wait=0.0):
    """[{id, app, pid, title, front}]. With wait: until the front window is no longer `was` or its title has `word`."""
    return screen("look", was, word, wait, wait=wait + 3) or []      # no accessibility service: he opens things as before


def overview(show=None):
    """Is GNOME's overview open? Give True or False to open or close it."""
    cmd = ["gdbus", "call", "--session", "--dest", "org.gnome.Shell", "--object-path", "/org/gnome/Shell", "--method",
           "org.freedesktop.DBus.Properties." + ("Get" if show is None else "Set"), "org.gnome.Shell", "OverviewActive"]
    try:
        r = subprocess.run(cmd + ([] if show is None else [f"<{str(show).lower()}>"]), capture_output=True, text=True, timeout=2)
        return "true" in r.stdout
    except (OSError, subprocess.TimeoutExpired):
        return False


def clip(data=None):
    """Reads the copied text, or sets it when data is given. None when there is no clipboard to use."""
    cmd = ["xclip", "-selection", "clipboard"] + (["-o"] if data is None else [])
    try:
        return subprocess.run(cmd, input=data, stdout=subprocess.PIPE if data is None else subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=1).stdout or b""
    except (OSError, subprocess.TimeoutExpired):
        return None


def front(windows):
    return next((w for w in windows if w["front"]), None)


class Desk:
    def __init__(self, dev, lock):
        from evdev import ecodes
        self.dev, self.lock, self.e = dev, lock, ecodes
        self.warm = False
        self.browsers, self.recent, self.default = {}, None, ""      # .desktop id -> name, the last one used, the system's choice
        try:
            self.table = json.loads(TABLE.read_text())       # name -> {id of the window, url, at}
        except (OSError, ValueError):
            self.table = {}

    def keys(self, *names):
        with self.lock:
            self.dev.combo(*(getattr(self.e, "KEY_" + n) for n in names))

    def note(self, name, win, url=None):
        self.table[name] = {"id": win["id"], "url": url, "at": time.time()}
        self._save()

    def note_new(self, name, before, url=None, wait=10):
        """Waits for the window that an app opened. Only a window that was not there before counts,
        because a wrong row in the table would close somebody else's work."""
        old, end = {w["id"] for w in before}, time.monotonic() + wait
        while before and time.monotonic() < end:
            now = look()
            new = [w for w in now if w["id"] not in old] or ([front(now)] if url and front(now) and squeeze(name) in squeeze(front(now)["title"]) else [])
            if len(new) == 1 and new[0]["title"]:
                return self.note(name, new[0], url)
            time.sleep(0.25)

    def _save(self):
        try:
            TABLE.write_text(json.dumps(self.table))
        except OSError:
            pass                                             # the table still works until he stops

    def rows(self):
        """The table for the screen, newest first. Windows that are gone are dropped."""
        alive = {w["id"] for w in look()}
        if alive:
            self.table = {k: v for k, v in self.table.items() if v["id"] in alive}
            self._save()
        return [f"{k}   {time.strftime('%H:%M', time.localtime(v['at']))}" for k, v in sorted(self.table.items(), key=lambda r: -r[1]["at"])]

    def overview(self):
        """Opens the overview and makes sure of it. While a window still has the keyboard, a typed name would land in your text."""
        if not overview():
            self.settle(0)
            overview(True)
        end = time.monotonic() + 1
        while not overview():
            if time.monotonic() > end:
                return False
            time.sleep(0.03)
        time.sleep(0.2)                                      # its search box takes keys a moment later
        return True

    def bring(self, search, ok):
        """Puts a running app in front through the overview. Returns its window, or None."""
        if not self.overview():
            return None
        with self.lock:
            self.dev.type(search)
        time.sleep(0.55)
        self.keys("ENTER")
        end = time.monotonic() + 1.5
        while time.monotonic() < end:
            w = front(look())
            if w and ok(w):
                return w
        overview(False)
        return None

    def browser(self, on=None, site=""):
        """Which browser to use: the one you named, one that shows the site, the one in front, the last one used
        if it is still open, and only then the system's choice. Returns its .desktop id."""
        wins = [] if on else look()
        def owner(w):
            return next((i for i, n in self.browsers.items() if self.same(n, i, w)), None) if w else None
        shows = [w for w in wins if site and squeeze(site) in squeeze(w["title"])]
        self.recent = (on[2] if on else owner(front(wins)) or next(filter(None, map(owner, shows)), None)
                       or (self.recent if self.recent in map(owner, wins) else None) or self.default)
        return self.recent

    def flip(self, name, url, browser):
        """Goes to an open tab of this site in that browser. Returns its window, or None when there is no such tab."""
        if name.lower() in VAGUE:
            return None
        app = self.browsers.get(browser, "browser")
        wins = [w for w in look() if self.same(app, browser, w) and w["title"]]
        if not wins:
            return None
        ids = {w["id"] for w in wins}
        now = front(wins) or self.bring(app, lambda w: w["id"] in ids)
        if not now:
            return None
        word = squeeze(name)
        if word in squeeze(now["title"]):
            return now
        if not BROWSER.search(now["app"]):
            return None                                      # Firefox has no such tab search
        self.keys("ESC")                                     # an open box such as "Close all tabs?" must not get the Enter below
        self.keys("LEFTCTRL", "L")                           # if the tab search is slow, the text lands in the address bar, never in the page
        self.keys("LEFTCTRL", "LEFTSHIFT", "A")              # the browser's own tab search
        time.sleep(0.5 if self.warm else 0.9)                # the first time it takes longer to open
        self.warm = True
        with self.lock:
            self.dev.type(url.split("/")[2])
        time.sleep(0.35)
        self.keys("ENTER")
        w = front(look([now["pid"], now["title"]], word, 1.0))
        if w and w["title"] != now["title"]:
            return w
        self.keys("ESC")
        self.keys("ESC")
        return None

    @staticmethod
    def same(name, arg, w):
        """Is this a window of that app? Page titles can hold any word, so they do not count for browsers."""
        last, app = squeeze(re.sub(r"\.desktop$", "", arg).split(".")[-1]), squeeze(w["app"])
        return last in app or squeeze(name) in app or not BROWSER.search(w["app"]) and squeeze(name) in squeeze(w["title"])

    def before(self, a):
        """The windows that are open now, so the new one can be recognised."""
        return look() if a.kind in ("app", "url") else []

    def arrive(self, before, wait=8.0):
        """The next step needs the window that is just opening, so wait until it is in front."""
        old, end = {(w["id"], w["title"]) for w in before}, time.monotonic() + wait
        while before and time.monotonic() < end:
            w = front(look())
            if w and w["title"] and (w["id"], w["title"]) not in old:
                return time.sleep(0.5)                       # it can take keys a moment after it shows
            time.sleep(0.1)

    def settle(self, wait=0.35):
        """GNOME offers windows for the other half after a snap. That box would eat the keys of the next step."""
        time.sleep(wait)
        wins = look()
        if wins and not front(wins) and not overview():
            self.keys("ESC")
            time.sleep(0.25)

    def find(self, name, meaning=None, guess=None):
        """The control you mean in the window in front: [number, kind, its full name], or None. First your words, then their
        meaning, then the names that the language model expects for it. The model is never shown the screen."""
        items = screen("controls") or []
        n = pick(name, items, meaning)
        if n is None and items and guess and not counted(name):
            n = next((k for g in guess(name) if (k := pick(g, items)) is not None), None)
        return None if n is None else items[n]

    def press(self, item):
        """Presses what find() found. Returns what to show."""
        done = screen("act", item[0])
        if done == "focus":
            self.keys("ENTER")
        return f"Clicked {item[2] or item[1]}" if done else f"{item[2] or item[1]} cannot be pressed now"

    def fill(self, item, text):
        if not screen("act", item[0], True):
            return "I cannot type there"
        time.sleep(0.12)                                     # the page hears of it a moment after the browser says so
        with self.lock:
            self.dev.type(text)
        return "Typed"

    def command_list(self, name):
        """VS Code has a list of everything it can do, so an order without a button goes there."""
        self.keys("LEFTCTRL", "LEFTSHIFT", "P")
        time.sleep(0.4)
        with self.lock:
            self.dev.type(name)
        time.sleep(0.4)
        self.keys("ENTER")
        return f"Ran {name}"

    def put(self, text, lang, name):
        """Puts written text where the cursor is. With no place to write in front, it becomes a new file."""
        w = front(look())
        kind = family(w["app"]) if w else ""
        lines = f"{len(text.splitlines())} lines"
        old = clip() if kind in ("code", "text", "web") else None
        if old is not None and clip(text.encode()) is not None:
            if kind == "code" and re.match(r"(?:welcome|get started|visual studio code)", w["title"], re.I):
                self.keys("LEFTCTRL", "N")                   # nothing is open yet
                time.sleep(0.5)
            time.sleep(0.15)
            self.keys("LEFTCTRL", "V")
            if old:
                time.sleep(0.6)
                clip(old)                                    # your own copied text comes back
            return f"Wrote {lines}"
        ext = {"python": "py", "javascript": "js", "typescript": "ts", "bash": "sh", "shell": "sh", "cpp": "cpp", "c++": "cpp", "rust": "rs"}.get(lang, lang or "txt")
        folder = Path.home() / "Documents/OctaviuX"
        folder.mkdir(parents=True, exist_ok=True)
        base = "-".join(re.findall(r"[a-z0-9]+", name.lower())[:6]) or "note"
        f = next(p for i in range(1, 1000) if not (p := folder / f"{base}{'' if i == 1 else '-' + str(i)}.{ext}").exists())
        f.write_text(text)
        subprocess.Popen(["code", str(f)] if shutil.which("code") else ["xdg-open", str(f)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        return f"Wrote {f.name}, {lines}"

    def show(self, a):
        """True when it was open already and is now in front."""
        name = a.name[5:]
        if a.kind == "url":
            return a.arg.startswith("http") and bool(self.flip(name, a.arg, self.browser(a.on, name)))
        hit = [w for w in look() if self.same(name, a.arg, w)]
        ids = {w["id"] for w in hit}
        return bool(front(hit) or hit and self.bring(name, lambda w: w["id"] in ids))

    def close(self, place, on=None):
        """Closes a site's tab or an app's window. Returns what to show."""
        kind, name, arg = place
        it = self.table.get(name)
        if arg.startswith("http"):
            w = self.flip(name, arg, self.browser(on, name))
            if not w or squeeze(name) not in squeeze(w["title"]):
                return f"No {name} tab is open"              # never close a tab on a guess
            self.keys("LEFTCTRL", "W")
        else:
            wins = look()
            hit = [w for w in wins if it and w["id"] == it["id"]] or [w for w in wins if self.same(name, arg, w)]
            if not hit:
                return f"{name} is not open"
            ids = {w["id"] for w in hit}
            w = front(hit) or self.bring(name if kind == "app" else "files", lambda w: w["id"] in ids)
            if not w:
                return f"I cannot reach the {name} window"
            self.keys("LEFTALT", "F4")                       # the polite way, so the app can still ask to save
        self.table.pop(name, None)
        self._save()
        return f"Closed {name}"
