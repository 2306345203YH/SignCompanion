from collections import Counter
from pathlib import Path
import csv
import json
import struct

from windows import BEFORE, AFTER, NEW, MODEL, HERE, WORK, build, sha256, TemporaryDirectory


def main():
    import sys
    sys.path.insert(0,str(HERE.parent/'decision050'))
    from multi import groups
    manifest=list(csv.DictReader((HERE.parent/'motion052/multi.csv').read_text('utf8').splitlines()))
    assert len(manifest)==1860
    events=[]
    counts=Counter()
    with TemporaryDirectory(dir=WORK) as d,build(Path(d)) as worker:
        for i,((group,k,data),ref) in enumerate(zip(groups(),manifest,strict=True)):
            assert sha256(data).hexdigest()==ref['source']
            worker.stdin.write(struct.pack('<i',len(data)//1048)+data)
            worker.stdin.flush()
            out=json.loads(worker.stdout.readline())
            a,b=out.get('before'),out.get('predict')
            if out.get('insufficient'):
                assert ref['after']=='retry'
            counts[group,a==k,a is not None,b==k,b is not None]+=1
            if a!=b or out.get('word'):
                events.append(dict(index=i,group=group,target=k,hash=ref['source'],**out))
        worker.stdin.close()
        assert worker.wait()==0
    print(counts,flush=True)
    report=dict(before=BEFORE,after=AFTER,previous_model=MODEL,model=NEW,inputs=len(manifest),reference=sha256((HERE.parent/'motion052/multi.csv').read_bytes()).hexdigest(),
                counts=[[*key,value]for key,value in sorted(counts.items())],changes=events)
    (HERE/'scenes.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n','utf8')


if __name__=='__main__':
    main()
