"""Checks what a sentence turns into and when he must stay quiet. No microphone or models needed.
Run: .venv/bin/python tests/test_voice.py"""
import subprocess
import sys

import numpy as np
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from octaviux import voice
from octaviux.apps import C, S, e, family
from octaviux.commands import ANSWERS, NAMES, REVERSE, Action, Commands, after_name, squash
from octaviux.voice import Reply, Voice

c = Commands()


def names(text): return [a.name for a in c.parse(text)]


def test_commands():
    assert names("next workspace") == ["Next workspace"]
    assert names("Please copy that.") == ["Copy"]
    assert c.parse("volume up three times")[0].times == 3
    assert c.parse("type hello world")[0].arg.lower() == "hello world"


def test_two_commands_run_in_order():
    assert names("new tab and paste") == ["New tab", "Paste"]


def test_half_understood_sentence_does_not_run():
    assert not c.every("blorp files and then volume up") and len(c.every("open files and then volume up")) == 2
    assert len(c.every("search salt and pepper")) == 1
    a = c.every("go to youtube and search for piano music")
    assert len(a) == 1 and "youtube" in a[0].arg[0] and not c.every("blorp files and search for cats")


def test_ordinary_talk_does_nothing():
    for t in ("i think we should eat now", "she wants to save money for the summer", "he cut the paper in half"):
        assert not c.parse(t), t


def test_risky_actions_ask_first():
    for t in ("close window", "shut down", "restart", "log out", "lock the screen"):
        assert c.parse(t)[0].ask, t


def test_he_ends_himself_and_never_the_laptop():
    for t in ("quit", "Octavius, quit.", "Quit now.", "Shut down Octavius.", "Close, Octavius", "Goodbye Octaviux", "exit", "terminate yourself", "Octavius, terminate yourself.", "turn yourself off", "please shut yourself down"):
        a = c.parse(after_name(t) or t)[0]
        assert (a.kind, a.arg) == ("control", "quit"), t
    for t in ("shut down", "Octavius, shut down"):
        a = c.parse(after_name(t) or t)[0]
        assert a.ask and a.arg != "quit"
    assert c.parse("stop")[0].arg == "cancel" and c.parse("quit youtube")[0].name == "Close Youtube"
    assert not c.every("i quit my job last year") and not c.every("the exit is on the left")


def test_his_name_and_polite_words():
    assert after_name("Hello, Octavios. Lunch Chrome for me.") == "launch chrome"     # heard from a real person
    assert after_name("Open files, Octaviux") == "open files"
    assert after_name("Hello Octavius") == "" and after_name("open files") is None
    assert after_name("Octavius, type hello please call me now") == "type hello please call me now"
    assert after_name("Octavius opened YouTube using Chrome.") == "open youtube using chrome"
    assert after_name("O tavious open YouTube using Firefox.") == "open youtube using firefox"


def test_closing_by_name():
    assert [a.name for a in c.parse("close wikipedia")] == ["Close Wikipedia"]
    assert c.parse("close the wikipedia tab")[0].name == "Close Wikipedia"
    assert c.parse("close tab")[0].name == "Close tab" and c.parse("close window")[0].ask


def test_own_words():
    """Needs the meaning model. Opposites must never be mixed up, and talk without his name does nothing."""
    d = Path(__file__).resolve().parent.parent / "models/meaning"
    if not (d / "model.onnx").exists():
        return
    from octaviux.meaning import Meaning
    m = Meaning(d, c)
    for t, w in (("move this window to the left side of the screen", ["Left half"]), ("put this on the right side of my screen", ["Right half"]),
                 ("could you make the sound louder", ["Volume up"]), ("get rid of the wikipedia tab", ["Close Wikipedia"]),
                 ("go to youtube and search for piano music", ["Search piano music"])):
        assert [a.name for a in m(t, True)] == w, (t, m(t, True))
    for t in ("she told me the music was too loud last night", "close the door behind you", "we watched a movie on netflix"):
        assert not m(t), t
    assert not m("can you open in the chrome browser", True)        # the site was not heard, so nothing else may run


def test_his_lines_are_16_bit():
    """paplay turns 24-bit FLAC into silence or loud static."""
    files = list((Path(__file__).resolve().parent.parent / "voice").glob("*.flac"))
    assert files
    for f in files:
        b = f.read_bytes()[:22]
        assert ((b[20] & 1) << 4 | b[21] >> 4) + 1 == 16, f.name


def test_far_off_talk_is_cut_from_the_front():
    from octaviux.voice import Voice
    v = Voice.__new__(Voice)
    rng = np.random.default_rng(0)
    room, you = [[rng.normal(0, a, 512).astype(np.float32) for _ in range(n)] for a, n in ((0.003, 60), (0.05, 30))]
    clip = room + you
    v.room = [True] * 200                                   # somebody in the room never stops talking
    assert 30 * 512 <= len(v.yours(clip, [v.near(b) for b in clip])) <= 40 * 512
    v.room = [False] * 200
    assert len(v.yours(you, [v.near(b) for b in you])) == 30 * 512


