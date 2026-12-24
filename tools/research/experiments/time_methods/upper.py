"""Evaluate inexpensive decision rules with the new hand detector (1–8 only)."""
from weight import HERE, np, CLASS_COUNT, REAL, json
from compare import distances as dist
from novelty import folds, IDS
from pathlib import Path


def get(width):
    w=Path('.work')
    a=np.load(w/'upper_dev.npz')
    x,y,p,f=[a[k] for k in ('x','y','p','frames')]
    assert list(np.unique(p))==list(range(1,9))
    real=y<REAL
    raw=dist(x)
    weighted=dist(x*np.load(w/'upper_weights.npy'))
    k,n,c=folds(weighted,width,y,p)
    pred=np.empty((len(y),CLASS_COUNT))
    pred[real],pred[~real]=k[0],c[0]
    def pack(m,mask,ood):
        truth=y[mask]
        held=p[mask,None]==p
        if ood:
            held |= ((truth[:,None]%4==y%4)&(y<REAL))
            held |= ((y==REAL)&np.isin(truth%4,[IDS.index(i)%4 for i in ['1925','2092']])[:,None])
        a=np.where(held,np.inf,raw[mask])
        b=np.where(held,np.inf,weighted[mask])
        first=m.argmax(1)
        target=(first[:,None]==y)
        closest=np.where(target,b,np.inf).min(1)
        other=np.where(~target,b,np.inf).min(1)
        return dict(s=m,near=a.min(1),close=closest,other=other,f=f[mask],y=truth)
    return pack(pred,np.ones(len(y),bool),False), pack(n[0],real,True)


def properties(d):
    m=d['s']
    first=m.max(1)
    second=np.partition(m,-2,axis=1)[:,-2]
    e=first/np.linalg.norm(m,axis=1)
    z=np.sqrt(np.sum(m*m,axis=1)-first*first)
    eligible=(first>=.21)&(first-second>=.07)&(d['near']<=55)&(d['f']>=2)
    return first,second,e,z,eligible


def run(width):
    cache=HERE/f'upper_{width}.npz'
    k,n=get(width)
    np.savez(cache,**{'k'+key:v for key,v in k.items()},**{'n'+key:v for key,v in n.items()})
    y=k['y']
    real=y<REAL
    hit=k['s'].argmax(1)==y
    joined={i:np.concatenate((k[i],n[i])) for i in k}
    s,r,e,z,eligible=properties(joined)
    print('width',width,'top1',sum(hit&real),flush=True)
    results=[]
    def check(name,rating):
        score=np.where(eligible,rating,-np.inf)
        known,novel=score[:len(y)],score[len(y):]
        for num in [120,145,157]:
            cut=np.maximum(np.partition(novel,-num)[-num],np.nextafter(np.sort(known[real&~hit])[-7],np.inf))
            cut=np.ceil(cut*1000)/1000
            ok=known>=cut
            row=dict(name=name,cut=float(cut),correct=int(sum(ok&real&hit)),wrong=int(sum(ok&real&~hit)),unknown=int(sum(novel>=cut)),
                     negative=int(sum(ok&(y>REAL))),greeting=int(sum(ok&(y==REAL)&hit)))
            row['words']=[int(sum(ok&(y==IDS.index(i))&hit)) for i in ['1925','2092','1325','5742','4046','5094']]
            if row['greeting']==8 and row['negative']<=2:
                results.append(row)
    near=joined['near']
    close=joined['close']
    other=joined['other']
    for wt in [.2,.4,.5,.6,.8,1]:
        v=s-r*wt
        check(f'runner{wt}',v)
        for name,extra in [('n',near/30),('c',close/60),('r',close/other),('d',(close-other)/30),('e',-e),('l2',z)]:
            for alpha in [-.4,-.2,-.1,-.05,-.025,.025,.05,.1,.2,.4]:
                check(f'runner{wt}_{name}{alpha}',v-alpha*extra)
    results.sort(key=lambda d:-d['correct'])
    print(results[:3], flush=True)
    print([r for r in results if '_' not in r['name']][:3], flush=True)
    (HERE/f'upper_{width}.json').write_text(json.dumps(results[:12],indent=2)+'\n')


if __name__=='__main__':
    for width in [210,400,120,75]:
        run(width)
