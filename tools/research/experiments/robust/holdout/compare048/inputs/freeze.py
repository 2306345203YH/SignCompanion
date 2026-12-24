"""Freeze labels, source rows and raw file hashes before extracting landmarks. No classifier."""
from pathlib import Path
import csv
import hashlib
import json
import re
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
WORK = ROOT/'.work'
RES = ROOT/'tools/research'
ROB = RES/'experiments/robust'
HOLD = ROB/'holdout'
SAME = {'013':'0927','176':'3504','320':'6304','899':'0881'}
NEAR = {'962','420','198','391','926','785','093','062','071'}


def rows(f):
    return list(csv.DictReader(f.read_text('utf-8-sig').splitlines()))


def digest(f,alg='sha256'):
    with f.open('rb') as stream:
        return hashlib.file_digest(stream,alg).hexdigest()


def words(text):
    return set(re.findall(r'[\u4e00-\u9fff]+|[a-zA-Z0-9]+',text))


def choose():
    active = set((RES/'labels.txt').read_text('utf8').split())
    seen = set().union(*(p.read_text('utf8').split() for p in RES.glob('*.txt')))
    taken = {x['source'] for x in rows(ROB/'training043.csv')}
    assert len(active)==237 and len(seen)==754 and len(taken)==212
    assert taken=={x['source'] for x in rows(ROB/'additional045.csv')}
    assert {'005','020','795'}<=taken
    src = {x['#id']:x['label_zh'] for x in rows(ROB/'mapping.csv')}
    dp = {x['#ID']:x['Chinese Sign Language Word'] for x in rows(WORK/'gloss.csv')}
    cnsl = {f"{x['index']:04}":x for x in json.loads((WORK/'standard041/cnsl_bench.json').read_bytes())}
    cat = [item for name in ('sign_catalog_300.json','senses.json')
           for item in json.loads((ROOT/'content'/name).read_bytes())['records']]
    known = set().union(*(words(cnsl[k]['gloss']) for k in active if k!='9001'),
                        *(words(item['term']) | set(item['glosses']) for item in cat))
    assert {k:code for k,t in src.items() if k not in taken for code in active
            if code!='9001' and t in words(cnsl[code]['gloss'])}==SAME
    selected = []
    for k,code in SAME.items():
        assert dp[code]==src[k] and code in active
        selected.append((k,src[k],code,'same','same',code))
    lookup = {}
    for code,term in dp.items():
        lookup.setdefault(re.sub(r'\d+-\d+$','',term),[]).append(code)
    pool = dict(th=[],ix=[],ixth=[],neutral=[])
    for k,term in src.items():
        if k in taken or k in NEAR or term in known or not re.fullmatch(r'[\u4e00-\u9fff]{2,}',term):
            continue
        if term not in lookup or len(lookup[term])!=1:
            continue
        code = lookup[term][0]
        if code in seen or code not in cnsl or term not in words(cnsl[code]['gloss']) or known & words(cnsl[code]['gloss']):
            continue
        text = cnsl[code]['description'].split('【')[0]
        ix = '食指' in text or '食、' in text
        th = '拇指' in text or '拇、' in text
        kind = ('ix' if ix else '')+('th' if th else '') or 'neutral'
        pool[kind].append((k,term,code,'outside',kind,'outside'))
    for group in pool.values():
        selected.extend(sorted(group,key=lambda x:hashlib.sha256(('held048:'+x[0]).encode()).digest())[:20])
    assert len(selected)==len({v[0]for v in selected})==84
    assert not {v[0]for v in selected}&taken
    return selected,taken


def freeze():
    selected,taken = choose()
    prior = {row['sha256'] for row in rows(WORK/'corpus040/robust/index.csv')}
    assert len(prior)==8000
    for p in ('09','10'):
        with ZipFile(WORK/f'data045/robust/{p}.zip') as z:
            prior.update(hashlib.sha256(z.read(f'{p}/{i:03}.mp4')).hexdigest() for i in range(1000))
    records = []
    archives = {}
    for item in rows(HOLD/'archives.csv'):
        path = WORK/'hold040'/item['name']
        assert path.stat().st_size==int(item['bytes']) and digest(path,'md5')==item['md5']
        assert item['folder']=='CSL-Robust-T' and path.stem in ('11','12','13')
        archives[path.name] = digest(path)
        with ZipFile(path) as z:
            def sha(k):
                return hashlib.sha256(z.read(f'{path.stem}/{k}.mp4')).hexdigest()
            prior.update(sha(k) for k in taken)
            for k,term,code,group,kind,target in selected:
                records.append((path.stem,k,term,code,group,kind,target,sha(k)))
    unique = {v[-1] for v in records}
    assert not unique&prior and len(unique)==len(records)==252
    out = HERE/'cases.csv'
    with out.open('w',encoding='utf8',newline='') as f:
        w = csv.writer(f,lineterminator='\n')
        w.writerow(['person','id','label_zh','gloss_id','group','stratum','target','sha256'])
        w.writerows(records)
    refs = [HOLD/'archives.csv',ROB/'mapping.csv',ROB/'training043.csv',ROB/'additional045.csv',
            ROOT/'content/sign_catalog_300.json',ROOT/'content/senses.json',WORK/'gloss.csv',
            WORK/'standard041/cnsl_bench.json',WORK/'data045/robust.json',WORK/'data045/dc_robust.json',
            WORK/'corpus040/robust/index.csv',Path(__file__),HERE/'prepare.py',*sorted(RES.glob('*.txt'))]
    metadata = dict(cases=digest(out),archives=archives,compared=len(prior),
                    files={str(f.relative_to(ROOT).as_posix()):digest(f) for f in refs})
    (HERE/'frozen.json').write_text(json.dumps(metadata,indent=2)+'\n',encoding='utf8')
    print(metadata['cases'],len(prior),len(unique))


if __name__=='__main__':
    freeze()
