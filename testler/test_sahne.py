import numpy as np
from test_sira import hand, model

from kamera import measure
from klavye import Aim
from tuslar import Keyboard


def series(style, fps):
    rng = np.random.default_rng(27)
    test = np.array([[420 + i * 47, 470] for i in range(5)], float)
    pts = hand(test)
    center = pts[0].copy()
    p = pts - center
    kb = Keyboard()
    events = []
    for t in np.arange(0, 3.3, 1 / fps):
        xy = pts.copy()
        if style == "rotate":
            a = 0.49 * np.sin(2 * np.pi * 1.7 * t)
            xy = p @ np.array([[np.cos(a), np.sin(a)], [-np.sin(a), np.cos(a)]]) + center
        if style == "zoom":
            xy = p * (1 + 0.26 * np.sin(2 * np.pi * 1.7 * t)) + center
        if style == "move":
            xy = xy + np.array([230 * np.sin(2 * np.pi * 0.55 * t), 42 * np.cos(2 * np.pi * 1.8 * t)])
        obs = measure(xy + rng.normal(0, 1, xy.shape))
        if style in ("alternate", "arp", "pair"):
            period = 0.155 if style != "pair" else 0.45
            order = [2, 3] if style == "alternate" else [0, 1, 2, 3, 4, 3, 2, 1]
            ds = np.zeros(5)
            for k in range(18 if style != "pair" else 6):
                v = np.clip(min(t - 0.24 - k * period, 0.24 + k * period + 0.20 - t) / 0.087, 0, 1)
                if style == "pair":
                    ds[2:4] = np.maximum(ds[2:4], [34 * v, 31 * v])
                else:
                    ds[order[k % len(order)]] = max(ds[order[k % len(order)]], v * 36)
            obs = model(test, ds)
        _, hs = kb.step([obs], t)
        events.extend(hs)
    return events


for fps in (15, 24, 30, 60):
    for style, expected in [
        ("rotate", []),
        ("zoom", []),
        ("move", []),
        ("alternate", [11, 12] * 9),
        ("arp", [9, 11, 11, 12, 14, 12, 11, 11] * 2 + [9, 11]),
        ("pair", [11, 12] * 6),
    ]:
        events = series(style, fps)
        assert events == expected, (fps, style, events)
print("OK: 24 wrist, scale, movement, trill, arpeggio and chord sequences")

changes = 0
for fps in (15, 24, 30, 60):
    rng = np.random.default_rng(42)
    for _ in range(30):
        aim = Aim()
        last = None
        for i in range(3 * fps):
            current = aim.follow(np.array([596.0, 434.0]) + rng.normal(0, 5, 2), i / fps)
            changes += int(last is not None and last != current)
            last = current
        for i in range(1 + round(fps * 0.07)):
            current = aim.follow(np.array([704.0, 470.0]), 3 + i / fps)
            if current == 16:
                break
        assert current == 16
assert changes <= 8, changes
print("120 noisy boundary trials, switches:", changes)
