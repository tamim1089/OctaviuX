"""What can be pressed in the window in front, in any program, and which windows are open.

Runs as one process that stays open, on the system's Python, because that one can talk to the desktop's message
bus. It reads one JSON order per line and answers with one line.

The program in front does the search: one request returns its visible controls, so nothing walks the whole tree.
Chromium and Electron keep their list empty until somebody asks what a screen reader would ask. Reading an item's
relations wakes them (found in agent-sh/computer-use-linux, MIT). GTK 4 cannot search, so there the parts that
are on screen are read level by level. Requests go out together and each has a time limit, so a program that
hangs costs a fraction of a second and nothing else."""
import json
import sys
import time

from gi.repository import Gio, GLib

ROOT = ("org.a11y.atspi.Registry", "/org/a11y/atspi/accessible/root")
A, C = "org.a11y.atspi.Accessible", "org.a11y.atspi.Collection"
ACTIVE, ENABLED, FOCUSED, SENSITIVE, SHOWING = 1, 8, 12, 24, 25                       # places in the state bits, from the AT-SPI list
WINDOW, PAGE = {2, 16, 19, 23, 69}, 95                       # alert, dialog, file chooser, frame, window; web page
KIND = {n: k for k, ns in {"button": (43, 62, 129), "link": (88,), "tab": (37,), "box": (79, 40, 11, 52), "check": (7, 44, 130), "menu": (35, 8, 45, 33),
                           "item": (32, 91, 56, 90, 26), "slider": (51,)}.items() for n in ns}
SEARCH = [n for n in KIND if n < 128]                        # a search has room for 128 roles
held = []                                                    # the controls of the last list, so that a number still means the same one


def connect():
    address = Gio.bus_get_sync(Gio.BusType.SESSION).call_sync("org.a11y.Bus", "/org/a11y/bus", "org.a11y.Bus", "GetAddress", None, None, 0, 2000).unpack()[0]
    F = Gio.DBusConnectionFlags
    return Gio.DBusConnection.new_for_address_sync(address, F.AUTHENTICATION_CLIENT | F.MESSAGE_BUS_CONNECTION, None, None)


def send(calls, ms=400):
    """Sends every (item, interface, method, arguments) at once. Returns the answers in order, None where one failed or was late."""
    out, left = [None] * len(calls), [len(calls)]

    def done(bus, answer, k):
        left[0] -= 1
        try:
            r = bus.call_finish(answer).unpack()
            out[k] = r[0] if r else True
        except GLib.Error:
            pass
    for k, ((name, path), face, method, args) in enumerate(calls):
        BUS.call(name, path, face, method, args, None, Gio.DBusCallFlags.NO_AUTO_START, ms, None, done, k)
    while left[0]:
        GLib.MainContext.default().iteration(True)
    return out


def get(item, name, face=A):
    return item, "org.freedesktop.DBus.Properties", "Get", GLib.Variant("(ss)", (face, name))


