"""Replay unseen CSL-Clinic endings, and check their sentences separately."""
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import argparse
import csv
import io
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import av
import cv2
import numpy as np
import requests

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
WORK=ROOT/'.work/newtest052'
BASE=ROOT/'.work/before_052'
sys.path.insert(0,str(HERE.parent/'error_sources'))
import paired046 as replay

PROTOCOL='649bd2c817d4857330b78928b0c77a05ae14aaed8e8d86d39986a9710fabbf28'
CASES='8d038a6bd97c0f0c054388505529bbbe676752700695885f6677be136517ff9c'
FILES=('Scripts/SignRecognizer.cs','Resources/SignModel.bytes','StreamingAssets/catalog/sign_catalog_300.json')
OLD={'SignRecognizer.cs':'643d2d8e4d265d9e915ee122c6c6e2f866e109d28679fc5021d28e28b6df2fe6',
     'SignModel.bytes':'8dd4d7b1aef749e0fd7720fe07882aa4bf09c2d0ef52bd1877c9f78d2f68c07f',
     'sign_catalog_300.json':'7191e52bdf12072c3fd95b7a3c7a027d09ddb36f0bf362fab96ea36ed81a1aae'}


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def checked_rows():
    assert digest(HERE/'protocol.md')==PROTOCOL and digest(HERE/'cases.csv')==CASES
    rows=list(csv.DictReader((HERE/'cases.csv').read_text('utf8').splitlines()))
    assert len(rows)==len({r['sha256'] for r in rows})==34
    assert Counter(r['group'] for r in rows)==dict(match=26,variant=5,context=2,unclear=1)
    history=HERE.parent/'transfer050/paired050.jsonl'
    assert digest(history)=='1dd7431cc1406ac7c77e4f3cb91266415f1a7c119d60ef920ba82093c640e06a'
    assert not {json.loads(s)['sha256'] for s in history.read_bytes().splitlines()[1:]} & {r['sha256'] for r in rows}
    return rows


def fetch(path, expected):
    for i in range(6):
        host='hf-mirror.com' if i%2==0 else 'huggingface.co'
        try:
            response=requests.get(replay.cv.CL.replace('huggingface.co',host)+path,timeout=(8,35))
            response.raise_for_status()
        except requests.RequestException:
            if i==5:
                raise
            continue
        assert sha256(response.content).hexdigest()==expected,path
        return response.content


def verify_selection(rows):
    assets=BASE/'unity/Assets'
    words=defaultdict(set)
    for name,h in [('sign_catalog_300.json',OLD['sign_catalog_300.json']),
                   ('senses.json','4f1a8e23aec0dca76f52ebe21ec587630473e9602f80f7e908039d655c21738c')]:
        catalog=assets/'StreamingAssets/catalog'/name
        assert digest(catalog)==h
        for r in json.loads(catalog.read_bytes())['records']:
            if r['recognition_id']:
                for key in ('term','gloss'):
                    words[r[key]].add(r['recognition_id'])
    used=set(replay.cv.CLINIC)
    used.update(int(r['row']) for r in csv.DictReader(replay.greetings.WINDOWS.read_text('utf8').splitlines()))
    assert len(used)==12
    labels=fetch('metadata.csv',replay.greetings.LABELS)
    selected=[]
    for i,r in enumerate(csv.DictReader(io.StringIO(labels.decode('utf-8-sig'))),1):
        gloss=r['gloss'].split()
        if len(gloss) in (2,3) and i not in used and words[gloss[-1]]:
            selected.append((str(i),r['file_name'],gloss[-1]))
    for r,target in zip(rows,selected,strict=True):
        assert (r['row'],r['file'],r['term'])==target
        assert r['action'] in words[r['term']]
        assert len(words[r['term']])==1 or r['group']=='context'
        assert digest(assets/'CSL'/(r['action']+'.mp4'))==r['reference']


