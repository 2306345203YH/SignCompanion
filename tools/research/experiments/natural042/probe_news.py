"""Noncommercial CSL-News holdout. Compare unmodified C# predictors with identical input."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
import csv
import io
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

import fetch
from fetch import HERE, WORK
sys.path.insert(0, str(HERE.parent/'error_sources'))
import replay
from replay import cv


def table(name):
    with (HERE/name).open(encoding='utf8') as f:
        return list(csv.DictReader(f))


def cases():
    short = fetch.load()
    observations = {r['row']: r for r in table('observations.csv')}
    assert set(observations) == {r['row'] for r in short if r['text'] not in ('好。','谢谢。')}
    context = table('context.csv')
    extra = table('followup.csv')
    assert len(context) == 25 and len(extra) == 20
    assert len({r['sha256'] for r in short + context + extra}) == 153
    for row in short:
        if row['row'] in observations:
            row.update(observations[row['row']])
        else:
            row['grade'] = 'control'
        yield dict(row, group='short')
    for name, rows in [('context',context),('followup',extra)]:
        assert [r['video'] for r in rows] == (HERE/(name+'.txt')).read_text('utf8').splitlines()
        for r in rows:
            if r['grade'] in ('pair','side'):
                yield dict(r, group=name)


def check_labels():
    selected, _ = fetch.labels()
    assert list(selected.values()) == [dict(row=int(r['row']),video=r['video'],text=r['text']) for r in fetch.load()]
    common, dragon, others = [], [], []
    with (WORK/'csl-news.csv').open(encoding='utf8') as f:
        for n, row in enumerate(csv.DictReader(f)):
            name, text = row['video'], row['text']
            if not re.search('[你您]好',text):
                continue
            if 'Dragon-TV' in name or 'Common-Concerns' in name:
                if 16 <= len(text) <= 45 and re.search('([，。]|^)[你您]好[，。]',text) and 6 <= text.index('好') < len(text)-6:
                    (dragon if 'Dragon-TV' in name else common).append((n,name))
            elif re.match('^[你您]好，',text) and len(text) >= 7:
                others.append((n,name))
    assert common[:10]+dragon[:10]+others+dragon[10:30] == [
        (int(r['row']), r['video']) for r in table('context.csv') + table('followup.csv')]


def aligned(raw, row):
    # Use the same phone crop and sampling clock as external/evaluate.py, with an annotated origin.
    frames, times = [], []
    with cv.av.open(io.BytesIO(raw)) as video:
        stream = video.streams.video[0]
        assert stream.average_rate == 30
        for frame in video.decode(stream):
            assert not frame.rotation
            rgb = frame.to_ndarray(format='rgb24')
            h,w = rgb.shape[:2]
            size = min(h//4,w//3)
            x,y = (w-size*3)//2,(h-size*4)//2
            frames.append(cv.cv2.resize(rgb[y:y+size*4,x:x+size*3],(480,640),interpolation=cv.cv2.INTER_LINEAR))
            times.append(frame.time)
    pts = cv.np.asarray(times)-times[0]
    assert len(pts) == int(row['frames']) and (cv.np.diff(pts)>0).all()
    end = pts[-1]+1/30
    first, last = int(row['first']), int(row['last'])
    assert 1 <= first <= last <= len(pts)
    a, b = pts[first-1], (pts[last] if last < len(pts) else end)
    span = min(cv.WINDOW,end)
    start = max(0,min((a+b-span)/2,end-span))
    windows = [('core',a,b-a)]
    if row['group'] != 'short':
        windows.insert(0,('context',start,span))
    for key, start, length in windows:
        positions = cv.np.searchsorted(pts,start+cv.np.arange(0,length-1e-9,1/cv.FPS),side='right')-1
        if key == 'core':
            assert first-1 == positions[0] and positions[-1] < last
        yield key, [frames[i] for i in positions]


def detect(row):
    raw = fetch.read(row)
    samples = {}
    if row['group'] == 'short':
        source, windows = cv.decode(raw)
        for key in ['frames','width','height']:
            assert source[key] == int(row[key])
        samples['phone'] = replay.landmarks(windows['phone'])
    if row['grade'] in ('pair','side'):
        for key,frames in aligned(raw,row):
            samples[key] = replay.landmarks(frames)
    return row, samples


def run(projects, report):
    rows = list(cases())
    check_labels()
    cv.cv2.setNumThreads(1)
    with TemporaryDirectory(dir=WORK) as temp, ExitStack() as stack:
        folders = [Path(temp)/str(i) for i in range(len(projects))]
        hashes = [replay.build(p,f,trace=False) for p,f in zip(projects,folders)]
        baseline = json.loads((HERE.parent/'error_sources/results041.jsonl').read_text('utf8').splitlines()[0])
        versions = dict(mediapipe=cv.mp.__version__, av=cv.av.__version__, opencv=cv.cv2.__version__)
        assert hashes[0] == baseline['projects'][-1] and versions == baseline['versions']
        sources = [HERE/s for s in ('protocol.md','index.csv','observations.csv','context.csv','followup.csv',
                    'probe_news.py','fetch.py')]
        sources += [Path(replay.__file__), Path(cv.__file__), cv.MODEL, cv.POSE_MODEL, cv.HERE/'Replay.cs',
                    HERE.parents[1]/'extract_hands.py']
        header = dict(projects=hashes,versions=versions,sources={p.name:cv.digest(p) for p in sources})
        if not report.exists():
            report.write_text(json.dumps(header)+'\n',encoding='utf8')
        initial, *done = report.read_text('utf8').splitlines()
        assert json.loads(initial) == header and len(done) <= len(rows)
        for line, row in zip(done,rows):
            assert json.loads(line)['row'] == row['row']
        workers = [stack.enter_context(subprocess.Popen(
            ['dotnet',folder/'bin/Release/net8.0/Replay.dll',folder/'SignModel.bytes'],
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,cwd=folder)) for folder in folders]
        with report.open('a',encoding='utf8') as out, ThreadPoolExecutor(4) as pool:
            for n,(row,samples) in enumerate(pool.map(detect,rows[len(done):]),len(done)+1):
                result = {k:row[k] for k in ('row','grade','group','sha256')}
                for key,data in samples.items():
                    result[key] = replay.classify(workers,data)
                print(json.dumps(result,ensure_ascii=False),file=out,flush=True)
                print(n,len(rows),row['row'],flush=True)
        for worker in workers:
            worker.stdin.close()
            if worker.wait() != 0:
                raise subprocess.CalledProcessError(worker.returncode, worker.args)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('projects',nargs='+',type=Path,help='0.4.1 project first, then 0.4.2')
    parser.add_argument('--report',type=Path,required=True)
    args = parser.parse_args()
    WORK.mkdir(exist_ok=True,parents=True)
    run(args.projects,args.report)

