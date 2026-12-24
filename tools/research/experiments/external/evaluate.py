"""Frozen cross-corpus probe. No training, per-item trimming, retries by score or media cache."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
from concurrent.futures import ThreadPoolExecutor

import av
import cv2
import numpy as np
import requests

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
sys.path.insert(0,str(HERE.parents[1]))
from extract_hands import create_detector, detect
from extract_points import MODEL, POSE_MODEL
import mediapipe as mp

TF='https://raw.githubusercontent.com/woshisad159/TFNet/ee7cb6a253a711e8f3699a1e8e0943179268060c/data/CE-CSL/'
CE='https://huggingface.co/datasets/freshlittlelemon/CE-CSL/resolve/46756d780b2360923642c09ac036b5d4969c1b4f/'
CL='https://huggingface.co/datasets/rzhao/CSL-Clinic/resolve/0fb1a08cadb7065ea49ca81577fed98495ec5314/test/'
# Source ID, literal gloss (terminal punctuation omitted), expected recognition ID.
CASES=[
    ('B00744','你/好','9001'),('K04315','谢谢','1325'),('L04919','谢谢','1325'),
    ('C01372','再见','4046'),('G03407','打扰','4923'),
    ('A00078','不喜欢','1201'),('A00079','坏','1688'),('D01526','可以','2498'),
    ('D01738','坏','1688'),('D01742','生气','4444'),('D01794','好','2092'),
]
CLINIC={115:'甲状腺',287:'耳软骨隆鼻',409:'乙肝',452:'过敏',492:'怀孕',462:'我知道 谢谢您',172:'钱 多少'}
FPS=12
WINDOW=3.6


def get(url):
    response=requests.get(url,timeout=(10,60))
    response.raise_for_status()
    return response.content


def metadata(url):
    return list(csv.DictReader(io.StringIO(get(url).decode('utf-8-sig'))))


def sources(greeting):
    labels=metadata(TF+'train.csv')
    for key,gloss,target in (CASES[:1] if greeting else CASES):
        row=labels[int(key[1:])-1]
        assert row['Number']=='train-'+key[1:] and row['Translator']==key[0]
        assert row['Gloss']==gloss+'/。' and row['Note']==''
        yield key,target,CE+'video/train/'+key[0]+'/'+row['Number']+'.mp4'
    if not greeting:
        rows=metadata(CL+'metadata.csv')
        assert len(rows)==500
        for index,gloss in CLINIC.items():
            row=rows[index-1]
            assert row['gloss']==gloss
            yield f'clinic-{index}',None,CL+row['file_name']


def decode(raw):
    # Preserve aspect, taking the central phone-shaped region without moving it to follow hands.
    images=[]
    times=[]
    with av.open(io.BytesIO(raw)) as video:
        s=video.streams.video[0]
        for frame in video.decode(s):
            rgb=np.rot90(frame.to_ndarray(format='rgb24'),frame.rotation//90)
            h,w=rgb.shape[:2]
            size=min(h//4,w//3)
            x,y=(w-size*3)//2,(h-size*4)//2
            images.append(cv2.resize(rgb[y:y+size*4,x:x+size*3],(480,640),interpolation=cv2.INTER_LINEAR))
            times.append(frame.time)
        duration=float(times[-1]-times[0]+1/s.average_rate)
    pts=np.asarray(times)-times[0]
    assert (np.diff(pts)>0).all()
    windows={'phone':(max(0,(duration-WINDOW)/2),min(duration,WINDOW))}
    if duration>WINDOW:
        windows['whole']=(0,duration)
    return dict(width=w,height=h,frames=len(images),seconds=round(duration,5)),{
        key: [images[i] for i in np.searchsorted(pts,start+np.arange(0,span,1/FPS),side='right')-1]
        for key,(start,span) in windows.items()}


def measure(frames,folder):
    vision=mp.tasks.vision
    options=vision.PoseLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(POSE_MODEL)),
        running_mode=vision.RunningMode.VIDEO,num_poses=1)
    seq=np.zeros((len(frames),262),dtype='<f4')
    with create_detector() as hands, vision.PoseLandmarker.create_from_options(options) as body:
        for i,rgb in enumerate(frames):
            image=mp.Image(image_format=mp.ImageFormat.SRGB,data=rgb)
            pose=body.detect_for_video(image,round(i*1000/FPS))
            if pose.pose_landmarks:
                seq[i,130:]=[v for p in pose.pose_landmarks[0] for v in (p.x,p.y,p.z,p.visibility)]
                seq[i,:130]=detect(hands,rgb,seq[i,130:].reshape(33,4)).ravel()
    output=subprocess.check_output(['dotnet',folder/'bin/Release/net8.0/Replay.dll',folder/'SignModel.bytes'],
                                   input=struct.pack('<i',len(seq))+seq.tobytes(),cwd=folder)
    return json.loads(output)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report',required=True)
    parser.add_argument('--snapshot',type=Path)
    parser.add_argument('--greeting',action='store_true')
    args=parser.parse_args()
    if not re.fullmatch('[A-Za-z0-9_-]+',args.report):
        parser.error('use a short report name without the extension')
    dest=HERE/(args.report+'.json')
    if dest.exists():
        raise FileExistsError(dest)
    assets=ROOT/'unity/Assets'
    paths=[assets/'Scripts/SignRecognizer.cs',assets/'Resources/SignModel.bytes',ROOT/'content/sign_catalog_300.json']
    if args.snapshot:
        paths=[args.snapshot/p.name for p in paths]
    cv2.setNumThreads(1)
    with TemporaryDirectory(dir=ROOT/'.work') as tmp:
        folder=Path(tmp)
        for path in [*paths,HERE/'Replay.cs']:
            shutil.copy(path,folder)
        (folder/'Replay.csproj').write_text('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup>'
            '<OutputType>Exe</OutputType><TargetFramework>net8.0</TargetFramework></PropertyGroup></Project>')
        subprocess.run(['dotnet','build','-c','Release','--nologo'],cwd=folder,check=True)
        records=json.loads((folder/paths[2].name).read_text('utf8'))['records']
        terms={}
        for r in records:
            if r['recognition_id']:
                terms.setdefault(r['recognition_id'],[]).append(r['term'])
        report=dict(fps=FPS,seconds=WINDOW,size=[480,640],labels=len(terms),
                    sha256={p.name:digest(p) for p in [*folder.glob('*.cs'),folder/paths[1].name,folder/paths[2].name,
                            MODEL,POSE_MODEL,HERE.parents[1]/'extract_hands.py',Path(__file__)]},
                    versions=dict(mediapipe=mp.__version__,av=av.__version__,opencv=cv2.__version__),
                    items=[])
        with ThreadPoolExecutor(3) as pool:
            work=[(key,target,pool.submit(get,url)) for key,target,url in sources(args.greeting)]
            for key,target,request in work:
                item=dict(key=key,expected=target)
                report['items'].append(item)
                try:
                    raw=request.result()
                except requests.RequestException as ex:
                    item['unavailable']=type(ex).__name__
                    if ex.response is not None: item['status']=ex.response.status_code
                    print(item,flush=True)
                    continue
                item['sha256']=hashlib.sha256(raw).hexdigest()
                item['source'],windows=decode(raw)
                for name,frames in windows.items():
                    result=measure(frames,folder)
                    prediction=result['predict']
                    result['terms']=terms[prediction] if prediction else []
                    result['match']=prediction==target
                    item[name]=result
                print(item,flush=True)
        with dest.open('x',encoding='utf8') as f:
            json.dump(report,f,ensure_ascii=False,indent=2)
            f.write('\n')


if __name__=='__main__':
    main()
