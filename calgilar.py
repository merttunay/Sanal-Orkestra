from bisect import bisect_right

MODES = ("Piyano", "Bateri", "Gitar")
PADS = ("Hi-hat", "Trampet", "Bas davul", "Tom", "Crash")
STRINGS = (40, 45, 50, 55, 59, 64)
LINES = tuple(range(260, 521, 52))
DRUM_Y = 402
LEFT, RIGHT = 50, 1070
PAD_X = tuple(range(152, RIGHT, 204))
FRETS = (LEFT, 213, 403, 583, 754, 916, RIGHT)
CHORDS = {
    "Em": (0, 2, 2, 0, 0, 0),
    "G": (3, 2, 0, 0, 0, 3),
    "C": (-1, 3, 2, 0, 1, 0),
    "D": (-1, -1, 0, 2, 3, 2),
    "Am": (-1, 0, 2, 2, 1, 0),
}
CHORD_X = dict(zip(CHORDS, PAD_X, strict=True))
CHORD_Y = 145


def velocity(speed):
    return min(1.0, 0.18 + speed / 1750)


def crossings(anchors, lines, x, y, now, joint):
    hits = []
    for i, line in enumerate(lines):
        if abs(y - line) < 8:
            continue
        old = anchors.get(i)
        anchors[i] = (x, y, now, joint)
        if old is None or (old[1] > line) == (y > line):
            continue
        dx, dy, dt = x - old[0], y - old[1], now - old[2]
        if not 0 < dt <= 0.21 or abs(dx) > 1.4 * abs(dy) + 4:
            continue
        if (joint - old[3]) * dy < 0.15 * dy * dy:
            continue
        fraction = (line - old[1]) / dy
        hits.append((old[2] + fraction * dt, i, old[0] + fraction * dx, dy / dt))
    return sorted(hits)


class Player:
    def __init__(self):
        self.previous = {}
        self.anchors = {}
        self.last = {}
        self.impact = {}
        self.chord = None
        self.candidate = None
        self.since = 0
        self.contact = -1

    def grip(self, hands, now, sound):
        chosen = None
        for hand in hands:
            x, y = hand.skeleton[8]
            if abs(y - CHORD_Y) <= 32:
                chosen = next((name for name, cx in CHORD_X.items() if abs(x - cx) <= 94), None)
                if chosen:
                    break
        if chosen != self.candidate:
            self.candidate, self.since = chosen, now
        if chosen is not None:
            self.contact = now
        old = self.chord
        if chosen and now - self.since >= 0.09:
            self.chord = chosen
        elif now - self.contact > 0.10:
            self.chord = None
        if old != self.chord:
            sound.mute()
            self.last.clear()

    def drum(self, x, speed, now, sound):
        pad = min(range(5), key=lambda i: abs(x - PAD_X[i]))
        radius = abs(x - PAD_X[pad])
        if speed < 145 or radius > 91 or now - self.last.get(pad, -1) < 0.055:
            return
        key = pad + 5 if pad < 2 and radius >= 61 else pad
        strength = velocity(speed)
        sound.play((1, key), strength)
        self.last[pad] = now
        self.impact[pad] = (x, strength)

    def strum(self, hits, now, sound):
        start = None
        for time, i, x, speed in hits:
            if abs(speed) < 65 or now - self.last.get(i, -1) < 0.055:
                continue
            fret = CHORDS[self.chord][i] if self.chord else bisect_right(FRETS, x) - 1
            if fret < 0:
                continue
            if start is None:
                start = time
            delay = min(0.035, time - start)
            sound.play((2, STRINGS[i] + fret), velocity(abs(speed)), string=i, delay=delay)
            self.last[i] = now + delay
            self.impact[i] = (x, speed)

    def play(self, hands, mode, now, sound):
        if mode == 2:
            self.grip(hands, now, sound)
        current = {}
        for hand in hands:
            x, y = hand.skeleton[8]
            if not LEFT <= x < RIGHT or (mode == 2 and y < 192):
                continue
            current[hand] = (x, y, now, hand.direction, hand.scale)
            old = self.previous.get(hand)
            if (
                old is None
                or now - old[2] > 0.12
                or abs(x - old[0]) > 145
                or abs(y - old[1]) > 210
                or hand.direction != old[3]
                or abs(hand.scale - old[4]) > 0.35 * old[4]
            ):
                self.anchors[hand] = {}
            lines = (DRUM_Y,) if mode == 1 else LINES
            hits = crossings(self.anchors[hand], lines, x, y, now, hand.skeleton[7, 1])
            if mode == 1 and hits:
                self.drum(hits[0][2], hits[0][3], now, sound)
            elif mode == 2:
                self.strum(hits, now, sound)
        self.previous = current
        self.anchors = {h: self.anchors[h] for h in current}
