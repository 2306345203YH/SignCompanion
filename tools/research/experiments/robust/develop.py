"""Replay CSL-Robust development clips with the eight 0.3.9 and 0.4.0 C# folds."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'capture'))
from compare import ROOT, PEOPLE, build, np, score

GROUPS = ('word', 'pending', 'outside')
OUTCOMES = ('correct', 'wrong', 'concrete', 'greeting', 'compare', 'retry')


def inputs():
    with (HERE/'training.csv').open(encoding='utf8') as f:
        rows = list(csv.DictReader(f))
    assert list(PEOPLE) == list(range(1, 9))
    assert len(rows) == 1408 and len({(r['person'], r['source']) for r in rows}) == len(rows)
    assert [int(r['person']) for r in rows] == [p for p in PEOPLE for _ in range(176)]
    assert len({r['target'] for r in rows if r['target'] != 'outside'}) == 88
    assert len({r['source'] for r in rows if r['target'] == 'outside'}) == 88
    fingerprint = sha256()
    videos = []
    for r in rows:
        r['group'] = 'pending' if r['use'] == 'pending' else 'outside' if r['target'] == 'outside' else 'word'
        key = f"{r['person']}-{r['source']}"
        v = np.load(ROOT/'.work/score040/points'/f'{key}.npy')
        assert v.ndim == 2 and v.shape[1] == 262 and 3 <= len(v) <= 44 and np.isfinite(v).all()
        fingerprint.update(key.encode())
        fingerprint.update(v.astype('<f4').tobytes())
        videos.append(v)
    assert [sum(r['group'] == k for r in rows) for k in GROUPS] == [697, 7, 704]
    assert [sum(r['group'] == k and r['use'] == 'insufficient' for r in rows) for k in GROUPS] == [6, 0, 4]
    assert sum(r['use'] == 'train' for r in rows) == 1391
    return rows, videos, fingerprint.hexdigest()


def outcome(row, pred):
    if pred is None:
        return 'retry'
    if isinstance(pred, list):
        return 'compare'
    if pred == '9001':
        return 'greeting'
    if row['group'] != 'word':
        return 'concrete'
    return 'correct' if pred == row['target'] else 'wrong'


def summary(rows, predictions):
    groups = {}
    for g in GROUPS:
        sample = [(r, p) for r, p in zip(rows, predictions, strict=True) if r['group'] == g]
        kinds = [outcome(r, p) for r, p in sample]
        counts = {k: kinds.count(k) for k in OUTCOMES}
        assert sum(counts.values()) == len(sample)
        if g == 'word':
            counts['includes_target'] = sum(isinstance(p, list) and r['target'] in p for r, p in sample)
        counts['n'] = len(sample)
        groups[g] = counts
    return groups


def evaluate(source, version, rows, videos):
    camera = json.loads((HERE.parent/f'capture/camera{version}.json').read_bytes())
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)/'folds'
        folder.mkdir()
        tr, hashes = build(source, folder)
        assert hashes == camera['hashes']
        assert [score.digest(folder/f'fold{p}.bytes') for p in PEOPLE] == camera['folds']
        assert all(r['target'] in tr.IDS[:-1] or r['target'] == 'outside' for r in rows)

        def fold(p):
            batch = videos[(p-1)*176:p*176]
            outputs = tr.replay(batch, folder/f'fold{p}.bytes', aspect=.75)
            assert len(outputs) == 176
            return [r['top'][0].decode() if r['accepted'] else
                    r['top'][:2].astype('U4').tolist() if r['compare'] else None for r in outputs]

        with ThreadPoolExecutor(4) as pool:
            batches = list(pool.map(fold, PEOPLE))
    results = [p for batch in batches for p in batch]
    assert all(p is None for r, p in zip(rows, results, strict=True) if r['use'] == 'insufficient')
    checks = [[r['person'], r['source'], pred] for r, pred in zip(rows, results, strict=True)
              if r['group'] == 'pending' or outcome(r, pred) in ('wrong', 'greeting', 'concrete')]
    totals = summary(rows, results)
    shared = [i for i, r in enumerate(rows) if r['source'] == '404']
    assert len(shared) == 8 and all(rows[i]['group'] == 'outside' for i in shared)
    remaining = [i for i in range(len(rows)) if i not in shared]
    other = summary([rows[i] for i in remaining], [results[i] for i in remaining])['outside']
    print(version, totals, flush=True)
    return dict(classifier=hashes['SignRecognizer.cs'], trainer=hashes['train_recognizer.py'],
                folds=camera['folds'], totals=totals, review=checks,
                outside_without_404=other, source_404=[results[i] for i in shared],
                by_person={f'{p:02d}': summary(rows[(p-1)*176:p*176], batch)
                           for p, batch in zip(PEOPLE, batches, strict=True)},
                predictions_sha256=sha256(json.dumps(results, separators=(',', ':')).encode()).hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', type=Path, default=ROOT/'.work/before_040')
    parser.add_argument('--source', type=Path, default=ROOT)
    args = parser.parse_args()
    rows, videos, fingerprint = inputs()
    manifest = score.digest(HERE/'training.csv')
    assert manifest == score.digest(args.source/'tools/research/experiments/robust/training.csv')
    report = dict(training_sha256=manifest, frames_sha256=fingerprint,
                  frames=sum(map(len, videos)), versions={})
    for v, src in [('039', args.baseline), ('040', args.source)]:
        report['versions'][v] = evaluate(src.resolve(), v, rows, videos)
    path = HERE/'develop040.json'
    if path.exists():
        assert json.loads(path.read_bytes()) == report, 'Results differ from archived development replay'
        print('Matched both archived versions and all 16 folds')
    else:
        path.write_text(json.dumps(report, indent=2)+'\n', encoding='utf8', newline='\n')
