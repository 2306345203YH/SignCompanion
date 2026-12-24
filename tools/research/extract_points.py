"""Extract isolated front-view word sequences, preserving native MediaPipe hand order."""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
import sys
import time
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / '.work'
OUT = WORK / 'points'
FRAMES = WORK / 'csl'
ASSETS = ROOT / 'unity/Assets/StreamingAssets'
MODEL = ASSETS / 'hand_landmarker.task'
POSE_MODEL = ASSETS / 'pose_landmarker_lite.task'
sys.path.insert(0, str(WORK / 'python'))


def target(path, pose=False):
    return (WORK / 'pose' if pose else OUT) / path.relative_to(FRAMES).with_suffix('.npy')


def extract(path, pose=False):
    import mediapipe as mp
    import numpy as np
    from PIL import Image
    from io import BytesIO

    vision = mp.tasks.vision
    if pose:
        options = vision.PoseLandmarkerOptions(
            base_options=mp.tasks.BaseOptions(model_asset_path=str(POSE_MODEL)),
            running_mode=vision.RunningMode.VIDEO, num_poses=1)
        task = vision.PoseLandmarker
    else:
        options = vision.HandLandmarkerOptions(
            base_options=mp.tasks.BaseOptions(model_asset_path=str(MODEL)),
            running_mode=vision.RunningMode.VIDEO, num_hands=2)
        task = vision.HandLandmarker
    with ZipFile(path) as archive, task.create_from_options(options) as detector:
        names = sorted(n for n in archive.namelist() if n.lower().endswith('.jpg'))
        if not names:
            raise ValueError(f'No JPEG frames in {path}')
        shape = (33, 4) if pose else (2, 65)
        points = np.zeros((len(names), *shape), dtype=np.float32)
        for i, name in enumerate(names):
            with Image.open(BytesIO(archive.read(name))) as image:
                frame = mp.Image(image_format=mp.ImageFormat.SRGB, data=np.asarray(image.convert('RGB')))
            detection = detector.detect_for_video(frame, i * 40)
            if pose:
                if detection.pose_landmarks:
                    points[i] = [(p.x, p.y, p.z, p.visibility) for p in detection.pose_landmarks[0]]
                continue
            for j, (hands, landmarks) in enumerate(zip(detection.handedness, detection.hand_landmarks, strict=True)):
                hand = hands[0]
                points[i, j, 0] = {'Left': 0, 'Right': 1}[hand.category_name]
                points[i, j, 1] = hand.score
                points[i, j, 2:] = [v for p in landmarks for v in (p.x, p.y, p.z)]

    output = target(path, pose)
    output.parent.mkdir(parents=True, exist_ok=True)
    tmp = output.with_suffix('.tmp')
    with tmp.open('wb') as stream:
        np.save(stream, points, allow_pickle=False)
    tmp.replace(output)
    return len(names), int(np.count_nonzero(points[:, 0, 3 if pose else 1]))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--watch', action='store_true')
    parser.add_argument('--pose', action='store_true')
    parser.add_argument('--workers', type=int, default=8)
    args = parser.parse_args()
    output = WORK / 'pose' if args.pose else OUT
    output.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        while True:
            start = time.monotonic()
            pending = [p for p in FRAMES.glob('*/*.zip') if not target(p, args.pose).exists()]
            if not pending:
                if not args.watch or (output/'stop').exists():
                    return
                time.sleep(2)
                continue
            pending.sort(key=lambda p: (p.stem, int(p.parent.name)))
            total = detected = 0
            futures = {pool.submit(extract, path, args.pose): path for path in pending}
            for i, result in enumerate(as_completed(futures), 1):
                frames, found = result.result()
                total += frames
                detected += found
                if i % 25 == 0 or i == len(pending):
                    print(f'{i}/{len(pending)} videos, {total} frames, {detected} detections, '
                          f'{total / (time.monotonic() - start):.1f} fps', flush=True)


if __name__ == '__main__':
    main()
