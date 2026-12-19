from itertools import permutations
from math import dist
from pathlib import Path
from typing import NamedTuple

import cv2
import mediapipe as mp
import numpy as np

TRACK_TIMEOUT = 0.12


def open_camera():
    camera = cv2.VideoCapture(0)
    camera.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
    return camera


def tracker():
    path = Path(__file__).with_name("hand_landmarker.task")
    options = mp.tasks.vision.HandLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(path)),
        running_mode=mp.tasks.vision.RunningMode.VIDEO,
        num_hands=2,
        min_hand_detection_confidence=0.45,
        min_hand_presence_confidence=0.46,
        min_tracking_confidence=0.45,
    )
    return mp.tasks.vision.HandLandmarker.create_from_options(options)


def detect_hands(frame, model, timestamp):
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
    return model.detect_for_video(image, timestamp)


class Observation(NamedTuple):
    palm: np.ndarray
    scale: float
    tips: np.ndarray
    heights: np.ndarray
    joints: np.ndarray

    @property
    def direction(self):
        return 1 if self.joints[4, 0] > self.joints[1, 0] else -1


def measure(xy):
    if xy.shape != (21, 2) or not np.isfinite(xy).all():
        return None
    palm = xy[[0, 5, 9, 13, 17]].mean(axis=0)
    scale = max(dist(xy[5], xy[17]), dist(xy[0], xy[9]))
    if scale < 38:
        return None
    tips = xy[[4, 8, 12, 16, 20]]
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
    return Observation(palm, scale, tips, offset, joints)


def remove_duplicate(data, skeletons, tracks, now, sides):
    if len(data) != 2:
        return data, skeletons
    first, second = data
    size = min(first.scale, second.scale)
    palm_gap = dist(first.palm, second.palm)
    joint_gap = np.median(np.linalg.norm(skeletons[0] - skeletons[1], axis=1))
    if palm_gap >= 0.42 * size or joint_gap >= 0.44 * size:
        return data, skeletons

    def score(i):
        distances = [
            dist(hand.palm, data[i].palm) for hand in tracks if now - hand.last <= TRACK_TIMEOUT
        ]
        confidence = sides[i][0].score if sides and sides[i] else 0
        return min(distances, default=0) / size - 0.15 * confidence

    best = min(range(2), key=score)
    return [data[best]], [skeletons[best]]


def match_hands(data, tracks, piano):
    def cost(order):
        total = 0
        for obs, hand in zip(data, order):
            if hand is None:
                total += 160
                continue
            travel = obs.palm - hand.palm
            if not piano:
                travel[1] *= 0.65
            total += np.linalg.norm(travel)
            width = obs.joints[4, 0] - obs.joints[1, 0]
            if hand.direction * width < -0.28 * obs.scale:
                total += 100
        return total

    options = permutations(tracks + [None] * len(data), len(data))
    return min(options, key=cost)
