"""Leave one of the eight development signers out. Run the phone classifier on fresh or cached detections."""
import argparse
import csv
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import importlib.util
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

os.environ['OPENBLAS_NUM_THREADS']='2'
from frames import CACHE, WORDS, OTHER, MODES, HERE, ROOT, TOOL, np

BASE=ROOT/'.work'
PEOPLE=range(1,9)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def build(folder,snapshot):
    src=snapshot/'runtime/SignRecognizer.cs' if snapshot else ROOT/'unity/Assets/Scripts/SignRecognizer.cs'
    entry=snapshot/'runtime/Replay.cs' if snapshot else TOOL/'Replay.cs'
    modules=snapshot if snapshot else TOOL
    for path in [src,entry]:
        shutil.copy(path,folder)
    (folder/'Replay.csproj').write_text('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup>'
        '<TargetFramework>net8.0</TargetFramework><OutputType>Exe</OutputType></PropertyGroup></Project>')
    subprocess.run(['dotnet','build','-c','Release','--nologo'],cwd=folder,check=True)
    spec=importlib.util.spec_from_file_location('private_trainer',modules/'train_recognizer.py')
    trainer=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(trainer)
    trainer.RUNTIME=folder/'bin/Release/net8.0/Replay.dll'
    trainer.WORK=BASE
    trainer.TemporaryDirectory=lambda dir: TemporaryDirectory(dir=folder)
    scale=np.load(modules/'feature_scales.npy').ravel()
    x,y,who,d=trainer.table(PEOPLE,scale)
    expanded=(modules/'experiments/robust/additional045.csv').exists()
    people=[*PEOPLE,9,10] if expanded else list(PEOPLE)
    assert list(np.unique(who))==people
    for signer in PEOPLE:
        fit=np.flatnonzero(who!=signer)
        assert len(np.unique(who[fit]))==len(people)-1
        kwargs={'signers':[p for p in PEOPLE if p!=signer]} if expanded else {}
        trainer.save_model(x[fit],y[fit],folder/f'fold{signer}.bytes',d[np.ix_(fit,fit)],scale,**kwargs)
    paths=[folder/src.name,folder/entry.name,modules/'feature_scales.npy',modules/'train_recognizer.py',
           modules/'labels.txt',modules/'train.txt',modules/'background_033.txt',HERE/'frames.py',Path(__file__)]
    return trainer,{p.name:digest(p) for p in paths}


def shoulders(v,aspect):
    p=v[:,130:].reshape(-1,33,4)
    use=np.minimum(p[:,11,3],p[:,12,3])>=.5
    if use.sum()<2:return None
    points=p[use,11:17,:2]*[aspect,1.]
    pair=points[:,0]-points[:,1]
    width=np.linalg.norm(pair,axis=1).mean()
    if width<.05:return None
    axis=pair.mean(axis=0)
    return points[:,:2].mean((0,1)),width,math.atan2(axis[1],axis[0]),points

def rotate(v,aspect,angle):
    c,s=math.cos(angle),math.sin(angle)
    v=v.copy()
    p=v[:,130:].reshape(-1,33,4)
    h=v[:,:130].reshape(-1,2,65)
    for xy,valid in ((p[:,:,:2],p[:,:,3]>0),(h[:,:,2:].reshape(-1,2,21,3)[:,:,:,:2],h[:,:,1]>0)):
        assert np.shares_memory(v,xy)
        xy[valid]=((xy[valid]-.5)*[aspect,1.])@np.array([[c,s],[-s,c]])/[aspect,1.]+.5
    return v

def level(v,aspect):
    geom=shoulders(v,aspect)
    if geom is None:return v
    angle=geom[2]
    if not 6<=abs(math.degrees(angle))<=25:return v
    return rotate(v,aspect,-angle)

def mirror(v,axis=.5):
    z=v.copy()
    p=z[:,130:].reshape(-1,33,4)
    h=z[:,:130].reshape(-1,2,65)
    assert np.shares_memory(z,p) and np.shares_memory(z,h)
    p[...,0]=np.where(p[:,:,3]>0,2*axis-p[:,:,0],0)
    # Left/right pairs used by SignRecognizer.cs, all 11–32.
    p[:,11:]=p[:,11:].reshape(len(p),11,2,4)[:,:,::-1].reshape(len(p),22,4).copy()
    h[:,:,2::3]=np.where(h[:,:,1:2]>0,2*axis-h[:,:,2::3],0)
    h[:,:,0]=np.where(h[:,:,1]>0,1-h[:,:,0],0)
    return z

def lead(v,aspect):
    a=shoulders(v,aspect)
    if a is None:return 0
    center,width,_,pts=a
    raised=np.min((pts[:,4:6,1]-center[1])/width,axis=0)<.82
    return int(raised[0])-int(raised[1])

def canonical(v,aspect):
    return mirror(v) if lead(v,aspect)==1 else v

def process(v,aspect):
    t=level(v,aspect)
    return dict(raw=v,flipped=mirror(v),canonical=canonical(v,aspect),level=t,both=canonical(t,aspect))

