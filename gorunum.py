from functools import lru_cache
from math import exp
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from klavye import chord
from klavye import BLACK, KEYS, NAMES, TOP, H, W, note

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
        r = 5 if tip else 2
        down = tip and j // 4 - 1 in hand.played
        cv2.circle(frame, p, r + 1, INK[::-1], -1, cv2.LINE_AA)
        cv2.circle(frame, p, r, GOLD[::-1] if down else color, -1, cv2.LINE_AA)
        if tip and not down:
            cv2.circle(frame, p, 2, INK[::-1], -1, cv2.LINE_AA)


class View:
    def __init__(self):
        self.locations = {}

    def draw(self, frame, app, hands, now, warning):
        keyboard = app.keyboard
        shift = keyboard.shift
        top = TOP + shift
        active = {n: c for n, (time, c) in app.flash.items() if 0 <= now - time < 0.105}
        markers = {}
        for hand in hands:
            for i, n in enumerate(hand.targets):
                if n is None:
                    continue
                if i in hand.played:
                    active[n] = hand.color
                markers.setdefault(n, []).append((hand.color, i + 1, i in hand.played))
        if app.mouse is not None:
            active[app.mouse] = 0
        cv2.rectangle(frame, (16, top - 7), (1104, top + 3), INK[::-1], -1)
        cv2.line(frame, (21, top - 2), (1099, top - 2), (85, 84, 174), 2)
        for n, (x, y, _, _) in KEYS.items():
            hover = markers[n][0][0] if n in markers else -1
            place(
                frame,
                key_image(
                    n,
                    active.get(n, -1),
                    app.labels,
                    hover,
                ),
                x,
                y + shift,
            )
        for hand in hands:
            skeleton(frame, hand, app.show_hand)
        fresh = {}
        for hand in hands:
            for j, tip in enumerate(hand.tips):
                if hand.targets[j] is None:
                    continue
                x, y = tip
                c, i = hand.color, j + 1
                a, d, last = self.locations.get((c, i), (x, y, now))
                k = 1 - exp(-max(0, now - last) / 0.023)
                x, y = a + k * (x - a), d + k * (y - d)
                fresh[c, i] = (x, y, now)
        slots = []
        for (c, i), (x, y, _) in sorted(fresh.items()):
            options = [
                (min(W - 12, max(12, x + dx)), max(64, y - 21 - 22 * row))
                for row in range(4)
                for dx in (0, -23, 23, -46, 46)
            ]
            px, py = next(
                (
                    (a, b)
                    for a, b in options
                    if all((a - u) ** 2 + (b - v) ** 2 >= 22**2 for u, v in slots)
                ),
                options[0],
            )
            slots.append((px, py))
            if abs(px - x) > 10 or abs(py - y) > 25:
                cv2.line(
                    frame,
                    (round(x), round(y) - 5),
                    (round(px), round(py)),
                    COLORS[c][::-1],
                    1,
                    cv2.LINE_AA,
                )
            pressed = any(h.color == c and i - 1 in h.played for h in hands)
            place(frame, marker(i, c, pressed), round(px) - 10, round(py) - 10)
        self.locations = fresh

        caption(frame, "C   " + ("İptal" if keyboard.calibration else "El ayarı"), 78, 16)
        message = warning or keyboard.prompt
        if not message and now < app.until:
            message = app.text
        if not message and not hands:
            message = "Ellerini kameraya göster"
        if message:
            caption(frame, message, W // 2, 16, bool(warning))
        caption(frame, "Boşluk   Hizala", 100, H - 55)
        caption(
            frame, "V   " + ("İskeleti gizle" if app.show_hand else "İskeleti göster"), W - 110, H - 55
        )
        if active:
            title = chord(active)
            notes = "   ".join(note(n) for n in sorted(active))
            caption(frame, (title + "   •   " if title else "") + notes, W // 2, H - 55, bool(title))
