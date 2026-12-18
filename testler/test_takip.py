import cv2
from test_titreme import observation
import numpy as np
from test_sira import hand, base, result, blank
from test_titreme import simulate, tap
from tuslar import Keyboard

kb = Keyboard()
p = hand(base)
q = hand(base + [245, 0], direction=-1)
for i in range(30):
    copy = p + [6, -4]
    images = (p, copy) if i % 2 else (copy, p)
    visible, hits = kb.detect(result(*images), i / 30, blank)
    assert len(visible) == 1 and not hits, (i, len(visible))
    assert np.max(abs(visible[0].skeleton[4::4] - visible[0].tips)) < 8
first = visible[0].color
for i in range(30, 60):
    images = (p, q) if i % 2 else (q, p)
    visible, hits = kb.detect(result(*images), i / 30, blank)
    assert len(visible) == 2 and not hits
    assert {h.color for h in visible} == {0, 1}
    assert next(h.color for h in visible if h.direction == 1) == first
for i in range(60, 70):
    visible, hits = kb.detect(result(q), i / 30, blank)
    assert len(visible) == 1 and visible[0].color != first and not hits
visible, hits = kb.detect(result(q, p), 70 / 30, blank)
assert visible[1].color == first and not hits
assert simulate(tap * 0.61, lambda d: d) == [12]
assert simulate(tap * 0.61, lambda d: d * 0) == []
print("OK: duplicate suppression, re-entry, stable colors, short taps")


for contrast in [80, 25, 14, 10]:
    for amount in [0.65, 1]:
        for moving in [True, False]:
            kb = Keyboard()
            events = []
            for i, d in enumerate(tap * amount):
                obs = observation(d)
                f = np.full((630, 1120), 90, np.uint8)
                for x, y in observation(d * int(moving))[2].astype(int):
                    cv2.rectangle(f, (x - 12, y), (x + 12, 580), 90 + contrast, -1)
                    cv2.circle(f, (x, y), 12, 90 + contrast, -1)
                f = cv2.GaussianBlur(f, (11, 11), 2.5)
                _, hits = kb.step([obs], i / 30, f)
                events.extend(hits)
            assert events == ([12] if moving else []), (contrast, amount, moving, events)
print("OK: 16 low-contrast and static sequences")
