"""File-integrity and input-format checks only."""
import json
from pathlib import Path
import struct
from collections import Counter

import numpy as np

from freeze import HERE, WORK, ROOT, HOLD, ROB, digest, rows

freeze = json.loads((HERE/'frozen.json').read_bytes())
inputs = json.loads((HERE/'ready.json').read_bytes())
source = json.loads((WORK/'data045/robust.json').read_bytes())
doi = json.loads((WORK/'data045/dc_robust.json').read_bytes())['data']
assert doi['id']==source['doi']=='10.6084/m9.figshare.34992793.v1'
assert doi['attributes']['rightsList'][0]['rightsIdentifier']=='cc-by-4.0'
assert source['version']==1
for a in rows(HOLD/'archives.csv'):
    f, = [v for v in source['files'] if str(v['id'])==a['file_id']]
    assert source['folder_structure'][a['file_id']]==a['folder']=='CSL-Robust-T'
    assert (f['name'],str(f['size']),f['computed_md5'],f['download_url'])==(a['name'],a['bytes'],a['md5'],a['url'])
assert digest(HERE/'cases.csv')==freeze['cases']
for f,h in freeze['files'].items():
    assert digest(ROOT/f)==h,f
for f in ('frozen.json','inputs.csv','clips.bin'):
    assert digest(HERE/f)==inputs[f],f
cases = rows(HERE/'cases.csv')
index = rows(HERE/'inputs.csv')
assert len(index)==len(cases)==len(set(x['sha256'] for x in cases))==252
assert sum(int(x['frames']) for x in index)==inputs['frames']
assert sum(int(x['samples']) for x in index)==inputs['samples']
for who in ('11','12','13'):
    assert Counter(x['stratum']for x in index if x['person']==who)==dict(ix=20,th=20,ixth=20,neutral=20,same=4)
assert not {x['id'] for x in index}&{x['source']for x in rows(ROB/'training043.csv')}
assert not {x['id'] for x in index}&{x['id']for x in rows(HOLD/'cases.csv')}
with (HERE/'clips.bin').open('rb') as f:
    for case,row in zip(cases,index,strict=True):
        assert all(row[k]==v for k,v in case.items())
        n, = struct.unpack('<i',f.read(4))
        assert n==int(row['samples'])
        seq = np.frombuffer(f.read(n*262*4),dtype='<f4').reshape(n,262)
        assert np.isfinite(seq).all()
    assert not f.read(1)
print('Verified archives, metadata, frozen input list, binary shape, order and hashes.',inputs)
