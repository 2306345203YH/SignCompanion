"""Compare both fixed releases on the 636 + 972 regression inputs and 252 unused clips."""
from contextlib import ExitStack
import csv
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
HOLD = HERE.parent
ROOT = HERE.parents[5]
SNAP = ROOT/'.work/before_048'
NEW = ROOT/'.work/held048'
sys.path.insert(0,str(HOLD))
import replay_holdout047 as previous

VERSIONS = ('v047','v048')
SHA = '4289b3449a63005f08a779f8b8f84ea1a6e772d4bcfee9d489a98513508688bd'
INPUT = '9c55a19f5566b1af92e46629afb3edd148b7f208253babddfd846f15a3c1764a'
INDEX = '17dec17c5030cf0e133edece63064a0f67b228003f929a5407f4ae6a7ed5aade'
digest,read = previous.base.digest,previous.base.rows


def verify(folder):
    ref = json.loads(previous.FROZEN.read_bytes())
    assert previous.ROOT==ROOT and previous.HERE==HOLD
    for name in ('frozen047.json','summary047.json','results047.csv','greetings047.csv',
                 'Replay046.cs','replay_holdout047.py','replay_holdout046.py','greetings044.py'):
        path = HOLD/name
        assert digest(path)==digest(SNAP/path.relative_to(ROOT))
        if name in ref['sha256']:
            assert digest(path)==ref['sha256'][name]
    assert all(digest(previous.pairs.EXP/name)==value for name,value in ref['pair_code'].items())
    assert digest(NEW/'inputs.csv')==INDEX and digest(NEW/'clips.bin')==INPUT
    assert digest(NEW/'cases.csv')=='b1cb0798477ff4d5ac3ac3b14447a2aab0e01cbd3ded02729efedfa5186fd38b'
    assert digest(previous.FRAMES)==ref['sha256']['frames.bin']
    previous.WORK = previous.prior.WORK = folder
    builds = {v:previous.build(v,base/'unity/Assets') for v,base in zip(VERSIONS,(SNAP,ROOT),strict=True)}
    assert builds['v047']==ref['builds']['v047']
    assert builds['v048']=={**builds['v047'],'SignRecognizer.cs':SHA}
    files = [Path(__file__),previous.FROZEN,previous.FRAMES,HOLD/'results047.csv',HOLD/'greetings047.csv',
             NEW/'frozen.json',NEW/'cases.csv',NEW/'inputs.csv',NEW/'clips.bin']
    return dict(builds=builds,inputs={f.name:digest(f) for f in files},aspect=.75,fps=12,window=3.6)


def fresh():
    cases = read(NEW/'cases.csv')
    index = read(NEW/'inputs.csv')
    assert len(cases)==252 and len({r['sha256'] for r in cases})==252
    with (NEW/'clips.bin').open('rb') as f:
        for case,row in zip(cases,index,strict=True):
            assert all(row[k]==v for k,v in case.items())
            n, = struct.unpack('<i',f.read(4))
            assert n==int(row['samples'])
            raw = f.read(n*262*4)
            assert len(raw)==n*262*4
            yield row,raw
        assert not f.read(1)


def item(workers,ref,raw,kind):
    a,b = previous.classify(workers,raw)
    assert all(a[k]==b[k] for k in a if k not in ('term','partial','suggestion'))
    if a['term']!=b['term']:
        assert a['id']=='9001' and a['term'] is None and b['term']=='你好'
    if a['suggestion']!=b['suggestion']:
        assert a['partial']!=b['partial']
    row = {k:v for k,v in ref.items() if not k.startswith(('v046','v047'))}
    if kind=='fresh':
        row.update(source=sha256(raw).hexdigest(),shoulders=a['good'],detected=a['detected'])
    else:
        assert a['good']==int(ref['shoulders']) and a['detected']==int(ref['detected'])
    row.update(top=' '.join(a['top']),score=a['score'],gap=a['gap'],nearest=a['nearest'])
    for v,out in zip(VERSIONS,(a,b),strict=True):
        if kind=='fresh' and out['good']<8:
            state,code,term = 'retry','',''
        elif kind=='fresh' and out['id'] is not None:
            code = out['id']
            state = 'false_accept' if ref['group']=='outside' else ('same_id' if code==ref['target'] else 'different_id')
            term = out['term'] if out['term'] is not None else ''
        else:
            state,code,term = previous.answer(row,out,kind=='greetings')
        if v=='v047' and kind!='fresh':
            assert (state,code,term)==(ref[v],ref[v+'_ids'],ref[v+'_term'])
        row[v],row[v+'_ids'],row[v+'_term'] = state,code,term
    return row


def main():
    groups = dict(fresh=[],results=[],greetings=[])
    with TemporaryDirectory(dir=HERE) as lab, ExitStack() as stack:
        meta = verify(Path(lab))
        workers = [previous.prior.launch(stack,v) for v in VERSIONS]
        for ref,raw in fresh():
            groups['fresh'].append(item(workers,ref,raw,'fresh'))
        for ref,pair,raw in previous.sequences(previous.FRAMES,read(HOLD/'results047.csv'),read(HOLD/'greetings047.csv')):
            kind = 'greetings' if pair else 'results'
            groups[kind].append(item(workers,ref,raw,kind))
    assert all(w.returncode==0 for w in workers)
    assert [len(rows) for rows in groups.values()]==[252,636,972]
    for key,rows in groups.items():
        path = HERE/f'{key}048.csv'
        with path.open('w',encoding='utf8',newline='') as f:
            table = csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
            table.writeheader()
            table.writerows(rows)
        print(key,len(rows),sum(r['v047']!=r['v048'] or r['v047_term']!=r['v048_term'] for r in rows))
    (HERE/'frozen048.json').write_text(json.dumps(meta,indent=2)+'\n',encoding='utf8',newline='\n')
    from summarize048 import summarize
    summarize()


if __name__=='__main__':
    main()
