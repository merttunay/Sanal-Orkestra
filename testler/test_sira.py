from types import SimpleNamespace

import numpy as np

from gorunum import draw
from kamera import measure
from klavye import BLACK, KEYS, H, W, key_at
from konser import Concert
from tuslar import Keyboard


def hand(xy, press=None, direction=1):
    tips = np.asarray(xy, float)
    center = np.mean(tips, axis=0)
    points = np.zeros((21, 2))
    points[0] = center + [0, 132]
    for i, tip in enumerate(tips):
        base = center + [(i - 2) * 33 * direction, 58]
        end = tip + [0, 0 if press is None else press[i]]
        points[4 * i + 1 : 4 * i + 5] = np.linspace(base, end, 4)
    return points


def result(*arrays):
    return SimpleNamespace(
        hand_landmarks=[[SimpleNamespace(x=x / W, y=y / H) for x, y in p] for p in arrays]
    )


def model(xy, d=None):
    p = hand(xy)
    if d is not None:
        p[4::4, 1] += d
        p[3::4, 1] += 0.72 * np.array(d)
        p[2::4, 1] += 0.35 * np.array(d)
    return measure(p)


def hits(seq, fps=30):
    kb = Keyboard()
    events = []
    for i, obs in enumerate(seq):
        hands, keys = kb.step([obs], i / fps)
        if keys:
            events.append(sorted(keys))
    return events


base = np.array([[416, 470], [452, 386], [560, 470], [596, 383], [704, 469]], float)
blank = np.full((H, W, 3), (106, 115, 121), np.uint8)
steps = [0] * 7 + [6, 16, 28, 33, 33, 19, 6, 0, 0, 0, 0, 0]


def play(xy, indices):
    return [model(xy, [v if k in indices else 0 for k in range(5)]) for v in steps]


if __name__ == "__main__":
    assert [key_at(*p) for p in base] == [9, 10, 12, 13, 16]
    assert hits(play(base, [1, 2])) == [[10, 12]]
    assert hits(play(base, [0, 3, 4])) == [[9, 13, 16]]
    assert hits(play(base, [0, 1, 2])) == [[9, 10, 12]]
    for i, n in enumerate([9, 10, 12, 13, 16]):
        assert hits(play(base, [i])) == [[n]]
    for n in BLACK:
        x, _, r, b = KEYS[n]
        for px in (x + 1, (x + r) // 2, r - 1):
            edge = base.copy()
            edge[1] = [px, b - 3]
            assert hits(play(edge, [1])) == [[n]], (n, px, hits(play(edge, [1])))
            edge[1, 1] = b + 6
            assert hits(play(edge, [1])) == [[key_at(px, b + 6)]]
    kb = Keyboard()
    for i in range(180):
        xy = base.copy()
        xy[1, 1] = 430 + 4 * np.sin(i * 0.9)
        tracks, notes = kb.step([model(xy)], i / 30)
        assert tracks[0].targets[1] == 10 and not notes
    for k in range(8):
        xy[1, 1] = 474
        tracks, notes = kb.step([model(xy)], (k + 180) / 30)
        assert not notes
    assert tracks[0].targets == [9, 11, 12, 13, 16]
    kb = Keyboard()
    seq = play(base, [1])[:12]
    for i in range(10):
        xy = base.copy()
        xy[2, 0] += min(i * 10, 72)
        seq.append(model(xy, [0, 32, 0, 0, 0]))
    for v in steps:
        seq.append(model(xy, [0, 32, v, 0, 0]))
    notes = []
    for i, obs in enumerate(seq):
        hands, h = kb.step([obs], i / 30)
        notes.extend(h)
        if i >= 11:
            assert hands[0].targets[1] == 10
    assert notes == [10, 14], notes
    assert 1 in hands[0].held
    app = Concert()
    other = base.copy()
    other[:, 0] = 1080 - other[:, 0] + 260
    left = base.copy()
    left[:, 0] -= 270
    for i in range(8):
        arrays = (hand(left), hand(other, direction=-1))
        controllers, events = app.keyboard.detect(result(*arrays[:: (-1) ** i]), i / 30, blank)
        assert not events
        assert len(controllers) == 2 and all(h.skeleton.shape == (21, 2) for h in controllers)
        app.perform(controllers, events)
        frame = blank.copy()
        draw(frame, app, controllers, i / 30)
    app.key("v")
    assert not app.show_hand
    app.key(" ")
    assert app.keyboard.shift == 4
    app.key("0")
    assert app.keyboard.shift == 0
    app.key("c")
    assert app.keyboard.calibration
    app.key("c")
    assert not app.keyboard.calibration
    print(
        "OK: simultaneous white/black, all black boundaries, individual moves during a held note, two hands, alignment"
    )

    app.keyboard = Keyboard()
    for i, obs in enumerate(play(base, [1])[:12]):
        controllers, events = app.keyboard.step([obs], i / 30)
        app.perform(controllers, events)
    assert set(app.down) == {10}
    for i in (12, 13):
        controllers, events = app.keyboard.step([], i / 30)
        app.perform(controllers, events)
        assert set(app.down) == {10}
    controllers, events = app.keyboard.step([model(base, [0, 32, 0, 0, 0])], 14 / 30)
    app.perform(controllers, events)
    assert set(app.down) == {10} and not events
    for i in range(15, 21):
        controllers, events = app.keyboard.step([], i / 30)
        app.perform(controllers, events)
    assert not app.down
    print("OK: held note survives transient hand loss and releases after timeout")

    for fps, tempos in (
        (15, [60, 90, 120]),
        (24, [60, 90, 120]),
        (30, [60, 90, 120, 150, 180]),
        (60, [60, 90, 120, 150, 180]),
    ):
        for bpm in tempos:
            interval = 30 / bpm
            times = np.arange(0, 6 * interval + 0.18, 1 / fps)
            phase = np.clip(((times - 0.18) % interval) / (0.8 * interval), 0, 1)
            drops = np.where(times < 0.18, 0, 36 * np.sin(np.pi * phase) ** 2)
            events = hits([model(base, [0, 0, v, 0, 0]) for v in drops], fps)
            assert events == [[12]] * 6, (fps, bpm, events)
    print("OK: 16 repeated-note patterns at 15, 24, 30, 60 fps")
