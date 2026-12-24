"""Local scale sensitivity of the Laplacian kernel across data subspaces."""
from compact import HERE, np, data, nb, metrics, kernel_scores, CLASS_COUNT, make_weights, dist, json


@nb.njit(parallel=True,fastmath=True)
def l1sub(x,kind):
    d=np.empty((len(x),len(x)))
    for i in nb.prange(len(x)):
        for j in range(i+1):
            s=0.
            for t in range(x.shape[1]):
                a=abs(x[i,t]-x[j,t])
                if kind==0: s+=np.sqrt(a)
                elif kind==1: s+=a
                elif kind==2: s+=a*np.sqrt(a)
                else: s+=a*a
            d[i,j]=d[j,i]=s
    return d


def run():
    x,y,p,frames=data()
    targets=np.eye(CLASS_COUNT+1)[np.minimum(y,CLASS_COUNT),:CLASS_COUNT]
    entries=[]
    d=dist(x)
    nearest=np.where(p[:,None]==p,np.inf,d).min(1)
    def add(name,k,ridge=.01):
        stats=metrics(kernel_scores(k.copy(),targets,p,ridge),y,frames,nearest)
        entries.append(dict(name=name,**stats))
        print(name,stats,flush=True)
    v = x*make_weights()
    parts = []
    for z in [v[:,:,:30],v[:,:,30:]]:
        a=np.ascontiguousarray(z.reshape(len(z),-1),dtype=np.float32)
        metrics_d=[l1sub(a,kind) for kind in range(4)]
        parts.append([m*(metrics_d[1].mean()/m.mean()) for m in metrics_d])
    b,h=parts
    base=b[1]+h[1]
    for i in range(4):
        for j in range(4):
            k=b[i]+h[j]
            add(f'body{i} hand{j}',np.exp(-k/210))
            add(f'mix body{i} hand{j}',np.exp(-(k+base)/420))
    for a in [.25,.5,.75]:
        for width in [70,210,560]:
            add(f'power {a} w{width}',np.exp(-(base/base.mean())**a*base.mean()/width))
    (HERE/'power.json').write_text(json.dumps(entries,indent=2)+'\n')


if __name__=='__main__':
    run()
