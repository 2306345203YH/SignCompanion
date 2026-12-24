"""Replay identical external videos in memory or verify the two frozen decisions."""
import argparse
from collections import Counter
import json
from pathlib import Path

import paired048 as previous
from paired048 import HERE, ROOT, cv

SNAPSHOT = ROOT/'.work/before_049'
FROZEN = dict(previous.FROZEN)
FROZEN['SignRecognizer.cs'] = 'c6b9d8aa7e6afeeea9b31fe83c52fd50018c1e014dc2d631402ae7370ae83ae0'
REPORT = 'd7a193d500a7bb0c00d6245a0afd0878e64956670251b8a759ad52d093985fb1'
CHANGES = [('clinic/core',91)]


def records():
    archive = HERE/'paired048.jsonl'
    assert cv.digest(archive) == previous.REPORT
    expected,refs,clinic = previous.records()
    header,*rows = map(json.loads,archive.read_bytes().splitlines())
    assert header == expected and len(rows) == 270
    for row,ref in zip(rows,refs,strict=True):
        assert dict(ref,after=row['after']) == row
        row['before'] = row.pop('after')
    return dict(before=previous.FROZEN,after=FROZEN,archive=previous.REPORT,network=header['network']),rows,clinic


def run(dest,header,rows,clinic):
    # Reuse the frozen media checks and independent builds with the 0.4.8 snapshot.
    original = previous.SNAPSHOT
    previous.SNAPSHOT = SNAPSHOT
    try:
        previous.run(dest,header,rows,clinic)
    finally:
        previous.SNAPSHOT = original


def check(report,header,rows):
    meta,*results = map(json.loads,report.read_bytes().splitlines())
    assert meta == header and sum(r['before']['n'] for r in rows)==9405
    counts = {}
    changed = []
    for row,result in zip(rows,results,strict=True):
        after = result.pop('after')
        before,target = row['before'],row['expected']
        assert result==row and type(after['PartialGreeting']) is bool
        if before!=after:
            assert not any(before[k] for k in ('predict','Comparison','PartialGreeting','Suggestion'))
            assert before['good']>=8 and after==dict(before,PartialGreeting=True)
            changed.append((row['source'],row['key']))
        group = row['source'] if row['source'].startswith('clinic/') else 'known' if target else 'controls'
        for version,decision in [('048',before),('049',after)]:
            c = counts.setdefault((group,version),Counter())
            answer,pair = decision['predict'],decision['Comparison']
            c.update(total=1,correct=int(target is not None and answer==target),
                     wrong=int(answer is not None and answer!=target),unconfirmed=int(answer is None),
                     top1=int(target in decision['top'][:1]),top3=int(target in decision['top']),
                     pair=int(bool(pair)),pair_hit=int(target in pair),
                     single=int(bool(decision['Suggestion'])),
                     single_hit=int(target is not None and target==decision['Suggestion']),
                     greeting=int(answer=='9001'),specific=int(bool(decision['GreetingTerm'])),
                     partial=int(decision['PartialGreeting']))
    assert changed==CHANGES,changed
    assert cv.digest(report)==REPORT,report
    for key,c in counts.items():
        print(*key,dict(c))
    print('Changes',changed,'SHA256',REPORT)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('report',type=Path)
    parser.add_argument('--run',action='store_true',help='Read the pinned recordings and write a new report')
    args = parser.parse_args()
    header,rows,clinic = records()
    for name in ('Scripts/SignRecognizer.cs','Resources/SignModel.bytes','StreamingAssets/catalog/sign_catalog_300.json'):
        path = ROOT/'unity/Assets'/name
        assert cv.digest(path)==FROZEN[path.name],path
    if args.run:
        run(args.report,header,rows,clinic)
    check(args.report,header,rows)
