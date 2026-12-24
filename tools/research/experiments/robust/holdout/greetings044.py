"""Separate regression on paired isolated clips. No training and no continuous sentence labels."""
import csv
import json
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
from runpy import run_path
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory

from replay_holdout044 import HERE, WORK, FROZEN, SNAPSHOT, VARS, old, base

np = base.cv.np
EXP = SNAPSHOT/'tools/research/experiments'
sys.path.insert(0,str(EXP/'greeting_parts'))
import replay as join
from pairs import PREFIX, SUFFIX

external = run_path(str(EXP/'error_sources/replay.py'))


def pairs(cases):
    by_action = {r['recognition_id']:r['id'] for r in cases if r['recognition_id']}
    assert by_action['1925']=='005' and by_action['2092']=='020'
    yield 'hello','005','020'
    for k in PREFIX:
        if k in by_action:
            yield 'prefix',by_action[k],'020'
    for k in SUFFIX:
        if k in by_action:
            yield 'suffix','005',by_action[k]
    for a,b in [('005','005'),('020','020'),('020','005')]:
        yield 'order',a,b
    yield 'ambiguous',by_action['6571'],'020'
    yield 'time',by_action['1406'],'020'


def videos(source):
    for group,x,y in pairs(source.values()):
        a,b = (join.trim(source[k]['video']) for k in (x,y))
        start,end = join.wrist_height(a).argmin()+1,join.wrist_height(b).argmin()
        for i,left in enumerate((a,a[:start],a[:max(start,len(a)-4)])):
            for j,right in enumerate((b,b[end:],b[min(end,4):])):
                for stride in (1,2):
                    v = np.concatenate((left,right))[::stride]
                    yield group,x,y,f'{i}{j}{stride}',v


def load(who,cases,ref):
    source = {}
    wanted = {k for g,a,b in pairs(cases) for k in (a,b)}
    assert len(wanted)==16
    for case in cases:
        k = case['id']
        if k not in wanted:
            continue
        row,video = base.measure((who,case))
        prev = ref[who,k]
        assert all(str(value)==prev[field] for field,value in row.items())
        source[k] = dict(**case,video=video)
    assert set(source)==wanted
    return source


def run():
    archived = json.loads(FROZEN.read_bytes())
    assert base.digest(HERE/'results043.csv')==archived['sha256']['results043.csv']
    ref = {(r['person'],r['id']):r for r in base.rows(HERE/'results043.csv')}
    archives,cases = old.manifest()
    assert len(list(pairs(cases)))==18
    generated = []
    with TemporaryDirectory(dir=WORK) as tmp, ExitStack() as stack:
        workers=[]
        # Check the extra diagnostics against the unmodified 0.4.4 recognizer on every input.
        for version,project,trace in [(VARS[0],SNAPSHOT,False),(VARS[1],old.ROOT,True),(VARS[1],old.ROOT,False)]:
            path = Path(tmp)/str(len(workers))
            hashes = external['build'](project,path,trace=trace)
            for name in ('SignRecognizer.cs','SignModel.bytes'):
                assert hashes[name]==archived['builds'][version][name]
            workers.append(stack.enter_context(subprocess.Popen(
                ['dotnet',path/'bin/Release/net8.0/Replay.dll',path/'SignModel.bytes'],
                stdin=subprocess.PIPE,stdout=subprocess.PIPE,cwd=path)))
        old.previous.init(old.ROOT/'.work/hold040')
        for archive in archives:
            who = Path(archive['name']).stem
            source = load(who,cases,ref)
            for group,x,y,key,v in videos(source):
                raw = v.astype('<f4').tobytes()
                a,b = external['classify'](workers,struct.pack('<i',len(v))+raw,verify_trace=True)
                assert all(a[k]==b[k] for k in a if k!='GreetingTerm')
                if a['GreetingTerm']!=b['GreetingTerm']:
                    assert a['predict']=='9001' and a['GreetingTerm'] is None and b['GreetingTerm']=='你好'
                result = 'compare' if a['Comparison'] else 'retry' if a['predict'] is None else a['predict']
                hand = b['Trace']['handFrames'] if 'handFrames' in b['Trace'] else None
                generated.append(dict(person=who,group=group,pair=x+'+'+y,key=key,
                    source=sha256(raw).hexdigest(),frames=len(v),shoulders=a['good'],detected=a['detected'],
                    active=hand,output=result,before=a['GreetingTerm'],after=b['GreetingTerm']))
            print(who,len(generated),flush=True)
    assert len(generated)==972
    target = WORK/'greetings044.csv'
    with target.open('w',encoding='utf8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=generated[0],lineterminator='\n')
        writer.writeheader()
        writer.writerows(generated)
    if (HERE/target.name).exists():
        assert base.digest(target)==base.digest(HERE/target.name)
    print('pair replay',base.digest(target))


if __name__=='__main__':
    run()
