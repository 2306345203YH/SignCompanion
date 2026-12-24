"""Reproduce the locked inputs in memory. Never run the classifier or write source video."""
from concurrent.futures import ThreadPoolExecutor
import csv
from hashlib import sha256
import json
from pathlib import Path
import sys
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
WORK = HERE.parents[3]/'.work/test054'
sys.path.insert(0, str(HERE.parent/'error_sources'))
import replay

if '--mirror' in sys.argv:
    sys.path.insert(0, str(HERE.parents[3]/'.work/context045'))
    import download
    replay.probe.requests = SimpleNamespace(get=download.request, RequestException=download.requests.RequestException)

replay.cv.cv2.setNumThreads(1)
assert sha256((HERE/'cases.csv').read_bytes()).hexdigest() == 'e810582d797840a89cbd6809409bc5c137662f730ed990339a3d21c2ddd7b466'
cases = csv.DictReader((HERE/'cases.csv').read_text('utf8').splitlines())
windows = map(json.loads, (HERE/'windows.jsonl').read_bytes().splitlines())
(WORK/'inputs').mkdir(exist_ok=True, parents=True)
catalog = replay.read(replay.probe.directory)


def extract(pair):
    row, window = pair
    key = row['key']
    assert key == window['key']
    raw = replay.read(replay.probe.read_file, catalog[f'csl-lex/videos/{key}.mp4'])
    assert sha256(raw).hexdigest() == row['sha256']
    _, frames = replay.cv.decode(raw)
    data = replay.landmarks(frames['phone'])
    assert len(data) == 4 + window['frames'] * 1048 and sha256(data).hexdigest() == window['input_sha256'], key
    path = WORK/'inputs'/key
    if path.exists():
        assert path.read_bytes() == data
    else:
        path.write_bytes(data)
    return key


with ThreadPoolExecutor(5) as pool:
    for key in pool.map(extract, zip(cases, windows, strict=True)):
        print(key, flush=True)
