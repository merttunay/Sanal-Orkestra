import cv2
import numpy as np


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
