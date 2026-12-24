"""Paired 0.3.8 developer replay with a lower cut-off for the second wrist."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from boundary import verify as replay
from boundary.verify import digest, np


def evaluate(project, stage, version):
    source = project/'unity/Assets/Scripts/SignRecognizer.cs'
    (stage/source.name).write_text(source.read_text('utf8'), encoding='utf8', newline='\n')
    if version == 'low':
        subprocess.run(['git', '-c', 'core.autocrlf=false', 'apply', '--no-index', '-p4', HERE/'low.patch'],
                       cwd=stage, check=True)
    (stage/'Replay.cs').write_bytes((tr.HERE/'Replay.cs').read_bytes())
    proj = (tr.HERE/'Replay.csproj').read_text('utf8').replace('../../unity/Assets/Scripts/', '')
    (stage/'Replay.csproj').write_text(proj, encoding='utf8')
    subprocess.run(['dotnet', 'build', '-c', 'Release', '--nologo'], cwd=stage, check=True)
    tr.RUNTIME = stage/'bin/Release/net8.0/Replay.dll'
    scales = np.load(tr.HERE/'feature_scales.npy').ravel()
    x, y, person, distances = tr.table(replay.people, scales)
    assert x.shape == (2010 if version == 'base' else 2012, 1424)
    path = stage/'model.bytes'
    tr.save_model(x, y, path, distances, scales)

    def fold(h):
        train = person != h
        model = stage/f'fold{h}.bytes'
        tr.save_model(x[train], y[train], model, distances[np.ix_(train, train)], scales)
        assert digest(model) == expected['models'][version]['folds'][h-1]
        rows = list(replay.replay(replay.samples(h), model, False))
        rows.extend(replay.replay(replay.camera(h), model, True))
        return digest(model), rows

    with ThreadPoolExecutor(4) as pool:
        folds, outputs = zip(*pool.map(fold, replay.people))
    return dict(model=digest(path), classifier=digest(stage/'SignRecognizer.cs'), folds=list(folds)), outputs


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', type=Path, required=True, help='0.3.8 project root')
    parser.add_argument('--cache', type=Path, default=HERE.parents[3]/'.work')
    args = parser.parse_args()
    baseline = args.baseline.resolve()
    tool = baseline/'tools/research'
    sys.path.insert(0, str(tool/'experiments/join'))
    from joints import tr

    tr.WORK = args.cache.resolve()
    replay.tr = tr
    replay.VERSIONS = ('base', 'low')
    replay.dev = json.loads((tool/'experiments/capture/camera038.json').read_text('utf8'))
    replay.people = replay.dev['people']
    assert replay.people == list(range(1, 9))
    replay.background = (tool/'background_033.txt').read_text().split()
    assert len(set(replay.background)) == 200 and set(replay.background).isdisjoint(tr.SOURCE_IDS)
    catalog = json.loads((baseline/'content/sign_catalog_300.json').read_text('utf8'))['records']
    replay.phrases = [r for r in catalog if r['kind'] == 'sequence' and r['clips'] != ['1925','2092']
                      and set(r['clips']) <= tr.SOURCE_IDS]
    assert len(replay.phrases) == 22
    expected = json.loads((HERE/'results.json').read_text('utf8'))
    assert expected['models']['base']['folds'] == replay.dev['folds']
    assert expected['models']['base'] == json.loads(replay.REPORT.read_text('utf8'))['models']['position']
    models, scores = {}, []
    for version in replay.VERSIONS:
        with TemporaryDirectory() as folder:
            models[version], outputs = evaluate(baseline, Path(folder), version)
        scores.append(outputs)
    report = replay.summarize(scores)
    report['models'] = models
    assert report == expected, 'Replay differs from the archived comparison'
    print(report['groups']['word'])
    print('Matched both models, 16 folds and 8808 samples per version')

