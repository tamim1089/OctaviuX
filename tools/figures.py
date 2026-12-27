"""Draws the README figures from docs/fig/data.npz (recorded outputs of the shipped models), tests/shapes.npz
(hands seen by the tracker) and the real Pointer. Needs matplotlib: python3 tools/figures.py"""
import sys
import tomllib
from pathlib import Path

import matplotlib
matplotlib.use("svg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.patches import Circle, Rectangle

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from octaviux.pointer import Pointer, precision_gain

OUT, INK, BLUE, RED = ROOT / "docs/fig", "#111111", "#00629b", "#c4381a"
D, HAND = np.load(OUT / "data.npz"), np.load(ROOT / "tests/shapes.npz")
CFG = tomllib.loads((ROOT / "config.toml").read_text())
MAP = LinearSegmentedColormap.from_list("ink", ["#ffffff", "#b9d5e6", "#4a93bd", BLUE, "#05293f"])
plt.rcParams.update({"font.family": "STIXGeneral", "mathtext.fontset": "stix", "font.size": 11, "axes.linewidth": 0.7,
                     "text.color": INK, "axes.labelcolor": INK, "axes.edgecolor": INK, "xtick.color": INK, "ytick.color": INK,
                     "xtick.direction": "in", "ytick.direction": "in", "xtick.top": True, "ytick.right": True,
                     "legend.frameon": False, "svg.hashsalt": "octaviux"})
BONES = [(0, 1, 2, 3, 4), (0, 5, 6, 7, 8), (5, 9, 10, 11, 12), (9, 13, 14, 15, 16), (13, 17, 18, 19, 20), (0, 17)]


def save(f, name):
    f.savefig(OUT / name, facecolor="white", metadata={"Date": None})
    plt.close(f)


def tag(ax, letter, text, y=-0.3):
    ax.text(0.5, y, f"({letter}) {text}", transform=ax.transAxes, ha="center", va="top", size=11.5)


def hand(ax, name, up=(), lw=1.6, dots=9):
    p = HAND[name + "_p"].copy()
    p = (p - p[0]) / np.linalg.norm(p[9] - p[0]) * [1, -1]
    for b in BONES:
        on = b[-1] in up
        ax.plot(*p[list(b)].T, color=RED if on else INK, lw=lw, solid_joinstyle="round", zorder=2)
    ax.scatter(*p.T, s=dots, fc="white", ec=INK, lw=0.8, zorder=3)
    ax.set_aspect("equal")
    ax.axis("off")
    return p


def reach(cfg, seed=3, t0=1.2, T=0.79, dt=0.004, end=2.6):
    """The shipped cursor on a 600 px minimum-jerk reach (Flash and Hogan 1985), seen 38 ms late every 32 ms."""
    def x(t):
        u = np.clip((t - t0) / T, 0, 1)
        return 600 + 600 * (10 * u ** 3 - 15 * u ** 4 + 6 * u ** 5)
    ts, r, p, q, n, k, out = np.arange(0, end, dt), np.random.default_rng(seed), Pointer(cfg, (1920, 1080)), 960.0, 0.0, 0, []
    for t in ts:
        while k * .032 + .038 <= t:
            n = .3 * n + r.normal(0, 3.9) * .95
            p.feed(x(k * .032 + .012) + n, 540, k * .032)
            k += 1
        q += (1 - np.exp(-dt / cfg["glide"])) * (p.at(t)[0] - q)
        out.append(q)
    out = np.array(out)
    return ts - t0, x(ts) - 600, out - np.median(out[(ts > .5) & (ts < 1.1)])


FREE = CFG["pointer"] | {"slow_gain": 1.0}                  # gain 1: shows the filter alone
RAW = FREE | {"mincut": 1e3, "beta": 0, "lead": 0, "glide": 1e-4}
EURO = FREE | {"mincut": 1.0, "beta": .007, "lead": 0, "glide": 1e-4}


# ---- Fig. 1: the system, every stage drawn with its own data ----------------
def system():
    f = plt.figure(figsize=(6.4, 8.3))
    bg = f.add_axes([0, 0, 1, 1])
    bg.set(xlim=(0, 6.4), ylim=(0, 8.3))
    bg.axis("off")
    W, H, top, step = 2.85, 0.92, 6.75, 1.2
    arrow = dict(arrowstyle="-|>", color=INK, lw=1, shrinkA=0, shrinkB=0, mutation_scale=10)

    def thumb(x, y):
        a = f.add_axes([(x + W - 1.13) / 6.4, (y + 0.09) / 8.3, 1.04 / 6.4, (H - 0.18) / 8.3])
        a.axis("off")
        return a

    def stage(x, i, title, text, out):
        y = top - i * step
        bg.add_patch(Rectangle((x, y), W, H, fc="white", ec=INK, lw=0.9))
        bg.text(x + 0.1, y + H - 0.09, title, va="top", size=12, weight="bold")
        bg.text(x + 0.1, y + H - 0.33, text, va="top", size=10.3, linespacing=1.15)
        bg.annotate("", (x + W / 2, y - step + H), (x + W / 2, y), arrowprops=arrow)
        bg.text(x + W / 2 + 0.09, y - (step - H) / 2, out, va="center", size=10.8)
        return thumb(x, y)

    L, R = 0.12, 3.43
    bg.text(L + W / 2, 8.02, "VOICE", ha="center", size=13)
    bg.text(R + W / 2, 8.02, "HANDS", ha="center", size=13)
    w, t = D["wave"], np.linspace(0, 1, len(D["wave"]))
    a = stage(L, 0, "Microphones", "echo cancelled,\n80 Hz high-pass,\nmean of $M$ live ones", "$y(t)$, 16 kHz")
    a.plot(t, w, color=INK, lw=0.4)
    a = stage(L, 1, "Speech detector", "finds the start and\nthe end of a sentence", "one clip")
    a.axvspan(0.13, 0.93, color=BLUE, alpha=.2, lw=0)
    a.plot(t, w, color=INK, lw=0.4)
    a = stage(L, 2, "Acoustic model", "110 M parameters,\n27 ms per clip", r"$\ell_t(k)$, 12.5 Hz")
    a.imshow(D["mel"], aspect="auto", origin="lower", cmap=MAP, vmin=-1.6, vmax=2.4)
    a = stage(L, 3, "Phrase tree", "scores 1,663 phrases\nin 7.5 ms", "$g(w)$")
    rng = np.random.default_rng(4)
    level = [(0, 0.5)]
    for d in range(1, 6):
        new = []
        for x0, y0 in level:
            for s in ((-1, 1) if d < 5 else (0,)):
                p = (d, y0 + s * 0.27 / 2 ** (d - 1))
                best = abs(p[1] - [.5, .77, .635, .7025, .66875, .66875][d]) < .001
                if best or d < 3 or rng.random() < 0.75:
                    a.plot((x0, p[0]), (y0, p[1]), color=RED if best else INK, lw=1.8 if best else 0.6, zorder=3 if best else 2)
                    new.append(p)
        level = new
    a = stage(L, 4, "Decision", "act, ask or ignore", "action")
    n = np.linspace(3, 24, 50)
    s = D["spoken"]
    a.scatter(s[:, 0], np.maximum(s[:, 1], -60), s=2.5, color=np.where(s[:, 2] > 0, BLUE, INK), lw=0)
    a.plot(n, np.maximum(-14, -2 - 1.2 * n), color=RED, lw=1)
    a.axhline(-26, color=RED, lw=1, ls=(0, (3, 2)))
    a = stage(L, 5, "Action queue", "in order, clicks go\nwhere you pointed", "keys, clicks")
    a.set(xlim=(0, 4.2), ylim=(0, 1))
    for i in range(4):
        a.add_patch(Rectangle((i + .15, .3), .8, .4, fc=RED if i == 3 else "white", ec=INK, lw=0.8))

    a = stage(R, 0, "Camera", "1280 × 720 px,\n30 pictures a second", "$I_t$")
    p = hand(a, "point", lw=0.8, dots=2)
    a.add_patch(Rectangle((-2.1, -.5), 4.2, 2.6, fc="none", ec=INK, lw=0.9))
    a.set(xlim=(-2.2, 2.2), ylim=(-.6, 2.2))
    a = stage(R, 1, "Palm detector", "runs only while\na hand is missing", "crop box")
    p = hand(a, "point", lw=0.8, dots=2)
    c = p[[0, 5, 9, 13, 17]].mean(0)
    a.add_patch(Rectangle(c - .62, 1.24, 1.24, fc="none", ec=RED, lw=1.3))
    a.set(xlim=(-2.2, 2.2), ylim=(-.6, 2.2))
    a = stage(R, 2, "Landmark model", "21 points, 4.4 ms\nfor one hand,\n8.9 ms for two", r"$p_0,\ldots,p_{20}$")
    hand(a, "open", lw=0.9, dots=5)
    a = stage(R, 3, "Shape", "finger count,\ntap gap $d$", "count, $d$")
    h = HAND["two_w"]
    ratio = [np.linalg.norm(h[k + 3] - h[0]) / np.linalg.norm(h[k] - h[0]) for k in (5, 9, 13, 17)]
    a.bar(range(4), ratio, width=.6, color=[RED if v > 1.25 else "white" for v in ratio], ec=INK, lw=0.8)
    a.axhline(1.25, color=INK, lw=0.9, ls=(0, (3, 2)))
    a = stage(R, 4, "Gesture", "count picks the\naction, motion\ndoes it", "motion")
    hand(a, "two", up=(8, 12), lw=0.9, dots=3)
    a.annotate("", (1.45, 1.75), (1.45, 0.1), arrowprops=dict(arrowstyle="<|-|>", color=RED, lw=1.3, mutation_scale=9))
    a.set(xlim=(-1.5, 1.9), ylim=(-.2, 2.1))
    a = stage(R, 5, "Cursor", "125 updates a second,\nkeeps the last 2 s", "$c(t)$")
    u = np.linspace(0, 1, 26)
    a.scatter(u, u ** 2 * .7 + .12 * np.sin(5 * u), s=np.linspace(1, 16, 26), color=BLUE, lw=0)
    a.scatter([u[17]], [u[17] ** 2 * .7 + .12 * np.sin(5 * u[17])], s=46, fc="none", ec=RED, lw=1.4)
    y = top - 5 * step + 0.2
    bg.annotate("", (L + W, y), (R, y), arrowprops={**arrow, "color": RED, "lw": 1.6})
    bg.add_patch(Rectangle((L, 0.08), R + W - L, 0.39, fc="white", ec=INK, lw=0.9))
    bg.text((L + R + W) / 2, 0.275, "Virtual mouse and keyboard (/dev/uinput), works on Wayland", ha="center", va="center", size=11.5)
    save(f, "system.svg")


# ---- Fig. 2: one sentence, step by step -------------------------------------
def recognition():
    f, ax = plt.subplots(4, 1, figsize=(6.4, 8.2), height_ratios=(0.7, 1.2, 1.8, 2.4), sharex=True)
    f.subplots_adjust(0.135, 0.075, 0.975, 0.995, hspace=0.36)
    sec = len(D["wave"]) / 4000
    tr = (np.arange(len(D["path"])) + .5) * .08
    ax[0].plot(np.linspace(0, sec, len(D["wave"])), D["wave"] / np.abs(D["wave"]).max(), color=INK, lw=0.5)
    ax[0].set(ylabel="$y(t)$", yticks=(-1, 0, 1), ylim=(-1.15, 1.15))
    ax[1].imshow(D["mel"], aspect="auto", origin="lower", cmap=MAP, vmin=-1.6, vmax=2.6, extent=(0, sec, 0, 80), interpolation="nearest")
    ax[1].set(ylabel="mel band")
    P = D["post"].astype(float)
    ax[2].imshow(P, aspect="auto", cmap=MAP, vmin=0, vmax=1, extent=(0, len(tr) * .08, len(P) - .5, -.5), interpolation="nearest")
    ax[2].plot(tr, D["path"], color=RED, lw=1.3, marker="o", ms=4, mfc="white", mec=RED)
    ax[2].set(yticks=range(len(P)), yticklabels=[s.replace("▁", "_") for s in D["pieces"]], ylabel="word piece $k$")
    ax[2].tick_params(length=0, axis="y")
    look = [(RED, 2.4, "-"), (BLUE, 1.8, "-"), (INK, 1.2, "-"), (INK, 1.2, (0, (5, 2))), (INK, 1.2, (0, (1, 1.5)))]
    for i, (c, lw, ls) in enumerate(look):
        g = D["race"][:, i]
        ax[3].plot(tr[g > -98], g[g > -98], color=c, lw=lw, ls=ls, label="“" + str(D["names"][i]) + "”")
    ax[3].axhspan(-14, 3, color=RED, alpha=.1, lw=0)
    ax[3].text(0.03, -5.5, "act", color=RED, size=12, style="italic")
    ax[3].axhline(-26, color=RED, lw=0.8, ls=(0, (3, 2)))
    ax[3].set(ylim=(-108, 3), xlim=(0, sec), ylabel="gap $g_t(w)$", xlabel="time (s)")
    ax[3].legend(loc="lower left", fontsize=10.5, handlelength=2.2, labelspacing=.2, borderaxespad=.2)
    ax[3].annotate("“documents” fits\nuntil “viewer” starts", (.86, -5.2), (.02, -48), size=10.5, color=BLUE,
                   arrowprops=dict(arrowstyle="-", color=BLUE, lw=0.8))
    for a, l, t, y in zip(ax, "abcd", ("sound after the microphone stage", "log-mel spectrum, model input",
                                       "piece probability and best path. Read as text it says “Op document viewer”",
                                       "five of the 1,663 phrases competing"), (-.1, -.06, -.04, -.2)):
        tag(a, l, t, y)
    save(f, "recognition.svg")


# ---- Fig. 3: the decision plane ----------------------------------------------
def decision():
    f, (a, b) = plt.subplots(1, 2, figsize=(6.4, 4.4), width_ratios=(3.6, 1), sharey=True)
    f.subplots_adjust(0.105, 0.125, 0.985, 0.98, wspace=0.05)
    s, n, x = D["spoken"], np.linspace(3, 25, 300), np.random.default_rng(0)
    cmd, talk = s[s[:, 2] > 0], s[s[:, 2] == 0]
    act = np.maximum(-14, -2 - 1.2 * n)
    a.fill_between(n, act, 3, color=RED, alpha=.12, lw=0)
    a.fill_between(n, -26, act, color=BLUE, alpha=.1, lw=0)
    a.plot(n, act, color=RED, lw=1.5)
    a.axhline(-26, color=RED, lw=1.2, ls=(0, (4, 2)))
    a.scatter(cmd[:, 0] + x.uniform(-.28, .28, len(cmd)), cmd[:, 1], s=17, color=BLUE, alpha=.75, lw=0, label="command (153)")
    a.scatter(talk[:, 0] + x.uniform(-.28, .28, len(talk)), np.maximum(talk[:, 1], -98), s=22, marker="x", color=INK, lw=1, label="ordinary sentence (40)")
    a.text(24.5, -8.3, "act", ha="right", size=13, style="italic")
    a.text(24.5, -21.5, "ask", ha="right", size=13, style="italic")
    a.text(24.5, -33, "ignore", ha="right", size=13, style="italic")
    a.annotate(r"$g=\max(-14,\,-2-1.2L)$", (7.4, -21.5), size=12)
    a.text(17.4, -32, "$g=-26$", size=12)
    a.legend(loc="lower right", fontsize=11, handletextpad=.2)
    a.set(xlim=(3, 25), xticks=(5, 10, 15, 20), ylim=(-100, 3), xlabel="phrase length $L$ (characters)", ylabel="best gap $g_1$")
    bins = np.arange(-100, 4, 4)
    b.hist(np.maximum(talk[:, 1], -98), bins, orientation="horizontal", color="#bbbbbb", ec=INK, lw=.5, weights=np.full(len(talk), 100 / len(talk)))
    b.hist(cmd[:, 1], bins, orientation="horizontal", color=BLUE, ec=INK, lw=.5, weights=np.full(len(cmd), 100 / len(cmd)))
    b.axhline(-26, color=RED, lw=1.2, ls=(0, (4, 2)))
    b.set(xlabel="share (%)", xlim=(0, 95), xticks=(0, 40, 80))
    save(f, "decision.svg")


# ---- Fig. 4: what a hand is measured by --------------------------------------
def shape():
    f = plt.figure(figsize=(6.4, 5.9))
    for i, (name, up, title) in enumerate((("point", (8,), "one finger"), ("two", (8, 12), "two fingers"), ("open", (4, 8, 12, 16, 20), "open hand"))):
        a = f.add_axes([0.02 + i * .325, 0.55, 0.31, 0.44])
        p, w = hand(a, name, up), HAND[name + "_w"]
        folded = []
        for t, k in ((8, 5), (12, 9), (16, 13), (20, 17)):
            r = np.linalg.norm(w[t] - w[0]) / np.linalg.norm(w[k] - w[0])
            if r > 1.25:
                a.annotate(f"{r:.2f}", p[t], (0, 7), textcoords="offset points", ha="center", size=12, color=RED, weight="bold")
            else:
                folded.append(r)
        if i == 0:
            a.plot(*p[[4, 8]].T, color=BLUE, lw=1.3, ls=(0, (3, 2)))
            a.annotate("$d$", (p[4] + p[8]) / 2, (-13, 0), textcoords="offset points", color=BLUE, size=14)
        if i == 2:
            a.annotate("", p[9], p[0], arrowprops=dict(arrowstyle="<|-|>", color=BLUE, lw=1.3, mutation_scale=9), zorder=6)
            a.annotate("palm", (p[0] + p[9]) / 2, (24, -17), textcoords="offset points", color=BLUE, size=12.5)
        a.margins(.12)
        f.text(0.175 + i * .325, 0.545, f"({'abc'[i]}) {title}" + (f"\nfolded: {min(folded):.2f} to {max(folded):.2f}" if folded else ""),
               ha="center", va="top", size=11.5, linespacing=1.3)
    a = f.add_axes([0.105, 0.135, 0.87, 0.29])
    g, t, r = CFG["gesture"], np.arange(0, 1.2, 1 / 30), np.random.default_rng(12)
    d = 0.75 - 0.5 * (1 / (1 + np.exp(-(t - .35) * 26)) - 1 / (1 + np.exp(-(t - .85) * 26))) + r.normal(0, .028, len(t))
    down, one, edges, single = False, False, [], 0
    for ti, v in zip(t, d):
        new = v < g["close"] if not down else v <= g["open"]
        if new != down:
            edges.append(ti)
        down = new
        single += (v < g["close"]) and not one
        one = v < g["close"]
    a.axvspan(edges[0], edges[1], color=RED, alpha=.13, lw=0)
    a.plot(t, d, color=INK, lw=1.1, marker="o", ms=3.5, mfc="white")
    for v, s in ((g["close"], "press, $d<0.26$"), (g["open"], "release, $d>0.42$")):
        a.axhline(v, color=RED, lw=1, ls=(0, (4, 2)))
        a.text(0.01, v + .015, s, size=11)
    a.text((edges[0] + edges[1]) / 2, .62, f"button down\n1 click. With only the lower\nline it would be {single}", ha="center", va="center", size=11)
    a.set(xlim=(0, 1.17), ylim=(.12, .86), xlabel="time (s)", ylabel="tap gap $d$ (palms)")
    tag(a, "d", "a tap with a shaky finger (simulated), one dot per picture", -.27)
    save(f, "shape.svg")


# ---- Fig. 6: the head ---------------------------------------------------------
OVAL = [10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400, 377, 152, 148, 176, 149, 150, 136,
        172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109, 10]
PARTS = [[263, 249, 390, 373, 374, 380, 381, 382, 362, 398, 384, 385, 386, 387, 388, 466, 263],
         [33, 7, 163, 144, 145, 153, 154, 155, 133, 173, 157, 158, 159, 160, 161, 246, 33], [70, 63, 105, 66, 107], [300, 293, 334, 296, 336]]
NOSE, NOSTRILS = [168, 6, 197, 195, 5, 4], [98, 97, 2, 326, 327]
LIPS = [[61, 146, 91, 181, 84, 17, 314, 405, 321, 375, 291, 409, 270, 269, 267, 0, 37, 39, 40, 185, 61],
        [78, 95, 88, 178, 87, 14, 317, 402, 318, 324, 308, 415, 310, 311, 312, 13, 82, 81, 80, 191, 78]]


def face(ax, turn=0, tilt=0, mouth=0.0):
    """Google's average 3D face, seen as in a mirror. mouth: gap of the lips in eye widths."""
    p, t, r = D["face"].astype(float), np.radians(turn), np.radians(-tilt)
    drop = np.zeros(len(p))
    drop[LIPS[0][1:10] + LIPS[1][1:10]] = 1
    drop[OVAL] = np.clip((-1 - p[OVAL, 1]) / 7, 0, 1)
    p[:, 1] -= mouth * 8.9 * drop
    p = np.c_[p[:, 0] * np.cos(t) + p[:, 2] * np.sin(t), p[:, 1]] - [0, -9]                    # turns about the neck
    p = p @ np.array([[np.cos(r), np.sin(r)], [-np.sin(r), np.cos(r)]]) + [0, -9]
    for part in [OVAL, NOSTRILS] + PARTS:
        ax.plot(*p[part].T, color=INK, lw=1.3, solid_joinstyle="round")
    for part, on in [(NOSE, turn)] + [(x, mouth) for x in LIPS]:
        ax.plot(*p[part].T, color=RED if on else INK, lw=2 if on else 1.3, solid_joinstyle="round")
    ax.set(xlim=(-10.7, 10.7), ylim=(-13.5, 10), aspect="equal")
    ax.axis("off")
    return p


def head():
    f, h = plt.figure(figsize=(6.4, 4.7)), CFG["head"]
    for i, (k, title) in enumerate(((dict(turn=12), "turn\nmove the cursor"), (dict(mouth=.36), "open and close\nclick"),
                                    (dict(turn=12, mouth=.36), "open and turn\ndrag"), (dict(tilt=14), "tilt\nscroll"))):
        a = f.add_axes([.002 + i * .249, .52, .249, .47])
        p = face(a, **k)
        if "turn" in k:
            a.annotate("", p[4] + [7.4, 0], p[4] + [1.2, 0], arrowprops=dict(arrowstyle="-|>", color=BLUE, lw=1.5, mutation_scale=11))
        if "tilt" in k:
            a.annotate("", (9.6, 4.6), (4.6, 9.6), arrowprops=dict(arrowstyle="-|>", color=BLUE, lw=1.5, mutation_scale=11, connectionstyle="arc3,rad=-.25"))
        f.text(.125 + i * .25, .5, f"({'abcd'[i]}) {title}", ha="center", va="top", size=11.5, linespacing=1.25)
    a = f.add_axes([.105, .155, .87, .225])
    y = D["talk"]
    a.plot(np.arange(len(y)) * 1001 / 30000, y, color=INK, lw=.7)
    for v, s in ((h["mouth_open"], "press"), (h["mouth_shut"], "release")):
        a.axhline(v, color=RED, lw=1, ls=(0, (4, 2)))
        a.text(54.8, v + .006, s, size=11, ha="right")
    a.set(xlim=(0, 55), ylim=(0, .36), xlabel="time (s)", ylabel="lip gap $m$")
    tag(a, "e", "lip gap of a person giving a speech, in eye widths", -.42)
    save(f, "head.svg")


# ---- Fig. 5: the cursor -------------------------------------------------------
def cursor():
    f, ((a, b), (c, d)) = plt.subplots(2, 2, figsize=(6.4, 6.5))
    f.subplots_adjust(0.095, 0.12, 0.98, 0.985, hspace=.47, wspace=.5)
    for cfg, name, look in ((RAW, "no filter", dict(color=INK, lw=.8)), (EURO, "One Euro", dict(color=BLUE, lw=1.5)), (FREE, "OctaviuX", dict(color=RED, lw=1.9))):
        t, h, x = reach(cfg)
        if name == "no filter":
            a.plot(t * 1e3, h, color=INK, lw=6, alpha=.15, label="hand")
        a.plot(t * 1e3, x, label=name, **look)
        m = (t > -.7) & (t < -.1)
        b.plot((t[m] + .7) * 1e3, x[m], **look)
    a.set(xlim=(200, 700), ylim=(0, 620), xlabel="time (ms)", ylabel="position (px)")
    a.legend(loc="lower right", fontsize=10.5, handlelength=1.4, labelspacing=.2)
    b.set(xlim=(0, 600), ylim=(-12, 12), xlabel="time (ms)", ylabel="error (px)")
    v = np.linspace(0, 1600, 300)
    P = CFG["pointer"]
    c.plot(v, [precision_gain(s, P) for s in v], color=RED, lw=1.9)
    c.set(xlim=(0, 1600), ylim=(0, 1.08), xlabel="hand speed $|v|$ (px/s)")
    c.set_ylabel("gain $G$", color=RED)
    c.tick_params(right=False)
    e = c.twinx()
    e.plot(v, P["mincut"] + P["beta"] * v, color=BLUE, lw=1.6)
    e.set(ylim=(0, 11))
    e.set_ylabel("cutoff $f_c$ (Hz)", color=BLUE)
    s = D["sweep"]
    q = d.scatter(s[:, 3], s[:, 4], c=s[:, 2], cmap=MAP, vmin=-.35, vmax=1, s=17, ec=INK, lw=.3)
    for (x, y), mark, txt, off in (((60.3, 3.46), "s", "no filter", (-24, -19)), ((84.2, 1.20), "D", "One Euro", (6, 7)), ((51.5, 1.19), "*", "OctaviuX", (-24, -30))):
        d.scatter([x], [y], marker=mark, s=150 if mark == "*" else 48, fc=RED if mark == "*" else "white", ec=INK, lw=1, zorder=4)
        d.annotate(txt, (x, y), off, textcoords="offset points", size=11, weight="bold", zorder=5, bbox=dict(fc="white", ec="none", pad=.3, alpha=.8))
    d.set(xlim=(35, 130), ylim=(.4, 4), xlabel="lag (ms)", ylabel="shake (px)")
    bar = d.inset_axes([.5, .82, .44, .04])
    f.colorbar(q, cax=bar, orientation="horizontal", ticks=(0, .5, 1), boundaries=np.linspace(0, 1, 60)).ax.tick_params(labelsize=9.5, top=False)
    d.text(.72, .88, "lead share", transform=d.transAxes, ha="center", size=10.5)
    for x, l, t in zip((a, b, c, d), "abcd", ("reach of 600 px", "hand held still", "both rise with speed", "252 settings tried")):
        tag(x, l, t, -.24)
    save(f, "cursor.svg")


for draw in (system, recognition, decision, shape, cursor, head):
    draw()
