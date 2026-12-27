"""Extract pose and hand measurements from the front-facing CSL clips."""
import hashlib
import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

os.environ['OPENBLAS_NUM_THREADS'] = '1'
import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / 'unity/Assets'
MODELS = ASSETS / 'StreamingAssets'
CACHE = ROOT / '.work/avatar/measurements3d'


def sources():
    return sorted(p for p in (ASSETS / 'CSL').rglob('*.mp4') if p.parent.name != 'Left')


def initialize():
    import mediapipe as mp
    global body, hands, rgb
    cv2.setNumThreads(1)
    vision = mp.tasks.vision
    rgb = lambda a: mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(a))
    body = vision.PoseLandmarker.create_from_options(vision.PoseLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(MODELS/'pose_landmarker_lite.task')),
        min_pose_detection_confidence=.36, min_pose_presence_confidence=.35))
    hands = vision.HandLandmarker.create_from_options(vision.HandLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(MODELS/'hand_landmarker.task')),
        num_hands=2, min_hand_detection_confidence=.25, min_hand_presence_confidence=.28))


def detect(frame):
    h, w = frame.shape[:2]
    assert h == w
    pose = np.zeros((33, 4), np.float32)
    measured = body.detect(rgb(frame))
    if measured.pose_landmarks:
        pose[:] = [(p.x, p.y, p.z, p.visibility) for p in measured.pose_landmarks[0]]
    boxes = [(0, 0, w)]
    if min(pose[11:13, 3]) > .5:
        shoulder = pose[11:13, :2]
        center = shoulder.mean(axis=0)
        span = np.linalg.norm(shoulder[1] - shoulder[0])
        for i in range(2):
            # Focus on the extended wrist, including room for all five fingers.
            at = pose[15+i, :2] * .45 + pose[19+i, :2] * .55
            if pose[15+i, 3] > .1:
                size = min(w, max(64, round(1.32 * span * w)))
                x, y = np.clip(np.rint(at * w - size / 2), 0, w-size).astype(int)
                boxes.append((x, y, size))
        size = min(w, max(64, round(2.6 * span * w)))
        if size < .93*w:
            x, y = np.clip(np.rint(center * w - size / 2), 0, w-size).astype(int)
            boxes.append((x, y, size))
    points = np.zeros((8, 21, 3), np.float32)
    geometry = np.zeros_like(points)
    side = np.zeros(8, np.float32)
    for idx, (x, y, size) in enumerate(boxes):
        detection = hands.detect(rgb(frame[y:y+size, x:x+size]))
        for j, hand in enumerate(detection.hand_landmarks):
            k = idx*2 + j
            label = detection.handedness[j][0]
            side[k] = label.score * (1 if label.category_name == 'Left' else -1)
            points[k] = [((p.x*size+x)/w, (p.y*size+y)/h, p.z*size/w) for p in hand]
            geometry[k] = [(p.x, p.y, p.z) for p in detection.hand_world_landmarks[j]]
    return pose, points, side, geometry


def measure(src):
    dest = CACHE / (src.stem+'.npz')
    digest = hashlib.sha256(src.read_bytes()).hexdigest()
    if dest.exists():
        with np.load(dest) as old:
            if old['digest'] == digest:
                return
    reader = cv2.VideoCapture(str(src))
    fps = reader.get(cv2.CAP_PROP_FPS)
    count = int(reader.get(cv2.CAP_PROP_FRAME_COUNT))
    rows = []
    while True:
        ok, img = reader.read()
        if not ok:
            break
        rows.append(detect(cv2.cvtColor(img, cv2.COLOR_BGR2RGB)))
    reader.release()
    assert len(rows) == count > 0
    poses, points, labels, geometry = map(np.array, zip(*rows))
    np.savez(dest, digest=digest, fps=fps, poses=poses, points=points, labels=labels, geometry=geometry)


if __name__ == '__main__':
    CACHE.mkdir(exist_ok=True, parents=True)
    clips = sources()
    assert len(clips) == len({p.stem for p in clips})
    with ProcessPoolExecutor(max_workers=7, initializer=initialize) as pool:
        for i, _ in enumerate(pool.map(measure, clips), 1):
            if i % 20 == 0 or i == len(clips):
                print(f'{i}/{len(clips)}', flush=True)
