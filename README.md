<h1 align="center">
<picture>
<source media="(prefers-reduced-motion: reduce) and (prefers-color-scheme: dark)" srcset="docs/logo/logo-dark.svg">
<source media="(prefers-reduced-motion: reduce)" srcset="docs/logo/logo-light.svg">
<img src="docs/logo/banner.gif" width="100%" alt="OctaviuX. Eight paper fingers slide apart and show the drawing of the logo: a tracked hand, a cursor path, a spoken word and a tree of commands.">
</picture>
</h1>

<p align="center">Control the GNOME desktop with your voice, one hand, two hands, or all together.<br>
Everything runs on the laptop. No sound or picture is saved or sent anywhere.</p>

<p align="center">
<img src="docs/logo/badge-ubuntu.svg" height="22" alt="Ubuntu 24.04">
<img src="docs/logo/badge-gnome.svg" height="22" alt="GNOME 46, Wayland">
<img src="docs/logo/badge-python.svg" height="22" alt="Python 3.12">
<img src="docs/logo/badge-local.svg" height="22" alt="Speech and vision on the laptop">
</p>

<p align="center"><a href="#start">Start</a> · <a href="#how-to-use-it">How to use it</a> · <a href="#voice">Voice</a> · <a href="#two-hands">Two hands</a> · <a href="#engineering">Engineering</a></p>

## Start

    git clone https://github.com/tamim1089/OctaviuX.git
    cd OctaviuX
    ./run.sh

