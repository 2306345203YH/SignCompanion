"""Development calibration. Only the frozen 1–8 cache and its existing classifier."""
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
sys.dont_write_bytecode=True
from compare import IDS, CLASS_COUNT, REAL, np, json, distances, SIGNERS

def collect():
    a=np.load('.work/upper_dev.npz')
    x,y,p,f=[a[k] for k in ('x','y','p','frames')]
    assert tuple(np.unique(p))==tuple(SIGNERS)
    real=y<REAL
    raw=distances(x)
    scale=np.load('.work/upper_weights.npy')
    weighted=distances(x*scale)
    frozen=np.load(HERE.parent/'time_methods'/'upper_120.npz')
    for tag,mask in [('k',np.ones(len(x),dtype=bool)),('n',real)]:
        assert np.array_equal(frozen[tag+'y'],y[mask]) and np.array_equal(frozen[tag+'f'],f[mask])
    pred=np.concatenate((frozen['ks'],frozen['ns']))
    who=np.concatenate((p,p[real]))
    truth=np.concatenate((y,y[real]))
    frames=np.concatenate((f,f[real]))
    index=np.concatenate((np.arange(len(x)),np.flatnonzero(real)))
    novel=np.arange(len(index))>=len(x)
    winner=pred.argmax(1)
    summary={}
    for name,d in [('raw',raw),('weighted',weighted)]:
        kept=who[:,None]!=p
        omit=(truth[novel,None]%4==y%4)&real
        omit|=(y==REAL)&np.isin(truth[novel,None]%4,[IDS.index(key)%4 for key in ('1925','2092')])
        kept[novel]&=~omit
        scores=np.where(kept,d[index],np.inf)
        pos=(winner[:,None]==y)
        near=np.sort(np.where(pos,scores,np.inf),axis=1)[:,:5]
        other=np.sort(np.where(~pos,scores,np.inf),axis=1)[:,:12]
        if name=='raw':
            assert np.allclose(scores.min(1),np.concatenate((frozen['knear'],frozen['nnear'])))
        else:
            assert np.allclose(near[:,0],np.concatenate((frozen['kclose'],frozen['nclose'])))
        assert np.isfinite(near[:,:2]).all()
        summary[name+'pos']=near
        summary[name+'other']=other
        # Distances and class margins of templates trained on other people.
        for key in ['mean','med','in','out','classgap','radius']:
            summary[name+key]=np.zeros(len(who))
        for sign in SIGNERS:
            for bucket in [-1,0,1,2,3]:
                select=np.flatnonzero((sign==who)&((truth%4==bucket)&novel if bucket>=0 else ~novel))
                allow=kept[select[0]]
                assert np.all(kept[select]==allow)
                intra=np.where((y[:,None]==y)&allow&(p[:,None]!=p),d,np.nan)
                inter=np.where((y[:,None]!=y)&allow,d,np.inf)
                target=np.where(pos[select],scores[select],np.inf)
                nearest=target.argmin(1)
                summary[name+'in'][select]=np.nanmin(intra[nearest],axis=1)
                summary[name+'out'][select]=inter[nearest].min(1)
                valid=(y==winner[select,None])&allow
                i=np.nan_to_num(intra,nan=0).sum(1)
                cnt=np.isfinite(intra).sum(1)
                summary[name+'mean'][select]=(i*valid).sum(1)/(cnt*valid).sum(1)
                summary[name+'med'][select]=np.nanmedian(intra[nearest],axis=1)
                summary[name+'classgap'][select]=(inter.min(1)*valid).sum(1)/valid.sum(1)
                radius=np.where(np.isnan(intra),np.inf,intra).min(1)
                summary[name+'radius'][select]=np.where(valid,radius,0).sum(1)/valid.sum(1)
    summary.update(pred=pred,truth=truth,who=who,novel=novel,frames=frames)
    np.savez(HERE/'display.npz',**summary)
    return summary


def features(d):
    pred=d['pred']
    rank=np.sort(pred,axis=1)
    a,b,c=rank[:,-1],rank[:,-2],rank[:,-3]
    m=dict(s=a,r=b,third=c,power=a/np.linalg.norm(pred,axis=1),l2=np.sqrt((pred*pred).sum(1)-a*a),
           total=pred.sum(1),absnorm=np.abs(pred).sum(1),radius=np.sort(pred,axis=1)[:,-8:-1].mean(1))
    for name,weight in [('weighted',60),('raw',30)]:
        pos=d[name+'pos']
        neg=d[name+'other']
        positive=pos[:,0]
        negative=neg[:,0]
        for k in [1,2,3]:
            p=np.where(np.isfinite(pos[:,:k]),pos[:,:k],0).sum(1)/np.isfinite(pos[:,:k]).sum(1)
            n=neg[:,:k].mean(1)
            m[name+f'gap{k}']=(n-p)/weight
            m[name+f'ratio{k}']=n/p-1
            m[name+f'pos{k}']=p/weight
            m[name+f'neg{k}']=n/weight
            m[name+f'support{k}']=np.sum(pos[:,:3]<=neg[:,k-1,None],axis=1)
        m[name+'margin']=np.log(negative/positive)
        m[name+'scale']=(negative-positive)/(negative+positive)
        m[name+'agree']=(positive<=negative).astype(float)
        m[name+'density']=neg[:,7]/weight
        m[name+'local']=neg[:,7]/positive
        for key in ['mean','med','in','out','classgap','radius']:
            v=d[name+key]
            m[name+key]=v/weight
            m[name+key+'norm']=positive/v
            m[name+key+'norm3']=p/v
            m[name+key+'cost']=(positive-v)/weight
    assert all(np.isfinite(v).all() for v in m.values())
    return m


def masks(d):
    y,novel=d['truth'],d['novel']
    hit=y==d['pred'].argmax(1)
    pos=(y<REAL)&~novel
    return dict(correct=hit&pos,wrong=~hit&pos,unknown=novel,negative=(y>REAL),greeting=(y==REAL)&hit)


def counts(m,ok): return {k:int((ok&flag).sum()) for k,flag in m.items()}


def threshold(m,rating):
    cutoff=max(np.sort(rating[m[k]])[-v-1] for k,v in [('wrong',5),('unknown',141),('negative',1)])
    return np.ceil((cutoff+1.e-8)*1000)/1000


def run(d):
    z=features(d)
    m=masks(d)
    a,b=z['s'],z['r']
    base=(a>=.21)&(a-b>=.07)&(d['frames']>=2)&(np.minimum(d['rawpos'][:,0],d['rawother'][:,0])<=55)
    raw=counts(m,base&(a-.5*b>=.32))
    print('current',raw,flush=True)
    assert raw==dict(correct=1159,wrong=5,unknown=141,negative=0,greeting=8)
    stats=[]
    for runner in [.25,.4,.5,.6,.75,1.]:
        for key,extra in z.items():
            if key in ('s','r'): continue
            for alpha in [-.3,-.2,-.15,-.1,-.08,-.06,-.04,-.02,-.01,.01,.02,.04,.06,.08,.1,.15,.2,.3]:
                v=a-runner*b+alpha*extra
                score=np.where(base,v,-np.inf)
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
    (HERE/'neighbors.json').write_text(json.dumps(winners,indent=2)+'\n')


if __name__=='__main__': run(collect())
