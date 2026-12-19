from collections import deque
from dataclasses import dataclass

import numpy as np

from calgilar import DRUMS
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
        self.alternate = set()
        self.events = deque()
        self.voices = []
        self.release_curve = np.exp(-np.arange(8300) / 1300).astype("float32")

    def play(self, note, gain=0.84, *, string=None, delay=0):
        group = note
        if string is not None:
            group = ("tel", string)
        elif isinstance(note, tuple) and note[0] == DRUMS:
            group = "hi-hat" if note[1] in (0, 5) else None

        samples = self.bank[note]
        level = 1 if gain >= 0.62 else 0
        if len(samples) == 4:
            if note in self.alternate:
                level += 2
                self.alternate.remove(note)
            else:
                self.alternate.add(note)
        voice = Voice(note, samples[level], float(gain), group, -round(delay * RATE))
        self.events.append(("play", note, voice))

    def release(self, note):
        self.events.append(("release", note, None))

    def mute(self):
        self.events.append(("mute", None, None))

    def audio(self, out, frames, timing, status):
        while self.events:
            action, note, new = self.events.popleft()
            group = new.group if new else note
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
        for voice in self.voices[-40:]:
            skip = max(0, -voice.position)
            start = max(0, voice.position)
            voice.position += frames
            if skip >= frames:
                active.append(voice)
                continue
            part = voice.wave[start : start + frames - skip]
            if voice.fade is not None:
                envelope = self.release_curve[voice.fade : voice.fade + len(part)]
                part = part[: len(envelope)] * envelope
                voice.fade += frames
            if len(part):
                out[skip : skip + len(part), 0] += part * voice.gain
                if voice.position < len(voice.wave):
                    active.append(voice)
        np.tanh(out, out=out)
        self.voices = active
