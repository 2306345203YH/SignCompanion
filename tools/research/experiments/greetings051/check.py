"""Validate the paired 0.5.0/0.5.1 results without the detector or original videos."""
from collections import Counter,defaultdict
from hashlib import sha256
from pathlib import Path
import argparse
import csv
import json

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
LOCK = {'natural':'92f284ca8845f740f51f43575f5a6cfda1deaab4200bf2976a0121e74714dda4',
        '12':'b354e42fb6c795cc62425aced78686ff29d0a27c12c63bb7c5a16aa20971e715',
        '24':'2ec4a25733e76d646c652c7a773daddf889d588c5394ca937c29074b20426b91'}
EXTRA = '18e7c7e905aca12af52284876692b2ceea5f6408ca97ac9baffe31fcbb7ca708'
OLD = 'f25ddbc43cfbcd4372b8067be7a9c4ccd0fdf473197a337643c10836140a1219'


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def load(path):
    return list(map(json.loads,path.read_bytes().splitlines()))


def key(r):
    return (r['key'],r['window'],r['side']) if 'key' in r else (r['number'],r['fps'])


def verify_header(header,candidate):
    assert header['before']=={
        'SignRecognizer.cs':OLD,
        'SignModel.bytes':'8dd4d7b1aef749e0fd7720fe07882aa4bf09c2d0ef52bd1877c9f78d2f68c07f',
        'sign_catalog_300.json':'7191e52bdf12072c3fd95b7a3c7a027d09ddb36f0bf362fab96ea36ed81a1aae'}
    assert header['after']=={**header['before'],'SignRecognizer.cs':candidate}

def main(path,candidate):
    header,*rows = load(path)
    verify_header(header,candidate)
    assert header['inputs']==LOCK and header['extra']==EXTRA==digest(HERE/'extra.csv')
    expected = {}
    for tag,value in LOCK.items():
        previous = HERE.parent/'greetings050'/(tag+'.jsonl')
        assert digest(previous)==value
        for r in load(previous):
            expected[key(r)] = r
    assert len(expected)==404
    extra = {r['number']:r['kind'] for r in csv.DictReader((HERE/'extra.csv').read_text().splitlines())}
    by_key = {key(r):r for r in rows}
    assert len(rows)==len(by_key)==450
    assert by_key.keys()==expected.keys()|{(k,fps)for k in extra for fps in (12,24)}
    for k,r in by_key.items():
        if k in expected:
            old = expected[k]
            assert {**r,'before':old['before'],'after':old['after']}==old and old['after']==r['before']
        else:
            assert r['kind']==extra[r['number']] and len(bytes.fromhex(r['input_sha256']))==32
            assert r['source']==by_key[r['number'],36-r['fps']]['source']
    report(path,by_key,extra)


def rates(path,candidate):
    header,*rows = load(path)
    verify_header(header,candidate)
    prior = HERE.parent/'fast049'
    by_key = {(r['key'],r['window'],r['hz']):r for r in rows}
    assert len(rows)==len(by_key)==84
    expected = {}
    for name,sha in [('direction.jsonl','5ef6725b86b1425419e49f77cefb2296075abcd071284cc9edcadde2ae088b5e'),
                     ('rates.jsonl','906cbd44e1d3fe2cc3ac27f15e9e05b314b4a43299f939da59f48cac6c243bd2')]:
        assert digest(prior/name)==sha
        for r in load(prior/name):
            if r.get('rate') in (16,20,24) and r.get('mode','normal')=='normal' and r['label'] not in ('side','unclear'):
                expected[r['key'],r['window'],r['hz']] = r
    assert by_key.keys()==expected.keys()
    for k,r in by_key.items():
        ref = expected[k]
        assert all(r[n]==ref[n] for n in ('key','window','label','frames','rate','hz'))
        assert all(r['before'][n]==ref['out'][n] for n in ('n','good','detected'))
        assert len(bytes.fromhex(r['input_sha256']))==32
    report(path,by_key,set())


