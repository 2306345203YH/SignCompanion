"""Check paired C# output against the 0.4.9 archives without fetching any clips."""
import argparse
from collections import Counter,defaultdict
from hashlib import sha256
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORK = HERE.parents[3]/'.work/greetings050'


def key(row):
    if 'key' in row:
        return row['key'],row['window'],row['side']
    return row['number'],row['fps']


def records(path):
    return [json.loads(line) for line in path.read_bytes().splitlines()]


def check(group,archive):
    natural = group=='natural'
    path = HERE.parent/('fast049/paired049.jsonl' if natural else 'control049/test049.jsonl')
    digest = ('019abc661ae83db17e607a9fdcce2e2a888dcb79e08d9fed67d18fb27893ecbf' if natural else
              '5ba6434ffe7efa9678a2925493d2ee64689a64a3b77bf38f51b8542ee8ed2704')
    assert sha256(path.read_bytes()).hexdigest()==digest
    _,*original = records(path)
    if not natural:
        original = [r for r in original if r['fps']==int(group)]
    current = HERE/(group+'.jsonl')
    pairs = records((WORK if archive else HERE)/current.name)
    by_key = {key(r):r for r in pairs}
    assert len(pairs)==len(by_key)==len(original)==(164 if natural else 120)
    assert sum(r['before']['n'] for r in pairs)=={'natural':4612,'12':5039,'24':9971}[group]
    stats = defaultdict(Counter)
    for old in original:
        row = by_key[key(old)]
        before,after = row['before'],row['after']
        if natural:
            assert before==old['after']
            assert all(row[k]==old[k] for k in ('frames','label','key','window','side'))
            assert len(row['frames'])==before['n']
        else:
            assert {**{k:row[k] for k in ('number','kind','fps','source','input_sha256')},**before}==old
        assert len(bytes.fromhex(row['input_sha256']))==32
        assert before.keys()==after.keys()
        assert all(before[k]==after[k] for k in ('n','good','detected'))
        if before!=after:
            print('Changed',key(row),{k:(v,after[k])for k,v in before.items() if v!=after[k]})
        for tag,result in [('049',before),('050',after)]:
            mode = (row['window'],row['side']) if natural else (row['kind'],row['fps'])
            counts = stats[tag,*mode]
            active = [k for k in ('predict','Comparison','Suggestion','PartialGreeting') if result[k]]
            assert len(active)<=1 and bool(result['retry'])==(result['predict'] is None)
            assert not result['GreetingTerm'] or result['predict']=='9001'
            counts[active[0] if active else 'retry']+=1
            if result['predict']:
                counts[result['GreetingTerm'] or result['predict']]+=1
    for mode,count in stats.items():
        print(mode,dict(count))
    if archive:
        with current.open('w',encoding='utf8',newline='\n') as out:
            for row in original:
                print(json.dumps(by_key[key(row)],ensure_ascii=False,allow_nan=False),file=out)
    print(current.name,len(pairs),'changed',sum(r['before']!=r['after']for r in pairs),sha256(current.read_bytes()).hexdigest())


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('group',nargs='+',choices=['natural','12','24'])
    parser.add_argument('--archive',action='store_true')
    args = parser.parse_args()
    for group in args.group:
        check(group,args.archive)
