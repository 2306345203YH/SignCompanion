"""Fit hand scales on signers 1–8, then refit CSL3 and replay per held-out signer."""
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

os.environ['OPENBLAS_NUM_THREADS']='2'
sys.dont_write_bytecode=True
import numpy as np
from scipy.optimize import minimize
from scipy.spatial.distance import pdist, squareform

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'join'))
from joints import tr, SIGNERS, IDS, G, EXCLUSIONS, variants, count_active
sys.path.insert(0,str(HERE.parent/'time_methods'))
import weight

BASE=HERE/'scales_034.npy'
JOINS=['cut10','cut01','cut11','cut21','cut12','cut22','near','peak','longA','longB']


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def learn(x,y,people,scale,size):
    # Share the new multipliers between hands and across time, preserving the old scales.
    i=np.arange(60)
    bones=(i//3)*2+(i%3==2) if size==54 else i
    hand=np.r_[bones,np.arange(size-14,size)]
    groups=np.tile(np.r_[np.full(30,-1),hand,hand],8)
    z=x*scale
    body=pdist(z[:,groups<0],'cityblock')
    dist=np.stack([pdist(z[:,groups==g],'cityblock') for g in range(size)])
    tri=np.triu_indices(len(y),1)
    targets=np.eye(len(IDS)+1)[np.minimum(y,len(IDS)),:len(IDS)]
    weight.REAL=G

    def objective(logs):
        u=np.exp(logs)
        k=squareform(np.exp(-(body+u@dist)/tr.WIDTH))
        np.fill_diagonal(k,1.01)
        loss,_,grad=weight.folds(k.copy(),targets,y,people,22)
        grad+=grad.T.copy()
        derivative=-(dist@(grad[tri]*k[tri]))*u/tr.WIDTH
        return loss+.0005*(logs@logs),derivative+.001*logs

    opt=minimize(objective,np.zeros(size),jac=True,method='L-BFGS-B',options={'maxiter':12})
    if not opt.success and opt.nit!=12:
        raise RuntimeError(opt.message)
    result=scale.copy()
    result[groups>=0]*=np.exp(opt.x)[groups[groups>=0]]
    assert np.isfinite(result).all() and (result>0).all()
    return result


def pseudo_unknown(x,y,people,dist,frames):
    # Also remove a quarter of the vocabulary from each training fold.
    raw=squareform(pdist(x,'cityblock'))
    accepted=0
    for g in range(4):
        removed=(y<G)&(y%4==g)
        forbidden=removed.copy()
        if any(IDS.index(code)%4==g for code in ['1925','2092']):
            forbidden|=y==G
        for person in SIGNERS:
            train=np.flatnonzero((people!=person)&~forbidden)
            test=np.flatnonzero((people==person)&removed)
            coef=tr.fit(dist[np.ix_(train,train)],y[train])
            pred=np.exp(-dist[np.ix_(test,train)]/tr.WIDTH)@coef
            score,second=np.sort(pred,axis=1)[:,[-1,-2]].T
            nearest=raw[np.ix_(test,train)].min(1)
            ok=(score>=.21)&(score-second>=.07)&(score-.5*second>=.32)&(nearest<=55)&(frames[test]>=2)
            accepted+=int(ok.sum())
    return accepted


def evaluate(x,y,people,scale,dist,frames,model):
    other=(tr.HERE/'background_033.txt').read_text().split()
    codes=IDS+EXCLUSIONS+other
    assert len(other)==200 and len(codes)==len(set(codes))
    truth=np.array(codes+['9001']*len(JOINS))
    key=np.array(['single']*G+['original']+['negative']*len(EXCLUSIONS)+['background']*len(other)+['joined']*len(JOINS))
    totals=Counter()
    folds=[]
    for person in SIGNERS:
        train=np.flatnonzero(people!=person)
        tr.save_model(x[train],y[train],model,dist[np.ix_(train,train)],scale)
        clips=[tr.clip(person,k,'upper_hands') for k in codes]
        pairs=dict(variants(person))
        clips.extend(pairs[k] for k in JOINS)
        pred=tr.replay(clips,model)
        top=pred['top'][:,0].astype('U4')
        hit=top==truth
        ok=pred['accepted']
        def n(mask): return int((ok&mask).sum())
        row=dict(top1=int((hit&(key=='single')).sum()),correct=n(hit&(key=='single')),
                 wrong=n(~hit&(key=='single')),background=n(key=='background'),negative=n(key=='negative'),
                 original=n(hit&(key=='original')),joined=n(hit&(key=='joined')),join_wrong=n(~hit&(key=='joined')),
                 false_greeting=n((truth!='9001')&(top=='9001')))
        totals.update(row)
        mistakes=ok&~hit&(key=='single')
        folds.append(dict(person=person,**row,errors=dict(zip(truth[mistakes],top[mistakes]))))
    totals['pseudo_unknown']=pseudo_unknown(x,y,people,dist,frames)
    print(dict(totals),flush=True)
    return dict(totals=dict(totals),folds=folds)


def run(temp):
    assert digest(BASE)=='8f9c0cb0000ba37999328af66507f911ea9856b6bab65ec83fa57055120c9ca3'
    source=digest(tr.ROOT/'unity/Assets/Scripts/SignRecognizer.cs')
    subprocess.run(['dotnet','build',tr.HERE/'Replay.csproj','-c','Release','--nologo',
                    '--artifacts-path',temp],check=True)
    tr.RUNTIME=temp/'bin/Replay/release/Replay.dll'
    base=np.load(BASE).ravel()
    x,y,people,d=tr.table(list(SIGNERS),base,original_only=True)
    assert np.array_equal(np.unique(people),list(range(1,9))) and G==236 and len(x)==2010
    frames=np.array([count_active(tr.clip(p,IDS[c],'upper_hands')) if c<G else -1 for p,c in zip(people,y)])
    report=dict(recognizer=source,models={})
    for size in [0,54,74]:
        path=BASE
        scale=base
        if size:
            scale=learn(x,y,people,base,size)
            d=squareform(pdist(x*scale,'cityblock'))
            path=HERE/f'scales_{size}.npy'
            np.save(path,scale.reshape(8,178))
        print(path.name,digest(path),flush=True)
        results=evaluate(x,y,people,scale,d,frames,temp/'fold.bytes')
        report['models'][path.name]=dict(sha256=digest(path),**results)
    (HERE/'results.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')


if __name__=='__main__':
    with TemporaryDirectory(dir=HERE) as temp:
        run(Path(temp))
