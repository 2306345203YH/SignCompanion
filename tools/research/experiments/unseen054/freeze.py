"""Select only unseen CSL-Robust-T words. Freeze before extracting any landmarks."""
from pathlib import Path
import csv
import hashlib
import json
import re
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
RES = HERE.parents[1]
ROOT = RES.parents[1]
WORK = ROOT/'.work'
CACHE = WORK/'unseen054'
ROB = HERE.parent/'robust'
HOLD = ROB/'holdout'
LEGACY = HOLD/'compare048/inputs'
FRESH = LEGACY/'cases.csv'
CATALOG = [ROOT/'content'/name for name in ('sign_catalog_300.json','senses.json','phrases.json')]
TEXT = [*sorted(RES.glob('*.txt')),ROB/'extra045.txt',HERE.parent/'boundary/extra_038.txt']
TRAIN = [ROB/name for name in ('training.csv','training041.csv','training043.csv','additional045.csv')]
# Explicit vocabulary selected by meaning, without videos, hand tracking or predictions.
IDS = '089 123 161 199 247 250 282 329 384 431 452 489 490 514 519 525 532 553 578 583 611 632 647 660 669 697 706 731 750 774 800 810 813 825 832 847 854 864 881 893 900 903 908 911 920 925 985 987'.split()


def rows(f):
    return list(csv.DictReader(f.read_text('utf-8-sig').splitlines()))


def digest(f):
    with f.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def words(text):
    return set(re.findall(r'[\u4e00-\u9fff]+|[a-zA-Z0-9]+',text))


def select():
    taken = {x['source'] for path in TRAIN for x in rows(path)} | {x['id'] for x in rows(HOLD/'cases.csv')}
    assert len(taken)==212
    previous = rows(FRESH)
    taken.update(x['id'] for x in previous)
    assert len(taken)==296 and not set(IDS)&taken and IDS==sorted(set(IDS)) and len(IDS)==48
    src = {x['#id']:x['label_zh'] for x in rows(ROB/'mapping.csv')}
    cnsl = {f"{x['index']:04}":x for x in json.loads((WORK/'standard041/cnsl_bench.json').read_bytes())}
    lookup = {}
    for x in rows(WORK/'gloss.csv'):
        term = re.sub(r'\d+-\d+$','',x['Chinese Sign Language Word'])
        lookup.setdefault(term,[]).append(x['#ID'])
    cat = [x for path in CATALOG for x in json.loads(path.read_bytes())['records']]
    assert len(cat)==len({x['term'] for x in cat})==319
    seen = set().union(*(p.read_text('utf8').split() for p in TEXT),
                       *(x['clips'] for x in cat),{x['recognition_id'] for x in cat},
                       {x['gloss_id'] for x in previous})
    known = {src[k] for k in taken} | {t for x in cat for t in [x['term'],*x['glosses']]}
    known.update(t for k in seen if k in cnsl for t in words(cnsl[k]['gloss']))
    selected = []
    for k in IDS:
        term = src[k]
        code, = lookup[term]
        assert re.fullmatch(r'[\u4e00-\u9fff]{2,}',term) and term not in known and code not in seen
        assert cnsl[code]['gloss']==term and [i for i,v in cnsl.items() if term in words(v['gloss'])]==[code]
        assert not any(len(t)>=2 and t in term for t in known)
        text = cnsl[code]['description'].split('【')[0]
        ix = '食指' in text or '食、' in text
        th = '拇指' in text or '拇、' in text
        kind = ('ix' if ix else '')+('th' if th else '') or 'neutral'
        selected.append((k,term,code,'outside',kind,'outside'))
    return selected,taken


def freeze():
    selected,taken = select()
    prior = {row['sha256'] for row in rows(WORK/'corpus040/robust/index.csv')}
    assert len(prior)==8000
    for p in ('09','10'):
        with ZipFile(WORK/f'data045/robust/{p}.zip') as z:
            prior.update(hashlib.sha256(z.read(f'{p}/{i:03}.mp4')).hexdigest() for i in range(1000))
    archives = json.loads((LEGACY/'frozen.json').read_bytes())['archives']
    assert list(archives)==['11.zip','12.zip','13.zip']
    records = []
    for name,d in archives.items():
        path = WORK/'hold040'/name
        assert digest(path)==d
        with ZipFile(path) as z:
            def sha(k):
                return hashlib.sha256(z.read(f'{path.stem}/{k}.mp4')).hexdigest()
            prior.update(sha(k) for k in taken)
            for row in selected:
                records.append((path.stem,*row,sha(row[0])))
    unique = {v[-1] for v in records}
    assert len(prior)==10888 and not unique&prior and len(unique)==len(records)==144
    out = HERE/'cases.csv'
    with out.open('w',encoding='utf8',newline='') as f:
        w = csv.writer(f,lineterminator='\n')
        w.writerow(['person','id','label_zh','gloss_id','group','stratum','target','sha256'])
        w.writerows(records)
    refs = [HOLD/'archives.csv',HOLD/'cases.csv',HOLD/'frozen046.json',ROB/'mapping.csv',FRESH,
            LEGACY/'frozen.json',WORK/'gloss.csv',WORK/'standard041/cnsl_bench.json',
            WORK/'corpus040/robust/index.csv',Path(__file__).resolve(),HERE/'prepare.py',*TRAIN,*CATALOG,*TEXT]
    metadata = dict(cases=digest(out),archives=archives,compared=len(prior),
                    files={str(f.relative_to(ROOT).as_posix()):digest(f) for f in refs})
    (HERE/'frozen.json').write_text(json.dumps(metadata,indent=2)+'\n',encoding='utf8',newline='\n')
    print(metadata['cases'],len(prior),len(unique))


if __name__=='__main__':
    freeze()
