"""Input-only extraction using the historical 12 Hz acquisition code. No classification."""
from concurrent.futures import ProcessPoolExecutor
import csv
import json
import os
from pathlib import Path
import struct
import sys

from freeze import WORK, CACHE, HERE, RES, HOLD, digest, rows

os.environ['OMP_NUM_THREADS']='1'
os.environ['OPENBLAS_NUM_THREADS']='1'
sys.path[:0]=[str(WORK/'python'),str(HOLD)]
import replay_holdout as legacy
import numpy as np


def main():
    ref = json.loads((HERE/'frozen.json').read_bytes())
    assert digest(HERE/'cases.csv')==ref['cases']
    for filename in ('freeze.py','prepare.py'):
        assert digest(HERE/filename)==ref['files']['tools/research/experiments/unseen054/'+filename]
    for name,h in ref['archives'].items():
        assert digest(WORK/'hold040'/name)==h
    cfg = json.loads((HOLD/'frozen046.json').read_bytes())
    cv = legacy.cv
    for f in (Path(legacy.__file__),Path(cv.__file__),RES/'extract_hands.py',cv.MODEL,cv.POSE_MODEL):
        assert digest(f)==cfg['sha256'][f.name]
    assert legacy.WORK==WORK/'hold040'
    assert (cv.FPS,cv.WINDOW)==(12,3.6)
    assert (cv.mp.__version__,cv.av.__version__,cv.cv2.__version__)==(cfg['mediapipe'],cfg['av'],cfg['opencv'])
    cases = rows(HERE/'cases.csv')
    assert len(cases)==144
    with ProcessPoolExecutor(3,initializer=legacy.init) as pool:
        results = list(pool.map(legacy.measure,[(row['person'],{'id':row['id']}) for row in cases]))
    CACHE.mkdir(exist_ok=True)
    out = CACHE/'clips.bin'
    sequence = HERE/'inputs.csv'
    with out.open('wb') as data, sequence.open('w',encoding='utf8',newline='') as index:
        writer = csv.DictWriter(index,fieldnames=[*cases[0],'frames','samples'],lineterminator='\n')
        writer.writeheader()
        for case,(meta,v) in zip(cases,results,strict=True):
            for k in ('person','id','sha256'):
                assert case[k]==meta[k]
            assert v.shape==(meta['samples'],262) and np.isfinite(v).all()
            data.write(struct.pack('<i',len(v)))
            data.write(v.astype('<f4').tobytes())
            writer.writerow(dict(case,frames=meta['frames'],samples=len(v)))
    info = {f.name:digest(f)for f in (HERE/'frozen.json',sequence,out)}
    info.update(aspect=.75,fps=cv.FPS,window=cv.WINDOW,n=len(cases),
                frames=sum(m['frames']for m,_ in results),samples=sum(m['samples']for m,_ in results))
    (HERE/'ready.json').write_text(json.dumps(info,indent=2)+'\n',encoding='utf8')
    for f in (sequence,HERE/'ready.json'):
        (CACHE/f.name).write_bytes(f.read_bytes())
    print(info)


if __name__=='__main__':
    main()
