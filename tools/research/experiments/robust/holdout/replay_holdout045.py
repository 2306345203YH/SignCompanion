"""Paired 0.4.4/0.4.5 regression. Only --run opens videos, after verifying the freeze."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from contextlib import ExitStack
import csv
from hashlib import sha256
import json
from pathlib import Path
import struct
import subprocess
from tempfile import TemporaryDirectory

import replay_holdout044 as prior

old,base,HERE = prior.old,prior.base,prior.HERE
ROOT = old.ROOT
WORK = ROOT/'.work/hold045'
SNAPSHOT = ROOT/'.work/before_045'
FROZEN = HERE/'frozen045.json'
VARS = ('v044','v045')
ADDITIONAL = HERE.parent/'additional045.csv'


def manifest():
    archives,cases = old.manifest()
    expected = {c['id']:c['recognition_id'] if c['group'] in ('known','added') else 'outside' for c in cases}
    plan = base.rows(ADDITIONAL)
    assert len(plan)==2*len(expected)==424
    for who in ('09','10'):
        group = [r for r in plan if r['person']==who]
        assert {r['source']:r['target'] for r in group}==expected
        assert [r['source'] for r in group if r['use']=='homonym']==['060']
    return archives,cases


def freeze(project,pairs):
    # 0.4.4 used the acquisition code from .work/before_043.
    base.WORK = WORK
    meta = json.loads(prior.FROZEN.read_bytes())
    previous,cv = old.previous,base.cv
    assert (meta['fps'],meta['window'],meta['aspect'])==(cv.FPS,cv.WINDOW,.75)
    assert (meta['mediapipe'],meta['av'],meta['opencv'])==(cv.mp.__version__,cv.av.__version__,cv.cv2.__version__)
    files = [previous.HERE/'cases.csv',previous.HERE/'archives.csv',previous.HERE.parent/'mapping.csv',
             previous.HERE.parent/'training.csv',previous.TRAINING,Path(previous.__file__),Path(base.__file__),
             Path(base.tr.__file__),Path(cv.__file__),base.RESEARCH/'extract_hands.py',base.RESEARCH/'labels.txt',
             cv.POSE_MODEL,cv.MODEL,Path(old.__file__),old.TRAINING,HERE/'results042.csv',HERE/'frozen042.json',
             Path(prior.__file__),old.FROZEN,HERE/'results043.csv',HERE/'summary043.json']
    assert {f.name:base.digest(f) for f in files}==meta['sha256']
    for name in ('frozen044.json','results044.csv','summary044.json','greetings044.py','greetings044.csv'):
        meta['sha256'][name] = base.digest(HERE/name)
        assert meta['sha256'][name]==base.digest(SNAPSHOT/HERE.relative_to(ROOT)/name)
    for path in (Path(__file__),ADDITIONAL):
        meta['sha256'][path.name] = base.digest(path)
    dependencies = ('greeting_parts/replay.py','sequence042/pairs.py','error_sources/replay.py','external/Replay.cs')
    meta['pair_code'] = {p:base.digest(pairs.EXP/p) for p in dependencies}
    assert meta['pair_code']['external/Replay.cs']==base.digest(pairs.external['cv'].HERE/'Replay.cs')
    builds = {v:base.freeze(v,p/'unity/Assets') for v,p in zip(VARS,(SNAPSHOT,project),strict=True)}
    assert builds['v044']==meta['builds']['v044']
    assert builds['v045']['Replay.cs']==builds['v044']['Replay.cs']
    assert builds['v045']['SignRecognizer.cs']=='93e15bd15ac8d986ce9e98403eab69fd3f136f29b91b4405a7f914e7d0c89a93'
    assert builds['v045']['SignModel.bytes']=='5a13c8fba369684e388bf40d84da80d93da15d2d36c322d7a164411a8b79e0f4'
    meta['sha256']['sign_catalog_300.json'] = base.digest(project/'content/sign_catalog_300.json')
    assert meta['sha256']['sign_catalog_300.json']=='b38348d85af513f8f3e5194efb7a467476394cf0745c143cdf7bde6008034935'
    meta['builds'] = builds
    return meta


def pair_output(result):
    if result['Comparison']:
        assert result['predict'] is None and len(result['Comparison'])==2
        return 'compare'
    return 'retry' if result['predict'] is None else result['predict']


def replay_pairs(pairs,sources,project,meta):
    historical = base.rows(HERE/'greetings044.csv')
    rows = []
    with TemporaryDirectory(dir=WORK) as tmp, ExitStack() as stack:
        workers = []
        for version,root in zip(VARS,(SNAPSHOT,project),strict=True):
            path = Path(tmp)/version
            hashes = pairs.external['build'](root,path,trace=False)
            for name in ('SignRecognizer.cs','SignModel.bytes'):
                assert hashes[name]==meta['builds'][version][name]
            workers.append(stack.enter_context(subprocess.Popen(
                ['dotnet',path/'bin/Release/net8.0/Replay.dll',path/'SignModel.bytes'],
                stdin=subprocess.PIPE,stdout=subprocess.PIPE,cwd=path)))
        for who,source in sources.items():
            for group,x,y,key,v in pairs.videos(source):
                raw = v.astype('<f4').tobytes()
                a,b = pairs.external['classify'](workers,struct.pack('<i',len(v))+raw)
                assert all(a[k]==b[k] for k in ('n','good','detected'))
                row = dict(person=who,group=group,pair=x+'+'+y,key=key,source=sha256(raw).hexdigest(),
                           frames=len(v),shoulders=a['good'],detected=a['detected'])
                ref = historical[len(rows)]
                assert all(str(value)==ref[k] for k,value in row.items()),(who,x,y,key)
                assert pair_output(a)==ref['output']
                assert a['GreetingTerm']==(None if ref['after']=='' else ref['after'])
                # Retain the historical diagnostic only for byte-identical inputs.
                row['active044'] = ref['active']
                for version,result in zip(VARS,(a,b),strict=True):
                    row[version] = pair_output(result)
                    row[version+'_ids'] = ' '.join(result['Comparison'])
                    row[version+'_term'] = result['GreetingTerm']
                    if result['GreetingTerm'] is not None:
                        assert result['predict']=='9001'
                rows.append(row)
            print('paired',who,len(rows),flush=True)
    assert len(rows)==len(historical)==972 and len({r['source'] for r in rows})==670
    return rows


def decision(r,version,paired):
    fields = ('','_ids','_term') if paired else ('','_ids')
    return tuple(r[version+k] for k in fields)


def changes(rows,paired):
    return [r for r in rows if decision(r,'v044',paired)!=decision(r,'v045',paired)]


def pair_summary(rows):
    def count(items):
        summary = {'total':len(items),'changes':len(changes(items,True))}
        for v in VARS:
            outputs = Counter(r[v] for r in items)
            summary[v] = dict(outputs=dict(outputs),terms=dict(Counter(
                r[v+'_term'] for r in items if r[v+'_term'] is not None)))
        return summary
    groups = {}
    for g in ('hello','prefix','suffix','order','ambiguous','time'):
        items = [r for r in rows if r['group']==g]
        unique = {r['source']:r for r in items}
        for r in items:
            assert all(decision(r,v,True)==decision(unique[r['source']],v,True) for v in VARS)
        groups[g] = dict(raw=count(items),unique=count(list(unique.values())))
    return groups


def write_csv(name,rows,header):
    with (WORK/name).open('w',encoding='utf8',newline='') as f:
        writer = csv.DictWriter(f,fieldnames=list(header),lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def run(args,meta,archives,cases,pairs):
    previous = json.loads((HERE/'summary044.json').read_bytes())
    base.WORK = args.archives
    for a in archives:
        path = args.archives/a['name']
        if not path.is_file():
            raise FileNotFoundError(path)
        meta['sha256'][path.name] = base.archive(a)
        assert meta['sha256'][path.name]==previous['sha256'][path.name]
    base.WORK = WORK
    rows,sources = [],{}
    wanted = {k for g,a,b in pairs.pairs(cases) for k in (a,b)}
    assert len(wanted)==16
    with ProcessPoolExecutor(args.workers,initializer=old.previous.init,initargs=(args.archives,)) as pool:
        for a in archives:
            who = Path(a['name']).stem
            batch,seqs = zip(*pool.map(base.measure,[(who,c) for c in cases]))
            for version in VARS:
                base.replay(version,batch,seqs)
            rows.extend(batch)
            sources[who] = {c['id']:dict(**c,video=seq) for c,seq in zip(cases,seqs,strict=True) if c['id'] in wanted}
            print('replayed',who,len(batch),flush=True)
    assert len(rows)==len({r['sha256'] for r in rows})==636
    for row,ref in zip(rows,base.rows(HERE/'results044.csv'),strict=True):
        for k in ref:
            if k not in ('v043','v043_ids'):
                assert str(row[k])==ref[k],(row['person'],row['id'],k)
    old.VARS = VARS
    for group,people in [('validation',('11','12')),('test',('13',))]:
        selected = [r for r in rows if r['person'] in people]
        meta[group] = old.counts(selected)
        assert meta[group]['v044']==previous[group]['v044']
        meta[group]['changes'] = len(changes(selected,False))
    errors = [r for r in rows if any(r[v] in ('wrong','false_accept','greeting') for v in VARS)]
    write_csv('results045.csv',rows,rows[0])
    write_csv('errors045.csv',errors,rows[0])
    write_csv('changes045.csv',changes(rows,False),rows[0])
    print('isolated changes',len(changes(rows,False)),'errors in either version',len(errors),flush=True)
    joined = replay_pairs(pairs,sources,args.project,meta)
    meta['pairs'] = pair_summary(joined)
    write_csv('greetings045.csv',joined,joined[0])
    write_csv('greeting_changes045.csv',changes(joined,True),joined[0])
    (WORK/'summary045.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    for name in ('results045.csv','errors045.csv','changes045.csv','greetings045.csv','greeting_changes045.csv','summary045.json'):
        if (HERE/name).exists():
            assert base.digest(HERE/name)==base.digest(WORK/name),name
    print('paired changes',len(changes(joined,True)),flush=True)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project',type=Path,default=ROOT)
    parser.add_argument('--archives',type=Path,default=ROOT/'.work/hold040')
    parser.add_argument('--workers',type=int,default=5,choices=range(1,7))
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--freeze',action='store_true')
    mode.add_argument('--run',action='store_true')
    args = parser.parse_args()
    archives,cases = manifest()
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
