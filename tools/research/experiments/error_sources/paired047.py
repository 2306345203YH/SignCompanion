"""Compare the 046 and 047 production classifiers on identical archived inputs."""
import argparse
from collections import Counter
from contextlib import ExitStack
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import struct
from tempfile import TemporaryDirectory

import paired046 as base
from paired046 import HERE, ROOT, cv, replay

SNAPSHOT = ROOT/'.work/before_047'
FROZEN = {'SignRecognizer.cs': '65ae533a27eb6b65307e0ca59787b577da247b6c5cc3d5755653b963bca60341',
          'SignModel.bytes': '8dd4d7b1aef749e0fd7720fe07882aa4bf09c2d0ef52bd1877c9f78d2f68c07f',
          'sign_catalog_300.json': '76bf66bb5dd6376e113cd1144fb0bbb5cd8f9041b2ff643885d7f6410abeb8db'}
NET = '3dd3dd5bf1b9dffca551c3bafa36f69f0d094beed78a14df81b7b64c0507c795'
REPORT = '4919d4239767a097384add9e14a056a28f4fcf5e2ef314de81c81ca4ef3fb10d'


def records():
    archive = HERE/'paired046.jsonl'
    assert cv.digest(archive) == base.REPORT
    _, refs, clinic = base.records()
    header, *rows = map(json.loads, archive.read_bytes().splitlines())
    assert header['after'] == base.FROZEN and len(rows) == 270
    for row, ref in zip(rows, refs, strict=True):
        assert dict(ref, after=row['after']) == row
        row['before'] = row.pop('after')
    return dict(before=base.FROZEN, after=FROZEN, archive=base.REPORT, network=NET), rows, clinic


def assets():
    for name in ('Scripts/SignRecognizer.cs','Resources/SignModel.bytes','StreamingAssets/catalog/sign_catalog_300.json'):
        path = ROOT/'unity/Assets'/name
        assert cv.digest(path) == FROZEN[path.name], path
    model = (ROOT/'unity/Assets/Resources/SignModel.bytes').read_bytes()
    previous = len(model) - 16 - 1074448
    assert sha256(model[:previous]).hexdigest() == base.FROZEN['SignModel.bytes']
    assert struct.unpack_from('<4sIII', model, previous) == (b'TCN1', 8, 238, 268612)
    assert sha256(model[previous+16:]).hexdigest() == NET


def run(dest, header, rows, clinic):
    with TemporaryDirectory() as tmp, ExitStack() as stack:
        workers = [stack.enter_context(base.build(project, Path(tmp)/key, header[key], True))
                   for key, project in [('before', SNAPSHOT), ('after', ROOT)]]
        stream = base.inputs(list(replay.cases()), clinic)
        with dest.open('x', encoding='utf8', newline='\n') as output:
            print(json.dumps(header), file=output, flush=True)
            for i, (row, data) in enumerate(zip(rows, stream, strict=True), 1):
                old, new = replay.classify(workers, data)
                assert dict(**old['decision'], top=old['top']) == row['before'], row['key']
                after = dict(**new['decision'], top=new['top'])
                print(json.dumps(dict(row, after=after), ensure_ascii=False, allow_nan=False), file=output, flush=True)
                if i % 10 == 0:
                    print('Verified', i, flush=True)
        for worker in workers:
            worker.stdin.close()
            if worker.wait() != 0:
                raise subprocess.CalledProcessError(worker.returncode, worker.args)


def check(report, header, rows):
    meta, *results = map(json.loads, report.read_bytes().splitlines())
    assert meta == header
    counts = {}
    for row, result in zip(rows, results, strict=True):
        after = result.pop('after')
        assert result == row and after.keys() == row['before'].keys()
        before, target = row['before'], row['expected']
        assert all(after[k] == before[k] for k in ('n', 'good', 'detected', 'score', 'top')), row['key']
        assert type(after['PartialGreeting']) is bool
        assert after['GreetingTerm'] is None or after['predict'] == '9001'
        assert (after['predict'] is None) == bool(after['retry'])
        assert not after['Comparison'] or after['Comparison'] == after['top'][:2]
        for field in ('predict', 'Suggestion'):
            assert after[field] is None or [after[field]] == after['top'][:1]
        assert sum(bool(after[k]) for k in ('predict', 'Comparison', 'PartialGreeting', 'Suggestion')) <= 1
        if after['good'] < 8:
            assert after == before
        change = {k:(before[k], v) for k,v in after.items() if before[k] != v}
        if change:
            print(row['source'], row['key'], target, change)
        group = row['source'] if row['source'].startswith('clinic/') else 'known' if target else 'controls'
        for version, decision in [('046', before), ('047', after)]:
            c = counts.setdefault((group,version), Counter())
            answer, pair = decision['predict'], decision['Comparison']
            c.update(total=1, correct=int(target is not None and answer==target),
                     wrong=int(answer is not None and answer!=target), retry=int(answer is None),
                     top1=int(target in decision['top'][:1]), top3=int(target in decision['top']),
                     pair=int(bool(pair)), pair_hit=int(target in pair),
                     single=int(bool(decision['Suggestion'])),
                     single_hit=int(target is not None and target==decision['Suggestion']),
                     greeting=int(answer=='9001'), specific=int(bool(decision['GreetingTerm'])),
                     partial=int(decision['PartialGreeting']))
    for key,c in counts.items():
        print(*key, dict(c))
    print('SHA256', cv.digest(report))
    assert cv.digest(report) == REPORT, report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('report', type=Path)
    parser.add_argument('--run', action='store_true', help='Read recordings and create a new report')
    args = parser.parse_args()
    header, rows, clinic = records()
    assets()
    if args.run:
        run(args.report, header, rows, clinic)
    check(args.report, header, rows)

