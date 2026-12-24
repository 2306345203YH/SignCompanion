"""Re-detect target movements after changing green-screen colour and framing, people 1-8 only."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import os
import sys
from zipfile import ZipFile
os.environ['OPENBLAS_NUM_THREADS']='1'
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'tilt'))
from frames import ROOT, FRAMES, POSE_MODEL, cv2, np, create_detector, detect, WORDS, OTHER
from train_recognizer import IDS, EXCLUSIONS

OUT=ROOT/'.work/match038/room'
CODES=IDS[:-1]+EXCLUSIONS
assert IDS[-1]=='9001' and len(CODES)==252


def initialize():
    global detector
    cv2.setNumThreads(1)
    detector=create_detector()


def composite(frame,wall,width,level):
    # Replace the green screen only, using the green excess to soften the edge.
    b,g,r=cv2.split(frame)
    excess=cv2.subtract(g,cv2.max(r,b))
    alpha=np.clip((excess.astype(np.float32)-8)/34,0,1)
    # An upper-body crop with a fixed position for the entire sequence.
    affine=np.float32([[width/256,0,240-width*.5],[0,width/256,level-width*.42]])
    fg=cv2.warpAffine(frame,affine,(480,640))
    mask=cv2.warpAffine(alpha,affine,(480,640),borderValue=1.)[:,:,None]
    return (fg*(1-mask)+wall*mask).astype(np.uint8)


def collect(entry):
    import mediapipe as mp
    person,code,mode=entry
    assert 1<=person<=8 and (code in CODES if mode=='fit' else code in WORDS+OTHER)
    path=OUT/mode/f'{person}-{code}.npy'
    if path.exists():
        points=np.load(path)
        assert points.shape[1:]==(262,) and np.isfinite(points).all()
        return len(points)
    if mode=='fit':
        wall=np.full((640,480,3),174,np.uint8)
        width,level=560,270
    else:
        from skimage.data import brick
        texture=cv2.resize(brick(),(480,640))
        wall=cv2.cvtColor(texture,cv2.COLOR_GRAY2BGR)
        width,level=480,270
    vision=mp.tasks.vision
    options=vision.PoseLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(POSE_MODEL)),
        running_mode=vision.RunningMode.VIDEO,num_poses=1)
    with ZipFile(FRAMES/str(person)/(code+'.zip')) as z, vision.PoseLandmarker.create_from_options(options) as body:
        names=sorted(z.namelist())
        order=np.arange(len(names)) if mode=='fit' else np.pad(
            np.linspace(0,len(names)-1,min(22,len(names))).round().astype(int),(2,2),mode='edge')
        points=np.zeros((len(order),262),np.float32)
        for i,t in enumerate(order):
            frame=cv2.imdecode(np.frombuffer(z.read(names[t]),np.uint8),1)
            bgr=composite(frame,wall,width,level)
            rgb=cv2.cvtColor(bgr,cv2.COLOR_BGR2RGB)
            image=mp.Image(image_format=mp.ImageFormat.SRGB,data=rgb)
            pose=body.detect_for_video(image,2700+i*100 if mode=='fit' else i*83)
            if pose.pose_landmarks:
                points[i,130:]=[v for q in pose.pose_landmarks[0] for v in (q.x,q.y,q.z,q.visibility)]
                points[i,:130]=detect(detector,rgb,points[i,130:].reshape(33,4)).ravel()
    assert np.isfinite(points).all()
    with path.with_suffix('.tmp').open('wb') as f:
        np.save(f,points)
    path.with_suffix('.tmp').replace(path)
    return len(points)


if __name__=='__main__':
    with ProcessPoolExecutor(18,initializer=initialize) as pool:
        for mode,words in [('check',WORDS+OTHER),('fit',CODES)]:
            (OUT/mode).mkdir(parents=True,exist_ok=True)
            keys=[(p,k,mode) for p in range(1,9) for k in words]
            total=0
            for i,n in enumerate(pool.map(collect,keys),1):
                total+=n
                if i%100==0 or i==len(keys):print(mode,i,len(keys),total,flush=True)

