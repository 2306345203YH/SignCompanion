"""Development-only greeting tests. Labels identify source sequences, not continuous translations."""
from functools import lru_cache
from pathlib import Path
import json
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE.parents[1]))
import train_recognizer as tr

WORK = ROOT/'.work/sequence042'
CACHE = WORK/'.work'
PEOPLE = range(1, 9)
EXTRA = ('1175', '4349', '0188', '2343')
PREFIX = ('1928', '6450', '4652', '5742', '1770', '2386', '2130', '0090')
SUFFIX = ('1325', '0198', '2462', '2498', '3672', '4046', '0188', '2343')
AMBIGUOUS = (('1925', '1175'), ('1925', '4349'), ('3382', '2092'), ('6571', '2092'))
TIMES = ('1224', '3645', '1406')
COUNTS = dict(hello=1, joined=10, time=3, catalog=19, prefix=16, suffix=16,
              ambiguous=8, order=3, single=6)


@lru_cache(maxsize=128)
def source(person, code, portrait):
    if person not in PEOPLE or code not in tr.SOURCE_IDS.union(EXTRA):
        raise ValueError((person, code))
    base = CACHE if code in EXTRA else ROOT/'.work'
    if portrait:
        return np.load(base/f'posture037/points/{person}-{code}.npy')
    if code not in EXTRA:
        return tr.clip(person, code, 'upper_hands')
    hands, pose = [np.load(base/f'{d}/{person}/{code}.npy') for d in ('upper_hands', 'pose')]
    return np.hstack((hands.reshape(-1, 130), pose.reshape(-1, 132)))


def region(person, code):
    v = source(person, code, False)
    wrists = v[:, 130:].reshape(-1, 33, 4)[:, [15, 16], 1].min(axis=1)
    active = np.flatnonzero(wrists < .72)
    if not len(active):
        return list(range(len(v)))
    return list(range(max(0, active[0]-1), min(len(v), active[-1]+2)))


def cases(person):
    """Yield (group, key, tuple of (source code, original zero-based frame indices))."""
    if person not in PEOPLE:
        raise ValueError(person)
    a, b = ('1925', region(person, '1925')), ('2092', region(person, '2092'))
    yield 'hello', '1925+2092/base', (a, b)
    u, v = [source(person, k, False)[idx][:, 130:].reshape(-1, 33, 4)[:, [15, 16], :2] for k, idx in (a, b)]
    u, v = [t[:, t[:, :, 1].min(axis=0).argmin()] for t in (u, v)]
    pa, pb = u[:, 1].argmin(), v[:, 1].argmin()
    for r, s in ((1, 0), (0, 1), (1, 1), (2, 1), (1, 2), (2, 2)):
        yield 'joined', f'1925+2092/cut{r}{s}', (
            (a[0], a[1][:max(pa+1, len(u)-r)]), (b[0], b[1][min(pb, s):]))
    ia, ib = np.indices((len(u), len(v)))
    use = (ia >= pa) & (ib <= pb) & (u[:, 1, None] < .62) & (v[:, 1] < .62)
    dist = np.linalg.norm(u[:, None]-v, axis=-1)
    i, j = np.unravel_index(np.where(use, dist, np.inf).argmin(), dist.shape)
    assert use[i, j]
    first, last = a[1][:i+1], b[1][j:]
    for tag, left, right in [('near', first, last), ('peak', a[1][:pa+1], b[1][pb:]),
                              ('longA', first+first[-1:], last), ('longB', first, last[:1]+last)]:
        yield 'joined', '1925+2092/'+tag, ((a[0], left), (b[0], right))
    catalog = json.loads((ROOT/'content/sign_catalog_300.json').read_bytes())['records']
    for r in catalog:
        codes = r['clips']
        if r['kind'] == 'sequence' and codes != ['1925', '2092'] and set(codes) <= tr.SOURCE_IDS:
            group = 'time' if codes[0] in TIMES and codes[1:] == ['2092'] else 'catalog'
            yield group, '+'.join(codes)+'/base', tuple((k, region(person, k)) for k in codes)
    for group, pairs in [('prefix', [(k, b[0]) for k in PREFIX]),
                         ('suffix', [(a[0], k) for k in SUFFIX]), ('ambiguous', AMBIGUOUS)]:
        for k, l in pairs:
            first, last = region(person, k), region(person, l)
            for name, kept in [('base', first), ('early', first[:-1])]:
                yield group, f'{k}+{l}/{name}', ((k, kept), (l, last))
    for left, right in ((b, a), (a, a), (b, b)):
        yield 'order', f'{left[0]}+{right[0]}/cut11', ((left[0], left[1][:-1]), (right[0], right[1][1:]))
    for k in (*EXTRA, a[0], b[0]):
        yield 'single', k+'/raw', ((k, list(range(len(source(person, k, False))))),)


def samples(person, portrait=False):
    """Yield (group, key, float32 frames[n,262]). Use aspect .75 for portrait, 1 for front."""
    for group, key, parts in cases(person):
        v = np.concatenate([source(person, k, portrait)[idx] for k, idx in parts])
        assert v.shape[1:] == (262,) and len(v) > 0 and np.isfinite(v).all()
        yield group, key, v
