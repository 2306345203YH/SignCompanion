"""Paired replay, 0.4.5 vs 0.4.6. Only --run can read the original recording archives."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from contextlib import ExitStack
import csv
from hashlib import sha256
import json
from pathlib import Path
import shutil
import struct
import subprocess

import replay_holdout045 as prior

ROOT, HERE, base = prior.ROOT, prior.HERE, prior.base
OLD = ROOT/'.work/before_046'
WORK = ROOT/'.work/hold046'
FROZEN = HERE/'frozen046.json'
VERSIONS = ('v045','v046')
FILES = ('results046.csv','changes046.csv','errors046.csv','greetings046.csv','greeting_changes046.csv','summary046.json')
DRIVER = HERE/'Replay046.cs'


def build(version,assets):
    folder = WORK/version
    folder.mkdir(parents=True,exist_ok=True)
    for src in (assets/'Scripts/SignRecognizer.cs',assets/'Resources/SignModel.bytes',DRIVER):
        shutil.copyfile(src,folder/src.name)
    define = '<DefineConstants>NEW_HINTS</DefineConstants>' if version=='v046' else ''
    (folder/'Replay.csproj').write_text('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup>'
        '<TargetFramework>net8.0</TargetFramework><OutputType>Exe</OutputType>'+define+
        '</PropertyGroup></Project>')
    subprocess.run(['dotnet','build','--nologo','-c','Release'],cwd=folder,check=True)
    return {p.name:base.digest(p) for p in folder.glob('*') if p.suffix in ('.cs','.bytes')}


def freeze(project,pairs):
    # Validate the old camera simulation, model, training manifest and hard-coded word IDs.
    prior.WORK = WORK/'history'
    prior.WORK.mkdir(exist_ok=True)
    meta = prior.freeze(OLD,pairs)
    assert meta==json.loads(prior.FROZEN.read_bytes())
    for name in ('frozen045.json','summary045.json','results045.csv','errors045.csv','greetings045.csv'):
        meta['sha256'][name] = base.digest(HERE/name)
        assert meta['sha256'][name]==base.digest(OLD/HERE.relative_to(ROOT)/name)
    meta['sha256']['catalog045.json'] = meta['sha256'].pop('sign_catalog_300.json')
    for file in (Path(__file__),DRIVER,project/'content/sign_catalog_300.json'):
        meta['sha256'][file.name] = base.digest(file)
    builds = {v:build(v,p/'unity/Assets') for v,p in zip(VERSIONS,(OLD,project),strict=True)}
    original = meta['builds']['v045']
    for name in ('SignRecognizer.cs','SignModel.bytes'):
        assert builds['v045'][name]==original[name]
    assert builds['v046']['SignModel.bytes']==original['SignModel.bytes']
    assert builds['v046']['SignRecognizer.cs']=='f945c79da35cbf292db048fc9de3dce53f43fae87a0d431e9d2dda9b07b1b00e'
    assert meta['sha256']['sign_catalog_300.json']=='76bf66bb5dd6376e113cd1144fb0bbb5cd8f9041b2ff643885d7f6410abeb8db'
    meta['builds'] = builds
    return meta


def launch(stack,version):
    path = WORK/version
    return stack.enter_context(subprocess.Popen(
        ['dotnet',path/'bin/Release/net8.0/Replay.dll',path/'SignModel.bytes'],
        stdin=subprocess.PIPE,stdout=subprocess.PIPE,cwd=path))


def classify(workers,video):
    raw = video.astype('<f4').tobytes()
    data = struct.pack('<i',len(video))+raw
    for worker in workers:
        worker.stdin.write(data)
        worker.stdin.flush()
    a,b = (json.loads(w.stdout.readline()) for w in workers)
    assert all(a[k]==b[k] for k in a if k!='term'),(a,b)
    assert a['n']==len(video)
    if a['term']!=b['term']:
        assert a['id']=='9001' and a['term']=='你好' and b['term'] is None
        np = base.cv.np
        p = video[:,130:]
        p = p[(p[:,3]!=0)&(p[:,47]>=.5)&(p[:,51]>=.5)]
        width = np.hypot((p[:,44]-p[:,48])*.75,p[:,45]-p[:,49]).mean()
        limit = (p[:,45]+p[:,49]).mean()*.5+.82*width
        active = np.flatnonzero(np.minimum(p[:,61],p[:,65])<limit)
        gap = max(np.diff(active))-1
        assert width>.05 and gap>=5 and 4*gap>=active[-1]-active[0]+1
    b['prior_term'] = a['term']
    return sha256(raw).hexdigest(),b


def answer(row,output,pair):
    code = output['id']
    compare = output['comparison']
    enough = output['good']>=8
    if pair and not enough:
        kind,ids = 'retry',''
    elif code is not None:
        if pair:
            kind,ids = code,''
        elif code=='9001':
            kind,ids = 'greeting',code
        elif row['recognition_id']:
            kind,ids = ('correct' if row['recognition_id']==code else 'wrong'),code
        else:
            kind,ids = 'false_accept',code
    elif compare:
        kind,ids = 'compare',' '.join(compare)
    else:
        kind,ids = 'retry',''
    row['v045'],row['v045_ids'] = kind,ids
    if pair:
        row['v045_term'] = output['prior_term'] if enough else None
    # No visible candidate or answer from either app for insufficient shoulder frames.
    row['v046'],row['v046_ids'] = kind,ids
    if pair:
        row['v046_term'] = output['term'] if enough else None
    row['partial'] = int(enough and output['partial'])
    row['suggestion'] = output['suggestion'] if enough else None
    if row['partial']:
        assert kind=='retry'
        row['v046'] = 'partial'
    if row['suggestion'] is not None:
        assert kind=='retry' and not row['partial']
        row['v046'] = 'suggest'
        row['v046_ids'] = row['suggestion']
    if not pair:
        row['phone045'] = kind if enough else 'retry'
        row['phone046'] = row['v046'] if enough else 'retry'


def count(rows):
    result = {}
    for key in ('v045','v046','phone045','phone046'):
        groups = dict(known={'known'},outside_clean={'outside_clean'},homonym={'homonym'},
                      added={'added'},known_expanded={'known','added'})
        result[key] = {g:dict(Counter(r[key] for r in rows if r['group'] in kinds)) for g,kinds in groups.items()}
    result['insufficient'] = sum(r['shoulders']<8 for r in rows)
    result['changes'] = len(changes(rows))
    result['suggest_target'] = sum(r['v046']=='suggest' and r['suggestion']==r['recognition_id'] for r in rows)
    return result


def changes(rows):
    return [r for r in rows if r['v045']!=r['v046'] or
            ('v045_term' in r and r['v045_term']!=r['v046_term'])]


def pair_summary(rows):
    def stats(batch):
        data = dict(total=len(batch),changes=len(changes(batch)))
        for v in VERSIONS:
            data[v] = dict(outputs=dict(Counter(r[v] for r in batch)),
                           terms=dict(Counter(r[v+'_term'] for r in batch if r[v+'_term'] is not None)))
        data['suggestions'] = dict(Counter(r['suggestion'] for r in batch if r['suggestion'] is not None))
        return data
    groups = {}
    for g in ('hello','prefix','suffix','order','ambiguous','time'):
        items = [r for r in rows if r['group']==g]
        unique = {r['source']:r for r in items}
        for r in items:
            for k in ('v045','v045_ids','v045_term','v046','v046_ids','v046_term','partial','suggestion'):
                assert r[k]==unique[r['source']][k]
        groups[g] = dict(raw=stats(items),unique=stats(list(unique.values())))
    return groups


def run(args,meta,archives,cases,pairs):
    previous = json.loads((HERE/'summary045.json').read_bytes())
    base.WORK = args.archives
    for a in archives:
        path = args.archives/a['name']
        if not path.is_file():
            raise FileNotFoundError(path)
        meta['sha256'][path.name] = base.archive(a)
        assert meta['sha256'][path.name]==previous['sha256'][path.name]
    base.WORK = WORK
    rows,joined = [],[]
    wanted = {k for g,a,b in pairs.pairs(cases) for k in (a,b)}
    assert len(wanted)==16
    refs = base.rows(HERE/'greetings045.csv')
    with ExitStack() as stack, ProcessPoolExecutor(args.workers,initializer=prior.old.previous.init,
                                                   initargs=(args.archives,)) as pool:
        workers = [launch(stack,v) for v in VERSIONS]
        for a in archives:
            who = Path(a['name']).stem
            source = {}
            for row,video in pool.map(base.measure,[(who,c) for c in cases]):
                signature,out = classify(workers,video)
                row.update(source=signature,shoulders=out['good'],detected=out['detected'])
                answer(row,out,False)
                rows.append(row)
                if row['id'] in wanted:
                    source[row['id']] = dict(**row,video=video)
            print('isolated',who,len(rows),flush=True)
            for group,x,y,key,v in pairs.videos(source):
                signature,out = classify(workers,v)
                row = dict(person=who,group=group,pair=x+'+'+y,key=key,source=signature,
                           frames=len(v),shoulders=out['good'],detected=out['detected'])
                answer(row,out,True)
                ref = refs[len(joined)]
                for k in ('person','group','pair','key','source','frames','shoulders','detected','v045','v045_ids','v045_term'):
                    assert ('' if row[k] is None else str(row[k]))==ref[k],(who,x,y,key,k)
                joined.append(row)
            print('paired',who,len(joined),flush=True)
    assert all(w.returncode==0 for w in workers)
    assert len(rows)==len({r['sha256'] for r in rows})==636
    assert len(joined)==len(refs)==972 and len({r['source'] for r in joined})==670
    for row,ref in zip(rows,base.rows(HERE/'results045.csv'),strict=True):
        for k in ref:
            if k not in ('v044','v044_ids'):
                assert str(row[k])==ref[k],(row['person'],row['id'],k)
    for group,people in [('validation',('11','12')),('test',('13',))]:
        meta[group] = count([r for r in rows if r['person'] in people])
        assert meta[group]['v045']==previous[group]['v045']
    meta['pairs'] = pair_summary(joined)
    for group,values in meta['pairs'].items():
        for kind in ('raw','unique'):
            assert values[kind]['v045']==previous['pairs'][group][kind]['v045']
    errors = [r for r in rows if r['v046'] in ('wrong','false_accept','greeting')]
    for name,batch in zip(FILES[:-1],(rows,changes(rows),errors,joined,changes(joined)),strict=True):
        fields = rows[0] if name in FILES[:3] else joined[0]
        with (WORK/name).open('w',encoding='utf8',newline='') as f:
            table = csv.DictWriter(f,fieldnames=list(fields),lineterminator='\n')
            table.writeheader()
            table.writerows(batch)
    (WORK/'summary046.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    for name in FILES:
        if (HERE/name).exists():
            assert base.digest(HERE/name)==base.digest(WORK/name),name
    print('changes',len(changes(rows)),len(changes(joined)),flush=True)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project',type=Path,default=ROOT)
    parser.add_argument('--archives',type=Path,default=ROOT/'.work/hold040')
    parser.add_argument('--workers',type=int,default=6,choices=range(1,9))
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--freeze',action='store_true')
    mode.add_argument('--run',action='store_true')
    args = parser.parse_args()
    archives,cases = prior.manifest()
    print('manifest verified',len(cases),flush=True)
    if args.freeze or args.run:
        import greetings044 as pairs
        WORK.mkdir(exist_ok=True)
        meta = freeze(args.project,pairs)
        if args.freeze:
            with FROZEN.open('x',encoding='utf8') as f:
                f.write(json.dumps(meta,indent=2)+'\n')
        else:
            if meta!=json.loads(FROZEN.read_bytes()):
                raise ValueError('Input or classifier changed since freeze')
            run(args,meta,archives,cases,pairs)
