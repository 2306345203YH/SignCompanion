"""Detect once, compare multiple classifiers on the same in-memory input. No video/landmark export."""
from concurrent.futures import ProcessPoolExecutor, as_completed
from contextlib import ExitStack
from hashlib import sha256
import argparse
import csv
import json
from pathlib import Path
import sys
import time
from tempfile import TemporaryDirectory

import requests

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
WORK = ROOT/'.work/greetings051'
sys.path.insert(0,str(HERE.parent/'greetings050'))
import paired050 as prev
from paired050 import ctrl,base,samples,cv

BASE = ROOT/'.work/before_051'
OLD = {**prev.NEW,'sign_catalog_300.json':'7191e52bdf12072c3fd95b7a3c7a027d09ddb36f0bf362fab96ea36ed81a1aae'}
LOCK = {'natural':'92f284ca8845f740f51f43575f5a6cfda1deaab4200bf2976a0121e74714dda4',
        '12':'b354e42fb6c795cc62425aced78686ff29d0a27c12c63bb7c5a16aa20971e715',
        '24':'2ec4a25733e76d646c652c7a773daddf889d588c5394ca937c29074b20426b91'}
EXTRA = '18e7c7e905aca12af52284876692b2ceea5f6408ca97ac9baffe31fcbb7ca708'


def key(row):
    if 'key' in row:
        return row['key'],row['window'],row['side']
    return row['number'],row['fps']


def reference():
    known = {}
    for group,digest in LOCK.items():
        path = prev.HERE/(group+'.jsonl')
        assert cv.digest(path)==digest
        for r in prev.load(path):
            known[key(r)] = r
    assert len(known)==404
    return known


def extract(row):
    if 'key' in row:
        return prev.detect(row,12)
    source,features = ctrl.measure(prev.retry(row))
    return [(dict(number=row['number'],kind=row['kind'],fps=fps,source=source),data)
            for fps,data in zip(ctrl.RATES,features,strict=True)]


def collect():
    known = reference()
    natural = samples.cases()
    samples.verify_labels(natural)
    path = HERE/'extra.csv'
    assert cv.digest(path)==EXTRA
    extra = list(csv.DictReader(path.read_text('utf8').splitlines()))
    rows = natural+ctrl.sample.cases()+extra
    results = {}
    with ProcessPoolExecutor(9) as pool:
        # Short network failures must not invalidate already checked inputs.
        for attempt in range(4):
            pending = []
            jobs = {pool.submit(extract,r):r for r in rows}
            for job in as_completed(jobs):
                row = jobs[job]
                try:
                    items = job.result()
                except requests.RequestException as err:
                    print('retry',row['video'],type(err).__name__,flush=True)
                    pending.append(row)
                    continue
                for meta,data in items:
                    k = key(meta)
                    assert k not in results
                    digest = sha256(data).hexdigest()
                    if k in known:
                        ref = known[k]
                        assert all(ref[name]==v for name,v in meta.items())
                        assert digest==ref['input_sha256'],k
                    results[k] = dict(**meta,input_sha256=digest),data
                print('extracted',len(results),key(items[0][0]),flush=True)
            rows = pending
            if not pending:
                break
    assert len(results)==450 and known.keys()<=results.keys()
    return results


def rates(row):
    import rates as timing
    timing.RATES = (16,20,24)
    return [(meta,timing.track(meta,images)) for meta,images in timing.decode(row,prev.retry(row))]


def collect_rates():
    natural = [row for row in samples.cases() if row['label'] not in ('side','unclear')]
    assert len(natural)==14
    expected = {}
    for name,digest in [('direction.jsonl','5ef6725b86b1425419e49f77cefb2296075abcd071284cc9edcadde2ae088b5e'),
                        ('rates.jsonl','906cbd44e1d3fe2cc3ac27f15e9e05b314b4a43299f939da59f48cac6c243bd2')]:
        path = prev.fast.HERE/name
        assert cv.digest(path)==digest
        for r in prev.load(path):
            if r.get('rate') in (16,20,24) and r.get('mode','normal')=='normal':
                expected[r['key'],r['window'],r['rate']] = r
    out = {}
    with ProcessPoolExecutor(5) as pool:
        for results in pool.map(rates,natural):
            for meta,data in results:
                k = meta['key'],meta['window'],meta['hz']
                ref = expected[k]
                assert all(ref[name]==v for name,v in meta.items())
                out[k] = dict(**meta,input_sha256=sha256(data).hexdigest()),data
            print('rates',len(out),k[0],flush=True)
    assert len(out)==84
    return out


