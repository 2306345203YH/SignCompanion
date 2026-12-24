"""Paired CSL-Robust-T replay for 0.4.1 and 0.4.2. Only --run opens holdout videos."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import csv
import json
from pathlib import Path

import replay_holdout as base

HERE, ROOT = base.HERE, base.ROOT
WORK = ROOT/'.work/hold042'
TRAINING = HERE.parent/'training041.csv'
FROZEN = HERE/'frozen042.json'
HOMONYMS = {'404', '060'}
NUMBERS = set('030 011 016 018 040 037 057 067 066 088 039 085'.split())


def manifest():
    archives, cases = base.manifest()
    plan = base.rows(TRAINING)
    labels = {r['#id']:r['label_zh'] for r in base.rows(HERE.parent/'mapping.csv')}
    assert len(plan) == 8*210
    for r in plan[176:210]:
        k = r['source']
        cases.append(dict(id=k, label_zh=labels[k], recognition_id=r['target']))
    expected = [(c['id'], 'outside' if 88 <= i < 176 else c['recognition_id']) for i,c in enumerate(cases)]
    assert len({c['id'] for c in cases}) == 210
    assert len({c['recognition_id'] for c in cases if c['recognition_id']}) == 122
    assert all(c['recognition_id'] in base.tr.IDS for c in cases[176:])
    for p in range(1,9):
        group = [r for r in plan if r['person']==f'{p:02d}']
        assert [(r['source'], r['target']) for r in group] == expected
        assert {r['source'] for r in group if r['use']=='homonym'} == HOMONYMS
    for i,c in enumerate(cases):
        if i < 88:
            c['group'] = 'known'
        elif i < 176:
            c['group'] = 'homonym' if c['id'] in HOMONYMS else 'outside_clean'
        else:
            c['group'] = 'numbers' if c['id'] in NUMBERS else 'extra_words'
    assert Counter(c['group'] for c in cases) == dict(
        known=88, outside_clean=86, homonym=2, numbers=12, extra_words=22)
    assert base.cv.FPS == 12 and base.cv.WINDOW == 3.6
    return archives,cases


def freeze(old,new):
    base.WORK = WORK
    builds = {v:base.freeze(v,a) for v,a in [('v041',old),('v042',new)]}
    assert builds['v041']['SignModel.bytes']=='3f7f0cbaded799dc941ddd79b5ac4e2e5d0fcc7cf0b6086c803b8186ca6adafa'
    assert builds['v041']['SignRecognizer.cs']=='f76c0aa4c718c7e231449cd7cc6c5b98245f6840e3e0f234111d90c7da60f359'
    assert builds['v041']['SignModel.bytes'] == builds['v042']['SignModel.bytes']
    assert builds['v042']['SignRecognizer.cs']=='b1b87ec009f3786e34da569cbefda428a47996599db9fcc368d2180fa4156869'
    cv = base.cv
    paths = [HERE/'cases.csv', HERE/'archives.csv', HERE.parent/'mapping.csv', HERE.parent/'training.csv',
             TRAINING, Path(__file__), Path(base.__file__), Path(base.tr.__file__), Path(cv.__file__),
             base.RESEARCH/'extract_hands.py', base.RESEARCH/'labels.txt', cv.POSE_MODEL, cv.MODEL]
    return dict(builds=builds, sha256={p.name:base.digest(p) for p in paths}, fps=cv.FPS,
                window=cv.WINDOW, aspect=.75, mediapipe=cv.mp.__version__,
                av=cv.av.__version__, opencv=cv.cv2.__version__)


def init(archive_dir):
    # Each spawned worker opens only the existing ZIPs. Builds and replay stay in hold042.
    base.WORK = archive_dir
    base.init()


def counts(items):
    groups = dict(known={'known'}, outside={'outside_clean','homonym'},
                  outside_clean={'outside_clean'}, homonym={'homonym'},
                  numbers={'numbers'}, extra_words={'extra_words'},
                  added={'numbers','extra_words'}, known_expanded={'known','numbers','extra_words'})
    return {version:{key:dict(Counter(r[version] for r in items if r['group'] in selected))
                     for key,selected in groups.items()} for version in ('v041','v042')}


def run(args,meta,archives,cases):
    base.WORK = args.archives
    for a in archives:
        # Fail before the historical downloader can create or replace anything.
        if not (args.archives/a['name']).is_file():
            raise FileNotFoundError(args.archives/a['name'])
        meta['sha256'][a['name']] = base.archive(a)
    base.WORK = WORK
    items = []
    with ProcessPoolExecutor(args.workers,initializer=init,initargs=(args.archives,)) as pool:
        for a in archives:
            who = Path(a['name']).stem
            batch,seqs = zip(*pool.map(base.measure,[(who,c) for c in cases]))
            for version in meta['builds']:
                base.replay(version,batch,seqs)
            items.extend(batch)
            print('replayed',who,len(batch),flush=True)
    assert len(items) == len({r['sha256'] for r in items}) == 630
    meta['validation'] = counts([r for r in items if r['person'] in ('11','12')])
    meta['test'] = counts([r for r in items if r['person']=='13'])
    with (WORK/'results042.csv').open('w',encoding='utf8',newline='') as f:
        writer = csv.DictWriter(f,fieldnames=list(items[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(items)
    (WORK/'summary042.json').write_text(json.dumps(meta,indent=2)+'\n','utf8')
    print(json.dumps(meta['test']),flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--old',type=Path,default=ROOT/'.work/before_042/unity/Assets')
    parser.add_argument('--new',type=Path,default=ROOT/'unity/Assets')
    parser.add_argument('--archives',type=Path,default=ROOT/'.work/hold040')
    parser.add_argument('--workers',type=int,default=8)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--freeze',action='store_true',help='record hashes without opening holdout archives')
    mode.add_argument('--run',action='store_true',help='require frozen hashes and verified local archives')
    args = parser.parse_args()
    archives,cases = manifest()
    print('manifest verified',len(cases),flush=True)
    if not (args.freeze or args.run):
        return
    WORK.mkdir(exist_ok=True,parents=True)
    meta = freeze(args.old,args.new)
    if args.freeze:
        with FROZEN.open('x',encoding='utf8') as f:
            f.write(json.dumps(meta,indent=2)+'\n')
        return
    if meta != json.loads(FROZEN.read_text('utf8')):
        raise ValueError('Paired replay differs from frozen042.json')
    run(args,meta,archives,cases)


if __name__=='__main__':
    main()
