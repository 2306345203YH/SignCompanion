"""Use reviewed 013,176,320 training recordings, preserving the old two verifier sections."""
from pathlib import Path
from hashlib import sha256
import csv,sys,struct
import numpy as np
from scipy.spatial.distance import pdist, squareform
ROOT=Path.cwd()
sys.path.insert(0,str(ROOT/'tools/research'))
import train_recognizer as tr

W=ROOT/'.work'
OUT=W/'adapt050/expanded'
def reviewed():
    rows=[r for r in csv.DictReader(open(tr.HERE/'experiments/coverage050/candidates.csv',encoding='utf8')) if r['use']=='train']
    assert len(rows)==len(set((r['person'],r['source'])for r in rows))==29
    assert all(1<=int(r['person'])<=10 and {'013':'0927','176':'3504','320':'6304'}[r['source']]==r['target'] for r in rows)
    raw=[np.load(W/'coverage050/points'/f"{r['person']}-{r['source']}.npy")for r in rows]
    x=np.stack(tr.replay([tr.height_units(v) for v in raw]))
    assert x.shape==(29,tr.DIM) and np.isfinite(x).all()
    return x,np.array([tr.IDS.index(r['target'])+2*tr.ROBUST for r in rows]),np.array([int(r['person'])for r in rows])
def fit():
    OUT.mkdir(exist_ok=True,parents=True)
    sc=np.load(tr.HERE/'feature_scales.npy').ravel()
    tab=np.load(W/'fit045/table.npz')
    x,y,p=[np.concatenate([tab[k],arr])for k,arr in zip('xyp',reviewed(),strict=True)]
    assert len(x)==4135
    d=squareform(pdist(x*sc,'cityblock'))
    for i in range(9):
        old=(W/f'fit047/fold{i}.bytes').read_bytes()
        n=struct.unpack_from('<i',old,8)[0]
        size=980+4*1424+4*n*(1424+237)
        assert old[size:size+4]==b'HLO1'
        idx=np.flatnonzero(p!=i)
        assert x[idx[:n]].astype('<f4').tobytes()==old[980+4*1424:980+4*1424*(n+1)]
        path=OUT/f'fold{i}.bytes'
        tr.save_model(x[idx],y[idx],path,d[np.ix_(idx,idx)],sc)
        path.write_bytes(path.read_bytes()+old[size:])
        print('Expanded',i,len(idx),sha256(path.read_bytes()).hexdigest(),flush=True)
if __name__=='__main__':fit()
