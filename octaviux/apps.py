"""What each kind of app can do, as data. A phrase means the right keys for the app in front, so "copy"
in a terminal does not stop the running program."""
import re

from .device import e

C, A, S, M = e.KEY_LEFTCTRL, e.KEY_LEFTALT, e.KEY_LEFTSHIFT, e.KEY_LEFTMETA

# Which family the app in front belongs to, by its name.
FAMILY = [("terminal", re.compile(r"terminal|konsole|xterm|kitty|alacritty|ptyxis|console", re.I)),
          ("code", re.compile(r"\bcode\b|vscod|cursor|codium", re.I)),
          ("web", re.compile(r"brave|chrom|firefox|edge|vivaldi|opera", re.I)),
          ("files", re.compile(r"nautilus|files", re.I)),
          ("text", re.compile(r"text-?editor|gedit|writer|soffice|libreoffice|notepad|obsidian", re.I))]

# phrases: (name, {family: keys}). "" is every other app. Without "" it only works in the named ones.
# Keys: a tuple is pressed together, a text is typed, a number waits that many seconds.
IN_APP = {
    "copy|copy that": ("Copy", {"": [(C, e.KEY_C)], "terminal": [(C, S, e.KEY_C)]}),
    "paste|paste it": ("Paste", {"": [(C, e.KEY_V)], "terminal": [(C, S, e.KEY_V)]}),
    "new tab|open new tab|open a new tab": ("New tab", {"": [(C, e.KEY_T)], "terminal": [(C, S, e.KEY_T)], "code": [(C, e.KEY_N)]}),
    "close tab|close this tab": ("Close tab", {"": [(C, e.KEY_W)], "terminal": [(C, S, e.KEY_W)]}),
    "new window": ("New window", {"": [(C, e.KEY_N)], "terminal": [(C, S, e.KEY_N)], "code": [(C, S, e.KEY_N)]}),
    # text, anywhere
    "select this line|select the line": ("Select the line", {"": [(e.KEY_HOME,), (S, e.KEY_END)]}),
    "delete this line|delete the line": ("Delete the line", {"": [(e.KEY_HOME,), (S, e.KEY_END), (e.KEY_BACKSPACE,)], "code": [(C, S, e.KEY_K)], "terminal": [(C, e.KEY_U)]}),
    "delete the last word|delete last word|delete word": ("Delete the last word", {"": [(C, e.KEY_BACKSPACE)], "terminal": [(C, e.KEY_W)]}),
    "delete everything|clear all the text": ("!Delete everything", {"": [(C, e.KEY_A), (e.KEY_BACKSPACE,)]}),
    "new line": ("New line", {"": [(e.KEY_ENTER,)]}), "new paragraph": ("New paragraph", {"": [(e.KEY_ENTER,), (e.KEY_ENTER,)]}),
    "start of the line|go to the start of the line": ("Start of the line", {"": [(e.KEY_HOME,)]}),
    "end of the line|go to the end of the line": ("End of the line", {"": [(e.KEY_END,)]}),
    "make it bold|bold text": ("Bold", {"": [(C, e.KEY_B)]}), "make it italic|italic text": ("Italic", {"": [(C, e.KEY_I)]}),
    "underline it": ("Underline", {"": [(C, e.KEY_U)]}), "print this page|print this": ("Print", {"": [(C, e.KEY_P)]}),
    # browser
    "bookmark this page|bookmark this": ("Bookmark", {"web": [(C, e.KEY_D), 0.4, (e.KEY_ENTER,)]}),
    "show history|open history": ("History", {"web": [(C, e.KEY_H)]}), "show downloads": ("Downloads list", {"web": [(C, e.KEY_J)]}),
    "private window|incognito window|new private window": ("Private window", {"web": [(C, S, e.KEY_N)]}),
    "address bar|go to the address bar": ("Address bar", {"web": [(C, e.KEY_L)]}),
    "developer tools|inspect the page": ("Developer tools", {"web": [(e.KEY_F12,)]}),
    "first tab": ("First tab", {"web": [(C, e.KEY_1)]}), "second tab": ("Second tab", {"web": [(C, e.KEY_2)]}),
    "third tab": ("Third tab", {"web": [(C, e.KEY_3)]}), "rightmost tab": ("Last tab", {"web": [(C, e.KEY_9)]}),
    # VS Code
    "run the code|run this code|run the program|run this file": ("Run the code", {"code": [(C, e.KEY_F5)]}),
    "format the code|format this file|clean up the code": ("Format", {"code": [(C, S, e.KEY_I)]}),
    "comment this line|comment this out|uncomment this": ("Comment", {"code": [(C, e.KEY_SLASH)]}),
    "open the terminal here|show the terminal|toggle terminal": ("Terminal panel", {"code": [(C, e.KEY_GRAVE)]}),
    "go to definition": ("Definition", {"code": [(e.KEY_F12,)]}), "toggle sidebar|hide the sidebar|show the sidebar": ("Sidebar", {"code": [(C, e.KEY_B)]}),
    "split the editor": ("Split", {"code": [(C, e.KEY_BACKSLASH)]}), "rename this|rename it": ("Rename", {"code": [(e.KEY_F2,)], "files": [(e.KEY_F2,)]}),
    # files
    "new folder|make a new folder|create a folder": ("New folder", {"files": [(C, S, e.KEY_N)]}),
    "show hidden files|hide hidden files": ("Hidden files", {"files": [(C, e.KEY_H)]}), "parent folder|go up one folder": ("Folder above", {"files": [(A, e.KEY_UP)]}),
    "show properties": ("Properties", {"files": [(A, e.KEY_ENTER)]}), "move to trash|delete this file": ("!Move to trash", {"files": [(e.KEY_DELETE,)]}),
    # terminal
    "clear the terminal|clear terminal": ("Clear", {"terminal": [(C, e.KEY_L)]}), "stop the command|cancel the command": ("Stop the command", {"terminal": [(C, e.KEY_C)]}),
}

