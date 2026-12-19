from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from calgilar import (
    CHORD_X,
    CHORD_Y,
    CHORDS,
    DRUM_Y,
    DRUMS,
    FRETS,
    GUITAR,
    INDEX_TIP,
    LEFT,
    LINES,
    MODES,
    PAD_X,
    PADS,
    PIANO,
    RIGHT,
    STRINGS,
    velocity,
)
from klavye import BLACK, KEYS, NAMES, TOP, H, W

COLORS = [(93, 239, 206), (190, 167, 255)]
INK = (17, 26, 39)
GOLD = (255, 208, 109)
CHAINS = (
    (0, 1, 2, 3, 4),
    (0, 5, 6, 7, 8),
    (5, 9, 10, 11, 12),
    (9, 13, 14, 15, 16),
    (13, 17, 18, 19, 20),
    (17, 0),
)


@lru_cache(maxsize=18)
def font(size, bold=False):
    filename = "Arial Bold.ttf" if bold else "Arial.ttf"
    path = Path("/System/Library/Fonts/Supplemental") / filename
    if path.exists():
        return ImageFont.truetype(str(path), size)
    try:
        return ImageFont.truetype("DejaVuSans.ttf", size)
    except OSError:
        return ImageFont.load_default(size=size)


def layer(im):
    pixels = np.asarray(im)
    alpha = pixels[:, :, 3:4].astype("float32") / 255
    return pixels[:, :, 2::-1] * alpha, 1 - alpha


def place(frame, sprite, left, top):
    rgb, inv = sprite
    h, w = rgb.shape[:2]
    x, y = max(0, left), max(0, top)
    r, b = min(W, left + w), min(H, top + h)
    if r <= x or b <= y:
        return
    area = frame[y:b, x:r]
    clip = np.s_[y - top : b - top, x - left : r - left]
    area[:] = rgb[clip] + inv[clip] * area


@lru_cache(maxsize=300)
def key_image(n, pressed, labels, hover):
    x, y, r, b = KEYS[n]
    w, h = r - x + 1, b - y + 1
    dark = n in BLACK
    color = COLORS[pressed] if pressed >= 0 else None
    im = Image.new("RGBA", (w, h))
    d = ImageDraw.Draw(im)
    face = (28, 36, 52) if dark else (250, 248, 241)
    if color:
        face = color
    if hover >= 0 and not color:
        face = tuple(round(0.68 * c + 0.32 * t) for c, t in zip(face, COLORS[hover]))
    alpha = 238 if dark else 148 if hover < 0 else 172
    if color:
        alpha = 228 if dark else 205
    edge = tuple(int(v * (0.46 if dark else 0.80)) for v in face)
    ink = (232, 236, 247) if dark and not color else INK
    lift = 2 if pressed >= 0 else 7
    d.rounded_rectangle((0, 0, w - 1, h - 1), radius=7, fill=(*edge, 245 if dark else 201))
    d.rounded_rectangle((0, 0, w - 1, h - lift), radius=6, fill=(*face, alpha))
    d.rectangle((0, 0, w - 1, 9), fill=(*face, alpha))
    for i in range(2, h - lift - 5):
        shade = round((0.5 - i / h) * (19 if dark else 12))
        tint = tuple(max(0, min(255, v + shade)) for v in face)
        d.line((1, i, w - 2, i), fill=(*tint, alpha))
    d.line((2, 1, w - 3, 1), fill=(255, 255, 255, 138))
    if dark:
        d.line((5, h - lift - 4, w - 6, h - lift - 4), fill=(*edge, 215))
    if labels:
        name = NAMES[n % 12]
        if not n % 12:
            name += str(3 + n // 12)
        d.text(
            (w / 2, 17 if dark else h - lift - 23),
            name,
            font=font(12 if dark else 15, True),
            anchor="mm",
            fill=ink,
        )
    if hover >= 0 and not color:
        d.rounded_rectangle(
            (w // 2 - 10, h - lift - 6, w // 2 + 10, h - lift - 3), radius=1, fill=COLORS[hover]
        )
    return layer(im)


@lru_cache(maxsize=150)
def tag(text, accent=False):
    f = font(15, True)
    w = int(f.getlength(text)) + 32
    im = Image.new("RGBA", (w, 34))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w - 1, 33), radius=13, fill=(*INK, 218))
    d.text((w / 2, 17), text, font=f, anchor="mm", fill=GOLD if accent else (252, 252, 252))
    return layer(im)


