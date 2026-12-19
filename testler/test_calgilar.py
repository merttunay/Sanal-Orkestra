from types import SimpleNamespace

import cv2
import numpy as np

from calgilar import CHORD_X, CHORD_Y, STRINGS, crossings
from gorunum import draw
from klavye import H, W
from konser import Concert

app = Concert()
blank = np.zeros((H, W, 3), np.uint8)
audio = np.empty((512, 1), np.float32)
now = 0


def hand(x, y):
    joints = []
    for i in range(21):
        dx = (i - 8) // 4 * 29
        dy = 142 if i == 0 else (-i % 4) * 24
        joints.append(SimpleNamespace(x=(x + dx) / W, y=(y + dy) / H))
    return joints


def step(*points):
    global now
    now += 1 / 30
    result = SimpleNamespace(hand_landmarks=[hand(*point) for point in points])
    hands, hits = app.keyboard.detect(result, now, blank)
    app.perform(hands, hits, now)
    played = [n for action, n, _ in app.sound.events if action == "play"]
    app.sound.audio(audio, len(audio), None, None)
    assert np.isfinite(audio).all() and np.max(abs(audio)) <= 1
    if played:
        assert np.any(audio)
    return played


for i in range(5):
    app.key("2")
    x = 152 + i * 204
    assert step() == []
    assert not step((x, 350))
    assert step((x, 440)) == [(1, i)]
    assert not step((x, 350))
    assert not step((x, 399))
    assert not step((x, 405))
    assert not step((x, 403))

step()
step((152, 355), (560, 355))
assert set(step((560, 445), (152, 445))) == {(1, 0), (1, 2)}
app.click(cv2.EVENT_LBUTTONDOWN, 700, 30)
assert app.mode == 2 and not app.down
for fret in range(6):
    step()
    x = 135 + 170 * fret
    sequence = []
    for y in range(220, 561, 20):
        sequence.extend(step((x, y)))
    assert sequence == [(2, n + fret) for n in STRINGS], sequence
    sequence = []
    for y in range(560, 209, -20):
        sequence.extend(step((x, y)))
    assert sequence == [(2, n + fret) for n in reversed(STRINGS)], sequence
    step()
    assert not step((x, 345))
    assert not step()
    assert not step((x, 425))

for i in (2, 1, 0):
    app.key(str(i + 1))
    assert app.mode == i
    image = blank.copy()
    draw(image, app, [], now)
    assert np.any(image)
    assert not step()
assert app.keyboard.piano
print("OK: five pads, two hands, six strings, both directions, tracking gaps and switching")


app.switch(2)
expected_chords = {
    "Em": [40, 47, 52, 55, 59, 64],
    "G": [43, 47, 50, 55, 59, 67],
    "C": [48, 52, 55, 60, 64],
    "D": [50, 57, 62, 66],
    "Am": [45, 52, 57, 60, 64],
}
for chord, notes in expected_chords.items():
    grip = (CHORD_X[chord], CHORD_Y)
    for _ in range(6):
        assert not step(grip, (890, 220))
    assert app.player.chord == chord
    played = []
    for y in range(220, 565, 45):
        played.extend(step(grip, (890, y)))
    assert played == [(2, midi) for midi in notes], (chord, played)
    draw(blank.copy(), app, [], now)
    for _ in range(5):
        assert not step()
    assert app.player.chord is None

for ys, notes in [([204, 385, 555], STRINGS), ([570, 390, 220], STRINGS[::-1])]:
    app.key("x")
    played = [n for y in ys for n in step((110, y))]
    assert played == [(2, n) for n in notes]

app.key("2")
for x, part in [(220, 5), (430, 6), (152, 0), (356, 1)]:
    step()
    assert not step((x, 345))
    assert step((x, 431)) == [(1, part)]
    draw(blank.copy(), app, [], now)
assert not crossings({0: (310, 370, 0, 390)}, [402], 310, 435, 0.033, 390)
assert not crossings({0: (310, 370, 0, 390)}, [402], 310, 435, 0.5, 455)
assert not crossings({0: (310, 390, 0, 410)}, [402], 410, 419, 0.033, 439)
hit = crossings({0: (180, 240, 0, 260)}, [260], 260, 320, 0.04, 340)
assert hit == [(0.01, 0, 200, 2000)]
print("OK: five chord shapes, muted strings, fast sweeps, edge hits, false tip and sideways motion")
