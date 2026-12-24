"""Pair 0.4.7 and frozen 0.4.8 on the same new in-memory windows."""
import argparse
from collections import Counter
from contextlib import ExitStack
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import samples
from samples import ROOT, cv
import paired046 as base
import paired047

FROZEN = {**paired047.FROZEN, 'SignRecognizer.cs':'4289b3449a63005f08a779f8b8f84ea1a6e772d4bcfee9d489a98513508688bd'}
REPORT = '5d1fc908e00266533572780de1fdcf909c765d0e4cd017b7773525683b5c4bb4'


def header():
    sources = [samples.WINDOWS, Path(samples.__file__), Path(samples.fetch.__file__),
               Path(base.__file__), Path(base.replay.__file__), cv.HERE/'Replay.cs']
    return dict(before=paired047.FROZEN, after=FROZEN, sources={p.name:cv.digest(p) for p in sources},
                versions=dict(mediapipe=cv.mp.__version__, av=cv.av.__version__, opencv=cv.cv2.__version__))


def run(dest, rows, mirror):
    with TemporaryDirectory() as tmp, ExitStack() as stack:
        metadata = header()
        workers = [stack.enter_context(base.build(project,Path(tmp)/key,metadata[key],True))
                   for key,project in [('before',ROOT/'.work/before_048'),('after',ROOT)]]
        with dest.open('x',encoding='utf8',newline='\n') as output:
            print(json.dumps(metadata),file=output,flush=True)
            for i,(row,images) in enumerate(samples.inputs(rows,mirror),1):
                old,new = base.replay.classify(workers,base.replay.landmarks(images))
                row['before'] = dict(**old['decision'],top=old['top'])
                row['after'] = dict(**new['decision'],top=new['top'])
                print(json.dumps(row,ensure_ascii=False,allow_nan=False),file=output,flush=True)
                print(i,row['key'],row['window'],flush=True)
        for worker in workers:
            worker.stdin.close()
            if worker.wait() != 0:
                raise subprocess.CalledProcessError(worker.returncode,worker.args)


def check(report, rows):
    meta, *results = map(json.loads, report.read_bytes().splitlines())
    assert meta == header()
    windows = [(row,w) for row in rows for w in (['phone','core'] if row['first'] else ['phone'])]
    assert len(windows) == len(results) == 82
    inputs = [{k:r[k] for k in ('key','label','window','frames')} for r in results]
    assert sha256(json.dumps(inputs,sort_keys=True).encode()).hexdigest() == \
        'aec9729b0422ca004c88af2c8cd5ece5abafa6e2101866974fc409ffc8bdebd0'
    counts, changes = {}, Counter()
    for (r,w), result in zip(windows,results,strict=True):
        assert (result['key'],result['label'],result['window']) == (r['key'],r['label'],w)
        group = ('phone' if r['full']=='True' else 'short') if w=='phone' else 'core'
        before,after = result['before'],result['after']
        assert all(before[k]==after[k] for k in ('n','good','detected','score','top')), r['key']
        assert before['n'] == len(result['frames'])
        assert 0 <= before['good'] <= before['n'] and 0 <= before['detected'] <= before['n']
        assert 0 <= before['score'] <= 1
        for version,d in [('047',before),('048',after)]:
            assert set(d) == set(base.FIELDS) | {'PartialGreeting','Suggestion','top'}
            assert (d['predict'] is None) == bool(d['retry'])
            assert type(d['PartialGreeting']) is bool
            assert d['GreetingTerm'] is None or d['predict']=='9001'
            assert not d['Comparison'] or d['Comparison']==d['top'][:2]
            for k in ('Suggestion','predict'):
                assert d[k] is None or [d[k]]==d['top'][:1]
            assert sum(bool(d[k]) for k in ('predict','Comparison','Suggestion','PartialGreeting')) <= 1
            if d['good'] < 8:
                assert not d['top'] and d['score']==0 and not d['PartialGreeting'] and before==after
            c = counts.setdefault((group,version),Counter())
            c.update(total=1,frames=d['n'],too_short=int(d['good']<8),direct=int(bool(d['predict'])),
                     retry=int(not d['predict']),greeting=int(d['predict']=='9001'),specific=int(bool(d['GreetingTerm'])),
                     pair=int(bool(d['Comparison'])),single=int(bool(d['Suggestion'])),partial=int(d['PartialGreeting']))
        delta = {k:(before[k],v) for k,v in after.items() if before[k]!=v}
        if delta:
            print(group,r['key'],r['label'],delta)
            changes[group]+=1
    for key,c in counts.items():
        print(*key,dict(c),'changed',changes[key[0]])
    print('Changed windows', sum(changes.values()), 'of', len(results))
    print('SHA256',cv.digest(report))
    assert cv.digest(report) == REPORT,report


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('report',type=Path)
    parser.add_argument('--run',action='store_true',help='Read the pinned sources and write a new report')
    parser.add_argument('--mirror',action='store_true',help='Use hf-mirror.com for Hugging Face recordings and labels')
    args = parser.parse_args()
    rows = samples.cases()
    if args.run:
        run(args.report,rows,args.mirror)
    check(args.report,rows)
