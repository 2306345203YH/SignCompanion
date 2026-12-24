"""Re-detect the original training words at phone scale, one sequence per signer."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from zipfile import ZipFile
import os
import sys

os.environ['OPENBLAS_NUM_THREADS']='1'
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'tilt'))
from frames import ROOT, FRAMES, POSE_MODEL, cv2, np, create_detector, detect
from train_recognizer import IDS, EXCLUSIONS

CACHE=ROOT/'.work/posture037/points'
CODES=IDS[:-1]+EXCLUSIONS
assert IDS[-1]=='9001' and len(CODES)==252


def initialize():
    global detector
    cv2.setNumThreads(1)
    detector=create_detector()


def track(key):
    import mediapipe as mp
    p,code=key
    assert 1<=p<=8 and code in CODES
    path=CACHE/f'{p}-{code}.npy'
    if path.exists():
        points=np.load(path)
        assert points.shape[1:]==(262,) and np.isfinite(points).all()
        return len(points)
    vision=mp.tasks.vision
    opt=vision.PoseLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(POSE_MODEL)),
        running_mode=vision.RunningMode.VIDEO,num_poses=1)
    with ZipFile(FRAMES/str(p)/(code+'.zip')) as z, vision.PoseLandmarker.create_from_options(opt) as pose:
        names=sorted(z.namelist())
        points=np.zeros((len(names),262),np.float32)
        for i,name in enumerate(names):
            frame=cv2.imdecode(np.frombuffer(z.read(name),np.uint8),1)
            rgb=cv2.cvtColor(cv2.resize(frame,(480,480)),cv2.COLOR_BGR2RGB)
            rgb=np.pad(rgb,((80,80),(0,0),(0,0)))
            image=mp.Image(image_format=mp.ImageFormat.SRGB,data=rgb)
            body=pose.detect_for_video(image,2700+i*100)
            if body.pose_landmarks:
                points[i,130:]=[v for q in body.pose_landmarks[0] for v in (q.x,q.y,q.z,q.visibility)]
                points[i,:130]=detect(detector,rgb,points[i,130:].reshape(33,4)).ravel()
    assert np.isfinite(points).all()
    with path.with_suffix('.tmp').open('wb') as f:
        np.save(f,points)
    path.with_suffix('.tmp').replace(path)
    return len(points)


if __name__=='__main__':
    CACHE.mkdir(parents=True,exist_ok=True)
    keys=[(p,k) for p in range(1,9) for k in CODES]
    with ProcessPoolExecutor(max_workers=18,initializer=initialize) as pool:
        total=0
        for i,n in enumerate(pool.map(track,keys),1):
            total+=n
            if i%150==0 or i==len(keys): print(i,len(keys),total,flush=True)
