from bisect import bisect_right

PIANO, DRUMS, GUITAR = range(3)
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
INDEX_TIP, INDEX_JOINT = 8, 7
MIN_HIT_INTERVAL = 0.055


def velocity(speed):
    return min(1.0, 0.18 + speed / 1750)


def crossings(anchors, lines, x, y, now, joint):
    hits = []
    for i, line in enumerate(lines):
        if abs(y - line) < 8:
            continue
        old = anchors.get(i)
        anchors[i] = (x, y, now, joint)
        if old is None:
            continue
        old_x, old_y, old_time, old_joint = old
        if (old_y > line) == (y > line):
            continue
        dx, dy, dt = x - old_x, y - old_y, now - old_time
        if not 0 < dt <= 0.21 or abs(dx) > 1.4 * abs(dy) + 4:
            continue
        if (joint - old_joint) / dy < 0.15:
            continue
        fraction = (line - old_y) / dy
        hit_time = old_time + fraction * dt
        hit_x = old_x + fraction * dx
        hits.append((hit_time, i, hit_x, dy / dt))
    return sorted(hits)


def chord_at(hands):
    for hand in hands:
        x, y = hand.skeleton[INDEX_TIP]
        if abs(y - CHORD_Y) <= 32:
            for name, center in CHORD_X.items():
                if abs(x - center) <= 94:
                    return name
    return None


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
        chosen = chord_at(hands)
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
        pad = min(range(len(PAD_X)), key=lambda i: abs(x - PAD_X[i]))
        radius = abs(x - PAD_X[pad])
        if speed < 145 or radius > 91 or now - self.last.get(pad, -1) < MIN_HIT_INTERVAL:
            return
        key = pad + 5 if pad < 2 and radius >= 61 else pad
        strength = velocity(speed)
        sound.play((DRUMS, key), strength)
        self.last[pad] = now
        self.impact[pad] = (x, strength)

    def strum(self, hits, now, sound):
        start = None
        for time, i, x, speed in hits:
            if abs(speed) < 65 or now - self.last.get(i, -1) < MIN_HIT_INTERVAL:
                continue
            fret = CHORDS[self.chord][i] if self.chord else bisect_right(FRETS, x) - 1
            if fret < 0:
                continue
            if start is None:
                start = time
            delay = min(0.035, time - start)
            sound.play((GUITAR, STRINGS[i] + fret), velocity(abs(speed)), string=i, delay=delay)
            self.last[i] = now + delay
            self.impact[i] = (x, speed)

    def play(self, hands, mode, now, sound):
        if mode == GUITAR:
            self.grip(hands, now, sound)
        lines = LINES if mode == GUITAR else (DRUM_Y,)
        current = {}
        for hand in hands:
            x, y = hand.skeleton[INDEX_TIP]
            if not LEFT <= x < RIGHT or (mode == GUITAR and y < 192):
                continue
            current[hand] = (x, y, now, hand.direction, hand.scale)
            if hand not in self.previous or self.tracking_lost(hand, x, y, now):
                self.anchors[hand] = {}
            joint = hand.skeleton[INDEX_JOINT, 1]
            hits = crossings(self.anchors[hand], lines, x, y, now, joint)
            if mode == GUITAR:
                self.strum(hits, now, sound)
            elif hits:
                _, _, hit_x, speed = hits[0]
                self.drum(hit_x, speed, now, sound)
        self.previous = current
        self.anchors = {hand: self.anchors[hand] for hand in current}

    def tracking_lost(self, hand, x, y, now):
        old_x, old_y, old_time, direction, scale = self.previous[hand]
        return (
            now - old_time > 0.12
            or abs(x - old_x) > 145
            or abs(y - old_y) > 210
            or hand.direction != direction
            or abs(hand.scale - scale) > 0.35 * scale
        )
