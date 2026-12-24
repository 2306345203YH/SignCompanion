"""Score identical 8 and 12 fps actions for 24 Hz/62 ms vs 30 Hz/90 ms."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from speeds import CACHE, SPEEDS, CONDITIONS, KEYS, PEOPLE, WORDS, OTHER, sampled, timing, np
from compare import HERE, ROOT, build, score


def run(p,trainer,folder):
    inputs=[]
    sizes=[]
    for k in WORDS+OTHER:
        with np.load(CACHE/f'{p}-{k}.npz') as z:
            n=int(z['count'])
            for fps in SPEEDS:
                for hz,ms in CONDITIONS:
                    mode=f'{fps}_{hz}_{ms}'
                    v=z[mode]
                    ticks=timing(p,k,hz,ms)
                    if hz==30: assert ticks==timing(p,k,hz,50)
                    assert v.shape==(len(ticks),262) and np.isfinite(v).all()
                    idx=sampled(ticks,n,fps)
                    assert idx[0]==0 and idx[-1]==n-1
                    inputs.append((mode,p,k,'word' if k in WORDS else 'outside',v))
                    sizes.append((n,len(set(idx)),sha256(v.astype('<f4').tobytes()).hexdigest()))
    rows=score.evaluate(p,inputs,.75,True,trainer,folder,False)
    for r,(_,_,_,_,v),(n,used,digest) in zip(rows,inputs,sizes,strict=True):
        r.update(n=n,used=used,frames=len(v),digest=digest,
                 visible=int((np.min(v[:,[177,181]],axis=1)>=.5).sum()))
    return rows


def summarize(rows):
    conditions={}
    for fps in SPEEDS:
        groups={}
        for hz,ms in CONDITIONS:
            mode=f'{fps}_{hz}_{ms}'
            s=[r for r in rows if r['mode']==mode]
            assert len(s)==len(KEYS) and {(r['signer'],r['expected']) for r in s}==set(KEYS)
            groups[hz,ms]=s
            z=score.summarize(s)
            z['source_frames']=sum(r['n'] for r in s)
            z['shortened_lead']=sum(3.6-r['n']/fps<1 for r in s)
            z['unique_frames_used']=sum(r['used'] for r in s)
            z['submitted']=sum(r['frames'] for r in s)
            z['shoulders']=sum(r['visible'] for r in s)
            z['hands']=sum(r['detected'] for r in s)
            z['outside_errors']=[f"{r['signer']}/{r['expected']}>{r['result']}" for r in s
                                 if r['kind']=='outside' and r['result']]
            z['correct_by_signer']=[sum(r['kind']=='word' and r['expected']==r['result']
                                        for r in s if r['signer']==p) for p in PEOPLE]
            assert sum(z['correct_by_signer'])==z['correct']
            z['paired']={}
            if hz==30:
                for cost in (50,90):
                    old=groups[24,cost]
                    pairs=[]
                    for a,b in zip(old,s,strict=True):
                        assert (a['signer'],a['expected'])==(b['signer'],b['expected'])
                        if b['kind']=='word':
                            pairs.append((a['result']==a['expected'],b['result']==b['expected']))
                    counts=dict(gained=pairs.count((False,True)),lost=pairs.count((True,False)))
                    assert counts['gained']-counts['lost']==z['correct']-conditions[f'{fps}_24_{cost}']['correct']
                    z['paired'][str(cost)]=counts
            conditions[mode]=z
            print(mode,z['correct'],z['wrong'],z['retry'],z['false_accepts'],z['submitted'],z['paired'])
    return conditions


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--version',default='035',help='Match camera<VERSION>.json, write speeds<VERSION>.json')
    parser.add_argument('--source',type=Path,help='Use a matching source snapshot')
    args=parser.parse_args()
    if not args.version.replace('_','').isalnum(): parser.error('Invalid version')
    prefix=args.version
    source=args.source
    if source is None:
        source={'035':ROOT/'.work/before_036','_press05':ROOT/'.work/phone036/press05'}.get(prefix,ROOT)
    archive=HERE/f'camera{prefix}.json'
    baseline=json.loads(archive.read_text())
    with TemporaryDirectory(dir=CACHE.parent) as tmp:
        folder=Path(tmp)/'folds'
        folder.mkdir()
        trainer,hashes=build(source.resolve(),folder)
        assert hashes==baseline['hashes']
        assert [score.digest(folder/f'fold{p}.bytes') for p in PEOPLE]==baseline['folds']
        with ThreadPoolExecutor(6) as pool:
            rows=[r for group in pool.map(lambda p:run(p,trainer,folder),PEOPLE) for r in group]
    assert (list(PEOPLE),WORDS,OTHER)==(baseline['people'],baseline['words'],baseline['outside'])
    paths=[archive,HERE/'speeds.py',Path(__file__)]
    report=dict(hashes={p.name:score.digest(p) for p in paths},
                frames_sha256=sha256(''.join(r['digest'] for r in rows).encode()).hexdigest(),
                outputs_sha256=sha256(json.dumps(rows,sort_keys=True).encode()).hexdigest(),
                conditions=summarize(rows))
    dest=HERE/f'speeds{prefix}.json'
    if dest.exists():
        if json.loads(dest.read_text())!=report: raise ValueError('Speed results changed')
        print('Matched archived speed report')
    else:
        dest.write_text(json.dumps(report,indent=2)+'\n')
