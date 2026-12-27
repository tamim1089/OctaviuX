<h1 align="center">
<picture>
<source media="(prefers-reduced-motion: reduce) and (prefers-color-scheme: dark)" srcset="docs/logo/logo-dark.svg">
<source media="(prefers-reduced-motion: reduce)" srcset="docs/logo/logo-light.svg">
<img src="docs/logo/banner.gif" width="100%" alt="OctaviuX. Eight paper fingers slide apart and show the drawing of the logo: a tracked hand, a cursor path, a spoken word and a tree of commands.">
</picture>
</h1>

<p align="center">Control the GNOME desktop with your voice and small head movements, or with your hands.<br>
Everything runs on the laptop. No sound or picture is saved or sent anywhere.</p>

<p align="center">
<img src="docs/logo/badge-ubuntu.svg" height="22" alt="Ubuntu 24.04">
<img src="docs/logo/badge-gnome.svg" height="22" alt="GNOME 46, Wayland">
<img src="docs/logo/badge-python.svg" height="22" alt="Python 3.12">
<img src="docs/logo/badge-local.svg" height="22" alt="Speech and vision on the laptop">
</p>

<p align="center"><a href="#start">Start</a> · <a href="#head">Head</a> · <a href="#voice">Voice</a> · <a href="#hands">Hands</a> · <a href="#two-hands">Two hands</a> · <a href="#engineering">Engineering</a></p>

## Start

    git clone https://github.com/tamim1089/OctaviuX.git
    cd OctaviuX
    ./run.sh

