"""Check 047 and 048 against identical in-memory external clips, retaining only decisions."""
import argparse
from collections import Counter
import json
from pathlib import Path

import paired047 as prior
from paired047 import HERE, ROOT, cv

SNAPSHOT = ROOT/'.work/before_048'
FROZEN = dict(prior.FROZEN)
FROZEN['SignRecognizer.cs'] = '4289b3449a63005f08a779f8b8f84ea1a6e772d4bcfee9d489a98513508688bd'
REPORT = 'ec1ff0580a31f82073f9707085575ae870b0bb8f78d7d04e5cc59bba8cd2f7a6'


def records():
    archive = HERE/'paired047.jsonl'
    assert cv.digest(archive) == prior.REPORT
    previous,refs,clinic = prior.records()
    header,*rows = map(json.loads,archive.read_bytes().splitlines())
    assert header == previous and len(rows) == 270
    for row,ref in zip(rows,refs,strict=True):
        assert dict(ref,after=row['after']) == row
        row['before'] = row.pop('after')
    return dict(before=prior.FROZEN,after=FROZEN,archive=prior.REPORT,network=prior.NET),rows,clinic


def assets():
    for name in ('Scripts/SignRecognizer.cs','Resources/SignModel.bytes','StreamingAssets/catalog/sign_catalog_300.json'):
        path = ROOT/'unity/Assets'/name
        assert cv.digest(path) == FROZEN[path.name],path


def run(dest,header,rows,clinic):
    # The previous runner already verifies every original SHA and uses the same
    # in-memory frame sequence for both classifiers. Only the old snapshot changes.
    previous = prior.SNAPSHOT
    prior.SNAPSHOT = SNAPSHOT
    try:
        prior.run(dest,header,rows,clinic)
    finally:
        prior.SNAPSHOT = previous


def check(report,header,rows):
    meta,*results = map(json.loads,report.read_bytes().splitlines())
    assert meta == header
    counts = {}
    changed = []
    for row,result in zip(rows,results,strict=True):
        after = result.pop('after')
        before,target = row['before'],row['expected']
        assert result==row and after.keys()==before.keys()
        assert all(after[k]==before[k] for k in ('n','good','detected','score','top','predict')),row['key']
        assert type(after['PartialGreeting']) is bool
        assert after['GreetingTerm'] is None or after['predict']=='9001'
        assert (after['predict'] is None)==bool(after['retry'])
        assert not after['Comparison'] or after['Comparison']==after['top'][:2]
        for field in ('predict','Suggestion'):
            assert after[field] is None or [after[field]]==after['top'][:1]
        assert sum(bool(after[k]) for k in ('predict','Comparison','PartialGreeting','Suggestion'))<=1
        if after['good']<8:
            assert before==after
        delta = {k:(before[k],v) for k,v in after.items() if before[k]!=v}
        if delta:
            print(row['source'],row['key'],target,delta)
            changed.append((row['key'],delta))
        group = row['source'] if row['source'].startswith('clinic/') else 'known' if target else 'controls'
        for version,decision in [('047',before),('048',after)]:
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
    assert changed == [(357725,{'PartialGreeting':(False,True)})]
    for key,c in counts.items():
        print(*key,dict(c))
    print('SHA256',cv.digest(report))
    assert cv.digest(report)==REPORT,report


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('report',type=Path)
    parser.add_argument('--run',action='store_true',help='Read recordings and create a new report')
    args = parser.parse_args()
    header,rows,clinic = records()
    assets()
    if args.run:
        run(args.report,header,rows,clinic)
    check(args.report,header,rows)
