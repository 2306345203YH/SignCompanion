"""Replay a frozen set of non-greeting CE-CSL short utterances, retaining no video or landmarks."""
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import json
import sys
import time

import requests

import sample049 as sample
from sample049 import HERE, ROOT

sys.path.insert(0, str(HERE.parent/'error_sources'))
import paired046 as base
from paired046 import cv, replay

WORK = ROOT/'.work/control049'
FROZEN = json.loads((HERE.parent/'fresh048/paired048.jsonl').read_bytes().splitlines()[0])['after']
RATES = (12, 24)


def fetch(row, mirror):
    sites = [sample.CE, sample.CE.replace('huggingface.co','hf-mirror.com')]
    try:
        data = cv.get(sites[int(mirror)]+row['video'])
    except requests.RequestException:
        data = base.read(cv.get, sites[int(not mirror)]+row['video'])
    assert len(data) == int(row['size']) and sha256(data).hexdigest() == row['sha256']
    return data


def measure(data):
    # One process owns each detector pair. Reopen from the first frame at each sampling rate.
    cv.cv2.setNumThreads(1)
    features = []
    for fps in RATES:
        cv.FPS = fps
        source, windows = cv.decode(data)
        features.append(replay.landmarks(windows['phone']))
    return source, features


def inputs(rows, mirror):
    with ThreadPoolExecutor(2) as download, ProcessPoolExecutor(6) as pool:
        futures = []
        for i,data in enumerate(download.map(fetch, rows, [mirror]*len(rows))):
            futures.append(pool.submit(measure, data))
            if len(futures) >= 9:
                yield futures.pop(0).result()
        for future in futures:
            yield future.result()


def header(model):
    ref = json.loads((cv.HERE/'final_037.json').read_bytes())
    versions = dict(mediapipe=cv.mp.__version__, av=cv.av.__version__, opencv=cv.cv2.__version__)
    assert versions == ref['versions'] and cv.WINDOW == 3.6
    detectors = [cv.MODEL, cv.POSE_MODEL, Path(cv.__file__), cv.HERE/'Replay.cs', HERE.parents[1]/'extract_hands.py']
    assert all(cv.digest(p) == ref['sha256'][p.name] for p in detectors)
    sources = detectors+[Path(sample.__file__), Path(base.__file__), Path(replay.__file__)]
    return dict(model=model, inputs=sample.LOCK, versions=versions, rates=list(RATES),
                sources={p.name:cv.digest(p) for p in sources})


def classify(rows, streams, project, model, dest):
    meta = header(model)
    with TemporaryDirectory(dir=WORK) as tmp, base.build(project,Path(tmp)/'model',model,True) as worker:
        with dest.open('x',encoding='utf8',newline='\n') as out:
            print(json.dumps(meta),file=out,flush=True)
            for i,(row,(source,features)) in enumerate(zip(rows,streams,strict=True),1):
                for fps,seq in zip(RATES,features,strict=True):
                    item, = replay.classify([worker],seq)
                    entry = dict(number=row['number'], kind=row['kind'], fps=fps, source=source,
                                 input_sha256=sha256(seq).hexdigest(), **item['decision'], top=item['top'])
                    print(json.dumps(entry,ensure_ascii=False,allow_nan=False),file=out,flush=True)
                print(i,row['number'],flush=True)
        worker.stdin.close()
        code = worker.wait()
        if code != 0:
            raise RuntimeError(f"Replay exited with code {code}")


def run(args):
    WORK.mkdir(exist_ok=True)
    rows = sample.cases()
    cache = []
    def baseline():
        for item in inputs(rows,args.mirror):
            cache.append(item)
            yield item
    classify(rows,baseline(),ROOT/'.work/before_049',FROZEN,args.baseline)
    if args.await_model:
        print('Awaiting candidate',flush=True)
        deadline = time.monotonic()+3600
        while not args.await_model.exists():
            if time.monotonic()>deadline:
                raise TimeoutError(args.await_model)
            time.sleep(3)
        candidate = json.loads(args.await_model.read_bytes())
    else:
        candidate = {**FROZEN, "SignRecognizer.cs":args.source}
    classify(rows,cache,args.project,candidate,args.candidate)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('baseline',type=Path)
    parser.add_argument('candidate',type=Path)
    parser.add_argument('--mirror',action='store_true')
    parser.add_argument('--project',type=Path,default=ROOT,help='Candidate project root')
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--await-model',type=Path)
    group.add_argument('--source',help='SHA-256 of the selected current project SignRecognizer.cs')
    run(parser.parse_args())
