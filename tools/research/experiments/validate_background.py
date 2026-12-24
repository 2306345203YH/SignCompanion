"""Withhold each developer in turn and test real out-of-vocabulary clips, never fit their labels."""
from compare import HERE, CLASS_COUNT, REAL, IDS, SIGNERS, distances, json, np, clip
from train_recognizer import replay, WORK
from min_frames import count_active
from scipy.spatial.distance import cdist
from scipy.linalg import solve


def examples():
    other = (HERE.parent/'background_033.txt').read_text().split()
    assert len(set(other))==200 and not set(other).intersection(IDS)
    videos=[clip(p,k,'upper_hands') for p in SIGNERS for k in other]
    values=replay(videos)
    valid=np.array([v is not None for v in values])
    who=np.repeat(SIGNERS,len(other))[valid]
    feat=np.stack([v for v in values if v is not None])
    active=np.array([count_active(c) for c in videos])[valid]
    return feat,who,active


def score(x,y,who,query,test_who,scale):
    kernel=np.exp(-distances(x*scale)/120)
    out=np.empty((len(query),CLASS_COUNT))
    near=np.empty(len(query))
    radius=np.empty(len(query))
    targets=np.eye(CLASS_COUNT+1)[np.minimum(y,CLASS_COUNT),:CLASS_COUNT]
    raw=distances(x)
    for p in SIGNERS:
        tr=np.flatnonzero(who!=p)
        te=np.flatnonzero(test_who==p)
        k=kernel[np.ix_(tr,tr)]
        k.flat[::len(k)+1]+=.01
        coef=solve(k,targets[tr],assume_a='pos',overwrite_a=True)
        d=cdist(query[te],x[tr],'cityblock')
        near[te]=d.min(1)
        weighted=cdist(query[te]*scale,x[tr]*scale,'cityblock')
        out[te]=np.exp(-weighted/120)@coef
        for j,i in enumerate(te):
            candidates=np.flatnonzero(y[tr]==out[i].argmax())
            ix=candidates[np.argsort(d[j,candidates])[:3]]
            same=tr[candidates]
            ref=tr[ix]
            base=np.where(ref[:,None]==same,np.inf,raw[np.ix_(ref,same)]).min(1)
            radius[i]=d[j,ix].sum()/base.sum()
    return out,near,radius


if __name__=='__main__':
    data=np.load(WORK/'upper_dev.npz')
    x,y,p=[data[k] for k in ('x','y','p')]
    x=x.reshape(len(x),-1)
    scale=np.load(HERE.parent/'feature_scales.npy').ravel()
    a,w,f=examples()
    pred,d,r=score(x,y,p,a,w,scale)
    s,b=np.sort(pred,axis=1)[:,[-1,-2]].T
    ok=(s>=.21)&(s-b>=.07)&(f>=2)&(d<=55)
    records={'total':1600,'valid':len(a),'baseline':int(sum(ok&(s-.5*b>=.32)))}
    for offset in [0,.005,.01,.015,.02]:
        records[str(offset)]=int(sum(ok&(s-.5*b-.25*r>=offset)))
    np.savez(WORK/'background033.npz',pred=pred,near=d,ratio=r,frames=f,who=w,x=a)
    (HERE/'background_033.json').write_text(json.dumps(records,indent=2)+'\n')
    print(records)
