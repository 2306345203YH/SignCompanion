"""Run the 0.4.3 models on the exact 0.4.2 greeting inputs and check in-app examples."""
from pathlib import Path
import csv
import json
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
FOLDS = HERE.parents[3]/'.work/sequence043/camera/folds'
# The historical join replayer imports a different compare.py and loads NumPy first.
# Build in a clean process with the camera experiment's original import order.
if __name__ == '__main__' and sys.argv[1:] == ['--fit']:
    sys.path.insert(0,str(HERE.parent/'capture'))
    from compare import build
    FOLDS.mkdir(parents=True, exist_ok=True)
    build(HERE.parents[3]/'.work/before_044', FOLDS)
    sys.exit()

sys.path.insert(0,str(HERE.parent/'greeting_parts'))
import replay as tests
from check_playback_signs import track
from track import path
from pairs import PEOPLE, cases, samples

check = tests.paired
ROOT = check.ROOT
WORK = ROOT/'.work/sequence043'
reference = json.loads((HERE.parent/'capture/camera043.json').read_bytes())


def main():
    check.REFERENCE = reference
    check.WORK = WORK
    WORK.mkdir(exist_ok=True)
    from subprocess import run
    if not FOLDS.exists():
        run([sys.executable, '-B', __file__, '--fit'], check=True)
    models = check.prepare_models(FOLDS)
    inputs = {p:dict(front=check.check_inputs(p), portrait=list(samples(p,True)),
                    continuous=[(g,k,check.np.load(path(p,v))) for g,k,v in cases(p)]) for p in PEOPLE}
    # Use a clean release build for the uninstrumented control in verify().
    old = ROOT/'.work/before_044'
    tools = old/'tools/research'
    tests.tr.MODEL = old/'unity/Assets/Resources/SignModel.bytes'
    run(['dotnet','build',tools/'Replay.csproj','-c','Release','--artifacts-path',WORK/'app'],check=True)
    tests.tr.RUNTIME = WORK/'app/bin/Replay/release/Replay.dll'
    check.verify('043',old,models,inputs)
    with (HERE/'rows043.csv').open(encoding='utf8') as f, (HERE/'rows042.csv').open(encoding='utf8') as before:
        for a,b in zip(csv.DictReader(f),csv.DictReader(before),strict=True):
            assert all(a[k]==b[k] for k in ('person','mode','group','key','source','frames','visible'))
    check_examples(tools, old, HERE/'examples043.json')


def check_examples(tools, source, f):
    clips = json.loads((source/'content/phrases.json').read_bytes())['records']
    with TemporaryDirectory(dir=WORK) as tmp:
        src = source/'unity/Assets/Scripts/SignRecognizer.cs'
        dll = check.build_detail(Path(tmp),tools/'Replay.cs',src)
        report = dict(model=check.digest(tests.tr.MODEL), classifier=check.digest(src),
                      examples=tests.examples(dll), phrases=[])
        videos = [track(ROOT/'unity/Assets'/r['video_file']) for r in clips]
        extra = check.detailed_replay(dll, videos, tests.tr.MODEL, 1)
        for r,v,p in zip(clips,videos,extra,strict=True):
            assert len(v)==r['frames']
            report['phrases'].append(dict(term=r['term'], frames=len(v), accepted=bool(p['accepted']),
                     top=p['top'].astype('U4').tolist(), compare=bool(p['compare'])))
    assert report['model']==json.loads((tools/'evaluation.json').read_bytes())['model_sha256']
    if f.exists():
        assert json.loads(f.read_bytes())==report
    else:
        f.write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n',encoding='utf8')
    print(report)


if __name__=='__main__':
    main()
