"""Fit a binary kernel ridge filter on training signers only. Preserve all base scores."""
from hashlib import sha256
from pathlib import Path
import json
import struct
import subprocess
import sys

import numpy as np
from scipy.linalg import solve
from scipy.spatial.distance import pdist, squareform

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]))
import train_recognizer as tr

WORK=tr.WORK/'verify054'
OLD=tr.WORK/'fit047'
WIDTH=40
RIDGE=.1

def main():
    rows=sorted((WORK/'points').glob('*.npy'))
    people=np.array([int(r.stem[:2])for r in rows])
    assert np.array_equal(people,np.repeat(np.arange(1,9),80))
    assert len({r.stem[3:]for r in rows})==80
    subprocess.run(['dotnet','build',tr.HERE/'Replay.csproj','-c','Release','--nologo'],check=True)
    vectors=tr.replay([tr.height_units(np.load(r))for r in rows])
    keep=np.array([v is not None for v in vectors])
    extra=np.stack([v for v in vectors if v is not None])
    assert np.isfinite(extra).all()
    before=json.loads((HERE.parent/'motion052/summary.json').read_bytes())
    base=(tr.WORK/'before_054'/tr.MODEL.relative_to(tr.ROOT)).read_bytes()
    assert sha256(base).hexdigest()==before['model']
    scale=np.frombuffer(base,'<f4',tr.DIM,980)
    table=tr.WORK/'fit045/table.npz'
    if table.exists():
        q=np.load(table)
        original,ids=q['x'],q['p']
    else:
        original,_,ids,_=tr.table(list(range(1,9)),scale)
    x=np.vstack((original,extra))
    who=np.r_[ids,people[keep]]
    y=np.r_[np.zeros(len(original)),np.ones(len(extra))]
    d=pdist(x*scale,'cityblock')
    K=squareform(np.exp(-d/WIDTH))
    np.fill_diagonal(K,1+RIDGE)
    report=dict(frames=sum(len(np.load(r))for r in rows),kept=len(extra),excluded=[r.stem for r,v in zip(rows,keep)if not v],width=WIDTH,ridge=RIDGE,models=[])
    for f in range(9):
        old=(OLD/f'fold{f}.bytes').read_bytes() if f else base
        h=sha256(old).hexdigest()
        assert h==(before['folds'][f-1] if f else before['model'])
        known=original[ids!=f].astype('<f4').tobytes()
        assert known==old[980+4*tr.DIM:980+4*tr.DIM+len(known)]
        mask=who!=f
        alpha=solve(K[np.ix_(mask,mask)],y[mask],assume_a='pos',overwrite_a=True)
        new=extra[people[keep]!=f]
        chunk=struct.pack('<4sif',b'OUT1',len(new),WIDTH)+new.astype('<f4').tobytes()+alpha.astype('<f4').tobytes()
        if f==0 and chunk!=(HERE/'outside.bin').read_bytes():
            raise ValueError('Outside classifier differs from the packaged weights')
        data=old+chunk
        (WORK/f'fold{f}.bytes').write_bytes(data)
        report['models'].append(sha256(data).hexdigest())
        print(f,len(new),report['models'][-1],flush=True)
    (WORK/'fit.json').write_text(json.dumps(report,indent=2)+'\n','utf8')

if __name__=='__main__':
    main()
