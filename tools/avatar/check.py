"""Independently check the Unity animation stream against every local vocabulary item."""
import csv
import json
from pathlib import Path
import struct

import cv2
import numpy as np

ASSETS = Path(__file__).resolve().parents[2] / 'unity/Assets'
TABLE = ASSETS / 'StreamingAssets/catalog'


def check():
    videos = {}
    terms = {}
    for catalog in ('sign_catalog_300', 'phrases', 'senses'):
        rows = json.loads((TABLE / (catalog+'.json')).read_text('utf8'))['records']
        for row in rows:
            if not row['video_file'].startswith('CSL/'):
                continue
            path = ASSETS / row['video_file']
            assert path.is_file() and path.parent.name != 'Left'
            assert videos.setdefault(path.stem, path) == path
            assert row['term'] not in terms
            terms[row['term']] = path.stem
    assert len(terms) == 300 and len(videos) == 277
    with Path(__file__).with_name('coverage.csv').open(encoding='utf8') as f:
        counts = {r[0]: list(map(int, r[1:])) for r in list(csv.reader(f))[1:]}
    assert counts.keys() == videos.keys()
    poses = {}
    with (ASSETS / 'Resources/SignMotion.bytes').open('rb') as f:
        assert struct.unpack('<4si', f.read(8)) == (b'SGM1', len(videos))
        for _ in videos:
            key = f.read(f.read(1)[0]).decode('ascii')
            assert key in videos and key not in poses
            n, fps = struct.unpack('<if', f.read(8))
            reader = cv2.VideoCapture(str(videos[key]))
            assert reader.get(cv2.CAP_PROP_FRAME_COUNT) == n
            assert reader.get(cv2.CAP_PROP_FPS) == fps == 6
            reader.release()
            frames = np.frombuffer(f.read(n*560), dtype='<f4').reshape(n, 2, 70)
            assert np.isfinite(frames).all()
            q = frames[:, :, 0]
            assert np.all((0 <= q) & (q <= 1))
            p = frames[:, :, 1:].reshape(n, 2, 23, 3)
            poses[key] = p
            assert np.all(p[:, 0, 0, 0] < 0) and np.all(p[:, 1, 0, 0] > 0), key
            assert np.allclose(p[:, 0, 0], -p[:, 1, 0], atol=1e-5), key
            w = p[:, :, 2]
            assert np.ptp(w, axis=0).max() > .5, key
            assert np.ptp(p[:, :, 3:] - w[:, :, None], axis=0).max() > .15, key
            raised = w[:, :, 1] > -1.2
            normal = np.cross(p[:, :, 11] - w, p[:, :, 7] - p[:, :, 19])
            assert np.all(q[raised] > 0), key
            assert np.all(np.linalg.norm(normal[raised], axis=-1) > .001), key
            assert counts[key] == [n, (q > .35).sum(), (q > 0).sum(), raised.sum(),
                                   (q[raised] > .35).sum(), (q[raised] > 0).sum()], key
        assert not f.read(1)
    hello = poses[terms['你好']][:, 0]
    index = hello[:, 10] - hello[:, 2]
    thumb = hello[:, 6] - hello[:, 2]
    assert np.all(index[3:6, 2] < -.2) and np.all(thumb[3:6, 1] < 0)
    assert np.all(thumb[7:11, 1] > index[7:11, 1] + .1)
    what = poses[terms['什么']][:, 0]
    assert (what[:, 10, 1] - what[:, 2, 1] > .38).sum() >= 3
    print('PASS', len(terms), 'terms', len(poses), 'clips', sum(map(len, poses.values())), 'frames')


if __name__ == '__main__':
    check()
