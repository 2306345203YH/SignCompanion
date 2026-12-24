"""Verify locked phone inputs and screen for re-encodes, independent of recognition."""
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
WORK = ROOT/'.work/test054'
CACHE = ROOT/'.work/transfer050/input'


def pose(data, digest):
    assert sha256(data).hexdigest() == digest
    n = int.from_bytes(data[:4], 'little')
    points = np.frombuffer(data, dtype='<f4', offset=4).reshape(n, 262)
    assert np.isfinite(points).all()
    return points[:, 130:].reshape(n, 33, 4)[:, :17, :2]


old = [str(json.loads(line)['key']) for line in (HERE.parent/'transfer050/paired050.jsonl').read_bytes().splitlines()[1:]]
archive = (CACHE/'original.sha256').read_bytes() + (CACHE/'fresh.sha256').read_bytes()
assert len(archive) == 32 * len(old) == 32 * 296
samples = []
for i in range(0, len(archive), 32):
    digest = archive[i:i+32].hex()
    samples.append(pose((CACHE/digest).read_bytes(), digest))

assert sha256((HERE/'review.csv').read_bytes()).hexdigest() == 'b41f42470771aa41d7e036a2086332c52d76988b2efe3316bdc855574a2fa19d'
assert sha256((HERE/'windows.jsonl').read_bytes()).hexdigest() == '9ff2b5bd44219de4931aaced12d2844b6332605fcefc80d66ef9bb8a86faf32b'
cases = list(csv.DictReader((HERE/'cases.csv').read_text('utf8').splitlines()))
review = list(csv.DictReader((HERE/'review.csv').read_text('utf8').splitlines()))
windows = map(json.loads, (HERE/'windows.jsonl').read_bytes().splitlines())
keys = old.copy()
for case, group, window in zip(cases, review, windows, strict=True):
    key = case['key']
    assert key == group['key'] == window['key'] and key not in keys
    sample = pose((WORK/'inputs'/key).read_bytes(), window['input_sha256'])
    assert len(sample) == window['frames']
    keys.append(key)
    samples.append(sample)

pairs = []
for ix in range(len(old), len(samples)):
    for iy in range(ix):
        diff = np.abs(samples[ix][:, None]-samples[iy][None, :]).mean(axis=(2, 3))
        distance = max(diff.min(axis=0).mean(), diff.min(axis=1).mean())
        if distance < .005:
            pairs.append((keys[ix], keys[iy]))
            print(keys[ix], keys[iy], round(float(distance), 6))
assert pairs == [('408919', '367484'), ('409412', '371405')]
assert [x['key'] for x in review if x['group'] == 'overlap'] == [a for a, _ in pairs]
print(Counter(x['group'] for x in review))