def test_windows_by_name():
    pick = lambda t: [a.name for a in c.every(t)]
    c.sq_places = [(k, q, v) for k, q, v in c.sq_places if k != "calculator"] + [("calculator", squash("calculator"), ("app", "Calculator", "calc"))]
    assert pick("maximize the calculator") == ["Open Calculator", "Maximize"] == pick("make the calculator bigger")
    assert pick("put the calculator on the left") == ["Open Calculator", "Left half"]
    assert pick("minimize everything") == ["Show desktop"] and pick("make this window bigger") == ["Maximize"]
    assert "Maximize" not in pick("make the text bigger")


def test_keys_code_and_buttons():
    kinds = lambda t: [a.kind for a in c.every(t)]
    assert c.parse("press control shift p")[0].arg == (C, S, e.KEY_P) and c.parse("press alt f4")[0].ask
    assert kinds("write a python function that opens files and closes them") == ["code"]
    assert kinds("write an email to my teacher and say i am sick") == ["text"] and kinds("write hello world") == ["type"]
    assert kinds("click sign in") == ["press"] == kinds("press the seven button") and kinds("click") == ["click"]
    assert c.parse("click delete account")[0].arg == "delete account" and c.parse("press the send button")[0].arg == "send"
    assert kinds("find budget on this page") == ["find"] and kinds("type hello and press enter") == ["type", "keys"]


def test_any_order_can_name_the_app():
    d = Commands({"google chrome": "google-chrome", "brave web browser": "brave-browser", "terminal": "org.gnome.Terminal", "text editor": "org.gnome.TextEditor"})
    def got(t): return [(a.name, a.on and a.on[2]) for a in d.every(t)]
    for t in ("open youtube on chrome", "open youtube in the chrome browser", "in google chrome open youtube", "use chrome to open youtube", "open chrome and go to youtube"):
        assert got(t) == [("Open Youtube", "google-chrome")], (t, got(t))
    assert got("open youtube and gmail in brave") == [("Open Youtube", "brave-browser"), ("Open Gmail", "brave-browser")]
    assert got("go to youtube on chrome and search for piano") == [("Search piano", "google-chrome")]
    for t, want in (("new tab in chrome", "New tab"), ("close youtube on chrome", "Close Youtube"), ("click sign in in chrome", "Click sign in"), ("find budget in chrome", "Find budget")):
        assert got(t) == [(want, "google-chrome")], (t, got(t))
    assert got("type hello in the text editor") == [("Type", "org.gnome.TextEditor")]
    for t in ("open youtube", "zoom in", "type i am on my way home", "write a python script in python"):
        assert [on for _, on in got(t)] == [None], (t, got(t))
    assert d.finished("open youtube") is None               # "... on chrome" may still come


def test_the_browser_you_use_comes_before_the_default():
    from octaviux import desk as K
    k = K.Desk.__new__(K.Desk)
    k.browsers, k.default, k.recent = {"google-chrome": "google chrome", "brave-browser": "brave web browser"}, "brave-browser", None
    chrome, brave, files = ({"id": a, "app": a, "title": t, "front": False} for a, t in (("Google Chrome", "New Tab"), ("Brave Web Browser", "Wikipedia"), ("Files", "Home")))
    look, K.look = K.look, lambda *a: wins
    try:
        wins = [files | {"front": True}]
        assert k.browser() == "brave-browser"
        assert k.browser(("app", "Google Chrome", "google-chrome")) == "google-chrome"
        assert k.browser() == "brave-browser"               # chrome is not open any more
        wins = [chrome | {"front": True}, brave]
        assert k.browser() == "google-chrome"
        wins = [chrome, brave, files | {"front": True}]
        assert k.browser() == "google-chrome"               # the last one used
        assert k.browser(site="wikipedia") == "brave-browser"       # it is open there already
    finally:
        K.look = look


def test_same_words_other_app():
    copy = c.parse("copy")[0].arg
    assert copy["terminal"] == [(C, S, e.KEY_C)] and copy[""] == [(C, e.KEY_C)]        # Ctrl+C would stop the program in a terminal
    assert family("gnome-terminal-server") == "terminal" and family("Brave Browser") == "web" and family("org.gnome.Nautilus") == "files"
    assert c.parse("stop the program")[0].arg == "quit"


def test_words_before_the_order_need_his_name():
    assert not c.every("i am done working open settings") and c.order("i am done working open settings and mute") == "open settings and mute"
    for t in ("she told me to open settings", "i said don't open settings"):
        assert c.order(t) == t


def test_a_plan_runs_whole_or_not_at_all():
    def run(steps):
        v, did = Voice.__new__(Voice), []
        v.cmd, v.log, v.reply = c, lambda *a: None, lambda k: None
        v.brain = type("B", (), {"on": True, "decide": lambda self, *a: (steps, "")})()
        v.desk, v.past = type("D", (), {"find": lambda self, name: None})(), []
        v.do = lambda a, *r: did.append((a.name, a.ask))
        v.plan(Action("plan", "Plan", "x"))
        return did
    assert [n for n, _ in run(["select all", "copy"])] == ["Select all", "Copy"]
    assert run(["press sign out / log out / account"]) == [("Click sign out", False)]
    assert run(["bash df -h"]) == [("Run df -h", False)] and run(["bash rm x", "copy"]) == [("Run rm x", True)]
    assert not run(["select all", "blorp the files"]) and not run(["quit"]) and not run([])
    assert run(["type hello", "press enter", "save"]) == [("Type", False), ("Enter", True)]     # it asks, and nothing runs after it