def has(states, bit):
    return bool(states and len(states) > bit // 32 and states[bit // 32] >> bit % 32 & 1)


def windows():
    """[(app, app's name, window, title, states)]"""
    apps = send([(ROOT, A, "GetChildren", None)])[0] or []
    got = send([c for a in apps for c in (get(a, "Name"), (a, A, "GetChildren", None))])
    rows = [(a, got[2 * k], w) for k, a in enumerate(apps) if got[2 * k] != "gnome-shell" for w in got[2 * k + 1] or []]
    got = send([c for _, _, w in rows for c in (get(w, "Name"), (w, A, "GetRole", None), (w, A, "GetState", None))])
    return [(a, name or "", w, got[3 * k] or "", got[3 * k + 2]) for k, (a, name, w) in enumerate(rows) if got[3 * k + 1] in WINDOW]


def look(was=None, word="", wait=0.0):
    end = time.monotonic() + wait
    while True:
        rows = windows()
        owner = ("org.freedesktop.DBus", "/org/freedesktop/DBus")
        pids = send([(owner, "org.freedesktop.DBus", "GetConnectionUnixProcessID", GLib.Variant("(s)", (w[0],))) for _, _, w, _, _ in rows])
        out = [{"id": f"{p}{w[1]}", "app": app, "pid": p, "title": title, "front": has(st, ACTIVE)} for (_, app, w, title, st), p in zip(rows, pids) if p]
        f = next((w for w in out if w["front"]), None)
        if time.monotonic() >= end or f and (word and word in "".join(c for c in f["title"].lower() if c.isascii() and c.isalnum()) or was and [f["pid"], f["title"]] != was):
            return out
        time.sleep(0.03)


def search(window, roles):
    """The visible items with one of these roles, found by the program itself. None when it cannot search."""
    bits = lambda ns, size: [int.from_bytes(sum(1 << n % 32 for n in ns if n // 32 == k).to_bytes(4, "little"), "little", signed=True) for k in range(size)]
    rule = (bits([SHOWING], 2), 1, {}, 1, bits(roles, 4), 2, [], 1, False)          # 1 all of them, 2 any of them
    return send([(window, C, "GetMatches", GLib.Variant("((aiia{ss}iaiiasib)uib)", (rule, 1, 0, True)))], 1000)[0]


def walk(window, end):
    level, found = [((), window)], []
    while level and time.monotonic() < end:
        got = send([c for _, a in level for c in ((a, A, "GetState", None), (a, A, "GetRole", None))])
        seen = [(at, a) for k, (at, a) in enumerate(level) if not at or has(got[2 * k], SHOWING)]      # what is inside a hidden part is hidden too
        found += [(at, a) for k, (at, a) in enumerate(level) if got[2 * k + 1] in KIND and has(got[2 * k], SHOWING)]
        level = [(at + (n,), c) for (at, _), cs in zip(seen, send([(a, A, "GetChildren", None) for _, a in seen])) for n, c in enumerate((cs or [])[:300])]
    return [a for _, a in sorted(found)]


def awake(window):
    pages = search(window, [PAGE]) or []
    return any(send([get(p, "ChildCount") for p in pages]))


def controls():
    """[[number, kind, name]] for the window in front, in reading order."""
    held.clear()
    rows, end = windows(), time.monotonic() + 1.2
    # GTK 4 never says which window is in front (seen in 4.14), and it leaves out "enabled" too. So when no window claims
    # to be in front, it is one of those: the newest first, and the name you say picks the right one.
    hits = [r for r in rows if has(r[4], ACTIVE)][:1] or [r for r in rows if r[4] and not has(r[4], ENABLED)][:-4:-1]
    found = []
    for app, _, w, _, _ in hits:
        some = search(w, SEARCH)
        if some is None:
            some = walk(w, end)
        elif send([get(app, "ToolkitName", "org.a11y.atspi.Application")])[0] == "Chromium" and not awake(w):
            send([(app, A, "GetRelationSet", None), (w, A, "GetRelationSet", None)])
            while time.monotonic() < end and not awake(w):
                time.sleep(0.03)
            some = search(w, SEARCH) or []
        found += some[:600]
    got = send([c for a in found for c in (get(a, "Name"), get(a, "Description"), (a, A, "GetRole", None))])
    out = []
    for k, a in enumerate(found):
        name, kind = " ".join((got[3 * k] or got[3 * k + 1] or "").split())[:120], KIND.get(got[3 * k + 2], "item")
        if name or kind == "box":
            out.append([len(held), kind, name])
            held.append((a, got[3 * k]))
    return out


def act(n, focus=False):
    """Presses control n of the last list, or puts the cursor in it. "" when it changed since. "focus" when Enter has to follow."""
    a, name = held[n]
    now, states, actions = send([get(a, "Name"), (a, A, "GetState", None), get(a, "NActions", "org.a11y.atspi.Action")])
    if now != name or not has(states, SENSITIVE):
        return ""
    if not focus and actions and send([(a, "org.a11y.atspi.Action", "DoAction", GLib.Variant("(i)", (0,)))], 1500)[0]:
        return "done"
    if not send([(a, "org.a11y.atspi.Component", "GrabFocus", None)])[0]:
        return ""
    end = time.monotonic() + 0.4
    while time.monotonic() < end and not has(send([(a, A, "GetState", None)])[0], FOCUSED):
        time.sleep(0.01)                                     # letters typed before the cursor is there get lost
    return "focus"


if __name__ == "__main__":
    BUS = connect()
    # Chromium keeps track of which window is in front only while somebody listens for it. The events themselves are not read.
    send([(("org.a11y.atspi.Registry", "/org/a11y/atspi/registry"), "org.a11y.atspi.Registry", "RegisterEvent", GLib.Variant("(sass)", (e, [], "")))
          for e in ("window:activate", "window:deactivate", "object:state-changed:active")])
    for line in sys.stdin:
        what, *rest = json.loads(line)
        try:
            out = {"look": look, "controls": controls, "act": act}[what](*rest)
        except (GLib.Error, IndexError) as x:
            out = {"error": f"{type(x).__name__}: {x}"}
        print(json.dumps(out), flush=True)
