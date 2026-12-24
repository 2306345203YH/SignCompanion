"""Replay 0.3.8 and a 25% grey-wall training mix on development signers 1–8."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

os.environ.update(OPENBLAS_NUM_THREADS='2', DOTNET_PROCESSOR_COUNT='2')
import numpy as np
from scipy.spatial.distance import pdist, squareform

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1]), str(HERE.parent/'tilt'), str(HERE.parent/'boundary')]
import train_recognizer as tr
import score
from verify import build, digest

CACHE = tr.WORK/'match038/room'
PEOPLE = range(1, 9)
CODES = tr.IDS + tr.EXCLUSIONS
OUTSIDE = (tr.HERE/'background_033.txt').read_text().split()
assert len(set(OUTSIDE)) == 200 and set(OUTSIDE).isdisjoint(tr.SOURCE_IDS)
assert set(score.OTHER) <= set(OUTSIDE) and set(score.WORDS) <= set(tr.IDS[:-1])


def grey(person, code):
    v = np.load(CACHE/f'fit/{person}-{code}.npy')
    # Replay feature-only mode takes height units, as in tr.portrait_features.
    for h in (2, 67):
        v[:, h:h+63:3] *= .75
        v[:, h+2:h+63:3] *= .75
    v[:, 130::4] *= .75
    v[:, 132::4] *= .75
    return v


def compare(folder):
    tr.RUNTIME = build(tr.ROOT, folder, 'base')
    reference = json.loads((HERE.parent/'capture/camera038.json').read_text())
    assert digest(folder/'SignRecognizer.cs') == reference['hashes']['SignRecognizer.cs']
    scales = np.load(tr.HERE/'feature_scales.npy').ravel()
    x, y, who, distances = tr.table(PEOPLE, scales)
    indices = np.flatnonzero(y != tr.IDS.index('9001'))
    videos = [grey(who[i], CODES[y[i]]) for i in indices]
    mixed, missing = x.copy(), []
    for i, v in zip(indices, tr.replay(videos), strict=True):
        if v is None:
            missing.append(f'{who[i]}/{CODES[y[i]]}')
        else:
            mixed[i] += .25 * (v - mixed[i])

    def fold(p):
        mask = who != p
        model = folder/f'fold{p}.bytes'
        tr.save_model(features[mask], y[mask], model, distances[np.ix_(mask, mask)], scales)
        if name == 'standard':
            assert digest(model) == reference['folds'][p-1]
        raw = [('original', p, k, 'word' if k in tr.IDS else 'outside', tr.clip(p, k, 'upper_hands'))
               for k in tr.IDS[:-1] + OUTSIDE]
        brick = [('brick', p, k, 'word' if k in score.WORDS else 'outside', np.load(CACHE/f'check/{p}-{k}.npy'))
                 for k in score.WORDS + score.OTHER]
        rows = score.evaluate(p, raw, 1., False, tr, folder, False)
        rows.extend(score.evaluate(p, brick, .75, True, tr, folder, False))
        return digest(model), rows

    report = dict(templates=len(x), mixed=len(indices)-len(missing), missing=missing)
    for name, features in [('standard', x), ('grey25', mixed)]:
        if name == 'grey25':
            distances = squareform(pdist(features*scales, 'cityblock'))
        with ThreadPoolExecutor(4) as pool:
            hashes, batches = zip(*pool.map(fold, PEOPLE))
        rows = [r for batch in batches for r in batch]
        groups = score.summarize_groups(rows)
        report[name] = dict(folds=list(hashes), original=groups['original']['raw'], brick=groups['brick']['raw'])
    return report


if __name__ == '__main__':
    with TemporaryDirectory() as tmp:
        report = compare(Path(tmp))
    path = HERE/'results.json'
    if path.exists():
        assert json.loads(path.read_text()) == report
        print('Matched archived comparison')
    else:
        path.write_text(json.dumps(report, indent=2)+'\n')
