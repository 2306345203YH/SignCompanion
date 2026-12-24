"""Use the same two production classifiers on the 1,860 multi-scene inputs."""
from contextlib import ExitStack
from collections import Counter
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import struct
import sys

HERE = Path(__file__).resolve().parent
BASE = HERE.parent/'robust/holdout/compare048'
from runpy import run_path
archive = run_path(str(BASE/'compare.py'))
ROOT, previous, read, fresh, HOLD, INPUT, NEW, digest, SHA = [archive[k] for k in
    ('ROOT','previous','read','fresh','HOLD','INPUT','NEW','digest','SHA')]

with TemporaryDirectory() as tmp, ExitStack() as stack:
    previous.WORK = previous.prior.WORK = Path(tmp)
    versions = {'048':ROOT/'.work/before_049','049':ROOT}
    builds = {k:previous.build(k,path/'unity/Assets') for k,path in versions.items()}
    assert builds['048']['SignRecognizer.cs']==SHA
    assert builds['049']==dict(builds['048'], **{'SignRecognizer.cs':'c6b9d8aa7e6afeeea9b31fe83c52fd50018c1e014dc2d631402ae7370ae83ae0'})
    workers = [previous.prior.launch(stack,k) for k in versions]
    assert digest(NEW/'clips.bin')==INPUT
    cases = [(r,False,v) for r,v in fresh()]
    cases.extend(previous.sequences(previous.FRAMES,read(HOLD/'results047.csv'),read(HOLD/'greetings047.csv')))
    refs = read(BASE/'fresh048.csv')+read(BASE/'results048.csv')+read(BASE/'greetings048.csv')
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
        assert answer==ref['v048'],(i,ref,answer)
        group='new' if i<252 else 'pairs' if pair else 'previous'
        counts[group]+=1
        if a!=b:
            assert a['id'] is None and not any(a[k] for k in ('term','comparison','suggestion','partial'))
            changes.append(dict(index=i,group=group,source=ref['source'],before=a,after=b))
    for w in workers:
        w.stdin.close()
        assert w.wait()==0
    assert counts==dict(new=252,previous=636,pairs=972)
    report=dict(builds=builds,counts=counts,changes=changes)
    (HERE/'multi.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n','utf8')
    print(report)
