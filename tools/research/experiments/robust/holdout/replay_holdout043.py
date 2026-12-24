"""Paired 0.4.2/0.4.3 CSL-Robust replay. Both builds use the 0.4.2 acquisition code."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import csv
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
WORK = ROOT/'.work/hold043'
SNAPSHOT = ROOT/'.work/before_043'
TRAINING = HERE.parent/'training043.csv'
FROZEN = HERE/'frozen043.json'
sys.path.insert(0, str(ROOT/'.work/python'))
sys.path.insert(0, str(SNAPSHOT/'tools/research/experiments/robust/holdout'))
import replay_holdout042 as previous

base = previous.base
VARS = ('v042','v043')
ADDED = {'404':('客户','5648'), '017':('什么','0109'), '141':('快','0477')}


def manifest():
    # 404 already occurs among the old controls. Relabel it once, append only the two new clips.
    assert previous.ROOT == SNAPSHOT and base.cv.FPS == 12 and base.cv.WINDOW == 3.6
    archives,cases = previous.manifest()
    source = {r['#id']:r['label_zh'] for r in base.rows(HERE.parent/'mapping.csv')}
    for c in cases:
        if c['id']=='404':
            assert c['group']=='homonym' and c['label_zh']=='客户' and not c['recognition_id']
            c.update(group='added', recognition_id='5648')
        elif c['id']=='060':
            assert c['label_zh']=='比较' and not c['recognition_id']
        elif c['group']!='outside_clean':
            c['group']='known'
    for code,(term,target) in ADDED.items():
        assert source[code]==term and target in base.tr.IDS
        if code!='404':
            cases.append(dict(id=code,label_zh=term,recognition_id=target,group='added'))
    assert Counter(c['group'] for c in cases)==dict(known=122,outside_clean=86,homonym=1,added=3)
    assert len(set(c['id'] for c in cases))==212
    assert len(set(c['recognition_id'] for c in cases if c['recognition_id']))==125
    expected = [(c['id'], c['recognition_id'] if c['group'] in ('known','added') else 'outside') for c in cases]
    plan = base.rows(TRAINING)
    assert len(plan)==8*212
    for p in range(1,9):
        group = [r for r in plan if r['person']==f'{p:02}']
        assert [(r['source'],r['target']) for r in group]==expected
        assert [r['source'] for r in group if r['use']=='homonym']==['060']
    assert {(r['person'],r['source']) for r in plan if r['use']=='whole'}=={
        ('01',k) for k in ('186','204','347','380','688')}
    return archives,cases


def freeze(old,new):
    base.WORK = WORK
    builds = {v:base.freeze(v,assets) for v,assets in zip(VARS,(old,new),strict=True)}
    historical = json.loads((HERE/'frozen042.json').read_bytes())
    assert historical['builds']['v042']==builds['v042']
    assert builds['v043']['SignModel.bytes']=='90e688f5d2798b90adf95f1c1bd962e9fab0267bece176e796d1ddfe5d156d0f'
    assert builds['v043']['SignRecognizer.cs']==builds['v042']['SignRecognizer.cs']
    cv = base.cv
    files = [previous.HERE/'cases.csv',previous.HERE/'archives.csv',previous.HERE.parent/'mapping.csv',
             previous.HERE.parent/'training.csv',previous.TRAINING,Path(previous.__file__),Path(base.__file__),
             Path(base.tr.__file__),Path(cv.__file__),base.RESEARCH/'extract_hands.py',base.RESEARCH/'labels.txt',
             cv.POSE_MODEL,cv.MODEL]
    hashes = {f.name:base.digest(f) for f in files}
    assert hashes == historical['sha256']
    assert base.digest(previous.HERE/'results042.csv') == base.digest(HERE/'results042.csv')
    for f in (Path(__file__),TRAINING,HERE/'results042.csv',HERE/'frozen042.json'):
        hashes[f.name] = base.digest(f)
    return dict(builds=builds,sha256=hashes,fps=cv.FPS,window=cv.WINDOW,aspect=.75,
                mediapipe=cv.mp.__version__,av=cv.av.__version__,opencv=cv.cv2.__version__)


def counts(items):
    groups = dict(known={'known'},outside_clean={'outside_clean'},homonym={'homonym'},
                  added={'added'},known_expanded={'known','added'})
    return {v:{k:dict(Counter(r[v] for r in items if r['group'] in group))
               for k,group in groups.items()} for v in VARS}


def check(items):
    assert len(items)==len({r['sha256'] for r in items})==636
    assert len({(r['person'],r['id']) for r in items})==636
    historical = {(r['person'],r['id']):r for r in base.rows(HERE/'results042.csv')}
    assert len(historical)==630
    for r in items:
        if r['id'] in ('017','141'):
            continue
        old = historical.pop((r['person'],r['id']))
        for key in ('label_zh','sha256','frames','samples','v042','v042_ids'):
            assert str(r[key])==old[key], (r['person'],r['id'],key)
        if r['id']!='404':
            assert r['recognition_id']==old['recognition_id']
    assert not historical


def run(args,meta,archives,cases):
    base.WORK = args.archives
    for a in archives:
        if not (args.archives/a['name']).is_file():
            raise FileNotFoundError(args.archives/a['name'])
        meta['sha256'][a['name']] = base.archive(a)
    base.WORK = WORK
    items = []
    with ProcessPoolExecutor(args.workers,initializer=previous.init,initargs=(args.archives,)) as pool:
        for a in archives:
            who = Path(a['name']).stem
            batch,seqs = zip(*pool.map(base.measure,[(who,c) for c in cases]))
            for version in VARS:
                base.replay(version,batch,seqs)
            items.extend(batch)
            print('replayed',who,len(batch),flush=True)
    check(items)
    meta['validation'] = counts([r for r in items if r['person'] in ('11','12')])
    meta['test'] = counts([r for r in items if r['person']=='13'])
    with (WORK/'results043.csv').open('w',encoding='utf8',newline='') as f:
        writer = csv.DictWriter(f,fieldnames=list(items[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(items)
    (WORK/'summary043.json').write_text(json.dumps(meta,indent=2)+'\n',encoding='utf8')
    for name in ('results043.csv','summary043.json'):
        if (HERE/name).exists():
            assert base.digest(HERE/name)==base.digest(WORK/name),name
    print(json.dumps(meta['test']),flush=True)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--old',type=Path,default=SNAPSHOT/'unity/Assets')
    parser.add_argument('--new',type=Path,default=ROOT/'unity/Assets')
    parser.add_argument('--archives',type=Path,default=ROOT/'.work/hold040')
    parser.add_argument('--workers',type=int,default=7,choices=range(1,8))
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--freeze',action='store_true',help='record hashes without opening evaluation archives')
    mode.add_argument('--run',action='store_true',help='run only after recording both builds')
    args = parser.parse_args()
    archives,cases = manifest()
    print('manifest verified',len(cases),flush=True)
    if args.freeze or args.run:
        WORK.mkdir(exist_ok=True,parents=True)
        meta = freeze(args.old,args.new)
        if args.freeze:
            with FROZEN.open('x',encoding='utf8') as f:
                f.write(json.dumps(meta,indent=2)+'\n')
        else:
            if meta != json.loads(FROZEN.read_bytes()):
                raise ValueError('Paired replay differs from frozen043.json')
            run(args,meta,archives,cases)

