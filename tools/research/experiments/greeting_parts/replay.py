"""Replay a broad development stress test. Source combinations are not labelled sentences."""
from concurrent.futures import ThreadPoolExecutor
import csv
import json
from pathlib import Path
from subprocess import run
import sys
from tempfile import TemporaryDirectory

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE.parent/'join'))
import joints as j
from check_phrases import concatenate, CHANGES
sys.path.insert(0, str(HERE.parent/'sequence042'))
import verify as paired

tr = j.tr
bg = (tr.HERE/'background_033.txt').read_text().split()
labels = j.IDS[:-1] + j.EXCLUSIONS + bg
catalog = json.loads((tr.ROOT/'content/sign_catalog_300.json').read_bytes())['records']
phrases = [r for r in catalog if r['kind']=='sequence' and r['clips']!=['1925','2092']
           and set(r['clips']) <= tr.SOURCE_IDS]
assert len(labels)==452 and len(phrases)==22


def wrist_height(video):
    return video[:,130:].reshape(-1,33,4)[:,[15,16],1].min(1)


def trim(video):
    idx = np.flatnonzero(wrist_height(video)<.72)
    return video[max(0,idx[0]-1):idx[-1]+2] if len(idx) else video


def substitutions(clips, you, good, prefix):
    first, last = trim(clips[you]), trim(clips[good])
    for key, video in clips.items():
        if key in (you,good):
            continue
        part = trim(video)
        yield prefix+'first', key, np.concatenate([first[:-1],part[1:]])
        yield prefix+'last', key, np.concatenate([part[:-1],last[1:]])


def robust(person):
    path = HERE.parent/'robust/training041.csv'
    keys = [r['source'] for r in csv.DictReader(path.read_text('utf8').splitlines())
            if int(r['person'])==person]
    clips = {k:np.load(tr.WORK/f'score040/points/{person:02}-{k}.npy') for k in keys}
    for key, video in clips.items():
        yield 'r_single', key, video
    yield from substitutions(clips, '005', '020', 'r_')
    a, b = trim(clips['005']), trim(clips['020'])
    start, end = wrist_height(a).argmin()+1, wrist_height(b).argmin()
    for i, left in enumerate([a,a[:start],a[:max(start,len(a)-4)]]):
        for k, right in enumerate([b,b[end:],b[min(end,4):]]):
            for stride in (1,2):
                yield 'r_hello', f'{i}{k}{stride}', np.concatenate([left,right])[::stride]


def original(person):
    clips = {k:tr.clip(person,k,'upper_hands') for k in labels}
    for key, video in clips.items():
        yield 'single', key, video
    yield 'hello', 'base', tr.clip(person,'9001','upper_hands')
    for key, video in j.variants(person):
        group = 'order' if key in ('sameA','sameB','reverse') else 'changes' if key in CHANGES else 'other'
        yield group, key, video
    for r in phrases:
        group = 'time' if r['clips'][-1]=='2092' else 'phrase'
        yield group, r['term'], concatenate(person,r['clips'])
    yield from substitutions(clips, '1925', '2092', '')


def chunks(person):
    yield 1, list(original(person))
    yield .75, list(robust(person))

def summarize(p, g, c, old, new):
    for key in ('top', 'score', 'gap', 'nearest'):
        assert np.array_equal(old[key], new[key])
    top = old['top'][:, 0] == b'9001'
    a, b = old['accepted'] & top, new['accepted'] & top
    assert np.array_equal(old['accepted'][~top], new['accepted'][~top])
    assert not new['detail'][~b].any() and new['detail'].max() <= 4
    assert len(p) == 16336
    g = g.astype('U24')
    g[(g=='last') & np.isin(c,['1224','3645','1406'])] = 'time_cut'
    g[(g=='last') & np.isin(c,['3382','6571'])] = 'ambiguous'
    g[(g=='first') & np.isin(c,['1175','4349'])] = 'ambiguous'
    g[(g=='r_last') & (c=='133')] = 'r_ambiguous'
    g[(g=='r_last') & (c=='218')] = 'r_time'
    g[(g=='r_hello') & (p==8)] = 'r_pending'
    groups = {}
    for key in np.unique(g):
        m = g==key
        groups[key] = dict(total=int(m.sum()), before=int(a[m].sum()), after=int(b[m].sum()),
                           gained=int((m & b & ~a).sum()), lost=int((m & a & ~b).sum()),
                           detail={name:int((m & (new['detail']==i)).sum()) for i,name in enumerate(paired.TERMS) if i})
    changes = [dict(person=int(p[i]), group=str(g[i]), key=str(c[i]), prompt=bool(b[i]),
                    term=paired.TERMS[new['detail'][i]]) for i in np.flatnonzero((a!=b)|(new['detail']!=0))]
    return dict(classifier=paired.FROZEN, folds=paired.REFERENCE['folds'], groups=groups, changes=changes)


def development(lab, dll, models):
    run(['dotnet', 'build', paired.BASE/'tools/research/Replay.csproj', '-c', 'Release',
         '--artifacts-path', lab/'baseline'], check=True)
    tr.RUNTIME = lab/'baseline/bin/Replay/release/Replay.dll'

    def score(person):
        for aspect, rows in chunks(person):
            groups, keys, videos = zip(*rows)
            model = models[person-1]
            old = tr.replay(videos, model, aspect=aspect)
            new = paired.detailed_replay(dll, videos, model, aspect)
            yield np.full(len(rows),person), groups, keys, old, new

    with ThreadPoolExecutor(4) as pool:
        sets = pool.map(lambda p:list(score(p)), range(1,9))
        columns = zip(*(batch for person in sets for batch in person))
        return summarize(*(np.concatenate(col) for col in columns))


def examples(dll):
    from check_playback_signs import track
    films = {r['term']:r['video_file'] for r in catalog}
    videos = [track(ROOT/'unity/Assets'/films[key]) for key in paired.TERMS[1:]]
    videos.extend(tr.clip(person, '9001', 'upper_hands') for person in (9,10))
    predictions = paired.detailed_replay(dll, videos, tr.MODEL, 1)
    keys = [*paired.TERMS[1:], '09', '10']
    return {k:dict(top=row['top'][0].decode(), accepted=bool(row['accepted']),
                   term=paired.TERMS[row['detail']]) for k,row in zip(keys,predictions,strict=True)}


if __name__ == '__main__':
    tr.MODEL = ROOT/'.work/before_043/unity/Assets/Resources/SignModel.bytes'
    paired.WORK.mkdir(exist_ok=True)
    models = paired.prepare_models(paired.WORK/'build/folds')
    src = ROOT/'unity/Assets/Scripts/SignRecognizer.cs'
    assert paired.digest(src) == paired.FROZEN
    with TemporaryDirectory(dir=paired.WORK) as tmp:
        lab = Path(tmp)
        dll = paired.build_detail(lab, tr.HERE/'Replay.cs', src)
        report = development(lab, dll, models)
        report['examples'] = examples(dll)
        report['model'] = paired.digest(tr.MODEL)
        print(report['examples'])
        path = HERE/'summary042.json'
        if path.exists():
            assert json.loads(path.read_bytes()) == report, 'Changed 0.4.2 greeting results'
        else:
            path.write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf8')