def extract(row):
    raw=fetch(row['file'],row['sha256'])
    assert len(raw)==int(row['bytes'])
    with av.open(io.BytesIO(raw)) as v:
        s=v.streams.video[0]
        images, ts=[], []
        for f in v.decode(s):
            a=np.rot90(f.to_ndarray(format='rgb24'),f.rotation//90)
            h,w=a.shape[:2]
            size=min(w//3,h//4)
            x,y=(w-3*size)//2,(h-4*size)//2
            images.append(cv2.resize(a[y:y+4*size,x:x+3*size],(480,640),interpolation=cv2.INTER_LINEAR))
            ts.append(f.time)
        pts=np.asarray(ts)-ts[0]
        assert len(pts)==int(row['n']) and np.all(np.diff(pts)>0)
        duration=float(pts[-1]+1/s.average_rate)
    first,last=int(row['first']),int(row['last'])
    assert 1<=first<last<len(pts)
    start=max(0,(duration-3.6)/2)
    for window,lo,hi in [('word',pts[first-1],pts[last]),('sentence',start,start+min(duration,3.6))]:
        idx=np.searchsorted(pts,lo+np.arange(0,hi-lo-1e-9,1/12),side='right')-1
        assert idx[0]>=0 and np.all(np.diff(idx)>0)
        if window=='word':
            assert idx[0]+1==first and idx[-1]<last
        data=replay.replay.landmarks([images[i] for i in idx])
        name=f"{row['row']}-{window}"
        (WORK/'inputs'/name).write_bytes(data)
        yield (name,sha256(data).hexdigest(),(idx+1).tolist())


def collect(r):
    out=list(extract(r))
    print(r['row'],'ready',flush=True)
    return out


def inputs(rows):
    verify_selection(rows)
    cv2.setNumThreads(1)
    (WORK/'inputs').mkdir(exist_ok=True,parents=True)
    with ThreadPoolExecutor(4) as pool:
        records=[v for group in pool.map(collect,rows) for v in group]
    assert len(records)==68
    (WORK/'windows.json').write_bytes((json.dumps(records)+'\r\n').encode())
    print('Window digest',digest(WORK/'windows.json'))


def run(project,path,rows):
    project=project.resolve()
    hashes={Path(p).name:digest(project/'unity/Assets'/p) for p in FILES}
    if project==BASE:
        assert hashes==OLD
    index=WORK/'windows.json'
    assert digest(index)=='dcb89a35634aaef932ee9ff3d19988648fe73559386defc808c21b964bc04448'
    streams=json.loads(index.read_bytes())
    assert len(streams)==68
    header=dict(build=hashes,windows=digest(index),cases=CASES,protocol=PROTOCOL)
    with TemporaryDirectory(dir=WORK) as tmp,replay.build(project,Path(tmp)/'test',hashes,True) as worker:
        with path.open('x',encoding='utf8',newline='\n') as out:
            print(json.dumps(header),file=out)
            for row in rows:
                for window in ('word','sentence'):
                    name,h,frames=streams.pop(0)
                    assert name==f"{row['row']}-{window}"
                    data=(WORK/'inputs'/name).read_bytes()
                    assert sha256(data).hexdigest()==h
                    result,=replay.replay.classify([worker],data)
                    assert result['decision']['n']==len(frames)
                    outrow=dict(row=int(row['row']),window=window,group=row['group'],action=row['action'],
                                input_sha256=h,frames=frames,**result)
                    print(json.dumps(outrow,ensure_ascii=False),file=out)
        worker.stdin.close()
        assert worker.wait()==0
    print(path,digest(path))


if __name__=='__main__':
    arg=argparse.ArgumentParser(description=__doc__)
    arg.add_argument('--extract',action='store_true')
    arg.add_argument('--project',type=Path,default=BASE)
    arg.add_argument('--output',type=Path)
    args=arg.parse_args()
    data=checked_rows()
    if args.extract:
        inputs(data)
    if args.output:
        run(args.project,args.output,data)
