"""Test an intentionally permissive two-word rescue in isolation. Never builds the phone application."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import csv,json
import numpy as np
from recheck import BASE,ROOT,HERE,W,PEOPLE,REF,check,videos_for,FOLDS
from point import features,source

def examine(p,dll,frozen):
    refs=[(k,features(source(i,k,False) if len(k)==4 else
                      np.load(ROOT/f'.work/score040/points/{i:02}-{k}.npy'),1 if len(k)==4 else .75)[0])
          for i in PEOPLE if i!=p for k in ['1925','5742','005','239']]
    model=FOLDS/f'fold{p}.bytes'
    assert check.digest(model)==REF['folds'][p-1]
    results=[]
    for mode,aspect,videos in videos_for(p):
        rows=[r for r in frozen if r['person']==str(p) and r['mode']==mode]
        trials=[]
        for (g,k,v),item in zip(videos,rows,strict=True):
            assert (g,k)==(item['group'],item['key'])
            if item['output'] in ('retry','compare') and item['top'] in ('1925','5742'):
                trials.append((k,item,v))
        if not trials: continue
        preds=check.detailed_replay(dll,[v for _,_,v in trials],model,aspect)
        for (k,item,v),result in zip(trials,preds,strict=True):
            assert sha256(v.astype('<f4').tobytes()).hexdigest()==item['source']
            if not result['accepted']: continue
            ff,_=features(v,aspect)
            votes={}
            for kind in ('arm','shape','finger'):
                distances=[np.linalg.norm(ff[kind]-x[kind]) for key,x in refs]
                choice=sum(refs[j][0] in ('1925','005') for j in np.argsort(distances)[:3])>=2
                votes[kind]='1925' if choice else '5742'
            results.append(dict(**item,**votes,extra=votes['shape']==votes['arm']==item['top']))
    return results


def main():
    rows=W/'paired043.csv'
    paired=json.loads((HERE/'paired043.json').read_bytes())
    assert check.digest(rows)==paired['results'] and REF['folds']==paired['folds']
    all_rows=list(csv.DictReader(rows.read_text('utf8').splitlines()))
    src=BASE/'unity/Assets/Scripts/SignRecognizer.cs'
    assert check.digest(src)==REF['classifier']
    code=src.read_text('utf8')
    gate='if (gap >= minGap)'
    assert code.count(gate)==1
    code=code.replace(gate,'if (gap >= minGap && jointScore>=.21) return top[0];\n        '+gate)
    with TemporaryDirectory(dir=W) as tmp:
        trial=Path(tmp)/'rescue.cs'
        trial.write_text(code,encoding='utf8')
        # Leave only one .cs copy in the temporary assembly.
        lab=Path(tmp)/'build'
        lab.mkdir()
        dll=check.build_detail(lab,BASE/'tools/research/Replay.cs',trial)
        with ThreadPoolExecutor(3) as pool:
            res=[r for batch in pool.map(lambda p:examine(p,dll,all_rows),PEOPLE) for r in batch]
    doc=dict(source=paired['results'],entries=res)
    target=HERE/'check_point.json'
    if target.exists(): assert json.loads(target.read_bytes())==doc
    else: target.write_text(json.dumps(doc,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
    print(len(res),sum(r['extra'] for r in res))


if __name__=='__main__':
    main()