The first run installs the Python packages and downloads the speech models (about 610 MB). The illustrated guide is `docs/index.html`: open it in a browser after cloning. The math and measurements are under [Engineering](#engineering).

    ./run.sh --voice         voice only, camera off
    ./run.sh --head          head only, microphone off
    ./run.sh --hands         hands only, microphone off
    ./run.sh --dry-run       shows every action, does nothing
    ./run.sh --stats         prints speed, CPU and what was heard

## Head

<p align="center"><img src="docs/fig/head.svg" width="640" alt="Four drawn faces: turned to move the cursor, mouth open to click, mouth open and turned to drag, tilted to scroll. Below, the lip gap of a person giving a speech stays mostly under the press line."></p>

| To | Do |
|---|---|
| move the cursor | turn your head slightly. About 20 degrees crosses the screen |
| click | open your mouth and close it |
| double click | do that twice within 0.9 s |
| right click | hold it open for 0.6 s, then close |
| drag | open, turn your head, close to drop |
| scroll | tilt your head quickly to the right for down, left for up. Further is faster |
| pause | keep still for 20 s, or say "stop listening" |

The mouth does nothing while you talk, for 1.3 s after, and when it stays open longer than 2 s. Your real mouse and keyboard always win: the head steps back for 1.2 s after you touch them. Zoom, workspaces and window keys are spoken.

## Hands

Set `follow = "hand"` in `config.toml` to point with your fingers in place of your head. A drawn hand drives the real program on a real GNOME desktop. Orange fingers are the raised ones that count.

<table>
<tr>
<td width="50%" valign="top"><img src="docs/gif/move.gif" width="100%" alt="Move. One finger moves the cursor."><br><b>Move.</b> One finger moves the cursor.</td>
<td width="50%" valign="top"><img src="docs/gif/click.gif" width="100%" alt="Click. One finger up, tap your thumb against it."><br><b>Click.</b> One finger up, tap your thumb against it.</td>
</tr>
<tr>
<td width="50%" valign="top"><img src="docs/gif/double.gif" width="100%" alt="Double click. Two quick taps open the folder."><br><b>Double click.</b> Two quick taps open the folder.</td>
<td width="50%" valign="top"><img src="docs/gif/drag.gif" width="100%" alt="Drag. Keep the thumb closed, move, then open it."><br><b>Drag.</b> Keep the thumb closed, move, then open it.</td>
</tr>
<tr>
<td width="50%" valign="top"><img src="docs/gif/right.gif" width="100%" alt="Right click. Two fingers up, tap your thumb."><br><b>Right click.</b> Two fingers up, tap your thumb.</td>
<td width="50%" valign="top"><img src="docs/gif/scroll.gif" width="100%" alt="Scroll. Two fingers up, move your hand up or down. A quick stroke keeps the page rolling."><br><b>Scroll.</b> Two fingers up, move your hand up or down. A quick stroke keeps the page rolling.</td>
</tr>
<tr>
<td width="50%" valign="top"><img src="docs/gif/zoom.gif" width="100%" alt="Zoom. Open hand, push toward the screen or pull back."><br><b>Zoom.</b> Open hand, push toward the screen or pull back.</td>
<td width="50%" valign="top"><img src="docs/gif/rest.gif" width="100%" alt="Rest. An open hand or a fist does nothing."><br><b>Rest.</b> An open hand or a fist does nothing.</td>
</tr>
<tr>
<td width="50%" valign="top"><img src="docs/gif/workspace.gif" width="100%" alt="Workspaces. Three fingers up, flick left or right."><br><b>Workspaces.</b> Three fingers up, flick left or right.</td>
<td width="50%" valign="top"><img src="docs/gif/overview.gif" width="100%" alt="Overview. Three fingers up, flick up."><br><b>Overview.</b> Three fingers up, flick up.</td>
</tr>
<tr>
<td width="50%" valign="top"><img src="docs/gif/desktop.gif" width="100%" alt="Show desktop. Three fingers up, flick down."><br><b>Show desktop.</b> Three fingers up, flick down.</td>
<td width="50%" valign="top"><img src="docs/gif/middle.gif" width="100%" alt="Middle click. Three fingers up, tap your thumb. Here it opens a folder in a new tab."><br><b>Middle click.</b> Three fingers up, tap your thumb. Here it opens a folder in a new tab.</td>
</tr>
<tr>
<td width="50%" valign="top"><img src="docs/gif/two-click.gif" width="100%" alt="Steady click, two hands. The first hand points, the second one taps."><br><b>Steady click, two hands.</b> The first hand points, the second one taps.</td>
<td width="50%" valign="top"><img src="docs/gif/two-ctrl.gif" width="100%" alt="Select several, two hands. The second hand shows one finger, which adds Ctrl to each click."><br><b>Select several, two hands.</b> The second hand shows one finger, which adds Ctrl to each click.</td>
</tr>
<tr>
<td width="50%" valign="top"><img src="docs/gif/two-zoom.gif" width="100%" alt="Zoom, two hands. Two fingers on both hands. Pull apart to zoom in, bring together to zoom out."><br><b>Zoom, two hands.</b> Two fingers on both hands. Pull apart to zoom in, bring together to zoom out.</td>
<td width="50%" valign="top"><img src="docs/gif/two-window.gif" width="100%" alt="Place a window, two hands. Three fingers on the second hand. Stroke right for half the screen, up for all of it."><br><b>Place a window, two hands.</b> Three fingers on the second hand. Stroke right for half the screen, up for all of it.</td>
</tr>
</table>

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
| in your own words | "make it louder", "get rid of this tab", "go to youtube and search for piano music" |
| close what is open | close wikipedia, close the calculator |
| what he opened | what did you start |
| rest | stop listening, wake up |
| end the program | quit, exit, goodbye Octavius, terminate yourself |

A clear match runs at once. A close call shows up to three choices: say the number. With hands you can also raise that many fingers and tap your thumb. Ordinary talk is ignored. Closing a window, locking, logging out, restarting and shutting down wait for "yes".

<details>
<summary>All one-hand gestures as a table</summary>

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

</details>

## Two hands

The first hand you raise keeps the cursor. The second one helps.

| Second hand | Adds to a click or drag | Stroke left / right | Stroke up / down |
|---|---|---|---|
| 1 finger | Ctrl | previous / next tab | volume up / down |
| 2 fingers | Shift | back / forward | copy / paste |
| 3 fingers | Super | window to left / right half | window fills screen / back |

Tap the thumb of the second hand to click where the first one points. Show two fingers on both hands and pull apart to zoom.

Every setting is in `config.toml` with a comment. `INTERACTIONS.md` lists 316 things people do with a mouse and what covers each.

## Engineering

*Abstract.* OctaviuX has two inputs that fail in different ways. Speech gives the right words with uncertain letters. A camera gives the right place, but late and shaking. Each stage below keeps the uncertainty as a number for as long as possible and decides once, at the end. All times are medians on an Intel i5-1135G7 laptop without a graphics card.

<p align="center"><img src="docs/fig/system.svg" width="640" alt="Two columns of six stages. Voice: microphones, speech detector, acoustic model, phrase tree, decision, action queue. Hands: camera, palm detector, landmark model, shape, gesture, cursor. The cursor feeds the action queue."></p>

**Fig. 1.** The system. Symbols beside the arrows are the signals used below. The red arrow carries the place you pointed at.

### I. Microphones

The WebRTC canceller subtracts what the speakers play, and a second-order high-pass removes rumble below 80 Hz. Microphones within 30 dB of the strongest one count as live, and the $`M`$ live ones are averaged:

```math
y(t)=\frac1M\sum_{i=1}^{M}x_i(t),\qquad \Delta\mathrm{SNR}\le 10\log_{10}M\ \text{dB}
```

Your voice arrives almost in step at every microphone and keeps its level. Noise that differs between them partly cancels. Noise removal is left out because it saved no extra commands (Table I).

### II. Scoring the sound

The common method writes text and then parses it, so one wrong letter can lose the command. Here every known phrase is tested against the sound itself. For word piece $`k`$ in the 80 ms step $`t`$, the model gives the log-probability $`\ell_t(k)`$. The gap of a phrase $`w`$ is a log-likelihood ratio between the best path $`\pi`$ that spells $`w`$ and the best path that may spell anything:

```math
g(w)=\max_{\pi\in\mathcal A(w)}\sum_{t}\ell_t(\pi_t)-\sum_{t}\max_{k}\ell_t(k)\ \le\ 0
```

Zero means that nothing explains the sound better than $`w`$. Both sums run over the same steps, so the length and difficulty of the recording largely cancel. That is why fixed thresholds work.

<p align="center"><img src="docs/fig/recognition.svg" width="640" alt="Four aligned panels for one spoken sentence: waveform, spectrum, word piece probabilities with the best path, and the gap of five phrases over time. Open document viewer ends highest."></p>

**Fig. 2.** "Open document viewer", recorded from the running code. The written text is wrong in (c), yet the phrase scores -0.5 in (d). "Open documents" leads until the word "viewer" begins.

The 1,873 phrases on the test laptop share one letter tree of 23,663 nodes and 55,429 edges (the figures were drawn with an earlier list of 1,663). Edge $`e`$ leads from node $`s_e`$ to node $`n`$ and carries piece $`k_e`$. With $`\varnothing`$ for "no new piece", one pass per step finds every best path:

```math
\begin{aligned}
E_t(e)&=\max\{E_{t-1}(e),\ H_{t-1}(s_e)\}+\ell_t(k_e)\\
H_t(n)&=\max\{H_{t-1}(n)+\ell_t(\varnothing),\ \max_{e\to n}E_t(e)\}
\end{aligned}
```

The cost grows with the edges of the tree, and phrases with the same beginning share them.

### III. Act, ask or ignore

A wrong action costs more than a question, and a question costs more than silence [1]. With the best two gaps $`g_1,g_2`$ and the phrase length $`L`$ in characters:

```math
\text{act}\iff g_1>\max(-14,\,-2-1.2L)\ \wedge\ g_1-g_2>2.5
```

A short word has few steps in which to disagree with the sound, so it must fit more closely. Below that line a 600M-parameter model listens again. If it stays unclear and $`g_1>-26`$, he asks. Below -26 he stays silent.

<p align="center"><img src="docs/fig/decision.svg" width="640" alt="Best gap against phrase length for 153 commands and 40 ordinary sentences, with the act, ask and ignore regions and a histogram."></p>

**Fig. 3.** All 193 test clips. The lowest command is at -21.6 and the highest ordinary sentence at -32.8. Computer-made voices, noise 20 dB below speech.

He acts before you stop talking when $`g_1>-4`$, $`g_1-g_2>6`$ and no longer phrase begins the same way. He must also hear the same match twice, 0.16 s apart. Otherwise he waits for silence: 320 ms after a clear match, 650 ms after an unclear one, 900 ms after an unfinished one such as "open".

Orders in your own words go to a small sentence model, all-MiniLM-L6-v2. It turns a sentence into 384 numbers, and sentences with the same meaning get similar numbers. The order is the example with the largest cosine, 0.6 or more after his name and 0.8 or more without it. "Left" and "right" get similar numbers too, so opposites are also compared as words. Names of apps and sites are found first, anywhere in the sentence.

### IV. From picture to hand

The palm detector runs only while a hand is missing. After that, the 21 points of one picture place the crop for the next [2]. A dark crop with mean brightness $`m`$ is blurred lightly and brightened so that its mean moves to 110 of 255:

```math
x'=x^{1/\gamma},\qquad \gamma=\frac{\ln(m/255)}{\ln(110/255)},\qquad 1\le\gamma\le4
```

Your screen lights your hand more than the room, so the picture's average can look right while the hand is white. The camera is therefore set from the brightness of the hand crop, in six steps read from the camera's own limits. It goes one step up below 70 and one step down above 185. The steps are 1.3 to 1.9 times apart and the band is 2.6 times wide, so it does not flip back and forth. While a hand is missing, the picture is also tried darkened. On 14 washed-out test pictures this found 12 hands, and 5 without it.

A finger $`f`$ counts as raised when its tip is clearly farther from the wrist $`p_0`$ than its knuckle is. The tap gap $`d`$ runs from the thumb tip $`p_4`$ to the fingertip. Both are ratios, so your distance from the camera drops out:

```math
r_f=\frac{\lVert p_{\text{tip}}-p_0\rVert}{\lVert p_{\text{knuckle}}-p_0\rVert}>1.25,\qquad
d=\frac{\lVert p_4-p_{\text{tip}}\rVert}{\text{palm}}
```

<p align="center"><img src="docs/fig/shape.svg" width="640" alt="Three tracked hands with the ratio of each raised finger, and a tap gap over time crossing a press line and a higher release line."></p>

**Fig. 4.** (a) to (c) Hands as the tracker sees them. Red numbers are $`r_f`$ of raised fingers. (d) Two thresholds give one click where one threshold gives three.

The button goes down at $`d<0.26`$ and up at $`d>0.42`$, the principle of a Schmitt trigger. Bending the finger also drags the cursor, so it brakes from $`d=0.45`$ and the click lands where the cursor was before the tap.

### V. Cursor

Smoothing removes shake and adds lag. A One Euro filter [3] moves its cutoff $`f_c`$ with the speed $`v`$, because the eye sees shake in a slow cursor and lag in a fast one:

```math
f_c=0.9+0.006\,|v|,\qquad \alpha=\frac{2\pi f_c\Delta t}{1+2\pi f_c\Delta t},\qquad \hat x_t=\hat x_{t-1}+\alpha\,(x_t-\hat x_{t-1})
```

The filter also measures how much the tracking shakes on this camera, in this light. A hand cannot reverse within 1/30 s, so what is left of three positions in a row after removing a straight line is error. With $`Q_{0.35}`$ the 35% quantile over the last second, which ignores real turns:

```math
\hat\sigma=\frac{Q_{0.35}\,|x_t-2x_{t-1}+x_{t-2}|}{0.4538\,\sqrt6},\qquad r=1.6\,\hat\sigma\sqrt{\frac{\alpha}{2-\alpha}}
```

Speed that $`\hat\sigma`$ alone explains does not raise $`f_c`$, and the cursor rests until the filtered hand leaves a circle of radius $`r`$. With 10 px of simulated shake a resting cursor wanders 1.0 px. Without this step it wanders 7.5 px.

The gain $`G`$ passes 40% of a slow movement for fine work and all of a fast one:

```math
G=0.4+0.6\,(3u^2-2u^3),\qquad u=\min\{1,\max\{0,\tfrac{|v|-150}{950}\}\}
```

A picture is 45 to 58 ms old when it moves the cursor (measured live). The cursor $`c`$ is moved ahead along its velocity $`v_c`$ by most of that age $`a`$. The last factor turns this off for a slow hand, where it would only add shake:

```math
c_{\text{shown}}=c+0.85\,v_c\min(a,\,60\,\text{ms})\,\min\{1,\tfrac{|v_c|}{300}\}
```

<p align="center"><img src="docs/fig/cursor.svg" width="640" alt="Four panels: a fast reach, a still hand, gain and cutoff against speed, and lag against shake for 252 settings with the chosen one marked."></p>

**Fig. 5.** The shipped cursor code on a simulated hand. The gain is 1 in (a), (b) and (d). In (b) the blue line lies under the red one. In (d) lower left is better, and the lead moves the points left.

### VI. Two inputs, one moment

A word is understood after it was spoken, and by then the hand has moved. The cursor keeps its last 2 s, and a spoken click uses the place at the moment $`t_s`$ when the word ended, $`c(t_s)`$, as in Bolt's "Put-that-there" [4]. It waits up to 1.5 s for a drag to finish. Voice actions pass through one queue, and a lock lets only one input move the mouse at a time.

With two hands, the first sets the place and the second sets what happens there [5]. For zoom, the distance $`D`$ between them gives one step per 0.07 of $`\ln(D/D_0)`$, which is a 7% change at any distance.

### VII. From picture to head

The head replaces the finger as the default pointer because it needs less movement and is easier to see. In a study with 18 people, pointing with the head passed 1.99 bits/s with 4.9% misses, and a finger in the air 1.46 bits/s with 12.8% misses. Nobody ranked the finger first [7]. As a button, opening the mouth caused 6% errors and raising the eyebrows 21% [8].

A face model gives 478 points [9]. The rotation $`R`$ is the best fit of 35 points $`p_i`$ that do not move with the mouth to the same points $`q_i`$ of an average face [10]:

```math
R=\arg\min_R\sum_i\lVert (p_i-\bar p)-R\,(q_i-\bar q)\rVert^2
```

The nose is steady and drifts when you shift in your chair. The rotation does not drift and shakes 2 to 4 times more. So the nose moves the cursor, and a fast move ends where the rotation points. On a still photo with camera noise the nose shook by 0.05 degrees and the rotation by 0.13.

The lip gap $`m`$ is measured in eye widths. The button goes down at $`m>0.26`$ and up at $`m<0.20`$. The jaw takes the head along by about 2 degrees, so the cursor stops while $`m`$ changes, and the click lands where you aimed while the mouth was last still. In simulation it landed within 2 px of the aim in 120 of 120 clicks.

**TABLE I**

| Test | Result |
|---|---|
| False clicks in 107 s of two recorded speeches | 0 with the microphone, 3 without |
| Face found, one photo at different sizes | up to about 1.5 m |
| Processor use, measured live in a dark room | 41 to 52% of one core while moving, about 13% at rest |

The mute time of 1.3 s was chosen on the same two speeches. Other people and rooms are not tested yet.

### VIII. What each choice was compared with

**TABLE II**

| Stage | Used | Compared with | Used | Other |
|---|---|---|---:|---:|
| Speech | score phrases | write text, then parse | 149 of 153 right | 131 of 153 |
| Microphones | average | one microphone | 132 of 204 right | 119 of 204 |
| | | noise removal | 132 of 204 right | 132 of 204, 3 to 7 ms slower |
| | | beamforming (MVDR) | 132 of 204 right | 105 of 204 |
| Dim picture | blur and gamma | unchanged | palm found in 28 of 28 | 19 of 28 |
| | | local contrast (CLAHE) | palm found in 28 of 28 | 6 of 28 |
| Landmarks | 8-bit, float outputs | original | 3.6 ms | 6.9 ms |
| Cursor | filter and lead | no filter | 52 ms lag, 1.2 px shake | 60 ms, 3.5 px |
| | | One Euro alone | 52 ms lag, 7.3 px overshoot | 84 ms, 2.6 px |

The microphone rows come from a simulated room with noise 0 to 10 dB below speech, the cursor rows from a simulated hand. Against One Euro alone, the lead gains 33 ms and costs 4.7 px more overshoot. The 8-bit model moves the points by 0.56% of a palm.

`python3 tools/figures.py` redraws every figure from the code and recorded data.

### References

[1] E. Horvitz, "Principles of mixed-initiative user interfaces," *CHI*, 1999. [doi](https://doi.org/10.1145/302979.303030)<br>
[2] F. Zhang et al., "MediaPipe Hands: On-device real-time hand tracking," 2020. [arXiv](https://arxiv.org/abs/2006.10214)<br>
[3] G. Casiez, N. Roussel and D. Vogel, "1 € filter," *CHI*, 2012. [doi](https://doi.org/10.1145/2207676.2208639)<br>
[4] R. A. Bolt, "Put-that-there," *SIGGRAPH*, 1980. [doi](https://doi.org/10.1145/800250.807503)<br>
[5] Y. Guiard, "Asymmetric division of labor in human skilled bimanual action," *J. Motor Behavior*, 1987. [doi](https://doi.org/10.1080/00222895.1987.10735426)<br>
[6] A. Andrusenko et al., "Fast context-biasing for CTC and transducer ASR models with CTC-based word spotter," 2024. The phrase scoring follows it. [arXiv](https://arxiv.org/abs/2406.07096)<br>
[7] I. Belkacem, I. Pecci and B. Martin, "Pointing task on smart glasses: Comparison of four interaction techniques," 2019. [arXiv](https://arxiv.org/abs/1905.05810)<br>
[8] Y. Gizatdinova, O. Špakov and V. Surakka, "Comparison of video-based pointing and selection techniques for hands-free text entry," *AVI*, 2012. [doi](https://doi.org/10.1145/2254556.2254582)<br>
[9] Y. Kartynnik et al., "Real-time facial surface geometry from monocular video on mobile GPUs," 2019. [arXiv](https://arxiv.org/abs/1907.06724)<br>
[10] W. Kabsch, "A solution for the best rotation to relate two sets of vectors," *Acta Crystallographica A*, 1976. [doi](https://doi.org/10.1107/S0567739476001873)

## Tests

    .venv/bin/python tests/test_head.py
    .venv/bin/python tests/test_gestures.py
    .venv/bin/python tests/test_voice.py

## Contributing

Found something that goes wrong? Open an [issue](https://github.com/tamim1089/OctaviuX/issues) with the last lines of `./run.sh --stats`. For a pull request, run all three tests first. A new gesture needs a finger count, a motion and a test in `tests/test_gestures.py`.

## Credits

Speech models: NVIDIA Parakeet, packaged by [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx), and [Silero VAD](https://github.com/snakers4/silero-vad). Face and hand models: Google MediaPipe (Apache 2.0). Meaning model: [all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) (Apache 2.0). His voice: [Kokoro](https://huggingface.co/hexgrad/Kokoro-82M) (Apache 2.0). Logo: two brushstrokes, one for voice and one for hand, crossing where they meet. Their thickness follows the loudness of "Octaviux" being spoken. The drawing in the banner shows a tracked hand, the loudness of that word, 20 of the commands as a letter tree, and a simulated shaky cursor path (red) with its filtered version (black). Lettering: [Rakkas](https://github.com/zeynepakay/Rakkas) (OFL).
