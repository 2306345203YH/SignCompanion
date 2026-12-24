"""Paired signer folds with and without a second detection of each training clip."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import os
import subprocess
import sys

os.environ['OPENBLAS_NUM_THREADS']='2'
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'join'))
from joints import SIGNERS, G, EXCLUSIONS, IDS, variants, tr, np
from scipy.spatial.distance import pdist, squareform

CODES=IDS+EXCLUSIONS
JOINS=['cut10','cut01','cut11','cut21','cut12','cut22','near','peak','longA','longB']


def modes(p):
    for key in ('cadence','speeds'):
        for k in WORDS+OTHER:
            with np.load(tr.WORK/f'phone036/{key}/{p}-{k}.npz') as samples:
                for fps in (['10'] if key=='cadence' else ['8','12']):
                    for ms in ['50','90']:
                        name='24_'+ms if key=='cadence' else fps+'_24_'+ms
                        yield fps+'_'+ms,k,samples[name]


def evaluate(person,model):
    samples=CODES+background
    changes=dict(variants(person))
    videos=[tr.clip(person,k,'upper_hands') for k in samples]+[changes[k] for k in JOINS]
    labels=np.array(samples+['9001']*len(JOINS))
    rows=tr.replay(videos,model)
    accepted=rows['accepted']
    top=rows['top'].astype('U4')
    hit=labels==top[:,0]
    def n(mask): return int((accepted&mask).sum())
    ix=np.arange(len(rows))
    singles=ix<G
    stats=dict(top1=int((singles&hit).sum()),correct=n(singles&hit),wrong=n(singles&~hit),
               original=n((ix==G)&hit),variants=n((ix>=len(samples))&hit),
               known_negative=n((ix>G)&(ix<len(CODES))),background=n((ix>=len(CODES))&(ix<len(samples))),
               comparisons=int((singles&rows['compare']).sum()),
               paired_hit=int((singles&rows['compare']&(top[:,:2]==labels[:,None]).any(1)).sum()))
    mode,truth,video=zip(*modes(person))
    camera=tr.replay(video,model,aspect=.75)
    assert all((v[:,[177,181]].min(1)>=.5).sum()>=8 for v in video)
    for name in sorted(set(mode)):
        mark=np.array(mode)==name
        expect=np.isin(truth,WORDS)
        match=camera['top'][:,0].astype('U4')==truth
        ok=mark&camera['accepted']
        stats[name]=[int(sum(ok&mask)) for mask in (expect&match,expect&~match,~expect)]
    return stats


def omitted(group,signer):
    remove=(y<G)&(y%4==group)
    train=(people!=signer)&~remove
    if any(IDS.index(k)%4==group for k in ['1925','2092']):train&=y!=G
    test=(people==signer)&remove
    coeff=tr.fit(dist[np.ix_(train,train)],y[train])
    pred=np.exp(-query[np.ix_(test,train)]/tr.WIDTH)@coeff
    top,second=np.sort(pred,axis=1)[:,[-1,-2]].T
    good=(top>=.21)&(top-second>=.07)&(top-.5*second>=.32)&(raw[np.ix_(test,train)].min(1)<=55)
    return int(sum(good&active[test]))


def run(alpha,tmp):
    global dist,query,raw
    from scipy.spatial.distance import cdist
    train=x+alpha*(other-x)
    dist=squareform(pdist(train*scale,'cityblock'))
    query=cdist(x*scale,train*scale,'cityblock')
    raw=cdist(x,train,'cityblock')
    def fold(p):
        fit=people!=p
        path=tmp/f'{p}.bytes'
        tr.save_model(train[fit],y[fit],path,dist[np.ix_(fit,fit)],scale)
        return evaluate(p,path)
    with ThreadPoolExecutor(6) as pool:
        folds=list(pool.map(fold,SIGNERS))
        pseudo=sum(pool.map(lambda args:omitted(*args),[(g,p) for g in range(4) for p in SIGNERS]))
    sums={k:np.sum([r[k] for r in folds],axis=0).tolist() for k in folds[0]}
    sums['omitted']=pseudo
    print(alpha,sums,flush=True)
    path=tr.WORK/'posture037'/f'model_{alpha}.bytes'
    tr.save_model(train,y,path,dist,scale)
    return dict(totals=sums,folds=folds,model=sha256(path.read_bytes()).hexdigest())


if __name__=='__main__':
    from min_frames import count_active
    source=json.loads((HERE.parent/'framing/development.json').read_text('utf8'))
    WORDS,OTHER=source['words'],source['outside']
    background=(tr.HERE/'background_033.txt').read_text().split()
    with TemporaryDirectory(dir=tr.WORK) as tmp:
        tmp=Path(tmp)
        subprocess.run(['dotnet','build',tr.HERE/'Replay.csproj','-c','Release','--nologo','--artifacts-path',tmp],check=True)
        tr.RUNTIME=tmp/'bin/Replay/release/Replay.dll'
        scale=np.load(tr.HERE/'feature_scales.npy').ravel()
        x,y,people,_=tr.table(list(SIGNERS),scale,original_only=True)
        assert set(people)==set(SIGNERS)
        other,missing=tr.portrait_features(x,y,people)
        active=np.array([count_active(tr.clip(h,CODES[l],'upper_hands'))>=2 if l<G else False for h,l in zip(people,y)])
        results={str(alpha):run(alpha,tmp) for alpha in [0,.25,.375]}
        results['no_secondary']=missing
        assert results['0']['model']=='3efd7be0fee8806d4ff946a2673ad7edad5b3e9907459d611a0e7c42f4aa3815'
        (HERE/'results.json').write_text(json.dumps(results,indent=2)+'\n')

