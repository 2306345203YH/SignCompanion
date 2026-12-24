"""Hold one signer out of all training templates, including augmented ones."""
from joints import HERE, WORK, OUT, SIGNERS, G, IDS, np, tr
from scipy.spatial.distance import cdist
from scipy.linalg import cho_factor, cho_solve
import json


def evaluate():
    table=np.load(OUT/'table.npz')
    bg=np.load(WORK/'background033.npz')
    assert np.array_equal(np.unique(bg['who']),list(SIGNERS))
    assert np.array_equal(np.unique(table['p']),list(SIGNERS))
    x=np.concatenate((table['x'],bg['x']))
    p=np.r_[table['p'],bg['who']]
    f=np.r_[table['frames'],bg['frames']]
    tag=np.concatenate((table['tag'],np.repeat('background',len(bg['x']))))
    y=np.r_[table['y'],np.repeat(-1,len(bg['x']))]
    single=y<G
    single&=y>=0
    labels=len(IDS)
    targets=np.eye(labels+1)[np.minimum(y,labels),:labels]
    aug=np.isin(tag,['cut10','cut01','cut11','cut21','cut12','cut22','near','peak','longA','longB'])
    candidates=np.flatnonzero((tag=='base')|(y==G))
    scale=np.load(tr.HERE/'feature_scales.npy').ravel()
    weighted=x*scale
    K=np.exp(-cdist(weighted,weighted[candidates],'cityblock')/120)
    D=cdist(x,x[candidates],'cityblock')
    assert np.array_equal(candidates[:sum(tag=='base')],np.flatnonzero(tag=='base'))
    methods=['base','cut10','cut01','cut11','cut21','cut12','cut22','near','peak',
             'cut11+near','cut11+peak','cut11+cut22','cut10+cut01+cut11','cut10+cut01+near',
             'cut11+cut21+cut12','cut11+near+peak','longA','longB','longA+longB',
             'cut11+longA','cut11+longB','peak+longA','peak+longB','cut10+cut01+peak',
             'cut10+cut01+cut22','cut10+cut01+longA','cut10+cut01+longB']
    tags=np.unique(tag[aug])
    options={key:(key,.01) for key in methods}
    extra=['peakA','peakB','before','after','flat','keepA','keepB','pause','delayA','delayB']
    for name in extra:
        for addition in ['','+cut01+cut10','+peak','+near']:
            options[name+addition]=(name+addition,.01)
    for condition in ['tight','loose','active','even','long']:
        for method in ['peak','near','cut11','cut22','peak+cut11']:
            options[method+'#'+condition]=(method,.01)
    from joints import part
    meta=[]
    for who in SIGNERS:
        a,u=part(who,'1925')
        b,v=part(who,'2092')
        i,j=u[:,1].argmin(),v[:,1].argmin()
        length=(i+1,len(b)-j)
        meta.append((np.linalg.norm(u[i]-v[j]),abs(length[0]-length[1]),min(length)))
    gap,delta,shorter=np.array(meta).T
    for key in ['cut22','peak','near','cut11','cut11+peak','longA','longB','cut10+cut01+near']:
        for ridge in [.1,.25,.5,1.,2.]:
            options[f'{key}@{ridge}']=(key,ridge)
    pred={k:np.empty((len(x),labels)) for k in options}
    near={k:np.empty(len(x)) for k in options}
    for signer in SIGNERS:
        test=np.flatnonzero(p==signer)
        train=np.flatnonzero((p[candidates]!=signer)&(tag[candidates]=='base'))
        bonus=np.flatnonzero((p[candidates]!=signer)&(tag[candidates]!='base'))
        t=candidates[train]
        b=candidates[bonus]
        A=K[np.ix_(t,train)]
        A.flat[::len(t)+1]+=.01
        factor=cho_factor(A)
        B=K[np.ix_(t,bonus)]
        inv=cho_solve(factor,B)
        coef=cho_solve(factor,targets[t])
        mat=K[np.ix_(b,bonus)]-B.T@inv
        mat.flat[::len(b)+1]+=.01
        residual=targets[b]-B.T@coef
        base=K[np.ix_(test,train)]@coef
        update=K[np.ix_(test,bonus)]-K[np.ix_(test,train)]@inv
        d=D[np.ix_(test,train)].min(1)
        for key,(method,ridge) in options.items():
            if key=='base':
                pred[key][test]=base
                near[key][test]=d
                continue
            select=np.isin(tag[b],method.split('+'))
            if '#' in key:
                quality={'tight':gap[p[b]-1]<.10,'loose':gap[p[b]-1]>=.10,
                    'active':f[b]>=4,'even':delta[p[b]-1]<=1,'long':shorter[p[b]-1]>=3}
                select&=quality[key.split('#')[1]]
            choice=np.flatnonzero(select)
            cov=mat[np.ix_(choice,choice)]
            cov.flat[::len(cov)+1]+=ridge-.01
            refit=cho_solve(cho_factor(cov),residual[choice])
            pred[key][test]=base+update[:,choice]@refit
            near[key][test]=np.minimum(d,D[np.ix_(test,bonus[choice])].min(1))
    reports={}
    _,unique=np.unique(x[aug],axis=0,return_index=True)
    distinct=np.zeros(len(x),bool)
    distinct[np.flatnonzero(aug)[unique]]=True
    for key,(method,ridge) in options.items():
        s,r=np.sort(pred[key],axis=1)[:,[-1,-2]].T
        winner=pred[key].argmax(1)
        ok=(s>=.21)&(s-r>=.07)&(near[key]<=55)&(f>=2)&(s-.5*r>=.32)
        hit=winner==y
        def n(mask):return int((ok&mask).sum())
        def recap(mask):return [n(mask&hit),n(mask&~hit),n(mask&(winner==G))]
        augs={t:n((tag==t)&hit) for t in tags}
        held=~np.isin(tag,method.split('+'))&aug
        row=dict(top1=int((single&hit).sum()),single=recap(single),negative=n(y>G),background=n(tag=='background'),
                 distinct=[n(distinct&hit),int(distinct.sum())],
                 false_greeting=n((y!=G)&(winner==G)),normal=n((tag=='base')&(y==G)&hit),
                 joined=n(aug&hit),joined_wrong=n(aug&~hit),new_forms=[n(held&hit),int(held.sum())],
                 extras=n(np.isin(tag,extra)&hit),
                 variants=augs,single_words={t:recap(y==IDS.index(t)) for t in ['1925','2092']},
                 by_signer=[n(aug&hit&(p==q)) for q in SIGNERS],
                 control={t:[n(tag==t),n((tag==t)&(winner==G))] for t in ['reverse','sameA','sameB']})
        if key=='base':
            original=ok.copy()
            base_winner=winner.copy()
        row['changes']={t:[n(mask&~original),int((mask&original&~ok).sum()),n(mask&original&(winner!=base_winner))]
                        for t,mask in [('single',single),('background',tag=='background')]}
        reports[key]=row
        if row['normal']==8 and row['joined']>=40:
            print(key,row['single'],row['negative'],row['background'],row['false_greeting'],row['normal'],row['joined'],row['extras'],row['joined_wrong'],list(augs.values()),flush=True)
    (HERE/'report.json').write_text(json.dumps(reports,indent=2)+'\n')
    keep=['base','delayA+peak']
    np.savez(OUT/'pred.npz',**{k:pred[k] for k in keep},**{k+'_d':near[k] for k in keep})


if __name__=='__main__':evaluate()
