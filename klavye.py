from math import tau

import numpy as np

W, H = 1120, 630
TOP = 304
LENGTH = 228
DARK_LENGTH = 130
LEFT = 20
WIDTH = 72
WHITE = [i for i in range(25) if i % 12 in (0, 2, 4, 5, 7, 9, 11)]
BLACK = [i for i in range(25) if i not in WHITE]
NAMES = "Do Do# Re Re# Mi Fa Fa# Sol Sol# La La# Si".split()
LETTERS = "awsedftgyhujk"
KEYS = {
    n: (LEFT + 1 + i * WIDTH, TOP, LEFT + (i + 1) * WIDTH - 2, TOP + LENGTH - 1)
    for i, n in enumerate(WHITE)
}
for n in BLACK:
    cx = LEFT + WIDTH * WHITE.index(n + 1)
    KEYS[n] = (cx - 21, TOP, cx + 21, TOP + DARK_LENGTH - 1)


def note(n):
    return NAMES[n % 12] + str(3 + n // 12)


def key_at(x, y):
    if not (LEFT <= x < LEFT + WIDTH * len(WHITE) and TOP <= y < TOP + LENGTH):
        return None
    if y < TOP + DARK_LENGTH:
        for n in BLACK:
            a, _, b, _ = KEYS[n]
            if a <= x <= b:
                return n
    return WHITE[int((x - LEFT) // WIDTH)]


def hover(x, y, old=None):
    if not (LEFT <= x < LEFT + WIDTH * len(WHITE) and TOP - 18 <= y < TOP + LENGTH + 5):
        return None
    y = max(TOP, min(TOP + LENGTH - 1, y))
    if old in BLACK:
        a, _, b, d = KEYS[old]
        if a - 6 <= x <= b + 6 and y <= d + 8:
            return old
    n = key_at(x, y)
    if old in WHITE:
        a, _, b, _ = KEYS[old]
        if a - 7 <= x <= b + 7:
            if n in WHITE:
                return old
            u, _, v, d = KEYS[n]
            if y > d - 5 or x < u + 4 or x > v - 4:
                return old
    return n


class Aim:
    def __init__(self):
        self.xy = None
        self.note = None
        self.last = None
        self.candidate = None
        self.since = 0

    def follow(self, point, now):
        if self.xy is None or now - self.last > 0.12:
            self.xy = np.asarray(point, dtype=float).copy()
            self.velocity = np.zeros(2)
            self.raw = self.xy.copy()
            self.note = hover(*point)
            self.candidate = self.note
            self.since = now
        else:
            dt = max(0.001, now - self.last)
            speed = (point - self.raw) / dt
            self.raw = point.copy()
            self.velocity += (speed - self.velocity) * (tau * 1.35 * dt / (1 + tau * 1.35 * dt))
            change = np.linalg.norm(self.velocity)
            cutoff = 1.10 + 0.027 * max(0.0, change - 48)
            rate = tau * dt * cutoff
            self.xy += (point - self.xy) * (rate / (rate + 1))
            probe = point if change > 140 else self.xy
            n = hover(*probe, self.note)
            if n != self.candidate:
                self.candidate = n
                self.since = now
            if n is None or self.note is None or now - self.since >= 0.022:
                self.note = n
        self.last = now
        return self.note


CHORDS = {
    (0, 4, 7): "majör",
    (0, 3, 7): "minör",
    (0, 3, 6): "eksilmiş",
    (0, 4, 8): "artırılmış",
    (0, 2, 7): "sus2",
    (0, 5, 7): "sus4",
    (0, 4, 7, 10): "7",
    (0, 4, 7, 11): "maj7",
    (0, 3, 7, 10): "min7",
    (0, 3, 6, 10): "min7♭5",
    (0, 3, 6, 9): "dim7",
}


def chord(notes):
    if not notes:
        return ""
    pcs = {n % 12 for n in notes}
    if len(pcs) < 3 or len(pcs) > 4:
        return ""
    bass = min(notes) % 12
    for root in sorted(pcs, key=lambda p: (p - bass) % 12):
        shape = tuple(sorted((p - root) % 12 for p in pcs))
        if shape in CHORDS:
            label = NAMES[root] + " " + CHORDS[shape]
            return label if root == bass else label + " / " + NAMES[bass]
    return ""
