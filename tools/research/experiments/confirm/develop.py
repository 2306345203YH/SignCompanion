"""Compare training corrections on people 1–8; no test data, model or APK writes."""
import json
import os
import sys
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from concurrent.futures import ThreadPoolExecutor
os.environ['OPENBLAS_NUM_THREADS']='2'
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'join'))
from joints import tr, np, G, IDS, SIGNERS, EXCLUSIONS, variants, count_active
from scipy.spatial.distance import cdist
from scipy.linalg import solve

WORK=tr.WORK/'confirm036'
JOINS=['cut10','cut01','cut11','cut21','cut12','cut22','near','peak','longA','longB']
STRENGTH=[0,.25,.4,.5,.6,.75,1.]
MODES=['24_50','24_90','30_50','30_90','normal','tilt_left','tilt_right']

def camera(person,code,mode):
    if mode in MODES[:4]:
        with np.load(tr.WORK/f'phone036/cadence/{person}-{code}.npz') as d:
            video=d[mode]
    else:
        i=['normal','mirror','tilt_right','tilt_left'].index(mode)
        video=np.load(tr.WORK/f'transfer035/pixels/{person}-{code}.npy')[i]
    assert (video[:,[177,181]].min(1)>=.5).sum()>=8
    # Change the coordinate frame from 480x640 to a 640x640 square, without changing y.
    v=video.copy()
    for h in [2,67]:
        v[:,h:h+63:3]*=.75
        v[:,h+2:h+63:3]*=.75
    v[:,130::4]*=.75
    v[:,132::4]*=.75
    return v

def dataset():
    other=(tr.HERE/'background_033.txt').read_text().split()
    codes=IDS+EXCLUSIONS+other
    assert len(other)==200 and len(set(codes))==len(codes)
    src=json.loads((HERE.parent/'framing/development.json').read_text('utf8'))
    rows=[]
    for p in SIGNERS:
        rows.extend((p,i,'base',tr.clip(p,k,'upper_hands')) for i,k in enumerate(codes))
        changes=dict(variants(p))
        rows.extend((p,G,'joins',changes[k]) for k in JOINS)
        rows.extend((p,codes.index(k),mode,camera(p,k,mode)) for mode in MODES for k in src['words']+src['outside'])
    who,labels,tags,videos=zip(*rows)
    features=tr.replay(videos)
    valid=np.array([v is not None for v in features])
    u=np.stack([v for v in features if v is not None])
    active=[count_active(v) for v,k in zip(videos,valid) if k]
    return u,np.array(who)[valid],np.array(labels)[valid],np.array(tags)[valid],np.array(active)

def analyze():
    scale=np.load(tr.HERE/'feature_scales.npy').ravel()
    x,y,who,dist=tr.table(list(SIGNERS),scale,original_only=True)
    u,person,labels,tags,active=dataset()
    raw=cdist(u,x,'cityblock')
    weighted=cdist(u*scale,x*scale,'cityblock')
    def fold(pair):
        p,group=pair
        train=who!=p
        test=person==p
        if group>=0:
            train&=~((y<G)&(y%4==group))
            if any(IDS.index(k)%4==group for k in ['1925','2092']):
                train&=y!=G
            test&=(labels<G)&(labels%4==group)&(tags=='base')
        t=y[train]
        base=dist[np.ix_(train,train)]
        # A single solve suffices for all strengths: the targets are affine in strength.
        kernel=np.exp(-base/tr.WIDTH)
        kernel.flat[::len(kernel)+1]+=.01
        targets=np.eye(len(IDS)+1)[np.minimum(t,len(IDS)),:len(IDS)]
        inverse=solve(kernel,np.eye(len(kernel)),assume_a='pos')
        words=np.flatnonzero(t<G)
        res=(inverse@targets)[words,t[words]]/inverse.diagonal()[words]
        delta=np.zeros_like(targets)
        delta[words,t[words]]=res-res.mean()
        if p==1 and group==-1:
            for j in [0, len(words)//2, len(words)-1]:
                i=words[j]
                mask=np.arange(len(t))!=i
                leave=tr.fit(base[np.ix_(mask,mask)],t[mask])
                assert abs(1-kernel[i,mask]@leave[:,t[i]]-res[j])<1.e-9
            assert np.allclose(inverse@targets,tr.fit(base,t))
        q=np.exp(-weighted[np.ix_(test,train)]/tr.WIDTH)@inverse
        return np.flatnonzero(test),q@targets,q@delta,raw[np.ix_(test,train)].min(1)
    with ThreadPoolExecutor(4) as pool:
        cases=[(p,g) for g in [-1,0,1,2,3] for p in SIGNERS]
        idx,base,change,near=[np.concatenate(v) for v in zip(*pool.map(fold,cases))]
    assert sorted(idx[:len(labels)])==list(range(len(labels)))
    pseudo=np.arange(len(idx))>=len(labels)
    truth,mode,frames=labels[idx],tags[idx],active[idx]
    word=(truth<G)&~pseudo
    background=truth>=len(IDS)+len(EXCLUSIONS)
    real=word&(mode=='base')
    gate=(frames>=2)&(near<=55)
    report={}
    for factor in STRENGTH:
        pred=base+factor*change
        order=np.argsort(pred,axis=1)[:,-3:][:,::-1]
        a,b,c=np.take_along_axis(pred,order,axis=1).T
        hit=order[:,0]==truth
        ok=gate&(a>=.21)&(a-b>=.07)&(a-.5*b>=.32)
        def count(mask):return int((ok&mask).sum())
        result=dict(top1=int((hit&real).sum()),correct=count(real&hit),wrong=count(real&~hit),
                    by_person=[count(real&hit&(person[idx]==p)) for p in SIGNERS],
                    background=count(background&(mode=='base')),pseudo=count(pseudo),
                    negative=count((truth>G)&~background),original=count((truth==G)&hit&(mode=='base')),
                    variants=count((mode=='joins')&hit))
        cameras={}
        for key in MODES:
            sel=mode==key
            cameras[key]=[count(sel&word&hit),count(sel&word&~hit),count(sel&background)]
        reviews={}
        for key,v in [('035',(a>=.30)&(b>=.20)),('036',(a+b-c>=.41)&(b>=.15))]:
            compare=gate&~ok&(a>=.21)&v
            support=(order[:,:2]==truth[:,None]).any(1)
            reviews[key]=[int((compare&m).sum()) for m in (real&support,real&~support,background&(mode=='base'),pseudo)]
        print(factor,result['correct'],result['wrong'],result['background'],result['pseudo'],cameras,flush=True)
        report[str(factor)]=dict(raw=result,camera=cameras,comparison=reviews)
    (HERE/'development.json').write_text(json.dumps(report,indent=2)+'\n')

if __name__=='__main__':
    WORK.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=WORK) as tmp:
        subprocess.run(['dotnet','build',tr.HERE/'Replay.csproj','-c','Release','--nologo',
                        '--artifacts-path',tmp],check=True)
        tr.RUNTIME=Path(tmp)/'bin/Replay/release/Replay.dll'
        analyze()
