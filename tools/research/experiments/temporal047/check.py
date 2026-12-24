"""Exercise Predict and Reset on development folds or on the frozen raw regression set."""
from concurrent.futures import ThreadPoolExecutor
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

OLD=W/'before_047'
WORK=W/'fit047'
CODE=Path('unity/Assets/Scripts/SignRecognizer.cs')
REFERENCE=json.loads((HERE.parent/'robust/develop045.json').read_bytes())['045']
BASE_DTYPE=[('accepted','?'), ('top','S4',3), ('score','<f4'), ('gap','<f4'), ('nearest','<f4'), ('compare','?')]


def extras(folder,code):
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
    (folder/'SignRecognizer.cs').write_bytes(code.read_bytes())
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
    ref=OLD/'unity/Assets/Resources/SignModel.bytes' if held else FOLDS/f'fold{p}.bytes'
    model=tr.MODEL if held else WORK/f'fold{p}.bytes'
    if not held:
        assert check.digest(ref)==REFERENCE['folds'][p-1]
    assert model.read_bytes().startswith(ref.read_bytes())
    rows=[]
    for aspect,batch in (fixed(p) if held else batches(p)):
        with TemporaryDirectory(dir=WORK) as tmp:
            src,out=Path(tmp)/'input',Path(tmp)/'out'
            with src.open('wb') as stream:
                for _,_,v in batch:
                    stream.write(struct.pack('<i',len(v)))
                    stream.write(v.astype('<f4').tobytes())
            def replay(dll,source):
                run(['dotnet',dll,src,out,source,str(aspect)],check=True)
                return np.fromfile(out,dtype=BASE_DTYPE+[('single','?'),('partial','?')])
            before=replay(dlls[0],ref)
            after=replay(dlls[1],model)
        for k in ('top','score','gap','nearest'):
            assert np.array_equal(before[k],after[k]),(p,k)
        def mode(r):
            states=[v for k,v in [('accepted','direct'),('compare','pair'),('single','single'),('partial','partial')] if r[k]]
            assert len(states)<=1
            return states[0] if states else 'retry'
        for (g,k,v),old,r in zip(batch,before,after,strict=True):
            top=r['top'].astype('U4')
            was,now=mode(old),mode(r)
            if top[0]=='9001': assert was==now
            rows.append(dict(person=p,group=g,target=k,previous=was,result=now,first=top[0],second=top[1]))
        print(p,aspect,len(batch),flush=True)
    return rows


def main():
    WORK.mkdir(exist_ok=True)
    assert check.digest(ROOT/CODE)=='65ae533a27eb6b65307e0ca59787b577da247b6c5cc3d5755653b963bca60341'
    assert check.digest(tr.MODEL)=='8dd4d7b1aef749e0fd7720fe07882aa4bf09c2d0ef52bd1877c9f78d2f68c07f'
    with TemporaryDirectory(dir=WORK) as tmp:
        folders=[Path(tmp)/name for name in ['base','new']]
        for f in folders: f.mkdir()
        dlls=[extras(f,base/CODE) for f,base in zip(folders,[OLD,ROOT])]
        for name,people in [('held',(9,10)),('development',PEOPLE)]:
            held=name=='held'
            with ThreadPoolExecutor(5) as pool:
                rows=[r for batch in pool.map(lambda p:run_person(p,dlls,held),people) for r in batch]
            assert len(rows)==(1106 if held else 7598)
            base=json.loads((HERE.parent/'suggestion046'/(name+'.json')).read_bytes())
            assert base['source']==check.digest(OLD/CODE)
            groups={}
            for g,prev in base['groups'].items():
                batch=[r for r in rows if r['group']==g]
                def stats(key):
                    stats=dict(total=len(batch))
                    for mode in ('direct','pair','single','partial','retry'):
                        items=[r for r in batch if r[key]==mode]
                        stats[mode]=len(items)
                        if mode in ('direct','pair','single'):
                            hits=sum(x['target']==x['first'] or (mode=='pair' and x['target']==x['second']) for x in items)
                            stats[mode+'_hit']=hits if g in ('national','robust','isolated','greeting') else 0
                    return stats
                assert stats('previous')==prev
                groups[g]=stats('result')
                print(name,g,groups[g],flush=True)
            report=dict(source=check.digest(ROOT/CODE),model=check.digest(tr.MODEL),people=list(people),
                        folds=[check.digest(WORK/f'fold{i}.bytes') for i in PEOPLE],groups=groups)
            (HERE/(name+'.json')).write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
            with (HERE/(name+'.csv')).open('w',encoding='utf8',newline='') as f:
                out=csv.DictWriter(f,fieldnames=list(rows[0]))
                out.writeheader()
                out.writerows(r for r in rows if r['result']!=r['previous'] or r['result'] in ('single','partial'))


if __name__=='__main__':
    main()
