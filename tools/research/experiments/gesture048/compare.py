"""Run both C# predictors on the 0.4.7 motion, single-word and greeting suites."""
from concurrent.futures import ThreadPoolExecutor
import csv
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
from paired import ROOT, CODE, MODEL, NEW, PEOPLE, POSITIVE, DT, digest
from experiments.robust.develop045 import batches
from experiments.temporal047.check import fixed

PREVIOUS = ROOT/'.work/before_048'
DATA = ROOT/'.work/cross048'
SOURCE = '4289b3449a63005f08a779f8b8f84ea1a6e772d4bcfee9d489a98513508688bd'
REF = json.loads((HERE.parent/'partial047/summary047.json').read_bytes())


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
        for field in ('result','top','score','gap','nearest','compare','suggestion'):
            assert np.array_equal(*out[field].T), (src,field)
        a,b = out.T
        assert np.all((a['term']==b['term']) | ((a['term']==0)&(b['term']==1)))
        assert not (a['partial']&~b['partial']).any()
        src.unlink()
        dest.unlink()
        return out

    with ThreadPoolExecutor(3) as pool:
        outputs = np.concatenate(list(pool.map(measure,jobs)))
    np.savez(DATA/f'{name}-{person}.npz',keys=keys,outputs=outputs)
    print(name,person,len(keys),int(np.sum(outputs[:,0]!=outputs[:,1])),flush=True)


def report():
    def load(name,persons):
        packs = [np.load(DATA/f'{name}-{i}.npz') for i in persons]
        keys,out = (np.concatenate([p[k] for p in packs]) for k in ('keys','outputs'))
        return keys,out
    keys,out = load('motion',PEOPLE)
    person,mode,g,key,raw = keys.T
    uniq = np.zeros(len(out),bool)
    uniq[np.unique(raw,return_index=True)[1]]=True
    assert len(keys)==REF['raw']['n'] and uniq.sum()==REF['stats']['total']['n']
    assert sha256(''.join(raw).encode()).hexdigest()==REF['inputs']
    a,b = out.T
    target=np.isin(g,POSITIVE)
    pending=(person=='8')&(g=='r_hello')
    ctx=(mode=='context')&~np.char.endswith(key,'/fast')
    y=target&~ctx&~pending
    other=~target
    changes=[]
    def stats(mask,items):
        a,b=items[mask].T
        def counts(z):
            return dict(hello=int(sum(z['term']==1)),generic=int(sum((z['result']==b'9001')&(z['term']==0))),
                        time=int(sum(z['term']>1)),partial=int(sum(z['partial'])))
        return dict(n=len(a),before=counts(a),after=counts(b))
    def collect(keys,out,mask):
        for k,(a,b) in zip(keys[mask],out[mask],strict=True):
            if a!=b:
                changes.append([*k,'specific' if a['term']!=b['term'] else 'hint',str(float(a['score']))])
    collect(keys,out,uniq)
    results=dict(source=SOURCE,model=REF['model'],previous=REF['source'],inputs=REF['inputs'],folds=REF['folds'])
    groups=dict(hello=y,neighbour=target&ctx,pending=pending,other=other,
                triple=np.isin(mode,['nat3','robust3']),continuous=y&(mode=='continuous'),
                robust=y&(mode=='robust'),total=uniq)
    results['motion']={k:stats(uniq&m,out) for k,m in groups.items()}
    results['raw']=stats(np.ones(len(out),bool),out)
    assert results['motion']['hello']['before']['hello']==167
    for name,persons,count in [('development',PEOPLE,7598),('held',[9,10],1106)]:
        k,w=load('word',persons)
        assert len(w)==count
        mask=np.ones(len(w),bool)
        results[name]=stats(mask,w)
        collect(k,w,mask)
    path=DATA/'changes.csv'
    with path.open('w',encoding='utf8',newline='') as f:
        writer=csv.writer(f)
        writer.writerow(['person','mode','group','key','sha256','change','score'])
        writer.writerows(changes)
    results['changes']=digest(path)
    (DATA/'summary.json').write_text(json.dumps(results,indent=2)+'\n','utf8')
    print(results['motion'],len(changes))


if __name__=='__main__':
    assert digest(ROOT/CODE)==SOURCE and digest(PREVIOUS/CODE)==REF['source']
    assert digest(ROOT/MODEL)==digest(PREVIOUS/MODEL)==REF['model']
    DATA.mkdir(exist_ok=True)
    paired.BASE = PREVIOUS
    with TemporaryDirectory(dir=DATA) as tmp:
        dll=paired.build(Path(tmp))
        with ThreadPoolExecutor(8) as pool:
            for name,people in [('motion',PEOPLE),('word',range(1,11))]:
                list(pool.map(lambda i:run_rows(i,dll,name),people))
    report()
