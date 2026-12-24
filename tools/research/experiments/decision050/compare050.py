"""Run both C# predictors on the 0.4.8 motion, single-word and greeting suites."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
from subprocess import run
import struct
import sys
from tempfile import TemporaryDirectory

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'partial047'))
import paired
from paired import ROOT, CODE, MODEL, NEW, PEOPLE, DT, digest
from experiments.robust.develop045 import batches
from experiments.temporal047.check import fixed

PREVIOUS = ROOT/'.work/before_050'
DATA = ROOT/'.work/cross050b'
SOURCE = 'f25ddbc43cfbcd4372b8067be7a9c4ccd0fdf473197a337643c10836140a1219'
REF = json.loads((HERE.parent/'hand049/summary.json').read_bytes())


def run_rows(person, dll, name):
    model = NEW/f'fold{person}.bytes' if person in PEOPLE else ROOT/MODEL
    if person in PEOPLE:
        assert digest(model)==REF['folds'][person-1]
    if name=='motion':
        scenarios = [*paired.scenes(person), *paired.triples(person)]
    else:
        rows = batches(person) if person in PEOPLE else fixed(person)
        scenarios = [('word',aspect,items) for aspect,items in rows]
    keys, jobs = [], []
    for mode,aspect,rows in scenarios:
        for start in range(0,len(rows),256):
            portion = rows[start:start+256]
            src = DATA/f'{name}-{person}-{len(jobs)}.in'
            with src.open('wb') as stream:
                for g,key,v in portion:
                    raw = v.astype('<f4').tobytes()
                    stream.write(struct.pack('<i',len(v)))
                    stream.write(raw)
                    keys.append((person,mode,g,key,sha256(raw).hexdigest()))
            jobs.append((src,aspect,len(portion)))

    def measure(job):
        src,aspect,count = job
        dest = src.with_suffix('.out')
        run(['dotnet',dll,src,dest,model,str(aspect),model],check=True)
        out = np.fromfile(dest,dtype=DT).reshape(count,2)
        src.unlink()
        dest.unlink()
        return out

    with ThreadPoolExecutor(3) as pool:
        outputs = np.concatenate(list(pool.map(measure,jobs)))
    previous=np.load(ROOT/f'.work/cross049b/{name}-{person}.npz')
    assert np.array_equal(previous['keys'],np.array(keys))
    assert np.array_equal(previous['outputs'][:,1],outputs[:,0])
    np.savez(DATA/f'{name}-{person}.npz',keys=keys,outputs=outputs)
    print(name,person,len(keys),int(np.sum(outputs[:,0]!=outputs[:,1])),flush=True)


if __name__=='__main__':
    assert digest(ROOT/CODE)==SOURCE and digest(PREVIOUS/CODE)==REF['source']
    assert digest(ROOT/MODEL)==digest(PREVIOUS/MODEL)==REF['model']
    DATA.mkdir(exist_ok=True)
    paired.BASE = PREVIOUS
    with TemporaryDirectory(dir=DATA) as tmp:
        dll=paired.build(Path(tmp))
        with ThreadPoolExecutor(5) as pool:
            for name,people in [('word',range(1,11)),('motion',PEOPLE)]:
                list(pool.map(lambda i:run_rows(i,dll,name),people))



