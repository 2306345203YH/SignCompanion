"""Measure local greeting hints on 01–08 development clips, including three-sign controls."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from hashlib import sha256
import json
from pathlib import Path
from subprocess import run
import struct
import sys
from tempfile import TemporaryDirectory

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
W = ROOT/'.work/cross046'
sys.path.insert(0, str(HERE.parent/'hello045'))
from prepare import PEOPLE, REPLAY, scenes, check
from train import POSITIVE
from recheck import lib

ARCHIVE = json.loads((HERE.parent/'hello045/summary045.json').read_bytes())
FOLDS = ROOT/'.work/fit045/combined'


def triples(p):
    assert p in PEOPLE
    for origin, aspect, you, good, friend, thanks in [
        ('nat3',1,'1925','2092','5008','1325'), ('robust3',.75,'005','020','084','795')]:
        if origin=='nat3':
            keys = lib.labels + ['1175','4349','0188','2343']
            from pairs import source
            raw = {k:source(p,k,False) if k not in lib.labels else lib.tr.clip(p,k,'upper_hands') for k in keys}
        else:
            rows = (HERE.parent/'robust/training043.csv').read_text('utf8').splitlines()
            keys = [r['source'] for r in csv.DictReader(rows) if int(r['person'])==p]
            raw = {k:np.load(ROOT/f'.work/score040/points/{p:02}-{k}.npy') for k in keys}
        assert len(raw)==len(keys)
        clips = {k:lib.trim(v) for k,v in raw.items()}

        def joined(a,b,c):
            # Keep a short pause between the pair and its neighbour.
            left,middle,right = clips[a],clips[b],clips[c]
            if a==friend:
                v = np.concatenate([left,raw[b][:3],middle[:-1],right[1:]])
            else:
                v = np.concatenate([left[:-1],middle[1:],raw[c][:3],right])
            return v[np.minimum(v[:,177],v[:,181])>=.5]

        controls = []
        for k in keys:
            if k in (you,good):
                continue
            for group,parts in [('you_other',(friend,you,k)),('other_good',(k,good,thanks)),
                                ('separated',(you,k,good))]:
                controls.append((group,'+'.join(parts),joined(*parts)))
        yield origin,aspect,controls


def build(lab,src):
    code = REPLAY.read_text('utf8')
    start = code.index('                    string guess =')
    end = code.index('                else',start)
    code = code[:start]+'''                    string prediction = recognizer.Predict(out float score, out string guidance);
                    bool local = recognizer.PartialGreeting;
                    bool compare = recognizer.Comparison.Length>0;
                    bool greeting = recognizer.GreetingTerm=="你好";
                    string suggestion = recognizer.Suggestion;
                    if (suggestion!=null && (prediction!=null || compare || suggestion=="9001"))
                        throw new InvalidDataException("Conflicting single suggestion");
                    string old = previous.Predict(out float value, out _);
                    if (score!=value || old!=prediction ||
                        !System.Linq.Enumerable.SequenceEqual(recognizer.Comparison,previous.Comparison))
                        throw new InvalidDataException("Whole classification changed");
                    bool muted = previous.GreetingTerm!=recognizer.GreetingTerm;
                    if (muted && (previous.GreetingTerm!="你好" || recognizer.GreetingTerm!=null || old!="9001"))
                        throw new InvalidDataException("Unexpected greeting change");
                    previous.Reset();
                    if (local && recognizer.Suggestion!=null) throw new InvalidDataException("Local suggestion conflict");
                    if ((prediction==null) != !string.IsNullOrWhiteSpace(guidance) ||
                        (local && (prediction!=null || compare || recognizer.GreetingTerm!=null)))
                        throw new InvalidDataException("Conflicting local greeting");
                    if (local)
                    {
                        string again = recognizer.Predict(out float same, out string hint);
                        if (again!=null || same!=score || guidance!=hint || !recognizer.PartialGreeting)
                            throw new InvalidDataException("Inconsistent repeated prediction");
                    }
                    recognizer.Reset();
                    if (recognizer.PartialGreeting || recognizer.GreetingTerm!=null || recognizer.Comparison.Length>0 || recognizer.Suggestion!=null)
                        throw new InvalidDataException("State not cleared");
                    output.Write(Encoding.ASCII.GetBytes(prediction ?? "----"));
                    output.Write(compare);
                    output.Write(greeting);
                    output.Write(local);
                    output.Write(score);
                    output.Write(muted);
                    output.Write(Encoding.ASCII.GetBytes(suggestion ?? "----"));
                }
''' + code[end:]
    declaration = '        var recognizer = classify ? new SignRecognizer(File.ReadAllBytes(args[2])) : new SignRecognizer();'
    assert code.count(declaration)==1
    code = code.replace(declaration,declaration+'\n        var previous = new Previous.SignRecognizer(File.ReadAllBytes(args[2]));')
    code = code.replace('                    recognizer.Add(hands, pose[3]', '                    previous.Add(hands, pose[3] == 0 ? Array.Empty<float>() : pose, aspect);\n                    recognizer.Add(hands, pose[3]')
    old = ROOT/'.work/before_046/unity/Assets/Scripts/SignRecognizer.cs'
    assert check.digest(old)==ARCHIVE['source']
    (lab/'Previous.cs').write_text('namespace Previous {\n'+old.read_text('utf8')+'\n}',encoding='utf8')
    (lab/'Replay.cs').write_text(code,encoding='utf8')
    (lab/'SignRecognizer.cs').write_bytes(src.read_bytes())
    (lab/'Replay.csproj').write_text('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup>'
        '<TargetFramework>net8.0</TargetFramework><OutputType>Exe</OutputType></PropertyGroup></Project>')
    run(['dotnet','build','-c','Release','--nologo'],cwd=lab,check=True)
    return lab/'bin/Release/net8.0/Replay.dll'


def one(p,dll,folder):
    keys,outputs = [],[]
    model = folder/f'fold{p}.bytes'
    for mode,aspect,rows in [*scenes(p),*triples(p)]:
        with TemporaryDirectory(dir=W) as tmp:
            source,dest=Path(tmp)/'clips',Path(tmp)/'result'
            with source.open('wb') as stream:
                for group,name,v in rows:
                    data = v.astype('<f4').tobytes()
                    stream.write(struct.pack('<i',len(v)))
                    stream.write(data)
                    keys.append((p,mode,group,name,sha256(data).hexdigest()))
            run(['dotnet',dll,source,dest,model,str(aspect)],check=True)
            res = np.fromfile(dest,dtype=[('result','S4'),('compare','?'),('hello','?'),('partial','?'),('score','<f4'),('muted','?'),('suggestion','S4')])
            assert len(rows)==len(res)
            print(p,mode,len(res),sum(res['partial']),flush=True)
            outputs.append(res)
    np.savez(W/f'all{p}.npz',keys=keys,outputs=np.concatenate(outputs))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',type=Path,default=ROOT/'unity/Assets/Scripts/SignRecognizer.cs')
    parser.add_argument('--folds',type=Path,default=FOLDS)
    args = parser.parse_args()
    W.mkdir(parents=True,exist_ok=True)
    assert ARCHIVE['runtime']==check.digest(REPLAY)
    with TemporaryDirectory(dir=W) as tmp:
        dll=build(Path(tmp),args.source)
        with ThreadPoolExecutor(8) as pool:
            list(pool.map(lambda p: one(p,dll,args.folds),PEOPLE))
    report(args.source,args.folds)


def report(src,folder):
    tables = [np.load(W/f'all{p}.npz') for p in PEOPLE]
    inputs, output = [np.concatenate([pack[k] for pack in tables]) for k in ('keys','outputs')]
    person, mode, group, name, hashes = inputs.T
    unique = np.zeros(len(hashes),bool)
    unique[np.unique(hashes,return_index=True)[1]] = True
    added = np.isin(mode,['nat3','robust3'])
    context = (mode=='context') & ~np.char.endswith(name,'/fast')
    pending = (group=='r_hello') & (person=='8')
    target = np.isin(group,POSITIVE) & ~pending
    assert sha256(''.join(hashes[~added]).encode()).hexdigest()==ARCHIVE['inputs']
    assert sum(unique & ~added)==ARCHIVE['unique']
    assert sum(added)==(454+210)*3*8
    assert not (output['muted'] & (group!='separated')).any()
    assert sum(context & target & unique)==616
    folds = [check.digest(folder/f'fold{p}.bytes') for p in PEOPLE]
    if folds==ARCHIVE['final_folds']:
        # Only the local hint may change in a paired replay with the 0.4.5 model.
        old = ROOT/'.work/hello045/summary045.csv'
        assert check.digest(old)==ARCHIVE['rows']
        for row,k,r in zip(csv.DictReader(old.read_text('utf8').splitlines()),hashes[~added],output[~added],strict=True):
            label = r['result'].decode()
            if label=='----':
                label = 'compare' if r['compare'] else 'retry'
            assert (row['source'],row['full'],row['full_term']=='你好') == (k,label,r['hello'])
    def stats(mask):
        batch = output[mask & unique]
        retry = (batch['result']==b'----') & ~batch['compare']
        return dict(n=len(batch), greet=int(sum(batch['result']==b'9001')), hello=int(sum(batch['hello'])),
                    retry=int(sum(retry)), hints=int(sum(batch['partial'])), muted=int(sum(batch['muted'])),
                    compare=int(sum(batch['compare'])), suggestion=int(sum(batch['suggestion']!=b'----')),
                    signer=[int(sum(mask & unique & output['partial'] & (person==str(p)))) for p in PEOPLE])
    buckets = dict(hello=target & ~context, adjacent=target & context, pending=pending,
                   other=~target & ~added & ~pending, triples=added,
                   adjacent_negative=~target & context, singles=np.isin(group,['single','r_single']))
    for g in ('you_other','other_good','separated'):
        buckets[g] = group==g
    for side in ('pre','post'):
        for gap in (0,4):
            for speed in (1,2):
                key = f'{side}{gap}x{speed}'
                buckets[key] = target & np.char.endswith(name,'/'+key)
    with (W/'changes.csv').open('w',encoding='utf8',newline='') as f:
        writer = csv.writer(f,lineterminator='\n')
        writer.writerow(['person','mode','group','key','sha256','target','muted','partial'])
        for i in np.flatnonzero((output['partial'] | output['muted']) & unique):
            writer.writerow([*inputs[i],int(target[i]),int(output['muted'][i]),int(output['partial'][i])])
    result = dict(source=check.digest(src), runtime=check.digest(REPLAY), samples=len(inputs),
                  folds=folds, unique=int(sum(unique)), inputs=sha256(''.join(hashes).encode()).hexdigest(),
                  changes=check.digest(W/'changes.csv'), stats={k:stats(mask) for k,mask in buckets.items()})
    (W/'summary.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    for tag in ['hello','adjacent','other','triples']:
        print(tag,result['stats'][tag])


if __name__=='__main__':
    main()
