"""Compare each point sequence to its archive and report missing or ambiguous hands."""
from collections import Counter
import json
from zipfile import ZipFile

import numpy as np
from extract_points import FRAMES, target


def main():
    paths = list(FRAMES.glob('*/*.zip'))
    processed = Counter()
    subjects = Counter()
    no_hands = []
    no_pose = []
    n_pose = pose_frames = pose_empty = pairs = 0
    active_empty = []
    n_frames = both = same = empty = 0
    for path in paths:
        file = target(path)
        pose_file = target(path, True)
        if not file.is_file() and not pose_file.is_file():
            continue
        with ZipFile(path) as z:
            n = len(z.namelist())
        if pose_file.is_file():
            pose = np.load(pose_file, allow_pickle=False)
            if (pose.shape != (n, 33, 4) or pose.dtype != np.float32 or not np.isfinite(pose).all()
                    or not ((pose[:, :, 3] >= 0) & (pose[:, :, 3] <= 1)).all()):
                raise ValueError(pose_file)
            n_pose += 1
            pose_frames += n
            pose_empty += int((~pose.any(axis=(1, 2))).sum())
            if not pose.any():
                no_pose.append(str(path.relative_to(FRAMES)))
            if file.is_file():
                pairs += 1
        if not file.is_file():
            continue
        points = np.load(file, allow_pickle=False)
        if (points.dtype != np.float32 or points.shape != (n, 2, 65)
                or not np.isfinite(points).all() or not np.isin(points[:, :, 0], (0, 1)).all()
                or not ((points[:, :, 1] >= 0) & (points[:, :, 1] <= 1)).all()
                or points[points[:, :, 1] == 0].any()):
            raise ValueError(file)
        hands = (points[:, :, 1] > 0).sum(1)
        processed[path.stem] += 1
        subjects[path.parent.name] += 1
        n_frames += n
        both += int((hands == 2).sum())
        same += int(((hands == 2) & (points[:, 0, 0] == points[:, 1, 0])).sum())
        empty += int((hands == 0).sum())
        if not hands.any():
            no_hands.append(str(path.relative_to(FRAMES)))
        if not ((points[:, :, 1] > 0) & (points[:, :, 3::3].mean(-1) < .72)).any():
            active_empty.append(str(path.relative_to(FRAMES)))
    print(json.dumps(dict(downloaded=len(paths), checked=sum(subjects.values()),
                          per_signer=subjects, complete_words=sum(i == 10 for i in processed.values()),
                          n_frames=n_frames, two_hands=both, same_side=same, no_hand_frames=empty,
                          missed_clips=no_hands, no_high_hands=len(active_empty), pose_checked=n_pose,
                          pose_frames=pose_frames, no_pose_frames=pose_empty, pose_missed=no_pose,
                          valid_pairs=pairs), indent=2))


if __name__ == '__main__':
    main()
