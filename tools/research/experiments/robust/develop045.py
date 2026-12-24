"""Pair the two phone classifiers on the original 01–08 clips. See develop045.md."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import argparse
import csv
import json
from pathlib import Path
from subprocess import run
import sys
from tempfile import TemporaryDirectory

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
W = ROOT/'.work'
OLD = W/'before_045'
FOLDS = W/'fit045/combined'
BASE = W/'direction044/camera/folds'
PEOPLE = range(1,9)
sys.path.insert(0,str(HERE.parent/'sequence042'))
import verify as check
import train_recognizer as tr

LABELS = tr.IDS[:-1]+tr.EXCLUSIONS+(tr.HERE/'background_033.txt').read_text().split()
assert len(LABELS)==452 and tr.IDS[-1]=='9001'
check.WORK = FOLDS.parent


def fit():
    run(['dotnet','build',tr.HERE/'Replay.csproj','-c','Release','--nologo'],check=True)
    scale = np.load(tr.HERE/'feature_scales.npy').ravel()
    x,y,who,d = tr.table(list(PEOPLE),scale)
    assert len(x)==4106 and np.all(who[3692:]>8) and np.all(who[:3692]<=8)
    for p in range(9):
        keep = np.flatnonzero(who!=p)
        tr.save_model(x[keep],y[keep],FOLDS/f'fold{p}.bytes',d[np.ix_(keep,keep)],scale,
                      signers=[s for s in PEOPLE if s!=p])
    assert check.digest(FOLDS/'fold0.bytes')==check.digest(tr.MODEL)


def batches(p):
    extra = (HERE/'extra045.txt').read_text().split()
    assert len(set(extra))==288 and not set(extra).intersection(LABELS)
    keys = LABELS + extra
    groups = ['national']*236 + ['contrast']*16 + ['background']*200 + ['extra']*288
    yield 1, list(zip(groups,keys,[tr.clip(p,k,'upper_hands') for k in keys],strict=True))
    data = []
    for r in csv.DictReader((HERE/'training043.csv').read_text('utf8').splitlines()):
        if int(r['person'])!=p or r['use'] in ('pending','homonym'):
            continue
        group = 'other' if r['target']=='outside' else 'robust'
        # The pre-existing development benchmark uses the standard camera crop, even on
        # signs whose training counterpart was replaced by a longer sequence.
        video = np.load(W/f"score040/points/{p:02}-{r['source']}.npy")
        data.append((group,r['target'],video))
    yield .75,data


def score(p,dlls):
    stats = Counter()
    for aspect,batch in batches(p):
        outputs = [check.detailed_replay(dll,[v for g,k,v in batch],folder/f'fold{p}.bytes',aspect)
                   for dll,folder in zip(dlls,(BASE,FOLDS),strict=True)]
        for (group,k,_),before,after in zip(batch,*outputs,strict=True):
            for tag,r in [('044',before),('045',after)]:
                top = r['top'].astype('U4')
                if r['accepted']:
                    key = 'hit' if group in ('national','robust') and top[0]==k else 'wrong'
                elif r['compare']:
                    key = 'pair'
                    if k in top[:2] and group in ('national','robust'):
                        stats[tag,group,'pair_contains_target'] += 1
                else:
                    key = 'retry'
                stats[tag,group,key] += 1
    print('Scored',p,flush=True)
    return stats


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--fit',action='store_true')
    FOLDS.mkdir(parents=True,exist_ok=True)
    if ap.parse_args().fit:
        fit()
    ref = json.loads((HERE.parent/'direction044/summary044.json').read_bytes())
    hashes = lambda folder: [check.digest(folder/f'fold{p}.bytes') for p in PEOPLE]
    assert hashes(BASE)==ref['folds']
    report = {}
    with TemporaryDirectory(dir=check.WORK) as tmp:
        dlls = []
        for tag,src,folder in [('044',OLD,BASE),('045',ROOT,FOLDS)]:
            lab = Path(tmp)/tag
            lab.mkdir()
            code = src/'unity/Assets/Scripts/SignRecognizer.cs'
            dlls.append(check.build_detail(lab,src/'tools/research/Replay.cs',code))
            report[tag] = dict(classifier=check.digest(code),folds=hashes(folder))
        assert report['044']['classifier']==ref['classifier']
        with ThreadPoolExecutor(4) as pool:
            stats = sum(pool.map(lambda p:score(p,dlls),PEOPLE), Counter())
    for tag in report:
        for g,n in dict(national=1888,robust=990,contrast=128,background=1600,extra=2304,other=688).items():
            group = {key:stats[tag,g,key] for key in ('hit','wrong','pair','retry')}
            assert sum(group.values())==n
            if g in ('national','robust'):
                group['pair_contains_target'] = stats[tag,g,'pair_contains_target']
            report[tag][g] = group
            print(tag,g,group)
    (HERE/'develop045.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')


if __name__=='__main__':
    main()
