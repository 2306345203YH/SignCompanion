"""Compare the frozen 0.4.8 and 0.4.9 builds on the same natural recordings for both camera settings."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from contextlib import ExitStack
import argparse
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from rates import ROOT, PROJECT, FROZEN, REPORT, samples, base, cv, np, previous

HERE = Path(__file__).resolve().parent


def detect(row, mirror):
    cv.cv2.setNumThreads(1)
    if mirror:
        samples.fetch.RESOLVE = samples.fetch.RESOLVE.replace('huggingface.co','hf-mirror.com')
        cv.CE = cv.CE.replace('huggingface.co','hf-mirror.com')
    windows = []
    for name,(indices,images) in samples.decode(row).items():
        for side in ('right','left'):
            source = images if side=='right' else [np.ascontiguousarray(img[:,::-1]) for img in images]
            meta = dict(key=row['key'],label=row['label'],window=name,side=side,frames=indices)
            windows.append((meta,base.replay.landmarks(source)))
    return windows


def extract(mirror):
    rows = samples.cases()
    samples.verify_labels(rows)
    windows = []
    with ProcessPoolExecutor(5) as pool:
        for i,items in enumerate(pool.map(detect,rows,[mirror]*len(rows)),1):
            windows.extend(items)
            print('Detected',i,items[0][0]['key'],len(windows),flush=True)
    assert len(windows)==164
    return windows


def verify_baseline(meta,decision,old,control):
    key = (meta['key'],meta['window'])
    assert meta['frames']==old[key]['frames'] and meta['label']==old[key]['label']
    if meta['side']=='right':
        assert decision==old[key]['after'],meta
    elif key in control:
        assert control[key]==decision,meta


def references():
    old = previous()
    rows = (HERE/'direction.jsonl').read_bytes().splitlines()
    control = {(x['key'],x['window']):x['out'] for x in map(json.loads,rows)
               if x['hz']==12 and x['mode']=='mirrored'}
    assert len(control)==28
    return old,control


def metadata(after):
    return dict(before=FROZEN,after=after,archive=REPORT,mirrored=cv.digest(HERE/'direction.jsonl'),
                code={p.name:cv.digest(p) for p in (Path(__file__), Path(base.__file__),
                Path(base.replay.__file__),Path(samples.__file__),cv.HERE/'Replay.cs')})


def run(path,windows,after):
    old, control = references()
    with TemporaryDirectory() as tmp, ExitStack() as stack:
        workers = [stack.enter_context(base.build(project,Path(tmp)/key,version,True))
                   for key,project,version in [('before',PROJECT,FROZEN),('after',ROOT,after)]]
        output = stack.enter_context(path.open('x',encoding='utf8',newline='\n'))
        print(json.dumps(metadata(after)),file=output)
        for meta,data in windows:
            record = dict(meta)
            for k,result in zip(('before','after'),base.replay.classify(workers,data),strict=True):
                record[k] = dict(**result['decision'],top=result['top'])
            verify_baseline(meta,record['before'],old,control)
            print(json.dumps(record,ensure_ascii=False,allow_nan=False),file=output,flush=True)
        for w in workers:
            w.stdin.close()
            if w.wait():
                raise subprocess.CalledProcessError(w.returncode,w.args)


def check(path,after):
    old,control = references()
    meta,*records = map(json.loads,path.read_bytes().splitlines())
    assert meta==metadata(after)
    assert len(records)==164 and sum(len(r['frames']) for r in records)==4612
    assert {(r['key'],r['window'],r['side']) for r in records}=={(k,w,s) for k,w in old for s in ('right','left')}
    counts = {}
    for r in records:
        a,b = r['before'],r['after']
        verify_baseline(r,a,old,control)
        assert a.keys()==b.keys()
        assert a['n']==len(r['frames']) and all(a[k]==b[k] for k in ('n','good','detected'))
        for key,d in [('048',a),('049',b)]:
            assert (d['predict'] is None)==bool(d['retry'])
            assert d['GreetingTerm'] is None or d['predict']=='9001'
            assert sum(bool(d[k]) for k in ('predict','Comparison','PartialGreeting','Suggestion'))<=1
            assert 0<=d['score']<=1
            c = counts.setdefault((key,r['side'],r['window']),Counter())
            c.update(total=1,direct=int(bool(d['predict'])),specific=int(bool(d['GreetingTerm'])),
                     pair=int(bool(d['Comparison'])),partial=int(bool(d['PartialGreeting'])),
                     single=int(bool(d['Suggestion'])),retry=int(bool(d['retry'])))
        if a!=b:
            print(r['key'],r['side'],r['window'],{k:(a[k],b[k]) for k in a if a[k]!=b[k]})
    for k,c in counts.items():
        print(*k,dict(c))
    print('SHA256',cv.digest(path))


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('path',type=Path)
    parser.add_argument('--run',action='store_true')
    parser.add_argument('--mirror',action='store_true')
    args = parser.parse_args()
    after = {**FROZEN,'SignRecognizer.cs':'c6b9d8aa7e6afeeea9b31fe83c52fd50018c1e014dc2d631402ae7370ae83ae0'}
    if args.run:
        run(args.path,extract(args.mirror),after)
    check(args.path,after)
