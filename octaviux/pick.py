"""Finds the control you mean among the names on the screen. No language model reads the list: words are compared
with words, and only when none match, meaning with meaning (the same small sentence model as in meaning.py)."""
import difflib
import re

ORDER = {w: i for i, ws in enumerate(("first 1st top", "second 2nd", "third 3rd", "fourth 4th", "fifth 5th", "sixth 6th", "seventh 7th", "eighth 8th", "ninth 9th", "tenth 10th")) for w in ws.split()} | {"last": -1, "bottom": -1}
KIND = {"button": "button", "link": "link", "tab": "tab", "box": "box", "field": "box", "bar": "box", "input": "box", "checkbox": "check", "option": "check", "switch": "check",
        "menu": "menu", "item": "item", "icon": "", "one": "", "result": "", "file": "", "folder": "", "video": "", "picture": ""}
LEAD = re.compile(r"^(?:(?:please|can you|could you|i want to|i want you to|just|now)\s+)*(?:click|press|tap|choose|select|tick|untick|open|go to|take me to|show me|show|hit|push|play|use|focus)\b(?: on)?\s*")
ABOUT = re.compile(r"^(?:the |a |that )?(?:one|result|link|video|page|article|story|song|post) (?:about|called|named|on|for|with|that says) ")
SMALL = {"the", "a", "an", "to", "of", "on", "in", "for", "my", "me", "this", "that", "about", "with", "and", "at", "it", "is", "please", "called", "named", "says", "one"}
OPPOSITE = [set(p.split()) for p in ("in out", "on off", "up down", "left right", "next previous", "next back", "show hide", "open close", "add remove", "add delete", "start stop", "start end", "play pause",
            "accept decline", "accept reject", "allow block", "allow deny", "enable disable", "yes no", "bigger smaller", "more less", "first last", "expand collapse", "lock unlock", "buy sell", "create delete",
            "new delete", "save discard", "keep delete", "login logout", "send cancel", "send receive")]
LIKE, AHEAD = 0.60, 0.08                                     # how near in meaning, and how far ahead of the next one


def words(s):
    return re.findall(r"\w+", s.lower().replace("'", ""))


def against(a, b):
    """Opposite words, such as "sign in" and "sign out". They look alike to a sentence model, so a rule keeps them apart."""
    return any((p & a) and (p & b) and not (p & a & b) for p in OPPOSITE) or any(x in (f"un{y}", f"dis{y}") or y in (f"un{x}", f"dis{x}") for x in a - b for y in b - a)


def alike(want, name):
    """1.0 for the same words, 0 for nothing in common."""
    b, a = words(name), [w for w in want if w not in SMALL] or want
    if not a or not b or against(set(want), set(b)):
        return 0.0
    if want == b:
        return 1.0
    if len(want) > 1 and f" {' '.join(want)} " in f" {' '.join(b)} ":
        return 0.97
    if a == b or "".join(a) == "".join(b):
        return 0.96
    if b[:len(a)] == a:
        return 0.95
    hit = sum(max((1.0 if x == y else r if len(x) > 3 and (r := difflib.SequenceMatcher(None, x, y).ratio()) >= 0.8 else 0.0 for y in b), default=0) for x in a) / len(a)
    return 0.9 * hit - 0.02 * min(len(b) - len(a), 5) if hit > 0.6 else 0.0


def counted(order):
    """"The sixth download button" means that one or none, so nothing may be guessed for it."""
    return any(w in ORDER for w in words(order))


def pick(order, items, vectors=None):
    """items: [[number, kind, name]]. Returns the number of the one you mean, or None."""
    w = words(ABOUT.sub("", LEAD.sub("", order.lower().strip())))
    nth = next((ORDER[x] for x in w if x in ORDER), None)
    kind = next((KIND[x] for x in w[-1:] if x in KIND), "")
    rows = [r for r in items if not kind or r[1] == kind] or items
    # Every reading of the words, the fullest first: a name can contain "first" or "button" itself.
    for want in (w, w[:-1] if w and w[-1] in KIND else w, [x for x in w if x not in ORDER], [x for x in w if x not in ORDER and x not in KIND]):
        if not [x for x in want if x not in SMALL]:
            continue
        s = [(alike(want, r[2]), r[0]) for r in rows]
        top = max(s, default=(0, 0))[0]
        if top >= 0.62:
            same = [n for v, n in s if v >= top - (0.12 if nth is not None else 0)]
            if nth is None or nth < len(same):
                return same[nth or 0]
    if nth is not None and kind and nth < len(rows) and not [x for x in w if x not in ORDER and x not in KIND and x not in SMALL]:
        return rows[nth][0]                                  # "the third link"
    if kind and len(rows) == 1 and rows[0][1] == kind:
        return rows[0][0]                                    # "the search box" when there is one box and it has no name
    if not vectors or not w or counted(order):
        return None
    first = {}
    for r in rows:
        if r[2] and not against(set(w), set(words(r[2]))):
            first.setdefault(r[2], r)
    names = list(first)
    v = vectors([" ".join(w), *names])
    near = v[1:] @ v[0]
    best = sorted(zip(near.tolist(), names), reverse=True)[:2]
    if best and best[0][0] >= LIKE and (len(best) < 2 or best[0][0] - best[1][0] >= AHEAD):
        return first[best[0][1]][0]
    return None
