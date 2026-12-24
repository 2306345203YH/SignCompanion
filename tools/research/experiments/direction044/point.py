"""Cross-signer pointing discrimination, using only the 16 developer pairs from the 2 sources."""
from pathlib import Path
from hashlib import sha256
import json,sys
import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
sys.path.insert(0,str(HERE.parent/'sequence042'))
from pairs import source,PEOPLE


def features(video,aspect):
    v=video[video[:,133]>0]
    body=v[:,130:].reshape(-1,33,4)[:,:,:3].copy()
    fingers=v[:,:130].reshape(-1,2,65)
    body[:,:,::2]*=aspect
    shoulders=body[:,[11,12]]
    scale=np.linalg.norm(shoulders[:,0,:2]-shoulders[:,1,:2],axis=1).mean()
    center=shoulders.mean(axis=(0,1))
    wrist=(body[:,16]-center)/scale
    elbow=(body[:,14]-center)/scale
    frames=np.flatnonzero(wrist[:,1]<.82)
    start,end=frames[0],frames[-1]
    peak=frames[wrist[frames,1].argmin()]
    # Trace the arm at eight deterministic times in shoulder units, without counting clip duration.
    def curve(joint):
        return np.asarray([np.interp(np.linspace(start,end,8),np.arange(len(joint)),c) for c in joint.T])
    arm=np.stack([curve(wrist),curve(elbow)])
    arm[:,2]*=.175
    # Admit a detection only if nearest to the expected wrist, with the app's 0.62 cutoff.
    vectors=[]
    for t in frames:
        data=fingers[t,fingers[t,:,1]>0,2:].reshape(-1,21,3).copy()
        if not len(data): continue
        data[:,:,::2]*=aspect
        ds=np.linalg.norm(data[:,0,:2]-body[t,16,:2],axis=1)
        if min(ds)>=.62*scale: continue
        hand=data[np.argmin(ds)]
        direction=hand[8]-hand[5]
        direction/=np.linalg.norm(direction)
        ratios=[np.linalg.norm(f[0]-f[-1])/np.linalg.norm(np.diff(f,axis=0),axis=1).sum()
                for f in hand[1:].reshape(5,4,3)]
        vectors.append(np.r_[direction,ratios])
    assert vectors
    hand=np.median(np.stack(vectors),axis=0)
    height=wrist[frames,1]
    # A repeated point has two excursions separated by a return. Record the deepest return.
    depth=max(min(z-height[:j+1].min(),z-height[j:].min()) for j,z in enumerate(height))
    state=dict(n=len(frames),measured=len(vectors),x=float(wrist[peak,0]),depth=float(depth))
    return dict(position=(wrist[peak,:2]),arm=arm.ravel(),motion=np.diff(arm,axis=-1).ravel(),
                finger=hand[:3],shape=hand[3:],combined=np.r_[arm.ravel()/6,hand/3]),state


def analyze():
    f=[];people=[];truth=[];points=[]
    digest=sha256()
    for p in PEOPLE:
        for k in ('1925','5742','005','239'):
            v=source(p,k,False) if len(k)==4 else np.load(ROOT/f'.work/score040/points/{p:02}-{k}.npy')
            digest.update(v.astype('<f4').tobytes())
            x,s=features(v,1 if len(k)==4 else .75)
            f.append(x)
            truth.append(k in ('1925','005'))
            people.append(p)
            points.append(dict(person=p,code=k,**s))
    labels=np.array(truth)
    who=np.array(people)
    out={}
    for name in f[0]:
        vec=np.stack([x[name] for x in f])
        distances=np.linalg.norm(vec[None,:,:]-vec[:,None,:],axis=2)
        distances[who[:,None]==who[None,:]]=np.inf
        choice=labels[np.argsort(distances,axis=1)[:,:3]].sum(axis=1)>=2
        counts={}
        for data,mask in [('front',np.arange(len(who))%4<2),('robust',np.arange(len(who))%4>=2)]:
            counts[data]=[int(sum(mask&y&(choice==labels))) for y in (labels,~labels)]
        counts['total']=int(sum(choice==labels))
        counts['you_as_there']=int(sum(~choice&labels))
        out[name]=counts
        for record,y in zip(points,choice):
            record[name]='1925' if y else '5742'
    return dict(source=digest.hexdigest(),tests=out,rows=points)


if __name__=='__main__':
    report=analyze()
    print(report['tests'])
    path=HERE/'point.json'
    if path.exists(): assert json.loads(path.read_bytes())==report
    else: path.write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')