def summarize(rows):
    c=np.array([r['expected'] for r in rows])
    a=np.array([r['result'] for r in rows])
    positive=np.array([r['kind']=='word' for r in rows])
    other=np.array([r['kind']=='outside' for r in rows])
    neg=np.array([r['kind']=='negative' for r in rows])
    hit=(a==c)
    ok=a!=''
    def n(mask):return int(mask.sum())
    return dict(total=n(positive),correct=n(positive&ok&hit),wrong=n(positive&ok&~hit),retry=n(positive&~ok),
                outside=n(other),false_accepts=n(other&ok),known_negatives=n(neg),negative_accepted=n(neg&ok),
                corrected=n(np.array([r['modified'] for r in rows])),words_with_error=[f"{r['signer']}/{r['expected']}>{r['result']}" for r in rows
                              if r['kind']=='word' and r['result'] and r['result']!=r['expected']])

def evaluate(person,inputs,aspect,phone,trainer,folder,explore):
    videos=[];records=[]
    for mode,signer,word,kind,seq in inputs:
        assert signer==person and 1<=person<=8
        active=lead(seq,aspect)
        choices=process(seq,aspect) if explore else {"raw":seq}
        for key,v in choices.items():
            if key=='flipped' and mode not in ['mirror','normal']:continue
            if key=='both' and mode in ['mirror','normal']:continue
            if mode.startswith('raw_') and key in ('both','level'):continue
            videos.append(v)
            records.append(dict(signer=person,expected=word,kind=kind,mode=mode,method=key,lead=active,
                                modified=v is not seq,detected=int(sum(v[:,1]>0))))
    out=trainer.replay(videos,folder/f'fold{person}.bytes',aspect=aspect)
    assert len(out)==len(videos)
    for z,v,row in zip(out,videos,records):
        ok=z['accepted'] and (not phone or (np.min(v[:,[177,181]],axis=1)>=.5).sum()>=8)
        row['result']=z['top'][0].decode() if ok else ''
    return records

def summarize_groups(records):
    report={}
    for mode in sorted({r['mode'] for r in records}):
        rows=[r for r in records if r['mode']==mode]
        report[mode]={}
        for method in sorted({r['method'] for r in rows}):
            z=[r for r in rows if r['method']==method]
            entry=summarize(z)
            report[mode][method]=entry
            print(mode,method,entry['correct'],entry['wrong'],entry['false_accepts'],entry['negative_accepted'],entry['corrected'],flush=True)
    return report

def camera(person,trainer,folder,explore):
    inputs=[]
    for word in WORDS+OTHER:
        data=np.load(CACHE/f'{person}-{word}.npy')
        for mode,v in zip(MODES,data,strict=True):
            inputs.append((mode,person,word,'word' if word in WORDS else 'outside',v))
    return evaluate(person,inputs,.75,True,trainer,folder,explore)

def full(person,trainer,folder,explore):
    # No global WORK writes here. Reuse read-only original track files.
    inputs=[]
    for word in trainer.IDS[:-1]+trainer.EXCLUSIONS+(trainer.HERE/'background_033.txt').read_text().split():
        h,p=[np.load(BASE/part/str(person)/(word+'.npy')) for part in ['upper_hands','pose']]
        v=np.hstack([h.reshape(len(h),130),p.reshape(len(p),132)])
        kind='word' if word in trainer.IDS else 'negative' if word in trainer.EXCLUSIONS else 'outside'
        inputs.append(('raw_clean',person,word,kind,v))
        inputs.append(('raw_mirror',person,word,kind,mirror(v)))
        if lead(v,1.)==-1:
            a=shoulders(v,1.)[0][0]
            inputs.append(('raw_swapped',person,word,kind,mirror(v,axis=a)))
            inputs.append(('raw_single',person,word,kind,v))
    return evaluate(person,inputs,1.,False,trainer,folder,explore)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report',required=True,help='New report stem, e.g. production035')
    parser.add_argument('--snapshot',type=Path,help='Optional isolated earlier version of trainer and runtime')
    parser.add_argument('--explore',action='store_true',help='Include external geometry corrections')
    parser.add_argument('--full',action='store_true',help='Also measure all raw single-word and background tracks')
    args=parser.parse_args()
    if not args.report.replace('_','').isalnum():
        parser.error('Expected an alphanumeric report stem')
    dest=HERE/(args.report+'.json')
    if dest.exists():raise FileExistsError(dest)
    clips=[CACHE/f'{p}-{w}.npy' for p in PEOPLE for w in WORDS+OTHER]
    fingerprint=sha256()
    for path in clips:
        fingerprint.update(path.name.encode())
        fingerprint.update(path.read_bytes())
    report=dict(people=list(PEOPLE),words=WORDS,outside=OTHER,frames_sha256=fingerprint.hexdigest())
    with TemporaryDirectory(dir=CACHE.parent) as tmp:
        folder=Path(tmp)
        trainer,report["hashes"]=build(folder,args.snapshot)
        for task in ([camera,full] if args.full else [camera]):
            with ThreadPoolExecutor(8) as pool:
                groups=list(pool.map(lambda p:task(p,trainer,folder,args.explore),PEOPLE))
            results=[r for group in groups for r in group]
            report[task.__name__]=summarize_groups(results)
            csv_path=CACHE.parent/(args.report+'_'+task.__name__+'.csv')
            with csv_path.open('w',encoding='utf8',newline='') as f:
                writer=csv.DictWriter(f,fieldnames=list(results[0]))
                writer.writeheader()
                writer.writerows(results)
    with dest.open('x',encoding='utf8') as f:
        json.dump(report,f,indent=2)
        f.write('\n')


if __name__=='__main__':main()
