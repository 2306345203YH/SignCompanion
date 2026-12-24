"""Eight-fold, development-only replay of matched controls with the production classifier."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import csv
from hashlib import sha256
import json
from pathlib import Path
from runpy import run_path
import shutil
import struct
from subprocess import run
import sys
from tempfile import TemporaryDirectory

from pairs import COUNTS, HERE, PEOPLE, ROOT, WORK, cases, np, samples, tr
from track import path

MODES = ('front', 'portrait', 'continuous')
BASE = ROOT/'.work/before_042'
REFERENCE = json.loads((HERE.parent/'capture/camera041.json').read_bytes())
FROZEN = 'b1b87ec009f3786e34da569cbefda428a47996599db9fcc368d2180fa4156869'
TERMS = ('', '你好', '早上好', '下午好', '晚上好')


def digest(file):
    return sha256(file.read_bytes()).hexdigest()


def prepare_models(folder):
    if not folder.exists():
        capture = HERE.parent/'capture'
        sys.path.insert(0, str(capture))
        # join imports a different compare.py. Keep the model builder out of that namespace.
        build = run_path(str(capture/'compare.py'))['build']
        folder.mkdir(parents=True)
        build(BASE, folder)
    folds = [folder/f'fold{p}.bytes' for p in PEOPLE]
    assert [digest(f) for f in folds] == REFERENCE['folds']
    return folds


def check_inputs(person):
    # Reproduce every original join in the archived eight-fold test, including repetitions.
    sys.path.insert(0, str(HERE.parent/'join'))
    from check_phrases import CHANGES, concatenate, variants
    front = list(samples(person))
    previous = dict(variants(person))
    assert np.array_equal(front[0][2], tr.clip(person, '9001', 'upper_hands'))
    assert [k.split('/')[1] for g, k, v in front if g == 'joined'] == CHANGES
    for group, key, frames in front:
        if group == 'joined':
            assert np.array_equal(frames, previous[key.split('/')[1]])
        if group in ('time', 'catalog'):
            assert np.array_equal(frames, concatenate(person, key.split('/')[0].split('+')))
    controls = [v for g, k, v in front if g == 'order']
    for v, name in zip(controls, ('reverse', 'sameA', 'sameB'), strict=True):
        assert np.array_equal(v, previous[name])
    assert Counter(g for g, k, v in front) == COUNTS
    assert len(set(k for g, k, v in front)) == len(front)
    return front


def build_detail(lab, runtime, classifier):
    # Keep the recognizer unmodified. Append the exact greeting shown by the classifier
    # after the original binary layout, checking repeated prediction and reset.
    text = runtime.read_text('utf8')
    a, b = 'var prediction = recognizer.Predict', 'output.Write(compare);'
    assert text.count(a) == text.count(b) == 1
    text = text.replace(a, 'var detail = recognizer.GreetingTerm;\n                    '+a)
    text = text.replace(b, b+'''
                    if (detail != recognizer.GreetingTerm || (detail != null && guess != "9001"))
                        throw new InvalidDataException("Inconsistent greeting state");
                    int index = Array.IndexOf(new string[]{null,"你好","早上好","下午好","晚上好"}, detail);
                    output.Write(checked((byte)index));
                    recognizer.Reset();
                    if (recognizer.GreetingTerm != null)
                        throw new InvalidDataException("Stale greeting after Reset");''')
    shutil.copyfile(classifier, lab/'SignRecognizer.cs')
    (lab/'Replay.cs').write_text(text, encoding='utf8', newline='\n')
    (lab/'Replay.csproj').write_text('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup>'
        '<TargetFramework>net8.0</TargetFramework><OutputType>Exe</OutputType></PropertyGroup></Project>')
    run(['dotnet', 'build', '-c', 'Release', '--nologo'], cwd=lab, check=True)
    return lab/'bin/Release/net8.0/Replay.dll'


def detailed_replay(runtime, videos, model, aspect):
    with TemporaryDirectory(dir=WORK) as tmp:
        src, dest = Path(tmp)/'videos.dat', Path(tmp)/'predictions.dat'
        with src.open('wb') as stream:
            for v in videos:
                stream.write(struct.pack('<i', len(v)))
                stream.write(v.astype('<f4').tobytes())
        run(['dotnet', runtime, src, dest, model, str(aspect)], check=True)
        return np.fromfile(dest, dtype=[('accepted','?'), ('top','S4',3), ('score','<f4'),
                          ('gap','<f4'), ('nearest','<f4'), ('compare','?'), ('detail','u1')])


def replay(person, mode, rows, model, runtime):
    videos = [v for _, _, v in rows]
    if mode == 'continuous':
        assert all(v.shape == (36, 262) and np.isfinite(v).all() for v in videos)
    aspect = 1 if mode == 'front' else .75
    original = tr.replay(videos, model, aspect=aspect)
    output = original
    if runtime:
        output = detailed_replay(runtime, videos, model, aspect)
        for k in ('top', 'score', 'gap', 'nearest'):
            assert np.array_equal(original[k], output[k])
        changed = (output['accepted'] != original['accepted']) | (output['compare'] != original['compare'])
        assert np.all(output['top'][changed, 0] == b'9001')
    results = []
    for (group, key, v), r in zip(rows, output, strict=True):
        visible = int((v[:, [177, 181]].min(axis=1) >= .5).sum())
        accepted, compare = r['accepted'], r['compare']
        assert not (accepted and compare)
        first, second = r['top'][:2].astype('U4')
        if mode == 'continuous' and visible < 8:
            assert not accepted and not compare
        label = first if accepted else 'compare' if compare else 'retry'
        results.append(dict(person=person, mode=mode, group=group, key=key, frames=len(v), visible=visible,
                            source=sha256(v.astype('<f4').tobytes()).hexdigest(),
                            top=first, second=second, output=label))
        if runtime:
            results[-1]['detail'] = TERMS[r['detail']]
    return results


def check_baseline(rows):
    catalog = json.loads((ROOT/'content/sign_catalog_300.json').read_bytes())['records']
    names = {'+'.join(r['clips'])+'/base': r['term'] for r in catalog if r['kind'] == 'sequence'}
    report = json.loads((HERE.parent/'join/phrases_041.json').read_bytes())['baseline']
    for p, old in zip(PEOPLE, report['folds'], strict=True):
        original = [r for r in rows if r['person'] == p and r['mode'] == 'front']
        predictions = [None if r['output'] in ('retry', 'compare') else r['output'] for r in original]
        assert p == old['person'] and predictions[:11] == [old['original'], *old['variants']]
        assert {names[r['key']]: y for r, y in zip(original, predictions, strict=True)
                if r['group'] in ('time', 'catalog')} == old['phrases']


def summary(rows):
    counts = {}
    for mode in MODES:
        counts[mode] = {}
        for group, n in COUNTS.items():
            hits = [r for r in rows if r['mode'] == mode and r['group'] == group]
            assert len(hits) == n*8
            out = Counter(r['output'] for r in hits)
            compare = [r for r in hits if r['output'] == 'compare']
            counts[mode][group] = dict(n=len(hits), greeting=out['9001'],
                other=len(hits)-out['9001']-len(compare)-out['retry'],
                compare=len(compare), compare_greeting=sum('9001' in (r['top'],r['second']) for r in compare),
                retry=out['retry'])
            if 'detail' in hits[0]:
                counts[mode][group]['detail'] = dict(Counter(r['detail'] for r in hits if r['detail']))
    return counts


def verify(version, source, models, inputs):
    lab = WORK/version
    lab.mkdir(exist_ok=True)
    tool = source/'tools/research'
    classifier = source/'unity/Assets/Scripts/SignRecognizer.cs'
    for item in (tool/'train_recognizer.py', tool/'feature_scales.npy'):
        assert digest(item) == REFERENCE['hashes'][item.name]
    expected = (json.loads((tool/'evaluation.json').read_bytes())['model_sha256'] if version == '043'
                else digest(BASE/'unity/Assets/Resources/SignModel.bytes'))
    assert digest(source/'unity/Assets/Resources/SignModel.bytes') == expected
    assert digest(tool/'Replay.cs') == REFERENCE['hashes']['Replay.cs']
    assert digest(classifier) == (REFERENCE['hashes']['SignRecognizer.cs'] if version == '041' else FROZEN)
    runtime = None
    if version == '041':
        run(['dotnet', 'build', tool/'Replay.csproj', '-c', 'Release', '--artifacts-path', lab, '--nologo'], check=True)
        tr.RUNTIME = lab/'bin/Replay/release/Replay.dll'
        tr.TemporaryDirectory = lambda dir: TemporaryDirectory(dir=lab)
    else:
        runtime = build_detail(lab, tool/'Replay.cs', classifier)
    jobs = [(p, mode, inputs[p][mode], model, runtime) for p, model in zip(PEOPLE, models, strict=True) for mode in MODES]
    with ThreadPoolExecutor(4) as pool:
        rows = [r for batch in pool.map(lambda job: replay(*job), jobs) for r in batch]
    if version == '041':
        check_baseline(rows)
    else:
        with (HERE/'rows041.csv').open(encoding='utf8') as f:
            for a, b in zip(rows, csv.DictReader(f), strict=True):
                assert all(str(a[k]) == b[k] for k in ('person', 'mode', 'group', 'key', 'source'))
    file = lab/'rows.csv'
    with file.open('w', encoding='utf8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    report = dict(classifier=digest(classifier), runtime=digest(tool/'Replay.cs'), folds=[digest(f) for f in models],
                  results=digest(file), counts=summary(rows))
    for target, content in [(HERE/f'rows{version}.csv', file.read_bytes()),
                            (HERE/f'summary{version}.json', (json.dumps(report, indent=2)+'\n').encode())]:
        if target.exists():
            assert target.read_bytes() == content, f'Mismatch with archived {target}'
        else:
            target.write_bytes(content)
    print(version, digest(file))
    for mode in MODES:
        print(mode, {g: v['greeting'] for g, v in report['counts'][mode].items()})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--folds', type=Path, default=WORK/'build/folds')
    parser.add_argument('--both', action='store_true')
    args = parser.parse_args()
    models = prepare_models(args.folds)
    data = {}
    for p in PEOPLE:
        data[p] = {'front': check_inputs(p), 'portrait': list(samples(p, True)),
                   'continuous': [(g, k, np.load(path(p, parts))) for g, k, parts in cases(p)]}
    verify('041', BASE, models, data)
    if args.both:
        verify('042', ROOT/'.work/before_043', models, data)
