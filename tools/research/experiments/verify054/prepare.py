"""Extract all 80 contrast labels for training people 01-08 only."""
from concurrent.futures import ProcessPoolExecutor
import csv
from pathlib import Path
import sys
import numpy as np

HERE=Path(__file__).resolve().parent
ROB=HERE.parent/'robust'
sys.path.insert(0,str(ROB))
import prepare as src

OUT=src.ROOT/'.work/verify054/points'

def classes():
    rows=src.records('holdout/compare048/fresh048.csv')
    ids=sorted({r['id'] for r in rows if r['group']=='outside'})
    assert len(ids)==80 and not set(ids).intersection(r['source'] for r in src.records('training043.csv'))
    return ids

def extract(pair):
    who,k=pair
    assert 1<=who<=8
    out=OUT/f'{who:02d}-{k}.npy'
    if out.exists():
        return len(np.load(out))
    return src.extract(who,k,src.SRC,OUT)

if __name__=='__main__':
    OUT.mkdir(parents=True,exist_ok=True)
    jobs=[(p,k)for p in range(1,9)for k in classes()]
    with ProcessPoolExecutor(max_workers=7,initializer=src.init) as pool:
        lengths=[]
        for n in pool.map(extract,jobs):
            lengths.append(n)
            if len(lengths)%40==0:print(len(lengths),sum(lengths),flush=True)
