"""Repeat holdout estimation with sequential float32 distances and stored float32 coefficients."""
from neighbors import HERE, IDS, REAL, CLASS_COUNT, np, json, distances, SIGNERS, masks, counts
from scipy.linalg import solve
from numba import njit


@njit
def runtime_distances(x,w):
    raw=np.zeros((len(x),len(x)),np.float32)
    scaled=np.zeros_like(raw)
    for i in range(len(x)):
        for j in range(i):
            a=b=np.float32(0)
            for k in range(len(w)):
                delta=abs(x[i,k]-x[j,k])
                a+=delta
                b+=delta*w[k]
            raw[i,j]=raw[j,i]=a
            scaled[i,j]=scaled[j,i]=b
    return raw,scaled


def run():
    dev=np.load('.work/upper_dev.npz')
    x,y,p=[dev[k] for k in ('x','y','p')]
    assert tuple(np.unique(p))==tuple(SIGNERS)
    w=np.load('.work/upper_weights.npy')
    d=dict(np.load(HERE/'display.npz'))
    z=dict(np.load(HERE/'features.npz'))
    assert x.dtype==w.dtype==np.float32
    raw,scaled=runtime_distances(x.reshape(len(x),-1),w.ravel())
    kernel=np.exp(-distances(x*w)/120)
    runtime=np.exp((-scaled/np.float32(120)).astype(np.float64))
    ry=distances(x)
    targets=np.eye(CLASS_COUNT+1)[np.minimum(y,CLASS_COUNT),:CLASS_COUNT]
    pred=np.full_like(d['pred'],np.nan,dtype=np.float64)
    ix=np.concatenate((np.arange(len(x)),np.flatnonzero(y<REAL)))
    assert np.array_equal(y[ix],d['truth']) and np.array_equal(p[ix],d['who'])
    radius=np.full(len(ix),np.nan)
    nearest=np.full(len(ix),np.nan)
    for signer in SIGNERS:
        for bucket in [-1,0,1,2,3]:
            omit=np.zeros(len(x),dtype=bool)
            if bucket>=0:
                omit=(y<REAL)&(y%4==bucket)
                if any(IDS.index(key)%4==bucket for key in ('1925','2092')):
                    omit|=y==REAL
            test=np.flatnonzero((d['who']==signer)&((d['novel']&(d['truth']%4==bucket)) if bucket>=0 else ~d['novel']))
            train=np.flatnonzero((p!=signer)&~omit)
            fit=kernel[np.ix_(train,train)]
            fit.flat[::len(train)+1]+=.01
            coef=solve(fit,targets[train],assume_a='pos',overwrite_a=True).astype('f4')
            pred[test]=runtime[np.ix_(ix[test],train)]@coef.astype('f8')
            nearest[test]=raw[np.ix_(ix[test],train)].min(1)
            for j in test:
                same=train[y[train]==pred[j].argmax()]
                assert len(same)>=2
                order=np.argsort(raw[ix[j],same])[:3]
                ids=same[order]
                b=np.where(ids[:,None]!=same,ry[np.ix_(ids,same)],np.inf).min(1).astype('f4')
                assert np.min(b)>0
                radius[j]=raw[ix[j],ids].sum()/b.sum()
    assert np.isfinite(radius).all() and np.isfinite(pred).all()
    summary=dict(max_score_shift=float(np.abs(pred-d['pred']).max()),top1_changes=int((pred.argmax(1)!=d['pred'].argmax(1)).sum()))
    s,r=np.sort(pred,axis=1)[:,[-1,-2]].T
    eligible=(s.astype('f4')>=np.float32(.21))&((s-r).astype('f4')>=np.float32(.07))&(d['frames']>=2)&(nearest<=55)
    old=(z['s']>=.21)&(z['s']-z['r']>=.07)&(d['frames']>=2)&(np.minimum(d['rawpos'][:,0],d['rawother'][:,0])<=55)
    m=masks({**d,'pred':pred})
    for cutoff in [0,.005,.01]:
        margin=s-.5*r-.25*radius-cutoff
        ok=eligible&(margin>=0)
        prev=old&(z['s']-.5*z['r']-.25*z['raw3_relativeMin']>=cutoff)
        summary[str(cutoff)]={**counts(m,ok),'changed':int((ok!=prev).sum()),'min_abs_margin':float(abs(margin[eligible]).min())}
    print(summary)
    (HERE/'precision.json').write_text(json.dumps(summary,indent=2)+'\n')


if __name__=='__main__':run()