def caption(frame, text, x, y, accent=False):
    spr = tag(text, accent)
    place(frame, spr, int(x - spr[0].shape[1] / 2), y)


@lru_cache(maxsize=20)
def marker(finger, color, pressed):
    im = Image.new("RGBA", (21, 21))
    d = ImageDraw.Draw(im)
    fg, bg = (INK, COLORS[color]) if pressed else (COLORS[color], INK)
    d.ellipse((0, 0, 20, 20), fill=bg, outline=fg, width=1)
    d.text((10, 10), str(finger), font=font(12, True), anchor="mm", fill=fg)
    return layer(im)


def skeleton(frame, hand, show):
    if hand.skeleton is None:
        return
    color = COLORS[hand.color][::-1]
    points = [tuple(map(round, p)) for p in hand.skeleton]
    if show:
        for chain in CHAINS:
            line = np.array([points[i] for i in chain], dtype=np.int32)
            cv2.polylines(frame, [line], False, INK[::-1], 3, cv2.LINE_AA)
            cv2.polylines(frame, [line], False, color, 1, cv2.LINE_AA)
    for j, p in enumerate(points):
        tip = j > 0 and j % 4 == 0
        if not show and not tip:
            continue
        if tip and show and hand.targets[j // 4 - 1] is not None:
            close = any(
                k != j and np.hypot(p[0] - points[k][0], p[1] - points[k][1]) < 22
                for k in range(4, 21, 4)
            )
            if not close:
                place(frame, marker(j // 4, hand.color, j // 4 - 1 in hand.held), p[0] - 10, p[1] - 10)
                continue
        r = 5 if tip else 2
        down = tip and j // 4 - 1 in hand.held
        cv2.circle(frame, p, r + 1, INK[::-1], -1, cv2.LINE_AA)
        cv2.circle(frame, p, r, GOLD[::-1] if down else color, -1, cv2.LINE_AA)
        if tip and not down:
            cv2.circle(frame, p, 2, INK[::-1], -1, cv2.LINE_AA)


@lru_cache(maxsize=6)
def tab(i, selected):
    im = Image.new("RGBA", (124, 34))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, 123, 33), radius=13, fill=(*GOLD, 245) if selected else (*INK, 218))
    d.text(
        (62, 17),
        f"{i + 1}   {MODES[i]}",
        anchor="mm",
        font=font(15, True),
        fill=INK if selected else "white",
    )
    return layer(im)


@lru_cache(maxsize=5)
def pad(i):
    yy, xx = np.mgrid[-100:101, -100:101]
    radius = np.hypot(xx, yy)
    angle = np.arctan2(yy, xx)
    shine = np.cos(2 * angle + 0.8)
    grain = np.random.default_rng(i).normal(0, 2.5, xx.shape)
    if i in (0, 4):
        bell = np.clip(1 - (radius / 32) ** 2, 0, 1)
        light = (
            0.84 + 0.28 * shine + 0.09 * np.sin(angle * 8) + 0.07 * np.sin(2.6 * radius) + bell * 0.22
        )
        color = (239, 181, 88) if i == 0 else (224, 151, 75)
        rgb = light[:, :, None] * color
    else:
        color = [42, 53, 65] if i == 2 else [228, 221, 205]
        light = 1 - 0.17 * (radius / 87) ** 3 + 0.055 * shine * (radius / 87) - yy * 0.001
        rgb = light[:, :, None] * color
        rim = 136 + 70 * shine + 34 * np.sin(radius * 1.36)
        rgb[radius >= 83] = rim[radius >= 83, None] * [0.96, 1, 1.05]
    pixels = np.zeros((201, 201, 4), np.uint8)
    pixels[:, :, :3] = np.clip(rgb + grain[:, :, None], 0, 255)
    pixels[:, :, 3] = np.where(radius <= 96, 222, 0)
    im = Image.fromarray(pixels)
    d = ImageDraw.Draw(im)

    def circle(r, edge, width=1):
        d.ellipse((100 - r, 100 - r, 100 + r, 100 + r), outline=edge, width=width)

    circle(97, (*INK, 190), 2)
    circle(94, (255, 245, 228, 200))
    if i in (0, 4):
        circle(30, (66, 34, 5, 150), 2)
        circle(28, (255, 236, 175, 170))
        d.ellipse((89, 89, 111, 111), fill=INK, outline=(209, 193, 162), width=2)
        d.ellipse((96, 96, 104, 104), fill=(211, 218, 219))
    else:
        circle(85, (17, 24, 31, 230), 3)
        circle(81, (90, 87, 80, 140))
        for a in np.arange(8) * np.pi / 4 + np.pi / 8:
            x, y = 100 + 90 * np.cos(a), 100 + 90 * np.sin(a)
            d.ellipse((x - 5, y - 5, x + 5, y + 5), fill=INK, outline=(231, 235, 238))
            d.ellipse((x - 2, y - 2, x + 2, y + 2), fill=(183, 190, 194))
        if i == 2:
            d.ellipse((126, 128, 154, 156), fill=(10, 15, 25), outline=(173, 178, 189), width=2)
    ink = INK if i != 2 else (242, 238, 221)
    for side in (-1, 1):
        d.line((100 + side * 91, 100, 100 + side * 64, 100), fill=ink, width=3)
        for r in range(20, 60, 10):
            d.line((100 + side * r, 100, 100 + side * (r + 4), 100), fill=ink, width=2)
    if i in (0, 1):
        for side in (-1, 1):
            x = 100 + side * 61
            d.line((x, 90, x, 110), fill=ink, width=2)
    return layer(im)


@lru_cache(maxsize=1)
def neck():
    yy, xx = np.mgrid[:316, : RIGHT - LEFT]
    streak = 5 * np.sin(yy * 0.98 + 0.01 * xx) + 4 * np.sin(yy * 0.25 + 0.006 * xx)
    shade = 12 * np.cos(yy / 110) - 16 * np.cos(xx / 140) + streak
    shade += np.random.default_rng(2).normal(0, 3, yy.shape)
    pixels = np.zeros((*yy.shape, 4), np.uint8)
    pixels[:, :, :3] = np.clip(shade[:, :, None] + [76, 45, 37], 0, 255)
    pixels[:, :, 3] = 208
    im = Image.fromarray(pixels)
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, RIGHT - LEFT - 1, 315), outline=(211, 182, 129), width=3)
    for i, x in enumerate(FRETS[1:-1], 1):
        x -= LEFT
        d.line((x + 3, 3, x + 3, 312), fill=(29, 19, 19), width=6)
        d.line((x, 3, x, 312), fill=(189, 180, 164), width=9 if i == 1 else 5)
        d.line((x - 1, 3, x - 1, 312), fill=(255, 248, 221), width=2)
    for i in (3, 5):
        x = (FRETS[i] + FRETS[i + 1]) // 2 - LEFT
        d.ellipse((x - 9, 151, x + 9, 169), fill=(225, 214, 191), outline=INK)
    return layer(im)


