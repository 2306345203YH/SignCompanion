"""0.4.6 vs 0.4.7 on frozen keypoints. Only --run reads local frame sequences."""
import argparse
from collections import Counter
from contextlib import ExitStack
import csv
from hashlib import sha256
import json
from pathlib import Path
import shutil
import struct
import subprocess

import replay_holdout046 as prior
import greetings044 as pairs

ROOT,HERE,base = prior.ROOT,prior.HERE,prior.base
OLD = ROOT/'.work/before_047'
WORK = ROOT/'.work/hold047'
FRAMES = prior.WORK/'probe/frames.bin'
FROZEN = HERE/'frozen047.json'
VERSIONS = ('v046','v047')
FILES = tuple(f.replace('046','047') for f in prior.FILES)
NETWORK = '3dd3dd5bf1b9dffca551c3bafa36f69f0d094beed78a14df81b7b64c0507c795'
INPUT = '55b4bbb0ec28736f4cdd4d52e74435a4a1c22e82d785d56d0b912e9a6a9599fc'


def build(version,assets):
    path = WORK/version
    path.mkdir(parents=True,exist_ok=True)
    files = (assets/'Scripts/SignRecognizer.cs',assets/'Resources/SignModel.bytes',prior.DRIVER)
    for f in files:
        shutil.copyfile(f,path/f.name)
    (path/'Replay.csproj').write_text('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup>'
        '<TargetFramework>net8.0</TargetFramework><OutputType>Exe</OutputType>'
        '<DefineConstants>NEW_HINTS</DefineConstants></PropertyGroup></Project>')
    subprocess.run(['dotnet','build','--nologo','-c','Release'],cwd=path,check=True)
    return {f.name:base.digest(path/f.name) for f in files}


def freeze(project):
    previous = json.loads(prior.FROZEN.read_bytes())
    files = ['frozen046.json',*prior.FILES,'replay_holdout046.py','Replay046.cs','greetings044.py']
    hashes = {name:base.digest(HERE/name) for name in files}
    assert hashes=={name:base.digest(OLD/HERE.relative_to(ROOT)/name) for name in files}
    for name in ('replay_holdout046.py','Replay046.cs','greetings044.py'):
        assert hashes[name]==previous['sha256'][name]
    assert previous['pair_code']=={p:base.digest(pairs.EXP/p) for p in previous['pair_code']}
    hashes['catalog046.json'] = base.digest(OLD/'content/sign_catalog_300.json')
    assert hashes['catalog046.json']==previous['sha256']['sign_catalog_300.json']
    hashes['sign_catalog_300.json'] = base.digest(project/'content/sign_catalog_300.json')
    assert hashes['sign_catalog_300.json']==hashes['catalog046.json']
    hashes[Path(__file__).name] = base.digest(Path(__file__))
    hashes['frames.bin'] = INPUT
    hashes['network'] = NETWORK
    builds = {v:build(v,p/'unity/Assets') for v,p in zip(VERSIONS,(OLD,project),strict=True)}
    assert builds['v046']==previous['builds']['v046']
    assert builds['v047']['SignRecognizer.cs']=='65ae533a27eb6b65307e0ca59787b577da247b6c5cc3d5755653b963bca60341'
    assert builds['v047']['SignModel.bytes']=='8dd4d7b1aef749e0fd7720fe07882aa4bf09c2d0ef52bd1877c9f78d2f68c07f'
    before,after = [(WORK/v/'SignModel.bytes').read_bytes() for v in VERSIONS]
    assert len(after)==len(before)+16+1074448 and after.startswith(before)
    assert sha256(after[len(before)+16:]).hexdigest()==NETWORK
    return dict(builds=builds,sha256=hashes,pair_code=previous['pair_code'],
                header=after[len(before):len(before)+16].hex(),
                **{k:previous[k] for k in ('fps','aspect','window')})


def sequences(frames,isolated,paired):
    assert base.digest(frames)==INPUT
    assert len(isolated)==len({r['sha256'] for r in isolated})==636
    assert len(paired)==972 and len({r['source'] for r in paired})==670
    wanted = {k for _,x,y in pairs.pairs(isolated) for k in (x,y)}
    assert len(wanted)==16
    sources = {who:{} for who in ('11','12','13')}
    with frames.open('rb') as data:
        for ref in isolated:
            n, = struct.unpack('<i',data.read(4))
            assert n==int(ref['samples'])
            raw = data.read(n*262*4)
            assert sha256(raw).hexdigest()==ref['source']
            if ref['id'] in wanted:
                video = base.cv.np.frombuffer(raw,dtype='<f4').reshape(n,262)
                sources[ref['person']][ref['id']] = dict(**ref,video=video)
            yield ref,False,raw
        assert not data.read(1)
    refs = iter(paired)
    for who,source in sources.items():
        assert set(source)==wanted
        for group,x,y,key,v in pairs.videos(source):
            ref = next(refs)
            assert (who,group,x+'+'+y,key,len(v))==(ref['person'],ref['group'],ref['pair'],ref['key'],int(ref['frames']))
            raw = v.astype('<f4').tobytes()
            assert sha256(raw).hexdigest()==ref['source']
            yield ref,True,raw
    assert next(refs,None) is None


def classify(workers,raw):
    n = len(raw)//(262*4)
    data = struct.pack('<i',n)+raw
    for worker in workers:
        worker.stdin.write(data)
        worker.stdin.flush()
    a,b = [json.loads(w.stdout.readline()) for w in workers]
    assert a['n']==n and all(a[k]==b[k] for k in ('n','good','detected','score','gap','nearest','top'))
    if a['id']!=b['id']:
        assert a['top'][0]!='9001' and {a['id'],b['id']}=={None,a['top'][0]}
    return a,b


