"""Validate a fresh CSL3 fit per fold and run the app's Replay.dll on developer clips."""
from joints import HERE, WORK, SIGNERS, G, IDS, EXCLUSIONS, np, tr, variants
import json

OUT=WORK/'join043'


def run():
    tr.RUNTIME=OUT/'runtime'/'bin'/'Replay'/'release'/'Replay.dll'
    scale=np.load(tr.HERE/'feature_scales.npy').ravel()
    x,y,p,d=tr.table(list(SIGNERS),scale)
    assert np.array_equal(np.unique(p),list(SIGNERS))
    codes=IDS+EXCLUSIONS
    other=(tr.HERE/'background_033.txt').read_text().split()
    assert len(set(other))==200 and not set(codes)&set(other)
    reports=[]
    joined=['cut10','cut01','cut11','cut21','cut12','cut22','near','peak','longA','longB']
    for signer in SIGNERS:
        train=np.flatnonzero(p!=signer)
        target=OUT/'verify.bytes'
        tr.save_model(x[train],y[train],target,d[np.ix_(train,train)],scale)
        pairs=dict(variants(signer))
        for code in ['1925','2092']:
            a=tr.clip(signer,code,'upper_hands')
            wrists=a[:,130:].reshape(-1,33,4)[:,[15,16],1]
            use_frames=np.flatnonzero(wrists.min(1)<.72)
            a=a[max(0,use_frames[0]-1):use_frames[-1]+2]
            i=a[:,130:].reshape(-1,33,4)[:,[15,16],1].min(1).argmin()
            if code=='1925':
                first=a[:i+1]
            else:
                assert np.array_equal(pairs['delayA'],np.concatenate((first,a)))
                assert np.array_equal(pairs['peak'],np.concatenate((first,a[i:])))
        videos=[tr.clip(signer,k,'upper_hands') for k in codes+other]
        videos.extend(pairs.values())
        truth=np.array(codes+other+['9001']*len(pairs))
        keys=np.array(['single']*G+['normal']+['negative']*len(EXCLUSIONS)+['background']*len(other)+list(pairs))
        videos.append(tr.month_contrast(signer))
        truth=np.append(truth,'5400')
        keys=np.append(keys,'month')
        pred=tr.replay(videos,target)
        ok=pred['accepted']
        top=pred['top'][:,0].astype('U4')
        hit=top==truth
        compare=pred['compare']
        support=(pred['top'][:,:2].astype('U4')==truth[:,None]).any(1)
        assert not np.any(compare & ok)
        is_aug=np.isin(keys,joined)
        def n(mask):return int((ok&mask).sum())
        row=dict(person=signer,december_wrong=n(keys=='month'),january=n(hit&(truth=='3556')),normal=n(hit&(keys=='normal')),joined=n(hit&is_aug),join_wrong=n(~hit&is_aug),
                 single=n(hit&(keys=='single')),wrong=n(~hit&(keys=='single')),negative=n(keys=='negative'),
                 offered=int(sum(compare&(keys=='single'))),includes_target=int(sum(compare&support&(keys=='single'))),
                 background_options=int(sum(compare&(keys=='background'))),
                 background=n(keys=='background'),false_greeting=n((top=='9001')&((truth!='9001')|np.isin(keys,['sameA','sameB','reverse']))))
        print(row,flush=True)
        reports.append(row)
    sums={k:sum(row[k] for row in reports) for k in reports[0] if k!='person'}
    print(sums)
    assert sums==dict(december_wrong=0,january=6,normal=8,joined=64,join_wrong=0,single=1242,wrong=3,
                      negative=0,offered=160,includes_target=157,background_options=45,
                      background=43,false_greeting=0)
    (HERE/'verify_043.json').write_text(json.dumps(dict(totals=sums,folds=reports),indent=2)+'\n')


if __name__=='__main__':run()
