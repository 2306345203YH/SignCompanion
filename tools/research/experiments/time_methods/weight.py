"""Learn mobile-compatible scales for temporal groups. Simulate subject holdout when fitting.
Source inspiration: github.com/gallantlab/himalaya/tree/main/himalaya/kernel_ridge
"""
from pathlib import Path
import sys
import json
HERE=Path(__file__).resolve().parent
sys.dont_write_bytecode=True
sys.path.insert(0,str(HERE.parent))
from compare import np, REAL, CLASS_COUNT
from scipy.linalg import solve
from scipy.spatial.distance import pdist, squareform
from scipy.special import softmax
from scipy.optimize import minimize


def groups():
    # Share left/right, x/y. Keep distal motion, relative hand distance and z separate.
    hand = np.empty(74,dtype=int)
    pose = np.array([0,0,1,0,0,1, 2,2,3,2,2,3, 4,4,4,4,
                     5,5,5,5,5,5,5,5,5,5,5,5, 6,6])
    hand[:12]=8
    hand[12:24]=9
    hand[24:60]=10
    hand[2:60:3]=11
    hand[60:]=np.array([12,13]+[12,13,14]*4)
    pose=pose[None,:]+np.array([0,15,15,30,30,15,15,0])[:,None]
    hand=hand[None,:]+np.array([0,15,15,30,30,15,15,0])[:,None]
    return np.hstack((pose,hand,hand)).ravel()


def folds(k,targets,labels,who,temperature):
    inv=solve(k,np.eye(len(k)),assume_a='pos',overwrite_a=True)
    beta=inv @ targets
    residual = np.empty_like(beta)
    batches=[]
    for p in np.unique(who):
        ix=np.flatnonzero(who==p)
        block=inv[np.ix_(ix,ix)]
        residual[ix]=solve(block,beta[ix],assume_a='pos')
        batches.append((ix,block))
    predicted=targets-residual
    pos=labels<REAL
    score=predicted[pos]*temperature
    prob=softmax(score,axis=1)
    loss=-np.log(prob[np.arange(sum(pos)),labels[pos]]).mean()
    g=np.zeros_like(predicted)
    g[pos]=(prob-targets[pos])*(temperature/sum(pos))
    r=np.zeros_like(predicted)
    grad=np.empty_like(inv)
    for ix,block in batches:
        r[ix]=solve(block,g[ix],assume_a='pos')
        grad[ix]=r[ix]@(-residual[ix].T@inv[ix])
    return loss, predicted, inv @ (grad + r@beta.T)


def run():
    from temporal import data, metrics
    x,y,p,frames=data()
    g=groups()
    mapping=np.unique(g)
    original=np.where(mapping%15>7,.5,1.)
    d=np.stack([pdist(x.reshape(len(x),-1)[:,g==ix],metric='cityblock') for ix in mapping])
    nearest=np.where(p[:,None]==p,np.inf,squareform(d.sum(0))).min(1)
    targets=np.eye(CLASS_COUNT+1)[np.minimum(y,CLASS_COUNT),:CLASS_COUNT]
    tri=np.triu_indices(len(x),k=1)
    results=[]
    reg=float(sys.argv[1]) if len(sys.argv)>1 else .001
    temp=float(sys.argv[2]) if len(sys.argv)>2 else 22
    def opt(v):
        scales=np.exp(v)*original
        k=squareform(np.exp(-(scales@d)/210))
        np.fill_diagonal(k,1.01)
        loss,pred,grad=folds(k.copy(),targets,y,p,temp)
        grad+=grad.T.copy()
        dv=-(d@(grad[tri]*k[tri]))*scales/210
        stats=metrics(pred,y,frames,nearest)
        results.append(dict(scales=scales.tolist(),loss=float(loss),**stats))
        print(len(results),round(loss,4),stats,flush=True)
        return loss+.5*reg*(v@v),dv+reg*v
    start=np.zeros(len(d))
    if 'check' in sys.argv:
        delta=np.random.default_rng(2).normal(size=len(d))
        _,grad=opt(start)
        h=.0001
        diff=(opt(start+h*delta)[0]-opt(start-h*delta)[0])/(2*h)
        assert abs(diff-grad@delta)<1.e-6,(diff,grad@delta)
    sol=minimize(opt,start,method='L-BFGS-B',jac=True,options={'maxiter':18})
    scales=np.exp(sol.x)*original
    print(mapping,scales,flush=True)
    (HERE/f'weights-{reg:g}-{temp:g}.json').write_text(json.dumps(dict(groups=mapping.tolist(),history=results),indent=2)+'\n')


if __name__=='__main__':
    run()
