from collections import Counter
from pathlib import Path
import csv
import json
import struct

from windows import HERE, WORK, build, sha256, TemporaryDirectory


def main():
    import sys
    sys.path.insert(0,str(HERE.parent/'decision050'))
    from multi import groups
    manifest=list(csv.DictReader((HERE.parent/'motion052/multi.csv').read_text('utf8').splitlines()))
    assert len(manifest)==1860
    events=[]
    with TemporaryDirectory(dir=WORK) as d,build(Path(d)) as worker:
        for i,((group,k,data),ref) in enumerate(zip(groups(),manifest,strict=True)):
            assert sha256(data).hexdigest()==ref['source']
            worker.stdin.write(struct.pack('<i',len(data)//1048)+data)
            worker.stdin.flush()
            out=json.loads(worker.stdout.readline())
            if out.get('word'):
                events.append(dict(index=i,**ref,**out))
        worker.stdin.close()
        assert worker.wait()==0
    print('partial words', Counter((r['group'],r['target'],r['word'])for r in events))
    report=dict(inputs=len(manifest),reference=sha256((HERE.parent/'motion052/multi.csv').read_bytes()).hexdigest(),
                changes=events)
    (HERE/'scenes.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n','utf8')


if __name__=='__main__':
    main()
