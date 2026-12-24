"""Compare 0.3.9 with an observed thumb-height check on the second half of a greeting."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
WORK = HERE.parents[3]/'.work'
GROUPS = ('hello', 'joined', 'time', 'other')


def compile_stage(stage):
    subprocess.run(['dotnet', 'build', '-c', 'Release', '--nologo'], cwd=stage, check=True)
    return stage/'bin/Release/net8.0/Replay.dll'


def portrait(person, samples):
    # Keep the exact source-frame boundaries and order of every original join.
    frames = {}
    codes = {k for r in replay.phrases for k in r['clips']} | {'1925', '2092'}
    for code in sorted(codes):
        original = tr.clip(person, code, 'upper_hands')
        vertical = np.load(tr.WORK/f'posture037/points/{person}-{code}.npy')
        assert original.shape == vertical.shape
        for a, b in zip(original, vertical, strict=True):
            key = a.astype('<f4').tobytes()
            if key in frames:
                assert np.array_equal(frames[key], b)
            frames[key] = b
    for g, name, v in samples:
        if g in GROUPS:
            yield 'portrait_'+g, name, np.stack([frames[f.astype('<f4').tobytes()] for f in v])


def evaluate(h, model):
    samples = list(replay.samples(h))
    rows = list(replay.replay(samples, model, False))
    rows.extend(replay.replay(replay.camera(h), model, True))
    controls = [('control', k, v) for k, v in variants(h) if k not in CHANGES]
    rows.extend(replay.replay(controls + [('month', '5400', tr.month_contrast(h))], model, False))
    extra = list(portrait(h, samples))
    scores = tr.replay([v for _, _, v in extra], model, aspect=.75)
    for (g, name, _), r in zip(extra, scores, strict=True):
        pred = r['top'][0].decode() if r['accepted'] else None
        rows.append((g, name, pred, False, r['top'][0] == b'9001', r['compare'], False))
    return rows


def sensitivity(stage, outputs):
    # Read measured tip heights from C# in a separate extraction-only run.
    code = stage/'SignRecognizer.cs'
    source = code.read_text('utf8')
    marker = '        return result;'
    assert source.count(marker) == 1
    source = source.replace(marker, '''
        for (int j = 0; j < 4; j++)
        {
            result[j] = float.NegativeInfinity;
            for (int i = last - (last-first)/(j+2); i <= last; i++)
                for (int side = 0; side < 2; side++)
                    if (tracks[side][i] != null)
                        result[j] = Math.Max(result[j], -tracks[side][i][4*3+1]);
        }
        return result;''')
    code.write_text(source, encoding='utf8')
    tr.RUNTIME = compile_stage(stage)
    videos, groups, kept = [], [], []
    for h, old, new in zip(replay.people, *outputs, strict=True):
        for (g, name, v), a, b in zip(replay.samples(h), old, new):
            assert a[:2] == b[:2] == (g, name)
            if g in GROUPS and a[2] == '9001':
                videos.append(v)
                groups.append(g)
                kept.append(b[2] == '9001')
    heights = np.stack([x[:4] for x in tr.replay(videos)])
    assert np.array_equal(heights[:, 0] >= .25, kept)
    assert np.isfinite(heights).all()
    result = dict(columns=list(GROUPS), range_by_group={}, retained={})
    for g in GROUPS:
        v = heights[np.array(groups) == g, 0]
        result['range_by_group'][g] = [round(float(x), 4) for x in (v.min(), v.max())]
    for i in range(4):
        result['retained'][f'last_1_{i+2}'] = {
            str(t): [int((heights[np.array(groups) == g, i] >= t).sum()) for g in GROUPS]
            for t in (.20, .225, .24, .25, .26, .275, .30)}
    return result


def compare(stage):
    tr.TemporaryDirectory = lambda dir: TemporaryDirectory(dir=stage)
    tr.RUNTIME = replay.build(baseline, stage, 'base')
    scales = np.load(tool/'feature_scales.npy').ravel()
    x, y, who, d = tr.table(replay.people, scales)
    assert x.shape == (2020, 1424)
    tr.save_model(x, y, stage/'model.bytes', d, scales)
    model_hash = replay.digest(stage/'model.bytes')
    assert model_hash == '1835cfeb6d8d94a1f39b81d50f3bf996154be2c497b566573b07c78b7c182a75'
    models = [stage/f'fold{h}.bytes' for h in replay.people]
    for h, path in zip(replay.people, models, strict=True):
        fit = who != h
        tr.save_model(x[fit], y[fit], path, d[np.ix_(fit, fit)], scales)
    assert list(map(replay.digest, models)) == replay.dev['folds']
    classifiers, outputs = {}, []
    for version in replay.VERSIONS:
        if version == 'greeting':
            subprocess.run(['git', '-c', 'core.autocrlf=false', 'apply', '--no-index', '-p4', HERE/'greeting.patch'],
                           cwd=stage, check=True)
            tr.RUNTIME = compile_stage(stage)
        classifiers[version] = replay.digest(stage/'SignRecognizer.cs')
        with ThreadPoolExecutor(4) as pool:
            outputs.append(list(pool.map(evaluate, replay.people, models)))
    core = 8808 // len(replay.people)
    report = replay.summarize([[batch[:core] for batch in rows] for rows in outputs])
    extra = {}
    for h, (a, b) in enumerate(zip(*outputs, strict=True), 1):
        assert len(a) == len(b) == core + 14 + 33
        for old, new in zip(a, b, strict=True):
            assert old[:2] == new[:2] and old[4:] == new[4:]
            g, name = old[:2]
            if g in GROUPS or g.startswith('portrait_') or g in ('control', 'month'):
                if g == 'control':
                    g = 'reverse_or_repeat' if name in ('reverse', 'sameA', 'sameB') else 'more_joins'
                stats = extra.setdefault(g, dict(n=0, base=[0]*8, greeting=[0]*8))
                stats['n'] += 1
                for version, row in zip(replay.VERSIONS, (old, new), strict=True):
                    stats[version][h-1] += int(row[2] == '9001')
                if g.startswith('portrait_') and old[2] != new[2]:
                    report['changes'].append([h, g, name, old[2], new[2]])
            if g in ('more_joins', 'reverse_or_repeat', 'month'):
                assert old == new
    report.update(classifier=classifiers, model=model_hash, folds=replay.dev['folds'],
                  greetings=extra, thresholds=sensitivity(stage, outputs))
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', type=Path, default=WORK/'before_040')
    parser.add_argument('--cache', type=Path, default=WORK)
    args = parser.parse_args()
    baseline = args.baseline.resolve()
    tool = baseline/'tools/research'
    sys.path[:0] = [str(tool/'experiments'), str(tool/'experiments/join')]
    from boundary import verify as replay
    from boundary.verify import np
    from joints import tr, variants
    from check_phrases import CHANGES

    tr.WORK = args.cache.resolve()
    replay.tr = tr
    replay.VERSIONS = ('base', 'greeting')
    replay.dev = json.loads((tool/'experiments/capture/camera039.json').read_bytes())
    replay.people = replay.dev['people']
    assert replay.people == list(range(1, 9))
    replay.background = (tool/'background_033.txt').read_text().split()
    assert len(set(replay.background)) == 200 and set(replay.background).isdisjoint(tr.SOURCE_IDS)
    catalog = json.loads((baseline/'content/sign_catalog_300.json').read_bytes())['records']
    replay.phrases = [r for r in catalog if r['kind'] == 'sequence' and r['clips'] != ['1925','2092']
                      and set(r['clips']) <= tr.SOURCE_IDS]
    assert len(replay.phrases) == 22
    with TemporaryDirectory() as tmp:
        actual = compare(Path(tmp))
    assert actual == json.loads((HERE/'results.json').read_bytes()), 'Results differ from archived comparison'
    print('Matched eight folds, 9184 samples per version and the threshold checks')
