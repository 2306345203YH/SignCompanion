"""Check a frozen development configuration against held-out classes, 1–8 only."""
from compact import HERE, np, data, metrics, CLASS_COUNT, REAL, make_weights, dist, json
from novelty import folds
from temporal import IDS


def run():
    x,y,p,frames=data()
    w=make_weights()
    base=dist(x*w)
    # Divide weights by two for a sensible range of the distance check.
    closest=np.where(p[:,None]==p,np.inf,base).min(1)/2
    entries=[]
    for width in [210,400]:
        known, novel, other=folds(base,width,y,p)
        scores=np.zeros((len(x),CLASS_COUNT))
        scores[y<REAL]=known[0]
        scores[y>=REAL]=other[0]
        for limit in [.275,.285,.295,.305,.315,.325,.335]:
            s=np.sort(novel[0],axis=1)
            ok=(s[:,-1]-.5*s[:,-2]>=limit)&(s[:,-1]-s[:,-2]>=.07)&(novel[1]<=110)&(frames[y<REAL]>=2)
            stats=metrics(scores,y,frames,closest,limit)
            stats.update(width=width/2,cutoff=limit,unknown=int(sum(ok)))
            entries.append(stats)
            print(stats,flush=True)
        for code in ['1925','2092','1325','9001','5094','5742']:
            mask=y==IDS.index(code)
            print(code,[(IDS[i],round(float(v),2),int(n)) for i,v,n in zip(scores[mask].argmax(1),scores[mask].max(1),frames[mask])],flush=True)
    (HERE/'validate.json').write_text(json.dumps(entries,indent=2)+'\n')


if __name__=='__main__':
    run()
