"""Append an optional HLO1 section to a CSL3 model using only the listed training people."""
from pathlib import Path
import struct

import numpy as np
from scipy.linalg import solve
from scipy.spatial.distance import cdist

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
WORK = ROOT/'.work/hello045'
PEOPLE = tuple(range(1, 9))
COLUMNS = np.r_[3:6, 9:12, 14:16, 18:20, 22:24, 26:28, 164:178]
POSITIVE = ('hello', 'joined', 'changes', 'other', 'r_hello')
CONTRAST = ('prefix', 'suffix', 'ambiguous', 'order', 'time')


def projection(x):
    rows = x.reshape(-1, 8, 178)[:, :, COLUMNS].astype(np.float64)
    rows[:, :, 14:] *= 2
    return rows.reshape(-1, 224)


def examples(person):
    if person not in PEOPLE:
        raise ValueError(person)
    path = WORK/f'{person}.npz'
    with np.load(path) as pack:
        signer, mode, group, key, source = pack['keys'].T
        obs = pack['obs']
    assert np.all(signer.astype(int) == person)
    first = np.unique(source, return_index=True)[1]
    use = np.zeros(len(source), dtype=bool)
    use[first] = True
    use &= (mode != 'context') & (obs['hands'] >= 2) & obs['thumb']
    if person == 8:
        use &= group != 'r_hello'  # This composite has uncertain source motion.
    label = np.isin(group, POSITIVE)
    keep = use & (label | np.isin(group, CONTRAST))
    features = projection(obs['x'])
    for scene in ('nat', 'robust'):
        eligible = use & (mode == scene)
        positives = features[eligible & label]
        if not len(positives):
            continue
        for kind in np.unique(group[eligible & ~label]):
            candidates = np.flatnonzero(eligible & ~label & (group == kind))
            distance = cdist(features[candidates], positives).min(axis=1)
            keep[candidates[np.argsort(distance, kind='stable')[:16]]] = True
    return features[keep], label[keep]


def extension(signers):
    people = sorted(signers)
    if not people or len(set(people)) != len(people):
        raise ValueError(people)
    x, y = (np.concatenate(v) for v in zip(*(examples(i) for i in people)))
    points = np.rint(x * 4096)
    assert np.isfinite(points).all() and np.abs(points).max() <= 32767
    features = points / 4096
    gram = np.exp(-cdist(features, features))
    gram.flat[::len(gram)+1] += .1
    weights = solve(gram, y.astype(float), assume_a='pos')
    assert np.isfinite(weights).all()
    return (struct.pack('<4sii', b'HLO1', len(points), points.shape[1]) +
            points.astype('<i2').tobytes() + weights.astype('<f4').tobytes())