def draw_guitar(frame, player, now):
    place(frame, neck(), LEFT, 230)
    for name, x in CHORD_X.items():
        place(frame, chord_badge(name, player.chord == name), x - 94, CHORD_Y - 32)
    for fret in range(6):
        x = (FRETS[fret] + FRETS[fret + 1]) // 2
        caption(frame, f"{fret}. perde" if fret else "Açık", x, 192)
    for i, y in enumerate(LINES):
        fret = CHORDS[player.chord][i] if player.chord else None
        caption(frame, "×" if fret == -1 else NAMES[STRINGS[i] % 12], 25, y - 17)
        width = (6, 5, 4, 3, 2, 1)[i]
        tint = (125, 182, 227) if i < 3 else (218, 218, 222)
        if fret == -1:
            tint = (83, 90, 100)
        cv2.line(frame, (LEFT, y + 2), (RIGHT, y + 2), (24, 18, 22), width + 1, cv2.LINE_AA)
        cv2.line(frame, (LEFT, y), (RIGHT, y), tint, width, cv2.LINE_AA)
        if i < 4 and fret != -1:
            cv2.line(frame, (LEFT, y - 1), (RIGHT, y - 1), (206, 243, 255), 1, cv2.LINE_AA)
        if fret is not None and fret >= 0:
            x = FRETS[fret + 1] - 27
            cv2.circle(frame, (x, y), 11, INK[::-1], -1, cv2.LINE_AA)
            cv2.circle(frame, (x, y), 8, GOLD[::-1], -1, cv2.LINE_AA)
        age = now - player.last.get(i, -1)
        if 0 <= age < 0.34 and i in player.impact:
            x, speed = player.impact[i]
            t = np.linspace(0, 1, 56)
            amp = np.sign(speed) * (4 + 6 * velocity(abs(speed))) * np.exp(-8 * age) * np.cos(64 * age)
            curve = np.column_stack((LEFT + t * (RIGHT - LEFT), y + amp * np.sin(t * np.pi)))
            cv2.polylines(
                frame, [curve.round().astype(np.int32)], False, COLORS[0][::-1], 2, cv2.LINE_AA
            )
            if age < 0.12:
                cv2.circle(frame, (int(x), y), 6, GOLD[::-1], -1, cv2.LINE_AA)


