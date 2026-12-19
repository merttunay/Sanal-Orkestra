from types import SimpleNamespace

import cv2
import numpy as np

from calgilar import STRINGS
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
