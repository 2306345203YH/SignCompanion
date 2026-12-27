"""Match multi-crop measurements to anatomical arms and export Unity keyframes."""
import csv
import hashlib
import struct
from pathlib import Path
import cv2
import numpy as np
from extract import ASSETS, CACHE, sources


def length(v):
    return np.linalg.norm(v, axis=-1)


def smooth(points, weight):
    # The source runs at only 6 fps. Keep peaks rather than applying a wide filter.
    result = points.copy()
    result[1:-1] += weight * (points[:-2] + points[2:] - 2 * points[1:-1])
    return result


def assign(pose, candidates, labels):
    """Pick a distinct wrist per side, prioritizing pose proximity over handedness."""
    wrists = pose[:, [16, 15], :2]
    fingers = (pose[:, [20, 19], :2] + pose[:, [18, 17], :2]) / 2
    points = candidates[..., :2]
    palm = points[:, :, [5, 9, 13, 17]].mean(axis=2)
    size = length(candidates[:, :, 9] - candidates[:, :, 0])
    width = length(candidates[:, :, 5] - candidates[:, :, 17])
    separation = length(wrists[:, :, None] - points[:, None, :, 0])
    knuckles = length(fingers[:, :, None] - palm[:, None])
    # In the non-mirrored clips, observed anatomical right is usually labelled Right.
    side = np.array([-1, 1])[None, :, None] * labels[:, None]
    cost = separation + .35 * knuckles + .035 * (1 - side)
    cost += .20 * abs(size[:, None] - .225)
    cost += .10 * (width[:, None] < .045)
    cost += np.where((labels == 0) | (size < .085) | (size > .405), 10, 0)[:, None]
    n, _, k = cost.shape
    costs = np.full((n, 2, k+1), .34)
    costs[:, :, :k] = cost
    # At contact, the pose model often places both wrists on the top hand.
    # Keep a distinct, corroborated lower hand even if its wrist lies farther away.
    close = length(wrists[:, 0] - wrists[:, 1]) < .45
    votes = (length(points[:, :, None, 0] - points[:, None, :, 0]) < .09).sum(axis=2)
    supported = (votes[:, None] >= 2) & (side > .93) & close[:, None, None]
    costs[:, :, :k] -= .245 * supported
    pairs = costs[:, 0, :, None] + costs[:, 1, None, :]
    same = (length(points[:, :, None, 0] - points[:, None, :, 0]) < .14) & (
        length(palm[:, :, None] - palm[:, None, :]) < .15)
    pairs[:, :k, :k] += same * 10
    ids = np.stack(np.unravel_index(pairs.reshape(n, -1).argmin(axis=1), (k+1, k+1)), axis=1)
    ids_safe = np.minimum(ids, k-1)
    scores = np.take_along_axis(cost, ids_safe[:, :, None], axis=2).squeeze(-1)
    quality = np.where(ids == k, 0, np.clip(1.1 - 2 * scores, .4, 1))
    return ids_safe, quality


def blend(a, b, fraction):
    # Interpolating opposite-facing palms in screen space collapses the hand.
    # Rotate into a common basis first. Avoid reflections when the pose flips.
    mcp = [4, 8, 12, 16]
    u, _, vt = np.linalg.svd(a[mcp].T @ b[mcp])
    u[:, -1] *= np.linalg.det(u @ vt)
    turn = u @ vt
    axis = cv2.Rodrigues(turn)[0]
    return ((1-fraction)*a + fraction*b @ turn.T) @ cv2.Rodrigues(fraction*axis)[0]


def fill(shape, confidence):
    # Only interpolate gaps bracketed by real observations within three frames.
    valid = np.flatnonzero(confidence > 0)
    for i in np.flatnonzero(confidence == 0):
        prev, post = valid[valid < i], valid[valid > i]
        if len(prev) and len(post) and post[0] - prev[-1] <= 4:
            a, b = prev[-1], post[0]
            shape[i] = blend(shape[a], shape[b], (i-a)/(b-a))
            confidence[i] = .32
        elif len(valid) and min(abs(valid-i)) == 1:
            shape[i] = shape[valid[abs(valid-i).argmin()]]
            confidence[i] = .2
        else:
            shape[i] = 0