def answer(ref,out,pair):
    assert int(ref['shoulders'])==out['good'] and int(ref['detected'])==out['detected']
    if out['good']<8:
        assert pair
        return 'retry','',''
    code = out['id']
    if code is not None:
        if pair:
            return code,'',out['term'] if out['term'] is not None else ''
        assert code!='9001'
        if not ref['recognition_id']:
            return 'false_accept',code,''
        return ('correct' if ref['recognition_id']==code else 'wrong'),code,''
    if out['comparison']:
        return 'compare',' '.join(out['comparison']),''
    if out['partial']:
        return 'partial','',''
    if out['suggestion'] is not None:
        return 'suggest',out['suggestion'],''
    return 'retry','',''


def row(ref,pair,outputs):
    item = {k:v for k,v in ref.items() if k not in
            ('v045','v045_ids','v045_term','phone045','phone046','partial','suggestion')}
    for v,out in zip(VERSIONS,outputs,strict=True):
        kind,ids,term = answer(ref,out,pair)
        if v=='v046':
            assert (kind,ids)==(ref[v],ref[v+'_ids'])
            assert term==(ref[v+'_term'] if pair else '')
            assert int(ref['partial'])==int(kind=='partial')
            assert ref['suggestion']==(ids if kind=='suggest' else '')
            if not pair:
                assert ref['phone046']==kind
        item[v],item[v+'_ids'],item[v+'_term'] = kind,ids,term
    return item


def changed(rows):
    return [r for r in rows if any(r['v046'+k]!=r['v047'+k] for k in ('','_ids','_term'))]


def stats(rows,pair):
    data = dict(total=len(rows),changes=len(changed(rows)))
    for v in VERSIONS:
        result = dict(outputs=dict(Counter(r[v] for r in rows)))
        if pair:
            result['terms'] = dict(Counter(r[v+'_term'] for r in rows if r[v+'_term']))
        else:
            for k in ('compare','suggest'):
                result[k+'_hit'] = sum(r[v]==k and r['recognition_id'] in r[v+'_ids'].split() for r in rows)
        data[v] = result
    return data


def summarize(meta,items,joined):
    previous = json.loads((HERE/'summary046.json').read_bytes())
    for split,people in [('validation',('11','12')),('test',('13',))]:
        batch = [r for r in items if r['person'] in people]
        groups = dict(known={'known'},added={'added'},known_expanded={'known','added'},
                      outside_clean={'outside_clean'},homonym={'homonym'})
        meta[split] = {}
        for group,keep in groups.items():
            rec = stats([r for r in batch if r['group'] in keep],False)
            assert rec['v046']['outputs']==previous[split]['v046'][group]
            meta[split][group] = rec
    meta['pairs'] = {}
    for group in previous['pairs']:
        batch = [r for r in joined if r['group']==group]
        unique = {r['source']:r for r in batch}
        for r in batch:
            assert all(r[v+k]==unique[r['source']][v+k] for v in VERSIONS for k in ('','_ids','_term'))
        counts = dict(raw=stats(batch,True),unique=stats(list(unique.values()),True))
        for kind,group_stats in counts.items():
            assert group_stats['v046']==previous['pairs'][group][kind]['v046']
        meta['pairs'][group] = counts


def run(meta,frames):
    prior.WORK = WORK
    rows,joined = [],[]
    with ExitStack() as stack:
        workers = [prior.launch(stack,v) for v in VERSIONS]
        for ref,pair,raw in sequences(frames,base.rows(HERE/'results046.csv'),base.rows(HERE/'greetings046.csv')):
            result = row(ref,pair,classify(workers,raw))
            (joined if pair else rows).append(result)
    assert all(w.returncode==0 for w in workers)
    assert len(rows)==636 and len(joined)==972
    summarize(meta,rows,joined)
    errors = [r for r in rows if any(r[v] in ('wrong','false_accept') for v in VERSIONS)]
    for name,batch in zip(FILES[:-1],(rows,changed(rows),errors,joined,changed(joined)),strict=True):
        fields = rows[0] if name in FILES[:3] else joined[0]
        with (WORK/name).open('w',encoding='utf8',newline='') as f:
            table = csv.DictWriter(f,fieldnames=list(fields),lineterminator='\n')
            table.writeheader()
            table.writerows(batch)
    (WORK/FILES[-1]).write_text(json.dumps(meta,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')
    for name in FILES:
        if (HERE/name).exists():
            assert base.digest(HERE/name)==base.digest(WORK/name),name
    print('changes',len(changed(rows)),len(changed(joined)),flush=True)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project',type=Path,default=ROOT)
    parser.add_argument('--frames',type=Path,default=FRAMES)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--freeze',action='store_true')
    mode.add_argument('--run',action='store_true')
    args = parser.parse_args()
    archives,cases = prior.prior.manifest()
    assert len(cases)==212 and len(list(pairs.pairs(cases)))==18
    print('manifest verified',len(cases),flush=True)
    if args.freeze or args.run:
        meta = freeze(args.project)
        if args.freeze:
            with FROZEN.open('x',encoding='utf8',newline='\n') as f:
                f.write(json.dumps(meta,indent=2)+'\n')
        else:
            if meta!=json.loads(FROZEN.read_bytes()):
                raise ValueError('Input or classifier changed since freeze')
            run(meta,args.frames)
