import numpy as np

from konser import Concert
from klavye import H, W, key_at
from ses import Sound
from test_sira import base, hand, hits, model, result
from tuslar import Keyboard


def run():
    rng = np.random.default_rng(2980)
    passed = 0
    for fps in (15, 24, 30, 60):
        for chord in ([10], [12], [10, 12], [12, 13], [10, 12, 16]):
            indices = [[9, 10, 12, 13, 16].index(n) for n in chord]
            for trial in range(40):
                seq = []
                start = rng.uniform(0.29, 0.36)
                duration = rng.uniform(0.087, 0.145)
                amplitude = rng.uniform(27, 42)
                amps = rng.uniform(0.9, 1.1, len(indices))
                for t in np.arange(0, 0.74, 1 / fps):
                    xy = base + rng.normal(0, 1.65, base.shape) + rng.normal(0, 0.85, 2)
                    ds = np.zeros(5)
                    ds[indices] = (
                        np.clip(min(t - start, start + 2.25 * duration - t) / duration, 0, 1)
                        * amplitude
                        * amps
                    )
                    seq.append(model(xy, ds))
                notes = hits(seq, fps)
                assert notes == [chord], (fps, chord, trial, notes)
                passed += 1
    print(passed, "individual and mixed strikes OK")


def image_test():
    rng = np.random.default_rng(440)
    texture = rng.integers(30, 220, (10, 19, 19), dtype=np.uint8)

    def draw(obs):
        im = np.full((630, 1120), 24, np.uint8)
        for i, (x, y) in enumerate(np.vstack([obs[2], obs[4]]).round().astype(int)):
            im[y - 9 : y + 10, x - 9 : x + 10] = texture[i]
        return im

    for fps in (15, 24, 30, 60):
        for combination in ((1, 2), (0, 1, 2), (2, 3), (3, 4), (1, 2, 3, 4), (0, 1, 2, 3, 4)):
            for real in (True, False):
                kb = Keyboard()
                notes = []
                for j, t in enumerate(np.arange(0, 0.9, 1 / fps)):
                    dy = np.clip(min(t - 0.28, 0.58 - t) / 0.13, 0, 1) * 36
                    obs = model(base, [dy if k in combination else 0 for k in range(5)])
                    im = draw(obs if real else model(base))
                    _, events = kb.step([obs], t, im)
                    notes.extend(events)
                expected = [[9, 10, 12, 13, 16][k] for k in combination] if real else []
                assert sorted(notes) == expected, (fps, combination, notes)
    print("OK: 48 synthetic image sequences with optical flow")


def two_hands():
    app = Concert()
    left = np.array([[128 + i * 72, 460] for i in range(5)])
    right = left.copy()
    right[:, 0] = W - left[:, 0]
    remaining = {key_at(*point) for point in right}
    chord = remaining | {key_at(*point) for point in left}
    assert len(chord) == 10
    rng = np.random.default_rng(440)
    texture = rng.integers(30, 220, (2, 10, 19, 19, 3), dtype=np.uint8)
    audio = np.empty((256, 1), np.float32)
    for fps in (15, 24, 30, 60):
        app.keyboard = Keyboard()
        attacks = []
        for j, t in enumerate(np.arange(0, 1.1, 1 / fps)):
            frame = np.full((H, W, 3), 30, np.uint8)
            hands = []
            for k, (tips, end) in enumerate(((left, 0.63), (right, 0.90))):
                drop = 38 * np.clip(min(t - 0.23, end - t) / 0.1, 0, 1)
                points = hand(tips, [drop] * 5, direction=1 if k == 0 else -1)
                hands.append(points)
                landmarks = points[[4, 8, 12, 16, 20, 2, 5, 9, 13, 17]]
                for i, (x, y) in enumerate(landmarks.round().astype(int)):
                    frame[y - 9 : y + 10, x - 9 : x + 10] = texture[k, i]
            visible, hits = app.keyboard.detect(result(*hands[:: (-1) ** j]), t, frame)
            if hits:
                attacks.append(set(hits))
            app.perform(visible, hits)
            app.sound.audio(audio, len(audio), None, None)
            voices = {v[0] for v in app.sound.voices if v[3] is None}
            assert voices == set(app.down)
            if 0.42 <= t <= 0.53:
                assert voices == chord and 0 < np.max(abs(audio)) <= 1
            if 0.70 <= t <= 0.80:
                assert voices == remaining
        assert attacks == [chord] and not app.down
    print("OK: ten simultaneous notes and independent release at 15, 24, 30 and 60 fps")


def audio_test():
    s = Sound()
    data = np.zeros((256, 1), np.float32)

    def render(n):
        result = []
        for _ in range(n):
            s.audio(data, len(data), None, None)
            result.extend(data[:, 0])
        result = np.array(result)
        assert np.isfinite(result).all() and np.max(abs(result)) <= 1
        return np.max(abs(result))

    for n in range(25):
        s.play(n, 0.8)
        assert render(10) > 0.001
        s.release(n)
        render(34)
        assert render(2) == 0
    for n in [0, 4, 7, 13, 20, 24]:
        s.play(n)
    assert render(12) > 0.01
    s.mute()
    render(35)
    assert render(2) == 0
    print("OK: attacks, release, dynamics, audio mix")


if __name__ == "__main__":
    audio_test()
    image_test()
    two_hands()
    run()
