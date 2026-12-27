"""Re-detect both hands and body continuously from checked-in 6 fps clips."""
from pathlib import Path
import sys

import cv2
import numpy as np

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root/'tools/research'))
from extract_hands import create_detector, detect
from extract_points import POSE_MODEL
import mediapipe as mp

work = root/'.work/phrase060/portrait'
work.mkdir(parents=True,exist_ok=True)
vision = mp.tasks.vision
options = vision.PoseLandmarkerOptions(
    base_options=mp.tasks.BaseOptions(model_asset_path=str(POSE_MODEL)),
    running_mode=vision.RunningMode.VIDEO, num_poses=1)

def video(code):
    capture = cv2.VideoCapture(str(root/f'unity/Assets/CSL/{code}.mp4'))
    assert capture.get(cv2.CAP_PROP_FPS)==6
    frames = []
    while True:
        ok,bgr = capture.read()
        if not ok:
            break
        frame = cv2.resize(bgr,(480,480),interpolation=cv2.INTER_LINEAR)
        frames.append(cv2.copyMakeBorder(frame,80,80,0,0,cv2.BORDER_CONSTANT))
    capture.release()
    return frames

helping=video('5094')
greeting=video('1925-2092')
thanks=video('1325')
with create_detector() as hands, vision.PoseLandmarker.create_from_options(options) as pose:
    t=0
    # Show one hand, raise both, lower them, then sign three words with pauses.
    for name,seq in [('calibrate',thanks[5:9]+helping[4:7]+helping[6:7]*2),
                     ('rest',helping[7:]+helping[-1:]*4),('thanks',thanks),
                     ('help',helping+helping[-1:]*5),('hello',greeting+greeting[-1:]*4)]:
        rows=[]
        for i,bgr in enumerate(seq):
            rgb=cv2.cvtColor(bgr,cv2.COLOR_BGR2RGB)
            frame=mp.Image(image_format=mp.ImageFormat.SRGB,data=rgb)
            body=pose.detect_for_video(frame,round(t*1000/6))
            t+=1
            if not body.pose_landmarks:
                raise RuntimeError(f'Missing torso in {name} frame {i}')
            pts=np.array([(p.x,p.y,p.z,p.visibility) for p in body.pose_landmarks[0]],np.float32)
            found=detect(hands,rgb,pts)
            rows.append(np.concatenate([found.ravel(),pts.ravel()]))
            # Unity receives landscape pixels plus a clockwise 90 degree orientation.
            if not cv2.imwrite(str(work/f'{name}-{i}.png'),cv2.rotate(bgr,cv2.ROTATE_90_COUNTERCLOCKWISE)):
                raise OSError(f'Unable to save {name} frame {i}')
        rows=np.array(rows,dtype='<f4')
        rows.tofile(work/(name+'.bin'))
        print(name,len(rows),'frames')
