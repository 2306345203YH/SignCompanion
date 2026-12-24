"""Compare two frozen app versions on the same rotated pixels from signers 9 and 10."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path
import json
import shutil
import subprocess
from tempfile import TemporaryDirectory

from frames import HERE, ROOT, TOOL, MODES, begin, detect_views, np
import train_recognizer as tr


def test(folder, base, sources, inputs, truth):
    classifier = base/'unity/Assets/Scripts/SignRecognizer.cs'
    model = base/'unity/Assets/Resources/SignModel.bytes'
    for src in (classifier, TOOL/'Replay.cs'):
        shutil.copy(src, folder)
    (folder/'Replay.csproj').write_text('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup>'
        '<TargetFramework>net8.0</TargetFramework><OutputType>Exe</OutputType></PropertyGroup></Project>')
    subprocess.run(['dotnet','build','-c','Release','--nologo'],cwd=folder,check=True)
    tr.RUNTIME=folder/'bin/Release/net8.0/Replay.dll'
    known=np.isin(truth,tr.IDS)
    result=dict(classifier=sha256(classifier.read_bytes()).hexdigest(),
                model=sha256(model.read_bytes()).hexdigest())
    for i,mode in enumerate(MODES):
        videos=[batch[i] for batch in inputs]
        output=tr.replay(videos,model,aspect=.75)
        visible=np.array([(v[:,[177,181]].min(1)>=.5).sum()>=8 for v in videos])
        accepted=output['accepted'] & visible
        first=output['top'][:,0].astype('U4')
        correct=(first==truth)&accepted
        wrong=known&accepted&~correct
        result[mode]=dict(correct=int(sum(correct)),wrong=int(sum(wrong)),
                         retry=int(sum(known&~accepted)),outside=int(sum(~known&accepted)),
                         errors=[f'{sources[k][0]}/{truth[k]}>{first[k]}' for k in np.flatnonzero(wrong)])
        print(mode,result[mode],flush=True)
    return result


if __name__=='__main__':
    words=[k for k in tr.IDS if k!='9001']
    outside=(TOOL/'unseen.txt').read_text().split()+(TOOL/'novel_031.txt').read_text().split()
    assert len(set(outside))==100 and not set(outside).intersection(tr.IDS)
    inputs=[]
    sources=[(p,code) for p in (9,10) for code in words+outside]
    with ProcessPoolExecutor(max_workers=10,initializer=begin) as pool:
        for i,views in enumerate(pool.map(detect_views,sources),1):
            inputs.append(views)
            if i%50==0:print(i,len(sources),flush=True)
    truth=np.array([code for _,code in sources])
    report=dict(people=[9,10],known=2*len(words),outside=2*len(outside),
                frames_per_mode=sum(v.shape[1] for v in inputs),
                sha256=sha256(b''.join(v.tobytes() for v in inputs)).hexdigest())
    for version,base in [('044',ROOT/'.work/before_045'),('045',ROOT)]:
        with TemporaryDirectory() as tmp:
            report[version]=test(Path(tmp),base,sources,inputs,truth)
    (HERE/'holdout045.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
