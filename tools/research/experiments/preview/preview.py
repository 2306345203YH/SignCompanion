"""Test pose history on 0.3.6 development signers. No camera or evaluation subjects."""
import argparse
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'capture'))
import cadence
from cadence import ROOT, PEOPLE, WORDS, OTHER, KEYS, FRAMES, POSE_MODEL, cv2, np
from compare import build, score

CACHE=ROOT/'.work/mobile037'
MODES=('clock0','cold','preview','delayed','switched','sequence')
ARCHIVE=HERE.parent/'capture/camera036.json'


def images_for(p,k):
    import mediapipe as mp
    assert p in PEOPLE and k in WORDS+OTHER
    with ZipFile(FRAMES/str(p)/(k+'.zip')) as z:
        names=sorted(z.namelist())
        assert 0<len(names)<=28
        images=[]
        for name in names:
            bgr=cv2.imdecode(np.frombuffer(z.read(name),np.uint8),1)
            rgb=cv2.cvtColor(cv2.resize(bgr,(480,480)),cv2.COLOR_BGR2RGB)
            images.append(mp.Image(image_format=mp.ImageFormat.SRGB,data=np.pad(rgb,((80,80),(0,0),(0,0)))))
        return images


def new_body():
    import mediapipe as mp
    v=mp.tasks.vision
    return v.PoseLandmarker.create_from_options(v.PoseLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(POSE_MODEL)),
        running_mode=v.RunningMode.VIDEO,num_poses=1))


def warm(body,image,epoch=0):
    for tick in range(0,64,8):
        body.detect_for_video(image,epoch+round(tick*1000/30))


def capture(body,p,k,images,start):
    phase=(p+(WORDS+OTHER).index(k))%5
    ticks=list(cadence.schedule(24,50,phase))
    data=np.zeros((len(ticks),262),np.float32)
    for r,(tick,t) in zip(data,ticks,strict=True):
        i=max(0,min(len(images)-1,int(np.floor(t*10+1e-9))-5))
        image=images[i]
        pose=body.detect_for_video(image,start+round(tick*1000/30))
        if pose.pose_landmarks:
            r[130:]=[v for q in pose.pose_landmarks[0] for v in (q.x,q.y,q.z,q.visibility)]
            r[:130]=cadence.detect(cadence.hands,image.numpy_view(),r[130:].reshape(33,4)).ravel()
    return data


def individual(key):
    import mediapipe as mp
    p,k=key
    stem=f'{p}-{k}'
    first=CACHE/'preview'/f'{stem}.npz'
    images=images_for(p,k)
    if not first.exists():
        with new_body() as body:
            warm(body,images[0])
            preview=capture(body,p,k,images,2700)
        with new_body() as body:
            flipped=mp.Image(image_format=mp.ImageFormat.SRGB,data=cv2.flip(images[0].numpy_view(),1))
            warm(body,flipped)
            switched=capture(body,p,k,images,2700)
        np.savez(first,preview=preview,switched=switched)
    for variant in ['cold','delayed']:
        path=CACHE/variant/f'{stem}.npy'
        if path.exists(): continue
        with new_body() as body:
            delayed=variant=='delayed'
            if delayed: warm(body,images[0],1)
            np.save(path,capture(body,p,k,images,2701 if delayed else 2700))


def sequence(p):
    path=CACHE/'sequence'/f'{p}.npz'
    if path.exists(): return
    result={}
    with new_body() as body:
        for i,k in enumerate(WORDS+OTHER):
            images=images_for(p,k)
            if i==0: warm(body,images[0])
            result[k]=capture(body,p,k,images,2700+5100*i)
    np.savez(path,**result)


def evaluate(p,trainer,folder):
    inputs=[]
    with np.load(CACHE/'sequence'/f'{p}.npz') as prior:
        for k in WORDS+OTHER:
            stem=f'{p}-{k}'
            with np.load(cadence.CACHE/f'{stem}.npz') as base, np.load(CACHE/'preview'/f'{stem}.npz') as warmup:
                data=dict(clock0=base['24_50'],preview=warmup['preview'],switched=warmup['switched'],sequence=prior[k])
            for m in ['cold','delayed']:
                data[m]=np.load(CACHE/m/f'{stem}.npy')
            if k==WORDS[0]: assert np.array_equal(data['preview'],data['sequence'])
            for mode in MODES:
                v=data[mode]
                assert v.shape==data['clock0'].shape and np.isfinite(v).all()
                inputs.append((mode,p,k,'word' if k in WORDS else 'outside',v))
    rows=score.evaluate(p,inputs,.75,True,trainer,folder,False)
    for r,(*_,v) in zip(rows,inputs,strict=True):
        r.update(submitted=len(v),visible=int(sum(np.min(v[:,[177,181]],1)>=.5)),
                 digest=sha256(v.astype('<f4').tobytes()).hexdigest())
    return rows


