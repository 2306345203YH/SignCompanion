"""Estimate compatibility of a prediction with the predicted word's templates only."""
from neighbors import HERE, IDS, REAL, np, json, distances, SIGNERS, features, masks, threshold, counts


def add_density(d):
    dev=np.load('.work/upper_dev.npz')
    x,y,p=[dev[k] for k in ('x','y','p')]
    assert tuple(np.unique(p))==tuple(SIGNERS)
    real=y<REAL
    selected=d['pred'].argmax(1)
    ix=np.concatenate((np.arange(len(x)),np.flatnonzero(real)))
    who=d['who']
    templates=(p!=who[:,None])&(selected[:,None]==y)
    cnt=templates.sum(1)
    assert cnt.min()>=2 and cnt.max()==7
    assert not np.any((selected[d['novel']]%4==d['truth'][d['novel']]%4)&(selected[d['novel']]<REAL))
    assert not np.any((selected[d['novel']]==REAL)&np.isin(d['truth'][d['novel']]%4,[IDS.index(i)%4 for i in ('1925','2092')]))
    at=np.argsort(~templates,axis=1)[:,:7]
    valid=np.arange(7)<cnt[:,None]
    inside=valid[:,:,None]&valid[:,None,:]&~np.eye(7,dtype=bool)
    z={}
    scale=np.load('.work/upper_weights.npy')
    for name,X in [('raw',x),('weighted',x*scale)]:
        all_d=distances(X)
        obs=all_d[ix[:,None],at]
        order=np.argsort(np.where(valid,obs,np.inf),axis=1)
        ids=np.take_along_axis(at,order,axis=1)
        obs=np.take_along_axis(obs,order,axis=1)
        assert np.allclose(obs[:,:2],d[name+'pos'][:,:2])
        train=all_d[ids[:,:,None],ids[:,None,:]]
        train_avg=np.where(inside,train,0).sum(2)/(cnt[:,None]-1)
        train_avg=np.where(valid,train_avg,np.inf)
        train_min=np.where(inside,train,np.inf).min(2)
        for k in [2,3,5,7]:
            take=valid&(np.arange(7)<k)
            def avg(v):return np.where(take,v,0).sum(1)/take.sum(1)
            def low(v):return np.where(take,v,np.inf).min(1)
            def high(v):return np.where(take,v,-np.inf).max(1)
            def pairs(v):
                sel=inside&take[:,:,None]&take[:,None,:]
                return np.where(sel,v,0).sum((1,2))/sel.sum((1,2))
            pfx=f'{name}{k}_'
            z[pfx+'nearestAvg']=avg(obs)/train_avg[:,0]
            z[pfx+'nearestMin']=avg(obs)/train_min[:,0]
            z[pfx+'relativeAvg']=avg(obs)/avg(train_avg)
            z[pfx+'relativeMin']=avg(obs)/avg(train_min)
            z[pfx+'ratioAvg']=avg(obs/train_avg)
            z[pfx+'ratioMin']=avg(obs/train_min)
            z[pfx+'minAvg']=low(obs/train_avg)
            z[pfx+'minMin']=low(obs/train_min)
            z[pfx+'maxAvg']=high(obs/train_avg)
            z[pfx+'maxMin']=high(obs/train_min)
            z[pfx+'pair']=avg(obs)/pairs(train)
            z[pfx+'pairGap']=(avg(obs)-pairs(train))/(30 if name=='raw' else 60)
            z[pfx+'nearestPair']=avg(obs)/(np.where(take,train[:,0,:],0).sum(1)/(take.sum(1)-1))
            z[pfx+'pairMax']=high(obs)/pairs(train)
            z[pfx+'local']=(2*avg(obs)-pairs(train))/avg(train_min)
            z[pfx+'avgHigh']=avg(obs)/high(train_avg)
            z[pfx+'innorm']=high(obs)/avg(train_min)
    assert all(np.isfinite(v).all() for v in z.values())
    return z


def scan(d,z):
    m=masks(d)
    a,b=z['s'],z['r']
    base=(a>=.21)&(a-b>=.07)&(d['frames']>=2)&(np.minimum(d['rawpos'][:,0],d['rawother'][:,0])<=55)
    stats=[]
    for runner in [.5,.75,1.]:
        for key,extra in z.items():
            if '_' not in key: continue
            for alpha in [-.4,-.3,-.25,-.2,-.15,-.1,-.075,-.05,-.025]:
                score=np.where(base,a-runner*b+alpha*extra,-np.inf)
                cut=threshold(m,score)
                ok=score>=cut
                row=counts(m,ok)
                if row['greeting']<8:continue
                row.update(runner=runner,key=key,alpha=alpha,cut=float(cut))
                stats.append(row)
    stats.sort(key=lambda r:(-r['correct'],r['wrong'],r['unknown']))
    winners=[]
    for r in stats:
        if not any(e['key']==r['key'] for e in winners):winners.append(r)
    print('best',winners[:7])
    (HERE/'density.json').write_text(json.dumps(winners,indent=2)+'\n')


if __name__=='__main__':
    d=dict(np.load(HERE/'display.npz'))
    z={**features(d),**add_density(d)}
    np.savez(HERE/'features.npz',**z)
    scan(d,z)
