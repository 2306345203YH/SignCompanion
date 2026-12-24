"""Check unused exact glosses and extract only CSL-Robust-T 01–10 research candidates."""
import argparse
from collections import Counter
import csv
from hashlib import file_digest
import json
from pathlib import Path
import re
import subprocess
import sys
from zipfile import ZipFile

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
ROBUST = HERE.parent/'robust'
WORK = ROOT/'.work/coverage050'
sys.path.insert(0,str(HERE.parents[1]))
sys.path.insert(0,str(ROBUST))
import prepare
import train_recognizer as tr


def rows(path):
    with path.open(encoding='utf-8-sig') as stream:
        return list(csv.DictReader(stream))


def source(person):
    if not 1 <= person <= 10:
        raise ValueError(person)
    return ROOT/('.work/corpus040/robust' if person <= 8 else '.work/data045/robust')


def audit():
    archives = rows(ROBUST/'sources.csv') + rows(HERE.parent/'data045/archives.csv')
    hashes = {r['name']:r['sha256'] for r in archives if r['folder']=='CSL-Robust-T'}
    labels = {r['#id']:r['label_zh'] for r in rows(ROBUST/'mapping.csv')}
    assert set(labels) == {f'{i:03}' for i in range(1000)}
    for person in range(1,11):
        path = source(person)/f'{person:02}.zip'
        with path.open('rb') as stream:
            assert file_digest(stream,'sha256').hexdigest() == hashes[path.name]
        with ZipFile(path) as archive:
            names = [n for n in archive.namelist() if n.endswith('.mp4')]
            assert len(names) == len(labels)
            assert set(names) == {f'{person:02}/{key}.mp4' for key in labels}

    ids = set((HERE.parents[1]/'labels.txt').read_text().split()) - {'9001'}
    gloss = {r['#ID']:re.sub(r'\d-\d$', '', r['Chinese Sign Language Word'])
             for r in rows(ROOT/'.work/gloss.csv') if r['#ID'] in ids}
    old = rows(ROBUST/'training043.csv') + rows(ROBUST/'additional045.csv')
    seen = {r['source'] for r in old}
    used = [r for r in old if r['target'] in ids and r['use'] in ('train','whole')]
    assert len(gloss)==len(ids)==236 and len(old)==len(seen)*10==2120
    assert {(r['person'],r['source']) for r in old}=={
        (f'{p:02}',s) for p in range(1,11) for s in seen}
    assert len({r['target'] for r in used})==125 and len(used)==1229
    bench = json.loads((ROOT/'.work/standard041/cnsl_bench.json').read_text(encoding='utf8'))
    aliases = {f"{r['index']:04}":re.split('[，,（）、/]',re.sub('[ ①②③④➊➋➌➍]','',r['gloss']))
               for r in bench if f"{r['index']:04}" in ids}
    assert set(aliases)==ids
    matches = {(key,target) for key,label in labels.items() if key not in seen
               for target,term in gloss.items() if term==label}
    assert matches == {(key,target) for key,label in labels.items() if key not in seen
                       for target,terms in aliases.items() if label in terms}
    assert matches=={('013','0927'),('176','3504'),('320','6304'),('899','0881')}
    # 899 differs in hand shape and meaning. See aliases.csv.
    new = {k:t for k,t in sorted(matches) if k!='899'}
    previous = Counter(r['target'] for r in used)
    missing = [r for r in old if r['target'] in ids and r['use']=='insufficient']
    assert len(missing)==7 and not previous.keys() & set(new.values())
    return new,previous,gloss,missing


def extract(new,refresh):
    folder = WORK/'points'
    folder.mkdir(parents=True,exist_ok=True)
    if refresh:
        prepare.init()
    for person in range(1,11):
        for key,target in new.items():
            if refresh:
                prepare.extract(person,key,source(person),folder)
            video = tr.height_units(np.load(folder/f'{person:02}-{key}.npy'))
            assert video.shape==(len(video),262) and 3<=len(video)<=44
            yield (f'{person:02}',key,target),video


def hand_frames(videos):
    # Instrument the offline harness only. The recognizer's features and rules stay unchanged.
    folder = WORK/'verify'
    folder.mkdir(exist_ok=True)
    log = folder/'hands.txt'
    log.write_text('',encoding='utf8')
    for path in (tr.HERE/'Replay.cs',tr.HERE/'Replay.csproj',ROOT/'unity/Assets/Scripts/SignRecognizer.cs'):
        text = path.read_text(encoding='utf8')
        text = text.replace('../../unity/Assets/Scripts/SignRecognizer.cs','SignRecognizer.cs')
        text = text.replace('internal float[] Features() => Features(frames, out _, out _, out _, out _);',
            'internal float[] Features() { var f=Features(frames,out int n,out _,out _,out _);'
            f'File.AppendAllText(@"{log}", n + Environment.NewLine);return f;}}')
        (folder/path.name).write_text(text,encoding='utf8')
    subprocess.run(['dotnet','build',folder/'Replay.csproj','-c','Release','--nologo'],check=True)
    tr.RUNTIME = folder/'bin/Release/net8.0/Replay.dll'
    tr.WORK = WORK
    features = tr.replay(videos)
    counts = list(map(int,log.read_text(encoding='utf8').splitlines()))
    for n,f in zip(counts,features,strict=True):
        assert (f is not None)==(n>0)
        if f is not None:
            assert f.size==tr.DIM and np.isfinite(f).all()
    return counts


def main(refresh):
    new,previous,gloss,missing = audit()
    items,videos = zip(*extract(new,refresh))
    old = []
    for r in missing:
        p = int(r['person'])
        folder = 'score040' if p<=8 else 'fit045'
        path = ROOT/f".work/{folder}/points/{p:02}-{r['source']}.npy"
        old.append(tr.height_units(np.load(path)))
    counts = hand_frames([*videos,*old])
    assert len(counts)==37 and max(counts[30:])<2
    eligible = Counter()
    with (HERE/'candidates.csv').open('w',encoding='utf8',newline='') as stream:
        writer = csv.writer(stream,lineterminator='\n')
        writer.writerow(['person','source','target','use'])
        for item,n in zip(items,counts[:30],strict=True):
            if item[:2]==('10','013'):
                writer.writerow([*item,'pending'])
            elif n<2:
                writer.writerow([*item,'insufficient'])
            else:
                eligible[item[2]]+=1
                writer.writerow([*item,'train'])
    with (HERE/'coverage.csv').open('w',encoding='utf8',newline='') as stream:
        writer = csv.writer(stream,lineterminator='\n')
        writer.writerow(['target','gloss','robust_train','candidate','combined'])
        for target in sorted(gloss):
            writer.writerow([target,gloss[target],previous[target],eligible[target],previous[target]+eligible[target]])
    print('Samples',sum(map(len,videos)),'matched frames',counts[:30],'original exclusions',counts[30:])
    print('Eligible',eligible,'combined targets',len(previous+eligible))


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--cached',action='store_true',help='reuse the existing 30 sets of landmarks')
    main(not parser.parse_args().cached)
