"""Check fixed source and input hashes, optional local landmark files, and label overlap."""
import argparse
import csv
from collections import Counter
import itertools
import json
from freeze import HERE, WORK, sha, select, DATA, fetch

CASES = '7717554edc2a7ca2427a1037d20118ab0680308c1d5fd1960604f7e17fe71600'
WINDOWS = '814c603598f770f3246ccd6c2ebdff50f01afe4c0ad7fb749a4661664a306aab'
RECORDS = 'c391d89a66e3c0e846d907197559829faa29a4bd881655fc0bca778013038a60'


def records():
    cases=HERE/'cases.csv'
    windows=HERE/'windows.jsonl'
    assert sha(cases.read_bytes())==CASES and sha(windows.read_bytes())==RECORDS
    rows=list(csv.DictReader(cases.read_text('utf8').splitlines()))
    entries=list(map(json.loads,windows.read_bytes().splitlines()))
    pairs=list(zip(rows,entries,strict=True))
    assert len(pairs)==len({r['video_sha256'] for r in entries})==len({r['input_sha256'] for r in entries})==80
    assert Counter(r['term'] for r in rows if r['group']=='target')=={'什么':19,'哪里':4,'能':3,'可以':7,'是':7}
    previous=HERE.parent/'newtest052/cases.csv'
    history=HERE.parent/'transfer050/paired050.jsonl'
    prior={r['sha256'] for r in csv.DictReader(previous.read_text('utf8').splitlines())}
    prior.update(json.loads(b)['sha256'] for b in history.read_bytes().splitlines()[1:])
    assert not prior & {r['video_sha256'] for r in entries}
    index=[]
    for c,w in pairs:
        f=w['frames']
        assert int(c['row'])==w['row'] and f[-1]==w['n']
        assert f==sorted(set(f)) and 0<f[0] and len(f)==w['good']==44
        assert 0<w['hands']<=44 and w['span_s']>3.6
        index.append([c['row']+'-tail',w['input_sha256'],f])
    assert sha((json.dumps(index)+'\r\n').encode())==WINDOWS
    assert sum(w['hands'] for w in entries)==2892
    print('verified 40 questions, 40 controls, 3520 frames')
    return pairs


def local(pairs):
    import numpy as np
    assert sha((WORK/'windows.json').read_bytes())==WINDOWS
    assert select()==[dict(c,row=int(c['row']),length=int(c['length'])) for c,_ in pairs]
    meta=DATA.read_bytes() if DATA.exists() else fetch('metadata.csv')
    labels={i:v['gloss'].split() for i,v in enumerate(csv.DictReader(meta.decode('utf-8-sig').splitlines()),1)}
    assert len({tuple(labels[w['row']]) for _,w in pairs})==80
    for n in (2,3):
        counts=Counter(tuple(labels[w['row']][-n:])for _,w in pairs)
        print('shared endings',n,{' '.join(k):v for k,v in counts.items()if v>1})

    def joints(path,record):
        b=path.read_bytes()
        n=int.from_bytes(b[:4],'little')
        v=np.frombuffer(b[4:],dtype='<f4').reshape(n,262)
        assert np.isfinite(v).all()
        if record is not None:
            assert sha(b)==record['input_sha256'] and n==44
            good=(v[:,[177,181]]>=.5).all(1)
            hands=(v[:,[1,66]]>0).any(1)
            assert int(good.sum())==record['good'] and int(hands.sum())==record['hands']
        return v[:,130:].reshape(-1,33,4)[:,11:17,:2]*[.75,1]

    def nearest(items):
        for (i,x),(j,y) in items:
            n=min(len(x),len(y))
            yield float(np.sqrt(np.mean((x[-n:]-y[-n:])**2))),i,j

    points=[(c['row'],joints(WORK/'inputs'/(c['row']+'-tail'),w)) for c,w in pairs]
    old=[(k.stem,joints(k,None)) for k in (WORK.parent/'newtest052/inputs').glob('*-sentence')]
    assert len(old)==34
    print('closest pair',min(nearest(itertools.combinations(points,2))))
    print('closest to previous',min(nearest(itertools.product(points,old))))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--local',action='store_true')
    args=parser.parse_args()
    pairs=records()
    if args.local:
        local(pairs)
