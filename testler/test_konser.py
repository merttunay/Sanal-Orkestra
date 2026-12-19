from time import monotonic

import numpy as np

from gorunum import draw
from kamera import measure
from klavye import BLACK, KEYS, H, W, key_at
from konser import Concert
from tuslar import Keyboard


def model(dx=0, dy=0, downs=(0, 0, 0, 0, 0), shake=0):
    hand = np.zeros((21, 2))
    hand[0] = [560, 408]
    for i, x in enumerate([416, 488, 560, 632, 704]):
        tip = 4 + 4 * i
        hand[tip - 2 if i == 0 else tip - 3] = [560 + (x - 560) * 0.55, 320]
        hand[tip - 1] = [x, 296 + downs[i] * 0.68]
        hand[tip] = [x + shake, 266 + downs[i]]
    hand += [dx, dy + 200]
    return measure(hand)


def run(frames, fps=30):
    keys = Keyboard()
    notes = []
    for i, frame in enumerate(frames):
        hands, hits = keys.step(frame, i / fps)
        for n in hits:
            assert any(h.targets[j] == n for h in hands for j in h.held)
        if hits:
            notes.append(sorted(hits))
    return notes


def tap(indices=(2,), dx=0, dy=0):
    return [
        [model(dx, dy, [d if i in indices else 0 for i in range(5)])]
        for d in (0, 0, 0, 0, 0, 6, 16, 29, 32, 32, 12, 0)
    ]


idle = [[model()]] * 8
assert run(idle + [[model(dx=x)] for x in range(-300, 310, 7)]) == []
assert run(idle + [[model(dy=y)] for y in range(120)]) == []
assert run(idle + [[model(downs=[y] * 5)] for y in range(0, 70, 7)]) == []
assert run(idle + [[model(downs=[0, 0, 32, 0, 0])]] + idle) == []
assert run(tap()) == [[12]]
assert run(tap() + tap()) == [[12], [12]]
assert run(tap()[:9] + [[model(dx=x, downs=[0, 0, 32, 0, 0])] for x in range(0, 360, 4)]) == [[12]]
assert run(idle + [[]] * 6 + [[model(downs=[0, 0, 46, 0, 0])]] * 7) == []
assert run(tap((1, 2, 3))) == [[11, 12, 14]]
assert run(
    [[a[0], b[0]] if i % 2 else [b[0], a[0]] for i, (a, b) in enumerate(zip(tap(dx=-216), tap(dx=216)))]
) == [[7, 17]]
assert run(idle + [[model(downs=[0, d * 0.55, d, 0, 0])] for d in (6, 16, 27, 36, 35)]) == [[12]]
assert run(idle + [[model(dx=12 * i, downs=[0, 0, 6 * i, 0, 0])] for i in range(8)]) == []
assert run(idle + [[model(shake=i % 5, downs=[0, i % 6, 0, 0, 0])] for i in range(150)]) == []
for n, (x, _, r, b) in KEYS.items():
    assert key_at((x + r) // 2, b - 16) == n
    assert run(tap(dx=(x + r) // 2 - 560, dy=-126 if n in BLACK else 0)) == [[n]], n
app = Concert()
piano_notes = [key for key in app.sound.bank if isinstance(key, int)]
assert sorted(piano_notes) == list(range(25))
for key in piano_notes:
    wave = app.sound.bank[key][1]
    assert np.max(abs(wave)) > 0.01 and np.isfinite(wave).all()
frame = np.full((H, W, 3), (100, 125, 150), np.uint8)
for i, frame_data in enumerate(tap()):
    hands, hits = app.keyboard.step(frame_data, i / 30)
    app.perform(hands, hits)
    draw(frame.copy(), app, hands, monotonic())
    if hits:
        assert set(app.down) == {12}
        samples = np.zeros((256, 1), np.float32)
        app.sound.audio(samples, 256, None, None)
        assert np.max(abs(samples)) > 0
assert not app.down
print("OK: slide, repeated taps, chords, missed frames, 25 keys, audio, drawing")

footer = np.s_[H - 55 :, 250:870]
for count, fingers in enumerate(((2,), (0, 2, 4)), start=1):
    for i, data in enumerate(tap(fingers)):
        hands, hits = app.keyboard.step(data, count + i / 30)
        app.perform(hands, hits)
        image = frame.copy()
        draw(image, app, hands, monotonic())
        assert np.array_equal(image[footer], frame[footer])
        if i == 0:
            resting = image
        if hits:
            assert len(app.down) == len(fingers)
            for n in app.down:
                x, y, r, b = KEYS[n]
                assert not np.array_equal(image[y:b, x:r], resting[y:b, x:r])
    assert not app.down

for i, data in enumerate(tap()[:10]):
    hands, hits = app.keyboard.step(data * 2, 3 + i / 30)
    app.perform(hands, hits)
assert app.down == {12: 0}
app.keyboard.tracks.reverse()
app.perform(hands, hits)
assert app.down == {12: 0}
app.key("x")
assert not app.down and not app.keyboard.tracks
print("OK: clear footer during notes and chords, shared key color and mute")

for direction in (1, -1):
    kb = Keyboard()
    sounds = []
    for i, amount in enumerate([0] * 7 + [0.1, 0.4, 0.8, 1, 1, 1, 0.3, 0]):
        obs = model(downs=[0, 0, amount * 35, 0, 0])
        obs.tips[:, 0] = 560 + (obs.tips[:, 0] - 560) * direction
        obs.joints[:, 0] = 560 + (obs.joints[:, 0] - 560) * direction
        hands, hits = kb.step([obs], i / 30)
        sounds.extend(hits)
        assert hands[0].targets == [9, 11, 12, 14, 16][::direction]
    assert sounds == [12], sounds
kb = Keyboard()
for i in range(10):
    obs = model(downs=[i * 4] * 5)
    obs.tips[:, 0] = 560
    hands, hits = kb.step([obs, model(dx=72)], i / 30)
    assert not hits
    assert len(set(hands[0].targets)) == 1
    assert len(hands[0].targets) == 5
    assert not hits
draw(frame, app, hands, monotonic())
print("OK: folded fingertips, reversed hands, overlapping hands")