def phases(row):
    import io
    import rates as timing
    import numpy as np
    with cv.av.open(io.BytesIO(prev.retry(row))) as video:
        stream = video.streams.video[0]
        frames = list(video.decode(stream))
        assert len(frames)==int(row['count']) and float(stream.average_rate)==float(row['fps'])
        pts = np.asarray([f.time for f in frames])-frames[0].time
        end = pts[-1]+1/stream.average_rate
    start = (pts[int(row['first'])-1]+pts[int(row['last'])]-cv.WINDOW)/2
    start = max(0,min(start,end-cv.WINDOW))
    span = min(end,cv.WINDOW)
    assert (round(start,6),round(start+span,6))==(float(row['phone_begin']),float(row['phone_end']))
    output = []
    images = {}
    for hz in (12,16):
        for third in range(3):
            ticks = np.arange(0,span-1e-9,1/hz)+third/(3*hz)
            idx = np.searchsorted(pts,start+ticks[ticks<span-1e-9],side='right')-1
            assert idx[0]>=0 and np.all(np.diff(idx)>0)
            for i in idx:
                if i not in images:
                    f = frames[i]
                    rgb = np.rot90(f.to_ndarray(format='rgb24'),f.rotation//90)
                    h,w = rgb.shape[:2]
                    size = min(h//4,w//3)
                    x,y = (w-size*3)//2,(h-size*4)//2
                    images[i] = cv.cv2.resize(rgb[y:y+size*4,x:x+size*3],(480,640),interpolation=cv.cv2.INTER_LINEAR)
            meta = dict(key=row['key'],label=row['label'],window='phone',hz=hz,third=third,frames=(idx+1).tolist())
            output.append((meta,timing.track(meta,[images[i]for i in idx])))
    return output


def collect_phases():
    natural = [row for row in samples.cases() if row['label'] not in ('side','unclear')]
    assert len(natural)==14
    out = {}
    with ProcessPoolExecutor(5) as pool:
        for results in pool.map(phases,natural):
            for meta,data in results:
                k = meta['key'],meta['hz'],meta['third']
                out[k] = dict(**meta,input_sha256=sha256(data).hexdigest()),data
            print('phases',len(out),k[0],flush=True)
    assert len(out)==84
    return out


def compare(results,source,*,model=OLD['SignModel.bytes'],catalog=OLD['sign_catalog_300.json']):
    assert len(source)==64 and set(source)<=set('0123456789abcdef')
    known = reference()
    candidate = BASE if source==OLD['SignRecognizer.cs'] else ROOT
    version = {**OLD,'SignRecognizer.cs':source,'SignModel.bytes':model,'sign_catalog_300.json':catalog}
    out = WORK/source
    out.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=WORK) as tmp, ExitStack() as stack:
        workers = [stack.enter_context(base.build(project,Path(tmp)/name,expected,True))
                   for name,project,expected in [('old',BASE,OLD),('new',candidate,version)]]
        rows = []
        for k,(meta,data) in sorted(results.items()):
            before,after = (dict(**x['decision'],top=x['top']) for x in base.replay.classify(workers,data))
            if k in known:
                assert before==known[k]['after'],k
            if before!=after:
                print('changed',k,{name:(v,after[name])for name,v in before.items()if v!=after[name]},flush=True)
            rows.append(dict(**meta,before=before,after=after))
        for w in workers:
            w.stdin.close()
            assert w.wait()==0
    with (out/'paired.jsonl').open('w',encoding='utf8',newline='\n') as stream:
        metadata = dict(before=OLD,after=version)
        if WORK.name not in ('rates','phases'):
            metadata.update(inputs=LOCK,extra=EXTRA)
        print(json.dumps(metadata),file=stream)
        for r in rows:
            print(json.dumps(r,ensure_ascii=False,allow_nan=False),file=stream)
    print('verified',source,len(rows),sum(r['before']!=r['after'] for r in rows),flush=True)


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--phases',action='store_true',help='14 natural samples with sub-frame sampling offsets')
    modes.add_argument('--rates',action='store_true',help='14 natural samples at 16, 20 and 24 Hz')
    parser.add_argument('--wait',action='store_true',help='wait for another candidate digest via .work/greetings051/request')
    args = parser.parse_args()
    if args.rates:
        WORK = WORK/'rates'
    if args.phases:
        WORK = WORK/'phases'
    WORK.mkdir(exist_ok=True,parents=True)
    results = collect_phases() if args.phases else collect_rates() if args.rates else collect()
    if not args.wait:
        compare(results,cv.digest(ROOT/'unity/Assets/Scripts/SignRecognizer.cs'))
    else:
        import traceback
        compare(results,OLD['SignRecognizer.cs'])
        request = WORK/'request'
        previous = None
        while True:
            time.sleep(2)
            if not request.is_file():
                continue
            source = request.read_text('utf-8-sig').strip()
            if source=='stop':
                break
            if source and source!=previous:
                previous = source
                try:
                    compare(results,source)
                except (AssertionError, OSError, ValueError, base.subprocess.CalledProcessError):
                    traceback.print_exc()

