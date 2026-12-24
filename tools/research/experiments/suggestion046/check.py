"""Exercise Predict and Reset on development folds or on the frozen raw regression set."""
from concurrent.futures import ThreadPoolExecutor
import argparse
import csv
import json
from pathlib import Path
import struct
from subprocess import run
import sys
from tempfile import TemporaryDirectory

import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'robust'))
from develop045 import ROOT, W, PEOPLE, FOLDS, batches, check, tr

OLD=W/'before_046'
WORK=W/'fit046'
CODE=Path('unity/Assets/Scripts/SignRecognizer.cs')
REFERENCE=json.loads((HERE.parent/'robust/develop045.json').read_bytes())['045']
BASE_DTYPE=[('accepted','?'), ('top','S4',3), ('score','<f4'), ('gap','<f4'), ('nearest','<f4'), ('compare','?')]


def extras(folder):
    template=(tr.HERE/'Replay.cs').read_text('utf8')
    assert template.count('output.Write(compare);')==1
    text=template.replace('output.Write(compare);','''output.Write(compare);
                    var hint=recognizer.Suggestion;
                    bool local=recognizer.PartialGreeting;
                    if ((local && hint!=null) || ((local || hint!=null) && (guess!=null || compare)))
                        throw new InvalidDataException("Simultaneous suggestions");
                    if (hint!=null && (hint!=top[0] || hint=="9001" || nearest>30 || gap<.2f))
                        throw new InvalidDataException("Invalid ordinary suggestion");
                    if (hint!=null || local)
                    {
                        if (recognizer.Predict(out float repeat,out string retry)!=null || retry!=guidance ||
                            repeat!=score || recognizer.PartialGreeting!=local || recognizer.Suggestion!=hint)
                            throw new InvalidDataException("Unstable suggestion");
                    }
                    output.Write(hint!=null);
                    output.Write(local);
                    recognizer.Reset();
                    if (recognizer.PartialGreeting || recognizer.Suggestion!=null || recognizer.Comparison.Length!=0 ||
                        recognizer.GreetingTerm!=null)
                        throw new InvalidDataException("Stale suggestion");''')
    (folder/'Replay.cs').write_text(text,'utf8')
    (folder/'SignRecognizer.cs').write_bytes((ROOT/CODE).read_bytes())
    (folder/'Check.csproj').write_text('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup>'
        '<TargetFramework>net8.0</TargetFramework><OutputType>Exe</OutputType></PropertyGroup></Project>')
    run(['dotnet','build','-c','Release','--nologo'],cwd=folder,check=True)
    return folder/'bin/Release/net8.0/Check.dll'


def fixed(p):
    words=tr.IDS[:-1]
    keys=[('isolated',k) for k in words]+[('greeting','9001')]
    keys.extend(('contrast',k) for k in tr.EXCLUSIONS)
    for name in ['unseen','novel_031','blind_033']:
        keys.extend((name,k) for k in (tr.HERE/(name+'.txt')).read_text().split())
    yield 1,[(group,key,tr.clip(p,key,'upper_hands')) for group,key in keys]


def run_person(p,dlls,held):
    model=tr.MODEL if held else FOLDS/f'fold{p}.bytes'
    if not held:
        assert check.digest(model)==REFERENCE['folds'][p-1]
    rows=[]
    for aspect,batch in (fixed(p) if held else batches(p)):
        videos=[v for g,k,v in batch]
        with TemporaryDirectory(dir=WORK) as tmp:
            src,out=Path(tmp)/'input',Path(tmp)/'out'
            with src.open('wb') as stream:
                for v in videos:
                    stream.write(struct.pack('<i',len(v)))
                    stream.write(v.astype('<f4').tobytes())
            run(['dotnet',dlls[1],src,out,model,str(aspect)],check=True)
            after=np.fromfile(out,dtype=BASE_DTYPE+[('single','?'),('partial','?')])
        before=check.detailed_replay(dlls[0],videos,model,aspect)
        for k,_ in [field[:2] for field in BASE_DTYPE]:
            assert np.array_equal(before[k],after[k]),(p,k)
        for (g,k,v),r in zip(batch,after,strict=True):
            top=r['top'].astype('U4')
            mode='retry'
            if r['accepted']: mode='direct'
            if r['compare']: mode='pair'
            if r['single']: mode='single'
            if r['partial']: mode='partial'
            correct=g in ('national','robust','isolated','greeting') and k in top[:2 if mode=='pair' else 1]
            rows.append(dict(person=p,group=g,target=k,result=mode,first=top[0],second=top[1],correct=bool(correct)))
        print(p,aspect,len(batch),flush=True)
    return rows


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--held',action='store_true')
    held=ap.parse_args().held
    people=(9,10) if held else PEOPLE
    WORK.mkdir(exist_ok=True)
    check.WORK=WORK
    assert check.digest(OLD/CODE)==REFERENCE['classifier']
    assert check.digest(tr.MODEL)==check.digest(OLD/'unity/Assets/Resources/SignModel.bytes')
    with TemporaryDirectory(dir=WORK) as tmp:
        folder=Path(tmp)
        (folder/'base').mkdir()
        baseline=check.build_detail(folder/'base',OLD/'tools/research/Replay.cs',OLD/CODE)
        (folder/'new').mkdir()
        current=extras(folder/'new')
        with ThreadPoolExecutor(6) as pool:
            rows=[r for batch in pool.map(lambda p:run_person(p,(baseline,current),held),people) for r in batch]
    assert len(rows)==(1106 if held else 7598),len(rows)
    groups={}
    selected=[]
    for g in sorted({r['group'] for r in rows}):
        batch=[r for r in rows if r['group']==g]
        stats=dict(total=len(batch))
        for mode in ('direct','pair','single','partial','retry'):
            items=[r for r in batch if r['result']==mode]
            stats[mode]=len(items)
            if mode not in ('retry','partial'):
                stats[mode+'_hit']=sum(r['correct'] for r in items)
            if mode in ('partial','single'): selected.extend(items)
        if not held:
            old=REFERENCE[g]
            assert stats['direct_hit']==old['hit'] and stats['direct']==old['hit']+old['wrong']
            assert stats['pair']==old['pair'] and stats['partial']+stats['single']+stats['retry']==old['retry']
        groups[g]=stats
        print(g,stats,flush=True)
    name='held' if held else 'development'
    report=dict(old=REFERENCE['classifier'],source=check.digest(ROOT/CODE),model=check.digest(tr.MODEL),
                people=list(people),groups=groups)
    (HERE/(name+'.json')).write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
    with (HERE/(name+'.csv')).open('w',encoding='utf8',newline='') as f:
        out=csv.DictWriter(f,fieldnames=list(rows[0]))
        out.writeheader()
        out.writerows(selected)


if __name__=='__main__':
    main()
