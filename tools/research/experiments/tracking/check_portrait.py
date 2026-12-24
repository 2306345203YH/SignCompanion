"""Synthetic camera stress test using complete image frames. No live camera involved."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys
from zipfile import ZipFile

import numpy as np
from PIL import Image

OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(OUT.parents[1]))
from train_recognizer import HERE, MODEL, IDS, replay
from evaluate_recognizer import metrics
from extract_points import FRAMES, POSE_MODEL
from extract_hands import create_detector, detect


def initialize():
    global hands
    hands = create_detector()


def track(key):
    import mediapipe as mp
    person, code = key
    vision = mp.tasks.vision
    opts = vision.PoseLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(POSE_MODEL)),
        running_mode=vision.RunningMode.VIDEO, num_poses=1)
    with ZipFile(FRAMES / str(person) / (code+'.zip')) as z:
        frames = sorted(z.namelist())
        # Fit one complete sign inside a 36-frame window, with rest before and after.
        idx = np.linspace(0,len(frames)-1,min(28,len(frames))).round().astype(int)
        start = 5
        keep = slice(start, start+len(idx))
        order = np.pad(idx,(start,36-keep.stop),mode='edge')
        data = np.zeros((36,262), np.float32)
        with vision.PoseLandmarker.create_from_options(opts) as pose:
            for t,i in enumerate(order):
                with Image.open(BytesIO(z.read(frames[i]))) as src:
                    rgb = np.array(src.convert('RGB').resize((480,480),Image.Resampling.BILINEAR))
                rgb = np.pad(rgb,((80,80),(0,0),(0,0)))
                image = mp.Image(image_format=mp.ImageFormat.SRGB,data=rgb)
                body = pose.detect_for_video(image,t*100)
                if body.pose_landmarks:
                    data[t,130:] = [v for q in body.pose_landmarks[0] for v in (q.x,q.y,q.z,q.visibility)]
                    data[t,:130] = detect(hands,rgb,data[t,130:].reshape(33,4)).ravel()
    return data, data[keep]


if __name__=='__main__':
    words = [k for k in IDS if k!='9001']
    outside = (HERE/'unseen.txt').read_text().split()+(HERE/'novel_031.txt').read_text().split()
    samples = [(p,k) for p in (9,10) for k in words+outside]
    with ProcessPoolExecutor(max_workers=18,initializer=initialize) as pool:
        clips = []
        for i,pair in enumerate(pool.map(track,samples),1):
            clips.append(pair)
            if i%100==0: print(i,len(samples),flush=True)
    truth = np.array([k for _,k in samples])
    known = np.isin(truth,words)
    result = dict(model_sha256=sha256(MODEL.read_bytes()).hexdigest(),width=480,height=640,
                  fps=10,frames=36,outside=int((~known).sum()))
    for j,variant in enumerate(['whole_window','action_only']):
        sequences = [c[j] for c in clips]
        output = replay(sequences,MODEL,aspect=.75)
        if variant=='whole_window':
            too_short = np.array([np.sum(np.min(x[:,[177,181]],axis=1)>=.5)<8 for x in sequences])
            output['accepted'][too_short] = False
            result['insufficient_body'] = int(too_short.sum())
        result[variant] = dict(isolated=metrics(output[known],truth[known]),
                               false_alarms=int(output['accepted'][~known].sum()))
    (OUT/'portrait.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result)