def test_commands_that_only_read_run_at_once_and_all_others_ask():
    from octaviux.shell import reads_only
    for t in ("df -h /", "ls -lh ~/Videos | sort -hr", "top -b -n 1 | head -20", "hostname -I", 'find ~ -name "*.pdf"', "du -sh $HOME 2>/dev/null"):
        assert reads_only(t), t
    for t in ("rm x", "ls; rm x", "ls && rm x", "ls\nrm x", "find . -delete", "find . -exec rm x +", "find . -{delete,x}", "find . $'-delete'", "sort -ro a b", "sort --output=a b",
              "echo a > b", "ls $(rm x)", "ls `rm x`", "ls | xargs rm", "A=1 rm x", "(rm x)", "cat x | sh", "gsettings set a b c", ""):
        assert not reads_only(t), t


def test_the_button_you_mean():
    from octaviux.pick import pick
    page = [[0, "button", "Download"], [1, "link", "Home"], [2, "button", "Download"], [3, "link", "Result: growing tomatoes at home"], [4, "box", ""], [5, "button", "Delete all"], [6, "button", "Download"]]
    for t, n in (("press the second download button", 2), ("the last download button", 6), ("click home", 1), ("open the one about growing tomatoes", 3), ("the search box", 4), ("the second link", 3),
                 ("press downlode", 0), ("print this page", None), ("the fourth download button", None), ("press delete all", 5), ("", None)):
        assert pick(t, page) == n, (t, pick(t, page))


def test_opposites_and_missing_numbers_are_never_guessed():
    from octaviux.pick import pick
    near = lambda texts: np.ones((len(texts), 1))            # a sentence model that finds everything alike
    one = lambda *names: [[i, "button", n] for i, n in enumerate(names)]
    for t, names in (("sign out", ["Sign in"]), ("sign in", ["Sign out"]), ("press follow", ["Unfollow"]), ("turn on subtitles", ["Turn off subtitles"]), ("press the sixth download button", ["Download"] * 5)):
        assert pick(t, one(*names), near) is None, t
    assert pick("sign in", one("Sign out", "Sign in"), near) == 1 and pick("press unfollow", one("Follow", "Unfollow"), near) == 1


def test_a_milder_word_never_presses_a_risky_button():
    v, asked, pressed = Voice.__new__(Voice), [], []
    v.mean, v.heard, v.spoke, v.brain = None, "", 0, type("B", (), {"on": False})()
    v.todo = voice.queue.Queue()
    v.desk = type("D", (), {"find": lambda self, *a: [5, "button", "Delete all"], "press": lambda self, i: pressed.append(i[2])})()
    v.do = lambda a, *r: asked.append((a.arg, a.ask))
    v.perform(Action("press", "Click clear", "clear"))
    v.perform(Action("press", "Click delete", "delete", ask=True))
    assert asked == [("Delete all", True)] * 2 and not pressed
    v.perform(Action("press", "Click Delete all", "Delete all", ask=True))
    assert pressed == ["Delete all"]


def test_general_questions_are_not_about_the_page():
    from octaviux.brain import WORLD
    assert all(WORLD.match(t) for t in ("what is a black hole", "who won the world cup", "how far is the moon"))
    assert not any(WORLD.match(t) for t in ("what did they send me", "how do i leave this", "show me the orders", "whatever you want"))


def test_typing_into_a_named_box():
    a = c.every("type hello world in the search box")
    assert len(a) == 1 and (a[0].kind, a[0].arg) == ("fill", ("hello world", "search box")) and c.every("type hello in the morning")[0].kind == "type"


def test_he_says_yes_less_often():
    r = Reply.__new__(Reply)
    r.files, r.p, r.last, r.at = {"done": ["/dev/null"], "sure": ["/dev/null"]}, None, None, {}
    said, voice.subprocess = [], type("S", (), {"Popen": lambda *a, **k: said.append(a) or None, "DEVNULL": -3})
    try:
        for k in ("done", "done", "sure", "sure"):
            r(k)
    finally:
        voice.subprocess = subprocess
    assert len(said) == 3


def test_every_phrase_has_an_action():
    assert all(c.exact(p) for p in c.phrases() + ANSWERS + NAMES)


def test_every_undo_exists():
    known = {a.name for a in c.fixed.values()}
    assert not [k for k in REVERSE if k not in known], [k for k in REVERSE if k not in known]
    assert not [k for k in REVERSE.values() if k not in known], [k for k in REVERSE.values() if k not in known]


for name, f in list(globals().items()):
    if name.startswith("test_"):
        f()
        print("pass ", name[5:].replace("_", " "))
