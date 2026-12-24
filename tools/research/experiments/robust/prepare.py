"""Reproduce only the 1,696 development detections. Requires the eight verified local ZIPs."""
import csv
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import sys
from zipfile import ZipFile

import numpy as np

from audit_sources import sources, check_file

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
D=ROOT/'.work/score040'
SRC=ROOT/'.work/corpus040/robust'
sys.path.insert(0,str(HERE.parent/'external'))
import evaluate as cv


def records(name):
    with (HERE/name).open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))


def plan():
    labels={r['#id']:r['label_zh'] for r in records('mapping.csv')}
    review={r['id']:r for r in records('robust_review.csv')}
    assert len(review)==88
    rows=records('training.csv')
    for p in range(1,9):
        group=[r for r in rows if r['person']==f'{p:02}']
        assert len(group)==176 and len({r['source'] for r in group})==176
        assert [(r['source'],r['target']) for r in group]==[(r['source'],r['target']) for r in rows[:176]]
        for r in group:
            k=r['source']
            assert k!='976' and k in labels
            assert r['target']==(review[k]['recognition_id'] if k in review else 'outside')
            assert (r['use']=='pending')==(k in review and r['person'] in review[k]['pending'].split())
            if k in review: assert labels[k]==review[k]['label_zh']
    assert len(rows)==1408 and sum(r['use']=='train' for r in rows)==1391
    assert sum(r['use']=='insufficient' for r in rows)==10
    return [(int(r['person']),r['source']) for r in rows]


def plan041():
    plan()
    original=records('training.csv')
    rows=records('training041.csv')
    variants={r['id']:r for r in records('numeric.csv')+records('aliases.csv')
              if 'consider' not in r or r['consider']}
    assert len(variants)==34 and len(rows)==1680
    for p in range(8):
        group=rows[210*p:210*(p+1)]
        assert len({r['source'] for r in group})==210
        for old,new in zip(original[176*p:176*(p+1)],group[:176],strict=True):
            if old['source'] in ('060','404'): old['use']='homonym'
            assert old==new
        for r in group[176:]:
            k=r['source']
            person=f'{p+1:02}'
            ref=variants[k]
            assert r['person']==person and r['target']==ref['recognition_id']
            use='train'
            if 'pending' in ref and person in ref['pending'].split(): use='pending'
            if (person,k)==('06','475'): use='insufficient'
            assert r['use']==use
    assert sum(r['use']=='train' for r in rows)==1644
    return [(int(r['person']),r['source']) for r in rows]


def init():
    global hands,opts,reader
    cv.cv2.setNumThreads(1)
    reader={}
    hands=cv.create_detector()
    vision=cv.mp.tasks.vision
    opts=vision.PoseLandmarkerOptions(base_options=cv.mp.tasks.BaseOptions(model_asset_path=str(cv.POSE_MODEL)),running_mode=vision.RunningMode.VIDEO,num_poses=1)


def one(info):
    who,k=info
    assert who in range(1,9)
    return extract(who,k,SRC,D/'points')


def extract(who,k,source,folder):
    dst=folder/f'{who:02d}-{k}.npy'
    path=source/f'{who:02d}.zip'
    if who not in reader:reader[who]=ZipFile(path)
    raw=reader[who].read(f'{who:02d}/{k}.mp4')
    _,views=cv.decode(raw)
    frames=views['phone']
    out=np.zeros((len(frames),262),dtype='<f4')
    mp=cv.mp
    with mp.tasks.vision.PoseLandmarker.create_from_options(opts) as body:
        for i,rgb in enumerate(frames):
            pose=body.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB,data=rgb),round(i*1000/cv.FPS))
            if pose.pose_landmarks:
                out[i,130:]=[v for q in pose.pose_landmarks[0] for v in (q.x,q.y,q.z,q.visibility)]
                out[i,:130]=cv.detect(hands,rgb,out[i,130:].reshape(33,4)).ravel()
    assert np.isfinite(out).all() and 3<=len(out)<=44
    tmp=dst.with_suffix('.tmp')
    with tmp.open('wb') as f:np.save(f,out,allow_pickle=False)
    tmp.replace(dst)
    return len(out)


if __name__=='__main__':
    jobs=plan041()
    for who in range(1,9):
        jobs.extend([(who,'017'), (who,'141')])
    assert set(jobs) == {(int(r['person']),r['source']) for r in records('training043.csv')}
    for r in sources()[1:9]:
        check_file(SRC/r['name'],r)
    (D/'points').mkdir(exist_ok=True,parents=True)
    with ProcessPoolExecutor(max_workers=8,initializer=init) as pool:
        print(len(jobs),'clips,',sum(pool.map(one,jobs)),'frames')
