"""Additional development-only handshape controls. Run from the project root."""
import json
from hashlib import sha256
import shutil
import subprocess
import sys
from zipfile import ZipFile

from pairs import HERE, ROOT, WORK, CACHE, EXTRA, PEOPLE


def prepare():
    sys.path.insert(0, str(HERE.parent/'portrait_train'))
    import collect
    import extract_points as points
    import extract_hands as hands

    frames = CACHE/'csl'
    for p in PEOPLE:
        folder = frames/str(p)
        folder.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT/f'.work/csl/{p}/index.json', folder/'index.json')
    subprocess.run([sys.executable, '-B', ROOT/'tools/csl_frames.py', ','.join(map(str, PEOPLE)), ','.join(EXTRA)],
                   cwd=WORK, check=True)
    points.WORK = CACHE
    hands.FRAMES = points.FRAMES = collect.FRAMES = frames
    hands.OUT = CACHE/'upper_hands'
    collect.CACHE = CACHE/'posture037/points'
    collect.CACHE.mkdir(parents=True, exist_ok=True)
    collect.CODES = EXTRA
    collect.initialize()
    hands.tracker = collect.detector
    records = {}
    for p in PEOPLE:
        index = json.loads((frames/str(p)/'index.json').read_bytes())
        for code in EXTRA:
            path = frames/f'{p}/{code}.zip'
            with ZipFile(path) as archive:
                names = sorted(archive.namelist())
                assert len(set(names)) == len(names) == index[code][2]
                digest = sha256(b''.join(archive.read(name) for name in names)).hexdigest()
            n, _ = points.extract(path, pose=True)
            m = hands.process(path)
            vertical = collect.track((p, code))
            assert n == len(names) == m == vertical
            records[f'{p}-{code}'] = dict(frames=n, sha256=digest)
    report = HERE/'sources.json'
    if report.exists():
        assert records == json.loads(report.read_bytes())
    else:
        report.write_text(json.dumps(records, indent=2)+'\n', encoding='utf8', newline='\n')
    print('Checked', len(records), 'clips,', sum(r['frames'] for r in records.values()), 'frames')


if __name__ == '__main__':
    prepare()
