"""Re-score six cached preview histories with 0.3.7 through 0.4.3 development folds."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from tempfile import TemporaryDirectory
from pathlib import Path

from preview import CACHE, HERE, PEOPLE, ROOT, build, evaluate, score, summarize


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--version', choices=['037', '038', '039', '040', '041', '043'], default='043')
    parser.add_argument('--source', type=Path, default=ROOT)
    args = parser.parse_args()
    archive = HERE.parent/f'capture/camera{args.version}.json'
    baseline = json.loads(archive.read_text())
    previous = json.loads((HERE/'results036.json').read_text())
    assert score.digest(HERE/'preview.py') == previous['hashes']['preview.py']
    with TemporaryDirectory(dir=CACHE) as tmp:
        folder = Path(tmp)/'folds'
        folder.mkdir()
        trainer, hashes = build(args.source.resolve(), folder)
        assert hashes == baseline['hashes']
        assert [score.digest(folder/f'fold{p}.bytes') for p in PEOPLE] == baseline['folds']
        with ThreadPoolExecutor(4) as pool:
            batches = pool.map(lambda p: evaluate(p, trainer, folder), PEOPLE)
            conditions, records = summarize([r for batch in batches for r in batch])
    for key, result in conditions.items():
        assert result['digest'] == previous['conditions'][key]['digest'], key
    for key in ['correct','wrong','retry','false_accepts','words_with_error']:
        assert conditions['clock0'][key] == baseline['conditions']['24_50'][key]
    changes = []
    for old, new in zip(previous['records'], records, strict=True):
        assert old[:3] == new[:3]
        if old != new:
            changes.append(new)
    report = dict(camera_sha256=score.digest(archive), conditions=conditions,
                  columns=previous['columns'], changed_records=changes)
    path = HERE/f'results{args.version}.json'
    if path.exists():
        assert json.loads(path.read_text()) == report
        print('Matched archived preview report')
    else:
        path.write_text(json.dumps(report, indent=2)+'\n')


if __name__ == '__main__':
    main()
