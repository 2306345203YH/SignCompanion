"""Vary only camera cadence for the 82 annotated fresh048 windows."""
import argparse
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor
from contextlib import ExitStack, contextmanager
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
PREV = HERE.parent/'fresh048'
sys.path.insert(0, str(PREV))
from paired048 import samples, base, cv, FROZEN, ROOT, REPORT, header
import numpy as np

RATES = (12,20,24,'native')
PROJECT = ROOT/'.work/before_049'


def source(row):
    if row['batch']=='ce':
        raw = samples.read(cv.get, cv.CE+row['video'])
    else:
        raw = samples.read(samples.fetch.read, row)
    assert samples.sha256(raw).hexdigest()==row['sha256']
    return raw


def decode(row, raw):
    with cv.av.open(io.BytesIO(raw)) as video:
        stream = video.streams.video[0]
        fps = int(float(row['fps']))
        frames = list(video.decode(stream))
        assert fps == stream.average_rate and len(frames) == int(row['count'])
        pts = np.asarray([f.time for f in frames])-frames[0].time
        assert np.max(np.abs(pts-np.arange(len(pts))/fps)) < .001
        end = pts[-1]+1/stream.average_rate
    assert round(end,6)==float(row['seconds'])
    span = min(end,cv.WINDOW)
    windows = {}
    if row['first']:
        a,b = pts[int(row['first'])-1],pts[int(row['last'])]
        start = max(0,min((a+b-span)/2,end-span))
        windows['core'] = a,b-a
    else:
        start = (end-span)/2
    assert (round(start,6),round(start+span,6)) == (float(row['phone_begin']),float(row['phone_end']))
    windows['phone'] = start,span
    cache = {}
    for name,(t,duration) in windows.items():
        for rate in RATES:
            if rate=='native':
                indexes = np.flatnonzero((pts >= t-1e-9) & (pts < t+duration-1e-9))
            else:
                indexes = np.searchsorted(pts,t+np.arange(0,duration-1e-9,1/rate),side='right')-1
            assert indexes[0]>=0 and np.all(np.diff(indexes)>0)
            if name=='core':
                assert indexes[0]==int(row['first'])-1 and indexes[-1]<int(row['last'])
            for index in indexes:
                if index in cache:
                    continue
                f = frames[index]
                rgb = np.rot90(f.to_ndarray(format='rgb24'),f.rotation//90)
                h,w = rgb.shape[:2]
                assert (h,w)==(int(row['height']),int(row['width']))
                size = min(h//4,w//3)
                x,y = (w-size*3)//2,(h-size*4)//2
                cache[index] = cv.cv2.resize(rgb[y:y+size*4,x:x+size*3],(480,640),interpolation=cv.cv2.INTER_LINEAR)
            meta = dict(key=row['key'],label=row['label'],window=name,rate=rate,
                        hz=fps if rate=='native' else rate,frames=(indexes+1).tolist())
            yield meta,[cache[i] for i in indexes]


def track(meta, images):
    # Separate worker processes isolate the rate used for MediaPipe timestamps.
    cv.cv2.setNumThreads(1)
    cv.FPS = meta['hz']
    return base.replay.landmarks(images)


def details(folder):
    # These diagnostics run after classification in a second, temporary build.
    name = folder/'SignRecognizer.cs'
    code = name.read_text('utf8').rstrip()
    assert code.endswith('}')
    name.write_text(code[:-1]+(HERE/'details.txt').read_text('utf8')+'\n}',encoding='utf8')
    name = folder/'Replay.cs'
    name.write_text(name.read_text('utf8').replace('new { decision, top }',
                    'new { decision, top, debug=model.Details() }'),encoding='utf8')
    subprocess.run(['dotnet','build','-c','Release','--nologo'],cwd=folder,check=True)
    return subprocess.Popen(['dotnet',folder/'bin/Release/net8.0/Replay.dll',folder/'SignModel.bytes'],
                            stdin=subprocess.PIPE,stdout=subprocess.PIPE,cwd=folder)


def classify(workers, data):
    plain, observed = base.replay.classify(workers,data)
    debug = observed.pop('debug')
    assert plain == observed
    return dict(**plain['decision'],top=plain['top']),debug


@contextmanager
def observer_pair():
    with TemporaryDirectory() as tmp, ExitStack() as stack:
        plain = stack.enter_context(base.build(PROJECT,Path(tmp)/'plain',FROZEN,True))
        folder = Path(tmp)/'observed'
        shutil.copytree(Path(tmp)/'plain',folder,ignore=shutil.ignore_patterns('obj','bin'))
        observers = [plain,stack.enter_context(details(folder))]
        yield observers,stack
        for worker in observers:
            worker.stdin.close()
            if worker.wait():
                raise subprocess.CalledProcessError(worker.returncode,worker.args)


def run(rows, path, mirror):
    if mirror:
        samples.fetch.RESOLVE = samples.fetch.RESOLVE.replace('huggingface.co','hf-mirror.com')
        cv.CE = cv.CE.replace('huggingface.co','hf-mirror.com')
    samples.verify_labels(samples.cases())
    cv.cv2.setNumThreads(1)
    with observer_pair() as (observers,stack):
        jobs = stack.enter_context(ProcessPoolExecutor(5))
        net = stack.enter_context(ThreadPoolExecutor(2))
        output = stack.enter_context(path.open('x',encoding='utf8',newline='\n'))
        print(json.dumps(dict(version=FROZEN,archive=REPORT,trace=cv.digest(HERE/'details.txt'))),file=output)
        for i,(row,raw) in enumerate(zip(rows,net.map(source,rows),strict=True)):
            futures = [(m,jobs.submit(track,m,images)) for m,images in decode(row,raw)]
            for meta,job in futures:
                data = job.result()
                forward,trace = classify(observers,data)
                record = dict(**meta,out=forward,trace=trace)
                if meta['window']=='core':
                    reverse = np.frombuffer(data,dtype='<f4',offset=4).reshape(-1,262)[::-1]
                    out, rev = classify(observers,data[:4]+reverse.tobytes())
                    record.update(reverse=out,reverse_trace=rev)
                print(json.dumps(record,ensure_ascii=False,allow_nan=False),file=output,flush=True)
            print(i+1,row['key'],flush=True)


def previous():
    path = PREV/'paired048.jsonl'
    assert cv.digest(path)==REPORT
    meta,*records = map(json.loads,path.read_bytes().splitlines())
    assert meta==header() and len(records)==82
    return {(r['key'],r['window']):r for r in records}


def check(path):
    old = previous()
    meta,*records = map(json.loads,path.read_bytes().splitlines())
    assert meta==dict(version=FROZEN,archive=REPORT,trace=cv.digest(HERE/'details.txt'))
    keys = {(r['key'],r['window'],r['rate']) for r in records}
    assert keys=={(i,w,f) for i,w in old for f in RATES} and len(keys)==len(records)
    for r in records:
        d = r['out']
        ref = old[r['key'],r['window']]
        assert d['n']==len(r['frames']) and r['label']==ref['label']
        if r['rate']==12:
            assert d==ref['after'] and r['frames']==ref['frames'],(r,ref)
        if r['window']=='core':
            assert all(d[k]==r['reverse'][k] for k in ('n','detected','good'))
    print('Baseline 12 Hz verified, records',len(keys),'SHA256',cv.digest(path))


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('path',type=Path)
    parser.add_argument('--run',action='store_true')
    parser.add_argument('--mirror',action='store_true')
    args = parser.parse_args()
    cases = samples.cases()
    priority = ('E02118','N492009','N663186','N669848','D01708','K04016','H03507','A00246','B00741','C00990')
    cases.sort(key=lambda r:priority.index(r['key']) if r['key'] in priority else 10)
    if args.run:
        run(cases,args.path,args.mirror)
    check(args.path)
