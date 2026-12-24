"""Validate simple fit-independent rules and leave-one-signer performance."""
from neighbors import HERE, IDS, np, json, masks, counts


def compare(d,z):
    m=masks(d)
    s,r=z['s'],z['r']
    eligible=(s>=.21)&(s-r>=.07)&(d['frames']>=2)&(np.minimum(d['rawpos'][:,0],d['rawother'][:,0])<=55)
    result=[]
    for key,runner,alpha,cutoff in [('baseline',.5,0,.32), ('rawinnorm3',.75,.2,.017), ('raw3_relativeMin',.5,.25,0),
                                    ('raw3_relativeMin',.5,.25,.005),('raw3_relativeMin',.5,.25,.01),
                                    ('raw5_relativeMin',.75,.3,-.125),('weighted5_pair',1.,.3,-.1)]:
        rule=s-r*runner if key=='baseline' else s-r*runner-z[key]*alpha
        ok=eligible&(rule>=cutoff)
        row=counts(m,ok)
        row.update(key=key,runner=runner,alpha=alpha,cutoff=cutoff)
        row['by_signer'] = {int(p):counts(m,ok&(d['who']==p)) for p in np.unique(d['who'])}
        row['by_word']={word:counts(m,ok&(d['truth']==IDS.index(word))) for word in ['1925','2092','1325','5742','4046','5094']}
        assert row['wrong']<=5 and row['unknown']<=141 and row['negative']<=1 and row['greeting']==8
        result.append(row)
        print(key,cutoff,row['correct'],row['wrong'],row['unknown'],row['negative'],row['greeting'])
    return result


if __name__=='__main__':
    d=dict(np.load(HERE/'display.npz'))
    z=dict(np.load(HERE/'features.npz'))
    (HERE/'decision.json').write_text(json.dumps(compare(d,z),indent=2)+'\n')
