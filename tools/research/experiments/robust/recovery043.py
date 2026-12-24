"""Recompute the five truncated CSL-Robust-T development clips, never the validation windows."""
from hashlib import sha256
from pathlib import Path
import sys
from zipfile import ZipFile

import numpy as np

from audit_sources import check_file, sources
from prepare import ROOT, SRC, records

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'error_sources'))
from replay import cv, landmarks

DEST = ROOT/'.work/train043/full'
# Original label, 12 Hz frame count and SHA-256 of the little-endian float32 array.
CASES = {
    '186': ('4652', 77, '17daeee2c47d61a85a77c9c55448c22cc949ed3ed369008365a9d4d39fc8e0ee'),
    '204': ('5984', 90, '516ef0d8be912ffadfbf6eaef4728c3f37262ca5eaf8dcbbe102fe9e0ec8bd88'),
    '347': ('outside', 96, '93324e9cf92ff253fda0b66bfc089b9ea0630755973698766791db00629024e7'),
    '380': ('0968', 134, '54454adf3b6c0f779d872c781d573d829b8311f7ef1c22e3c062c7704ff39c19'),
    '688': ('outside', 98, '0d218e0ca71802269b2f09b43d5cdb41bd123f4a3a11f5f1b56934a5bc27bf69'),
}


def recover():
    missing = {r['source']: r['target'] for r in records('training041.csv')
               if r['person']=='01' and r['use']=='insufficient'}
    assert missing == {k: v[0] for k, v in CASES.items()}
    assert (cv.FPS, cv.WINDOW)==(12, 3.6)
    path = SRC/'01.zip'
    check_file(path, sources()[1])
    cv.cv2.setNumThreads(1)
    DEST.mkdir(parents=True, exist_ok=True)
    with ZipFile(path) as archive:
        for k, (label, size, digest) in CASES.items():
            meta, views = cv.decode(archive.read(f'01/{k}.mp4'))
            assert meta['seconds'] > cv.WINDOW and len(views['whole']) == size
            raw = landmarks(views['whole'])
            points = np.frombuffer(raw, dtype='<f4', offset=4).reshape(size, 262)
            if sha256(points.tobytes()).hexdigest() != digest:
                raise ValueError(f'Unexpected landmark data for 01/{k}')
            dest = DEST/f'01-{k}.npy'
            if dest.exists():
                np.testing.assert_array_equal(np.load(dest), points)
            else:
                np.save(dest, points)
            print(f'01/{k} {label} {size} frames verified', flush=True)


if __name__ == '__main__':
    recover()
