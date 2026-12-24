"""Compare unchanged and mirrored camera pixels using the two Unity classifiers."""
import argparse
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
import csv
from hashlib import sha256
import json
from pathlib import Path
from subprocess import run
import struct
import sys
from tempfile import TemporaryDirectory

import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'tilt'))
from frames import begin,detect_views,MODES,TOOL
import train_recognizer as tr
from compare054 import MODELS,build, ROOT,MODEL,CODE,SOURCE,PREVIOUS,REF,DT,paired,digest

WORK=ROOT/'.work/loc049/pixels'


def extract(pair):
    person,key=pair
    path=WORK/f'{person}-{key}.npy'
    if not path.exists():
        seq=detect_views(pair)
        np.save(path,seq,allow_pickle=False)
    return path


def test(job):
    data,mode,start,dll,folder=job
    path=folder/f'{mode}-{start}.in'
    with path.open('wb') as stream:
        for seq in data:
            v=seq[mode]
            stream.write(struct.pack('<i',len(v)))
            stream.write(v.astype('<f4').tobytes())
    output=path.with_suffix('.out')
    run(['dotnet',dll,path,output,ROOT/MODEL,'.75',PREVIOUS/MODEL],check=True)
    values=np.fromfile(output,dtype=[('pair',DT,2),('kind','u1')])
    assert len(values)==len(data) and (values['kind']<4).all()
    return values['pair']


def main(workers):
    assert digest(ROOT/CODE)==SOURCE and digest(PREVIOUS/CODE)==REF['source']
    assert digest(ROOT/MODEL)==MODELS[0] and digest(PREVIOUS/MODEL)==REF['model']
    known=tr.IDS[:-1]
    outside=(TOOL/'unseen.txt').read_text().split()+(TOOL/'novel_031.txt').read_text().split()
    sources=[(p,k) for p in (9,10) for k in known+outside]
    assert len(known)==236 and len(outside)==len(set(outside))==100 and not set(outside).intersection(known)
    WORK.mkdir(parents=True,exist_ok=True)
    if workers:
        with ProcessPoolExecutor(max_workers=workers,initializer=begin) as pool:
            list(pool.map(extract,sources))
    views=[np.load(WORK/f'{p}-{k}.npy',allow_pickle=False) for p,k in sources]
    h=sha256()
    for view in views: h.update(view.tobytes())
    reference=json.loads((HERE.parent/'tilt/holdout045.json').read_bytes())
    assert h.hexdigest()==reference['sha256']
    assert sum(v.shape[1] for v in views)==reference['frames_per_mode']
    paired.BASE=PREVIOUS
    report=dict(before=REF['source'],after=SOURCE,model=MODELS[0],inputs=h.hexdigest(),
                frames=reference['frames_per_mode'],modes={})
    changes=[]
    with TemporaryDirectory(dir=WORK) as tmp:
        folder=Path(tmp)
        dll=build(folder)
        for j,name in enumerate(MODES):
            jobs=[(views[i:i+84],j,i,dll,folder) for i in range(0,len(views),84)]
            with ThreadPoolExecutor(4) as pool:
                output=np.concatenate(list(pool.map(test,jobs)))
            good=np.array([(v[j,:,[177,181]].min(axis=0)>=.5).sum()>=8 for v in views])
            ids=np.asarray([k for p,k in sources])
            inside=np.isin(ids,known)
            summary=dict(insufficient=int(sum(~good)))
            for version,o in zip(('053','054'),output.T,strict=True):
                answer=o['result'].astype('U')
                direct=good&(answer!='----')
                summary[version]=dict(correct=int(sum(inside&direct&(ids==answer))),
                    wrong=int(sum(inside&direct&(ids!=answer))),uncertain=int(sum(inside&~direct)),
                    outside=int(sum(~inside&direct)),partial=int(sum(good&o['partial'])))
            for i in np.flatnonzero(good&(output[:,0]!=output[:,1])):
                p,k=sources[i]
                a,b=output[i]
                def answer(v):
                    if v['partial']:return 'partial'
                    if v['compare']:return 'compare'
                    if v['suggestion']!=b'----':return 'suggest_'+v['suggestion'].decode()
                    return v['result'].decode()
                changes.append((name,p,k,'known' if inside[i] else 'outside',
                                answer(a),answer(b),float(b['score'])))
            old=json.loads((HERE.parent/'motion052/pixels.json').read_bytes())['modes'][name]
            assert summary['053']==old['052']
            print(name,summary,flush=True)
            report['modes'][name]=summary
    path=HERE/'pixel_changes.csv'
    with path.open('w',encoding='utf8',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(('mode','person','target','group','previous','answer','score'))
        w.writerows(changes)
    report['changes']=digest(path)
    (HERE/'pixels.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--extract',type=int,default=0,help='Regenerate missing keypoint files with N processes')
    main(parser.parse_args().extract)
