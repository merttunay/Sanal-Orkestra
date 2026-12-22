import numpy as np

NAMES = ("orta", "yüzük", "serçe")


def unit(vector):
    return vector / max(np.linalg.norm(vector), 1e-6)


def select(candidates, excursion, profile):
    chosen = set(candidates)
    group = sorted(chosen.intersection((2, 3, 4)))
    if len(group) < 2 or group == [2, 4]:
        return chosen
    values = np.maximum(excursion[2:], 0)
    together = values[np.array(group) - 2]
    chord = len({press[0] for press in candidates.values()}) >= 3
    if together.min() >= (0.60 if chord else 0.96) * together.max():
        return chosen
    if profile is not None:
        match = profile @ unit(values)
        best = int(np.argmax(match))
        if best + 2 in group and match[best] > 0.975 and match[best] - np.partition(match, 1)[1] > 0.025:
            return chosen.difference(group) | {best + 2}
    for a, b in zip(group, group[1:]):
        if a not in chosen or b - a != 1:
            continue
        left, right = values[a - 2], values[b - 2]
        if min(left, right) >= 0.90 * max(left, right):
            continue
        chosen.discard(a if left < right else b)
    return chosen


class Calibration:
    def __init__(self):
        self.samples = []
        self.direction = None
        self.reset()

    def reset(self):
        self.rest = []
        self.start = None
        self.peak = np.zeros(3)
        self.baseline = None
        self.last = -1

    def step(self, observations, now, profiles):
        index = len(self.samples)
        if len(observations) != 1:
            if observations or self.start is not None or now - self.last > 0.16:
                self.reset()
            return "Elini kameraya göster" if not observations else "Sadece ayarlayacağın eli göster"
        hand = observations[0]
        direction = hand.direction
        heights = hand.heights[2:] / hand.scale
        if self.direction is not None and self.direction != direction:
            self.reset()
            return "Aynı eli aynı yönde tut"
        if now - self.last > 0.16:
            self.reset()
        self.last = now
        if self.baseline is None:
            self.rest.append(heights)
            self.rest = self.rest[-10:]
            if len(self.rest) == 10 and np.ptp(self.rest, axis=0).max() < 0.11:
                self.baseline = np.median(self.rest, axis=0)
                self.direction = direction
            return f"Elini sabit tut ({len(self.rest)}/10) · C ile iptal" if len(self.rest) < 10 or self.baseline is not None else "Elini daha sabit tut · C ile iptal"
        change = np.maximum(0, heights - self.baseline)
        if self.start is None:
            if change[index] < 0.10:
                return f"{index + 1}/3   {NAMES[index].capitalize()} parmağını indirip kaldır"
            self.start = now
        self.peak = np.maximum(self.peak, change)
        if now - self.start > 2.5:
            self.reset()
            return "Elini ilk konuma getir"
        if change[index] < 0.055 and now - self.start > 0.07:
            if self.peak[index] >= 0.13 and self.peak[index] >= 0.62 * self.peak.max():
                self.samples.append(unit(self.peak))
            self.reset()
            if len(self.samples) == 3:
                profiles[direction] = np.array(self.samples)
                return None
            return "Elini sabit tut"
        return "Parmağını kaldır"
