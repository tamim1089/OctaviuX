"""OctaviuX: control the desktop with your voice, your hand, or both. Run with ./run.sh, stop with Ctrl+C."""
import argparse
import fcntl
import os
import signal
import threading
import time
import tomllib
from pathlib import Path

import cv2
import numpy as np

from .camera import Camera
from .device import Device
from .gestures import Gestures
from .overlay import Grid, Overlay
from .pointer import Output, Pointer
from .ring import Ring
from .tracker import Tracker

ROOT = Path(__file__).resolve().parent.parent


class DryDevice:
    """Prints instead of clicking."""
    down = set()

    def __getattr__(self, name):
        return lambda *a: None

    def button(self, b, pressed):
        print("button", b, "down" if pressed else "up", flush=True)

    def combo(self, *c):
        print("keys", c, flush=True)


def start_voice(a, cfg, dev, lock, hand=None):
    """The voice side, or None with the reason printed: hands must keep working without it."""
    try:
        from .voice import Voice
        v = Voice(cfg["voice"], ROOT / "models/speech", dev, lock, None if a.no_window else Grid(),
                  (lambda *m: print("  ", *m, flush=True)) if a.stats or a.dry_run else None, hand)
        if a.dry_run:
            v.perform = lambda act: None
        v.start()
        if cfg["chat"]["port"]:
            from .chat import serve
            serve(v, cfg["chat"]["port"])
        return v
    except Exception as x:
        print(f"Voice is off: {x}", flush=True)
        return None


def voice_only(a, cfg, dev, ov):
    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt()))
    v = start_voice(a, cfg, dev, threading.RLock())
    if v:
        print('OctaviuX is listening. Say "open files" or "what can I say". Ctrl+C stops it.' if v.mic else "OctaviuX reads what you type. Ctrl+C stops it.", flush=True)
    start = time.monotonic()
    try:
        while v and time.monotonic() < v.quit and (not a.seconds or time.monotonic() - start < a.seconds):
            time.sleep(0.066)
            if ov:
                ov.strip(v.label, v.level, bool(v.options))
                ov.card(v.card)
    except KeyboardInterrupt:
        pass
    finally:
        if v:
            v.close()
        dev.close()
        if ov:
            ov.close()
        print("OctaviuX is off.")


