"""Replay the 045 and 046 classifiers on identical, in-memory recordings. No training."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
import csv
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE.parent/'clinic'))
import greetings
import replay
from replay import cv, read, probe

FROZEN = {'SignRecognizer.cs': 'f945c79da35cbf292db048fc9de3dce53f43fae87a0d431e9d2dda9b07b1b00e',
          'SignModel.bytes': '5a13c8fba369684e388bf40d84da80d93da15d2d36c322d7a164411a8b79e0f4',
          'sign_catalog_300.json': '76bf66bb5dd6376e113cd1144fb0bbb5cd8f9041b2ff643885d7f6410abeb8db'}
ARCHIVE = {'results045.jsonl': 'c198d69bb0da4a24df11d2c28058426c9997668d427ebb56881a1a2b4931095e',
           '../clinic/clinic045.json': '86a395d60be3e715a8bea97bf1f5ee8733e4ef8c0023579eeb1f20c9a0feed5f',
           '../clinic/trace045.json': 'a2c530362772b562c041e4bbdac27716607955afa8e886bc563826c382b73225'}
FIELDS = 'n good detected predict score retry Comparison GreetingTerm'.split()
REPORT = 'f92291e60a611165939202a42ab698ff8b1ed6583076d733b5436d7db3de5bd6'


def build(base, folder, expected, latest):
    assets = base/'unity/Assets'
    folder.mkdir()
    for name in ('Scripts/SignRecognizer.cs', 'Resources/SignModel.bytes', 'StreamingAssets/catalog/sign_catalog_300.json'):
        path = assets/name
        assert cv.digest(path) == expected[path.name], path
        shutil.copy(path, folder)
    original = (cv.HERE/'Replay.cs').read_text('utf8')
    # Capture all user-visible state immediately after Predict. Call Classify again only for ranks.
    fields = 'model.Comparison, model.GreetingTerm'
    if latest:
        fields += ', model.PartialGreeting, model.Suggestion'
    code = original[:original.index('int n = input.ReadInt32();')] + '''
while (true)
{
    byte[] size = input.ReadBytes(4);
    if (size.Length == 0) break;
    int n = BitConverter.ToInt32(size);
    model.Reset();
''' + original[original.index('int good ='):original.index('Console.WriteLine(')] + '''
    var decision = new { n, good, detected, predict, score, retry, ''' + fields + ''' };
    string[] top = Array.Empty<string>();
    if (good >= 8 && (model.Classify(out var check, out top, out _, out _) != predict || score != check))
        throw new InvalidDataException("Predict and Classify differ");
    Console.WriteLine(JsonSerializer.Serialize(new { decision, top }));
}
'''
    (folder/'Replay.cs').write_text(code, 'utf8')
    (folder/'Replay.csproj').write_text('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup>'
        '<OutputType>Exe</OutputType><TargetFramework>net8.0</TargetFramework></PropertyGroup></Project>')
    subprocess.run(['dotnet','build','-c','Release','--nologo'], cwd=folder, check=True)
    return subprocess.Popen(['dotnet',folder/'bin/Release/net8.0/Replay.dll',folder/'SignModel.bytes'],
                            stdin=subprocess.PIPE,stdout=subprocess.PIPE,cwd=folder)


def clinic(data):
    case, item = data
    raw = read(cv.get, cv.CL+'video/'+case['file'])
    assert sha256(raw).hexdigest() == item['sha256'] == case['sha256']
    source, windows = greetings.decode(raw, int(case['first']), int(case['last']))
    assert source == item['source'] and list(windows) == ['phone','context','core']
    for key, (metadata, images) in windows.items():
        assert all(item[key][k] == v for k,v in metadata.items())
    return [replay.landmarks(images) for _,images in windows.values()]


def inputs(rows, clinic_items):
    cv.cv2.setNumThreads(1)
    marks = csv.DictReader(greetings.WINDOWS.read_text('utf8').splitlines())
    with ThreadPoolExecutor(2) as contexts, ThreadPoolExecutor(10) as pool:
        extra = contexts.map(clinic, zip(marks,clinic_items,strict=True))
        urls = read(lambda: {i:u for i,_,u in cv.sources(False)})
        directory = read(probe.directory)
        requests = []
        for source,row in rows:
            key = row['key']
            req = (cv.get,urls[key]) if source==replay.SOURCES[0] else (
                probe.read_file,directory[f'csl-lex/videos/{key}.mp4'])
            requests.append((source,req,row))
        for _,_,data in pool.map(replay.detect,requests):
            yield data
        for windows in extra:
            yield from windows


def records():
    for path,digest in ARCHIVE.items():
        assert cv.digest(HERE/path)==digest
    header,*history = map(json.loads, (HERE/'results045.jsonl').read_bytes().splitlines())
    meta = json.loads((greetings.HERE/'clinic045.json').read_bytes())
    traces = json.loads((greetings.HERE/'trace045.json').read_bytes())['windows']
    assert header['versions']==meta['versions']==dict(mediapipe=cv.mp.__version__,av=cv.av.__version__,opencv=cv.cv2.__version__)
    assert header['sources']=={p:cv.digest(HERE.parent/p) for p in replay.SOURCES}
    assert header['replay']==cv.digest(Path(replay.__file__))
    assert all(cv.digest(p)==meta['sha256'][p.name] for p in (greetings.WINDOWS, Path(greetings.__file__)))
    rows, baseline = [], []
    for (path,row),prior in zip(replay.cases(),history,strict=True):
        assert dict(source=path,key=row['key'],expected=row['expected'],sha256=row['sha256'],outputs=prior['outputs'])==prior
        baseline.append(prior['outputs'][-1])
        rows.append(dict(source=path,key=row['key'],expected=row['expected'],sha256=row['sha256']))
    assert len(rows)==255 and len(traces)==15
    for trace in traces:
        item, = [i for i in meta['items'] if i['row']==trace['row']]
        k=trace['window']
        rows.append(dict(source='clinic/'+k,key=item['row'],expected='9001',sha256=item['sha256']))
        baseline.append(trace)
    for row,result in zip(rows,baseline,strict=True):
        row['before']={k:result[k] for k in FIELDS}
        row['before']['top']=result['Trace']['top'] if 'top' in result['Trace'] else []
    return dict(before=header['projects'][-1],after=FROZEN,history=ARCHIVE), rows, meta['items']


def run(dest, header, rows, items):
    with TemporaryDirectory() as tmp, ExitStack() as stack:
        workers=[stack.enter_context(build(base,Path(tmp)/key,header[key],key=='after'))
                 for key,base in [('before',ROOT/'.work/before_046'),('after',ROOT)]]
        with dest.open('x',encoding='utf8',newline='\n') as output:
            print(json.dumps(header),file=output,flush=True)
            for i,(row,data) in enumerate(zip(rows,inputs(list(replay.cases()),items),strict=True),1):
                old,new = replay.classify(workers,data)
                assert dict(**old['decision'],top=old['top'])==row['before'], row['key']
                after=dict(**new['decision'],top=new['top'])
                print(json.dumps(dict(**row,after=after),ensure_ascii=False),file=output,flush=True)
                if i%10==0: print(i,flush=True)
        for worker in workers:
            worker.stdin.close()
            if worker.wait()!=0:
                raise subprocess.CalledProcessError(worker.returncode,worker.args)


def check(report, header, rows):
    for name in ('Scripts/SignRecognizer.cs','Resources/SignModel.bytes','StreamingAssets/catalog/sign_catalog_300.json'):
        path = ROOT/'unity/Assets'/name
        assert cv.digest(path)==FROZEN[path.name],path
    saved,*results=map(json.loads,report.read_bytes().splitlines())
    assert saved==header
    counts={}
    for row,result in zip(rows,results,strict=True):
        after=result.pop('after')
        assert result==row
        assert set(after)==set(row['before'])|{'PartialGreeting','Suggestion'}
        assert all(after[k]==row['before'][k] for k in row['before']),row['key']
        assert type(after['PartialGreeting']) is bool and 0<=after['score']<=1
        assert not after['GreetingTerm'] or after['predict']=='9001'
        assert (after['predict'] is None)==bool(after['retry'])
        assert not after['Comparison'] or after['Comparison']==after['top'][:2]
        assert after['Suggestion'] is None or [after['Suggestion']]==after['top'][:1]
        assert sum(bool(after[f]) for f in ('predict','Comparison','PartialGreeting','Suggestion'))<=1
        target=row['expected']
        group=row['source'] if row['source'].startswith('clinic/') else 'known' if target else 'controls'
        for key,r in [('045',row['before']),('046',after)]:
            c=counts.setdefault((group,key),Counter())
            c.update(total=1,correct=int(target is not None and r['predict']==target),
                     wrong=int(r['predict'] is not None and r['predict']!=target),retry=int(not r['predict']),
                     top1=int(target in r['top'][:1]),top3=int(target in r['top']),
                     pair=int(bool(r['Comparison'])),pair_hit=int(target in r['Comparison']))
            if key=='046':
                c.update(partial=int(r['PartialGreeting']),suggest=int(bool(r['Suggestion'])),
                         suggest_hit=int(target is not None and target==r['Suggestion']))
    assert cv.digest(report)==REPORT,report
    for key,c in counts.items():
        print(*key,dict(c))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('report',type=Path)
    parser.add_argument('--run',action='store_true',help='Create a new report from the pinned public recordings')
    args=parser.parse_args()
    header,rows,items=records()
    if args.run:
        run(args.report,header,rows,items)
    check(args.report,header,rows)

