"""Re-detect hands in a square around the upper body. Same crop as HandTracker.java."""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from io import BytesIO
from zipfile import ZipFile
from PIL import Image
import numpy as np
from extract_points import WORK, FRAMES, MODEL, target

OUT = WORK/'upper_hands'


def create_detector():
    import mediapipe as mp
    vision=mp.tasks.vision
    return vision.HandLandmarker.create_from_options(vision.HandLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(MODEL)),
        running_mode=vision.RunningMode.IMAGE, num_hands=2,
        min_hand_detection_confidence=.30, min_hand_presence_confidence=.30))


def detect(detector, rgb, pose):
    import mediapipe as mp
    result=np.zeros((2,65),np.float32)
    if min(pose[11,3],pose[12,3]) < .5:
        return result
    height,width=rgb.shape[:2]
    left,right=pose[11,:2]*[width,height],pose[12,:2]*[width,height]
    cx,cy=(left+right)/2
    size=min(width,height,int(3.25*np.linalg.norm(left-right)+.5))
    if size<32: return result
    x=max(0,min(width-size,int(cx-.5*size+.5)))
    y=max(0,min(height-size,int(cy-.5*size+.5)))
    crop=np.ascontiguousarray(rgb[y:y+size,x:x+size])
    detection=detector.detect(mp.Image(image_format=mp.ImageFormat.SRGB,data=crop))
    for j,(side,hand) in enumerate(zip(detection.handedness,detection.hand_landmarks,strict=True)):
        result[j,:2]=[{'Left':0,'Right':1}[side[0].category_name],side[0].score]
        result[j,2:]=[v for q in hand for v in ((q.x*size+x)/width,(q.y*size+y)/height,q.z*size/width)]
    return result


def initialize():
    global tracker
    tracker=create_detector()


def process(path):
    output=OUT/path.relative_to(FRAMES).with_suffix('.npy')
    pose=np.load(target(path,True))
    with ZipFile(path) as archive:
        files=sorted(archive.namelist())
        assert len(files)==len(pose)
        landmarks=np.zeros((len(files),2,65),dtype=np.float32)
        for i,name in enumerate(files):
            with Image.open(BytesIO(archive.read(name))) as frame:
                landmarks[i]=detect(tracker,np.asarray(frame.convert('RGB')),pose[i])
    output.parent.mkdir(parents=True,exist_ok=True)
    tmp=output.with_suffix('.tmp')
    with tmp.open('wb') as stream: np.save(stream,landmarks,allow_pickle=False)
    tmp.replace(output)
    return len(files)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--workers',type=int,default=10)
    parser.add_argument('--test',action='store_true')
    parser.add_argument('--extra',type=str,help='Extract only a supplementary list in tools/research')
    args=parser.parse_args()
    from train_recognizer import HERE, SOURCE_IDS
    codes=SOURCE_IDS-{'5400'}
    if args.extra:
        codes=set((HERE/args.extra).read_text().split())
    elif args.test:
        for subset in ('unseen.txt','novel_031.txt','blind_033.txt'):
            codes.update((HERE/subset).read_text().split())
    people=[9,10] if args.test else range(1,9)
    pending=[FRAMES/str(p)/(k+'.zip') for k in sorted(codes) for p in people if not (OUT/str(p)/(k+'.npy')).exists()]
    with ProcessPoolExecutor(max_workers=args.workers,initializer=initialize) as pool:
        total=0
        jobs=[pool.submit(process,path) for path in pending]
        for i,job in enumerate(as_completed(jobs),1):
            total+=job.result()
            if i%100==0 or i==len(jobs): print(i,len(jobs),total,flush=True)
