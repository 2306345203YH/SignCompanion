"""Run both C# predictors on the 0.5.2 motion, single-word and greeting suites."""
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

PREVIOUS = ROOT/'.work/before_053'
DATA = ROOT/'.work/cross053'
SOURCE = '727cc3e7c7a670746ad277db629b27c7d6165ef696b103099328210d61a9e631'
REF = json.loads((HERE.parent/'motion052/summary.json').read_bytes())


FOLDS = json.loads((HERE.parent/'decision050/summary.json').read_bytes())['folds']

def build(folder):
    # Extend the existing harness to capture the specific unconfirmed term.
    paired.BASE = PREVIOUS
    dll=paired.build(folder)
    path=folder/'Replay.cs'
    anchor='                    output.Write(Encoding.ASCII.GetBytes(one ?? "----"));'
    code=path.read_text('utf8')
    assert code.count(anchor)==2
    prefix,tail=code.rsplit(anchor,1)
    extra='''
                    var kind=Array.IndexOf(new string[] {null,"你好","早上好"},recognizer.PartialTerm);
                    if (kind<0 || kind>0 && (!partial || !guidance.Contains(recognizer.PartialTerm)))
                        throw new InvalidDataException("Wrong greeting detail");
                    int word=Array.IndexOf(new string[] {null,"0109","0198","2498"},recognizer.PartialWord);
                    if (word<0 || word>0 && (id!=null || partial || compare || one!=null || kind>0))
                        throw new InvalidDataException("Inconsistent local word result");
                    output.Write((byte)(kind+4*word));'''
    path.write_text(prefix+anchor+extra+tail,'utf8')
    run(['dotnet','build','-c','Release','--nologo'],cwd=folder,check=True)
    return dll


def run_rows(person, dll, name):
    model = NEW/f'fold{person}.bytes' if person in PEOPLE else ROOT/MODEL
    if person in PEOPLE:
        assert digest(model)==FOLDS[person-1]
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
        out = np.fromfile(dest,dtype=[('pair',DT,2),('kind','u1')])
        assert len(out)==count
        src.unlink()
        dest.unlink()
        return out

    with ThreadPoolExecutor(3) as pool:
        outputs = np.concatenate(list(pool.map(measure,jobs)))
    kind=outputs['kind']
    outputs=outputs['pair']
    previous=np.load(ROOT/f'.work/cross052/{name}-{person}.npz')
    assert np.array_equal(previous['keys'],np.array(keys))
    assert np.array_equal(previous['outputs'][:,1],outputs[:,0])
    assert np.array_equal(previous['kind'], kind%4)
    assert np.array_equal(outputs[:,0],outputs[:,1])
    np.savez(DATA/f'{name}-{person}.npz',keys=keys,outputs=outputs,kind=kind)
    print(name,person,len(keys),np.bincount(kind),int(np.sum(outputs[:,0]!=outputs[:,1])),flush=True)


if __name__=='__main__':
    assert digest(ROOT/CODE)==SOURCE and digest(PREVIOUS/CODE)==REF['source']
    assert digest(ROOT/MODEL)==digest(PREVIOUS/MODEL)==REF['model']
    DATA.mkdir(exist_ok=True)
    paired.BASE = PREVIOUS
    with TemporaryDirectory(dir=DATA) as tmp:
        dll=build(Path(tmp))
        with ThreadPoolExecutor(5) as pool:
            for name,people in [('word',range(1,11)),('motion',PEOPLE)]:
                list(pool.map(lambda i:run_rows(i,dll,name),people))
