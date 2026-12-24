"""Paired 0.4.2/0.4.3 leave-one-signer-out replay with the original 3.6 s test windows."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from develop import HERE, PEOPLE, ROOT, build, np, outcome, score, summary
from develop041 import WIDTH as OLD_WIDTH, fingerprint, read

WIDTH = 212
ADDED = {'404': '5648', '017': '0109', '141': '0477'}
FULL = {'186', '204', '347', '380', '688'}


def inputs(previous):
    old = read('training041.csv')
    rows = read('training043.csv')
    assert list(PEOPLE) == list(range(1, 9)) and len(rows) == WIDTH*8 and len(old) == OLD_WIDTH*8
    assert len({(r['person'], r['source']) for r in rows}) == len(rows)
    assert score.digest(HERE/'training041.csv') == previous['training_sha256']
    hashes = [sha256(), sha256()]
    videos = []
    for i, r in enumerate(rows):
        p, j = divmod(i, WIDTH)
        person, k = r['person'], r['source']
        assert person == f'{p+1:02}' and k == rows[j]['source']
        if j < OLD_WIDTH:
            ref = old[p*OLD_WIDTH+j]
            if k == '404':
                assert ref['target'] == 'outside' and ref['use'] == 'homonym'
                ref = dict(ref, use='train', target=ADDED[k])
            if person == '01' and k in FULL:
                assert ref['use'] == 'insufficient'
                ref = dict(ref, use='whole')
            assert r == ref
        else:
            assert k == ('017', '141')[j-OLD_WIDTH] and r['target'] == ADDED[k]
            assert r['use'] == ('pending' if person == '02' and k == '141' else 'train')
        r['group'] = 'pending' if r['use'] == 'pending' else 'outside' if r['target'] == 'outside' else 'word'
        key = f'{person}-{k}'
        # Full-length detections are training-only. Both tests see the same central crop.
        v = np.load(ROOT/'.work/score040/points'/f'{key}.npy')
        assert v.ndim == 2 and v.shape[1] == 262 and 3 <= len(v) <= 44 and np.isfinite(v).all()
        for digest in hashes[:2 if j < OLD_WIDTH else 1]:
            digest.update(key.encode())
            digest.update(v.astype('<f4').tobytes())
        videos.append(v)
    assert hashes[1].hexdigest() == previous['frames_sha256']
    assert sum(r['use'] in ('train', 'whole') for r in rows) == 1672
    return rows, videos, hashes[0].hexdigest()


def counts(rows, preds):
    def part(group, test):
        pairs = [(r, y) for r, y in zip(rows, preds, strict=True) if test(r)]
        return summary([r for r, _ in pairs], [y for _, y in pairs])[group]

    return dict(old=part('word', lambda r: r['source'] not in ADDED),
                outside_86=part('outside', lambda r: r['source'] != '060'),
                pending_old=part('pending', lambda r: r['source'] not in ADDED),
                source_060=part('outside', lambda r: r['source'] == '060'),
                new=part('word', lambda r: r['source'] in ADDED),
                source_404=part('word', lambda r: r['source'] == '404'),
                source_017=part('word', lambda r: r['source'] == '017'),
                source_141=part('word', lambda r: r['source'] == '141'),
                pending_141=part('pending', lambda r: r['source'] == '141'))


def evaluate(source, version, rows, videos, previous):
    current = json.loads((HERE.parent/'capture/camera043.json').read_bytes())
    if version == '042':
        # The 0.4.2 classifier and camera are shared with 0.4.3; the trainer and folds are from 0.4.1.
        camera = json.loads((HERE.parent/'capture/camera041.json').read_bytes())
        for key in ('SignRecognizer.cs', 'SignCamera.cs'):
            camera['hashes'][key] = current['hashes'][key]
    else:
        camera = current
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)/'folds'
        folder.mkdir()
        tr, hashes = build(source, folder)
        assert hashes == camera['hashes'], {k for k, v in hashes.items() if camera['hashes'].get(k) != v}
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
    pairs = list(zip(rows, results, strict=True))
    assert all(y is None for r, y in pairs if r['use'] in ('insufficient', 'whole'))
    old = fingerprint([y for batch in batches for y in batch[:OLD_WIDTH]])
    if version == '042':
        assert old == previous['versions']['041']['predictions_sha256'], old
    totals = counts(rows, results)
    assert [v['n'] for v in totals.values()] == [967, 688, 9, 8, 23, 8, 8, 7, 1]
    checks = [[r['person'], r['source'], y] for r, y in pairs
              if r['source'] in ADDED or r['use'] in ('pending', 'homonym', 'whole')
              or outcome(r, y) in ('wrong', 'greeting', 'concrete')]
    print(version, totals, flush=True)
    return dict(classifier=hashes['SignRecognizer.cs'], trainer=hashes['train_recognizer.py'],
                folds=camera['folds'], totals=totals, review=checks,
                by_person={f'{p:02d}': counts(rows[(p-1)*WIDTH:p*WIDTH], batch)
                           for p, batch in zip(PEOPLE, batches, strict=True)},
                old_predictions_sha256=old, predictions_sha256=fingerprint(results)), results


if __name__ == '__main__':
    previous = json.loads((HERE/'develop041.json').read_bytes())
    rows, videos, frame_hash = inputs(previous)
    report = dict(training_sha256=score.digest(HERE/'training043.csv'), frames_sha256=frame_hash,
                  frames=sum(map(len, videos)), versions={})
    report['versions']['042'], old = evaluate(ROOT/'.work/before_043', '042', rows, videos, previous)
    report['versions']['043'], new = evaluate(ROOT, '043', rows, videos, previous)
    report['changes'] = [[r['person'], r['source'], r['target'], a, b]
                         for r, a, b in zip(rows, old, new, strict=True) if a != b]
    path = HERE/'develop043.json'
    if path.exists():
        assert json.loads(path.read_bytes()) == report, 'Results differ from archived development replay'
        print('Matched both archived versions and all 16 folds')
    else:
        path.write_text(json.dumps(report, indent=2)+'\n', encoding='utf8', newline='\n')
