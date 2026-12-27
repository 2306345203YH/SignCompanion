"""Prepare private Unity editor test input from existing participant 9 landmarks and frames."""
from pathlib import Path
from zipfile import ZipFile

import numpy as np

work = Path(__file__).resolve().parents[2] / ".work"
out = work / "phrase060"
out.mkdir(parents=True, exist_ok=True)
for word, count in (("5094", 14), ("1325", 12)):
    hands = np.load(work / f"upper_hands/9/{word}.npy").reshape(count, 130)
    pose = np.load(work / f"pose/9/{word}.npy").reshape(count, 132)
    frames = np.column_stack([hands, pose]).astype("<f4")
    assert np.isfinite(frames).all()
    with ZipFile(work / f"csl/9/{word}.zip") as source:
        names = sorted(source.namelist())
        assert len(names) == count
        for i, name in enumerate(names):
            (out / f"{word}-{i}.jpg").write_bytes(source.read(name))
    (out / f"{word}.bin").write_bytes(frames.tobytes())
    print(word, count, "frames")
