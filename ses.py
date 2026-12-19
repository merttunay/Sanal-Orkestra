from collections import deque
from dataclasses import dataclass

import numpy as np

from ornekler import RATE, library


@dataclass
class Voice:
    key: object
    wave: np.ndarray
    gain: float
    group: object
    position: int = 0
    fade: int | None = None


class Sound:
    def __init__(self):
        self.bank, self.sources = library()
        self.samples = [self.bank[n][1] for n in range(25)]
        self.alternate = set()
        self.events = deque()
        self.voices = []
        self.release_curve = np.exp(-np.arange(8300) / 1300).astype("float32")

    def play(self, n, gain=0.84, *, string=None, delay=0):
        group = n
        if string is not None:
            group = ("tel", string)
        elif n in ((1, 0), (1, 5)):
            group = "hi-hat"
        elif isinstance(n, tuple) and n[0] == 1:
            group = None
        level = int(gain >= 0.62)
        if len(self.bank[n]) == 4:
            if n in self.alternate:
                level += 2
            self.alternate.symmetric_difference_update((n,))
        wave = self.bank[n][level]
        voice = Voice(n, wave, float(gain), group, -round(delay * RATE))
        self.events.append(("play", n, voice))

    def release(self, n):
        self.events.append(("release", n, None))

    def mute(self):
        self.events.append(("mute", None, None))

    def audio(self, out, frames, timing, status):
        while self.events:
            action, n, new = self.events.popleft()
            group = new.group if new else n
            for voice in self.voices:
                if action == "mute" or (group is not None and group == voice.group):
                    if voice.position < 0:
                        voice.position = len(voice.wave)
                    elif voice.fade is None:
                        voice.fade = 0
            if new:
                self.voices.append(new)
        self.mix(out, frames)

    def mix(self, out, frames):
        out.fill(0)
        active = []
        for v in self.voices[-40:]:
            skip = max(0, -v.position)
            start = max(0, v.position)
            v.position += frames
            if skip >= frames:
                active.append(v)
                continue
            part = v.wave[start : start + frames - skip]
            if v.fade is not None:
                envelope = self.release_curve[v.fade : v.fade + len(part)]
                part = part[: len(envelope)] * envelope
                v.fade += frames
            if len(part):
                out[skip : skip + len(part), 0] += part * v.gain
                if v.position < len(v.wave):
                    active.append(v)
        np.tanh(out, out=out)
        self.voices = active
