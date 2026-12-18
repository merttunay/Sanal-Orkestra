import struct
from collections import deque
from pathlib import Path

import numpy as np


def tone(n):
    t = np.arange(88200) / 44100
    phase = 2 * np.pi * 440 * 2 ** ((n - 9) / 12) * t
    wave = sum(
        a * np.sin(k * phase) * np.exp(-(1.4 + k * 0.6) * t)
        for k, a in enumerate([1, 0.48, 0.24, 0.1, 0.06], 1)
    )
    wave += 0.28 * np.sin(phase * 0.998) * np.exp(-2 * t)
    return (0.21 * wave * np.minimum(1, t * 250) * np.minimum(1, (2 - t) * 10)).astype("float32")


def chunks(data):
    start = 0
    while start + 8 <= len(data):
        key, size = struct.unpack_from("<4sI", data, start)
        block = data[start + 8 : start + 8 + size]
        if key == b"LIST":
            yield block[:4], block[4:]
        else:
            yield key, block
        start += 8 + size + size % 2


def soundbank():
    path = Path("/System/Library/Components/CoreAudio.component/Contents/Resources/gs_instruments.dls")
    bank = dict(chunks(path.read_bytes()[12:]))
    piano = dict(chunks(next(v for k, v in chunks(bank[b"lins"]) if k == b"ins ")))
    sounds = {}
    for kind, region in chunks(piano[b"lrgn"]):
        if kind != b"rgn ":
            continue
        r = dict(chunks(region))
        lo, hi = struct.unpack_from("<HH", r[b"rgnh"])
        if hi < 48 or lo > 72:
            continue
        root, cents = struct.unpack_from("<Hh", r[b"wsmp"], 4)
        loop, size = struct.unpack_from("<II", r[b"wsmp"], 28)
        index = struct.unpack_from("<I", r[b"wlnk"], 8)[0]
        pos = struct.unpack_from("<I", bank[b"ptbl"], 8 + 4 * index)[0]
        sample = dict(chunks(next(chunks(bank[b"wvpl"][pos:]))[1]))
        fmt, ch, rate, _, _, bits = struct.unpack_from("<HHIIHH", sample[b"fmt "])
        if (fmt, ch, bits) != (1, 1, 8) or not size:
            raise ValueError()
        wave = np.frombuffer(sample[b"data"], np.uint8).astype(float) - 128
        wave /= max(1, np.max(np.abs(wave)))
        t = np.arange(132300) / 44100
        for midi in range(max(lo, 48), min(hi, 72) + 1):
            x = t * rate * 2 ** ((midi - root + cents / 100) / 12)
            x = np.where(x < loop, x, loop + (x - loop) % size)
            y = np.interp(x, np.arange(len(wave)), wave)
            y *= 0.42 * np.exp(-1.3 * t) * np.minimum(1, (3 - t) * 12)
            sounds[midi - 48] = y.astype("float32")
    return [sounds[i] for i in range(25)]


class Sound:
    def __init__(self):
        try:
            self.samples = soundbank()
            print("Mac piyano sesleri", len(self.samples))
        except (OSError, KeyError, ValueError, struct.error, StopIteration, IndexError):
            self.samples = [tone(i - 12) for i in range(25)]
            print("Sentez piyano")
        self.events = deque()
        self.voices = []

        self.release_curve = np.exp(-np.arange(8300) / 1300).astype("float32")

    def play(self, n, gain=0.84, held=False):
        self.events.append(("play", n, float(gain), held))

    def release(self, n):
        self.events.append(("release", n, 0, False))

    def mute(self):
        self.events.append(("mute", None, 0, False))

    def audio(self, out, frames, timing, status):
        while self.events:
            action, n, gain, held = self.events.popleft()
            self.apply(action, n, gain, held)
        self.mix(out, frames)

    def apply(self, action, n, gain, held):
        for voice in self.voices:
            if action == "mute" or (voice[0] == n and action in ("play", "release")):
                voice[3] = 0
                if action in ("mute", "play") and voice[4] is None:
                    voice[4] = 0
        if action == "play":
            self.voices.append([n, 0, gain, None if held else 23500, None])

    def mix(self, out, frames):
        out.fill(0)
        active = []
        for voice in self.voices[-40:]:
            n, index, gain, stop, fade = voice
            wave = self.samples[n]
            if fade is None and stop is not None and index >= stop:
                fade = 0
            part = wave[index : index + frames]
            if fade is not None:
                envelope = self.release_curve[fade : fade + len(part)]
                part = part[: len(envelope)] * envelope
                voice[4] = fade + frames
                if not len(part):
                    continue
            out[: len(part), 0] += part * gain
            voice[1] = index + frames
            if voice[1] < len(wave):
                active.append(voice)
        self.voices = active
        np.tanh(out, out=out)
