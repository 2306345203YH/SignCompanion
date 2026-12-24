"""Compare hard cuts of intact NationalCSL-DP image runs, no duplicated or generated frames."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys
from zipfile import ZipFile
import cv2
import numpy as np

sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
OUT=ROOT/'.work/greeting'
sys.path.insert(0,str(HERE.parents[1]))
from check_playback_signs import track, MODEL

# One-based frame ranges, both ends included. All use the same person for both signs.
CUTS={
    'original':(1,7,13,5,11),
    '01':(1,7,12,7,11),
    '01b':(1,7,12,6,11),
    '02':(2,4,8,5,9),
    '03':(3,2,5,5,10),
    '03b':(3,2,6,5,10),
    '04':(4,3,7,6,9),
    '05':(5,4,9,4,11),
    '05b':(5,4,9,5,11),
    '05c':(5,4,10,4,11),
    '05d':(5,5,10,4,11),
    '05e':(5,5,10,4,10),
    '05f':(5,5,9,4,10),
    '05g':(5,5,9,4,11),
    '05h':(5,4,10,4,10),
    '05i':(5,4,9,4,10),
    '05j':(5,4,9,4,12),
    '06':(6,4,7,6,9),
    '07':(7,3,6,7,10),
    '07b':(7,3,7,6,10),
    '07c':(7,2,7,6,11),
    '07d':(7,2,7,6,10),
    '07e':(7,3,7,6,11),
    '08':(8,4,8,7,10),
    '08b':(8,4,8,6,10),
}


def encode(tag):
    person,a,b,c,d=CUTS[tag]
    assert 1<=person<=8
    frames=[]
    for key,start,end in [('1925',a,b),('2092',c,d)]:
        with ZipFile(ROOT/f'.work/csl/{person}/{key}.zip') as z:
            for i in range(start,end+1):
                image=cv2.imdecode(np.frombuffer(z.read(f'{i:05d}.jpg'),np.uint8),1)
                assert image.shape==(256,256,3)
                frames.append(image)
    output=OUT/f'{tag}.mp4'
    subprocess.run(['ffmpeg','-loglevel','error','-y','-f','rawvideo','-s','256x256','-pix_fmt','bgr24','-r','6','-i','pipe:0',
                    '-an','-c:v','libx264','-threads','1','-pix_fmt','yuv420p','-crf','15','-profile:v','baseline',
                    '-movflags','+faststart',str(output)],input=np.asarray(frames).tobytes(),check=True)
    reader=cv2.VideoCapture(str(output))
    for x in frames:
        ok,img=reader.read()
        assert ok and np.mean(cv2.absdiff(img,x))<9
    assert not reader.read()[0]
    reader.release()
    if tag in ('original','05','05c','05j','07b','07c'):
        cols={10:5,12:6,14:7,15:5}[len(frames)]
        for suffix,filter_ in [('', ''), ('-close','crop=110:140:60:54,scale=220:280,')]:
            subprocess.run(['ffmpeg','-loglevel','error','-y','-i',str(output),
                            '-vf',f'{filter_}tile={cols}x{len(frames)//cols}',
                            '-frames:v','1',str(OUT/f'{tag}{suffix}.png')],check=True)
    return track(output)


def main():
    OUT.mkdir(exist_ok=True)
    src=ROOT/'unity/Assets/Scripts/SignRecognizer.cs'
    shutil.copy(src,OUT)
    shutil.copy(HERE.parent/'tracking/GeometryCheck.cs',OUT)
    (OUT/'Compare.csproj').write_text('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup>'
        '<OutputType>Exe</OutputType><TargetFramework>net8.0</TargetFramework></PropertyGroup></Project>')
    subprocess.run(['dotnet','build','-c','Release','--nologo'],cwd=OUT,check=True)
    with ProcessPoolExecutor(max_workers=5) as pool:
        sequences=list(pool.map(encode,CUTS))
    with (OUT/'frames.dat').open('wb') as f:
        for seq in sequences:
            for i in range(-1,len(seq)):
                data=seq if i<0 else np.delete(seq,i,axis=0)
                f.write(struct.pack('<fi',1.,len(data)))
                f.write(data.astype('<f4').tobytes())
    raw=subprocess.check_output(['dotnet',OUT/'bin/Release/net8.0/Compare.dll',MODEL,OUT/'frames.dat'],cwd=OUT)
    report=dict(model=sha256(MODEL.read_bytes()).hexdigest(),classifier=sha256(src.read_bytes()).hexdigest(),items=[])
    rows=iter(map(json.loads,raw.splitlines()))
    for (tag,(person,a,b,c,d)),seq in zip(CUTS.items(),sequences,strict=True):
        baseline=next(rows)
        dropped=[next(rows)['predict'] for _ in seq]
        centres=seq[:,130:].reshape(len(seq),33,4)[:,16,:2]*256
        motion=np.linalg.norm(centres[1:]-centres[:-1],axis=1)
        item=dict(tag=tag,person=person,first=[a,b],second=[c,d],frames=len(seq),
                  wrist_y=np.rint(centres[:,1]).astype(int).tolist(),seam_px=round(float(motion[b-a]),1),
                  drop_hits=dropped.count('9001'),drop_predictions=dropped,**baseline)
        print(item)
        report['items'].append(item)
    assert not list(rows)
    (HERE/'results.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf8')


if __name__=='__main__':
    main()
