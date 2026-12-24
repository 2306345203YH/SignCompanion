"""Feed encoded demonstrations back into both detectors without using cached landmarks.
In-sample playback sanity check only. Do not count this as accuracy on new signers.
"""
from concurrent.futures import ProcessPoolExecutor
import csv
import json
from train_recognizer import ROOT, HERE, MODEL, replay
from extract_points import POSE_MODEL
from extract_hands import create_detector, detect
import numpy as np


def track(path):
    import cv2
    import mediapipe as mp
    vision = mp.tasks.vision
    cv2.setNumThreads(1)
    pose = vision.PoseLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(POSE_MODEL)),
        running_mode=vision.RunningMode.VIDEO, num_poses=1)
    video=cv2.VideoCapture(str(path))
    if not video.isOpened(): raise ValueError(path)
    frames=[]
    with create_detector() as h, vision.PoseLandmarker.create_from_options(pose) as p:
        while True:
            ok, frame = video.read()
            if not ok: break
            image=mp.Image(image_format=mp.ImageFormat.SRGB,data=cv2.cvtColor(frame,cv2.COLOR_BGR2RGB))
            stamp=round(1000*len(frames)/video.get(cv2.CAP_PROP_FPS))
            body=p.detect_for_video(image,stamp)
            row=np.zeros(262,dtype=np.float32)
            if body.pose_landmarks:
                row[130:]=[v for q in body.pose_landmarks[0] for v in (q.x,q.y,q.z,q.visibility)]
                row[:130]=detect(h,image.numpy_view(),row[130:].reshape(33,4)).ravel()
            frames.append(row)
    if len(frames)!=int(video.get(cv2.CAP_PROP_FRAME_COUNT)): raise ValueError(path)
    video.release()
    return np.array(frames)


if __name__=='__main__':
    catalog=json.loads((ROOT/'content/sign_catalog_300.json').read_text('utf8'))['records']
    files={r['recognition_id']:r['video_file'] for r in catalog if r['recognition_id']}
    other=[r for r in catalog if not r['recognition_id'] and r['video_file'].startswith('CSL/')]
    assert len(files)==237 and len(other)==25
    assert len(set(files.values()) | {r['video_file'] for r in other})==262
    with ProcessPoolExecutor(max_workers=6) as pool:
        clips=list(pool.map(track,[ROOT/'unity/Assets'/path for path in files.values()]))
        extra=list(pool.map(track,[ROOT/'unity/Assets'/r['video_file'] for r in other]))
    result=replay(clips,MODEL)
    names={key:' / '.join(e['term'] for e in catalog if e['recognition_id']==key) for key in files}
    with (HERE/'playback_checks.csv').open('w',encoding='utf-8-sig',newline='') as out:
        writer=csv.writer(out)
        writer.writerow(['示范词','视频文件','总帧数','模型输出','结果'])
        for code,clip,row in zip(files,clips,result,strict=True):
            best=row['top'][0].decode()
            writer.writerow([names[code],files[code],len(clip),names[best] if row['accepted'] else '',
                             '重试' if not row['accepted'] else '正确' if code==best else '误答'])
    # No exact class for these clips. Never count a partial match as correct.
    names['9001']='问候'
    with (HERE/'playback_unmapped.csv').open('w',encoding='utf-8-sig',newline='') as out:
        writer=csv.writer(out)
        writer.writerow(['示范词','视频文件','总帧数','直接提示','未确认时的两个候选'])
        for entry,clip,row in zip(other,extra,replay(extra,MODEL),strict=True):
            first,second=[names[k.decode()] for k in row['top'][:2]]
            writer.writerow([entry['term'],entry['video_file'],len(clip),first if row['accepted'] else '',
                             first+'、'+second if row['compare'] else ''])
