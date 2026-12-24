"""Check input integrity, overlap and order without loading a recognizer."""
from hashlib import sha256
import json
import struct
import numpy as np

from freeze import CACHE, HERE, HOLD, ROOT, WORK, digest, rows, select


def verify():
    plan = json.loads((HERE/'frozen.json').read_bytes())
    ready = json.loads((HERE/'ready.json').read_bytes())
    for name,h in plan['files'].items():
        assert digest(ROOT/name)==h,name
    for name,h in plan['archives'].items():
        assert digest(WORK/'hold040'/name)==h,name
    assert digest(HERE/'cases.csv')==plan['cases']
    assert digest(HERE/'frozen.json')==ready['frozen.json']
    assert digest(HERE/'inputs.csv')==digest(CACHE/'inputs.csv')==ready['inputs.csv']
    assert digest(HERE/'ready.json')==digest(CACHE/'ready.json')
    assert digest(CACHE/'clips.bin')==ready['clips.bin']
    assert (ready['fps'],ready['aspect'],ready['window'])==(12,.75,3.6)
    selected,taken = select()
    cases = rows(HERE/'cases.csv')
    index = rows(HERE/'inputs.csv')
    expected = [(p,*item) for p in ('11','12','13') for item in selected]
    assert [tuple(r.values())[:-1] for r in cases]==expected
    assert len(cases)==len(index)==len({r['sha256'] for r in cases})==ready['n']==144
    old = [x for file in ('results048.csv','fresh048.csv') for x in rows(HOLD/'compare048'/file)]
    assert {x['id'] for x in old}==taken
    assert len(old)==888 and not {x['sha256'] for x in old}&{r['sha256'] for r in cases}
    assert sum(int(r['frames']) for r in index)==ready['frames']
    assert sum(int(r['samples']) for r in index)==ready['samples']
    unique = set()
    shoulders = []
    hands = []
    with (CACHE/'clips.bin').open('rb') as f:
        for case,row in zip(cases,index,strict=True):
            assert all(row[k]==v for k,v in case.items())
            n, = struct.unpack('<i',f.read(4))
            assert n==int(row['samples'])
            raw = f.read(n*262*4)
            unique.add(sha256(raw).hexdigest())
            seq = np.frombuffer(raw,dtype='<f4').reshape(n,262)
            assert np.isfinite(seq).all()
            shoulders.append(int(((seq[:,177]>=.5)&(seq[:,181]>=.5)).sum()))
            hands.append(int((seq[:,1]>0).sum()))
        assert not f.read(1)
    assert len(unique)==len(index) and not unique&{r['source'] for r in old}
    print('Verified',len(index),'clips. Minimum frames with shoulders / hands:',min(shoulders),min(hands))
    print('Clips with <8 shoulder frames / <3 hand frames:',sum(n<8 for n in shoulders),sum(n<3 for n in hands))


if __name__=='__main__':
    verify()
