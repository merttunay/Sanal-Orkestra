from collections import deque
from dataclasses import dataclass
from itertools import permutations
from math import dist
from statistics import median

import cv2
import numpy as np

from ayrim import Calibration, select
from dogrula import confirmed, motion
from klavye import BLACK, LENGTH, TOP, Aim, H, W

TRACK_TIMEOUT = 0.12


def measure(xy):
    if xy.shape != (21, 2) or not np.isfinite(xy).all():
        return None
    palm = xy[[0, 5, 9, 13, 17]].mean(axis=0)
    scale = max(dist(xy[5], xy[17]), dist(xy[0], xy[9]))
    if scale < 38:
        return None
    tips = xy[4::4].copy()
    joints = xy[[2, 5, 9, 13, 17]]
    distal = 0.72 * tips + 0.21 * xy[3::4] + 0.07 * xy[2::4]
    across = (xy[17] - xy[5]) + (xy[13] - xy[9]) / 3
    width = np.linalg.norm(across)
    if width < 0.18 * scale:
        return None
    normal = np.array([-across[1], across[0]]) / width
    if normal[1] < 0:
        normal *= -1
    offset = (distal - 0.7 * joints - 0.3 * palm) @ normal
    return palm, scale, tips, offset, joints


@dataclass
class Frame:
    time: float
    tips: np.ndarray
    raw: np.ndarray
    smooth: np.ndarray
    palm: np.ndarray
    scale: float
    gray: object
    roots: np.ndarray
    rest: np.ndarray
    targets: tuple


