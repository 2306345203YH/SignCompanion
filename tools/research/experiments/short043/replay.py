"""Offline development experiment for recovering greetings inside a full capture."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import csv
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
WORK = ROOT/'.work/short043'
BASE = ROOT/'.work/before_043'
sys.path.insert(0, str(HERE.parent/'sequence042'))
from pairs import np, PEOPLE, cases, source, region
from track import path
import verify as vb

SEQ = ROOT/'.work/sequence042'
TERMS = vb.TERMS


def digest(v):
    return sha256(v.astype('<f4').tobytes()).hexdigest()


def valley(v, gap):
    # Shoulder-normalized wrist height; preserve all valid frames near the seam.
    q = v[:,130:].reshape(-1,33,4)
    shoulder = q[:,[11,12],:2].copy()
    shoulder[:,:,0] *= .75
    scale = np.linalg.norm(shoulder[:,0]-shoulder[:,1], axis=1).mean()
    if scale <= .05:
        return []
    h = (q[:,[15,16],1].min(axis=1) - shoulder[:,:,1].mean())/scale
    active = np.flatnonzero(h<.82)
    if gap==0:
        # Divide at the midpoint of the longest pause. A second equally long pause counts as ambiguous.
        pauses = sorted([(int(r-l-1),int(l),int(r)) for l,r in zip(active,active[1:]) if r-l>=3], reverse=True)
        if not pauses or len(pauses)>1 and pauses[0][0]==pauses[1][0]:
            return []
        _,left,right = pauses[0]
        cut = (left+right+1)//2
        if cut < 8 or len(v)-cut < 8:
            return []
        return [(0,cut),(cut,len(v))]
    cuts = [(int(l)+int(r)+1)//2 for l,r in zip(active,active[1:]) if r-l>gap]
    if not cuts:
        return []
    return [(a,b) for a,b in zip([0]+cuts,cuts+[len(v)]) if b-a>=8]


def clips(p):
    seen = set()
    for group,key,parts in cases(p):
        v = np.load(path(p,parts))
        assert v.shape==(36,262)
        sha = digest(v)
        if sha in seen:
            continue
        seen.add(sha)
        tag = {'joined':'hello','prefix':'hard','suffix':'hard'}.get(group, group)
        yield tag, key, 'still', v
        if tag in ('catalog','single','ambiguous','time'):
            continue
        n = sum(len(ix) for _,ix in parts)
        # Use real pose and hand samples only. The slow version is the source sampling.
        for speed in (1,2):
            core = v[5:5+n:speed]
            head, tail = v[:5], v[5+n:]
            if speed==2:
                yield tag, key, 'fast', np.concatenate([head,core,tail,v[-(n-len(core)):]])
            for before,word in [(True,'5008'),(False,'1325')]:
                neighbor = source(p,word,True)
                other = neighbor[region(p,word)]
                for gap in (0,4):
                    spare = 36 - len(core) - len(other) - gap
                    assert spare>=4
                    if before:
                        start = neighbor[:2]
                        v2 = np.concatenate([start,other,head[5-gap:],core,tail])
                        if len(v2)<36:
                            v2 = np.concatenate([v2,tail[-(36-len(v2)):]])
                        v2 = v2[:36]
                    else:
                        v2 = np.concatenate([head[-min(spare-2,5):],core,tail[:gap],other])
                        v2 = np.concatenate([v2,neighbor[-2:],np.repeat(neighbor[-1:],34-len(v2),axis=0)])
                    assert v2.shape==(36,262)
                    yield tag,key,f'{"pre" if before else "post"}{gap}x{speed}',v2
    train = HERE.parent/'robust/training041.csv'
    folder = ROOT/'.work/score040/points'
    you,good = [np.load(folder/f'{p:02}-{k}.npy') for k in ('005','020')]
    with train.open(encoding='utf8') as f:
        for item in csv.DictReader(f):
            if int(item['person'])!=p:
                continue
            k = item['source']
            tag = 'outside' if item['target']=='outside' else 'word'
            v = np.load(folder/f'{p:02}-{k}.npy')
            yield tag,k,'robust',v
            if tag=='outside':
                yield 'outside_first',k,'pair',np.concatenate([v,good])
                yield 'outside_last',k,'pair',np.concatenate([you,v])


def run(p,model,dll):
    jobs, windows = [], {}
    for g,k,mode,v in clips(p):
        valid = v[np.minimum(v[:,177],v[:,181])>=.5]
        groups = {gap:valley(valid,gap) for gap in (0,2,4)}
        for a,b in [(0,len(valid))]+[w for ws in groups.values() for w in ws]:
            if b-a>=8:
                part = valid[a:b]
                windows[digest(part)] = part
        jobs.append((g,k,mode,valid,groups))
    outputs = vb.detailed_replay(dll, list(windows.values()), model, .75)
    out = {}
    for h,row in zip(windows,outputs,strict=True):
        top = row['top'][0].decode()
        name = top if row['accepted'] else 'compare' if row['compare'] else 'retry'
        out[h] = [name,TERMS[row['detail']],top,float(row['score']),float(row['gap'])]
    rows = []
    for g,k,mode,v,groups in jobs:
        base = out[digest(v)] if len(v)>=8 else ['retry','','----',0,0]
        parts = {str(gap):[[a,b,*out[digest(v[a:b])]] for a,b in ws] for gap,ws in groups.items()}
        rows.append(dict(person=p,group=g,key=k,mode=mode,frames=len(v),sha=digest(v),base=base,parts=parts))
    print(p,len(rows),len(out),flush=True)
    return rows


def experiment():
    src = BASE/'unity/Assets/Scripts/SignRecognizer.cs'
    replay = BASE/'tools/research/Replay.cs'
    assert vb.digest(src)==vb.FROZEN and vb.digest(replay)==vb.REFERENCE['hashes']['Replay.cs']
    models = [SEQ/f'build/folds/fold{p}.bytes' for p in PEOPLE]
    assert [vb.digest(f) for f in models]==vb.REFERENCE['folds']
    WORK.mkdir(parents=True,exist_ok=True)
    vb.WORK = WORK
    with TemporaryDirectory(dir=WORK) as temp:
        dll = vb.build_detail(Path(temp),replay,src)
        with ThreadPoolExecutor(3) as pool:
            rows = [r for group in pool.map(lambda p:run(p,models[p-1],dll),PEOPLE) for r in group]
    (WORK/'traces.json').write_text(json.dumps(rows,ensure_ascii=False),'utf8')
    return rows


def report(rows):
    controls = HERE.parent/'sequence042/rows042.csv'
    with controls.open(encoding='utf8') as f:
        baseline = {r['source']:r for r in csv.DictReader(f) if r['mode']=='continuous'}
    assert len(rows)==len(set(r['sha'] for r in rows))==6946
    seen = set()
    table, changes = {}, []
    lengths = {(p,k):sum(len(indices) for _,indices in parts) for p in PEOPLE for _,k,parts in cases(p)}
    for r in rows:
        group, mode, old = r['group'],r['mode'],r['base']
        if mode=='still':
            seen.add(r['sha'])
            assert old[:3]==[baseline[r['sha']][key] for key in ('output','detail','top')]
        stats = table.setdefault(group,{}).setdefault(mode,Counter())
        stats['n'] += 1
        stats['base'] += old[0]=='9001'
        stats['detail'] += old[1]=='你好'
        stats['any_detail'] += bool(old[1])
        if old[0]!='retry':
            continue
        stats['retry'] += 1
        for method,parts in r['parts'].items():
            answers = [a for a in parts if a[2]=='9001']
            stats[f'slices_{method}'] += len(parts)
            stats[f'any_{method}'] += bool(answers)
            hits = [p for p in answers if p[3]=='你好']
            stats[f'strict_{method}'] += len(hits)==1
            if len(hits)==1:
                p,k = r['person'],r['key']
                item = dict(person=p,key=k,mode=mode,group=group,method=method,window=hits[0][:2],sha=r['sha'])
                if group=='hello' and mode.startswith(('pre','post')):
                    stride = int(mode[-1])
                    n = (lengths[p,k]+stride-1)//stride
                    gap = int(mode[-3])
                    before = mode.startswith('pre')
                    w = len(region(p,'5008' if before else '1325'))
                    start = 2+w+gap if before else min(36-n-w-gap-2,5)
                    item['target'] = [start,start+n]
                changes.append(item)
    assert seen==set(baseline) and len(seen)==645
    return dict(classifier=vb.FROZEN,folds=vb.REFERENCE['folds'],baseline=vb.digest(controls),
                total=len(rows),counts=table,changes=changes)


if __name__=='__main__':
    result = report(experiment())
    target = HERE/'summary.json'
    if target.exists():
        assert json.loads(target.read_bytes())==result, 'Mismatch with archived development results'
    else:
        target.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n', encoding='utf8')
    print('Verified',result['total'],'development clips')

