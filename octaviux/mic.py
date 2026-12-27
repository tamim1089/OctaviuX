"""The microphones: all of them, echo cancelled, cut into sentences.

Rumble is filtered out, dead microphones are found and left out, and the laptop's own sound
(music, videos) is subtracted by the WebRTC echo canceller running in a private PipeWire
process that ends with OctaviuX. Nothing is written to disk.
"""
import os
import re
import subprocess
import tempfile
import threading
import time
from collections import deque

import numpy as np
import sherpa_onnx
from scipy.signal import butter, sosfilt, sosfilt_zi

RATE, BLOCK = 16000, 512                                    # 32 ms blocks, what the speech detector wants
ECHO = """context.properties = {{ log.level = 0 }}
context.spa-libs = {{ audio.convert.* = audioconvert/libspa-audioconvert support.* = support/libspa-support }}
context.modules = [
  {{ name = libpipewire-module-rt args = {{ }} flags = [ ifexists nofail ] }}
  {{ name = libpipewire-module-protocol-native }} {{ name = libpipewire-module-client-node }}
  {{ name = libpipewire-module-adapter }}
  {{ name = libpipewire-module-echo-cancel args = {{
    monitor.mode = true audio.rate = 48000 audio.channels = {ch} audio.position = [ {pos} ]
    aec.args = {{ webrtc.noise_suppression = false webrtc.gain_control = false webrtc.high_pass_filter = false }}
    capture.props = {{ node.name = "octaviux.capture" target.object = "{src}" node.passive = true }}
    source.props = {{ node.name = "octaviux.mic" node.description = "OctaviuX microphone" priority.session = 1 }}
    playback.props = {{ node.name = "octaviux.unused" }}
    sink.props = {{ node.name = "octaviux.heard" }} }} }} ]
"""


def sh(*a):
    return subprocess.run(a, capture_output=True, text=True, timeout=3).stdout


class Mic:
    def __init__(self, vad_model, echo=True):
        self.src = (re.findall(r"Default Source: (\S+)", sh("pactl", "info")) or [""])[0]
        spec = next((r for r in sh("pactl", "list", "short", "sources").splitlines() if self.src and self.src in r), "")
        m = re.search(r"(\d+)ch", spec)
        if not m:
            raise RuntimeError("No microphone found.")
        self.ch = min(int(m[1]), 8)
        self.aec = self._echo() if echo else None
        self.p = subprocess.Popen(["parec", "-d", "octaviux.mic" if self.aec else self.src, "--format=float32le", "--raw",
                                   f"--rate={RATE}", f"--channels={self.ch}", "--latency-msec=20", "--client-name=OctaviuX"],
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        c = sherpa_onnx.VadModelConfig()
        c.silero_vad.model, c.silero_vad.window_size, c.sample_rate = str(vad_model), BLOCK, RATE
        c.silero_vad.threshold, c.silero_vad.min_silence_duration, c.silero_vad.min_speech_duration = 0.5, 0.05, 0.05
        self.vad = sherpa_onnx.VoiceActivityDetector(c, buffer_size_in_seconds=20)
        self.sos = butter(2, 80, "high", fs=RATE, output="sos")
        self.zi = np.repeat(sosfilt_zi(self.sos)[:, None], self.ch, 1) * 0
        self.power = np.zeros(self.ch)
        self.level = 0.0

    def _echo(self):
        f = tempfile.NamedTemporaryFile("w", suffix=".conf", prefix="octaviux-", delete=False)
        f.write(ECHO.format(ch=self.ch, pos=" ".join(f"AUX{i}" for i in range(self.ch)), src=self.src))
        f.close()
        try:
            p = subprocess.Popen(["pipewire", "-c", f.name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            for _ in range(20):
                time.sleep(0.05)
                if p.poll() is not None:
                    return None
                if "octaviux.mic" in sh("pactl", "list", "short", "sources"):
                    return p
            p.terminate()
        except OSError:
            pass
        finally:
            os.unlink(f.name)
        return None

    def read(self):
        """Next 32 ms from every microphone, or None when the microphone went away."""
        b = self.p.stdout.read(BLOCK * self.ch * 4)
        if len(b) < BLOCK * self.ch * 4:
            return None
        x = np.frombuffer(b, np.float32).reshape(-1, self.ch).T
        x, self.zi = sosfilt(self.sos, x, axis=1, zi=self.zi)
        self.power += 0.1 * ((x ** 2).mean(1) - self.power)
        return x.astype(np.float32)

    def live(self):
        """Indexes of microphones that give sound (some laptops report dead ones)."""
        return np.flatnonzero(self.power > self.power.max() * 1e-3)

    def speaking(self, x):
        """True while somebody talks."""
        y = x[self.live()].mean(0)
        self.level = float(np.sqrt((y ** 2).mean()))
        self.vad.accept_waveform((y * min(30.0, 0.05 / max(self.level, 1e-4)) if self.level > 1e-4 else y).tolist())
        while not self.vad.empty():
            self.vad.pop()
        return self.vad.is_speech_detected()

    def close(self):
        for p in (self.p, self.aec):
            if p and p.poll() is None:
                p.terminate()
