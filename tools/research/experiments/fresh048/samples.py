"""Fixed CE-CSL / CSL-News selection and camera windows. No predictions or saved media."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE.parent/'natural042'))
import fetch
sys.path.insert(0, str(HERE.parent/'error_sources'))
from paired046 import cv, read

fetch.WORK = ROOT/'.work/fresh048'
WINDOWS = HERE/'windows.csv'
DIGEST = 'f7570835117e0832c82afe4528f76724351dceafba1b71c5b3ea5298a671fe60'


def date(name):
    return re.search(r'(?<!\d)20\d{6}(?!\d)', name)[0]


def cases():
    assert cv.digest(WINDOWS) == DIGEST
    rows = list(csv.DictReader(WINDOWS.read_text('utf8').splitlines()))
    assert len(rows) == len({r['key'] for r in rows}) == len({r['sha256'] for r in rows}) == 48
    assert Counter(r['batch'] for r in rows) == dict(ce=7, first=20, second=11, control=10)
    assert sum(bool(r['first']) for r in rows) == 34 and sum(r['full']=='True' for r in rows) == 42
    prior = [r for name in ('index','context','followup')
             for r in csv.DictReader((fetch.HERE/f'{name}.csv').read_text('utf8').splitlines())]
    days = {date(r['video']) for r in prior if not re.match('[0-9a-f]{32}_720p_', r['video'])}
    new_days = {date(r['video']) for r in rows[7:]}
    assert len(prior) == 153 and len(days) == 129 and len(new_days) == 41 and not days & new_days
    old = json.loads((cv.HERE/'final_037.json').read_bytes())
    assert not {r['sha256'] for r in rows} & {r['sha256'] for r in prior + old['items']}
    assert (cv.FPS, cv.WINDOW) == (old['fps'], old['seconds'])
    assert old['versions'] == dict(mediapipe=cv.mp.__version__, av=cv.av.__version__, opencv=cv.cv2.__version__)
    for path in [cv.MODEL, cv.POSE_MODEL, Path(cv.__file__), cv.HERE/'Replay.cs', HERE.parents[1]/'extract_hands.py']:
        assert cv.digest(path) == old['sha256'][path.name], path
    return rows


def verify_labels(rows):
    ce = set()
    for split, digest in [('train', '0b17fbf12805430a43fa6c6a6972b8d5f0cee23232ea4b458cdc660d4d9fbbb7'),
                          ('dev', 'c4802e5c2f1c46ffc0c12b4c74d52d0f42dfd450dbacef4ccc1f9f889c680776'),
                          ('test', '4a517b05b276caca58742f3c5249eedeb2e2537c8bfb5dc654e7230cf3e7cf82')]:
        path = fetch.WORK/(split+'.csv')
        data = path.read_bytes() if path.exists() else read(cv.get, cv.CE+'label/'+path.name)
        assert sha256(data).hexdigest() == digest
        for r in csv.DictReader(io.StringIO(data.decode('utf-8-sig'))):
            if re.search(r'(?:^|/)(?:你|您|早上|下午|晚上)\d*/好\d*(?:/|$)', r['Gloss']) and r['Number']!='train-00744':
                ce.add(f"video/{split}/{r['Translator']}/{r['Number']}.mp4")
    assert ce == {r['video'] for r in rows[:7]}
    news = fetch.WORK/'news'
    if not news.exists():
        news = fetch.WORK/'csl-news.csv'
        fetch.labels()
    assert cv.digest(news) == '683e2c71bc48d9cb6210118799836c7afa4a11269a41bab1dfa4fbbb1d0cee79'
    old = [r['video'] for name in ('index','context','followup')
           for r in csv.DictReader((fetch.HERE/f'{name}.csv').read_text('utf8').splitlines())]
    days = {date(name) for name in old if not re.match('[0-9a-f]{32}_720p_', name)}
    hello, controls = {}, {}
    with news.open(encoding='utf-8-sig') as source:
        for i, r in enumerate(csv.DictReader(source)):
            v,t = r['video'],r['text']
            if not v.startswith('Dragon-TV_') or date(v) in days:
                continue
            if 16<=len(t)<=45 and re.search('，[你您]好[，。]',t) and 6<=t.index('好')<=len(t)-7:
                hello.setdefault(date(v), (str(i),v))
            elif 10<=len(t)<=45 and re.search('(^|，)谢谢[，。]',t) and '好' not in t:
                controls.setdefault(date(v), (str(i),v))
    assert i == 722714 and len(hello) == 31
    chosen = list(hello.values()) + [v for k,v in controls.items() if k not in hello][:10]
    assert chosen == [(r['row'],r['video']) for r in rows[7:]]


def decode(row):
    source = read(cv.get, cv.CE+row['video']) if row['batch']=='ce' else read(fetch.read, row)
    assert sha256(source).hexdigest() == row['sha256']
    with cv.av.open(io.BytesIO(source)) as video:
        stream = video.streams.video[0]
        assert float(stream.average_rate) == float(row['fps'])
        frames = list(video.decode(stream))
        assert len(frames) == int(row['count'])
        pts = cv.np.asarray([f.time for f in frames])-frames[0].time
        assert (cv.np.diff(pts)>0).all()
        end = pts[-1]+1/stream.average_rate
    assert round(end,6) == float(row['seconds'])
    span = min(end,cv.WINDOW)
    windows = []
    if row['first']:
        a,b = pts[int(row['first'])-1],pts[int(row['last'])]
        assert (round(a,6),round(b,6)) == (float(row['begin']),float(row['end']))
        start = max(0,min((a+b-span)/2,end-span))
        windows.append(('core',a,b-a))
    else:
        start = (end-span)/2
    assert (round(start,6),round(start+span,6)) == (float(row['phone_begin']),float(row['phone_end']))
    windows.insert(0,('phone',start,span))
    outputs = {}
    for name,t,length in windows:
        indexes = cv.np.searchsorted(pts,t+cv.np.arange(0,length-1e-9,1/cv.FPS),side='right')-1
        if name == 'core':
            assert indexes[0] == int(row['first'])-1 and indexes[-1] < int(row['last'])
        images = []
        for index in indexes:
            frame = frames[index]
            rgb = cv.np.rot90(frame.to_ndarray(format='rgb24'),frame.rotation//90)
            h,w = rgb.shape[:2]
            assert (h,w) == (int(row['height']),int(row['width']))
            size = min(h//4,w//3)
            x,y = (w-size*3)//2,(h-size*4)//2
            images.append(cv.cv2.resize(rgb[y:y+size*4,x:x+size*3],(480,640),interpolation=cv.cv2.INTER_LINEAR))
        outputs[name] = ((indexes+1).tolist(), images)
    return outputs


def inputs(rows, mirror):
    fetch.WORK.mkdir(parents=True,exist_ok=True)
    if mirror:
        fetch.RESOLVE = fetch.RESOLVE.replace('huggingface.co','hf-mirror.com')
        cv.CE = cv.CE.replace('huggingface.co','hf-mirror.com')
    verify_labels(rows)
    cv.cv2.setNumThreads(1)
    with ThreadPoolExecutor(4) as pool:
        for row, windows in zip(rows,pool.map(decode,rows),strict=True):
            for key,(indices,images) in windows.items():
                yield dict(key=row['key'],label=row['label'],window=key,frames=indices), images