@lru_cache(maxsize=10)
def chord_badge(name, selected):
    im = Image.new("RGBA", (188, 64))
    d = ImageDraw.Draw(im)
    color = INK if selected else (248, 246, 241)
    d.rounded_rectangle((0, 0, 187, 63), 14, fill=(*GOLD, 245) if selected else (*INK, 205))
    d.text((16, 32), name, font=font(23, True), fill=color, anchor="lm")
    for i, n in enumerate(CHORDS[name]):
        x = 71 + i * 19
        d.text((x, 32), str(n) if n >= 0 else "×", font=font(14, True), fill=color, anchor="mm")
    return layer(im)


def draw_drums(frame, player, now):
    for i, x in enumerate(PAD_X):
        place(frame, pad(i), x - 100, DRUM_Y - 100)
        age = now - player.last.get(i, -1)
        label = PADS[i]
        if 0 <= age < 0.24:
            hit, strength = player.impact[i]
            color = GOLD if i in (0, 4) else COLORS[i % 2]
            cv2.circle(frame, (x, DRUM_Y), 97, color[::-1], max(1, round(6 - 22 * age)), cv2.LINE_AA)
            cv2.circle(
                frame, (int(hit), DRUM_Y), round((10 + age * 125) * strength), INK[::-1], 2, cv2.LINE_AA
            )
            if i < 2 and abs(hit - x) >= 61:
                label = "Açık hi-hat" if i == 0 else "Kasnak"
        caption(frame, label, x, DRUM_Y + 107, age < 0.24)


def draw_piano(frame, app, hands):
    keyboard = app.keyboard
    shift = keyboard.shift
    top = TOP + shift
    markers = {}
    for hand in sorted(hands, key=lambda h: h.color):
        for n in hand.targets:
            if n is not None:
                markers.setdefault(n, hand.color)
    cv2.rectangle(frame, (16, top - 7), (1104, top + 3), INK[::-1], -1)
    cv2.line(frame, (21, top - 2), (1099, top - 2), (85, 84, 174), 2)
    for n, (x, y, _, _) in KEYS.items():
        key = key_image(n, app.down.get(n, -1), app.labels, markers.get(n, -1))
        place(frame, key, x, y + shift)


def draw(frame, app, hands, now, warning=""):
    keyboard = app.keyboard
    if app.mode == DRUMS:
        draw_drums(frame, app.player, now)
    elif app.mode == GUITAR:
        draw_guitar(frame, app.player, now)
    else:
        draw_piano(frame, app, hands)
        caption(frame, "C   " + ("İptal" if keyboard.calibration else "El ayarı"), 78, 16)
        caption(frame, "Boşluk   Hizala", 100, H - 55)
    for hand in hands:
        if app.mode == PIANO or app.show_hand:
            skeleton(frame, hand, app.show_hand)
        if app.mode != PIANO and hand.skeleton is not None:
            point = tuple(hand.skeleton[INDEX_TIP].round().astype(int))
            cv2.circle(frame, point, 11, INK[::-1], 5, cv2.LINE_AA)
            cv2.circle(frame, point, 11, COLORS[hand.color][::-1], 3, cv2.LINE_AA)
    for i in range(len(MODES)):
        place(frame, tab(i, app.mode == i), W // 2 + (i - 1) * 140 - 62, 16)
    message = warning or keyboard.prompt
    if not message and now < app.until:
        message = app.text
    if not message and not hands:
        message = "Ellerini kameraya göster"
    if message:
        caption(frame, message, W // 2, 56, bool(warning))
    caption(frame, "V   " + ("İskeleti gizle" if app.show_hand else "İskeleti göster"), W - 110, H - 55)
