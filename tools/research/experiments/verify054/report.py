"""Summarize matched pairs from compare054.py, separating answers and suggestions."""
from hashlib import sha256
import csv
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
DATA = HERE.parents[3]/'.work/cross054b'
REF = json.loads((HERE.parent/'decision050/summary.json').read_bytes())
EMPTY = b'----'


def read(group, people):
    packs = [np.load(DATA/f'{group}-{p}.npz') for p in people]
    return tuple(np.concatenate([p[k] for p in packs]) for k in ('keys','outputs'))


def describe(z):
    if z['result']!=EMPTY:
        return z['result'].decode()+('/'+str(z['term']) if z['term'] else '')
    if z['compare']:
        return 'compare '+z['top'][:8].decode()
    if z['partial']:
        return 'partial'
    if z['suggestion']!=EMPTY:
        return 'suggest '+z['suggestion'].decode()
    return 'retry'


def decisions(o):
    return dict(direct=int(sum(o['result']!=EMPTY)), hello=int(sum(o['term']==1)),
                generic=int(sum((o['result']==b'9001')&(o['term']==0))),
                time=int(sum(o['term']>1)),partial=int(sum(o['partial'])),
                compare=int(sum(o['compare'])),suggest=int(sum(o['suggestion']!=EMPTY)))


def stats(out, truth=None):
    def measure(o):
        m=decisions(o)
        if truth is not None:
            m['correct']=int(sum(o['result']==truth))
            m['wrong']=m['direct']-m['correct']
            top=np.array([list((k[:4],k[4:8])) for k in o['top']])
            m['pair_hit']=int(sum(o['compare']&np.any(top==truth[:,None],axis=1)))
            m['single_hit']=int(sum(o['suggestion']==truth))
            m['ambiguous_id']=int(sum(np.isin(o['result'],[b'3439',b'2009'])))
        return m
    a,b=out.T
    return dict(n=len(out),before=measure(a),after=measure(b),changed=int(sum(a!=b)))


if __name__=='__main__':
    from compare054 import MODELS,paired, SOURCE, CODE, ROOT, digest, REF as baseline
    assert digest(ROOT/CODE)==SOURCE
    assert digest(ROOT/'unity/Assets/Resources/SignModel.bytes')==MODELS[0]
    for i,expected in enumerate(MODELS[1:],1):
        assert digest(ROOT/f'.work/verify054/fold{i}.bytes')==expected
    results=dict(source=SOURCE,previous=baseline['source'],model=MODELS[0],folds=MODELS[1:])
    changes=[]
    def collect(keys,values,held=False):
        for k,(a,b) in zip(keys,values,strict=True):
            if a!=b or (held and b['suggestion']!=EMPTY):
                changes.append([*k,int(a!=b),describe(a),describe(b)])
    keys,out=read('motion',range(1,9))
    person,mode,g,key,raw=keys.T
    unique=np.zeros(len(out),bool)
    unique[np.unique(raw,return_index=True)[1]]=True
    results['inputs']=sha256(''.join(raw).encode()).hexdigest()
    assert results['inputs']==REF['inputs'] and unique.sum()==38454
    target=np.isin(g,paired.POSITIVE)
    pending=(person=='8')&(g=='r_hello')
    ctx=(mode=='context')&~np.char.endswith(key,'/fast')
    y=target&~ctx&~pending
    groups=dict(hello=y,neighbour=target&ctx,pending=pending,other=~target,
                triple=np.isin(mode,['nat3','robust3']),continuous=y&(mode=='continuous'),
                robust=y&(mode=='robust'),total=unique)
    results['raw']=stats(out)
    results['motion']={k:stats(out[unique&m]) for k,m in groups.items()}
    for m in results['motion'].values():
        for k in ['hello','time','generic','partial']:
            assert m['before'][k]==m['after'][k]
    # Pointing at someone followed by touching the lower lip (water)
    # must not promote the top guess, mother, to a confirmed result.
    water=out[keys[:,4]=='fa126536d02c1ceb6e87d6d08f6c77b7221a9c16a6039a6b706e75ae78cee466']
    assert len(water) and all(describe(v)=='retry' for v in water[:,1])
    collect(keys[unique],out[unique])
    for name,people in [('development',range(1,9)),('held',[9,10])]:
        keys,out=read('word',people)
        collect(keys,out,name=='held')
        g=keys[:,2]
        results[name]=stats(out)
        results[name]['inputs']=sha256(''.join(keys[:,4]).encode()).hexdigest()
        groups={k:g==k for k in sorted(set(g.tolist()))}
        known=('national','robust','isolated','greeting')
        groups['outside']=~np.isin(g,known+('contrast',)) if name=='held' else ~np.isin(g,known)
        results[name]['groups']={k:stats(out[i],keys[i,3].astype('S4') if k in known else None)
                                 for k,i in groups.items()}
    # Compare every held-out answer with the independently compiled Replay.dll.
    expected={(p,k):row['result'].decode() for (p,_,_,k,_),row in zip(keys,out[:,1],strict=True)}
    assert len(expected)==len(keys)==1106
    for name in ('novel_031','blind_033'):
        check=json.loads((HERE.parents[1]/(name+'.json')).read_bytes())
        assert check['model_sha256']==MODELS[0]
        actual={p+'/'+k:expected[p,k] for p,_,group,k,_ in keys if group==name and expected[p,k]!='----'}
        assert actual==check['predictions'], name
    with (HERE.parents[1]/'evaluation.csv').open(encoding='utf-8-sig') as f:
        rows=[r for r in csv.DictReader(f) if r['kind']!='control']
    assert len(rows)==606
    for r in rows:
        want=expected[r['subject'],r['reference']]
        assert r['prediction']==('' if want=='----' else want), r
    path=HERE/'decisions.csv'
    with path.open('w',encoding='utf8',newline='') as f:
        writer=csv.writer(f)
        writer.writerow(['person','mode','group','key','sha256','changed','before','after'])
        writer.writerows(changes)
    for name in ('raw','development','held'):
        assert results[name]['before']==baseline[name]['after']
    results['detail']=digest(path)
    (HERE/'summary.json').write_text(json.dumps(results,indent=2,ensure_ascii=False)+'\n','utf8')
    print('verified',sum(results[k]['n'] for k in ['raw','development','held']),len(changes),'decisions')
