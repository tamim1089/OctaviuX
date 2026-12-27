"""What he started, and which windows are open.

Wayland lets no program list or raise windows. The accessibility service does tell their titles and
which one is in front, so everything here is done with ordinary shortcuts and then checked by title."""
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

TABLE = Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp")) / "octaviux-started.json"     # gone after a log-out, like the windows
BROWSER = re.compile(r"brave|chrom\w*|edge|vivaldi", re.I)
VAGUE = {"google", "twitter"}                                # too many tabs match "google.com" and "x.com"


def squeeze(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def look(was=None, word="", wait=0.0):
    """[{id, app, pid, title, front}]. With wait: until the front window is no longer `was` or its title has `word`."""
    try:
        r = subprocess.run(["/usr/bin/python3", "-I", __file__, json.dumps([was, word, wait])], capture_output=True, text=True, timeout=wait + 3)
        return json.loads(r.stdout)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return []                                            # no accessibility service: he opens things as before


def front(windows):
    return next((w for w in windows if w["front"]), None)


class Desk:
    def __init__(self, dev, lock):
        from evdev import ecodes
        self.dev, self.lock, self.e = dev, lock, ecodes
        self.warm = False
        try:
            web = subprocess.run(["xdg-settings", "get", "default-web-browser"], capture_output=True, text=True, timeout=3).stdout
        except (OSError, subprocess.TimeoutExpired):
            web = ""
        self.browser = (BROWSER.search(web) or ["browser"])[0]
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

    def bring(self, search, ok):
        """Puts a running app in front through the overview. Returns its window, or None."""
        self.keys("LEFTMETA")
        time.sleep(0.35)
        with self.lock:
            self.dev.type(search)
        time.sleep(0.55)
        self.keys("ENTER")
        end = time.monotonic() + 1.5
        while time.monotonic() < end:
            w = front(look())
            if w and ok(w):
                return w
        if not front(look()):                                # still in the overview
            self.keys("ESC")
            self.keys("ESC")
        return None

    def flip(self, name, url):
        """Goes to an open tab of this site. Returns its window, or None when there is no such tab."""
        if name.lower() in VAGUE:
            return None
        wins = [w for w in look() if BROWSER.search(w["app"]) and w["title"]]
        if not wins:
            return None
        now = front(wins) or self.bring(self.browser, lambda w: BROWSER.search(w["app"]))
        if not now:
            return None
        word = squeeze(name)
        if word in squeeze(now["title"]):
            return now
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

    def show(self, a):
        """True when it was open already and is now in front."""
        name = a.name[5:]
        if a.kind == "url":
            return a.arg.startswith("http") and bool(self.flip(name, a.arg))
        hit = [w for w in look() if self.same(name, a.arg, w)]
        ids = {w["id"] for w in hit}
        return bool(front(hit) or hit and self.bring(name, lambda w: w["id"] in ids))

    def close(self, place):
        """Closes a site's tab or an app's window. Returns what to show."""
        kind, name, arg = place
        it = self.table.get(name)
        if arg.startswith("http"):
            w = self.flip(name, arg)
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


def _watch(was, word, wait):
    import gi
    gi.require_version("Atspi", "2.0")
    from gi.repository import Atspi
    end = time.monotonic() + wait
    while True:
        out, desk = [], Atspi.get_desktop(0)
        for i in range(desk.get_child_count()):
            app = desk.get_child_at_index(i)
            try:
                for j in range(app.get_child_count() if app else 0):
                    w = app.get_child_at_index(j)
                    w.clear_cache()
                    if w.get_role_name() in ("frame", "window", "dialog") and app.get_name() != "gnome-shell":
                        out.append({"id": f"{app.get_process_id()}{w.path}", "app": app.get_name() or "", "pid": app.get_process_id(), "title": w.get_name() or "",
                                    "front": w.get_state_set().contains(Atspi.StateType.ACTIVE)})
            except Exception:
                continue                                     # a window that closed while we looked
        f = front(out)
        if time.monotonic() >= end or f and (word and word in squeeze(f["title"]) or was and [f["pid"], f["title"]] != was):
            return out
        time.sleep(0.03)


if __name__ == "__main__":
    print(json.dumps(_watch(*json.loads(sys.argv[1]))))
