"""Replay the same 636 CSL-Robust videos as 0.4.3 with both frozen classifiers."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import csv
import json
from pathlib import Path

import replay_holdout043 as old

base = old.base
HERE = old.HERE
WORK = old.ROOT/'.work/hold044'
SNAPSHOT = old.ROOT/'.work/before_044'
VARS = ('v043','v044')
FROZEN = HERE/'frozen044.json'


def freeze(assets):
    base.WORK = WORK
    meta = json.loads(old.FROZEN.read_bytes())
    previous = old.previous
    cv = base.cv
    assert (meta['fps'],meta['window'],meta['aspect']) == (cv.FPS,cv.WINDOW,.75)
    assert (meta['mediapipe'],meta['av'],meta['opencv']) == (cv.mp.__version__,cv.av.__version__,cv.cv2.__version__)
    files = [previous.HERE/'cases.csv',previous.HERE/'archives.csv',previous.HERE.parent/'mapping.csv',
             previous.HERE.parent/'training.csv',previous.TRAINING,Path(previous.__file__),Path(base.__file__),
             Path(base.tr.__file__),Path(cv.__file__),base.RESEARCH/'extract_hands.py',base.RESEARCH/'labels.txt',
             cv.POSE_MODEL,cv.MODEL,Path(old.__file__),old.TRAINING,HERE/'results042.csv',HERE/'frozen042.json']
    assert {f.name:base.digest(f) for f in files} == meta['sha256']
    for f in (Path(__file__),old.FROZEN,HERE/'results043.csv',HERE/'summary043.json'):
        meta['sha256'][f.name] = base.digest(f)
    for name in ('frozen043.json','results043.csv','summary043.json'):
        assert meta['sha256'][name] == base.digest(SNAPSHOT/HERE.relative_to(old.ROOT)/name)
    builds = {v:base.freeze(v,p) for v,p in zip(VARS,(SNAPSHOT/'unity/Assets',assets),strict=True)}
    assert builds['v043'] == meta['builds']['v043']
    assert builds['v044'] == {**builds['v043'],'SignRecognizer.cs':
                              'a2df4aaf0522ddc7126acbda9fa263d63720b464203dda5da10f92a7c7997a01'}
    meta['builds'] = builds
    return meta


def run(args,meta,archives,cases):
    previous = json.loads((HERE/'summary043.json').read_bytes())
    base.WORK = args.archives
    for a in archives:
        path = args.archives/a['name']
        if not path.is_file():
            raise FileNotFoundError(path)
        meta['sha256'][path.name] = base.archive(a)
        assert meta['sha256'][path.name] == previous['sha256'][path.name]
    base.WORK = WORK
    rows = []
    with ProcessPoolExecutor(args.workers,initializer=old.previous.init,initargs=(args.archives,)) as pool:
        for a in archives:
            who = Path(a['name']).stem
            batch,seqs = zip(*pool.map(base.measure,[(who,c) for c in cases]))
            for version in VARS:
                base.replay(version,batch,seqs)
            rows.extend(batch)
            print('replayed',who,len(batch),flush=True)
    assert len(rows)==len({r['sha256'] for r in rows})==636
    for r,ref in zip(rows,base.rows(HERE/'results043.csv'),strict=True):
        for field in ref:
            if field not in ('v042','v042_ids'):
                assert str(r[field])==ref[field],(r['person'],r['id'],field)
    old.VARS = VARS
    for group,people in [('validation',('11','12')),('test',('13',))]:
        meta[group] = old.counts([r for r in rows if r['person'] in people])
        assert meta[group]['v043']==previous[group]['v043']
    with (WORK/'results044.csv').open('w',encoding='utf8',newline='') as f:
        writer = csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    (WORK/'summary044.json').write_text(json.dumps(meta,indent=2)+'\n',encoding='utf8')
    for name in ('results044.csv','summary044.json'):
        if (HERE/name).exists():
            assert base.digest(HERE/name)==base.digest(WORK/name),name
    print('changes',sum((r['v043'],r['v043_ids'])!=(r['v044'],r['v044_ids']) for r in rows))
    print('greeting IDs',sum('9001' in r['v044_ids'].split() for r in rows))


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--new',type=Path,default=old.ROOT/'unity/Assets')
    parser.add_argument('--archives',type=Path,default=old.ROOT/'.work/hold040')
    parser.add_argument('--workers',type=int,default=5,choices=range(1,7))
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--freeze',action='store_true')
    mode.add_argument('--run',action='store_true')
    args = parser.parse_args()
    archives,cases = old.manifest()
    print('manifest verified',len(cases),flush=True)
    if args.freeze or args.run:
        WORK.mkdir(exist_ok=True)
        meta = freeze(args.new)
        if args.freeze:
            with FROZEN.open('x',encoding='utf8') as f:
                f.write(json.dumps(meta,indent=2)+'\n')
        else:
            if meta != json.loads(FROZEN.read_bytes()):
                raise ValueError('Input or classifier changed since freeze')
            run(args,meta,archives,cases)
