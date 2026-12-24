"""Fit eight development folds. Compare schedules on the very same signed actions."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
from runpy import run_path
import shutil
from tempfile import TemporaryDirectory

from cadence import CACHE, HERE, ROOT, WORDS, OTHER, PEOPLE, MODES, KEYS, schedule, np
from extract_points import MODEL, POSE_MODEL
import score


def build(source, folder):
    research=source/'tools/research'
    manifest=research/'experiments/robust/training043.csv'
    if not manifest.exists() and source!=ROOT:
        # Preserve the corresponding builder hashes when replaying archived models.
        snapshot='before_043'
        previous=ROOT/'.work'/snapshot/'tools/research/experiments/capture/compare.py'
        return run_path(str(previous))['build'](source,folder)
    stage=folder.parent/'source'
    runtime=stage/'runtime'
    runtime.mkdir(parents=True)
    shutil.copy(source/'unity/Assets/Scripts/SignRecognizer.cs',runtime)
    shutil.copy(research/'Replay.cs',runtime)
    for path in ['feature_scales.npy','labels.txt','train.txt','train_recognizer.py','background_033.txt']:
        shutil.copy(research/path,stage)
    extra=stage/'experiments/robust'
    extra.mkdir(parents=True)
    # The trainer uses the old source IDs to distinguish the two extra groups.
    manifests=[manifest,manifest.parent/'training.csv']
    if (manifest.parent/'additional045.csv').exists():
        manifests.append(manifest.parent/'additional045.csv')
    for path in manifests:
        shutil.copy(path,extra)
    trainer,hashes=score.build(folder,stage)
    for path in manifests:
        hashes[path.name]=score.digest(extra/path.name)
    for path in [source/'unity/Assets/Scripts/SignCamera.cs',HERE/'cadence.py',Path(__file__),
                 score.TOOL/'extract_hands.py',MODEL,POSE_MODEL]:
        hashes[path.name]=score.digest(path)
    return trainer,hashes


def run(p,trainer,folder):
    inputs=[]
    for k in WORDS+OTHER:
        with np.load(CACHE/f'{p}-{k}.npz') as z:
            for hz,ms in MODES:
                mode=f'{hz}_{ms}'
                v=z[mode]
                ticks=np.array([t for t,_ in schedule(hz,ms,(p+(WORDS+OTHER).index(k))%5)])
                assert v.shape==(len(ticks),262) and np.isfinite(v).all()
                inputs.append((mode,p,k,'word' if k in WORDS else 'outside',v))
    rows=score.evaluate(p,inputs,.75,True,trainer,folder,False)
    for row,(_,_,_,_,v) in zip(rows,inputs,strict=True):
        row['frames']=len(v)
        row['visible']=int((np.min(v[:,[177,181]],axis=1)>=.5).sum())
    return rows


def summary(rows):
    result={}
    for hz,ms in MODES:
        mode=f'{hz}_{ms}'
        part=[r for r in rows if r['mode']==mode]
        assert {(r['signer'],r['expected']) for r in part}==set(KEYS) and len(part)==len(KEYS)
        s=score.summarize(part)
        s['frames']=sum(r['frames'] for r in part)
        s['frames_with_hands']=sum(r['detected'] for r in part)
        s['frames_with_shoulders']=sum(r['visible'] for r in part)
        s['submitted_per_clip']=sorted({r['frames'] for r in part})
        s['max_tick_gap_ms']=round(max(np.diff([t for t,_ in schedule(hz,ms,i)]).max()
                                             for i in range(5))*1000/30,2)
        s['outside_errors']=[f"{r['signer']}/{r['expected']}>{r['result']}" for r in part
                             if r['kind']=='outside' and r['result']]
        result[mode]=s
        print(mode,s['correct'],s['wrong'],s['retry'],s['false_accepts'],s['frames'])
    for ms in (50,90):
        old,new=[[r for r in rows if r['mode']==f'{hz}_{ms}' and r['kind']=='word'] for hz in (24,30)]
        for a,b in zip(old,new,strict=True):
            assert (a['signer'],a['expected'])==(b['signer'],b['expected'])
        hit=lambda r:r['expected']==r['result']
        result[f'30_{ms}']['gained']=sum(hit(b) and not hit(a) for a,b in zip(old,new))
        result[f'30_{ms}']['lost']=sum(hit(a) and not hit(b) for a,b in zip(old,new))
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',type=Path,default=ROOT/'.work/before_036')
    parser.add_argument('--report',default='camera035')
    args=parser.parse_args()
    if not args.report.isalnum(): parser.error('Report stem must be alphanumeric')
    fingerprint=sha256()
    for p,k in KEYS:
        path=CACHE/f'{p}-{k}.npz'
        fingerprint.update(path.name.encode())
        with np.load(path) as z:
            for hz,ms in MODES:
                fingerprint.update(z[f'{hz}_{ms}'].astype('<f4').tobytes())
    with TemporaryDirectory(dir=CACHE.parent) as tmp:
        folder=Path(tmp)/'folds'
        folder.mkdir()
        trainer,hashes=build(args.source.resolve(),folder)
        with ThreadPoolExecutor(6) as pool:
            rows=[r for batch in pool.map(lambda p:run(p,trainer,folder),PEOPLE) for r in batch]
        folds=[score.digest(folder/f'fold{p}.bytes') for p in PEOPLE]
    results=sha256()
    for row in rows:
        results.update(f"{row['signer']} {row['expected']} {row['mode']} {row['result']}\n".encode())
    doc=dict(people=list(PEOPLE),words=WORDS,outside=OTHER,frames_sha256=fingerprint.hexdigest(),
             hashes=hashes,folds=folds,outputs_sha256=results.hexdigest(),conditions=summary(rows))
    path=HERE/f'{args.report}.json'
    if path.exists():
        if json.loads(path.read_text())!=doc: raise ValueError(f'Results changed vs {path}')
        print('Matched archived report')
    else:
        path.write_text(json.dumps(doc,indent=2)+'\n')


if __name__=='__main__': main()
