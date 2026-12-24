"""Compare 0.4.0 and 0.4.1 on the same 1,680 training-group performances."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from develop import HERE, PEOPLE, ROOT, build, np, outcome, score, summary

WIDTH = 210
OLD = 176
MANIFEST = HERE/'training041.csv'


def read(name):
    with (HERE/name).open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))


def inputs(previous):
    rows = read(MANIFEST.name)
    old = read('training.csv')
    digits = {r['id']: r['recognition_id'] for r in read('numeric.csv')}
    aliases = {r['id']: r['recognition_id'] for r in read('aliases.csv') if r['consider']}
    assert len(digits) == 12 and len(aliases) == 22 and digits.keys().isdisjoint(aliases)
    assert len(rows) == WIDTH*8 and len(old) == OLD*8 and list(PEOPLE) == list(range(1, 9))
    assert score.digest(HERE/'training.csv') == previous['training_sha256']
    assert len({(r['person'], r['source']) for r in rows}) == len(rows)
    hashes = [sha256(), sha256()]
    videos = []
    for i, r in enumerate(rows):
        p, j = divmod(i, WIDTH)
        assert r['person'] == f'{p+1:02}'
        k = r['source']
        if j < OLD:
            ref = old[p*OLD+j]
            if k in ('404', '060'):
                assert ref['target'] == 'outside' and ref['use'] == 'train'
                ref = dict(ref, use='homonym')
            assert r == ref
            r['set'] = 'old'
        else:
            assert k == rows[j]['source'] and r['target'] == (digits | aliases)[k]
            use = 'pending' if p == 7 and k in ('795', '325') else 'insufficient' if p == 5 and k == '475' else 'train'
            assert r['use'] == use
            r['set'] = 'digits' if k in digits else 'aliases'
        r['group'] = 'pending' if r['use'] == 'pending' else 'outside' if r['target'] == 'outside' else 'word'
        key = f"{r['person']}-{k}"
        v = np.load(ROOT/'.work/score040/points'/f'{key}.npy')
        assert v.ndim == 2 and v.shape[1] == 262 and 3 <= len(v) <= 44 and np.isfinite(v).all()
        for digest in hashes[:2 if j < OLD else 1]:
            digest.update(key.encode())
            digest.update(v.astype('<f4').tobytes())
        videos.append(v)
    assert hashes[1].hexdigest() == previous['frames_sha256']
    assert sum(r['use'] == 'train' for r in rows) == 1644
    return rows, videos, hashes[0].hexdigest()


def counts(rows, preds):
    def part(key, test):
        pairs = [(r, y) for r, y in zip(rows, preds, strict=True) if test(r)]
        return summary([r for r, _ in pairs], [y for _, y in pairs])[key]

    return dict(old=part('word', lambda r: r['set'] == 'old'),
                pending_old=part('pending', lambda r: r['set'] == 'old'),
                outside_88=part('outside', lambda r: True),
                outside_86=part('outside', lambda r: r['use'] != 'homonym'),
                source_060=part('outside', lambda r: r['source'] == '060'),
                source_404=part('outside', lambda r: r['source'] == '404'),
                new=part('word', lambda r: r['set'] != 'old'),
                digits=part('word', lambda r: r['set'] == 'digits'),
                aliases=part('word', lambda r: r['set'] == 'aliases'),
                pending_new=part('pending', lambda r: r['set'] != 'old'))


def fingerprint(outputs):
    return sha256(json.dumps(outputs, separators=(',', ':')).encode()).hexdigest()


def evaluate(source, version, rows, videos, previous):
    camera = json.loads((HERE.parent/f'capture/camera{version}.json').read_bytes())
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)/'folds'
        folder.mkdir()
        tr, hashes = build(source, folder)
        assert hashes == camera['hashes']
        assert [score.digest(folder/f'fold{p}.bytes') for p in PEOPLE] == camera['folds']
        assert all(r['target'] in tr.IDS[:-1] or r['target'] == 'outside' for r in rows)

        def fold(p):
            outputs = tr.replay(videos[(p-1)*WIDTH:p*WIDTH], folder/f'fold{p}.bytes', aspect=.75)
            assert len(outputs) == WIDTH
            return [r['top'][0].decode() if r['accepted'] else
                    r['top'][:2].astype('U4').tolist() if r['compare'] else None for r in outputs]

        with ThreadPoolExecutor(4) as pool:
            batches = list(pool.map(fold, PEOPLE))
    results = [pred for batch in batches for pred in batch]
    assert all(y is None for r, y in zip(rows, results, strict=True) if r['use'] == 'insufficient')
    old = fingerprint([y for batch in batches for y in batch[:OLD]])
    if version == '040':
        assert old == previous['versions']['040']['predictions_sha256']
    totals = counts(rows, results)
    assert [v['n'] for v in totals.values()] == [697, 7, 704, 688, 8, 8, 270, 96, 174, 2]
    checks = [[r['person'], r['source'], y] for r, y in zip(rows, results, strict=True)
              if r['use'] in ('pending', 'homonym') or outcome(r, y) in ('wrong', 'greeting', 'concrete')]
    print(version, totals, flush=True)
    return dict(classifier=hashes['SignRecognizer.cs'], trainer=hashes['train_recognizer.py'],
                folds=camera['folds'], totals=totals, review=checks,
                by_person={f'{p:02d}': counts(rows[(p-1)*WIDTH:p*WIDTH], batch)
                           for p, batch in zip(PEOPLE, batches, strict=True)},
                old_predictions_sha256=old, predictions_sha256=fingerprint(results))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', type=Path, default=ROOT/'.work/before_041')
    parser.add_argument('--source', type=Path, default=ROOT)
    args = parser.parse_args()
    previous = json.loads((HERE/'develop040.json').read_bytes())
    rows, videos, fingerprint_all = inputs(previous)
    manifest = score.digest(MANIFEST)
    assert manifest == score.digest(args.source/'tools/research/experiments/robust'/MANIFEST.name)
    report = dict(training_sha256=manifest, frames_sha256=fingerprint_all,
                  frames=sum(map(len, videos)), versions={})
    for v, src in [('040', args.baseline), ('041', args.source)]:
        report['versions'][v] = evaluate(src.resolve(), v, rows, videos, previous)
    path = HERE/'develop041.json'
    if path.exists():
        assert json.loads(path.read_bytes()) == report, 'Results differ from archived development replay'
        print('Matched both archived versions and all 16 folds')
    else:
        path.write_text(json.dumps(report, indent=2)+'\n', encoding='utf8', newline='\n')
