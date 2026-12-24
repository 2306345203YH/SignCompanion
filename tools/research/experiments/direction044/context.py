"""Reuse short043's development clips. Report the production output and a separate, unused window search."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from runpy import run_path
from tempfile import TemporaryDirectory
from hashlib import sha256
import csv,json
import numpy as np
from recheck import HERE, W, BASE, ROOT, PEOPLE, check, REF, FOLDS

short = run_path(str(HERE.parent/'short043/replay.py'))
digest,clips,valley = [short[k] for k in ('digest','clips','valley')]


def replay(p,model,before,after):
    jobs=[]
    windows={}
    for g,k,mode,v in clips(p):
        valid=v[np.minimum(v[:,177],v[:,181])>=.5]
        ranges=valley(valid,0)
        for a,b in [(0,len(valid)),*ranges]:
            if b-a>=8:
                x=valid[a:b]
                windows[digest(x)]=x
        jobs.append((g,k,mode,valid,ranges))
    old,new=[check.detailed_replay(dll,list(windows.values()),model,.75) for dll in (before,after)]
    for key in ('accepted','top','score','gap','nearest','compare'):
        assert np.array_equal(old[key],new[key])
    out={}
    for h,a,b in zip(windows,old,new,strict=True):
        tag=a['top'][0].decode() if a['accepted'] else 'compare' if a['compare'] else 'retry'
        if a['detail']!=b['detail']:
            assert (a['detail'],b['detail'])==(0,1) and tag=='9001'
        out[h]=(tag,check.TERMS[a['detail']],check.TERMS[b['detail']])
    result=[]
    for g,k,mode,v,ranges in jobs:
        h=digest(v)
        tag,a,b=out[h] if len(v)>=8 else ('retry','','')
        parts=[out[digest(v[i:j])] for i,j in ranges] if tag=='retry' else []
        optional=[sum(item[t]=='你好' for item in parts)==1 for t in (1,2)]
        result.append(dict(person=p,group=g,key=k,mode=mode,source=h,frames=len(v),output=tag,
                           before=a,after=b,local_before=int(optional[0]),local_after=int(optional[1])))
    print(p,len(result),len(out),flush=True)
    return result


def counts(rows):
    return dict(n=len(rows),greeting=sum(r['output']=='9001' for r in rows),
                before=sum(r['before']=='你好' for r in rows),after=sum(r['after']=='你好' for r in rows),
                local_before=sum(r['local_before'] for r in rows),local_after=sum(r['local_after'] for r in rows))


def main():
    W.mkdir(exist_ok=True)
    before=BASE/'unity/Assets/Scripts/SignRecognizer.cs'
    after=ROOT/'unity/Assets/Scripts/SignRecognizer.cs'
    entry=BASE/'tools/research/Replay.cs'
    paired=json.loads((HERE/'paired043.json').read_bytes())
    assert check.digest(before)==paired['before'] and check.digest(after)==paired['after']
    assert check.digest(entry)==REF['runtime']
    models=[FOLDS/f'fold{p}.bytes' for p in PEOPLE]
    assert [check.digest(f) for f in models]==REF['folds']
    with TemporaryDirectory(dir=W) as tmp:
        dlls=[]
        for name,code in [('before',before),('after',after)]:
            lab=Path(tmp)/name
            lab.mkdir()
            dlls.append(check.build_detail(lab,entry,code))
        with ThreadPoolExecutor(5) as pool:
            rows=[r for batch in pool.map(lambda p:replay(p,models[p-1],*dlls),PEOPLE) for r in batch]
    assert len(rows)==len(set(r['source'] for r in rows))==6946
    sub={}
    for row in rows:
        g,m=row['group'],row['mode']
        tag=('still' if m=='still' else 'fast' if m=='fast' else
              ('adjacent' if g=='hello' else 'hard' if g=='hard' else 'order')
              if m.startswith(('pre','post')) else 'robust')
        sub.setdefault(tag,[]).append(row)
    prior=HERE.parent/'sequence042/rows043.csv'
    archive=[r for r in csv.DictReader(prior.read_text('utf8').splitlines()) if r['mode']=='continuous']
    seen={r['source']:(r['output'],r['detail']) for r in archive}
    assert seen=={r['source']:(r['output'],r['before']) for r in sub['still']}
    path=W/'neighbor.csv'
    with path.open('w',encoding='utf8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    doc=dict(before=paired['before'],after=paired['after'],folds=paired['folds'],results=check.digest(path),
             source=sha256(''.join(r['source'] for r in rows).encode()).hexdigest(),
             counts={k:counts(v) for k,v in sub.items()},
             changes=[[r[k] for k in ('person','group','key','mode','before','after','local_before','local_after')]
                      for r in rows if r['before']!=r['after'] or r['local_before']!=r['local_after']])
    target=HERE/'neighbor.json'
    if target.exists(): assert json.loads(target.read_bytes())==doc
    else: target.write_text(json.dumps(doc,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
    print(doc['counts'])


if __name__=='__main__':
    main()

