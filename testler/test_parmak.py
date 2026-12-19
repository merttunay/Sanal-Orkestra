import numpy as np

from test_titreme import frame, observation, simulate, tap, trace
from tuslar import Keyboard


def phrase(middle, ring, little):
    return tap[:, 2:3] * [0, 0, middle, ring, little]


for weights, expected in [
    ((0, 0, 0.55), [16]),
    ((0.78, 1, 0), [14]),
    ((0.88, 1, 0), [14]),
    ((1, 0.8, 0), [12]),
    ((0, 0.58, 0.72), [16]),
    ((0, 1, 1), [14, 16]),
    ((0, 1, 0.7), [14]),
    ((0.58, 1, 0.52), [14]),
    ((1, 0.85, 0.78), [12, 14, 16]),
]:
    movement = phrase(*weights)
    keys = simulate(movement, lambda d: d)
    print(weights, keys)
    assert keys == expected
    assert not simulate(movement, lambda d: d * 0.1)

delayed = phrase(1, 0, 0) + np.roll(phrase(0, 1, 0), 1, axis=0) + np.roll(phrase(0, 0, 1), 2, axis=0)
assert simulate(delayed, lambda d: d, 60) == [12, 14, 16]


def execute(kb, data, start=0):
    notes = []
    for i, d in enumerate(data):
        obs = observation(d)
        hands, sounds = kb.step([obs], start + i / 30, frame(obs))
        notes.extend(sounds)
    return notes


kb = Keyboard()
kb.calibrate()
for i, weights in enumerate([(1, 0.15, 0), (0.80, 0.70, 0.1), (0, 0.3, 1)]):
    data = np.vstack((np.zeros((15, 5)), phrase(*weights)))
    assert not execute(kb, data, i * 2)
assert kb.calibration is None
assert len(kb.profiles) == 1
assert execute(kb, phrase(0.80, 0.70, 0.1), 7) == [14]
assert execute(kb, phrase(1, 0.15, 0), 9) == [12]
assert execute(kb, phrase(0, 0.3, 1), 11) == [16]
assert execute(kb, phrase(0, 1, 1), 13) == [14, 16]
assert execute(kb, phrase(1, 1, 0), 15) == [12, 14]
kb = Keyboard()
still = frame(observation(np.zeros(5)))
assert not sum(len(kb.step([obs], i / 30, still)[1]) for i, obs in enumerate(trace))
print("OK: personal profile, still frame, 1800 noisy observations")
