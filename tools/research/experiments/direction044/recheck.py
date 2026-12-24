"""Paired 01–08 replay. Reuse the 0.4.3 corpus only, compare the C# greeting code on identical models."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import argparse
import csv
from hashlib import sha256
import json
import sys
from tempfile import TemporaryDirectory
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
W = ROOT/'.work/direction044'
BASE = ROOT/'.work/before_044'
FOLDS = W/'camera/folds'
REF = json.loads((HERE.parent/'sequence042/summary043.json').read_bytes())
sys.path.insert(0,str(HERE.parent/'greeting_parts'))
import replay as lib
from pairs import samples,cases,PEOPLE
from track import path

check = lib.paired
check.WORK = W


def videos_for(p):
    assert p in PEOPLE
    for mode,aspect,rows in [('front',1,samples(p)),('portrait',.75,samples(p,True)),
          ('continuous',.75,[(g,k,np.load(path(p,v))) for g,k,v in cases(p)])]:
        yield mode,aspect,list(rows)
    for aspect,rows in lib.chunks(p):
        if aspect==1:
            yield 'nat',aspect,rows
        else:
            rows.extend([('r_single',k,np.load(ROOT/f'.work/score040/points/{p:02}-{k}.npy'))
                         for k in ('017','141')])
            yield 'robust',aspect,rows


def scores(p,models,old,new):
    results = []
    for mode,aspect,rows in videos_for(p):
        before,after = [check.detailed_replay(dll, [v for g,k,v in rows],models[p-1],aspect)
                        for dll in (old,new)]
        for key in ('accepted','top','score','gap','nearest','compare'):
            assert np.array_equal(before[key],after[key]), (p,mode,key)
        for (g,k,v),a,b in zip(rows,before,after,strict=True):
            key = 'retry'
            top = a['top'].astype('U4')
            if a['accepted']: key = top[0]
            if a['compare']: key = 'compare'
            if a['detail'] != b['detail']:
                assert key=='9001' and (a['detail'],b['detail'])==(0,1)
            results.append(dict(person=p,mode=mode,group=g,key=k,source=sha256(v.astype('<f4').tobytes()).hexdigest(),
                                top=top[0],second=top[1],output=key,before=check.TERMS[a['detail']],
                                after=check.TERMS[b['detail']]))
        print(p,mode,len(rows),flush=True)
    return results


def summary(rows):
    sets = {'front':[], 'portrait':[], 'continuous':[], 'nat':[], 'robust':[]}
    for r in rows:
        sets[r['mode']].append(r)
    def stats(batch):
        unique = {r['source']:r for r in batch}
        return dict(n=len(batch), generic_or_specific=sum(r['output']=='9001' for r in batch),
                    specific_before=sum(r['before']=='你好' for r in batch),
                    specific_after=sum(r['after']=='你好' for r in batch), unique=len(unique),
                    extra_unique=sum(r['before']!=r['after'] for r in unique.values()),
                    people=sorted({r['person'] for r in batch if r['before']!=r['after']}))
    out={}
    for name,group in sets.items():
        pos = [r for r in group if r['group'] in ('hello','joined','changes','other')
                                  or (r['group']=='r_hello' and r['person']!=8)]
        others = [r for r in group if r not in pos]
        out[name] = dict(positive=stats(pos),other=stats(others))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--models',type=Path,default=FOLDS)
    ap.add_argument('--candidate',type=Path,default=ROOT/'unity/Assets/Scripts/SignRecognizer.cs')
    ap.add_argument('--tag',default='043')
    args=ap.parse_args()
    assert args.tag.isalnum()
    W.mkdir(exist_ok=True)
    src,entry=BASE/'unity/Assets/Scripts/SignRecognizer.cs',BASE/'tools/research/Replay.cs'
    assert check.digest(src)==REF['classifier'] and check.digest(entry)==REF['runtime']
    if args.models==FOLDS and not FOLDS.exists():
        from subprocess import run
        run([sys.executable,'-B',HERE/'folds.py'],check=True)
    models=[args.models/f'fold{p}.bytes' for p in PEOPLE]
    folds=[check.digest(m) for m in models]
    if args.tag=='043': assert folds==REF['folds']
    with TemporaryDirectory(dir=W) as tmp:
        lab=Path(tmp)
        dlls=[]
        for name,code in [('before',src),('after',args.candidate)]:
            (lab/name).mkdir()
            dlls.append(check.build_detail(lab/name,entry,code))
        with ThreadPoolExecutor(5) as pool:
            rows=[r for batch in pool.map(lambda p:scores(p,models,*dlls),PEOPLE) for r in batch]
    assert len(rows)==18320
    standard=[r for r in rows if r['mode'] not in ('nat','robust')]
    original=(HERE.parent/'sequence042/rows043.csv').read_text('utf8').splitlines()
    for latest,old in zip(standard,csv.DictReader(original),strict=True):
        keys=['person','mode','group','key','source']
        if args.tag=='043':
            keys+=['top','second','output']
            assert old['detail']==latest['before']
        assert all(str(latest[k])==old[k] for k in keys), (latest,old)
    path_out=W/f'paired{args.tag}.csv'
    with path_out.open('w',encoding='utf8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    changed=[r for r in rows if r['before']!=r['after']]
    doc=dict(before=check.digest(src),after=check.digest(args.candidate),folds=folds,results=check.digest(path_out),
             counts=summary(rows),changes=[[r[k] for k in ['person','mode','group','key']] for r in changed])
    report=HERE/f'paired{args.tag}.json'
    if report.exists():
        assert json.loads(report.read_bytes())==doc
    else:
        report.write_text(json.dumps(doc,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print(doc['counts'])


if __name__=='__main__':
    main()

