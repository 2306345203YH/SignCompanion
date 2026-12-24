"""Measure matched 36-frame inputs using the same fifth fold. Requires .NET 8."""
from pathlib import Path
from tempfile import TemporaryDirectory
from subprocess import run
import sys, shutil, struct
from recheck import BASE,FOLDS,HERE,ROOT
from pairs import cases, np
from track import path

def measure(candidate, models):
    with TemporaryDirectory(dir=ROOT/'.work/direction044') as tmp:
        lab=Path(tmp)
        shutil.copy(HERE/'Timing.cs',lab)
        for kind,src in [('Baseline',BASE/'unity/Assets/Scripts/SignRecognizer.cs'),('Candidate',candidate)]:
            code=src.read_text('utf8').replace('SignRecognizer',kind)
            code=code.replace('    double[] Scores(', '    public int Count;\n    double[] Scores(')
            code=code.replace('nearest = float.MaxValue;','Count++;\n        nearest = float.MaxValue;')
            code=code.replace('frames.Clear();','Count=0;\n        frames.Clear();')
            code=code.replace('score = gap = nearest = 0;', 'Count=0;\n        score = gap = nearest = 0;')
            (lab/f'{kind}.cs').write_text(code,encoding='utf8')
        (lab/'Test.csproj').write_text('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup>'
            '<TargetFramework>net8.0</TargetFramework><OutputType>Exe</OutputType></PropertyGroup></Project>')
        run(['dotnet','build','-c','Release','--nologo'],cwd=lab,check=True)
        selected=['1925/raw','1925+2092/base','1925+2092/cut22','1925+2092/cut10','5742+2092/early']
        with (lab/'input').open('wb') as f:
            for _,key,parts in cases(5):
                if key in selected:
                    v=np.load(path(5,parts))
                    assert v.shape==(36,262)
                    f.write(bytes([len(key)])+key.encode('ascii')+struct.pack('<i',len(v))+v.astype('<f4').tobytes())
        run(['dotnet',lab/'bin/Release/net8.0/Test.dll',models/'fold5.bytes',lab/'input'],check=True)

if __name__=='__main__':
    measure(Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/'unity/Assets/Scripts/SignRecognizer.cs',
            Path(sys.argv[2]) if len(sys.argv)>2 else FOLDS)
