"""Offline integrity and outcome comparison for the two fixed runs."""
from hashlib import sha256
from pathlib import Path
import argparse
import csv
import json

from sample049 import HERE, INPUTS, LOCK, ROOT


REPORTS = {
    '45a48fd07eff210860f9983be702d232a360b548f7da57037075a2218c397fc6':
    '9e03152df96fcaaa3bfcc7dd1d43d15af40f313c8f688b3ca5729be7bf7c6ab6',
    'c6b9d8aa7e6afeeea9b31fe83c52fd50018c1e014dc2d631402ae7370ae83ae0':
    '5ba6434ffe7efa9678a2925493d2ee64689a64a3b77bf38f51b8542ee8ed2704',
}


def report(path, expected):
    meta, *rows = map(json.loads, path.read_bytes().splitlines())
    assert meta['inputs'] == LOCK and meta['rates'] == [12, 24]
    assert len(rows) == len(expected) == 240
    assert len({r['input_sha256'] for r in rows}) == 240
    assert all(a['source'] == b['source'] for a,b in zip(rows[::2], rows[1::2], strict=True))
    for (sample, fps), row in zip(expected, rows, strict=True):
        assert (sample['number'], sample['kind'], fps) == (row['number'], row['kind'], row['fps'])
        assert 0 <= row['good'] <= row['n'] <= {12:44, 24:87}[fps]
        assert 0 <= row['detected'] <= row['n'] and 0 <= row['score'] <= 1
        assert type(row['PartialGreeting']) is bool
        assert row['GreetingTerm'] is None or row['predict'] == '9001'
        assert (row['predict'] is None) == bool(row['retry'])
        assert sum(bool(row[k]) for k in ('predict','PartialGreeting','Comparison','Suggestion')) <= 1
        if row['predict']:
            assert row['predict'] == row['top'][0]
        if row['Comparison']:
            assert row['Comparison'] == row['top'][:2]
        if row['Suggestion']:
            assert row['Suggestion'] == row['top'][0]
        if row['good'] < 8:
            assert row['predict'] is None and not row['top'] and not row['PartialGreeting']
    print(path.name,sha256(path.read_bytes()).hexdigest())
    return meta, rows


def count(rows):
    return dict(total=len(rows), short=sum(d['source']['seconds'] < 3.6 for d in rows),
                frames=sum(d['n'] for d in rows), detected=sum(d['detected'] for d in rows),
                hands_under_8=sum(d['detected']<8 for d in rows), top1=sum(d['top'][:1]==['9001'] for d in rows),
                insufficient=sum(d['good'] < 8 for d in rows), top3=sum('9001' in d['top'] for d in rows),
                specific=sum(bool(d['GreetingTerm']) for d in rows),
                generic=sum(d['predict']=='9001' and not d['GreetingTerm'] for d in rows),
                partial=sum(d['PartialGreeting'] for d in rows),
                candidate=sum('9001' in d['Comparison'] or d['Suggestion']=='9001' for d in rows),
                other_word=sum(d['predict'] not in (None, '9001') for d in rows),
                other_hint=sum(bool(d['Comparison'] or d['Suggestion']) and
                               '9001' not in d['Comparison'] and d['Suggestion']!='9001' for d in rows))


def compare(before, after):
    assert sha256(INPUTS.read_bytes()).hexdigest() == LOCK
    samples = list(csv.DictReader(INPUTS.read_text('utf8').splitlines()))
    expected = [(sample,fps) for sample in samples for fps in (12,24)]
    first, old = report(before,expected)
    last, new = report(after,expected)
    print('Candidate source',last['model']['SignRecognizer.cs'])
    assert first['model'] == json.loads((HERE.parent/'fresh048/paired048.jsonl').read_bytes().splitlines()[0])['after']
    assert first == dict(last, model=first['model'])
    assert last['model']['SignRecognizer.cs'] in REPORTS
    for k in ('SignModel.bytes', 'sign_catalog_300.json'):
        assert first['model'][k] == last['model'][k]
    models = ROOT/'unity/Assets/StreamingAssets'
    for path in (HERE/'sample049.py', HERE.parent/'error_sources/paired046.py',
                 HERE.parent/'error_sources/replay.py', HERE.parent/'external/Replay.cs',
                 HERE.parent/'external/evaluate.py', HERE.parents[1]/'extract_hands.py',
                 models/'hand_landmarker.task', models/'pose_landmarker_lite.task'):
        assert sha256(path.read_bytes()).hexdigest() == first['sources'][path.name]
    pairs = list(zip(old,new,strict=True))
    for a,b in pairs:
        for k in ('source','input_sha256','n','good','detected'):
            assert a[k] == b[k]
    for fps in (12,24):
        for kind in ('both','you','good','all'):
            sample = [(a,b) for a,b in pairs if a['fps']==fps and kind in (a['kind'],'all')]
            print(fps,kind,'before',count([a for a,b in sample]))
            changes = sum(a!=b for a,b in sample)
            if changes:
                print(fps,kind,'after',count([b for a,b in sample]),'changed',changes)
    print('Changes across both rates',sum(a!=b for a,b in pairs))
    assert old == new
    assert all(r['retry'] and r['good'] == r['n'] and not any(
        r[k] for k in ('predict', 'GreetingTerm', 'PartialGreeting', 'Suggestion', 'Comparison')
    ) for r in new)
    assert sha256(before.read_bytes()).hexdigest()=='8f65c83e41b037b1d1cbf82fc0a55335e8dead0addbdd6fa5500bf522b34a9a6'
    assert sha256(after.read_bytes()).hexdigest() == REPORTS[last['model']['SignRecognizer.cs']]


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('before',type=Path)
    parser.add_argument('after',type=Path)
    args = parser.parse_args()
    compare(args.before,args.after)
