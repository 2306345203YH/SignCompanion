"""Local hint overhead in .NET. Excludes camera, tracking, video decoding and Unity."""
import struct
from pathlib import Path
from runpy import run_path
from subprocess import run
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
api = run_path(str(HERE/'replay.py'))
W, ROOT, FOLDS, REPLAY, scenes = [api[k] for k in ('W','ROOT','FOLDS','REPLAY','scenes')]


def measure(folder):
    src = REPLAY.read_text('utf8')
    src = src[:src.index('                if (classify)')]+'''
                var process = System.Diagnostics.Process.GetCurrentProcess();
                double Measure(Action f)
                {
                    for (int i=0; i<8; i++) f();
                    var start = process.TotalProcessorTime;
                    for (int i=0; i<40; i++) f();
                    return (process.TotalProcessorTime-start).TotalMilliseconds/40;
                }
                var basic = Measure(() => recognizer.Classify(out _,out _,out _,out _));
                var full = Measure(() => recognizer.Predict(out _,out _));
                Console.WriteLine($"{recognizer.PartialGreeting} {basic:F2} {full:F2}");
            }
        }
    }
}
'''
    (folder/'Replay.cs').write_text(src,encoding='utf8')
    (folder/'SignRecognizer.cs').write_bytes((ROOT/'unity/Assets/Scripts/SignRecognizer.cs').read_bytes())
    (folder/'Bench.csproj').write_text('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup>'
        '<TargetFramework>net8.0</TargetFramework><OutputType>Exe</OutputType></PropertyGroup></Project>')
    run(['dotnet','build','-c','Release','--nologo'],cwd=folder,check=True)
    chosen = [('context','1925+2092/base/pre4x1'),('context','1925+2092/base/post4x1'),
              ('portrait','1925/raw'),('portrait','1925+2092/base')]
    clips = {(m,key):v for m,aspect,rows in scenes(5) for group,key,v in rows if (m,key) in chosen}
    data = folder/'input'
    with data.open('wb') as f:
        for key in chosen:
            v = clips[key]
            f.write(struct.pack('<i',len(v)))
            f.write(v.astype('<f4').tobytes())
    res = run(['dotnet',folder/'bin/Release/net8.0/Bench.dll',data,folder/'unused',FOLDS/'fold5.bytes','.75'],
              check=True,capture_output=True,text=True)
    for name,line in zip(chosen,res.stdout.splitlines(),strict=True):
        print(name,line)


if __name__=='__main__':
    W.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=W) as tmp:
        measure(Path(tmp))