class Hand:
    def __init__(self, color):
        self.color = color
        self.last = -1
        self.history = deque(maxlen=20)
        self.held = {}
        self.last_hit = np.full(5, -1.0)
        self.blocked = np.full(5, -1.0)
        self.pending = {}
        self.started = -1
        self.align()

    def reset_motion(self):
        self.skeleton = None
        self.aims = [Aim() for _ in range(5)]
        self.history.clear()
        self.pending.clear()

    def align(self):
        self.reset_motion()
        self.targets = [None] * 5
        self.held.clear()
        self.last_hit.fill(-1)
        self.blocked.fill(-1)

    def position(self, tips, now, shift):
        notes = []
        for i, (x, y) in enumerate(tips):
            aim = self.aims[i]
            n = aim.follow(np.array((x, y - shift)), now)
            if i in self.held:
                n = self.held[i][0]
            elif i in self.pending:
                n = self.pending[i][0]
            notes.append(n)
        return notes

    def lift(self, i, height, depth):
        n, bottom = self.held[i]
        if not self.history:
            return
        previous = self.history[-2].raw[i] if len(self.history) > 1 else bottom
        height = median((previous, self.history[-1].raw[i], height))
        if bottom - height < depth * 0.75:
            self.held[i] = (n, bottom + 0.25 * max(0, height - bottom))
            return
        del self.held[i]
        self.targets[i] = self.aims[i].note

    def strike(self, i, current, depth, flow):
        prev = self.history[-1]
        sparse = current.time - self.history[-2].time > 0.096
        order = list(range(len(self.history) - 1, -1, -1))
        if sparse:
            order[0], order[1] = order[1], order[0]
        for j in order:
            base = self.history[j]
            dt = current.time - base.time
            if dt < 0.028 or dt > 0.18 or base.time < self.blocked[i]:
                continue
            n = base.targets[i]
            if n is None or base.time - self.last_hit[i] < 0.065:
                continue
            reference = base.rest
            repeat = current.time - self.last_hit[i] < 0.4
            if repeat:
                reference = np.where(
                    current.time - self.last_hit < 0.4, np.minimum(base.rest, base.smooth), base.rest
                )
            delta = current.smooth - reference
            drop = delta[i]
            if drop < depth * (0.90 if sparse else 1.0) or drop / dt < depth * (4.6 if sparse else 5.8):
                continue
            distance = current.tips[i, 1] - base.tips[i, 1]
            if distance < 0.60 * depth:
                continue
            fraction = 0.073 if sparse else 0.13
            low = base.tips[i, 1] + distance * fraction
            high = current.tips[i, 1] - distance * fraction
            intermediate = any(low < h.tips[i, 1] < high for h in self.history if h.time > base.time)
            if not intermediate and not sparse and not repeat and current.gray is None:
                continue
            if abs(current.tips[i, 0] - base.tips[i, 0]) > min(27, drop * 0.85 + 6):
                continue
            if abs(self.palm[0] - base.palm[0]) > min(22, self.scale * 0.18):
                continue
            if drop - max(0, np.partition(delta, 1)[1]) < 0.65 * depth:
                if (
                    abs(current.scale - base.scale) > 0.06 * base.scale
                    or dist(current.palm, base.palm) > depth
                ):
                    continue
                if (
                    current.gray is None
                    and delta.min() > 0.35 * depth
                    and distance / dt < 2 * self.scale
                ):
                    continue
            provisional = not intermediate or prev.smooth[i] - reference[i] < 0.13 * depth
            if (
                current.gray is None
                and not sparse
                and not repeat
                and prev.smooth[i] - reference[i] < 0.36 * depth
            ):
                continue
            if current.smooth[i] < prev.smooth[i] - 2:
                continue
            if current.gray is not None:
                if base.gray is None:
                    continue
                if j not in flow:
                    flow[j] = motion(
                        base.gray,
                        current.gray,
                        base.tips,
                        base.roots,
                        self.scale,
                        current.tips,
                        current.roots,
                    )
                if not confirmed(flow[j], i, depth):
                    continue
            if not self.pending:
                self.started = current.time
                self.baseline = reference.copy()
                self.excursion = np.maximum(0, delta)
                self.start_tips = base.tips
            speed = max(
                (current.raw[i] - h.raw[i]) / (current.time - h.time)
                for h in self.history
                if 0.028 <= current.time - h.time <= 0.18
            )
            self.pending[i] = (
                n,
                speed,
                current.smooth[i],
                reference[i] + 0.63 * depth if provisional else None,
            )
            self.targets[i] = n
            return

    def resolve(self, current, profiles, depths):
        hits = {}
        if not self.pending:
            return hits
        self.excursion = np.maximum(self.excursion, current.smooth - self.baseline)
        elapsed = current.time - self.started
        if elapsed < 0.023:
            return hits
        for i, (_, _, _, minimum) in list(self.pending.items()):
            if minimum is not None and current.smooth[i] < minimum:
                del self.pending[i]
                self.targets[i] = self.aims[i].note
        profile = profiles.get(self.direction) if profiles else None
        chosen = select(self.pending, self.excursion, profile)
        moving = np.count_nonzero(self.excursion >= 0.5 * depths)
        if moving >= 3 and len(chosen) < moving and elapsed < 0.040:
            return hits
        for i in set(self.pending) - chosen:
            for k in tuple(chosen):
                a, b = self.pending[i][0], self.pending[k][0]
                mixed = (a in BLACK) != (b in BLACK)
                separate = abs(self.start_tips[i, 1] - self.start_tips[k, 1]) > 26
                if mixed and separate and self.excursion[i] >= 0.7 * self.excursion[k]:
                    chosen.add(i)
                    break
        for i, (n, speed, bottom, _) in self.pending.items():
            self.last_hit[i] = self.started
            if i not in chosen:
                self.targets[i] = self.aims[i].note
                continue
            self.held[i] = (n, max(bottom, current.smooth[i]))
            self.targets[i] = n
            hits[n] = max(hits.get(n, 0), float(np.clip(0.16 + speed / self.scale * 0.18, 0.23, 1.0)))
            for k in (i - 1, i + 1):
                if 0 <= k < 5 and k not in chosen:
                    self.blocked[k] = self.started + 0.038
        self.pending.clear()
        return hits

    def update(self, obs, now, threshold, gray=None, profiles=None, shift=0):
        palm, scale, tips, heights, joints = obs
        if self.last >= 0 and (
            now - self.last > TRACK_TIMEOUT
            or dist(palm, self.palm) > 0.55 * scale
            or abs(scale - self.scale) > 0.34 * self.scale
            or self.direction * (joints[4, 0] - joints[1, 0]) < 0
        ):
            self.align()
        self.direction = 1 if joints[4, 0] > joints[1, 0] else -1
        self.last, self.palm, self.scale, self.tips = now, palm, scale, tips
        if threshold is None:
            return {}
        self.targets = self.position(tips, now, shift)
        while self.history and now - self.history[0].time > 0.21:
            self.history.popleft()
        depths = np.maximum(
            [12, 12, 12, 11, 10], min(scale, 155) * threshold * np.array([0.78, 0.78, 0.78, 0.70, 0.62])
        )
        if gray is None:
            depths.fill(max(16.0, scale * threshold))
        recent = list(self.history)[-3:]
        rest = np.median([h.smooth for h in recent], axis=0) if recent else heights
        alpha = min(0.94, max(0.54, 1 - np.exp(-44 * (now - recent[-1].time)))) if recent else 1
        smooth = heights if not recent else alpha * heights + (1 - alpha) * recent[-1].smooth
        current = Frame(now, tips, heights, smooth, palm, scale, gray, joints, rest, tuple(self.targets))
        flow = {}
        for i in range(5):
            if i in self.held:
                self.lift(i, heights[i], depths[i])
            elif (
                i not in self.pending
                and now - self.last_hit[i] > 0.13
                and len(recent) >= 2
                and now - self.history[0].time >= 0.083
            ):
                self.strike(i, current, depths[i], flow)
        hits = self.resolve(current, profiles, depths)
        current.targets = tuple(self.targets)
        self.history.append(current)
        return hits


