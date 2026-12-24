"""Check confusion with time-of-day greetings by holding out each development signer."""
import json
from joints import HERE, WORK, IDS, SIGNERS, G, tr, np, variants
from scipy.spatial.distance import cdist

OUT=WORK/'join043'
TIMES = {'早上好':'9002','下午好':'9003','晚上好':'9004'}
CHANGES = ['cut10','cut01','cut11','cut21','cut12','cut22','near','peak','longA','longB']


def concatenate(person, codes):
    parts = []
    for code in codes:
        v = tr.clip(person, code, 'upper_hands')
        wrists = v[:,130:].reshape(-1,33,4)[:,[15,16],1]
        active = np.flatnonzero(wrists.min(axis=1)<.72)
        if len(active): v = v[max(0,active[0]-1):active[-1]+2]
        parts.append(v)
    return np.concatenate(parts)


def run():
    catalog=json.loads((tr.ROOT/'content/sign_catalog_300.json').read_text('utf8'))['records']
    rows=[r for r in catalog if r['kind']=='sequence' and r['clips']!=['1925','2092']
          and set(r['clips'])<=tr.SOURCE_IDS]
    assert len(rows)==22 and set(TIMES)<={r['term'] for r in rows}
    # Use a process-local label table for the separate trial. Never rewrite the APK model.
    standard=IDS.copy()
    trial=standard+list(TIMES.values())
    tr.RUNTIME=OUT/'runtime'/'bin'/'Replay'/'release'/'Replay.dll'
    scale=np.load(tr.HERE/'feature_scales.npy').ravel()
    x,y,p,base=tr.table(list(SIGNERS),scale)
    assert np.array_equal(np.unique(p),list(SIGNERS))
    data=[]
    for signer in SIGNERS:
        pairs=dict(variants(signer))
        videos=[tr.clip(signer,'9001','upper_hands')]+[pairs[k] for k in CHANGES]
        videos.extend(concatenate(signer,r['clips']) for r in rows)
        data.append(videos)
    time_idx=[1+len(CHANGES)+i for i,r in enumerate(rows) if r['term'] in TIMES]
    features=tr.replay([videos[i] for videos in data for i in time_idx])
    assert all(v is not None for v in features)
    z=np.vstack((x,features))
    labels=np.r_[np.where((y>G)&(y<tr.ROBUST),len(trial),y),
                 np.tile([trial.index(TIMES[r['term']]) for r in rows if r['term'] in TIMES],len(SIGNERS))]
    people=np.r_[p,np.repeat(list(SIGNERS),len(TIMES))]
    extra=cdist(z[len(x):]*scale,z*scale,'cityblock')
    d=np.block([[base,extra[:,:len(x)].T],[extra[:,:len(x)],extra[:,len(x):]]])
    report={}
    target=OUT/'trial_phrases.bytes'
    for name,ids in [('baseline',standard),('separate',trial)]:
        tr.IDS=ids
        results=[]
        for signer,videos in zip(SIGNERS,data,strict=True):
            keep=np.flatnonzero((people!=signer)&(np.arange(len(z))<(len(x) if name=='baseline' else len(z))))
            tr.save_model(z[keep],labels[keep],target,d[np.ix_(keep,keep)],scale)
            guesses=tr.replay(videos,target)
            pred=[r['top'][0].decode() if r['accepted'] else None for r in guesses]
            results.append(dict(person=signer,original=pred[0],variants=pred[1:1+len(CHANGES)],
                                phrases=dict(zip([r['term'] for r in rows],pred[1+len(CHANGES):],strict=True))))
        summary=dict(original=sum(r['original']=='9001' for r in results),
                     changes=sum(r['variants'].count('9001') for r in results),
                     times_correct=sum(r['phrases'][t]==k for r in results for t,k in TIMES.items()),
                     times_wrong=sum(r['phrases'][t] not in (None,k) for r in results for t,k in TIMES.items()),
                     others_accepted=sum(a is not None for r in results for t,a in r['phrases'].items() if t not in TIMES))
        report[name]=dict(summary=summary,folds=results)
        print(name,summary,flush=True)
    tr.IDS=standard
    (HERE/'phrases_043.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf8')


if __name__=='__main__': run()
