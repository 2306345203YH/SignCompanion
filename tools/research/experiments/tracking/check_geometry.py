"""Compare public SignRecognizer.Predict calls after centered, aspect-preserving projection."""
import csv
from hashlib import sha256
import json
from pathlib import Path
import shutil
from struct import pack
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np

sys.dont_write_bytecode = True
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(OUT.parents[1]))
from train_recognizer import clip, WORK, HERE, ROOT, MODEL, IDS, EXCLUSIONS

CS = ROOT/'unity/Assets/Scripts/SignRecognizer.cs'
SIZES = [(256,256), (1080,1920), (480,640), (1920,1080)]


def project(data,w,h):
    a = data.astype(np.float64)
    hands = a[:,:130].reshape(-1,2,65)
    pose = a[:,130:].reshape(-1,33,4)
    side = min(w,h)
    for positions in (hands[:,:,2:].reshape(len(a),2,21,3),pose[:,:,:3]):
        assert np.shares_memory(a,positions)
        positions[...,0] = (positions[...,0]*side + (w-side)/2)/w
        positions[...,1] = (positions[...,1]*side + (h-side)/2)/h
        positions[...,2] *= side/w
    hands[hands[:,:,1]==0] = 0
    pose[pose[:,:,3]==0] = 0
    return a.astype('<f4')


def main():
    unseen = (HERE/'unseen.txt').read_text().split()
    groups = {'isolated': [i for i in IDS if i!='9001'], 'composite':['9001'],
              'known_negative':EXCLUSIONS, 'out_of_vocab':unseen}
    cases = [(p,k,g) for g,ids in groups.items() for p in [9,10] for k in ids]
    assert len(set(cases))==len(cases)==606
    report = dict(model_sha256=sha256(MODEL.read_bytes()).hexdigest(),
                  classifier_sha256=sha256(CS.read_bytes()).hexdigest(),
                  groups={k:len(v)*2 for k,v in groups.items()}, results={})
    baseline = {(int(r['subject']),r['reference']):r for r in csv.DictReader(
        (HERE/'evaluation.csv').read_text('utf8').splitlines()) if r['kind']!='control'}
    parent = WORK/'geometry'
    parent.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=parent) as tmp:
        folder=Path(tmp)
        shutil.copy(CS,folder)
        shutil.copy(OUT/'GeometryCheck.cs',folder)
        (folder/'Check.csproj').write_text('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup>'
            '<OutputType>Exe</OutputType><TargetFramework>net8.0</TargetFramework></PropertyGroup></Project>')
        subprocess.run(['dotnet','build','-c','Release','--nologo'],cwd=folder,check=True)
        frames=folder/'data.bin'
        with frames.open('wb') as f:
            for p,k,_ in cases:
                data = clip(p,k,'upper_hands')
                for w,h in SIZES:
                    f.write(pack('<fi',w/h,len(data)))
                    f.write(project(data,w,h).tobytes())
        output=subprocess.run(['dotnet',folder/'bin/Release/net8.0/Check.dll',MODEL,frames],
                              cwd=folder,stdout=subprocess.PIPE,check=True).stdout
    rows = [json.loads(line) for line in output.splitlines()]
    assert len(rows)==len(cases)*len(SIZES)
    original=rows[::len(SIZES)]
    for (p,k,_),row in zip(cases,original,strict=True):
        prev=baseline[p,k]
        assert row['predict']==(prev['prediction'] if prev['prediction'] else None)
        assert row['comparison']==([prev['top1'],prev['top2']] if int(prev['comparison']) else [])
        assert abs(row['score']-float(prev['match']))<1e-6,(p,k)
    for i,(w,h) in enumerate(SIZES):
        values=rows[i::len(SIZES)]
        changed={name:[f'{p}/{k}' for (p,k,_),a,b in zip(cases,original,values,strict=True) if a[name]!=b[name]]
                 for name in ['predict','retry','shown','comparison']}
        report['results'][f'{w}x{h}']=dict(cases=len(values),
            accepted=sum(r['predict'] is not None for r in values),changes=changed,
            comparisons=sum(bool(r['comparison']) for r in values),
            max_score_delta=max(abs(float(np.float32(a['score']))-float(np.float32(b['score']))) for a,b in zip(original,values)))
    print(json.dumps(report,indent=2))
    (OUT/'geometry.json').write_text(json.dumps(report,indent=2)+'\n')
    assert all(not any(v['changes'].values()) for v in report['results'].values())
    assert all(v['max_score_delta']<1e-5 for v in report['results'].values())


if __name__=='__main__':
    main()
