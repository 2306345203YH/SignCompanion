"""Run or summarize the 450 natural and non-greeting windows already defined for 0.5.1."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from windows import AFTER, BEFORE, MODEL, NEW, HERE, ROOT, WORK


def compare():
    previous=WORK/'tail053/greet'/BEFORE/'paired.jsonl'
    current=WORK/'verify054/greet'/AFTER/'paired.jsonl'
    baseline=json.loads((HERE.parent/'tail053/summary.json').read_bytes())
    assert sha256(previous.read_bytes()).hexdigest()==baseline['greetings']['current']
    def read(path,source,model):
        head,*data=map(json.loads,path.read_bytes().splitlines())
        assert head['after']['SignRecognizer.cs']==source
        assert head['after']['SignModel.bytes']==model
        assert len(data)==450
        return data
    old=read(previous,BEFORE,MODEL)
    new=read(current,AFTER,NEW)
    changes=[]
    for i,(a,b) in enumerate(zip(old,new,strict=True)):
        assert dict(a,after=b['after'])==b
        if a['after']!=b['after']:
            changes.append(dict(index=i,old=a['after'],new=b['after']))
    result=dict(before=BEFORE,after=AFTER,model=NEW,previous=baseline['greetings']['current'],
                current=sha256(current.read_bytes()).hexdigest(),count=len(new),changes=changes)
    for name,items in [('phone',[r for r in new if r.get('window')=='phone' and r['side']=='right']),
                       ('controls',[r for r in new if 'number' in r])]:
        result[name]=dict(n=len(items),direct=sum(r['after']['predict'] is not None for r in items),
                          partial=sum(r['after']['PartialGreeting'] for r in items))
    (HERE/'greetings.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n','utf8')
    print(result)


if __name__=='__main__':
    if '--summary-only' not in sys.argv:
        sys.path.insert(0,str(HERE.parent/'greetings051'))
        import paired051 as run
        run.WORK=WORK/'verify054/greet'
        run.WORK.mkdir(parents=True,exist_ok=True)
        inputs=run.collect()
        assert run.cv.digest(ROOT/'unity/Assets/Scripts/SignRecognizer.cs')==AFTER
        # Keep the archived baseline fixed when supplying the current weights.
        run.compare(inputs,AFTER,model=NEW,catalog=run.cv.digest(ROOT/'content/sign_catalog_300.json'))
    compare()
