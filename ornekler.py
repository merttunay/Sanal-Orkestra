import struct
from functools import lru_cache
from pathlib import Path

import numpy as np

from calgilar import DRUMS, GUITAR, PIANO

RATE = 44100
DLS = Path("/System/Library/Components/CoreAudio.component/Contents/Resources/gs_instruments.dls")


def tone(n):
    t = np.arange(88200) / 44100
    phase = 2 * np.pi * 440 * 2 ** ((n - 9) / 12) * t
    wave = sum(
        a * np.sin(k * phase) * np.exp(-(1.4 + k * 0.6) * t)
        for k, a in enumerate([1, 0.48, 0.24, 0.1, 0.06], 1)
    )
    wave += 0.28 * np.sin(phase * 0.998) * np.exp(-2 * t)
    return (0.21 * wave * np.minimum(1, t * 250) * np.minimum(1, (2 - t) * 10)).astype("float32")


def chunks(data):
    start = 0
    while start + 8 <= len(data):
        key, size = struct.unpack_from("<4sI", data, start)
        block = data[start + 8 : start + 8 + size]
        if key == b"LIST":
            yield block[:4], block[4:]
        else:
            yield key, block
        start += 8 + size + size % 2


def sample(wave):
    wave *= np.minimum(1, np.arange(len(wave))[::-1] / 882)
    if len(wave) < 16 or np.max(abs(wave)) < 1e-7:
        raise ValueError()
    return (wave * (0.55 / np.max(abs(wave)))).astype("float32")


def synthetic_band():
    bank = {}
    rng = np.random.default_rng(31)
    t = np.arange(44100) / 44100
    noise = rng.normal(size=len(t))
    metal = np.diff(noise, prepend=0)
    for i, (freq, decay, hiss) in enumerate(
        ((0, 31, 1), (184, 15, 0.6), (53, 8, 0.01), (112, 8, 0.06), (0, 4, 1))
    ):
        phase = 2 * np.pi * (freq * t + 2 * (1 - np.exp(-65 * t)))
        body = np.sin(phase) if freq else 0
        texture = noise if freq else metal
        bank[DRUMS, i] = sample((body + hiss * texture) * np.exp(-decay * t))
    bank[DRUMS, 5] = sample(metal * np.exp(-5 * t))
    bank[DRUMS, 6] = sample((np.sin(2 * np.pi * 870 * t) + 0.21 * noise) * np.exp(-42 * t))
    t = np.arange(88200) / 44100
    for midi in range(40, 70):
        phase = 2 * np.pi * 440 * 2 ** ((midi - 69) / 12) * t
        wave = sum(
            np.sin(k * phase) * np.sin(k * 0.74) * np.exp(-(1.9 + k * 0.55) * t) / k
            for k in range(1, 11)
        )
        wave += rng.normal(size=len(t)) * 0.1 * np.exp(-120 * t)
        bank[GUITAR, midi] = sample(wave * np.minimum(1, t * 800))
    return bank


def read_region(bank, region, notes, seconds, decay):
    lo, hi = struct.unpack_from("<HH", region[b"rgnh"])
    selected = [m for m in notes if lo <= m <= hi]
    if not selected:
        return {}
    tuning = region[b"wsmp"]
    root, cents = struct.unpack_from("<Hh", tuning, 4)
    loops = struct.unpack_from("<I", tuning, 16)[0]
    index = struct.unpack_from("<I", region[b"wlnk"], 8)[0]
    pos = struct.unpack_from("<I", bank[b"ptbl"], 8 + 4 * index)[0]
    entry = dict(chunks(next(chunks(bank[b"wvpl"][pos:]))[1]))
    fmt, ch, rate, _, _, bits = struct.unpack_from("<HHIIHH", entry[b"fmt "])
    if (fmt, ch, bits) != (1, 1, 8) or rate == 0:
        raise ValueError()
    wave = np.frombuffer(entry[b"data"], np.uint8).astype(float) - 128
    if not len(wave) or np.ptp(wave) < 2:
        raise ValueError()
    if loops:
        start, length = struct.unpack_from("<II", tuning, 28)
        if not length or start + length > len(wave):
            raise ValueError()
    result = {}
    for midi in selected:
        step = rate / RATE * 2 ** ((midi - root + cents / 100) / 12)
        count = int(seconds * RATE) if loops else min(int(seconds * RATE), int(len(wave) / step))
        t = np.arange(count)
        x = t * step
        if loops:
            x = np.where(x < start, x, start + (x - start) % length)
        y = np.interp(x, np.arange(len(wave)), wave)
        if loops:
            y *= np.exp(-decay * t / RATE)
        result[midi] = sample(y)
    return result


def load_kit(path):
    bank = dict(chunks(path.read_bytes()[12:]))
    programs = {}
    for kind, info in chunks(bank[b"lins"]):
        if kind == b"ins ":
            ins = dict(chunks(info))
            programs[struct.unpack_from("<II", ins[b"insh"], 4)] = ins[b"lrgn"]
    return bank, programs


def instrument(kit, program, notes, seconds, decay):
    bank, programs = kit
    waves = {}
    for kind, part in chunks(programs[program]):
        if kind == b"rgn ":
            waves.update(read_region(bank, dict(chunks(part)), notes, seconds, decay))
    return [waves[n] for n in notes]


@lru_cache(maxsize=2)
def library(path=DLS):
    errors = (OSError, KeyError, ValueError, struct.error, StopIteration, IndexError, OverflowError)
    try:
        kit = load_kit(path)
    except errors:
        kit = None
    bank = {}
    sources = []
    groups = [
        ((0, 0), range(48, 73), 3, 1.30),
        ((1 << 31, 0), (42, 38, 36, 45, 49, 46, 37), 2, 3.8),
        ((0, 25), range(40, 70), 3, 1.70),
    ]
    fallback = None
    for mode, (program, notes, seconds, decay) in enumerate(groups):
        try:
            if kit is None:
                raise ValueError()
            waves = instrument(kit, program, notes, seconds, decay)
            sources.append("Mac")
        except errors:
            sources.append("sentez")
            if mode == PIANO:
                waves = [tone(n - 60) for n in notes]
            else:
                if fallback is None:
                    fallback = synthetic_band()
                waves = [fallback[mode, m if mode == GUITAR else i] for i, m in enumerate(notes)]
        for i, wave in enumerate(waves):
            if mode == PIANO:
                key = i
                wave = wave * 0.76
            elif mode == GUITAR:
                key = (GUITAR, notes[i])
                wave = wave * 0.55
            else:
                key = (DRUMS, i)
            width = 5 if mode == DRUMS else 9
            soft = np.convolve(wave, np.ones(width, dtype="float32") / width, mode="same")
            bank[key] = (0.65 * soft + 0.35 * wave, wave)
            if mode == DRUMS:
                t = np.arange(len(wave))
                bank[key] += tuple(
                    np.interp(t * 1.006, t, w, right=0).astype("float32") for w in bank[key]
                )
    return bank, tuple(sources)
