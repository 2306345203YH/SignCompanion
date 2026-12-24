"""Export measurements from the 0.4.9 app for leave-one-signer-out decisions."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from hashlib import sha256
import sys, struct, subprocess
from tempfile import TemporaryDirectory
import numpy as np

ROOT=Path.cwd()
EXP=ROOT/'tools/research/experiments'
sys.path.insert(0,str(EXP/'temporal047'))
import check as source

WORK=ROOT/'.work/adapt050'
BASE=ROOT/'.work/before_050'
CODE=BASE/source.CODE
OUT=WORK/'signals'
FOLDS=ROOT/'.work/fit047'
MODEL=BASE/'unity/Assets/Resources/SignModel.bytes'
DT=[('label','S4'),('frames','<i4'),('distance','<f4'),('rank','<f8',237),('tc','<f4',238)]

def compile_probe(path):
    assert sha256(CODE.read_bytes()).hexdigest()=='c6b9d8aa7e6afeeea9b31fe83c52fd50018c1e014dc2d631402ae7370ae83ae0'
    s=CODE.read_text('utf8').replace('        agrees=winner==target;', '''        all=logits;
        agrees=winner==target;''')
    s=s[:s.rindex('}')]+'''
    float[] all;
    public void Probe(BinaryWriter output)
    {
        var feature=Features(frames,out int n,out _,out _,out _);
        output.Write(n);
        float nearest=float.MaxValue;
        var logits=feature==null ? new double[237] : Scores(feature,out nearest);
        if(feature!=null) TemporalSupport(feature,0,out _);
        output.Write(nearest);
        foreach(var v in logits) output.Write(v);
        foreach(var v in feature==null ? new float[238] : all) output.Write(v);
    }
}
'''
    runtime=(EXP.parent/'Replay.cs').read_text('utf8')
    code=runtime[:runtime.index('                if (classify)')]+'''
                string id=recognizer.Predict(out _,out _);
                output.Write(Encoding.ASCII.GetBytes(id??"----"));
                recognizer.Probe(output);
            }
        }
    }
}
'''
    (path/'SignRecognizer.cs').write_text(s,'utf8')
    (path/'Replay.cs').write_text(code,'utf8')
    (path/'Probe.csproj').write_text('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><TargetFramework>net8.0</TargetFramework><OutputType>Exe</OutputType></PropertyGroup></Project>')
    subprocess.run(['dotnet','build','-c','Release','--nologo'],cwd=path,check=True)
    return path/'bin/Release/net8.0/Probe.dll'

def run_batch(dll,case):
    person,tag,aspect,batch=case
    model=FOLDS/f'fold{person}.bytes' if 1<=person<=8 else MODEL
    group=[]; target=[]; inputs=[]
    with TemporaryDirectory(dir=OUT) as tmp:
        src=Path(tmp)/'video'
        dest=Path(tmp)/'scores'
        with src.open('wb') as f:
            for g,k,v in batch:
                raw=v if type(v)==bytes else v.astype('<f4').tobytes()
                assert len(raw)%1048==0
                f.write(struct.pack('<i',len(raw)//1048)+raw)
                group.append(g)
                target.append(k)
                inputs.append(sha256(raw).hexdigest())
        subprocess.run(['dotnet',dll,src,dest,model,str(aspect)],check=True)
        result=np.fromfile(dest,dtype=DT)
        assert len(result)==len(batch)
    np.savez(OUT/f'{person}-{tag}.npz',group=group,target=target,inputs=inputs,output=result)
    print('Finished',person,tag,len(batch),flush=True)

def main():
    OUT.mkdir(exist_ok=True,parents=True)
    with TemporaryDirectory(dir=WORK) as tmp:
        dll=compile_probe(Path(tmp))
        def person(p):
            for i,(aspect,batch) in enumerate(source.batches(p) if p<=8 else source.fixed(p)):
                run_batch(dll,(p,str(i),aspect,batch))
            packs=[np.load(OUT/f'{p}-{i}.npz') for i in range(2 if p<=8 else 1)]
            cache=np.load(ROOT/f'.work/cross049b/word-{p}.npz')
            assert np.array_equal(np.concatenate([a['inputs'] for a in packs]),cache['keys'][:,-1])
            assert np.array_equal(np.concatenate([a['output']['label'] for a in packs]),cache['outputs'][:,1]['result'])
        with ThreadPoolExecutor(8) as pool:
            list(pool.map(person,range(1,11)))

if __name__=='__main__':main()
