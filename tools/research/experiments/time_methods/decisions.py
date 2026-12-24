"""Exact tradeoffs at candidate cutoffs. See upper.py to generate scores."""
from upper import HERE, np, properties, json, IDS, REAL


def report(width):
    dd=np.load(HERE/f'upper_{width}.npz')
    k,n=[{key[1:]:dd[key] for key in dd if key.startswith(tag)} for tag in ['k','n']]
    y=k['y']
    real=y<REAL
    hit=k['s'].argmax(1)==y
    joined={i:np.concatenate((k[i],n[i])) for i in k}
    s,r,e,z,eligible=properties(joined)
    entries=[]
    for t in [.5,.6,.7,.8]:
        v=s-r*t
        for cutoff in np.arange(215,346,1)/1000:
            mask=(v>=cutoff)&eligible
            ok=mask[:len(y)]
            known=int(sum(ok&real&hit))
            bad=int(sum(ok&real&~hit))
            novel=int(sum(mask[len(y):]))
            greet=int(sum(ok&(y==REAL)&hit))
            neg=int(sum(ok&(y>REAL)))
            if known<1070 or bad>8 or novel>170 or greet<8 or neg>2: continue
            short=[int(sum(ok&(y==IDS.index(i))&hit)) for i in ['1925','2092','1325','5742','4046','5094']]
            entries.append([known,bad,novel,neg,width,t,round(float(cutoff),3),short])
    return entries


if __name__=='__main__':
    pool=[row for w in [120,210,400,75] for row in report(w)]
    for width in [120,210,400]:
        for limit in [2,3,4,5,6]:
            rows=[r for r in pool if r[4]==width and r[1]<=limit and r[2]<=145]
            if rows: print(max(rows))
    print([r for r in pool if r[4]==120 and r[5]==.5 and r[6] in [.312,.315,.32,.325,.33]])
    (HERE/'decisions.json').write_text(json.dumps(sorted(pool,reverse=True))+'\n')
