"""Simulate Unity mobile camera scheduling before MediaPipe. No device or test signers."""
from concurrent.futures import ProcessPoolExecutor
import os
from pathlib import Path
import sys
from zipfile import ZipFile

os.environ['OPENBLAS_NUM_THREADS']='1'
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
sys.path.insert(0,str(HERE.parent/'tilt'))
from frames import WORDS, OTHER, FRAMES, POSE_MODEL, cv2, np, create_detector, detect

CACHE=ROOT/'.work/phone036/cadence'
PEOPLE=range(1,9)
MODES=[(hz,latency) for latency in (50,90) for hz in (24,30)]
KEYS=[(p,k) for k in WORDS+OTHER for p in PEOPLE]


def schedule(hz, latency, phase):
    """3.6 seconds, 30 Hz Unity, one worker, first capture after 0.75 s prep."""
    ticks=np.arange(108)
    # Five subframe offsets in [0, 1), exact integer arithmetic for coincident ticks.
    sensor=(ticks*hz+6*phase)//30
    prev=(6*phase-hz)//30
    last=-30
    for tick,frame in zip(ticks,sensor,strict=True):
        if frame!=prev and (tick-last)*1000>=30*max(62,latency):
            yield int(tick), (frame-phase/5)/hz
            last=tick
        prev=frame


def begin():
    global hands
    cv2.setNumThreads(1)
    hands=create_detector()


def track(key):
    import mediapipe as mp
    p,code=key
    assert p in PEOPLE
    path=CACHE/f'{p}-{code}.npz'
    if path.exists(): return
    phase=(p+(WORDS+OTHER).index(code))%5
    vision=mp.tasks.vision
    opts=vision.PoseLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(POSE_MODEL)),
        running_mode=vision.RunningMode.VIDEO,num_poses=1)
    with ZipFile(FRAMES/str(p)/(code+'.zip')) as z:
        # Use the 10 fps action and 0.5 s lead-in from tracking/check_portrait.py.
        names=sorted(z.namelist())
        indices=np.linspace(0,len(names)-1,min(28,len(names))).round().astype(int)
        images=[]
        for i in indices:
            bgr=cv2.imdecode(np.frombuffer(z.read(names[i]),np.uint8),1)
            rgb=cv2.cvtColor(cv2.resize(bgr,(480,480)),cv2.COLOR_BGR2RGB)
            images.append(mp.Image(image_format=mp.ImageFormat.SRGB,data=np.pad(rgb,((80,80),(0,0),(0,0)))))
    result={}
    for hz,latency in MODES:
        ticks=list(schedule(hz,latency,phase))
        data=np.zeros((len(ticks),262),np.float32)
        with vision.PoseLandmarker.create_from_options(opts) as body:
            for r,(tick,t) in zip(data,ticks,strict=True):
                i=max(0,min(len(images)-1,int(np.floor(t*10+1e-9))-5))
                image=images[i]
                pose=body.detect_for_video(image,round(tick*1000/30))
                if pose.pose_landmarks:
                    r[130:]=[v for q in pose.pose_landmarks[0] for v in (q.x,q.y,q.z,q.visibility)]
                    r[:130]=detect(hands,image.numpy_view(),r[130:].reshape(33,4)).ravel()
        result[f'{hz}_{latency}']=data
    with path.with_suffix('.tmp').open('wb') as f:
        np.savez(f,**result)
    path.with_suffix('.tmp').replace(path)


if __name__=='__main__':
    CACHE.mkdir(parents=True,exist_ok=True)
    with ProcessPoolExecutor(max_workers=12,initializer=begin) as pool:
        for i,_ in enumerate(pool.map(track,KEYS),1):
            if i%16==0 or i==len(KEYS): print(i,len(KEYS),flush=True)
