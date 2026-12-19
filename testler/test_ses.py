from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from ornekler import RATE, library
from ses import Sound

with TemporaryDirectory() as folder:
    missing = Path(folder) / "missing.dls"
    bank, sources = library(missing)
    assert sources == ("sentez",) * 3
    assert len(bank) == 62

sound = Sound()
for samples in (sound.bank, bank):
    for layers in samples.values():
        assert all(np.isfinite(w).all() and 0 < np.max(abs(w)) <= 1 for w in layers)
    for midi in (40, 45, 50, 55, 59, 64, 69):
        expected = 440 * 2 ** ((midi - 69) / 12)
        wave = samples[2, midi][1][:RATE]
        spectrum = abs(np.fft.rfft(wave * np.hanning(len(wave)), RATE * 4))
        start = round(expected * 4) - 20
        peak = (start + np.argmax(spectrum[start : start + 41])) / 4
        assert abs(peak - expected) < 0.01 * expected
        assert spectrum[round(peak * 4)] > spectrum.max() * 0.04


def render(size=512):
    out = np.empty((size, 1), np.float32)
    sound.audio(out, size, None, None)
    assert np.isfinite(out).all() and np.max(abs(out)) <= 1
    return out[:, 0]


sound.play((2, 45), string=0)
sound.play((2, 45), string=1)
render()
assert len(sound.voices) == 2
sound.play((2, 47), string=1)
render()
assert [v.key for v in sound.voices if v.fade is None] == [(2, 45), (2, 47)]
sound.mute()
render(9000)
sound.play((2, 40), string=0, delay=0.02)
assert not np.any(render(512))
wave = render(1024)
assert not np.any(wave[:370]) and np.any(wave[370:])
sound.play((2, 64), string=5, delay=0.02)
sound.mute()
render(9000)
assert not np.any(render())
sound.play((1, 5))
render()
sound.play((1, 0))
render()
assert [v.key for v in sound.voices if v.fade is None] == [(1, 0)]
sound.mute()
render(9000)
sound.play((1, 1), 0.75)
a = render(20000)
sound.play((1, 1), 0.75)
b = render(20000)
assert not np.allclose(a, b)
sound.play(12, 0.35)
soft = render()
sound.mute()
render(9000)
sound.play(12, 0.93)
loud = render()
assert np.std(loud) > 2 * np.std(soft)
print("OK: sample bank, fallback, pitch, timing, release, drum variation and dynamics", sound.sources)
