"""Combine local radius and model-level evidence. All parameters are development choices."""
from neighbors import HERE, np, json, counts, masks


def sweep():
    d=dict(np.load(HERE/'display.npz'))
    z=dict(np.load(HERE/'features.npz'))
    m=masks(d)
    a,b=z['s'],z['r']
    base=(a>=.21)&(a-b>=.07)&(d['frames']>=2)&(np.minimum(d['rawpos'][:,0],d['rawother'][:,0])<=55)
    eligible={key:np.flatnonzero(flag&base) for key,flag in m.items()}
    pos,neg,ood,anti,sim=[eligible[key] for key in ['correct','wrong','unknown','negative','greeting']]
    stats=[]
    primary={'raw3_relativeMin':z['raw3_relativeMin'],'raw5_relativeMin':z['raw5_relativeMin'],
             'weighted5_pair':z['weighted5_pair'],'weighted3_relativeMin':z['weighted3_relativeMin']}
    for key,u in primary.items():
        for other in ['raw3_relativeMin','weighted3_relativeMin','raw5_relativeMin','weighted5_relativeMin',
                      'weighted3_pair','raw3_pair','weighted5_pair','raw5_pair','rawclassgap','weightedclassgap',
                      'radius','power','l2','total','third','rawradius','raw3_relativeAvg','raw3_ratioAvg']:
            if key==other: continue
            for runner in [.25,.5,.75,1.]:
                for alpha in [.1,.2,.3,.4]:
                    v=a-runner*b-alpha*u
                    for beta in [-.3,-.2,-.1,-.05,.05,.1,.2,.3]:
                        s=v+beta*z[other]
                        limit=max(np.partition(s[neg],-6)[-6],np.partition(s[ood],-142)[-142],np.partition(s[anti],-2)[-2])
                        cut=np.ceil((limit+1.e-8)*1000)/1000
                        if s[sim].min()<cut: continue
                        correct=int((s[pos]>=cut).sum())
                        if correct<1200: continue
                        row=counts(m,base&(s>=cut))
                        row.update(main=key,other=other,alpha=alpha,beta=beta,runner=runner,cut=float(cut))
                        stats.append(row)
    stats.sort(key=lambda row:(-row['correct'],row['wrong'],row['unknown']))
    best=[]
    for row in stats:
        if not any(r['other']==row['other'] for r in best):
            best.append(row)
    print(*best[:8],sep='\n')
    (HERE/'blend.json').write_text(json.dumps(best,indent=2)+'\n')


if __name__=='__main__':sweep()
