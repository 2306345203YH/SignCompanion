"""Single-process CPU cost of the extra kernel and whole classifier, excluding startup and loading."""
from pathlib import Path
import struct
from subprocess import run
from tempfile import TemporaryDirectory

from prepare import ROOT, WORK, REPLAY, scenes


def build(lab):
    source = REPLAY.read_text('utf8')
    source = source[:source.index('                if (classify)')] + '''
                var feature = recognizer.Features();
                var process = System.Diagnostics.Process.GetCurrentProcess();
                double Measure(Action action, int iterations)
                {
                    for (int i=0; i<8; i++) action();
                    var start = process.TotalProcessorTime;
                    for (int i=0; i<iterations; i++) action();
                    return (process.TotalProcessorTime-start).TotalMilliseconds / iterations;
                }
                output.Write(Measure(() => recognizer.Classify(out _,out _,out _,out _), 48));
                output.Write(Measure(() => recognizer.SupportsHello(feature), 512));
            }
        }
    }
}
'''
    (lab/'Replay.cs').write_text(source, encoding='utf8')
    code = (ROOT/'unity/Assets/Scripts/SignRecognizer.cs').read_text('utf8')
    (lab/'SignRecognizer.cs').write_text(code.replace('    bool SupportsHello(',
        '    internal bool SupportsHello('), encoding='utf8')
    (lab/'Bench.csproj').write_text('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup>'
        '<TargetFramework>net8.0</TargetFramework><OutputType>Exe</OutputType></PropertyGroup></Project>')
    run(['dotnet', 'build', '-c', 'Release', '--nologo'], cwd=lab, check=True)
    return lab/'bin/Release/net8.0/Bench.dll'


def benchmark(lab, dll):
    names = [('portrait', '1925+2092/base'), ('portrait', '5742+2092/base'),
             ('portrait', '1925/raw'), ('context', '1925+2092/cut22/fast')]
    chosen = {(m,k):v for m,a,rows in scenes(7) for g,k,v in rows if (m,k) in names}
    src, dst = lab/'in', lab/'out'
    with src.open('wb') as stream:
        for item in names:
            v = chosen[item]
            stream.write(struct.pack('<i', len(v)))
            stream.write(v.astype('<f4').tobytes())
    scores = []
    for tag in ('main', 'full'):
        run(['dotnet', dll, src, dst, WORK/f'{tag}7.bytes', '.75'], check=True)
        scores.append(struct.unpack('<8d', dst.read_bytes()))
    for i, name in enumerate(names):
        raw, full = scores
        print(name, 'main %.3f full %.3f kernel %.3f ms' % (raw[2*i], full[2*i], full[2*i+1]), flush=True)


if __name__ == '__main__':
    with TemporaryDirectory(dir=WORK) as tmp:
        benchmark(Path(tmp), build(Path(tmp)))