def main():
    ap = argparse.ArgumentParser(prog="octaviux", description=__doc__)
    ap.add_argument("--dry-run", action="store_true", help="show everything, move nothing")
    ap.add_argument("--voice", action="store_true", help="voice only, the camera stays off")
    ap.add_argument("--chat", action="store_true", help="only the chat page, camera and microphone stay off")
    ap.add_argument("--hands", action="store_true", help="hands only, the microphone stays off")
    ap.add_argument("--ring", action="store_true", help="one pinch for everything, in place of finger counting")
    ap.add_argument("--no-window", action="store_true", help="hide the tiny window")
    ap.add_argument("--stats", action="store_true", help="print speed once a second")
    ap.add_argument("--seconds", type=float, help="stop after this long")
    ap.add_argument("--record", help="save hand points (never pictures) to this .npz file")
    a = ap.parse_args()
    cfg = tomllib.loads((ROOT / "config.toml").read_text())
    if a.chat:
        a.voice, cfg["voice"]["mic"] = True, False
    cv2.setNumThreads(1)

    lock = open(Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp")) / "octaviux.lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        raise SystemExit("OctaviuX is already running.")
    ov = Overlay(picture=not a.voice)
    screen = ov.size
    if a.no_window:
        ov.close()
        ov = None
    dev = DryDevice() if a.dry_run else Device(screen)
    if a.voice:
        return voice_only(a, cfg, dev, ov)
    tracker = Tracker(cfg["camera"]["threads"], two=cfg["gesture"]["second_hand"])
    cam = Camera(cfg["camera"])
    ptr = Pointer(cfg["pointer"], screen)
    out = Output(ptr, dev, {**cfg["pointer"], **cfg["gesture"]})
    ring = a.ring or cfg["gesture"]["mode"] == "ring"
    g = (Ring if ring else Gestures)(cfg["gesture"] | (cfg["ring"] if ring else {"travel": cfg["pointer"]["travel"]}), ptr, out, dev, screen)
    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt()))
    out.start()
    voice = None if a.hands else start_voice(a, cfg, dev, out.lock, out)
    if voice:
        voice.hand_busy = lambda: g.button is not None
        g.choose = voice.choose                # raised fingers and a thumb tap answer a question
    print("OctaviuX is on. " + ("Pinch once to start, then move" if ring else "Raise one finger to move the cursor") + (', or say "open files".' if voice else ".")
          + " Ctrl+C stops it.", flush=True)

    start = tick = time.monotonic()
    seen = start                               # last time a hand was in view
    n = bad = 0
    drawn = said_t = 0.0
    said = ""
    work, age, rec, cpu = [], [], [], time.process_time()

    def report(now):
        nonlocal tick, cpu
        if not a.stats or now - tick < 1:
            return
        used, cpu = time.process_time() - cpu, time.process_time()
        speed = (f"{len(work) / (now - tick):4.1f} fps   work {np.median(work) * 1e3:4.1f} ms   "
                 f"picture age when the cursor moves {np.median(age) * 1e3:4.1f} ms   " if work else "asleep   ")
        print(f"{speed}cpu {100 * used / (now - tick):3.0f}% of one core   light {cam.mean:3.0f}   {g.label}", flush=True)
        work.clear()
        age.clear()
        tick = now

    try:
        while (not voice or time.monotonic() < voice.quit) and (not a.seconds or time.monotonic() - start < a.seconds):
            if not cam.grab():
                bad += 1
                g.lost(time.monotonic())
                if bad > 20:
                    print("The camera stopped. Trying again.", flush=True)
                    cam.close()
                    time.sleep(1)
                    cam = Camera(cfg["camera"])
                    bad = 0
                continue
            bad = 0
            n += 1
            t0 = time.monotonic()
            asleep = t0 - seen > 2 and tracker.roi is None
            # Nobody there: glance at a tiny grey picture 10 times a second and run the
            # models only when something moves, plus once a second in case of a still hand.
            if asleep and (n % (3 if t0 - seen < 10 else 6) or not (cam.moved() or n % 30 == 0)):
                cam.light(cam.mean, t0)
                if ov and n % 15 == 0 and cam.small is not None:
                    ov.draw(cv2.cvtColor(cam.small, cv2.COLOR_GRAY2BGR), cam.w / cam.small.shape[1], [], voice.label if voice else g.label, False)
                if ov and voice:
                    ov.card(voice.card)
                report(t0)
                continue
            rest = g.resting() if tracker.roi is not None else 1
            if n % rest:                                     # a hand at rest: fewer pictures
                continue
            r = cam.picture(4 if tracker.roi is None else 2 if tracker.smallest() > (440 if rest == 1 else 220) else 1)
            if r is None:
                continue
            img, scale, t = r
            hand = tracker(img, scale)
            now = time.monotonic()
            g.second(tracker.other if hand else None, (cam.w, cam.h), t, now)
            if hand is None:
                g.lost(now)
            else:
                seen = now
                g.frame(hand, (cam.w, cam.h), t, now)
                if a.record:
                    rec.append((t, hand.pts, hand.world))
            done = time.monotonic()
            work.append(done - t0)
            age.append(done - t)
            cam.light(cam.mean, done, tracker.glow if hand else None)
            if ov and ring:
                ov.ring(g.view)
            for name in g.events:
                if a.stats or a.dry_run:
                    print("  ", name, flush=True)
            # Drawn last, 15 times a second, so it never delays the cursor.
            if ov and voice:
                ov.card(voice.card)
                if voice.label != said:
                    said, said_t = voice.label, done
            if ov and (done - drawn > 0.06 or g.events):
                dark = hand is None and cam.dark and cam.mean < 45
                talk = voice and said and (voice.options or done - said_t < 2.5)     # what voice did shows for a moment
                ov.draw(img, scale, [h for h in (hand, tracker.other) if h], said if talk else "Too dark to see you" if dark else g.label, g.button is not None)
                drawn = done
            g.events.clear()
            report(done)
    except KeyboardInterrupt:
        pass
    finally:
        if voice:
            voice.close()
        out.running = False
        out.join(0.2)
        dev.close()
        cam.close()
        if ov:
            ov.close()
        if rec:
            np.savez_compressed(a.record, t=[r[0] for r in rec], pts=[r[1] for r in rec], world=[r[2] for r in rec])
        print("OctaviuX is off.")


if __name__ == "__main__":
    main()
