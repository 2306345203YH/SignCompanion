"""Regression on the locked fast049 and control049 inputs, with no stored clips or landmarks."""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from contextlib import ExitStack
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import time

import requests

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
WORK = ROOT/'.work/greetings050'
sys.path[:0] = [str(HERE.parent/'fast049'),str(HERE.parent/'control049')]
import paired049 as fast
import replay049 as ctrl
from paired049 import samples,base,cv

OLD = {**fast.FROZEN,'SignRecognizer.cs':'c6b9d8aa7e6afeeea9b31fe83c52fd50018c1e014dc2d631402ae7370ae83ae0'}
NEW = {**OLD,'SignRecognizer.cs':'f25ddbc43cfbcd4372b8067be7a9c4ccd0fdf473197a337643c10836140a1219'}
NATURAL = fast.HERE/'paired049.jsonl'
CONTROL = ctrl.HERE/'test049.jsonl'
DIRECT = cv.CE
NEWS = samples.fetch.RESOLVE
SESSION = requests.Session()


def load(path):
    return list(map(json.loads,path.read_bytes().splitlines()))


def references():
    assert cv.digest(NATURAL)=='019abc661ae83db17e607a9fdcce2e2a888dcb79e08d9fed67d18fb27893ecbf'
    assert cv.digest(CONTROL)=='5ba6434ffe7efa9678a2925493d2ee64689a64a3b77bf38f51b8542ee8ed2704'
    meta,*natural = load(NATURAL)
    header,*controls = load(CONTROL)
    assert meta['after']==OLD and header==ctrl.header(OLD)
    assert ctrl.cv is cv and ctrl.base is base and cv.FPS==12
    return natural,controls


def snapshot():
    for key in ('Scripts/SignRecognizer.cs','Resources/SignModel.bytes','StreamingAssets/catalog/sign_catalog_300.json'):
        relative = Path('unity/Assets')/key
        src = (ROOT/'.work/before_050' if key.startswith('StreamingAssets/') else ROOT)/relative
        dest = WORK/'candidate'/relative
        if not dest.exists():
            assert cv.digest(src)==NEW[src.name]
            dest.parent.mkdir(parents=True,exist_ok=True)
            dest.write_bytes(src.read_bytes())
        assert cv.digest(dest)==NEW[dest.name]


def retry(row):
    for i in range(6):
        mirror = ('key' in row and row['key']!='H03507') != bool(i%2)
        name = 'hf-mirror.com' if mirror else 'huggingface.co'
        cv.CE = DIRECT.replace('huggingface.co',name)
        samples.fetch.RESOLVE = NEWS.replace('huggingface.co',name)
        try:
            if row.get('archive'):
                data = samples.fetch.read(row)
            else:
                response = SESSION.get(cv.CE+row['video'],timeout=(7,20))
                response.raise_for_status()
                data = response.content
            assert sha256(data).hexdigest()==row['sha256']
            if 'size' in row:
                assert len(data)==int(row['size'])
            return data
        except requests.RequestException as err:
            print(row['video'],name,type(err).__name__,flush=True)
            if i==5:
                raise
            time.sleep(i+1)


def detect(row,fps):
    cv.cv2.setNumThreads(1)
    data = retry(row)
    cv.FPS = fps
    if 'key' in row:
        assert fps==12
        # Pass the verified memory buffer to the original decoder without fetching it twice.
        reader = samples.read
        samples.read = lambda *args:data
        try:
            return fast.detect(row,False)
        finally:
            samples.read = reader
    source,windows = cv.decode(data)
    meta = dict(number=row['number'],kind=row['kind'],fps=fps,source=source)
    return [(meta,base.replay.landmarks(windows['phone']))]


def run(group,resume):
    natural,control = references()
    if group=='natural':
        rows = samples.cases()
        assert (samples.fetch.WORK/'news').is_file()
        assert all((samples.fetch.WORK/f"{int(r['archive']):03}.dir").is_file() for r in rows if r['archive'])
        samples.verify_labels(rows)
        fps = 12
    else:
        rows = ctrl.sample.cases()
        fps = int(group)
    path = WORK/(group+'.jsonl')
    done = set()
    if resume and path.exists():
        done = {r.get('key',r.get('number')) for r in load(path)}
    expected = {(x['key'],x['window'],x['side']):x for x in natural}
    controls = {(x['number'],x['fps']):x for x in control}
    with TemporaryDirectory(dir=WORK) as tmp, ExitStack() as stack, ProcessPoolExecutor(4) as pool:
        tasks = {pool.submit(detect,row,fps):row.get('key',row.get('number')) for row in rows
                 if row.get('key',row.get('number')) not in done}
        workers = [stack.enter_context(base.build(project,Path(tmp)/key,version,True))
                   for key,project,version in [('prev',ROOT/'.work/before_050',OLD),('next',WORK/'candidate',NEW)]]
        output = stack.enter_context(path.open('a' if resume else 'w',encoding='utf8',newline='\n'))
        for task in as_completed(tasks):
            try:
                items = task.result()
            except requests.RequestException:
                print('Missing',tasks[task],flush=True)
                continue
            records = []
            for meta,data in items:
                digest = sha256(data).hexdigest()
                before,after = (dict(**x['decision'],top=x['top']) for x in base.replay.classify(workers,data))
                if group=='natural':
                    ref = expected[(meta['key'],meta['window'],meta['side'])]
                    assert before==ref['after'] and all(ref[k]==v for k,v in meta.items())
                else:
                    ref = controls[(meta['number'],fps)]
                    assert ref==dict(meta,**before,input_sha256=digest)
                records.append(dict(meta,input_sha256=digest,before=before,after=after))
                if before!=after:
                    print('Changed',tasks[task],meta.get('window'),meta.get('side'),before,after,flush=True)
            output.write(''.join(json.dumps(r,ensure_ascii=False,allow_nan=False)+'\n' for r in records))
            output.flush()
            done.add(tasks[task])
            print(group,len(done),tasks[task],flush=True)
        for w in workers:
            w.stdin.close()
            assert w.wait()==0
    assert len(done)==len(rows)


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('group',choices=['natural','12','24'],nargs='+')
    parser.add_argument('--resume',action='store_true',help='retry missing clips of this same frozen pair')
    args = parser.parse_args()
    snapshot()
    for group in args.group:
        run(group,args.resume)
