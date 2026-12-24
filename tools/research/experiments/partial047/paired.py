"""Paired 0.4.6/0.4.7 verification on the unchanged 01–08 development inputs."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
from runpy import run_path
import struct
from subprocess import run
from tempfile import TemporaryDirectory

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
WORK = ROOT/'.work/cross047'
PREVIOUS = HERE.parent/'partial046'
REF = json.loads((PREVIOUS/'summary046.json').read_bytes())
BASE = ROOT/'.work/before_047'
OLD = ROOT/'.work/fit045/combined'
NEW = ROOT/'.work/fit047'
CODE = Path('unity/Assets/Scripts/SignRecognizer.cs')
MODEL = Path('unity/Assets/Resources/SignModel.bytes')
SOURCE = '65ae533a27eb6b65307e0ca59787b577da247b6c5cc3d5755653b963bca60341'
PACKED = '8dd4d7b1aef749e0fd7720fe07882aa4bf09c2d0ef52bd1877c9f78d2f68c07f'
api = run_path(str(PREVIOUS/'replay.py'))
PEOPLE, REPLAY, POSITIVE, scenes, triples, check = [api[k] for k in
    ('PEOPLE','REPLAY','POSITIVE','scenes','triples','check')]
digest = check.digest
DT = [('result','S4'),('top','S12'),('score','<f4'),('gap','<f4'),('nearest','<f4'),
      ('term','u1'),('compare','?'),('partial','?'),('suggestion','S4')]


def validate():
    assert digest(REPLAY)==REF['runtime'] and digest(BASE/CODE)==REF['source']
    assert digest(ROOT/CODE)==SOURCE and digest(ROOT/MODEL)==PACKED
    for p in (0,*PEOPLE):
        before,after = [f/f'fold{p}.bytes' for f in (OLD,NEW)]
        assert digest(before)==(REF['folds'][p-1] if p else digest(BASE/MODEL))
        old,new = before.read_bytes(),(after if p else ROOT/MODEL).read_bytes()
        assert new.startswith(old) and len(new)==len(old)+16+4*268612
        assert struct.unpack_from('<4siii',new,len(old))==(b'TCN1',8,238,268612)


def build(folder):
    runtime = REPLAY.read_text('utf8')
    common = runtime[:runtime.index('                if (classify)')]
    common = common.replace('args.Length == 4','args.Length >= 4')
    common = common.replace('        var recognizer =','        var old = new Previous.SignRecognizer(File.ReadAllBytes(args[4]));\n        var recognizer =')
    common = common.replace('                recognizer.Reset();','                recognizer.Reset();\n                old.Reset();')
    add = next(line for line in runtime.splitlines() if 'recognizer.Add(' in line)
    common = common.replace(add,add+'\n'+add.replace('recognizer','old'))
    write = '''
                {
                    var id = obj.Classify(out float score, out string[] top, out float gap, out float nearest);
                    var shown = obj.Predict(out float displayed, out string guidance);
                    bool compare = obj.Comparison.Length>0;
                    bool partial = obj.PartialGreeting;
                    string one = obj.Suggestion;
                    int term = Array.IndexOf(new string[] {null,"你好","早上好","下午好","晚上好"}, obj.GreetingTerm);
                    if (id!=shown || score!=displayed || (id==null)!=!string.IsNullOrWhiteSpace(guidance)
                        || (id!=null && id!=top[0]) || term<0 || (term!=0 && id!="9001")
                        || (compare && (obj.Comparison.Length!=2 || obj.Comparison[0]!=top[0] || obj.Comparison[1]!=top[1]))
                        || (one!=null && (one=="9001" || one!=top[0]))
                        || (id==null?0:1)+(compare?1:0)+(partial?1:0)+(one==null?0:1)>1)
                        throw new InvalidDataException("Contradictory outputs");
                    output.Write(Encoding.ASCII.GetBytes(id ?? "----"));
                    output.Write(Encoding.ASCII.GetBytes(top.Length==0 ? "------------" : string.Concat(top)));
                    output.Write(score);
                    output.Write(gap);
                    output.Write(nearest);
                    output.Write((byte)term);
                    output.Write(compare);
                    output.Write(partial);
                    output.Write(Encoding.ASCII.GetBytes(one ?? "----"));
                }
'''
    src = common + write.replace('obj.', 'old.') + write.replace('obj.', 'recognizer.') + '            }\n        }\n    }\n}\n'
    (folder/'Previous.cs').write_text('namespace Previous {\n'+(BASE/CODE).read_text('utf8')+'\n}',encoding='utf8')
    (folder/'SignRecognizer.cs').write_bytes((ROOT/CODE).read_bytes())
    (folder/'Replay.cs').write_text(src,encoding='utf8')
    (folder/'Replay.csproj').write_text('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup>'
        '<TargetFramework>net8.0</TargetFramework><OutputType>Exe</OutputType></PropertyGroup></Project>')
    run(['dotnet','build','-c','Release','--nologo'],cwd=folder,check=True)
    return folder/'bin/Release/net8.0/Replay.dll'


def one(p,dll):
    keys,jobs = [],[]
    for mode,aspect,rows in [*scenes(p),*triples(p)]:
        for start in range(0,len(rows),256):
            chunk = rows[start:start+256]
            src = WORK/f'{p}-{len(jobs)}.input'
            with src.open('wb') as f:
                for group,name,v in chunk:
                    raw = v.astype('<f4').tobytes()
                    f.write(struct.pack('<i',len(v)))
                    f.write(raw)
                    keys.append((p,mode,group,name,sha256(raw).hexdigest()))
            jobs.append((src,aspect,len(chunk)))
    def measure(job):
        src,aspect,n = job
        dest = src.with_suffix('.result')
        run(['dotnet',dll,src,dest,NEW/f'fold{p}.bytes',str(aspect),OLD/f'fold{p}.bytes'],check=True)
        res = np.fromfile(dest,dtype=DT).reshape(n,2)
        for k in ('top','score','gap','nearest','term'):
            assert np.array_equal(res[k][:,0],res[k][:,1]),(src,k)
        assert np.array_equal(*(res['result']==b'9001').T)
        src.unlink()
        dest.unlink()
        print(p,src.name,n,flush=True)
        return res
    with ThreadPoolExecutor(3) as pool:
        out = np.concatenate(list(pool.map(measure,jobs)))
    np.savez(WORK/f'fold{p}.npz',keys=keys,outputs=out)


def main():
    WORK.mkdir(parents=True,exist_ok=True)
    validate()
    with TemporaryDirectory(dir=WORK) as tmp:
        dll = build(Path(tmp))
        with ThreadPoolExecutor(8) as pool:
            list(pool.map(lambda p:one(p,dll),PEOPLE))
    from report import summarize
    summarize()


if __name__=='__main__':
    main()
