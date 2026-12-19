from functools import lru_cache

import numpy as np

MODES = ("Piyano", "Bateri", "Gitar")
PADS = ("Hi-hat", "Trampet", "Bas davul", "Tom", "Crash")
STRINGS = (40, 45, 50, 55, 59, 64)
LINES = tuple(range(260, 521, 52))
DRUM_Y = 402
LEFT, RIGHT = 50, 1070


def sample(wave):
    wave *= np.minimum(1, np.arange(len(wave))[::-1] / 882)
    return (wave * (0.55 / np.max(abs(wave)))).astype("float32")


@lru_cache(maxsize=1)
def sounds():
    bank = {}
    rng = np.random.default_rng(31)
    t = np.arange(44100) / 44100
    noise = rng.normal(size=len(t))
    metal = np.diff(noise, prepend=0)
    for i, (freq, decay, hiss) in enumerate(
        ((0, 31, 1), (184, 15, 0.6), (53, 8, 0.01), (112, 8, 0.06), (0, 4, 1))
    ):
        phase = 2 * np.pi * (freq * t + 2 * (1 - np.exp(-65 * t)))
        body = np.sin(phase) if freq else 0
        texture = noise if freq else metal
        bank[1, i] = sample((body + hiss * texture) * np.exp(-decay * t))
    t = np.arange(88200) / 44100
    for midi in range(40, 70):
        phase = 2 * np.pi * 440 * 2 ** ((midi - 69) / 12) * t
        wave = sum(
            np.sin(k * phase) * np.sin(k * 0.74) * np.exp(-(1.9 + k * 0.55) * t) / k
            for k in range(1, 11)
        )
        wave += rng.normal(size=len(t)) * 0.1 * np.exp(-120 * t)
        bank[2, midi] = sample(wave * np.minimum(1, t * 800))
    return bank


class Player:
    def __init__(self):
        self.previous = {}
        self.sides = {}
        self.last = {}

    def play(self, hands, mode, now, sound):
        current = {}
        for hand in hands:
            x, y = hand.skeleton[8]
            if not LEFT <= x < RIGHT:
                continue
            current[hand] = (x, y, now)
            old = self.previous.get(hand)
            if old is None or now - old[2] > 0.12 or abs(x - old[0]) > 145 or abs(y - old[1]) > 210:
                self.sides[hand] = {}
                old = current[hand]
            dx, dy, dt = x - old[0], y - old[1], now - old[2]
            lines = (DRUM_Y,) if mode == 1 else LINES
            for i, line in enumerate(lines):
                if abs(y - line) < 9:
                    continue
                below = y > line
                before = self.sides[hand].get(i)
                self.sides[hand][i] = below
                if before is None or before == below or dt <= 0 or abs(dx) > 2 * abs(dy) + 3:
                    continue
                speed = abs(dy) / dt
                if mode == 1:
                    pad = int((x - LEFT) // 204)
                    if not below or speed < 150 or abs(x - (LEFT + 102 + 204 * pad)) > 91:
                        continue
                    target, key = pad, pad
                else:
                    if speed < 65:
                        continue
                    target, key = i, STRINGS[i] + int((x - LEFT) // 170)
                if now - self.last.get(target, -1) >= 0.09:
                    sound.play((mode, key), min(1, 0.55 + speed / 1600))
                    self.last[target] = now
        self.previous = current
        self.sides = {h: self.sides[h] for h in current}
