"""Freeze the public CSL-Clinic tail set and extract keypoints locally."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
WORK = ROOT/'.work/test053'
DATA = ROOT/'.work/error040/metadata.csv'
PROTOCOL = 'af1e96727389b2e2e5d36499682bccedd918cf560692be98613658c5ae6b845d'
LABELS = '5803628d13dcaab980d5bca0f16902085632c585f625d19a5ab9ed9a6f3d6c3a'
URL = 'https://huggingface.co/datasets/rzhao/CSL-Clinic/resolve/0fb1a08cadb7065ea49ca81577fed98495ec5314/test/'
WORDS = {'什么':'0109','哪里':'0109','能':'2498','可以':'2498','是':'0198','走':'1887'}


def sha(data):
    return sha256(data).hexdigest()


def fetch(name):
    import requests
    for retry in range(6):
        loc = URL if retry%2==0 else URL.replace('huggingface.co', 'hf-mirror.com')
        try:
            result = requests.get(loc+name,timeout=(8,35))
            result.raise_for_status()
        except requests.RequestException:
            if retry==5:
                raise
            continue
        return result.content


def select():
    assert sha((HERE/'protocol.md').read_bytes())==PROTOCOL
    meta = DATA.read_bytes() if DATA.exists() else fetch('metadata.csv')
    assert sha(meta)==LABELS
    history=HERE.parent/'transfer050/paired050.jsonl'
    prior=map(json.loads,history.read_bytes().splitlines()[1:])
    excluded={int(r['key'][7:]) for r in prior if str(r['key']).startswith('clinic-')}
    assert len(excluded)==7
    for name in ('clinic/windows.csv','newtest052/cases.csv'):
        excluded.update(int(r['row']) for r in csv.DictReader((HERE.parent/name).read_text('utf8').splitlines()))
    assert len(excluded)==46
    positive,controls = [],[]
    for i,r in enumerate(csv.DictReader(io.StringIO(meta.decode('utf-8-sig'))),1):
        g = r['gloss'].split()
        if i in excluded or len(g) not in (4,5):
            continue
        args = dict(row=i,file=r['file_name'],length=len(g),term=g[-1])
        if g[-1] in WORDS:
            assert r['text'].endswith(('?','？')) and not set(g[:-1]) & WORDS.keys()
            positive.append(dict(**args,group='target',action=WORDS[g[-1]]))
        elif not any(t in r['gloss'] or t in r['text'] for t in WORDS):
            controls.append(dict(**args,group='control',action=''))
    sizes=Counter(r['length'] for r in positive)
    assert sizes=={4:18,5:22} and len(controls)==97
    controls.sort(key=lambda r:sha(r['file'].encode()))
    cases=positive.copy()
    for size,n in sizes.items():
        cases.extend([r for r in controls if r['length']==size][:n])
    cases.sort(key=lambda r:r['row'])
    assert len(cases)==len({r['file'] for r in cases})==80
    out=io.StringIO()
    writer=csv.DictWriter(out,fieldnames=list(cases[0]),lineterminator='\n')
    writer.writeheader()
    writer.writerows(cases)
    data=out.getvalue().encode()
    file=HERE/'cases.csv'
    assert file.read_bytes()==data
    print(len(cases),'locked',sha(data),flush=True)
    return cases


def extract(case):
    import av
    import cv2
    import numpy as np
    import replay
    name=f"{case['row']}-tail"
    stat=WORK/(name+'.json')
    if stat.exists():
        item=json.loads(stat.read_bytes())
        assert item['source']==case['file'] and item['sha256']==sha((WORK/'inputs'/name).read_bytes())
        return item
    raw=fetch(case['file'])
    images,ts=[],[]
    with av.open(io.BytesIO(raw)) as video:
        for f in video.decode(video.streams.video[0]):
            a=np.rot90(f.to_ndarray(format='rgb24'),f.rotation//90)
            h,w=a.shape[:2]
            size=min(w//3,h//4)
            x,y=(w-3*size)//2,(h-4*size)//2
            images.append(cv2.resize(a[y:y+4*size,x:x+3*size],(480,640),interpolation=cv2.INTER_LINEAR))
            ts.append(f.time)
    pts=np.array(ts)-ts[0]
    assert np.all(np.diff(pts)>0)
    times=pts[-1]-np.arange(44)/12
    idx=np.searchsorted(pts,times[times>=-1e-9][::-1]+1e-9,side='right')-1
    assert idx[0]>=0 and idx[-1]==len(pts)-1 and np.all(np.diff(idx)>0)
    frames=[images[k] for k in idx]
    data=replay.landmarks(frames)
    assert len(data)==4+len(idx)*262*4 and int.from_bytes(data[:4],'little')==len(idx)
    (WORK/'inputs'/name).write_bytes(data)
    item=dict(source=case['file'],name=name,n=len(pts),duration_s=round(float(pts[-1]),6),
              video_sha256=sha(raw),sha256=sha(data),frames=(idx+1).tolist())
    stat.write_text(json.dumps(item),'utf8')
    print(name,len(idx),'ready',flush=True)
    return item


def collect(cases):
    sys.path.insert(0,str(HERE.parent/'error_sources'))
    import replay
    import cv2
    assert replay.cv.FPS==12
    cv2.setNumThreads(1)
    (WORK/'inputs').mkdir(exist_ok=True,parents=True)
    with ThreadPoolExecutor(5) as pool:
        entries=list(pool.map(extract,cases))
    assert len({r['video_sha256'] for r in entries})==len({r['sha256'] for r in entries})==80
    frozen=map(json.loads,(HERE/'windows.jsonl').read_bytes().splitlines())
    for r,w in zip(entries,frozen,strict=True):
        assert r['name']==str(w['row'])+'-tail' and r['frames']==w['frames']
        assert r['video_sha256']==w['video_sha256'] and r['sha256']==w['input_sha256']
    records=[(r['name'],r['sha256'],r['frames']) for r in entries]
    data=(json.dumps(records)+'\r\n').encode()
    (WORK/'windows.json').write_bytes(data)
    print('windows',sha(data),flush=True)
    return entries


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--extract',action='store_true')
    args=parser.parse_args()
    cases=select()
    if args.extract:
        collect(cases)
