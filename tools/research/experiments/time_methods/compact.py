"""Test inexpensive trajectory metrics."""
from weight import groups, np, json, CLASS_COUNT, HERE, REAL
from temporal import kernel_scores, nb, data, metrics


@nb.njit(parallel=True,fastmath=True)
def l1d(x):
    d=np.empty((len(x),len(x)))
    for i in nb.prange(len(x)):
        for j in range(i+1):
            s=0.
            for t in range(x.shape[1]):
                s+=abs(x[i,t]-x[j,t])
            d[i,j]=d[j,i]=s
    return d


def dist(x):
    return l1d(np.ascontiguousarray(x.reshape(len(x),-1),dtype=np.float32))


def make_weights(mode='optimized'):
    if mode=='optimized':
        item=json.loads((HERE/'weights-0.001-22.json').read_text())
        mapping=dict(zip(item['groups'],item['history'][-1]['scales']))
        return np.array([mapping[i] for i in groups()],np.float32).reshape(8,178)
    m=np.ones((8,178),dtype=np.float32)
    m[:,30:]*=.7
    m[1:7,6:12:3]=3
    m[1:7,7:12:3]=3
    m[1:7,12:16]=7
    m[1:7,16:28]=3
    m[1:7,28:30]=2
    for s in [30,104]:
        m[:,s+12:s+24]=2
        m[:,s+61:s+74:3]=1.5
    return m


def run():
    x,y,p,frames=data()
    targets=np.eye(CLASS_COUNT+1)[np.minimum(y,CLASS_COUNT),:CLASS_COUNT]
    entries=[]
    d=dist(x)
    nearest=np.where(p[:,None]==p,np.inf,d).min(1)
    def add(name,k):
        stats=metrics(kernel_scores(k.copy(),targets,p),y,frames,nearest)
        entries.append(dict(name=name,**stats))
        print(name,stats,flush=True)
    add('base',np.exp(-d/280))
    params={}
    for mode in ['optimized','compact']:
        w=make_weights(mode)
        v=x*w
        dw=dist(v)
        for width in [100,210,400]:
            add(f'{mode}_raw_{width}',np.exp(-dw/width))
        params[mode]=dw
        for a in [.5,.75]:
            add(f'{mode}_blend_{a}',np.exp(-dw/210*a-d/280*(1-a)))
        # Include wrist height + order and local hand variation.
        u=x[:,:,6:12].reshape(-1,8,2,3)[:,:,:,:2]
        relative=u-u.mean(1,keepdims=True)
        extras={'delta':np.diff(u,axis=1),'rel':relative,'end':u[:,7]-u[:,0],
                'recover':relative[:,2:6],'bend': np.diff(v[:,:,30:],axis=1),
                'acc': np.diff(u,axis=1,n=2)}
        for name,z in extras.items():
            a=dist(z)
            scale=a.mean()/dw.mean()
            for mix in [.2,.5]:
                add(f'{mode}_{name}{mix}',np.exp(-(dw*(1-mix)+a*(mix/scale))/210))
    for t in [.3,.6,.8]:
        add(f'mix{t}',np.exp(-(params['optimized']*t+params['compact']*(1-t))/210))
    (HERE/'compact.json').write_text(json.dumps(entries,indent=2)+'\n')


if __name__=='__main__':
    run()
