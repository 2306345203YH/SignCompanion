"""Compare ordinary-word cutoffs on the same eight development folds, leaving greetings unchanged."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from tempfile import TemporaryDirectory
from pathlib import Path
import csv
import json
from recheck import ROOT, HERE, FOLDS, PEOPLE, W, check, lib, np

source=ROOT/'unity/Assets/Scripts/SignRecognizer.cs'
runtime=ROOT/'tools/research/Replay.cs'
reference=json.loads((HERE/'summary044.json').read_bytes())
assert check.digest(source)==reference['classifier'] and check.digest(runtime)==reference['runtime']
assert [check.digest(FOLDS/f'fold{p}.bytes') for p in PEOPLE]==reference['folds']
training=HERE.parent/'robust/training043.csv'
rows=list(csv.DictReader(training.read_text('utf8').splitlines()))
assert len(rows)==1696

def cases(p):
    for k in lib.labels:
        yield 'original' if k in lib.j.IDS[:-1] else 'background' if k in lib.bg else 'negative', k, lib.tr.clip(p,k,'upper_hands')

def robust(p):
    for r in rows:
        if int(r['person'])!=p or r['use'] in ['pending','homonym']:
            continue
        k=r['source']
        yield 'outside' if r['target']=='outside' else 'robust', r['target'], np.load(ROOT/f'.work/score040/points/{p:02}-{k}.npy')

def compare(p,apps):
    counts={k:Counter() for k in apps}
    for aspect,group in [(1,list(cases(p))),(.75,list(robust(p)))]:
        model=FOLDS/f'fold{p}.bytes'
        for k,dll in apps.items():
            result=check.detailed_replay(dll,[v for g,t,v in group],model,aspect)
            if k=='0.32':
                baseline=result
            else:
                assert np.array_equal(result['top'],baseline['top'])
                assert (result['accepted'] | ~baseline['accepted']).all()
                assert np.array_equal(result[result['top'][:,0]==b'9001'],baseline[baseline['top'][:,0]==b'9001'])
            for (g,target,v),item in zip(group,result,strict=True):
                counts[k][g+'_n']+=1
                if item['accepted']:
                    label=item['top'][0].decode('ascii')
                    counts[k][g+('_hit' if label==target else '_error')]+=1
    return counts

if __name__=='__main__':
    with TemporaryDirectory(dir=W) as tmp:
        text=source.read_text('utf8')
        old='else if (confident) return top[0];'
        assert text.count(old)==1
        apps={}
        for cut in ('0.32','0.30','0.275'):
            work=Path(tmp)/cut
            work.mkdir()
            code=work/'candidate.cs.txt'
            code.write_text(text if cut=='0.32' else text.replace(old,f'else if (jointScore >= {cut}) return top[0];'),encoding='utf8')
            apps[cut]=check.build_detail(work,runtime,code)
        with ThreadPoolExecutor(5) as pool:
            folds=list(pool.map(lambda p:compare(p,apps),PEOPLE))
    totals={k:sum((person[k] for person in folds),Counter()) for k in apps}
    for c in totals.values():
        assert [c[k+'_n'] for k in ('original','background','negative','robust','outside')]==[1888,1600,128,990,688]
    report={'classifier':reference['classifier'],'training':check.digest(training),'folds':reference['folds'],'totals':totals,'by_person':folds}
    dest=HERE/'thresholds.json'
    if dest.exists():
        assert report==json.loads(dest.read_bytes())
    else:
        dest.write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
    print(totals)

