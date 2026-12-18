import cv2
import numpy as np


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


def motion(previous, current, tips, joints, scale, next_tips, next_joints):
    radius = np.clip(scale * 0.055, 3, 9)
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


def confirmed(flow, finger, depth):
    absolute, relative = flow
    dx, dy = relative[finger]
    return (
        absolute[finger, 1] >= max(8.0, 0.48 * depth)
        and dy >= max(8.0, 0.48 * depth)
        and abs(dx) < dy * 1.25 + 3
    )