KEY = {"control": C, "ctrl": C, "alt": A, "shift": S, "super": M, "windows": M, "enter": e.KEY_ENTER, "return": e.KEY_ENTER, "escape": e.KEY_ESC, "tab": e.KEY_TAB,
       "space": e.KEY_SPACE, "backspace": e.KEY_BACKSPACE, "delete": e.KEY_DELETE, "home": e.KEY_HOME, "end": e.KEY_END, "up": e.KEY_UP, "down": e.KEY_DOWN,
       "left": e.KEY_LEFT, "right": e.KEY_RIGHT, "page up": e.KEY_PAGEUP, "page down": e.KEY_PAGEDOWN, "comma": e.KEY_COMMA, "period": e.KEY_DOT, "dot": e.KEY_DOT,
       "slash": e.KEY_SLASH, "minus": e.KEY_MINUS, "plus": e.KEY_EQUAL, "equals": e.KEY_EQUAL}
KEY |= {c: getattr(e, "KEY_" + c.upper()) for c in "abcdefghijklmnopqrstuvwxyz0123456789"} | {f"f{i}": getattr(e, f"KEY_F{i}") for i in range(1, 13)}
KEY |= dict(zip(("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"), [KEY[c] for c in "0123456789"]))
HELD = (C, A, S, M)


def family(app):
    return next((n for n, r in FAMILY if r.search(app or "")), "")


def keys(words):
    """"control shift p" -> the keys, or None when a word is not a key. One normal key at the end, any held keys before it."""
    words = re.sub(r"\b(?:c\w{0,3}t?r\w{0,2}ol|ct?rl)\b", "control", words)      # the ways the speech model writes it
    out, w = [], re.sub(r"\b(?:key|plus|and|the|arrow)\b", " ", words).split()
    while w:
        two = " ".join(w[:2])
        n = 2 if two in KEY else 1
        k = KEY.get(two if n == 2 else w[0])
        if k is None:
            return None
        out.append(k)
        w = w[n:]
    return tuple(out) if out and out[-1] not in HELD[:3] and all(k in HELD for k in out[:-1]) else None
