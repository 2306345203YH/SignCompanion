"""Compare the actual C# Predict paths on fixed samples. No training or clip export."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import csv
import json
import shutil
import subprocess

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
WORK=ROOT/'.work'
TEST=HERE.parent/'test053'
BEFORE='727cc3e7c7a670746ad277db629b27c7d6165ef696b103099328210d61a9e631'
AFTER='0d4a00a079d50564cae93df855186d3990bdc7cc04940f9f976dd3febd12863a'
MODEL='8dd4d7b1aef749e0fd7720fe07882aa4bf09c2d0ef52bd1877c9f78d2f68c07f'


NEW=json.loads((HERE/'fit.json').read_bytes())['models'][0]

def samples():
    import struct
    fresh=HERE.parent/'test054'
    for r,s,v in zip(csv.DictReader((fresh/'cases.csv').read_text('utf8').splitlines()),
                     csv.DictReader((fresh/'review.csv').read_text('utf8').splitlines()),
                     map(json.loads,(fresh/'windows.jsonl').read_bytes().splitlines()),strict=True):
        name=r['key']
        assert s['key']==v['key']==name
        if s['group']=='overlap':continue
        yield 'independent',s['group'],name,r['action'],v['input_sha256'],(WORK/'test054/inputs'/name).read_bytes()
    control=WORK/'unseen054'
    assert sha256((control/'clips.bin').read_bytes()).hexdigest()=='d9464dadab4920aa6ba850b0a9a98687d631523a6eccc4c98ac017762f5e7e36'
    with (control/'clips.bin').open('rb') as stream:
        for r in csv.DictReader((control/'inputs.csv').read_text('utf8').splitlines()):
            data=stream.read(4+int(r['samples'])*1048)
            assert struct.unpack_from('<i',data)[0]==int(r['samples'])
            yield 'control',r['group'],r['person']+'-'+r['id'],None,sha256(data).hexdigest(),data
        assert stream.read()==b''

    tab=TEST/'cases.csv'
    manifest=WORK/'test053/windows.json'
    assert sha256(tab.read_bytes()).hexdigest()=='7717554edc2a7ca2427a1037d20118ab0680308c1d5fd1960604f7e17fe71600'
    assert sha256(manifest.read_bytes()).hexdigest()=='814c603598f770f3246ccd6c2ebdff50f01afe4c0ad7fb749a4661664a306aab'
    for r,(name,h,frames) in zip(csv.DictReader(tab.read_text('utf8').splitlines()),json.loads(manifest.read_bytes()),strict=True):
        assert name==r['row']+'-tail' and len(frames)==44
        yield 'tail',r['group'],r['row'],r['action'],h,(WORK/'test053/inputs'/name).read_bytes()
    for row in map(json.loads,(HERE.parent/'newtest052/candidate052.jsonl').read_bytes().splitlines()[1:]):
        name=str(row['row'])+'-'+row['window']
        yield row['window'],row['group'],str(row['row']),row['action'],row['input_sha256'],(WORK/'newtest052/inputs'/name).read_bytes()
    cache=WORK/'transfer050/input'
    for i,r in enumerate(map(json.loads,(HERE.parent/'transfer050/paired050.jsonl').read_bytes().splitlines()[1:])):
        part,j=('original',i) if i<270 else ('fresh',i-270)
        h=(cache/(part+'.sha256')).read_bytes()[32*j:32*(j+1)].hex()
        yield 'external',r['group'],str(r['key']),r['expected'],h,(cache/h).read_bytes()


def build(folder):
    src=Path('unity/Assets/Scripts/SignRecognizer.cs')
    model=ROOT/'unity/Assets/Resources/SignModel.bytes'
    prior=WORK/'before_054'/model.relative_to(ROOT)
    old=WORK/'before_054'/src
    assert sha256(old.read_bytes()).hexdigest()==BEFORE and sha256((ROOT/src).read_bytes()).hexdigest()==AFTER
    assert sha256(prior.read_bytes()).hexdigest()==MODEL and sha256(model.read_bytes()).hexdigest()==NEW
    (folder/'Previous.cs').write_text('namespace Previous {\n'+old.read_text('utf8')+'\n}','utf8')
    shutil.copy(ROOT/src,folder)
    shutil.copy(HERE/'Windows.cs',folder)
    (folder/'Probe.csproj').write_text('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><TargetFramework>net8.0</TargetFramework><OutputType>Exe</OutputType></PropertyGroup></Project>')
    subprocess.run(['dotnet','build','-c','Release','--nologo'],cwd=folder,check=True)
    return subprocess.Popen(['dotnet',folder/'bin/Release/net8.0/Probe.dll',model,prior],
                            stdin=subprocess.PIPE,stdout=subprocess.PIPE,cwd=folder)


def main():
    rows=[]
    with TemporaryDirectory(dir=WORK) as folder,build(Path(folder)) as worker:
        for kind,group,key,target,h,data in samples():
            assert sha256(data).hexdigest()==h
            worker.stdin.write(data)
            worker.stdin.flush()
            result=json.loads(worker.stdout.readline())
            rows.append(dict(kind=kind,group=group,key=key,target=target,sha256=h,**result))
            if len(rows)==183: print('New test',Counter((r['group'],r.get('before'),r.get('predict'))for r in rows),flush=True)
        worker.stdin.close()
        assert worker.wait()==0
    assert len(rows)==627
    header=dict(before=BEFORE,after=AFTER,previous_model=MODEL,model=NEW)
    (HERE/'windows.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in [header,*rows]),'utf8')
    print(Counter((r['kind'],r['group'],r.get('word'))for r in rows if r.get('word')))


if __name__=='__main__':
    main()
