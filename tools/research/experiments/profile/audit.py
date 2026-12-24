"""Replay the profile guidance on paired development views and the existing frontal controls."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from experiments.framing import collect
from extract_points import WORK, MODEL, POSE_MODEL
import extract_points
import extract_hands

pairs = [(fields[0], key) for line in (HERE / "pairs.txt").read_text().splitlines()
         for fields in [line.split()] for key in fields[1:]]
labels = set(collect.IDS) - {"9001"}
assert len(set(pairs)) == len(pairs) == 44 and len(labels) == 236
assert all(1 <= int(p) <= 8 and key in labels for p, key in pairs)


def geometry(pose, aspect):
    left, right = pose[:, 11], pose[:, 12]
    visible = np.minimum(left[:, 3], right[:, 3]) >= .5
    width = np.hypot(left[:, 0] - right[:, 0], (left[:, 1] - right[:, 1]) / aspect)
    narrow = visible & (width < .17)
    profile = narrow & (np.abs(left[:, 2] - right[:, 2]) > 2 * width)
    return visible, narrow, profile


def sequence_counts(poses, aspect):
    return [int(v) for v in np.sum([np.sum(geometry(p, aspect), axis=1) for p in poses], axis=0)]


def audit_pair(pair):
    import mediapipe as mp
    cv2.setNumThreads(1)
    person, key = pair
    left_file = WORK / "csl_left" / person / (key + ".zip")
    # Point the original extraction routines at an isolated temporary folder for this process.
    with TemporaryDirectory() as temp:
        extract_points.WORK = Path(temp)
        extract_points.FRAMES = extract_hands.FRAMES = WORK / "csl_left"
        extract_hands.OUT = Path(temp) / "upper_hands"
        extract_points.extract(left_file, pose=True)
        extract_hands.process(left_file)
        side = np.load(Path(temp) / "pose" / person / (key + ".npy"))
        hands = np.load(Path(temp) / "upper_hands" / person / (key + ".npy"))
    front = np.load(WORK / "upper_hands" / person / (key + ".npy"))
    counts = [int((h[:, 0, 1] > 0).sum()) for h in (front, hands)]
    vision = mp.tasks.vision
    opts = vision.PoseLandmarkerOptions(base_options=mp.tasks.BaseOptions(model_asset_path=str(POSE_MODEL)),
        running_mode=vision.RunningMode.VIDEO, num_poses=1)
    previews = {}
    for view in ("front", "left", "mirror"):
        path = WORK / "csl" / person / (key + ".zip") if view == "front" else left_file
        with ZipFile(path) as z:
            images = [cv2.imdecode(np.frombuffer(z.read(n), np.uint8), 1) for n in sorted(z.namelist())[:2]]
        for size in collect.ZOOMS:
            matrix = np.array([[size/256, 0, 240-size*.5], [0, size/256, 270-size*.42]])
            pose = np.zeros((2, 33, 4))
            with vision.PoseLandmarker.create_from_options(opts) as detector:
                for i, image in enumerate(images):
                    bgr = cv2.warpAffine(image, matrix, (480, 640))
                    if view == "mirror":
                        bgr = cv2.flip(bgr, 1)
                    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
                    frame = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
                    result = detector.detect_for_video(frame, i * 250)
                    if result.pose_landmarks:
                        pose[i] = [(q.x, q.y, q.z, q.visibility) for q in result.pose_landmarks[0]]
            ok, narrow, lateral = geometry(pose, .75)
            previews[view + str(size)] = [ok.all(), narrow.all(), lateral.all(), (narrow & ~lateral).all(), (~ok).all()]
    return side, counts, previews


def main():
    with ProcessPoolExecutor(3, initializer=extract_hands.initialize) as pool:
        side, counts, previews = zip(*pool.map(audit_pair, pairs))
    data = dict(models={m.name: sha256(m.read_bytes()).hexdigest() for m in (MODEL, POSE_MODEL)})
    data["hand_frames"] = np.sum(counts, axis=0).tolist()
    data["two_or_more_hand_frames"] = (np.array(counts) >= 2).sum(axis=0).tolist()
    data["preview"] = {k: np.sum([r[k] for r in previews], axis=0).tolist() for k in previews[0]}
    controls = [np.load(collect.CACHE / f"{p}-{k}.npy") for p in range(1, 9)
                for k in collect.WORDS + collect.OTHER]
    data["frames"] = {str(n): sequence_counts([x[j, :, 130:].reshape(-1, 33, 4) for x in controls], .75)
                      for j, n in enumerate(collect.ZOOMS)}
    data["frames"]["left"] = sequence_counts(side, 1)
    data["frames"]["front"] = sequence_counts(
        (np.load(WORK / "pose" / str(p) / (k + ".npy")) for p in range(1, 9) for k in labels), 1)
    print(json.dumps(data, indent=2), flush=True)
    assert data == json.loads((HERE / "results.json").read_text("utf8"))


if __name__ == "__main__":
    main()
