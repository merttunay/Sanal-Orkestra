from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from calgilar import DRUM_Y, LEFT, LINES, MODES, PADS, RIGHT, STRINGS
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


@lru_cache(maxsize=2)
def instrument(mode):
    im = Image.new("RGBA", (W, 360))
    d = ImageDraw.Draw(im)
    if mode == 1:
        for i, name in enumerate(PADS):
            x = LEFT + 102 + i * 204
            y = DRUM_Y - 200
            color = GOLD if i in (0, 4) else COLORS[i % 2]
            for r, alpha in ((96, 145), (88, 80), (74, 90)):
                d.ellipse(
                    (x - r, y - r, x + r, y + r), fill=(*INK, alpha), outline=(*color, 210), width=2
                )
            d.text((x, y + 35), name, anchor="mm", font=font(18, True), fill="white")
            d.line((x - 91, y, x + 91, y), fill=color, width=4)
            d.polygon([(x - 9, y - 34), (x + 9, y - 34), (x, y - 24)], fill=color)
    else:
        d.rounded_rectangle(
            (LEFT, 30, RIGHT, 346), radius=18, fill=(*INK, 160), outline=(*GOLD, 210), width=2
        )
        for fret in range(6):
            x = LEFT + 170 * fret
            if fret:
                d.line((x, 31, x, 345), fill=(*GOLD, 190), width=6 if fret == 1 else 2)
            d.text(
                (x + 85, 14),
                "Açık" if not fret else f"{fret}. perde",
                anchor="mm",
                font=font(15, True),
                fill="white",
                stroke_width=2,
                stroke_fill=INK,
            )
        for i, y in enumerate(LINES):
            d.line(
                (LEFT, y - 200, RIGHT, y - 200),
                fill=(255, 226, 166) if i < 3 else (232, 239, 255),
                width=6 - i,
            )
            d.text(
                (25, y - 200),
                NAMES[STRINGS[i] % 12],
                font=font(14, True),
                anchor="mm",
                fill="white",
                stroke_width=2,
                stroke_fill=INK,
            )
    return layer(im)


def draw_instrument(frame, app, now):
    place(frame, instrument(app.mode), 0, 200)
    for i, hit in app.player.last.items():
        if now - hit > 0.14:
            continue
        if app.mode == 1:
            cv2.circle(frame, (LEFT + 102 + i * 204, DRUM_Y), 91, GOLD[::-1], 8, cv2.LINE_AA)
        else:
            cv2.line(frame, (LEFT, LINES[i]), (RIGHT, LINES[i]), COLORS[0][::-1], 7, cv2.LINE_AA)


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
    if app.mode:
        draw_instrument(frame, app, now)
    else:
        draw_piano(frame, app, hands)
        caption(frame, "C   " + ("İptal" if keyboard.calibration else "El ayarı"), 78, 16)
        caption(frame, "Boşluk   Hizala", 100, H - 55)
    for hand in hands:
        skeleton(frame, hand, app.show_hand)
        if app.mode and hand.skeleton is not None:
            point = tuple(hand.skeleton[8].round().astype(int))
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
