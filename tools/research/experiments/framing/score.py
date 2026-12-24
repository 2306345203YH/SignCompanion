"""Replay real detections through signer-held-out versions of the current C# model."""
from collect import CACHE, ZOOMS, WORDS, OTHER, HERE, np
import json
from hashlib import sha256
import train_recognizer as tr


def measure(people, source, target):
    labels=np.array(WORDS+OTHER)
    summary=[]
    for z,size in enumerate(ZOOMS):
        data=np.concatenate([source[p][z] for p in people])
        known=np.tile(np.isin(labels,WORDS),len(people))
        accepted=data['accepted']
        hits=data['top'][:,0].astype('U4')==np.tile(labels,len(people))
        rows=[np.load(CACHE/f'{p}-{k}.npy')[z] for p in people for k in labels]
        widths=[]
        for r in rows:
            q=r[:,130:].reshape(-1,33,4)
            widths.append(np.median(np.linalg.norm((q[:,11,:2]-q[:,12,:2])*[1,1/.75],axis=1)))
        def count(mask): return int((mask&known).sum())
        summary.append(dict(width=size,shoulder_fraction=round(float(np.median(widths)),3),
            total=int(sum(known)),top1=count(hits),correct=count(accepted&hits),wrong=count(accepted&~hits),
            retries=count(~accepted),outside=int(sum(~known)),false_accepts=int(sum(~known&accepted)),
            no_features=count(data['top'][:,0]==b'----'),
            detected_hand_frames=sum(int((r[:,1]>0).sum()) for r in rows),frames=sum(map(len,rows))))
    print(summary,flush=True)
    target['results']=summary


def run():
    scales=np.load(tr.HERE/'feature_scales.npy').ravel()
    persons=list(range(1,9))
    x,y,who,d=tr.table(persons,scales)
    outputs={}
    results=dict(words=WORDS,outside=OTHER,persons=persons,
        source=sha256((tr.ROOT/'unity/Assets/Scripts/SignRecognizer.cs').read_bytes()).hexdigest(),
        trainer=sha256((tr.HERE/'train_recognizer.py').read_bytes()).hexdigest())
    for person in persons:
        train=np.flatnonzero(who!=person)
        model=CACHE/'fold.bytes'
        tr.save_model(x[train],y[train],model,d[np.ix_(train,train)],scales)
        records=[np.load(CACHE/f'{person}-{k}.npy') for k in WORDS+OTHER]
        videos=[v[z] for z in range(len(ZOOMS)) for v in records]
        scores=tr.replay(videos,model,aspect=.75)
        too_short=[(np.min(v[:,[177,181]],axis=1)>=.5).sum()<8 for v in videos]
        scores['accepted'][too_short]=False
        outputs[person]=scores.reshape(len(ZOOMS),-1)
    measure(persons,outputs,results)
    (HERE/'development.json').write_text(json.dumps(results,indent=2)+'\n')


if __name__=='__main__': run()
