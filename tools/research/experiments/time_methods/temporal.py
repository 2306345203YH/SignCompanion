"""Time alignment and multi-view kernels on the original cached Unity features.
Only persons 1 through 8. No model changes. Run with python -B from workspace.
"""
from pathlib import Path
import os, sys, json
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.dont_write_bytecode = True
os.environ['NUMBA_NUM_THREADS'] = '12'
os.environ['OPENBLAS_NUM_THREADS'] = '4'
from compare import IDS, CLASS_COUNT, SIGNERS, EXCLUSIONS, REAL, TOTAL, kernel_scores, clip
from min_frames import count_active
import numba as nb
import numpy as np


def data():
    d = np.load(HERE.parent/'features.npz')
    x, y, p = d['X'].reshape(-1,8,178), d['Y'], d['P']
    assert tuple(np.unique(p))==tuple(SIGNERS)
    assert len(x)==1943 and len(IDS)==234
    frames = np.array([count_active(clip(who,(IDS+EXCLUSIONS)[label])) for who,label in zip(p,y)])
    return x,y,p,frames


@nb.njit(parallel=True,fastmath=True)
def frame_l1(x):
    n,steps,m = x.shape
    d = np.empty((n,n,steps,steps),np.float32)
    for i in nb.prange(n):
        for j in range(i+1):
            for a in range(steps):
                for b in range(steps):
                    s=np.float32(0)
                    for k in range(m):
                        s+=abs(x[i,a,k]-x[j,b,k])
                    d[i,j,a,b]=d[j,i,b,a]=s
    return d


@nb.njit(parallel=True,fastmath=True)
def alignment(cost, bandwidth, band, geometric):
    # Normalized global alignment kernel. See tslearn.metrics.gak.
    n,_,steps,_=cost.shape
    k = np.empty((n,n),np.float64)
    for i in nb.prange(n):
        tmp = np.zeros((steps+1,steps+1))
        tmp[0,0]=1
        for j in range(i+1):
            for a in range(1,steps+1):
                for b in range(max(1,a-band),min(steps,a+band)+1):
                    t=np.exp(-cost[i,j,a-1,b-1]/bandwidth)
                    local=t/(2-t) if geometric else t
                    tmp[a,b]=local*(tmp[a,b-1]+tmp[a-1,b]+tmp[a-1,b-1])
            k[i,j]=k[j,i]=tmp[steps,steps]
    return k


@nb.njit(parallel=True,fastmath=True)
def min_distance(cost,penalty,band):
    n,_,steps,_=cost.shape
    k=np.empty((n,n),np.float64)
    for i in nb.prange(n):
        tmp = np.full((steps+1,steps+1),np.inf)
        tmp[0,0]=0
        for j in range(i+1):
            for a in range(1,steps+1):
                for b in range(max(1,a-band),min(steps,a+band)+1):
                    tmp[a,b]=cost[i,j,a-1,b-1]+min(tmp[a,b-1]+penalty,tmp[a-1,b]+penalty,tmp[a-1,b-1])
            k[i,j]=k[j,i]=tmp[steps,steps]
    return k


def normalize(k):
    r=np.sqrt(np.diag(k))
    return k/(r[:,None]*r)


def metrics(scores,y,frames,near,cutoff=.285):
    rank=np.argsort(-scores,axis=1)[:,:3]
    s1,s2=np.take_along_axis(scores,rank[:,:2],axis=1).T
    allow=(s1>=.21)&(s1-s2>=.07)&(s1-.5*s2>=cutoff)&(frames>=2)&(near<=55)
    hit=rank[:,0]==y
    pos=y<REAL
    return dict(top1=int(sum(hit&pos)),top3=int(sum((rank==y[:,None]).any(1)&pos)),
                correct=int(sum(hit&pos&allow)),wrong=int(sum(~hit&pos&allow)),
                negative=int(sum(allow&(y>REAL))),greeting=int(sum(hit&(y==REAL)&allow)))


def run():
    x,y,p,frames=data()
    targets=np.eye(CLASS_COUNT+1)[np.minimum(y,CLASS_COUNT),:CLASS_COUNT]
    print('Eligible',len(y), 'active hands>=2',sum((frames>=2)&(y<REAL)),'denominator',TOTAL,flush=True)
    upper=frame_l1(np.ascontiguousarray(x[:,:,:30]))
    hands=frame_l1(np.ascontiguousarray(x[:,:,30:]))
    b,h=[np.trace(v,axis1=2,axis2=3,dtype=np.float64) for v in [upper,hands]]
    nearest=np.where(p[:,None]==p,np.inf,b+h).min(1)
    entries=[]
    def add(name,k,ridge=.01):
        stats=metrics(kernel_scores(k.copy(),targets,p,ridge),y,frames,nearest)
        entries.append(dict(name=name,**stats))
        print(name,stats,flush=True)
    add('base',np.exp(-(b+h)/280))
    for wh in [1.,.5]:
        bw=140*(1+wh)
        cost=upper+wh*hands
        base=np.exp(-(b+wh*h)/bw)
        for t in [15,70,280,560]:
            g=normalize(alignment(cost,t,7,True))
            add(f'gak{wh} t{t}',g)
            add(f'blend{wh} t{t}',.4*base+.6*g)
        for pen in [0,.8]:
            d=min_distance(cost,pen,3)
            for a in [.25,.5,.75]:
                k=(1-a)*base + a*np.exp(-d/bw)
                try:
                    add(f'dtw{wh} p{pen} a{a}',k)
                except np.linalg.LinAlgError as exc:
                    print('indefinite',type(exc),flush=True)
    (HERE/'temporal.json').write_text(json.dumps(entries,indent=2)+'\n')


if __name__=='__main__':
    run()