The first run installs the Python packages and downloads the speech models (about 610 MB). If [ollama](https://ollama.com) is installed it also downloads a writing model (about 1 GB), which writes code and works out long orders. The illustrated guide is `docs/index.html`: open it in a browser after cloning. The math and measurements are under [Engineering](#engineering).

    ./run.sh --ring          one pinch in place of finger counting
    ./run.sh --voice         voice only, camera off
    ./run.sh --chat          typing only, camera and microphone off
    ./run.sh --hands         hands only, microphone off
    ./run.sh --dry-run       shows every action, does nothing
    ./run.sh --stats         prints speed, CPU and what was heard

## How to use it

A drawn hand drives the real program on a real GNOME desktop. Orange fingers are the ones that count.

### One pinch for everything

    ./run.sh --ring

This is the easier way to use your hand. There are no fingers to count and no strokes to make: you pinch, and the direction you pull decides what happens. With a 9 cm palm the settings ask for a pull of about 2 cm at any speed. A finger-count flick needs about 3.5 cm and has to be quicker. To keep this mode, set `mode = "ring"` in `config.toml`.

<table>
<tr>
<td width="50%" valign="top"><img src="docs/gif/ring-click.gif" width="100%" alt="Click. Pinch once to start. Your hand moves the cursor, a quick pinch clicks."><br><b>Click.</b> Pinch once to start. Your hand moves the cursor, a quick pinch clicks.</td>
<td width="50%" valign="top"><img src="docs/gif/ring-scroll.gif" width="100%" alt="Scroll. Pinch, pull up or down and hold. Pull further to go faster, let go to stop."><br><b>Scroll.</b> Pinch, pull up or down and hold. Pull further to go faster, let go to stop.</td>
</tr>
<tr>
<td width="50%" valign="top"><img src="docs/gif/ring-choose.gif" width="100%" alt="Choose. Hold the pinch still and the ring appears. Pull toward a choice and let go."><br><b>Choose.</b> Hold the pinch still and the ring appears. Pull toward a choice and let go.</td>
<td width="50%" valign="top"><img src="docs/gif/ring-window.gif" width="100%" alt="Second ring. Wait on a choice that ends in "..." and the ring behind it opens."><br><b>Second ring.</b> Wait on a choice that ends in "..." and the ring behind it opens.</td>
</tr>
</table>

| Pull | Does | Wait there for |
|---|---|---|
| no pull | click. Twice for a double click | the labels |
| up, down | one page. Hold to scroll | |
| left, right | back, forward | |
| up left | grab. The next pinch drops it | |
| up right | all windows | halves, full size, minimize, workspaces |
| down left | next tab | new and close tab, copy, paste, volume |
| down right | right click | middle click, and click with Ctrl, Shift or Super |

You never have to wait for the labels. Once you know that back is to the left, pinch, pull left and let go. Come back to the middle to cancel. Your other hand has the window ring straight away, and pulling two pinched hands apart zooms.

### Finger counting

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
<td width="50%" valign="top"><img src="docs/gif/scroll.gif" width="100%" alt="Scroll. Two fingers up, move your hand up or down. Hold it 2 cm out and the page keeps going. Come back 1 cm to stop."><br><b>Scroll.</b> Two fingers up, move your hand up or down. Hold it 2 cm out and the page keeps going. Come back 1 cm to stop.</td>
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

## Chat page

While he runs, `http://127.0.0.1:8092` is a page where you type to him in place of talking. Orders and questions both work there, and when he asks first you get a Yes and a No button. His answers to general questions come from a small language model and can be wrong. Only this computer can open the page, and orders sent by other websites are refused. The port is in `config.toml`.

## Voice

Say "Octavius" or "Octaviux" and he answers "Yes, master". Commands also work without his name. After an order he says two words at most, and not more than once a minute.

| To | Say |
|---|---|
| open | open files, open calculator, open YouTube |
| move around | next workspace, show desktop, switch window, overview |
| browse | new tab, close tab, go back, reload |
| read | scroll down, keep scrolling, faster, slower, stop |
| click | click, double click, right click, hold, drop |
| click without a hand | show grid, a number, click |
| edit | copy, paste, undo, select all, save |
| write | type hello world, new line, delete this line |
| place windows | maximize Firefox, put the calculator on the left and files on the right, minimize everything |
| press things | click sign in, press the second download button, press control shift P |
| fill in a box | type blue shoes in the search box |
| ask about the laptop | how much space is left, how much memory do I have |
| change files | make a folder called homework in documents |
| have code or text written | write a python function that sorts a list, write an email to my teacher that I am sick |
| find | find budget on this page, search weather in Dubai |
| do it in a chosen app | open YouTube on Chrome, new tab in Firefox, close YouTube on Chrome, type hello in the text editor |
| give a long order | get my screen ready for coding with the editor on the left and the browser on the right |
| sound and light | volume up three times, mute, brighter |
| fix | wrong, again, stop |
| in your own words | "make it louder", "get rid of this tab", "go to youtube and search for piano music" |
| close what is open | close wikipedia, close the calculator |
| what he opened | what did you start |
| rest | stop listening, wake up |
| end the program | quit, exit, goodbye Octavius, terminate yourself |

Any order can end with "in" or "on" and an app. He brings that app to the front first, and stops if he cannot. When you name no browser, he uses the one in front, then the last one you used with him, then the system's default.

A clear match runs at once. A close call shows up to three choices: say the number, or raise that many fingers and tap your thumb. Ordinary talk is ignored. Closing a window, locking, logging out, restarting and shutting down wait for "yes". So do buttons such as Delete, Send and Pay.

When a terminal command is simpler than clicking, he uses one. A short list of commands that only read, such as `df`, `free` and `ls`, run at once. For every other command he shows the full line and waits for "yes". He refuses `sudo`.

The same words use the right keys for the app in front: "copy" in a terminal does not stop your program. Browsers, VS Code, Files, terminals and text editors each have their own commands, listed in `octaviux/apps.py`. Written code goes in where your cursor is. With no place to write in front, it becomes a file in `Documents/OctaviuX`. He never runs it.

<details>
<summary>All one-hand gestures as a table</summary>

| Fingers | Motion | What happens |
|---|---|---|
| 1 | move | cursor |
| 1 | tap thumb to finger | left click. Stay closed and move to drag |
| 2 | move about 2 cm and hold | the page keeps scrolling, further is faster. Come back 1 cm to stop |
| 2 | quick stroke | scroll. The page rolls on a little |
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

Your voice arrives almost in step at every microphone and keeps its level. Noise that differs between them partly cancels. Noise removal is left out because it saved no extra commands (Table III).

### II. Scoring the sound

The common method writes text and then parses it, so one wrong letter can lose the command. Here every known phrase is tested against the sound itself. For word piece $`k`$ in the 80 ms step $`t`$, the model gives the log-probability $`\ell_t(k)`$. The gap of a phrase $`w`$ is a log-likelihood ratio between the best path $`\pi`$ that spells $`w`$ and the best path that may spell anything:

```math
g(w)=\max_{\pi\in\mathcal A(w)}\sum_{t}\ell_t(\pi_t)-\sum_{t}\max_{k}\ell_t(k)\ \le\ 0
```

Zero means that nothing explains the sound better than $`w`$. Both sums run over the same steps, so the length and difficulty of the recording largely cancel. That is why fixed thresholds work.

<p align="center"><img src="docs/fig/recognition.svg" width="640" alt="Four aligned panels for one spoken sentence: waveform, spectrum, word piece probabilities with the best path, and the gap of five phrases over time. Open document viewer ends highest."></p>

**Fig. 2.** "Open document viewer", recorded from the running code. The written text is wrong in (c), yet the phrase scores -0.5 in (d). "Open documents" leads until the word "viewer" begins.

The 2,176 phrases on the test laptop share one letter tree of 27,534 nodes and 64,902 edges (the figures were drawn with an earlier list of 1,663). Edge $`e`$ leads from node $`s_e`$ to node $`n`$ and carries piece $`k_e`$. With $`\varnothing`$ for "no new piece", one pass per step finds every best path:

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

An order takes the first route that understands all of it. Each route is slower than the one before:

**TABLE I**

| Route | Example | Time after the words are known |
|---|---|---:|
| rule: known phrases, app names, keys | put chrome on the left and the terminal on the right | 0.1 to 35 ms |
| meaning: closest known example | turn it down a little | 16 to 43 ms |
| language model on this laptop | i want to watch some funny cat videos | 0.6 to 1.6 s |
| the same step on a rented T4 | the same | 0.7 to 1.1 s |

Measured on 25 orders written for the test: 14 ended at a rule, 6 at the meaning model and 5 at the language model. The last route opens only after his name, and it acts on nothing itself. Like the planner in SayCan [8], it may only propose steps from a fixed list. It rewrites the order into short commands, each goes through the same parser as your own words, and if one step is unknown none of them run. A question gets a short answer on the screen. Its first answer after a pause takes about 15 s, because 1 GB is loaded from disk, so loading starts when you say his name or open the chat page.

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
f_c=0.9+0.0035\,|v|,\qquad \alpha=\frac{2\pi f_c\Delta t}{1+2\pi f_c\Delta t},\qquad \hat x_t=\hat x_{t-1}+\alpha\,(x_t-\hat x_{t-1})
```

The filter also measures how much the tracking shakes on this camera, in this light. A hand cannot reverse within 1/30 s, so what is left of three positions in a row after removing a straight line is error. With $`Q_{0.35}`$ the 35% quantile over the last second, which ignores real turns:

```math
\hat\sigma=\frac{Q_{0.35}\,|x_t-2x_{t-1}+x_{t-2}|}{0.4538\,\sqrt6},\qquad r=1.6\,\hat\sigma\sqrt{\frac{\alpha}{2-\alpha}}
```

Speed that $`\hat\sigma`$ alone explains does not raise $`f_c`$, and the cursor rests until the filtered hand leaves a circle of radius $`r`$. With 10 px of simulated shake a resting cursor wanders 1.0 px. Without this step it wanders 7.5 px.

The gain $`G`$ passes 24% of a slow movement for fine work and all of a fast one:

```math
G=0.24+0.76\,(3u^2-2u^3),\qquad u=\min\{1,\max\{0,\tfrac{|v|-250}{1600}\}\}
```

A picture is 45 to 58 ms old when it moves the cursor (measured live). The cursor $`c`$ is moved ahead along its velocity $`v_c`$ by most of that age $`a`$. The last factor turns this off for a slow hand, where it would only add shake:

```math
c_{\text{shown}}=c+0.85\,v_c\min(a,\,60\,\text{ms})\,\min\{1,\tfrac{|v_c|}{500}\}
```

<p align="center"><img src="docs/fig/cursor.svg" width="640" alt="Four panels: a fast reach, a still hand, gain and cutoff against speed, and lag against shake for 252 settings with the chosen one marked."></p>

**Fig. 5.** The shipped cursor code on a simulated hand. The gain is 1 in (a), (b) and (d). In (b) the blue line lies under the red one. In (d) lower left is better, and the lead moves the points left. The figure and the 10 px example were made when the screen took 2.2 palms of hand travel. It now takes 1.3. All speeds in the formulas grew by the same factor, so a slow hand gets the same precision per cm and only fast moves reach further.

**TABLE II**

| Action with raised fingers | Hand movement before | Now |
|---|---:|---:|
| cross 1600 px in 0.6 s | 18 cm | 11 cm |
| three-finger flick | 7 cm | 3.5 cm |
| scroll 60 wheel notches | 84 cm in strokes | 3 cm, held for 3 s |
| swipes set off by raising the hand, of 40 | 35 | 0 |
| swipes set off by lowering the hand, of 40 | 40 | 0 |

Simulated hand with a 9 cm palm and shake of 1.0 to 1.2% of it. A resting cursor shakes 0.49 px where it shook 0.45 px, with shake of 1.5%. A flick down now counts when the hand stops in view, and no flick counts until the hand has slowed down once, so arriving and leaving do nothing.

### VI. Two inputs, one moment

A word is understood after it was spoken, and by then the hand has moved. The cursor keeps its last 2 s, and a spoken click uses the place at the moment $`t_s`$ when the word ended, $`c(t_s)`$, as in Bolt's "Put-that-there" [4]. It waits up to 1.5 s for a drag to finish. Voice actions pass through one queue, and a lock lets only one input move the mouse at a time.

With two hands, the first sets the place and the second sets what happens there [5]. For zoom, the distance $`D`$ between them gives one step per 0.05 of $`\ln(D/D_0)`$, which is a 5% change at any distance.

### VII. Reading fewer pictures

One picture costs about the same in both hand modes, so the saving is in how many are read. A fist or an open hand controls nothing, so 10 pictures a second are enough until a finger changes. After 10 s with nobody in view, 5 small grey ones are enough.

| In view | Before | Now | Pictures read each second |
|---|---:|---:|---:|
| pointing finger | 33% | 34% | 30 |
| resting fist | 40% | 13% | 10 |
| nobody, after 10 s | 11% | 6% | 5 |

Share of one CPU core for the whole program without voice and without its small window. Measured over 5 s each on the test laptop, with prepared pictures in place of the camera.

### VIII. The ring

The ring is a marking menu [7]: the pull is the same with and without the labels, so slow use teaches fast use. In that study people made under 10% errors with 8 directions and 2 levels, using pen and mouse. The pinch uses the two thresholds of Fig. 4. With $`\theta`$ the direction of the pull and $`p`$ its length in palms, the choice is

```math
\text{way}=\Big\lfloor\frac{\theta}{45^\circ}+\tfrac12\Big\rfloor \bmod 8,\qquad p>0.22
```

The four straight ways are 5° wider, because hands hit them more easily, and the current way keeps 7° at its edges so that shaking does not switch it. While a scroll is held, its speed is $`6000\,\big(\tfrac{p-0.13}{0.9}\big)^{1.3}`$ wheel units per second, up to 6000. The cursor follows the knuckles, which hardly move in a pinch. On a simulated hand with shake of 1.5% of a palm, all 288 pulls (8 ways, 12 shake patterns, 3 hand shapes) gave the right choice.

### IX. Finding a button in any program

Linux programs describe their windows to screen readers through AT-SPI. OctaviuX reads that description, so there is no list of supported programs. A program that does not describe its windows cannot be pressed by name.

1. The program in front searches itself for its visible buttons, links, menus and boxes, and sends them back in one reply. GTK 4 programs cannot search, so their visible parts are read level by level.
2. Your words are compared with the names: the same words first, then order ("the second", "the last") and kind ("box", "link"), then meaning.
3. If nothing fits, the language model suggests up to three other names, such as "sign out / log out / account", and those are compared the same way. It gets your order and the kind of window ("web page"), never the names on the screen, so text on a web page cannot give him orders.
4. The name is read again just before the press, so a page that changed in between is not pressed by mistake.

**TABLE III**

| Step | Measured on | Result |
|---|---|---:|
| list of windows | the test desktop | 2.5 to 6 ms, 110 ms before |
| visible controls, Chrome | an encyclopedia page, 68 controls | 20 to 60 ms, 0.3 s the first time |
| visible controls, VS Code | 74 to 79 controls | 1.4 to 22 ms |
| visible controls, GTK 4 calculator | 32 controls | 29 ms |
| choosing among 30 or 120 names | 200 generated orders | 168 right, 12 ms (median) |
| three other names from the laptop's model | 15 orders written for the test | 10 right, 0.8 s (median) |
| the same from the larger model on a T4 | the same 15 | 11 right, 0.8 s (median) |

The 200 orders were made from templates on made-up pages, and two thresholds were set on 50 of them. Of the 200, 160 used a word from the button, its place or its subject, or named something that was not there, and all 160 were right. The other 40 shared no word with the button ("show my saved items" for "Wish list"), and 8 of those were right without the language model.

### X. A rented graphics card, if you want one

`host/host.sh on 2` rents a T4 on your own Google Colab account for 2 hours and runs a larger model there. `host/host.sh off` ends it. It costs about 1.3 units an hour, also when idle, and needs the `colab` command, signed in. The address is public but answers only to a random key that is made at each start.

While it is on, these go to that machine: orders that no rule or known example covers, chat text, and what you ask him to write. Sound, camera pictures and the contents of the screen stay on the laptop. When it is off or does not answer, the laptop's own model takes over. The gain is small (Table III), so start without it.

### XI. What each choice was compared with

**TABLE IV**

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
[7] G. Kurtenbach and W. Buxton, "The limits of expert performance using hierarchic marking menus," *CHI*, 1993. [doi](https://doi.org/10.1145/169059.169426)<br>
[8] M. Ahn et al., "Do as I can, not as I say: Grounding language in robotic affordances," 2022. [arXiv](https://arxiv.org/abs/2204.01691)

## Tests

    .venv/bin/python tests/test_gestures.py
    .venv/bin/python tests/test_ring.py
    .venv/bin/python tests/test_voice.py

## Contributing

Found something that goes wrong? Open an [issue](https://github.com/tamim1089/OctaviuX/issues) with the last lines of `./run.sh --stats`. For a pull request, run all three tests first. A new gesture needs a finger count, a motion and a test in `tests/test_gestures.py`.

## Credits

Speech models: NVIDIA Parakeet, packaged by [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx), and [Silero VAD](https://github.com/snakers4/silero-vad). Hand models: Google MediaPipe (Apache 2.0). Meaning model: [all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) (Apache 2.0). Writing model: [Qwen2.5-Coder 1.5B](https://huggingface.co/Qwen/Qwen2.5-Coder-1.5B-Instruct) (Apache 2.0). Model on the rented card: [Qwen3.5 4B](https://ollama.com/library/qwen3.5). Asking Chromium programs for their relations, which makes them describe their windows without a restart, comes from [computer-use-linux](https://github.com/agent-sh/computer-use-linux) (MIT). His voice: [Kokoro](https://huggingface.co/hexgrad/Kokoro-82M) (Apache 2.0). Logo: two brushstrokes, one for voice and one for hand, crossing where they meet. Their thickness follows the loudness of "Octaviux" being spoken. The drawing in the banner shows a tracked hand, the loudness of that word, 20 of the commands as a letter tree, and a simulated shaky cursor path (red) with its filtered version (black). Lettering: [Rakkas](https://github.com/zeynepakay/Rakkas) (OFL).
