"""Check the archived reports against the app and print comparable action counts offline."""
from collections import Counter
from pathlib import Path
import csv
import hashlib
import json
import sys


HERE = Path(__file__).resolve().parent
RELEASES = ('0.3.7','0.3.8','0.3.9','0.4.0','0.4.1','0.4.2','0.4.3','0.4.4','0.4.5')
ASSET_ROOTS = [HERE.parents[3]/'.work'/f'before_{v}'/'unity/Assets' for v in ('038','039','040','041','042','043','044','045','046')]
sys.path.insert(0, str(HERE.parent/'error_sources'))
import check as diagnostics
labels = {r['动作编号']: r['中文词条'] for r in csv.DictReader(
    (HERE.parents[1]/'逐词复测.csv').read_text('utf-8-sig').splitlines())}


def check(path, seen, index, paired, release):
    report = json.loads(path.read_text('utf8'))
    assert (report['fps'], report['seconds'], report['size']) == (12, 3.6, [480, 640])
    assets = ASSET_ROOTS[index]
    files = [HERE.parent/'external/Replay.cs', HERE.parent/'external/evaluate.py']
    for name in ['Scripts/SignRecognizer.cs','Resources/SignModel.bytes','StreamingAssets/catalog/sign_catalog_300.json']:
        file = assets/name
        if index == 0: assert report['sha256'][file.name] == release[file.name]
        if assets.exists():
            assert hashlib.sha256(file.read_bytes()).hexdigest() == release[file.name],file
    if 'version' in report:
        files.append(HERE/'probe.py')
    if 'summary' in report:
        files.append(HERE/'extended.py')
    for file in files:
        assert hashlib.sha256(file.read_bytes()).hexdigest() == report['sha256'][file.name], file
    counts = Counter()
    controls = false_accepts = 0
    for row in report['items']:
        key = row['expected']
        answer = paired[row['sha256']]['outputs'][index]['predict']
        assert row['sha256'] not in seen, row['key']
        seen.add(row['sha256'])
        assert answer is None or answer in labels
        if key is None:
            controls += 1
            false_accepts += int(answer is not None)
        else:
            assert key in labels
            counts[key, 'retry' if not answer else 'correct' if answer == key else 'wrong'] += 1
    totals = {kind: sum(n for (_, k), n in counts.items() if k == kind)
              for kind in ('correct', 'wrong', 'retry')}
    if index == 0 and 'summary' in report:
        assert report['summary'] == dict(known=sum(totals.values()), **totals,
                                         controls=controls, false_accept=false_accepts)
    print(RELEASES[index], path.name, totals, 'controls', controls, 'false accepts', false_accepts)
    return counts


def cell(counts, key):
    values = [counts[key, k] for k in ('correct', 'wrong', 'retry')]
    return ' / '.join(map(str, values)) if any(values) else '—'


def table(index, paired, release):
    seen = set()
    reports = [check(HERE.parent/group, seen, index, paired, release) for group in diagnostics.GROUPS]
    assert len(seen) == len(paired) == 255
    expected = []
    for key, term in labels.items():
        cells = [cell(group, key) for group in reports]
        if cells != ['—'] * 3:
            expected.append('| ' + ' | '.join([key, term, *cells]) + ' |')
    assert len(expected) == 150
    return expected


if __name__ == '__main__':
    archive = diagnostics.HERE/'results045.jsonl'
    assert hashlib.sha256(archive.read_bytes()).hexdigest() == 'c198d69bb0da4a24df11d2c28058426c9997668d427ebb56881a1a2b4931095e'
    header,rows = diagnostics.check(archive)
    paired = {r['sha256']:r for r in rows}
    for index,name in enumerate(['外部逐动作核对_037.md','外部逐动作核对_038.md','外部逐动作核对_039.md','外部逐动作核对_040.md','外部逐动作核对_041.md','外部逐动作核对_042.md','外部逐动作核对_043.md','外部逐动作核对_044.md','外部逐动作核对.md']):
        expected = table(index,paired,header['projects'][index])
        lines = (HERE/name).read_text('utf8').splitlines()
        assert expected == [row for row in lines if row.startswith('| ') and row[2].isdigit()]
        print(name,len(expected),'actions verified')
