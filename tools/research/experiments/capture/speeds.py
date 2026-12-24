"""Repeat the two camera strategies with actions at 8 and 12 fps, preserving the window."""
from concurrent.futures import ProcessPoolExecutor
from zipfile import ZipFile
import cadence as c
from cadence import WORDS, OTHER, KEYS, PEOPLE, FRAMES, POSE_MODEL, cv2, np

CACHE=c.CACHE.parent/'speeds'
SPEEDS=(8,12)
# With the 90 ms cap, both worker speeds have the same schedule on a 30 Hz camera.
CONDITIONS=((24,50),(24,90),(30,90))


def timing(p,k,hz,latency):
    phase=(p+(WORDS+OTHER).index(k))%5
    cap=62 if hz==24 else 90
    return list(c.schedule(hz,max(latency,cap),phase))


def sampled(ticks,count,fps):
    lead=min(.5,(3.6-count/fps)/2)
    assert lead>0
    # Every sequence must enter the window at rest and reach its last source frame.
    raw=[int(np.floor((t-lead)*fps+1e-9)) for tick,t in ticks]
    assert raw[0]<0 and raw[-1]>=count-1
    return np.clip(raw,0,count-1)


def track(key):
    import mediapipe as mp
    p,k=key
    assert p in PEOPLE
    path=CACHE/f'{p}-{k}.npz'
    if path.exists(): return
    vision=mp.tasks.vision
    opts=vision.PoseLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(POSE_MODEL)),
        running_mode=vision.RunningMode.VIDEO,num_poses=1)
    images=[]
    with ZipFile(FRAMES/str(p)/(k+'.zip')) as z:
        for name in sorted(z.namelist()):
            bgr=cv2.imdecode(np.frombuffer(z.read(name),np.uint8),1)
            rgb=cv2.cvtColor(cv2.resize(bgr,(480,480)),cv2.COLOR_BGR2RGB)
            images.append(mp.Image(image_format=mp.ImageFormat.SRGB,data=np.pad(rgb,((80,80),(0,0),(0,0)))))
    result={'count':len(images)}
    for fps in SPEEDS:
        for hz,ms in CONDITIONS:
            ticks=timing(p,k,hz,ms)
            indices=sampled(ticks,len(images),fps)
            data=np.zeros((len(ticks),262),np.float32)
            with vision.PoseLandmarker.create_from_options(opts) as body:
                for r,(tick,_),i in zip(data,ticks,indices,strict=True):
                    image=images[i]
                    pose=body.detect_for_video(image,round(tick*1000/30))
                    if pose.pose_landmarks:
                        r[130:]=[v for q in pose.pose_landmarks[0] for v in (q.x,q.y,q.z,q.visibility)]
                        r[:130]=c.detect(c.hands,image.numpy_view(),r[130:].reshape(33,4)).ravel()
            result[f'{fps}_{hz}_{ms}']=data
    with path.with_suffix('.tmp').open('wb') as f:
        np.savez(f,**result)
    path.with_suffix('.tmp').replace(path)


if __name__=='__main__':
    CACHE.mkdir(parents=True,exist_ok=True)
    with ProcessPoolExecutor(max_workers=16,initializer=c.begin) as pool:
        for i,_ in enumerate(pool.map(track,KEYS),1):
            if i%16==0 or i==len(KEYS): print(i,len(KEYS),flush=True)
