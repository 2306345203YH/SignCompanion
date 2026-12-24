"""Replay the 672 previously tracked portrait clips without re-extracting landmarks."""
from io import BytesIO
from pathlib import Path
import struct
import sys
from zipfile import ZipFile
import json
from hashlib import sha256

import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tracking'))
from check_portrait import FRAMES, OUT, HERE, MODEL, IDS, metrics, replay


if __name__=='__main__':
    words = [k for k in IDS if k!='9001']
    outside = (HERE/'unseen.txt').read_text().split()+(HERE/'novel_031.txt').read_text().split()
    samples = [(p,k) for p in (9,10) for k in words+outside]
    rows=json.loads(Path('.work/fit046/net_portrait.json').read_bytes())
    assert [(r['person'],r['key']) for r in rows]==samples
    buf=BytesIO(Path('.work/fit046/portrait.bin').read_bytes())
    clips=[]
    for p,k in samples:
        n,=struct.unpack('<i',buf.read(4))
        assert n==36
        data=np.frombuffer(buf.read(36*262*4),dtype='<f4').reshape(36,262)
        with ZipFile(FRAMES/str(p)/(k+'.zip')) as z:kept=min(28,len(z.namelist()))
        clips.append((data,data[5:5+kept]))
    assert not buf.read()
    truth = np.array([k for _,k in samples])
    known = np.isin(truth,words)
    result = dict(model_sha256=sha256(MODEL.read_bytes()).hexdigest(),width=480,height=640,
                  fps=10,frames=36,outside=int((~known).sum()))
    for j,variant in enumerate(['whole_window','action_only']):
        sequences = [c[j] for c in clips]
        output = replay(sequences,MODEL,aspect=.75)
        if variant=='whole_window':
            too_short = np.array([np.sum(np.min(x[:,[177,181]],axis=1)>=.5)<8 for x in sequences])
            output['accepted'][too_short] = False
            result['insufficient_body'] = int(too_short.sum())
        result[variant] = dict(isolated=metrics(output[known],truth[known]),
                               false_alarms=int(output['accepted'][~known].sum()))
    (OUT/'portrait.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result)
