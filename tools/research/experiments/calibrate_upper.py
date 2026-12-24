"""Learn distance scales on subjects 1-8. Evaluate open-set rejection on excluded classes."""
from upper_validation import HERE, WORK, CLASS_COUNT, REAL, IDS, np, json, folds, distances
import sys
sys.path.insert(0,str(HERE/'time_methods'))
from weight import minimize, groups, pdist, squareform, folds as gradient


def learn(x,y,people):
    group=groups()
    ids, index=np.unique(group,return_inverse=True)
    base=np.where(ids%15>7,.5,1.)
    d=np.stack([pdist(x.reshape(len(x),-1)[:,group==ix],metric='cityblock') for ix in ids])
    targets=np.eye(CLASS_COUNT+1)[np.minimum(y,CLASS_COUNT),:CLASS_COUNT]
    tri=np.triu_indices(len(x),k=1)
    def opt(v):
        scales=np.exp(v)*base
        k=squareform(np.exp(-(scales@d)/210))
        np.fill_diagonal(k,1.01)
        loss,pred,g=gradient(k.copy(),targets,y,people,22)
        g+=g.T.copy()
        dv=-(d@(g[tri]*k[tri]))*scales/210
        print(round(loss,5),int(((pred.argmax(1)==y)&(y<REAL)).sum()),flush=True)
        return loss+.0005*(v@v),dv+.001*v
    fit=minimize(opt,np.zeros(len(ids)),method='L-BFGS-B',jac=True,options={'maxiter':18})
    return (np.exp(fit.x)*base)[index].astype('f4').reshape(8,178)


def score(x,y,p,frames,scale):
    raw=distances(x)
    nearest=np.where(p[:,None]==p,np.inf,raw).min(1)
    d=distances(x*scale)
    a,b,c=folds(d,210,y,p)
    real=y<REAL
    s=np.empty((len(y),CLASS_COUNT))
    s[real],s[~real]=a[0],c[0]
    hit=y==s.argmax(1)
    print('top1',int((hit&real).sum()),'top3',int((((-s).argsort(1)[:,:3]==y[:,None]).any(1)&real).sum()))
    entries=[]
    for t in [0,.1,.2,.4,.6,1.0]:
        def ranks(m):
            first=m.max(1)
            second=np.partition(m,-2,axis=1)[:,-2]
            return np.where((first>.21)&(first-second>=.07),first-.5*second+t*first/np.linalg.norm(m,axis=1),-1.)
        r=ranks(s)
        u=ranks(b[0])
        for max_novel in [105,125,145,157,170]:
            cut=np.sort(u[frames[real]>=2])[-max_novel]
            ok=(r>=cut)&(frames>=2)&(nearest<=55)
            out=dict(t=t,cut=round(float(cut),5),novel=max_novel,correct=int((ok&real&hit).sum()),
                     wrong=int((ok&real&~hit).sum()),negative=int((ok&(y>REAL)).sum()),greeting=int((ok&(y==REAL)&hit).sum()))
            out['short']={k:[int((hit&(y==IDS.index(k))).sum()),int((hit&(y==IDS.index(k))&ok).sum()),int((~hit&(y==IDS.index(k))&ok).sum())] for k in ['1925','2092','1325','5742','4046','5094']}
            entries.append(out)
            if max_novel==145: print(out,flush=True)
    return entries


if __name__=='__main__':
    inputs=np.load(WORK/'upper_dev.npz')
    x,y,p,frames=[inputs[k] for k in ('x','y','p','frames')]
    factors=learn(x,y,p)
    np.save(WORK/'upper_weights.npy',factors)
    stats=score(x,y,p,frames,factors)
    (HERE/'upper_thresholds.json').write_text(json.dumps(stats,indent=2)+'\n')
