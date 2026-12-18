import cv2
import numpy as np

from ses import Sound
from test_sira import app, base, hits, model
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
        for combination in ((1, 2), (0, 1, 2), (2, 3), (3, 4)):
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
    print("OK: 32 synthetic image sequences with optical flow")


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
        s.play(n, 0.8, True)
        assert render(10) > 0.001
        s.release(n)
        render(34)
        assert render(2) == 0
    for n in [0, 4, 7, 13, 20, 24]:
        s.play(n, held=True)
    assert render(12) > 0.01
    s.mute()
    render(35)
    assert render(2) == 0
    app.click(cv2.EVENT_LBUTTONDOWN, 596, 370)
    assert app.mouse == 13
    app.click(cv2.EVENT_LBUTTONUP, 596, 370)
    assert app.mouse is None
    print("OK: attacks, release, dynamics, mouse, audio mix")


if __name__ == "__main__":
    audio_test()
    image_test()
    run()