def summarize(rows):
    groups={m:[r for r in rows if r['mode']==m] for m in MODES}
    out={}
    for m,g in groups.items():
        assert len(g)==len(KEYS) and {(v['signer'],v['expected']) for v in g}==set(KEYS)
        s=score.summarize(g)
        for k in ['submitted','visible','detected']: s[k]=sum(v[k] for v in g)
        s['digest']=sha256(''.join(v['digest'] for v in g).encode()).hexdigest()
        s['correct_by_signer']=[sum(r['expected']==r['result'] and r['kind']=='word' for r in g
                                    if r['signer']==p) for p in PEOPLE]
        pairs=[]
        for a,b in zip(groups['cold'],g,strict=True):
            assert (a['signer'],a['expected'])==(b['signer'],b['expected'])
            pairs.append((a['result']==a['expected'],b['result']==b['expected']))
        s['vs_cold']=dict(gained=pairs.count((False,True)),lost=pairs.count((True,False)),
                          changed=sum(a['result']!=b['result'] for a,b in zip(groups['cold'],g)),
                          changed_framesets=sum(a['digest']!=b['digest'] for a,b in zip(groups['cold'],g)))
        out[m]=s
        print(m,s['correct'],s['wrong'],s['retry'],s['false_accepts'],s['vs_cold'])
    assert all(s['correct']-out['cold']['correct']==s['vs_cold']['gained']-s['vs_cold']['lost'] for s in out.values())
    records=[[r[0]['signer'],r[0]['expected'],r[0]['kind'],*[b['result'] for b in r]]
             for r in zip(*groups.values(),strict=True)]
    return out,records


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--extract',action='store_true',help='Compute missing pose and hand data')
    parser.add_argument('--source',type=Path,default=ROOT/'.work/before_037')
    args=parser.parse_args()
    if args.extract:
        for name in ['preview','cold','delayed','sequence']:
            (CACHE/name).mkdir(parents=True,exist_ok=True)
        with ProcessPoolExecutor(max_workers=14,initializer=cadence.begin) as pool:
            list(pool.map(individual,KEYS))
            list(pool.map(sequence,PEOPLE))
    baseline=json.loads(ARCHIVE.read_text())
    assert [list(PEOPLE),WORDS,OTHER]==[baseline[k] for k in ['people','words','outside']]
    with TemporaryDirectory(dir=CACHE) as tmp:
        folder=Path(tmp)/'folds'
        folder.mkdir()
        trainer,hashes=build(args.source.resolve(),folder)
        assert hashes==baseline['hashes']
        assert [score.digest(folder/f'fold{p}.bytes') for p in PEOPLE]==baseline['folds']
        with ThreadPoolExecutor(4) as pool:
            rows=[r for group in pool.map(lambda p:evaluate(p,trainer,folder),PEOPLE) for r in group]
    conditions,records=summarize(rows)
    base=baseline['conditions']['24_50']
    assert all(conditions['clock0'][k]==base[k] for k in ['correct','wrong','retry','false_accepts','words_with_error'])
    files=[ARCHIVE,Path(__file__),args.source/'unity/Assets/Plugins/Android/HandTracker.java']
    doc=dict(hashes={p.name:score.digest(p) for p in files},conditions=conditions,
             columns=['signer','expected','kind',*MODES],records=records)
    path=HERE/'results036.json'
    if path.exists():
        if json.loads(path.read_text())!=doc: raise ValueError('Replay does not match the archived results')
        print('Matched archived report')
    else:
        # Keep each of the 352 paired examples on one line.
        lines=',\n'.join('    '+json.dumps(r) for r in doc.pop('records'))
        path.write_text(json.dumps(doc,indent=2)[:-2]+',\n  "records": [\n'+lines+'\n  ]\n}\n')
