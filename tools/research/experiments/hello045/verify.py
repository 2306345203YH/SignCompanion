"""Replay the 0.4.4 and 0.4.5 classifiers, with a paired ablation of HLO1 on the same 0.4.5 model."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from hashlib import sha256
import json
from pathlib import Path
import struct
from tempfile import TemporaryDirectory

from prepare import ARCHIVE, ORIGINAL, PEOPLE, REPLAY, ROOT, WORK, check, np, scenes
from train import POSITIVE, extension

CURRENT = ROOT/'unity/Assets/Scripts/SignRecognizer.cs'
OLD_FOLDS = ROOT/'.work/direction044/camera/folds'


def split_model(model, labels):
    data = model.read_bytes()
    magic, dim, n, k = struct.unpack_from('<4siii', data)
    assert magic == b'CSL3' and dim == 1424 and k >= 3
    end = 32 + 4 * (dim + k + n * (dim + k))
    assert len(data) >= end
    extra = extension(labels)
    if len(data) > end:
        assert data[end:] == extra
    return data[:end], extra


def run_fold(person, folder, original, current):
    old = OLD_FOLDS/f'fold{person}.bytes'
    assert check.digest(old) == ARCHIVE['folds'][person-1]
    raw, aux = split_model(folder/f'fold{person}.bytes', [p for p in PEOPLE if p != person])
    plain = WORK/f'main{person}.bytes'
    plain.write_bytes(raw)
    final = WORK/f'full{person}.bytes'
    final.write_bytes(raw+aux)
    keys, outputs = [], []
    for mode, aspect, rows in scenes(person):
        videos = [v for _, _, v in rows]
        keys.extend((person, mode, g, k, sha256(v.astype('<f4').tobytes()).hexdigest()) for g,k,v in rows)
        outputs.append([check.detailed_replay(dll, videos, model, aspect) for dll,model in (
            (original,old), (current,plain), (current,final))])
        print(person, mode, len(rows), flush=True)
    before, control, after = [np.concatenate(batch) for batch in zip(*outputs)]
    np.savez(WORK/f'paired{person}.npz', keys=keys, before=before, control=control, after=after)


def stats(group, before, control, after):
    def output(z):
        hello = z['accepted'] & (z['top'][:, 0] == b'9001')
        return dict(greeting=int(sum(hello[group])), hello=int(sum(z['detail'][group] == 1)),
                    time=int(sum(z['detail'][group] > 1)), other=int(sum(z['accepted'][group] & ~hello[group])),
                    compare=int(sum(z['compare'][group])))
    return dict(n=int(sum(group)), old=output(before), main=output(control), full=output(after),
                new_greeting=int(sum(group & after['accepted'] & ~control['accepted'])),
                new_hello=int(sum(group & (after['detail']==1) & (control['detail']!=1))))


def report(keys, before, control, after, folder, target):
    assert len(keys) == len(after) == len(before) == len(control) == 22941
    for field in ('score','gap','top','nearest','compare'):
        assert np.array_equal(control[field], after[field]), field
    delta = (control['accepted'] != after['accepted']) | (control['detail'] != after['detail'])
    assert np.all(after['accepted'][delta] & (after['top'][delta, 0] == b'9001'))
    assert np.all((control['detail'][delta] == 0) & (after['detail'][delta] == 1))
    signer, mode, group, key, hashes = keys.T
    unique = np.zeros(len(keys), bool)
    unique[np.unique(hashes, return_index=True)[1]] = True
    assert sum(unique) == 22518
    pending = (signer == '8') & (group == 'r_hello')
    context = (mode == 'context') & ~np.char.endswith(key, '/fast')
    positive = np.isin(group, POSITIVE) & ~pending
    assert not (delta & (~positive | context)).any()
    buckets = dict(hello=positive & ~context, normal=positive & (mode!='context'),
                   fast=positive & (mode=='context') & ~context, adjacent=positive & context,
                   other=~positive & ~pending, pending=pending,
                   outsider_pair=mode=='unknown', hard=np.isin(group,['prefix','suffix','ambiguous','hard']),
                   time=(group=='time') | ((group=='last') & np.isin(key,['1224','3645','1406'])) |
                        ((group=='r_last') & (key=='218')),
                   order=group=='order', singles=np.isin(group,['single','r_single']),
                   phrases=np.isin(group,['phrase','catalog']))
    for scene in ('front','portrait','continuous','nat','robust'):
        buckets[scene] = (mode==scene) & positive
    def emit(z, i):
        return z['top'][i,0].decode() if z['accepted'][i] else 'compare' if z['compare'][i] else 'retry'
    rows = target.with_suffix('.csv')
    with rows.open('w', encoding='utf8', newline='') as f:
        writer = csv.writer(f, lineterminator='\n')
        writer.writerow(['person','mode','group','key','source','unique','old','old_term','main','main_term','full','full_term'])
        for i, k in enumerate(keys):
            writer.writerow([*k, int(unique[i]), *[item for z in (before,control,after)
                             for item in (emit(z,i), check.TERMS[z['detail'][i]])]])
    full_path = folder/'fold0.bytes'
    raw, auxiliary = split_model(full_path, PEOPLE)
    packaged = ROOT/'unity/Assets/Resources/SignModel.bytes'
    assert raw + auxiliary == packaged.read_bytes()
    doc = dict(old=check.digest(ORIGINAL), source=check.digest(CURRENT), runtime=check.digest(REPLAY),
               model=check.digest(packaged), extension_size=len(auxiliary), extension=sha256(auxiliary).hexdigest(),
               inputs=sha256(''.join(hashes).encode()).hexdigest(), rows=check.digest(rows), samples=len(keys),
               unique=int(sum(unique)), original_folds=ARCHIVE['folds'],
               main_folds=[check.digest(WORK/f'main{p}.bytes') for p in PEOPLE],
               final_folds=[check.digest(WORK/f'full{p}.bytes') for p in PEOPLE],
               by_group={k:stats(unique & j,before,control,after) for k,j in buckets.items()},
               by_person={p:stats(unique & buckets['hello'] & (signer==str(p)),before,control,after) for p in PEOPLE})
    target.write_text(json.dumps(doc, ensure_ascii=False, indent=2)+'\n', encoding='utf8')
    print(doc['by_group']['hello'], doc['by_group']['other'])


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--folds', type=Path, required=True)
    ap.add_argument('--out', type=Path, default=WORK/'summary045.json')
    args = ap.parse_args()
    WORK.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=WORK) as tmp:
        dlls = []
        for key, source in [('old', ORIGINAL), ('new', CURRENT)]:
            lab = Path(tmp)/key
            lab.mkdir()
            dlls.append(check.build_detail(lab, REPLAY, source))
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(lambda p: run_fold(p, args.folds, *dlls), PEOPLE))
    tables = [np.load(WORK/f'paired{p}.npz') for p in PEOPLE]
    report(*(np.concatenate([t[k] for t in tables]) for k in ('keys','before','control','after')),
           args.folds,args.out)


if __name__ == '__main__':
    main()
