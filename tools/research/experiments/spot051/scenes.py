"""Use the same two production classifiers on the 1,860 multi-scene inputs."""
from contextlib import ExitStack
from collections import Counter
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import csv
import struct

HERE = Path(__file__).resolve().parent
BASE = HERE.parent/'robust/holdout/compare048'
from runpy import run_path
archive = run_path(str(BASE/'compare.py'))
ROOT, previous, read, fresh, HOLD, INPUT, NEW, digest = [archive[k] for k in
    ('ROOT','previous','read','fresh','HOLD','INPUT','NEW','digest')]

with TemporaryDirectory() as tmp, ExitStack() as stack:
    previous.WORK = previous.prior.WORK = Path(tmp)
    versions = {'050':ROOT/'.work/before_051','051':ROOT}
    builds = {k:previous.build(k,path/'unity/Assets') for k,path in versions.items()}
    old=json.loads((HERE.parent/'decision050/multi.json').read_bytes())
    assert builds['050']==old['builds']['050']
    assert builds['051']==dict(builds['050'],**{'SignRecognizer.cs':'643d2d8e4d265d9e915ee122c6c6e2f866e109d28679fc5021d28e28b6df2fe6'})
    rows=[]
    workers = [previous.prior.launch(stack,k) for k in versions]
    assert digest(NEW/'clips.bin')==INPUT
    cases = [(r,False,v) for r,v in fresh()]
    cases.extend(previous.sequences(previous.FRAMES,read(HOLD/'results047.csv'),read(HOLD/'greetings047.csv')))
    refs = read(BASE/'fresh048.csv')+read(BASE/'results048.csv')+read(BASE/'greetings048.csv')
    with (HERE.parent/'decision050/multi.csv').open(encoding='utf8') as f:
        prior=list(csv.DictReader(f))
    changes = []
    counts = Counter()
    for i,((r,pair,v),ref) in enumerate(zip(cases,refs,strict=True)):
        assert sha256(v).hexdigest()==ref['source']
        data = struct.pack('<i',len(v)//1048)+v
        for worker in workers:
            worker.stdin.write(data)
            worker.stdin.flush()
        a,b = [json.loads(w.stdout.readline()) for w in workers]
        assert int(ref['shoulders'])==a['good']==b['good']
        assert ' '.join(a['top'])==ref['top'] and a['score']==float(ref['score'])
        if i<252:
            answer = 'false_accept' if ref['group']=='outside' else ('same_id' if ref['target']==a['id'] else 'different_id')
            if a['id'] is None: answer=previous.answer(ref,a,False)[0]
        else:
            answer=previous.answer(ref,a,pair)[0]
        assert v and prior[i]['source']==ref['source'] and answer==prior[i]['after'],(i,ref,answer)
        group='new' if i<252 else 'pairs' if pair else 'previous'
        counts[group]+=1
        def outcome(o):
            if o['good']<8:return 'retry'
            if i<252 and o['id']:
                if ref['group']=='outside':return 'false_accept'
                return 'same_id' if ref['target']==o['id'] else 'different_id'
            return previous.answer(ref,o,pair)[0]
        rows.append(dict(person=ref['person'],group=group+'_'+ref['group'],
                         target=ref['target'] if i<252 else ref['pair'] if pair else ref['recognition_id'],
                         source=ref['source'],before=outcome(a),after=outcome(b)))
        if a!=b:
            changes.append(dict(index=i,group=group,source=ref['source'],before=a,after=b))
    for w in workers:
        w.stdin.close()
        assert w.wait()==0
    assert counts==dict(new=252,previous=636,pairs=972)
    with (HERE/'multi.csv').open('w',newline='',encoding='utf8') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    report=dict(builds=builds,counts=counts,changes=changes,detail=digest(HERE/'multi.csv'))
    (HERE/'multi.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n','utf8')
    print(counts,len(changes))