class Keyboard:
    def __init__(self):
        self.tracks = []
        self.threshold = 0.18
        self.piano = True
        self.profiles = {}
        self.calibration = None
        self.prompt = ""
        self.shift = 0

    def move(self, shift):
        self.shift = int(np.clip(shift, 94 - TOP, H - 86 - LENGTH - TOP))
        for hand in self.tracks:
            hand.align()

    def calibrate(self):
        self.tracks.clear()
        self.prompt = ""
        self.calibration = Calibration() if self.calibration is None else None

    def step(self, data, now, gray=None):
        if self.calibration is not None:
            self.prompt = self.calibration.step(data, now, self.profiles)
            if self.prompt is None:
                self.calibration = None
                self.prompt = ""
            return [], {}
        tracks = [t for t in self.tracks if now - t.last <= TRACK_TIMEOUT]

        def cost(seq):
            total = 0
            for obs, track in zip(data, seq):
                if track is None:
                    total += 160
                    continue
                dx = obs[4][4, 0] - obs[4][1, 0]
                travel = obs[0] - track.palm
                if not self.piano:
                    travel[1] *= 0.65
                total += np.linalg.norm(travel) + (100 if track.direction * dx < -0.28 * obs[1] else 0)
            return total

        order = min(permutations(tracks + [None] * len(data), len(data)), key=cost)
        visible = []
        hits = {}
        for obs, t in zip(data, order):
            if t is None:
                taken = {u.color for u in list(order) + visible if u is not None}
                preferred = int(obs[4][4, 0] < obs[4][1, 0])
                t = Hand(1 - preferred if preferred in taken else preferred)
            for n, gain in t.update(
                obs, now, self.threshold if self.piano else None, gray, self.profiles, self.shift
            ).items():
                hits[n] = max(hits.get(n, 0), gain)
            visible.append(t)
        colors = {t.color for t in visible}
        missing = [t for t in tracks if t.color not in colors]
        for track in missing:
            if track.history or track.skeleton is not None:
                track.reset_motion()
        self.tracks = visible + missing
        return visible, hits

    def detect(self, result, now, frame):
        data, skeletons = [], []
        for landmarks in result.hand_landmarks:
            xy = np.asarray([(p.x * W, p.y * H) for p in landmarks])
            obs = measure(xy)
            if obs is not None:
                data.append(obs)
                skeletons.append(xy)
        if len(data) == 2:
            a, b = data
            size = min(a[1], b[1])
            joint_gap = np.median(np.linalg.norm(skeletons[0] - skeletons[1], axis=1))
            if dist(a[0], b[0]) < 0.42 * size and joint_gap < 0.44 * size:

                def score(i):
                    gap = min(
                        (dist(t.palm, data[i][0]) for t in self.tracks if now - t.last <= TRACK_TIMEOUT),
                        default=0,
                    )
                    sides = getattr(result, "handedness", None)
                    confidence = sides[i][0].score if sides and sides[i] else 0
                    return gap / size - 0.15 * confidence

                best = min(range(2), key=score)
                data, skeletons = [data[best]], [skeletons[best]]
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY) if self.piano else None
        visible, hits = self.step(data, now, gray)
        for track, xy in zip(visible, skeletons):
            if track.skeleton is None:
                track.skeleton = xy
            else:
                diff = xy - track.skeleton
                alpha = np.clip(0.26 + np.linalg.norm(diff, axis=1, keepdims=True) / 42, 0.26, 0.92)
                track.skeleton += alpha * diff
        return visible, hits