def motion(data):
    p = data['poses'][:, :, :3]
    span = length(p[:, 11, :2] - p[:, 12, :2])
    assert (span > .15).all() and (p[:, 11, 0] > p[:, 12, 0]).all()
    center = p[:, 11:13].mean(axis=1)
    scale = np.array([1., -1., 1.]) / span[:, None]
    pose = (p - center[:, None]) * scale[:, None]
    pts = data['points'].astype(float)
    pts[..., :2] -= center[:, None, None, :2]
    pts *= scale[:, None, None]
    ids, quality = assign(pose, pts, data['labels'])
    selected = np.arange(len(p))[:, None], ids
    hands = pts[selected]
    arms = pose[:, [[12, 14, 16], [11, 13, 15]]].copy()
    arms[:, :, 2, :2] += (hands[:, :, 0, :2] - arms[:, :, 2, :2]) * (.8*quality[:, :, None])
    # Pose z is relative and strongly exaggerated. Preserve wrist order while
    # limiting depth to a plausible arm reach. Hand z is relative to the wrist.
    arms[:, :, 0, 2] = 0
    arms[:, :, 1, 2] = np.clip(.19 * arms[:, :, 1, 2], -.45, .14)
    arms[:, :, 2, 2] = np.clip(.235 * arms[:, :, 2, 2], -1.15, .05)
    arms = smooth(arms, .085)
    shape = hands[:, :, 1:] - hands[:, :, :1]
    # Hand-world landmarks keep finger depth in foreshortened views. Align them
    # to image measurements using the radii of the four metacarpals.
    world = data['geometry'][selected] * [1., -1., 1.]
    world = world[:, :, 1:] - world[:, :, :1]
    for geometry in (shape, world):
        radius = length(geometry[:, :, [4, 8, 12, 16]]).mean(axis=-1)
        geometry *= (.22 / radius.clip(.001))[:, :, None, None]
    # Reject the world estimate when its wrist and fingertip scale disagree.
    outlier = length(world).max(axis=2) > .62
    shape = np.where(outlier[..., None, None], shape, .40 * shape + .60 * world)
    # An edge-on palm may have collapsed to a line. Such a frame has no
    # meaningful wrist rotation. Borrow orientation only from adjacent frames.
    normal = length(np.cross(shape[:, :, 4], shape[:, :, 16]))
    degenerate = (normal < .002) | (length(shape).max(axis=2) > .62)
    quality[degenerate] = 0
    measured = quality > 0
    for side in range(2):
        fill(shape[:, side], quality[:, side])
    # Damp jitter in stable holds, leaving rapid hand rotations intact.
    delta = length(shape[1:] - shape[:-1]).mean(axis=2)
    stable = (delta[1:] < .12) & (delta[:-1] < .12) & (quality[1:-1] > 0)
    shape[1:-1] += stable[..., None, None] * (smooth(shape, .18)[1:-1] - shape[1:-1])
    positions = np.concatenate([arms, shape + arms[:, :, 2:3]], axis=2)
    raised = arms[:, :, 2, 1] > -1.2
    row = [len(arms), measured.sum(), (quality > 0).sum(), raised.sum(),
           (raised & measured).sum(), (raised & (quality > 0)).sum()]
    assert np.isfinite(positions).all()
    return np.concatenate([quality[:, :, None], positions.reshape(len(arms), 2, 69)], axis=2), row


def main():
    clips = sources()
    output = ASSETS / 'Resources/SignMotion.bytes'
    rows = []
    payload = bytearray(struct.pack('<4si', b'SGM1', len(clips)))
    for clip in clips:
        with np.load(CACHE / (clip.stem+'.npz')) as data:
            assert data['digest'] == hashlib.sha256(clip.read_bytes()).hexdigest(), clip
            frames, row = motion(data)
            key = clip.stem.encode('ascii')
            assert 0 < len(key) < 128
            payload.extend(bytes([len(key)]) + key + struct.pack('<if', len(frames), data['fps']))
            payload.extend(frames.astype('<f4').tobytes())
            rows.append([clip.stem] + row)
    output.write_bytes(payload)
    with Path(__file__).with_name('coverage.csv').open('w', encoding='utf8', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['stem', 'frames', 'measured_hands', 'filled_and_measured',
                         'raised_hands', 'raised_measured', 'raised_filled_and_measured'])
        writer.writerows(rows)
    print(len(clips), 'clips', len(payload), 'bytes', np.array([r[1:] for r in rows]).sum(axis=0))


if __name__ == '__main__':
    main()
