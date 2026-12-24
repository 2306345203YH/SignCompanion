"""Compare the 0.3.7 C# recognizer with position-only boundary interpolation."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

os.environ.update(OPENBLAS_NUM_THREADS='2', DOTNET_PROCESSOR_COUNT='2')
import numpy as np

HERE = Path(__file__).resolve().parent
REPORT = HERE/'results.json'
VERSIONS = ('base', 'position')
MODELS = ('d9ae6d4760a7216fa222be400b1e814653af442553003141835ce4fb496499b8',
          'f05e04d7b992c56cafd40857c820d9fffa964bbbe1614261a83f367d940c7262')


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def build(project, stage, version):
    source = project/'unity/Assets/Scripts/SignRecognizer.cs'
    (stage/'SignRecognizer.cs').write_text(source.read_text('utf8'), encoding='utf8', newline='\n')
    if version == 'position':
        subprocess.run(['git', '-c', 'core.autocrlf=false', 'apply', '--no-index', '-p4', HERE/'position.patch'],
                       cwd=stage, check=True)
    tool = project/'tools/research'
    shutil.copyfile(tool/'Replay.cs', stage/'Replay.cs')
    proj = (tool/'Replay.csproj').read_text('utf8').replace('../../unity/Assets/Scripts/', '')
    (stage/'Replay.csproj').write_text(proj, encoding='utf8')
    subprocess.run(['dotnet', 'build', '-c', 'Release', '--nologo'], cwd=stage, check=True)
    return stage/'bin/Release/net8.0/Replay.dll'


def samples(person):
    from check_phrases import CHANGES, TIMES, concatenate
    from joints import variants

    for group, codes in [('word', tr.IDS[:-1]), ('hello', ['9001']),
                         ('negative', tr.EXCLUSIONS), ('outside', background)]:
        for code in codes:
            yield group, code, tr.clip(person, code, 'upper_hands')
    joins = dict(variants(person))
    for name in CHANGES:
        yield 'joined', name, joins[name]
    for r in phrases:
        group = 'time' if r['term'] in TIMES else 'other'
        yield group, r['term'], concatenate(person, r['clips'])


def camera(person):
    for code in dev['words'] + dev['outside']:
        key = f'{person}-{code}'
        for cache, rates in [('cadence', [10]), ('speeds', [8, 12])]:
            with np.load(tr.WORK/f'phone036/{cache}/{key}.npz') as frames:
                for fps in rates:
                    for delay in [50, 90]:
                        name = '24_' + str(delay) if fps == 10 else f'{fps}_24_{delay}'
                        yield f'{fps}_{delay}', code, frames[name]
        for folder, groups in [('framing034', ['320', '480', '720', '960']),
                               ('transfer035/pixels', ['normal', 'mirror', 'right', 'left'])]:
            for group, v in zip(groups, np.load(tr.WORK/f'{folder}/{key}.npy'), strict=True):
                yield group, code, v


def replay(rows, path, portrait):
    groups, labels, clips = zip(*rows)
    output = tr.replay(clips, path, aspect=.75 if portrait else 1)
    for group, label, v, row in zip(groups, labels, clips, output, strict=True):
        if portrait:
            if (v[:, [177, 181]].min(1) >= .5).sum() < 8:
                row['accepted'] = False
            group += '_word' if label in dev['words'] else '_outside'
        target = '9001' if group == 'joined' else label
        top = row['top'].astype('U4')
        pred = top[0] if row['accepted'] else None
        yield (group, label, pred, pred == target, top[0] == target, row['compare'],
               row['compare'] and target in top[:2])


def evaluate(stage, version):
    tr.RUNTIME = build(args.baseline, stage, version)
    scales = np.load(tr.HERE/'feature_scales.npy').ravel()
    x, y, person, distances = tr.table(people, scales)
    assert x.shape == (2010, 1424)
    path = stage/'model.bytes'
    tr.save_model(x, y, path, distances, scales)
    assert digest(path) == MODELS[VERSIONS.index(version)]

    def fold(h):
        train = person != h
        model = stage/f'fold{h}.bytes'
        tr.save_model(x[train], y[train], model, distances[np.ix_(train, train)], scales)
        if version == 'base':
            assert digest(model) == dev['folds'][h-1]
        rows = list(replay(samples(h), model, False))
        rows.extend(replay(camera(h), model, True))
        return digest(model), rows

    with ThreadPoolExecutor(5) as pool:
        folds, outputs = zip(*pool.map(fold, people))
    return dict(model=digest(path), classifier=digest(stage/'SignRecognizer.cs'), folds=folds), outputs, (x, y, person)


def summarize(versions):
    result = {}
    changed = []
    per_person = []
    for h, old, new in zip(people, *versions, strict=True):
        counts = [0, 0]
        for a, b in zip(old, new, strict=True):
            assert a[:2] == b[:2]
            group, label = a[:2]
            data = result.setdefault(group, dict(n=0))
            data['n'] += 1
            for i, row in enumerate((a, b)):
                metrics = data.setdefault(VERSIONS[i], dict(accepted=0))
                metrics['accepted'] += int(row[2] is not None)
                if group in ('word', 'hello', 'joined') or group.endswith('_word'):
                    metrics.setdefault('correct', 0)
                    metrics['correct'] += int(row[3])
                if group == 'word':
                    counts[i] += int(row[3])
                    for k, value in zip(('top1', 'compared', 'contains_target'), row[4:], strict=True):
                        metrics[k] = metrics.get(k, 0) + int(value)
            if a[2] != b[2]:
                changed.append([h, group, label, a[2], b[2]])
        per_person.append(counts)
    assert result['word']['n'] == 1888 and result['outside']['n'] == 1600
    assert sum(group['n'] for group in result.values()) == 8808
    assert result['480_word'] == result['normal_word']
    return dict(groups=result, correct_by_person=per_person, changes=changed)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', type=Path, required=True, help='0.3.7 project root')
    parser.add_argument('--cache', type=Path, default=HERE.parents[3]/'.work')
    args = parser.parse_args()
    args.baseline = args.baseline.resolve()
    tool = args.baseline/'tools/research'
    sys.path.insert(0, str(tool/'experiments/join'))
    from joints import tr
    tr.WORK = args.cache.resolve()
    dev = json.loads((tool/'experiments/capture/camera037.json').read_text('utf8'))
    people = dev['people']
    assert people == list(range(1, 9))
    background = (tool/'background_033.txt').read_text().split()
    assert len(set(background)) == 200 and set(background).isdisjoint(tr.SOURCE_IDS)
    catalog = json.loads((args.baseline/'content/sign_catalog_300.json').read_text('utf8'))['records']
    phrases = [r for r in catalog if r['kind'] == 'sequence' and r['clips'] != ['1925','2092']
               and set(r['clips']) <= tr.SOURCE_IDS]
    assert len(phrases) == 22
    models, scores, templates = [], [], []
    for version in VERSIONS:
        with TemporaryDirectory() as folder:
            hashes, outputs, data = evaluate(Path(folder), version)
        models.append(hashes)
        scores.append(outputs)
        templates.append(data)
    (x0, y0, p0), (x1, y1, p1) = templates
    assert np.array_equal(y0, y1) and np.array_equal(p0, p1)
    assert np.array_equal(x0.reshape(-1, 178)[:, 12:], x1.reshape(-1, 178)[:, 12:])
    report = summarize(scores)
    report['models'] = dict(zip(VERSIONS, models, strict=True))
    print(report['groups']['word'])
    data = json.dumps(report, ensure_ascii=False, indent=2) + '\n'
    assert data == REPORT.read_text('utf8'), 'Results differ from the archived comparison'
    print('Matched archived comparison')
