"""Rerun the phone-facing hand and pose pipeline on perturbed pixels, subjects 1-8 only."""
import json, os, sys
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from zipfile import ZipFile
os.environ['OPENBLAS_NUM_THREADS']='1'
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
TOOL=ROOT/'tools/research'
sys.path.insert(0,str(TOOL))
from extract_points import FRAMES, POSE_MODEL
from extract_hands import create_detector,detect
import cv2
import numpy as np
CACHE=ROOT/'.work/transfer035/pixels'
ARCHIVE=json.loads((TOOL/'experiments/framing/development.json').read_text(encoding='utf8'))
WORDS=ARCHIVE['words']
OTHER=ARCHIVE['outside']
MODES=('normal','mirror','tilt_right','tilt_left')
assert ARCHIVE['persons']==list(range(1,9)) and len(WORDS)==30 and len(OTHER)==14
def begin():
    global detector
    cv2.setNumThreads(1)
    detector=create_detector()
def track(key):
    person,code=key
    assert 1<=person<=8
    target=CACHE/f'{person}-{code}.npy'
    if target.exists():return
    seq=detect_views(key)
    with target.with_suffix('.tmp').open('wb') as f:np.save(f,seq,allow_pickle=False)
    target.with_suffix('.tmp').replace(target)

def detect_views(key):
    import mediapipe as mp
    person,code=key
    vision=mp.tasks.vision
    opts=vision.PoseLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(POSE_MODEL)),
        running_mode=vision.RunningMode.VIDEO,num_poses=1)
    with ZipFile(FRAMES/str(person)/(code+'.zip')) as z:
        frames=[cv2.imdecode(np.frombuffer(z.read(n),np.uint8),1) for n in sorted(z.namelist())]
    order=np.pad(np.linspace(0,len(frames)-1,min(22,len(frames))).round().astype(int),(2,2),mode='edge')
    seq=np.zeros((len(MODES),len(order),262),np.float32)
    base=np.array([[480/256,0,0],[0,480/256,270-480*.42],[0,0,1.]])
    for j,angle in enumerate([0,0,-12,12]):
        m=cv2.getRotationMatrix2D((239.5,319.5),angle,1.0)@base
        with vision.PoseLandmarker.create_from_options(opts) as body:
            for t,i in enumerate(order):
                bgr=cv2.warpAffine(frames[i],m,(480,640),borderMode=cv2.BORDER_CONSTANT)
                if j==1:bgr=cv2.flip(bgr,1)
                rgb=cv2.cvtColor(bgr,cv2.COLOR_BGR2RGB)
                image=mp.Image(image_format=mp.ImageFormat.SRGB,data=rgb)
                pose=body.detect_for_video(image,t*83)
                if pose.pose_landmarks:
                    r=seq[j,t]
                    r[130:]=[v for q in pose.pose_landmarks[0] for v in (q.x,q.y,q.z,q.visibility)]
                    r[:130]=detect(detector,rgb,r[130:].reshape(33,4)).ravel()
    return seq

if __name__=='__main__':
    CACHE.mkdir(parents=True,exist_ok=True)
    keys=[(p,k) for k in WORDS+OTHER for p in range(1,9)]
    with ProcessPoolExecutor(max_workers=20,initializer=begin) as pool:
        for i,_ in enumerate(pool.map(track,keys),1):
            if i%16==0 or i==len(keys):print(i,len(keys),flush=True)
