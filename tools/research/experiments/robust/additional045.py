"""Extract the same 212 isolated signs for each of two additional CSL-Robust-T participants."""
from concurrent.futures import ProcessPoolExecutor
import hashlib
import prepare as pr

ROOT=pr.ROOT
SRC=ROOT/'.work/data045/robust'
OUT=ROOT/'.work/fit045/points'
ARCHIVES={
    9:'72f986fdcdf3414e2cea6b4917fdd2c0d51a5cb8da0f03668efa6008912668e2',
    10:'6140a46134ad0595ca9316641fdaa9e05c14c6653baba7cc4f3fd325cdf330e5'
}


def items():
    pairs={(r['source'],r['target']) for r in pr.records('training043.csv')}
    assert len(pairs)==len(dict(pairs))==212
    assert len({t for k,t in pairs if t!='outside'})==125
    return sorted(pairs)


def extract(job):
    who,k=job
    assert who in ARCHIVES
    return pr.extract(who,k,SRC,OUT)


if __name__=='__main__':
    for p,digest in ARCHIVES.items():
        with (SRC/f'{p:02}.zip').open('rb') as stream:
            assert hashlib.file_digest(stream,'sha256').hexdigest()==digest
    jobs=[(p,k) for p in ARCHIVES for k,t in items()]
    OUT.mkdir(exist_ok=True,parents=True)
    with ProcessPoolExecutor(max_workers=7,initializer=pr.init) as pool:
        total=0
        for i,n in enumerate(pool.map(extract,jobs),1):
            total+=n
            if i%50==0 or i==len(jobs):print(i,'clips,',total,'samples',flush=True)

