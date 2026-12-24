"""Camera-distance stress test. Keep signer, timing, and action fixed across four zooms."""
import os
import sys
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from zipfile import ZipFile
import random

os.environ['OPENBLAS_NUM_THREADS']='1'
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]))
from train_recognizer import IDS, WORK
from extract_points import FRAMES, POSE_MODEL
from extract_hands import create_detector, detect
import cv2
import numpy as np

CACHE=WORK/'framing034'
ZOOMS=(320,480,720,960)
CORE=['1925','2092','1325','4046','5094','5742','1928','0911','2133','4923']
rng=random.Random(34001)
WORDS=CORE+rng.sample(sorted(set(IDS)-set(CORE)-{'9001'}),20)
OTHER=rng.sample(sorted((HERE.parents[1]/'background_033.txt').read_text().split()),14)


def begin():
    global detector
    cv2.setNumThreads(1)
    detector=create_detector()


def track(key):
    import mediapipe as mp
    person,code=key
    target=CACHE/f'{person}-{code}.npy'
    if target.exists(): return
    vision=mp.tasks.vision
    opts=vision.PoseLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(POSE_MODEL)),
        running_mode=vision.RunningMode.VIDEO,num_poses=1)
    with ZipFile(FRAMES/str(person)/(code+'.zip')) as z:
        images=[cv2.imdecode(np.frombuffer(z.read(n),np.uint8),1) for n in sorted(z.namelist())]
    order=np.linspace(0,len(images)-1,min(22,len(images))).round().astype(int)
    order=np.pad(order,(2,2),mode='edge')
    result=np.zeros((len(ZOOMS),len(order),262),np.float32)
    for j,size in enumerate(ZOOMS):
        # Keep the same point of the source at a fixed position in every 480 x 640 frame.
        scale=size/256
        transform=np.array([[scale,0,240-size*.5],[0,scale,270-size*.42]])
        with vision.PoseLandmarker.create_from_options(opts) as pose:
            for t,i in enumerate(order):
                bgr=cv2.warpAffine(images[i],transform,(480,640),borderMode=cv2.BORDER_CONSTANT)
                rgb=cv2.cvtColor(bgr,cv2.COLOR_BGR2RGB)
                image=mp.Image(image_format=mp.ImageFormat.SRGB,data=rgb)
                body=pose.detect_for_video(image,t*83)
                if body.pose_landmarks:
                    row=result[j,t]
                    row[130:]=[v for q in body.pose_landmarks[0] for v in (q.x,q.y,q.z,q.visibility)]
                    row[:130]=detect(detector,rgb,row[130:].reshape(33,4)).ravel()
    tmp=target.with_suffix('.tmp')
    with tmp.open('wb') as f: np.save(f,result,allow_pickle=False)
    tmp.replace(target)


if __name__=='__main__':
    CACHE.mkdir(exist_ok=True)
    keys=[(p,k) for k in WORDS+OTHER for p in range(1,9)]
    with ProcessPoolExecutor(max_workers=18,initializer=begin) as pool:
        for i,_ in enumerate(pool.map(track,keys),1):
            if i%16==0 or i==len(keys): print(i,len(keys),flush=True)
