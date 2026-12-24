"""Check the saved decisions locally. Positive clips were identified before the 0.4.8 run."""
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
LABELS = HERE.parent/'fresh048/windows.csv'
EXPECTED = {
    'rates':'906cbd44e1d3fe2cc3ac27f15e9e05b314b4a43299f939da59f48cac6c243bd2',
    'wrist':'7dec40b97d6eda72ddf0cabef47d9f75849ffe93ec09edec6772e0527778101e',
    'direction':'5ef6725b86b1425419e49f77cefb2296075abcd071284cc9edcadde2ae088b5e',
    'stream':'621a7c42781d84912740625956c7fa44442fcaf20fde606fcaa1074ad04b68f0',
    'trial049':'4dfec9e4f474e5a57a0d727aa5cc041cb7e197a2dd8c360b8649ab747819a0a4',
    'paired049':'019abc661ae83db17e607a9fdcce2e2a888dcb79e08d9fed67d18fb27893ecbf'
}


def records(name):
    data = (HERE/(name+'.jsonl')).read_bytes()
    assert sha256(data).hexdigest()==EXPECTED[name]
    return list(map(json.loads,data.splitlines()))


def status(decision):
    if decision['predict']:
        assert decision['predict']=='9001' and decision['GreetingTerm']=='你好'
        return 'direct'
    assert decision['retry'] and not decision['Suggestion'] and not decision['Comparison']
    return 'partial' if decision['PartialGreeting'] else 'retry'


def verify():
    rows = list(csv.DictReader(LABELS.read_text('utf8').splitlines()))
    assert sha256(LABELS.read_bytes()).hexdigest()=='f7570835117e0832c82afe4528f76724351dceafba1b71c5b3ea5298a671fe60'
    source = {(r['key'],w,s): r for r in rows for w in (('phone','core') if r['first'] else ('phone',))
              for s in ('right','left')}
    old,*a = records('trial049')
    current,*b = records('paired049')
    assert current['before']==old['before'] and current['archive']==old['archive']
    assert current['after']['SignRecognizer.cs']=='c6b9d8aa7e6afeeea9b31fe83c52fd50018c1e014dc2d631402ae7370ae83ae0'
    assert old['after']['SignRecognizer.cs']=='45a48fd07eff210860f9983be702d232a360b548f7da57037075a2218c397fc6'
    assert len(source)==len(a)==len(b)==164 and sum(len(r['frames']) for r in b)==4612
    seen = set()
    changes = []
    corrected = []
    counts = Counter()
    for trial,final in zip(a,b,strict=True):
        key = (final['key'],final['window'],final['side'])
        seen.add(key)
        assert final['label']==source[key]['label']
        decision = final.pop('after')
        initial = trial.pop('after')
        assert trial==final
        if decision!=initial:
            assert status(initial)=='partial' and decision==final['before']
            corrected.append(key)
        if decision!=final['before']:
            assert status(final['before'])=='retry'
            changes.append((*key,status(decision)))
        for name,d in [('048',final['before']),('trial',initial),('049',decision)]:
            counts[name,*key[1:],status(d)]+=1
    assert seen==set(source)
    assert set(changes)=={('E02118','phone','left','partial'),('E02118','phone','right','partial'),
                          ('N492009','phone','right','partial'),('E02118','core','right','direct')}
    assert len(corrected)==5 and Counter(x[0] for x in corrected)=={'A00246':1,'C00990':4}
    print('Changes',changes,'Removed hints',corrected)
    for k,v in sorted(counts.items()):
        print(*k,v)
    meta,*rates = records('rates')
    assert len(rates)==328 and sum(len(r['frames']) for r in rates)==16274
    assert all(status(r['out'])=='retry' for r in rates)
    rev = [r['reverse'] for r in rates if r['window']=='core']
    assert len(rev)==136 and all(status(d)=='retry' for d in rev)
    for hz in (12,20,24,'native'):
        for win in ('phone','core'):
            items=[r['out'] for r in rates if r['window']==win and r['rate']==hz]
            print('rate',hz,win,len(items),'frames',sum(x['n'] for x in items),
                  'detected',sum(x['detected'] for x in items),'short',sum(x['good']<8 for x in items))
    wrist=records('wrist')
    assert len(wrist)==246 and all(status(r['out'])=='retry' for r in wrist)
    for ratio in (1.25,1.65,2.1):
        for win in ('phone','core'):
            items=[r for r in wrist if r['ratio']==ratio and r['window']==win]
            print('wrist',ratio,win,sum(len(r['attempts']) for r in items),
                  sum(len(r['added']) for r in items))
    for name,size in [('direction',196),('stream',42)]:
        items=records(name)
        assert len(items)==size
        for r in items:
            if r['out']['predict']:
                assert r['key']=='E02118' and r['out']['predict']=='9001'
                print(name,r['hz'],r['mode'],r['out']['GreetingTerm'],r['out']['score'])


if __name__=='__main__':
    verify()
