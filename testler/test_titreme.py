import numpy as np

from kamera import measure
from tuslar import Keyboard


def observation(d):
    h = np.zeros((21, 2))
    h[0] = [560, 402]
    for i, x in enumerate([416, 488, 560, 632, 704]):
        n = 4 + 4 * i
        h[n - 2 if not i else n - 3] = [560 + (x - 560) * 0.34, 320]
        h[n - 1] = [x, 289 + 0.7 * d[i]]
        h[n] = [x, 270 + d[i]]
    h += [0, 196]
    return measure(h)


rng = np.random.default_rng(7)
trace = [observation(rng.normal(0, 4.5, 5)) for i in range(1800)]

background = np.full((630, 1120), 38, np.uint8)
texture = rng.integers(60, 215, (10, 25, 21), dtype=np.uint8)


def frame(obs):
    out = background.copy()
    for i, (x, y) in enumerate(np.vstack([obs.tips, obs.joints]).round().astype(int)):
        out[y - 12 : y + 13, x - 10 : x + 11] = texture[i]
    return out


def simulate(frames, descriptor, fps=30):
    kb = Keyboard()
    hits = []
    for i, d in enumerate(frames):
        obs = observation(d)
        tracks, notes = kb.step([obs], i / fps, frame(observation(descriptor(d))))
        hits.extend(sorted(notes))
    return hits


tap = np.array([0, 0, 0, 0, 0, 0, 0, 5, 13, 24, 30, 32, 19, 6, 0, 0, 0, 0, 0])[:, None] * [0, 0, 1, 0, 0]

if __name__ == "__main__":
    kb = Keyboard()
    assert not sum(len(kb.step([x], i / 30)[1]) for i, x in enumerate(trace))
    assert simulate(tap, lambda d: d) == [12]
    assert simulate(np.vstack([tap, tap]), lambda d: d) == [12, 12]
    assert simulate(tap, lambda d: d * 0) == []
    assert simulate(tap, lambda d: d * 0.1) == []
    assert simulate(tap, lambda d: np.full(5, d[2] * 0.1)) == []
    assert simulate(tap + np.roll(tap, 1, axis=1), lambda d: d) == [12, 14]
    assert simulate(np.repeat(tap, 2, axis=0), lambda d: d, 60) == [12]
    assert simulate(tap[::2], lambda d: d, 15) == [12]

    for fps in (15, 30, 60):
        pattern = tap[::2] if fps == 15 else np.repeat(tap, fps // 30, axis=0)
        assert simulate(np.vstack([pattern, pattern]), lambda d: d, fps) == [12, 12]
        assert simulate(pattern + np.roll(pattern, 1, axis=1), lambda d: d, fps) == [12, 14]
        assert simulate(pattern, lambda d: d * 0, fps) == []
        assert simulate(pattern, lambda d: d * 0.1, fps) == []
    print("OK: optical flow, still hand, jitter, taps, repeated notes, chords, 15/30/60 fps")

    for fps in (15, 24, 30, 60):
        for spike in (0, 8, 12, 16, 44, 48, 52, 60):
            kb = Keyboard()
            events = []
            held_frame = frame(observation([0, 0, 32, 0, 0]))
            pressed = [0] * 10 + [6, 14, 22] + [32] * 12 + [spike] + [32] * 8
            for i, d in enumerate(pressed + [18, 6, 0, 0]):
                obs = observation([0, 0, d, 0, 0])
                holding = 20 <= i < len(pressed)
                hands, hits = kb.step([obs], i / fps, held_frame if holding else frame(obs))
                events.extend(hits)
                if holding:
                    assert 2 in hands[0].held, (fps, spike, i)
            assert events == [12] and not hands[0].held, (fps, spike, events)
    print("OK: 32 single-frame tracking errors during held notes")

    for fps in (15, 30, 60):
        levels = []
        for depth in (18, 24, 32, 40):
            kb = Keyboard()
            gains = []
            for t in np.arange(0, 0.65, 1 / fps):
                d = depth * np.clip(min(t - 0.20, 0.58 - t) / 0.13, 0, 1)
                obs = observation([0, 0, d, 0, 0])
                _, hits = kb.step([obs], t, frame(obs))
                gains.extend(hits.values())
            assert len(gains) == 1
            levels.append(gains[0])
        assert np.all(np.diff(levels) > 0.04), (fps, levels)
    print("OK: four distinct piano attack levels at 15, 30 and 60 fps")
