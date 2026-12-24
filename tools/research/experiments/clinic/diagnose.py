"""Trace the 15 preselected windows and verify every decision against greetings.py."""
import argparse
from contextlib import ExitStack
import csv
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import greetings

sys.path.insert(0, str(greetings.HERE.parent/'error_sources'))
import replay


def diagnose(project, archive, dest):
    ref = json.loads(archive.read_text('utf8'))
    assert ref['source'] == greetings.probe.CL
    assert ref['sha256']['windows.csv'] == greetings.probe.digest(greetings.WINDOWS)
    cases = csv.DictReader(greetings.WINDOWS.read_text('utf8').splitlines())
    assert len(ref['items']) == 5 and not dest.exists()
    reports = []
    greetings.cv2.setNumThreads(1)
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)/'trace'
        hashes = replay.build(project,folder)
        assert all(ref['sha256'][key] == digest for key,digest in hashes.items())
        plain = Path(tmp)/'plain'
        assert hashes == replay.build(project,plain,trace=False)
        with ExitStack() as stack:
            workers = [stack.enter_context(subprocess.Popen(
                ['dotnet',f/'bin/Release/net8.0/Replay.dll',f/'SignModel.bytes'],
                stdin=subprocess.PIPE,stdout=subprocess.PIPE,cwd=f)) for f in (folder,plain)]
            for case,item in zip(cases,ref['items'],strict=True):
                assert item['row'] == int(case['row'])
                raw = greetings.probe.get(ref['source']+'video/'+case['file'])
                assert sha256(raw).hexdigest() == item['sha256'] == case['sha256']
                source,windows = greetings.decode(raw,int(case['first']),int(case['last']))
                assert item['source'] == source
                assert list(windows) == ['phone','context','core']
                for key,(metadata,images) in windows.items():
                    expected = item[key]
                    assert all(expected[k] == v for k,v in metadata.items())
                    result, = replay.classify(workers,replay.landmarks(images),verify_trace=True)
                    for field in ('n','good','detected','predict','retry','score'):
                        assert result[field] == expected[field], (item['row'], key, field)
                    reports.append(dict(row=item['row'],window=key,**result))
            for worker in workers:
                worker.stdin.close()
                if worker.wait() != 0:
                    raise subprocess.CalledProcessError(worker.returncode, worker.args)
    data = dict(source=greetings.probe.digest(archive), replay=greetings.probe.digest(Path(replay.__file__)),
                diagnostic=greetings.probe.digest(Path(__file__)), windows=reports)
    with dest.open('x',encoding='utf8',newline='\n') as f:
        json.dump(data,f,ensure_ascii=False,indent=2)
        f.write('\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project',type=Path,required=True)
    parser.add_argument('--archive',type=Path,required=True)
    parser.add_argument('--report',type=Path,required=True)
    args = parser.parse_args()
    diagnose(args.project,args.archive,args.report)
