"""Rebuild the fixed 01–08 landmark feature tables using the 0.4.4 C# extractor."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import struct
from subprocess import run
import sys
from tempfile import TemporaryDirectory

import numpy as np

from train import HERE, PEOPLE, ROOT, WORK

BASE = ROOT/'.work/before_045'
ORIGINAL = BASE/'unity/Assets/Scripts/SignRecognizer.cs'
REPLAY = BASE/'tools/research/Replay.cs'
sys.path.insert(0, str(HERE.parent/'direction044'))
from recheck import REF, check, videos_for
from context import clips

check.WORK = WORK
ARCHIVE = json.loads((HERE.parent/'direction044/paired043.json').read_bytes())
assert check.digest(ORIGINAL) == ARCHIVE['after'] and check.digest(REPLAY) == REF['runtime']


def scenes(person):
    if person not in PEOPLE:
        raise ValueError(person)
    yield from videos_for(person)
    context, unknown = [], []
    for group, key, mode, video in clips(person):
        if mode in ('still', 'robust'):
            continue
        valid = video[np.minimum(video[:, 177], video[:, 181]) >= .5]
        (unknown if mode == 'pair' else context).append((group, key+'/'+mode, valid))
    yield 'context', .75, context
    yield 'unknown', .75, unknown


def build(lab):
    code = ORIGINAL.read_text('utf8').replace(
        'internal float[] Features() => Features(frames, out _, out _, out _, out _);',
        'internal float[] Extract(out int n, out bool flag) => Features(frames, out n, out flag, out _, out _);')
    (lab/'SignRecognizer.cs').write_text(code, encoding='utf8')
    source = REPLAY.read_text('utf8')
    source = source[:source.index('                if (classify)')]
    source = source.replace('        bool classify = args.Length >= 3;\n', '')
    source = source.replace('args.Length == 4 ? float.Parse(args[3]', 'args.Length == 3 ? float.Parse(args[2]')
    source = source.replace('classify ? new SignRecognizer(File.ReadAllBytes(args[2])) : ', '')
    source += '''                var feature = recognizer.Extract(out int observed, out bool raised);
                output.Write(observed);
                output.Write(raised);
                output.Write(feature != null);
                if (feature != null)
                    foreach (float v in feature) output.Write(v);
            }
        }
    }
}
'''
    (lab/'Replay.cs').write_text(source, encoding='utf8')
    (lab/'Replay.csproj').write_text('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup>'
        '<TargetFramework>net8.0</TargetFramework><OutputType>Exe</OutputType></PropertyGroup></Project>')
    run(['dotnet', 'build', '-c', 'Release', '--nologo'], cwd=lab, check=True)
    return lab/'bin/Release/net8.0/Replay.dll'


def collect(person, dll):
    keys, observations = [], []
    with TemporaryDirectory(dir=WORK) as tmp:
        src, dest = Path(tmp)/'input', Path(tmp)/'output'
        for mode, aspect, rows in videos_for(person):
            with src.open('wb') as stream:
                for group, key, video in rows:
                    raw = video.astype('<f4').tobytes()
                    stream.write(struct.pack('<i', len(video)))
                    stream.write(raw)
                    keys.append((person, mode, group, key, sha256(raw).hexdigest()))
            run(['dotnet', dll, src, dest, str(aspect)], check=True)
            data = np.zeros(len(rows), dtype=[('hands', '<i4'), ('thumb', '?'), ('x', '<f4', 1424)])
            with dest.open('rb') as stream:
                for row in data:
                    row['hands'], row['thumb'], valid = struct.unpack('<i??', stream.read(6))
                    if valid:
                        row['x'] = np.frombuffer(stream.read(1424*4), dtype='<f4')
                    else:
                        assert row['hands'] == 0 and not row['thumb']
                assert not stream.read(1)
            observations.append(data)
    np.savez(WORK/f'{person}.npz', keys=np.asarray(keys), obs=np.concatenate(observations))
    print(person, len(keys), flush=True)
    return len(keys)


if __name__ == '__main__':
    WORK.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=WORK) as tmp:
        dll = build(Path(tmp))
        with ThreadPoolExecutor(4) as pool:
            assert sum(pool.map(lambda p: collect(p, dll), PEOPLE)) == 18320