def phases(path,candidate,primary,additional):
    header,*rows = load(path)
    verify_header(header,candidate)
    a,*first = load(primary)
    b,*second = load(additional)
    verify_header(a,candidate)
    verify_header(b,candidate)
    prior = {(r['key'],12):r for r in first if r.get('window')=='phone' and r['side']=='right'}
    prior.update({(r['key'],16):r for r in second if r['window']=='phone' and r['hz']==16})
    by_key = {(r['key'],r['hz'],r['third']):r for r in rows}
    assert len(rows)==len(by_key)==84
    assert by_key.keys()=={(name,hz,k) for name,f in prior if f==16 for hz in (12,16) for k in range(3)}
    for (name,hz,k),r in by_key.items():
        ref = prior[name,hz]
        assert r['label']==ref['label'] and len(r['frames'])==r['before']['n']
        assert len(bytes.fromhex(r['input_sha256']))==32
        if not k:
            assert all(r[n]==ref[n]for n in ('input_sha256','frames','before','after'))
        else:
            assert r['frames']!=ref['frames'] and len(ref['frames'])-len(r['frames']) in (0,1)
    report(path,by_key,set())
    unique = {r['input_sha256']:r for r in first+second+rows}
    assert len(first)==450 and len(second)==84 and len(unique)==590
    assert sum(r['before']['n'] for r in unique.values())==29038
    changed = Counter(k for r in unique.values() for k,v in r['before'].items() if v!=r['after'][k])
    added = Counter(r['after']['retry'] for r in unique.values()
                    if not r['before']['PartialGreeting'] and r['after']['PartialGreeting'])
    print('unique inputs',len(unique),'changed fields',dict(changed),'additional hints',dict(added))


def report(path,by_key,extra):
    stats = defaultdict(Counter)
    for k,r in by_key.items():
        if 'third' in r:
            mode = r['hz'],r['third']
        elif 'key' in r:
            mode = r['window'],k[2]
        else:
            mode = ('extra' if r['number'] in extra else 'control',r['fps'])
        a,b = r['before'],r['after']
        assert a.keys()==b.keys() and all(a[n]==b[n] for n in ('n','good','detected'))
        if a!=b:
            print('Changed',k,{n:(x,b[n]) for n,x in a.items() if x!=b[n]})
        for side in ('before','after'):
            d = r[side]
            active = [n for n in ('predict','Comparison','Suggestion','PartialGreeting') if d[n]]
            assert len(active)<=1 and bool(d['retry'])==(d['predict'] is None)
            assert not d['GreetingTerm'] or d['predict']=='9001'
            out = stats[mode,side]
            out.update(total=1,frames=d['n'],good=d['good'],detected=d['detected'])
            out[active[0] if active else 'retry']+=1
            if d['predict']:
                out[d['GreetingTerm'] or d['predict']]+=1
            if d['PartialGreeting']:
                out[d['retry']]+=1
                print('PartialGreeting',mode,k,side,repr(d['retry']))
            if active:
                print(mode,k,side,d['predict'],d['GreetingTerm'],d['Comparison'],d['PartialGreeting'],d['Suggestion'])
    for group,counts in stats.items():
        print(group,dict(counts))
    print('unique recordings',len({k[0] for k in by_key}),'sampled frames',sum(r['before']['n'] for r in by_key.values()))
    print(len(by_key),'paired windows, changes',sum(r['before']!=r['after'] for r in by_key.values()),'sha256',digest(path))


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('archive',nargs='?',type=Path)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--rates',action='store_true')
    modes.add_argument('--phases',action='store_true')
    parser.add_argument('--main-file',type=Path,default=HERE/'paired051.jsonl')
    parser.add_argument('--rate-file',type=Path,default=HERE/'rates051.jsonl')
    parser.add_argument('--candidate',default=digest(ROOT/'unity/Assets/Scripts/SignRecognizer.cs'))
    args = parser.parse_args()
    if args.phases:
        phases(args.archive if args.archive else HERE/'phases051.jsonl',args.candidate,args.main_file,args.rate_file)
    elif args.rates:
        rates(args.archive if args.archive else HERE/'rates051.jsonl',args.candidate)
    else:
        main(args.archive if args.archive else HERE/'paired051.jsonl',args.candidate)
