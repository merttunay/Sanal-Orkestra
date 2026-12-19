from math import dist

import cv2
import numpy as np


def is_downstroke(base, current, finger, depth, change, sparse):
    dt = current.time - base.time
    drop = change[finger]
    min_drop = depth * (0.90 if sparse else 1.0)
    min_speed = depth * (4.6 if sparse else 5.8)
    if drop < min_drop or drop / dt < min_speed:
        return False

    dx, dy = current.tips[finger] - base.tips[finger]
    if dy < 0.60 * depth or abs(dx) > min(27, drop * 0.85 + 6):
        return False
    if abs(current.palm[0] - base.palm[0]) > min(22, current.scale * 0.18):
        return False

    shared_drop = max(0, np.partition(change, 1)[1])
    if drop - shared_drop >= 0.65 * depth:
        return True
    if abs(current.scale - base.scale) > 0.06 * base.scale:
        return False
    if dist(current.palm, base.palm) > depth:
        return False
    slow_hand = change.min() > 0.35 * depth and dy / dt < 2 * current.scale
    return current.gray is not None or not slow_hand


def match_tip(previous, current, point, target):
    x, y = map(round, point)
    u, v = map(round, target)
    if (
        min(x, y, u, v) < 24
        or max(x, u) + 24 >= previous.shape[1]
        or max(y, v) + 24 >= previous.shape[0]
    ):
        return None
    patch = previous[y - 18 : y + 19, x - 18 : x + 19]
    if patch.std() < 3:
        return None
    static = current[y - 18 : y + 19, x - 18 : x + 19]
    if cv2.matchTemplate(static, patch, cv2.TM_CCOEFF_NORMED)[0, 0] > 0.66:
        return None
    search = current[v - 24 : v + 25, u - 24 : u + 25]
    scores = cv2.matchTemplate(search, patch, cv2.TM_CCOEFF_NORMED)
    _, score, _, (dx, dy) = cv2.minMaxLoc(scores)
    if score >= 0.84 and 0 < dx < 12 and 0 < dy < 12:
        return u + dx - 6 - x, v + dy - 6 - y
    return None


def motion(before, after):
    previous, current = before.gray, after.gray
    tips, joints = before.tips, before.roots
    next_tips, next_joints = after.tips, after.roots
    radius = np.clip(after.scale * 0.055, 3, 9)
    offsets = np.array([[0, 0], [1, 0], [-1, 0], [0, 1], [0, -1], [0, 0.5], [0, -0.5]]) * radius
    samples = np.vstack((tips, joints))[:, None, :] + offsets
    points = np.ascontiguousarray(samples.reshape(-1, 1, 2), np.float32)
    predicted = np.vstack((next_tips, next_joints))[:, None, :] + offsets
    guess = np.ascontiguousarray(predicted.reshape(-1, 1, 2), np.float32)
    options = dict(
        winSize=(13, 13),
        maxLevel=1,
        criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 15, 0.03),
    )
    forward, valid, error = cv2.calcOpticalFlowPyrLK(
        previous, current, points, guess, flags=cv2.OPTFLOW_USE_INITIAL_FLOW, **options
    )
    back, valid_back, _ = cv2.calcOpticalFlowPyrLK(
        current, previous, forward, points.copy(), flags=cv2.OPTFLOW_USE_INITIAL_FLOW, **options
    )
    valid = (valid & valid_back).ravel().astype(bool)
    valid &= np.linalg.norm(back - points, axis=2).ravel() < 1.8
    valid &= error.ravel() < 22
    for i, (x, y) in enumerate(tips):
        patch = (int(round(x)), int(round(y)))
        if not (14 < x < previous.shape[1] - 14 and 14 < y < previous.shape[0] - 14):
            valid[i * 7 : i * 7 + 7] = False
            continue
        a, b = patch
        region = np.s_[b - 13 : b + 14, a - 13 : a + 14]
        diff = cv2.absdiff(previous[region], current[region])
        if np.count_nonzero(diff > 12) < 40:
            valid[i * 7 : i * 7 + 7] = False
    valid = valid.reshape(10, -1)
    shifts = (forward - points).reshape(samples.shape)
    vectors = np.array(
        [np.median(v[ok], axis=0) if ok.sum() >= 3 else [np.nan, np.nan] for v, ok in zip(shifts, valid)]
    )
    for i in range(5):
        if not np.isfinite(vectors[i]).all() and next_tips[i, 1] - tips[i, 1] >= 8:
            shift = match_tip(previous, current, tips[i], next_tips[i])
            if shift is not None:
                vectors[i] = shift
    roots = vectors[5:]
    reliable = roots[np.isfinite(roots).all(axis=1)]
    base = np.median(reliable, axis=0) if len(reliable) >= 2 else np.zeros(2)
    return vectors[:5], vectors[:5] - base


def confirmed(base, current, finger, depth, flows):
    if base.gray is None:
        return False
    if base.time not in flows:
        flows[base.time] = motion(base, current)
    absolute, relative = flows[base.time]
    dx, dy = relative[finger]
    return (
        absolute[finger, 1] >= max(8.0, 0.48 * depth)
        and dy >= max(8.0, 0.48 * depth)
        and abs(dx) < dy * 1.25 + 3
    )
