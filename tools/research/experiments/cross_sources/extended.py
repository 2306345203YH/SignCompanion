"""Predefined CSL-Lex transfer check, excluding the pilot. No video or landmark files."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import csv
import hashlib
import io
import json
import re
import shutil
import subprocess
import time

import requests

import probe
from probe import cv


def read(fetch, *args):
    for delay in (1, 3, 6):
        try:
            return fetch(*args)
        except (requests.RequestException, ValueError):
            time.sleep(delay)
    return fetch(*args)


def select(manifest, words):
    pilot = {i for i, _, _ in probe.CASES}
    positives, controls, excluded = {}, {}, set()
    table = read(probe.read_file, manifest['csl-lex/metadata/manifest.csv']).decode('utf8')
    for row in csv.DictReader(io.StringIO(table)):
        key = int(Path(row['video']).stem)
        digest = row['sha256']
        if key in pilot:
            excluded.add(digest)
            continue
        label = row['caption'].split("传达:'")[-1].split("'")[0]
        if label in words:
            if words[label]:
                if digest in positives and positives[digest][1] != words[label]:
                    excluded.add(digest)
                positives.setdefault(digest, (key, words[label], row))
            else:
                excluded.add(digest)
        elif re.fullmatch('[一-鿿]{2,4}', label):
            controls.setdefault(digest, (key, None, row))
    # Rank by the original file hash before looking at frames or model decisions.
    return ([item for digest, item in positives.items() if digest not in excluded] +
            [controls[digest] for digest in sorted(controls.keys()-positives.keys()-excluded)[:60]])


def run(folder, report):
    catalog = json.loads((folder/'sign_catalog_300.json').read_text('utf8'))['records']
    words = {item['term']: item['recognition_id'] for item in catalog}
    manifest = read(probe.directory)
    cases = select(manifest, words)
    print(len(cases), 'videos', len({k for _, k, _ in cases if k}), 'actions', flush=True)
    assert len({r['sha256'] for _, _, r in cases}) == len(cases)
    def measure(case):
        key, expected, row = case
        data = read(probe.read_file, manifest['csl-lex/'+row['video']])
        assert hashlib.sha256(data).hexdigest() == row['sha256']
        source, windows = cv.decode(data)
        result = cv.measure(windows['phone'], folder)
        return dict(key=key, expected=expected, sha256=row['sha256'],
                    source=source, split=row['split'], phone=result)
    cv.cv2.setNumThreads(1)
    with ThreadPoolExecutor(8) as pool:
        for i, item in enumerate(pool.map(measure, cases)):
            report['items'].append(item)
            print(i+1, item['key'], item['expected'], item['phone']['predict'], flush=True)
    results = report['items']
    known = [r for r in results if r['expected']]
    correct = sum(r['expected'] == r['phone']['predict'] for r in known)
    wrong = sum(bool(r['phone']['predict']) for r in known)-correct
    report['summary'] = dict(known=len(known), correct=correct, wrong=wrong,
                             retry=len(known)-correct-wrong, controls=len(results)-len(known),
                             false_accept=sum(bool(r['phone']['predict']) for r in results if not r['expected']))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path, required=True)
    path = parser.parse_args().report
    if path.exists():
        raise FileExistsError(path)
    assets = cv.ROOT/'unity/Assets'
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        paths = [assets/'Scripts/SignRecognizer.cs', assets/'Resources/SignModel.bytes',
                 assets/'StreamingAssets/catalog/sign_catalog_300.json', cv.HERE/'Replay.cs']
        for src in paths:
            shutil.copy(src, folder)
        (folder/'Replay.csproj').write_text('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup>'
            '<OutputType>Exe</OutputType><TargetFramework>net8.0</TargetFramework></PropertyGroup></Project>')
        subprocess.run(['dotnet', 'build', '-c', 'Release', '--nologo'], cwd=folder, check=True)
        paths.extend([cv.MODEL, cv.POSE_MODEL, Path(cv.__file__), Path(probe.__file__),
                      cv.HERE.parents[1]/'extract_hands.py', Path(__file__)])
        report = dict(version=probe.VERSION, fps=cv.FPS, seconds=cv.WINDOW, size=[480, 640],
                      sha256={p.name: cv.digest(p) for p in paths}, items=[])
        run(folder, report)
        print(report['summary'])
        with path.open('x', encoding='utf8') as out:
            json.dump(report, out, ensure_ascii=False, indent=2)
            out.write('\n')


if __name__ == '__main__':
    main()
