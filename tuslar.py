from collections import deque
from dataclasses import dataclass
from math import dist
from statistics import median

import cv2
import numpy as np

from ayrim import Calibration, select
from dogrula import confirmed, is_downstroke
from kamera import TRACK_TIMEOUT, match_hands, measure, remove_duplicate
from klavye import BLACK, LENGTH, TOP, Aim, H, W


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

    def smooth_skeleton(self, points):
        if self.skeleton is None:
            self.skeleton = points
            return
        change = points - self.skeleton
        distance = np.linalg.norm(change, axis=1, keepdims=True)
        self.skeleton += np.clip(0.26 + distance / 42, 0.26, 0.92) * change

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

    def strike(self, finger, current, depth, flows):
        previous = self.history[-1]
        if current.smooth[finger] < previous.smooth[finger] - 2:
            return
        sparse = current.time - self.history[-2].time > 0.096
        frames = [
            frame for frame in reversed(self.history) if 0.028 <= current.time - frame.time <= 0.18
        ]
        if sparse and len(frames) > 1 and frames[0] is previous:
            frames[0], frames[1] = frames[1], frames[0]

        recent_hits = current.time - self.last_hit < 0.4
        for base in frames:
            note = base.targets[finger]
            if (
                note is None
                or base.time < self.blocked[finger]
                or base.time - self.last_hit[finger] < 0.065
            ):
                continue
            reference = base.rest
            if recent_hits[finger]:
                reference = np.where(recent_hits, np.minimum(base.rest, base.smooth), base.rest)
            change = current.smooth - reference
            if not is_downstroke(base, current, finger, depth, change, sparse):
                continue

            if not recent_hits[finger]:
                neutral = median(frame.raw[finger] for frame in self.history)
                if current.smooth[finger] - neutral < 0.75 * depth:
                    return

            start, end = base.tips[finger, 1], current.tips[finger, 1]
            margin = (end - start) * (0.073 if sparse else 0.13)
            intermediate = any(
                start + margin < frame.tips[finger, 1] < end - margin
                for frame in self.history
                if frame.time > base.time
            )
            previous_drop = previous.smooth[finger] - reference[finger]
            if current.gray is not None:
                if not confirmed(base, current, finger, depth, flows):
                    continue
            elif (
                not sparse
                and not recent_hits[finger]
                and (not intermediate or previous_drop < 0.36 * depth)
            ):
                continue

            if not self.pending:
                self.started = current.time
                self.baseline = reference.copy()
                self.excursion = np.maximum(0, change)
                self.start_tips = base.tips
            speed = max(
                (current.raw[finger] - frame.raw[finger]) / (current.time - frame.time)
                for frame in frames
            )
            minimum = None
            if not intermediate or previous_drop < 0.13 * depth:
                minimum = reference[finger] + 0.63 * depth
            self.pending[finger] = (note, speed, current.smooth[finger], minimum)
            self.targets[finger] = note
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
        self.include_mixed_chords(chosen)
        for i, (note, speed, bottom, _) in self.pending.items():
            self.last_hit[i] = self.started
            if i not in chosen:
                self.targets[i] = self.aims[i].note
                continue
            self.held[i] = (note, max(bottom, current.smooth[i]))
            self.targets[i] = note
            volume = float(np.clip(0.16 + speed / self.scale * 0.18, 0.23, 1.0))
            hits[note] = max(hits.get(note, 0), volume)
            for neighbor in (i - 1, i + 1):
                if 0 <= neighbor < 5 and neighbor not in chosen:
                    self.blocked[neighbor] = self.started + 0.038
        self.pending.clear()
        return hits

    def include_mixed_chords(self, chosen):
        for i in set(self.pending) - chosen:
            for k in tuple(chosen):
                a, b = self.pending[i][0], self.pending[k][0]
                mixed = (a in BLACK) != (b in BLACK)
                separate = abs(self.start_tips[i, 1] - self.start_tips[k, 1]) > 26
                if mixed and separate and self.excursion[i] >= 0.7 * self.excursion[k]:
                    chosen.add(i)
                    break

    def smooth_heights(self, heights, now):
        if not self.history:
            return heights, heights
        recent = list(self.history)[-3:]
        rest = np.median([frame.smooth for frame in recent], axis=0)
        elapsed = now - recent[-1].time
        weight = min(0.94, max(0.54, 1 - np.exp(-44 * elapsed)))
        smooth = weight * heights + (1 - weight) * recent[-1].smooth
        return rest, smooth

    def update(self, obs, now, threshold, gray=None, profiles=None, shift=0):
        palm, scale, tips, heights, joints = obs
        if self.last >= 0 and (
            now - self.last > TRACK_TIMEOUT
            or dist(palm, self.palm) > 0.55 * scale
            or abs(scale - self.scale) > 0.34 * self.scale
            or self.direction * (joints[4, 0] - joints[1, 0]) < 0
        ):
            self.align()
        self.direction = obs.direction
        self.last, self.palm, self.scale, self.tips = now, palm, scale, tips
        if threshold is None:
            return {}
        self.targets = self.position(tips, now, shift)
        while self.history and now - self.history[0].time > 0.35:
            self.history.popleft()
        depths = np.maximum(
            [12, 12, 12, 11, 10], min(scale, 155) * threshold * np.array([0.78, 0.78, 0.78, 0.70, 0.62])
        )
        if gray is None:
            depths.fill(max(16.0, scale * threshold))
        rest, smooth = self.smooth_heights(heights, now)
        current = Frame(now, tips, heights, smooth, palm, scale, gray, joints, rest, tuple(self.targets))
        flows = {}
        ready = len(self.history) >= 2 and now - self.history[0].time >= 0.083
        for i in range(5):
            if i in self.held:
                self.lift(i, heights[i], depths[i])
            elif ready and i not in self.pending and now - self.last_hit[i] > 0.13:
                self.strike(i, current, depths[i], flows)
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
        tracks = [hand for hand in self.tracks if now - hand.last <= TRACK_TIMEOUT]
        order = match_hands(data, tracks, self.piano)
        used_colors = {hand.color for hand in order if hand is not None}
        visible = []
        hits = {}
        threshold = self.threshold if self.piano else None
        for obs, hand in zip(data, order):
            if hand is None:
                color = int(obs.joints[4, 0] < obs.joints[1, 0])
                hand = Hand(1 - color if color in used_colors else color)
                used_colors.add(hand.color)
            notes = hand.update(obs, now, threshold, gray, self.profiles, self.shift)
            for note, volume in notes.items():
                hits[note] = max(hits.get(note, 0), volume)
            visible.append(hand)

        missing = [hand for hand in tracks if hand.color not in used_colors]
        for hand in missing:
            if hand.history or hand.skeleton is not None:
                hand.reset_motion()
        self.tracks = visible + missing
        return visible, hits

    def detect(self, result, now, frame):
        data, skeletons = [], []
        for landmarks in result.hand_landmarks:
            points = np.asarray([(point.x * W, point.y * H) for point in landmarks])
            obs = measure(points)
            if obs is not None:
                data.append(obs)
                skeletons.append(points)

        sides = getattr(result, "handedness", None)
        data, skeletons = remove_duplicate(data, skeletons, self.tracks, now, sides)
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY) if self.piano else None
        visible, hits = self.step(data, now, gray)
        for hand, points in zip(visible, skeletons):
            hand.smooth_skeleton(points)
        return visible, hits
