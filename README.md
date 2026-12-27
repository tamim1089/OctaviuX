# OctaviuX

Control the GNOME desktop with your voice, one hand, two hands, or all together. Everything runs on the laptop. No sound or picture is saved or sent anywhere.

    git clone https://github.com/tamim1089/OctaviuX.git
    cd OctaviuX
    ./run.sh

The first run installs the Python packages and downloads the speech models (about 590 MB). The illustrated guide is `docs/index.html`.

    ./run.sh --voice         voice only, camera off
    ./run.sh --hands         hands only, microphone off
    ./run.sh --dry-run       shows every action, does nothing
    ./run.sh --stats         prints speed, CPU and what was heard

## Voice

Say "Octavius" or "Octaviux" and he answers "Yes, my master". Commands also work without his name.

| To | Say |
|---|---|
| open | open files, open calculator, open YouTube |
| move around | next workspace, show desktop, switch window, overview |
| browse | new tab, close tab, go back, reload |
| read | scroll down, keep scrolling, faster, slower, stop |
| click | click, double click, right click, hold, drop |
| click without a hand | show grid, a number, click |
| edit | copy, paste, undo, select all, save |
| write | type hello world |
| search | search weather in Dubai |
| sound and light | volume up three times, mute, brighter |
| fix | wrong, again, stop |
| rest | stop listening, wake up |

A clear match runs at once. A close call shows up to three choices: say the number, or raise that many fingers and tap your thumb. Ordinary talk is ignored. Closing a window, locking, logging out, restarting and shutting down wait for "yes".

## One hand

| Fingers | Motion | What happens |
|---|---|---|
| 1 | move | cursor |
| 1 | tap thumb to finger | left click. Stay closed and move to drag |
| 2 | move | scroll. A quick flick keeps rolling |
| 2 | tap thumb to fingers | right click |
| 3 | flick left or right | next or previous workspace |
| 3 | flick up or down | overview, show desktop |
| 3 | tap thumb to fingers | middle click |
| open hand | push or pull | zoom |
| open hand or fist | anything else | rest, nothing happens |

## Two hands

The first hand you raise keeps the cursor. The second one helps.

| Second hand | Adds to a click or drag | Stroke left / right | Stroke up / down |
|---|---|---|---|
| 1 finger | Ctrl | previous / next tab | volume up / down |
| 2 fingers | Shift | back / forward | copy / paste |
| 3 fingers | Super | window to left / right half | window fills screen / back |

Tap the thumb of the second hand to click where the first one points. Show two fingers on both hands and pull apart to zoom.

Every setting is in `config.toml` with a comment. `INTERACTIONS.md` lists 316 things people do with a mouse and what covers each.

## How it works

1. **Microphone** (`mic.py`): echo cancelling in a private PipeWire process, high-pass at 80 Hz, dead microphones left out, live ones averaged.
2. **Recognition** (`hear.py`): a 110M-parameter speech model, scored directly against about 1,600 known phrases in a letter tree.
3. **Deciding** (`voice.py`, `commands.py`): act, ask or ignore, then a queue that runs actions in order.
4. **Camera and tracking** (`camera.py`, `tracker.py`): MediaPipe hand models on OpenVINO, with an 8-bit landmark model.
5. **Gestures** (`gestures.py`): finger count, thumb taps and motion, measured in palm lengths.
6. **Cursor and keys** (`pointer.py`, `device.py`): One Euro filter, 125 updates a second, a virtual mouse and keyboard through `/dev/uinput`, which works on Wayland.

## Limits

- English only, US keyboard layout, one screen.
- The voice was tested with computer-made voices and the gestures with a scripted hand. Nobody has tested it with a range of real people yet.
- Above about 1.2 m/s the hand blurs and tracking drops out until it slows (simulated).
- In a terminal, "copy" sends Ctrl+C, which stops a running program.

## Tests

    .venv/bin/python tests/test_gestures.py
    .venv/bin/python tests/test_voice.py

## Credits

Speech models: NVIDIA Parakeet, packaged by [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx), and [Silero VAD](https://github.com/snakers4/silero-vad). Hand models: Google MediaPipe (Apache 2.0). His voice: [Piper](https://github.com/OHF-Voice/piper1-gpl), trained on LibriTTS-R (CC BY 4.0).
