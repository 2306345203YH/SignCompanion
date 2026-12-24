"""Check MediaPipe frame tracking on development data only."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from zipfile import ZipFile
from io import BytesIO
import json
import sys
import time

sys.dont_write_bytecode=True
OUT=Path(__file__).resolve().parent
sys.path.insert(0,str(OUT.parent))
from min_frames import count_active
from extract_points import FRAMES, MODEL, POSE_MODEL, WORK
import numpy as np

WORDS=['1925','2092','5094','1325','5742']
METHODS=['video','image','loose','upper','square','pose','both','best']

def run(mode):
    import mediapipe as mp
    from PIL import Image
    v=mp.tasks.vision
    image_mode=v.RunningMode.IMAGE
    threshold=.3 if mode in ['loose','upper','square','best'] else .5
    h_opts=v.HandLandmarkerOptions(base_options=mp.tasks.BaseOptions(model_asset_path=str(MODEL)),
              running_mode=image_mode,num_hands=2,min_hand_detection_confidence=threshold,
              min_hand_presence_confidence=threshold)
    p_opts=v.PoseLandmarkerOptions(base_options=mp.tasks.BaseOptions(model_asset_path=str(POSE_MODEL)),
              running_mode=image_mode,num_poses=1)
    results=[]
    with v.HandLandmarker.create_from_options(h_opts) as hand, v.PoseLandmarker.create_from_options(p_opts) as body:
        for code in WORDS:
            for person in range(1,9):
                file=f'{person}/{code}'
                hands=np.load(WORK/'points'/f'{file}.npy')
                pose=np.load(WORK/'pose'/f'{file}.npy')
                start=time.perf_counter()
                if mode!='video':
                    with ZipFile(FRAMES/f'{file}.zip') as archive:
                        for i,n in enumerate(sorted(archive.namelist())):
                            image=np.asarray(Image.open(BytesIO(archive.read(n))).convert('RGB'))
                            frame=mp.Image(image_format=mp.ImageFormat.SRGB,data=image)
                            if mode in ['pose','both','best']:
                                det=body.detect(frame)
                                pose[i]=0
                                if det.pose_landmarks:
                                    pose[i]=[(p.x,p.y,p.z,p.visibility) for p in det.pose_landmarks[0]]
                            if mode=='pose': continue
                            hands[i]=0
                            x,y,w,h=0,0,256,256
                            if mode=='upper':h=192
                            if mode in ['square','best']: x,w,h=32,192,192
                            if w!=256 or h!=256:
                                frame=mp.Image(image_format=mp.ImageFormat.SRGB,data=np.ascontiguousarray(image[y:y+h,x:x+w]))
                            detected=hand.detect(frame)
                            for j,(side,points) in enumerate(zip(detected.handedness,detected.hand_landmarks,strict=True)):
                                hands[i,j,:2]=[{'Left':0,'Right':1}[side[0].category_name],side[0].score]
                                hands[i,j,2:]=[f/256 for p in points for f in (p.x*w+x,p.y*h+y,p.z*w)]
                duration=time.perf_counter()-start
                seq=np.column_stack([hands.reshape(len(hands),130),pose.reshape(len(pose),132)])
                active=count_active(seq)
                results.append(dict(word=code,person=person,frames=len(seq),active=active,
                   elapsed_s=round(duration,4)))
    (OUT/f'{mode}.json').write_text(json.dumps(results,indent=2)+'\n')
    return dict(mode=mode,n=len(results),total=sum(a['active'] for a in results),
        ms=round(sum(a['elapsed_s'] for a in results)*1000/sum(a['frames'] for a in results),2),
        usable=sum(a['active']>=2 for a in results),
        per_word={k:sum(a['active']>=2 for a in results if a['word']==k) for k in WORDS})

if __name__=='__main__':
    with ProcessPoolExecutor(max_workers=8) as pool:
        data=list(pool.map(run,METHODS))
    print(json.dumps(data,indent=2))
    (OUT/'summary.json').write_text(json.dumps(data,indent=2)+'\n')
