"""One paired replay of CSL-Robust-T 11–13. No fitting, video selection or score tuning."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
import csv
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
from zipfile import ZipFile

import numpy as np

HERE = Path(__file__).resolve().parent
RESEARCH = HERE.parents[2]
ROOT = RESEARCH.parents[1]
WORK = ROOT/'.work/hold040'
sys.path.insert(0, str(RESEARCH/'experiments/external'))
import evaluate as cv
import train_recognizer as tr


def rows(path):
    return list(csv.DictReader(path.read_text('utf-8-sig').splitlines()))


def digest(path, algo='sha256'):
    with path.open('rb') as f:
        return hashlib.file_digest(f, algo).hexdigest()


def manifest():
    archives = rows(HERE/'archives.csv')
    assert [a['name'] for a in archives] == ['11.zip','12.zip','13.zip']
    assert [a['file_id'] for a in archives] == ['71379331','71379328','71379361']
    for a in archives:
        assert a['folder']=='CSL-Robust-T' and a['url']=='https://ndownloader.figshare.com/files/'+a['file_id']
    cases = rows(HERE/'cases.csv')
    training = rows(HERE.parent/'training.csv')
    assert len(training)==8*176
    for p in range(1,9):
        assert [(r['source'],r['target']) for r in training if r['person']==f'{p:02d}']==[
            (c['id'],c['recognition_id'] if i<88 else 'outside') for i,c in enumerate(cases)]
    terms = {r['term']:r['recognition_id'] for r in rows(ROOT/'content/sign_catalog_300.csv')}
    labels = {r['#id']:r['label_zh'] for r in rows(HERE.parent/'mapping.csv')}
    assert len(cases)==len(set(c['id'] for c in cases))==176
    assert len(set(c['recognition_id'] for c in cases[:88]))==88
    for i,c in enumerate(cases):
        term = labels[c['id']]
        assert term==c['label_zh'] and c['id']!='976'
        if i<88:
            assert terms[term]==c['recognition_id'] and terms[term] in tr.IDS
        else:
            assert term not in terms and not c['recognition_id']
    return archives,cases


def archive(source):
    path = WORK/source['name']
    if not path.is_file():
        part = path.with_suffix('.part')
        subprocess.run(['curl','-fsSL','--retry','12','--retry-all-errors','--retry-delay','5',
                        '--connect-timeout','20','--max-time','360',
                        '--output',part,source['url']],check=True)
        assert part.stat().st_size==int(source['bytes']) and digest(part,'md5')==source['md5']
        part.replace(path)
    assert path.stat().st_size==int(source['bytes']) and digest(path,'md5')==source['md5']
    with ZipFile(path) as z:
        assert sorted(f.filename for f in z.infolist() if not f.is_dir())==[
            f'{path.stem}/{i:03d}.mp4' for i in range(1000)]
    return digest(path)


def init():
    global reader,hands,opts
    cv.cv2.setNumThreads(1)
    reader = {}
    hands = cv.create_detector()
    vision = cv.mp.tasks.vision
    opts = vision.PoseLandmarkerOptions(base_options=cv.mp.tasks.BaseOptions(model_asset_path=str(cv.POSE_MODEL)),
                                       running_mode=vision.RunningMode.VIDEO,num_poses=1)


def measure(item):
    who,case = item
    assert who in ('11','12','13')
    if who not in reader:
        reader[who] = ZipFile(WORK/f'{who}.zip')
    raw = reader[who].read(f"{who}/{case['id']}.mp4")
    src,views = cv.decode(raw)
    frames = views['phone']
    assert src['width']==src['height']==512 and 3<=len(frames)<=44
    seq = np.zeros((len(frames),262),dtype='<f4')
    mp = cv.mp
    with mp.tasks.vision.PoseLandmarker.create_from_options(opts) as body:
        for i,rgb in enumerate(frames):
            image = mp.Image(image_format=mp.ImageFormat.SRGB,data=rgb)
            pose = body.detect_for_video(image,round(i*1000/cv.FPS))
            if pose.pose_landmarks:
                seq[i,130:] = [v for q in pose.pose_landmarks[0] for v in (q.x,q.y,q.z,q.visibility)]
                seq[i,:130] = cv.detect(hands,rgb,seq[i,130:].reshape(33,4)).ravel()
    assert np.isfinite(seq).all()
    row = dict(person=who,**case,sha256=hashlib.sha256(raw).hexdigest(),frames=src['frames'],samples=len(seq))
    return row,seq


def freeze(version,assets):
    folder = WORK/version
    folder.mkdir(exist_ok=True)
    for path in (assets/'Resources/SignModel.bytes',assets/'Scripts/SignRecognizer.cs',RESEARCH/'Replay.cs'):
        shutil.copyfile(path,folder/path.name)
    (folder/'Replay.csproj').write_text('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup>'
        '<OutputType>Exe</OutputType><TargetFramework>net8.0</TargetFramework></PropertyGroup></Project>')
    subprocess.run(['dotnet','build','--nologo','-c','Release'],cwd=folder,check=True)
    return {f.name:digest(f) for f in folder.glob('*') if f.suffix in ('.cs','.bytes')}


def replay(version,items,seqs):
    folder = WORK/version
    tr.RUNTIME = folder/'bin/Release/net8.0/Replay.dll'
    tr.WORK = WORK
    results = tr.replay(seqs,folder/'SignModel.bytes',aspect=.75)
    for row,result in zip(items,results,strict=True):
        top = [x.decode('ascii') for x in result['top']]
        if result['accepted']:
            assert not result['compare'] and top[0] in tr.IDS
            if top[0]=='9001':
                status = 'greeting'
            elif row['recognition_id']:
                status = 'correct' if top[0]==row['recognition_id'] else 'wrong'
            else:
                status = 'false_accept'
            ids = top[:1]
        elif result['compare']:
            status,ids = 'compare',top[:2]
        else:
            status,ids = 'retry',[]
        row[version] = status
        row[version+'_ids'] = ' '.join(ids)


def summary(items,people):
    return {v:{g:dict(Counter(row[v] for row in items if row['person'] in people and
                               bool(row['recognition_id'])==(g=='known')))
               for g in ('known','outside')} for v in ('v039','v040')}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--old',type=Path,default=ROOT/'.work/before_040/unity/Assets')
    parser.add_argument('--new',type=Path,default=ROOT/'unity/Assets')
    parser.add_argument('--workers',type=int,default=14)
    parser.add_argument('--run',action='store_true',help='download and evaluate after freezing both versions')
    args = parser.parse_args()
    archives,cases = manifest()
    assert cv.FPS==12 and cv.WINDOW==3.6
    print('manifest verified',len(cases),flush=True)
    if not args.run:
        return
    builds = {v:freeze(v,a) for v,a in [('v039',args.old),('v040',args.new)]}
    assert builds['v039']['SignModel.bytes']=='1835cfeb6d8d94a1f39b81d50f3bf996154be2c497b566573b07c78b7c182a75'
    assert builds['v039']['SignRecognizer.cs']=='e63064b8c548e7bcc5c9f991aab53b62f1a936ce76ebebe1d4d1e2e270b47b69'
    assert builds['v040']['SignModel.bytes']=='e05b6575b03a5c91d6930ebf990c601443e9ffa412a4c962a2f5b7e6179d8588'
    assert builds['v040']['SignRecognizer.cs']=='f76c0aa4c718c7e231449cd7cc6c5b98245f6840e3e0f234111d90c7da60f359'
    paths = [HERE/'cases.csv',HERE/'archives.csv',HERE.parent/'training.csv',Path(__file__),Path(tr.__file__),Path(cv.__file__),
             RESEARCH/'extract_hands.py',cv.POSE_MODEL,cv.MODEL]
    meta = dict(builds=builds,sha256={p.name:digest(p) for p in paths},fps=cv.FPS,window=cv.WINDOW,
                aspect=.75,mediapipe=cv.mp.__version__,av=cv.av.__version__,opencv=cv.cv2.__version__)
    print(json.dumps(meta),flush=True)
    items = []
    with ThreadPoolExecutor(3) as net, ProcessPoolExecutor(args.workers,initializer=init) as pool:
        requests = [net.submit(archive,a) for a in archives]
        for a,request in zip(archives,requests,strict=True):
            who = Path(a['name']).stem
            meta['sha256'][a['name']] = request.result()
            print('archive verified',who,flush=True)
            batch,seqs = zip(*pool.map(measure,[(who,c) for c in cases]))
            for version in builds:
                replay(version,batch,seqs)
            items.extend(batch)
            print(who,summary(batch,[who]),flush=True)
    assert len(items)==len({r['sha256'] for r in items})==528
    meta['validation'] = summary(items,['11','12'])
    meta['test'] = summary(items,['13'])
    with (WORK/'results.csv').open('w',encoding='utf8',newline='') as f:
        writer = csv.DictWriter(f,fieldnames=list(items[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(items)
    (WORK/'summary.json').write_text(json.dumps(meta,indent=2)+'\n','utf8')


if __name__=='__main__':
    main()
