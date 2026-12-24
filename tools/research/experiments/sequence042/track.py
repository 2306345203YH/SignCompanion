"""Replay 36 frames with one continuous pose tracker across each join, people 1–8."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from zipfile import ZipFile

from pairs import CACHE, EXTRA, PEOPLE, ROOT, WORK, cases, np
from extract_points import POSE_MODEL
from extract_hands import create_detector, detect
import cv2

POINTS = WORK/'continuous'


def initialize():
    global hands
    cv2.setNumThreads(1)
    hands = create_detector()


def path(person, parts):
    return POINTS/f'{person}-{sha256(repr(parts).encode()).hexdigest()}.npy'


def track(job):
    import mediapipe as mp
    p, parts = job
    assert p in PEOPLE
    frames = []
    for k, indices in parts:
        base = CACHE if k in EXTRA else ROOT/'.work'
        with ZipFile(base/f'csl/{p}/{k}.zip') as archive:
            names = sorted(archive.namelist())
            if not frames:
                frames.extend([archive.read(names[0])]*5)
            frames.extend(archive.read(names[i]) for i in indices)
            last = archive.read(names[-1])
    assert len(frames) <= 33
    frames.extend([last]*(36-len(frames)))
    vision = mp.tasks.vision
    opts = vision.PoseLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(POSE_MODEL)),
        running_mode=vision.RunningMode.VIDEO, num_poses=1)
    points = np.zeros((36, 262), np.float32)
    with vision.PoseLandmarker.create_from_options(opts) as pose:
        for i, raw in enumerate(frames):
            frame = cv2.imdecode(np.frombuffer(raw, np.uint8), 1)
            rgb = cv2.cvtColor(cv2.resize(frame, (480, 480)), cv2.COLOR_BGR2RGB)
            rgb = np.pad(rgb, ((80, 80), (0, 0), (0, 0)))
            image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
            result = pose.detect_for_video(image, i*100)
            if result.pose_landmarks:
                points[i, 130:] = [v for q in result.pose_landmarks[0] for v in (q.x, q.y, q.z, q.visibility)]
                points[i, :130] = detect(hands, rgb, points[i, 130:].reshape(33, 4)).ravel()
    assert np.isfinite(points).all()
    target = path(p, parts)
    with target.with_suffix('.tmp').open('wb') as output:
        np.save(output, points, allow_pickle=False)
    target.with_suffix('.tmp').replace(target)


if __name__ == '__main__':
    POINTS.mkdir(exist_ok=True, parents=True)
    jobs = {path(p, parts): (p, parts) for p in PEOPLE for _, _, parts in cases(p)}
    pending = [job for dest, job in jobs.items() if not dest.exists()]
    print(len(jobs), 'unique joins,', len(pending), 'to process', flush=True)
    with ProcessPoolExecutor(max_workers=12, initializer=initialize) as pool:
        for i, _ in enumerate(pool.map(track, pending), 1):
            if i % 50 == 0 or i == len(pending):
                print(i, len(pending), flush=True)
