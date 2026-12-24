"""Verify 052 blind replay reports without any local video or landmark data."""
from collections import Counter
from hashlib import sha256
import argparse
import csv
import json
from pathlib import Path


HERE=Path(__file__).resolve().parent
BASE=HERE/'base051.jsonl'
FINAL=HERE/'candidate052.jsonl'
FILES={'protocol.md':'649bd2c817d4857330b78928b0c77a05ae14aaed8e8d86d39986a9710fabbf28',
       'cases.csv':'8d038a6bd97c0f0c054388505529bbbe676752700695885f6677be136517ff9c',
       'candidate052.jsonl':'4ee4386302431a25ac7d82e18c1c419bd866cfc347192a08b6d076c270f00fee',
       'base051.jsonl':'74576dfa0e005a37a84fc4d942055a1a5b0002f394e989a7a6406de6780978a4'}


def read(path):
    head,*rows=map(json.loads,path.read_bytes().splitlines())
    assert head['cases']==FILES['cases.csv'] and head['protocol']==FILES['protocol.md']
    cases=list(csv.DictReader((HERE/'cases.csv').read_text('utf8').splitlines()))
    assert len(rows)==68 and len(cases)==34
    windows=[]
    for j,r in enumerate(rows):
        c=cases[j//2]
        assert r['row']==int(c['row']) and r['window']==('word','sentence')[j%2]
        assert (r['group'],r['action'])==(c['group'],c['action'])
        ids=r['frames']
        if r['window']=='word':
            assert ids[0]==int(c['first']) and ids[-1]<=int(c['last'])
        assert ids==sorted(set(ids)) and 1<=ids[0]<=ids[-1]<=int(c['n'])
        windows.append([f"{r['row']}-{r['window']}",r['input_sha256'],ids])
        d=r['decision']
        assert d['n']==len(ids) and d['good']<=d['n'] and d['detected']<=d['n']
        assert (d['predict'] is None)==bool(d['retry'])
        assert not d['predict'] or d['predict']==r['top'][0]
        assert sum(map(bool,[d['predict'],d['Comparison'],d['Suggestion'],d['PartialGreeting']]))<=1
    assert sha256((json.dumps(windows)+'\r\n').encode()).hexdigest()==head['windows']
    return head,rows


def outcome(r):
    d=r['decision']
    if d['predict']:
        if r['window']=='sentence' or r['group']!='match':
            return 'unscored_id'
        return 'correct' if d['predict']==r['action'] else 'wrong'
    if d['Comparison']:
        return 'pair'
    if d['Suggestion']:
        return 'single'
    if d['PartialGreeting']:
        return 'greeting'
    return 'retry'


def summarize(rows):
    for group in ['match','variant','context','unclear','sentence']:
        chosen=[r for r in rows if (r['group'] if r['window']=='word' else 'sentence')==group]
        print(group,len(chosen),dict(Counter(map(outcome,chosen))),
              'frames',sum(r['decision']['n'] for r in chosen),
              'hand_frames',sum(r['decision']['detected'] for r in chosen))
        if group=='match':
            for k in sorted({r['action'] for r in chosen}):
                subset=[r for r in chosen if r['action']==k]
                print(' ',k,len(subset),dict(Counter(map(outcome,subset))),
                      'top1',sum(k in r['top'][:1] for r in subset),
                      'top3',sum(k in r['top'] for r in subset))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('candidate',type=Path,nargs='?')
    args=parser.parse_args()
    for fn,h in FILES.items():
        assert sha256((HERE/fn).read_bytes()).hexdigest()==h
    old,a=read(BASE)
    print(old['build'])
    summarize(a)
    frozen,paired=read(FINAL)
    assert paired==a and frozen==dict(old,build=frozen['build'])
    assert frozen['build']=={**old['build'],
                             'SignRecognizer.cs':'603a56bcd7ac0c645e76d3b2416c3b86d83bd7dc3cad3d504e66bae7fcd0ac3d',
                             'sign_catalog_300.json':'4a98f767ce7e1c6fe5e2e1ac5e89851ff8d4907482adff3bf1ee93ab26740c0c'}
    print('Frozen 0.5.2 and 0.5.1 output rows identical:',len(paired))
    if args.candidate:
        new,b=read(args.candidate)
        assert new==dict(old,build=new['build'])
        for i,j in zip(a,b,strict=True):
            assert j==dict(i,decision=j['decision'],top=j['top'])
            assert all(i['decision'][k]==j['decision'][k] for k in ('n','good','detected'))
            if outcome(i)!=outcome(j) or i['decision']['predict']!=j['decision']['predict']:
                print(i['row'],i['window'],outcome(i),i['decision']['predict'],'->',outcome(j),j['decision']['predict'])
        print(new['build'])
        summarize(b)
        print('candidate sha256',sha256(args.candidate.read_bytes()).hexdigest())
