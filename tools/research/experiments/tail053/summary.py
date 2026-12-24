"""Audit local suggestions separately from direct answers in paired replays."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import csv
import json
import numpy as np
from windows import BEFORE, AFTER, MODEL, TEST, WORK, HERE, ROOT


def records(name):
    return list(map(json.loads,(HERE/name).read_bytes().splitlines()))


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def compare():
    ref=json.loads((HERE.parent/'motion052/summary.json').read_bytes())
    assert ref['source']==BEFORE and ref['model']==MODEL
    assert digest(ROOT/'unity/Assets/Scripts/SignRecognizer.cs')==AFTER
    assert digest(ROOT/'unity/Assets/Resources/SignModel.bytes')==MODEL
    rows=[]
    result={}
    for suite,name,people in [('motion','motion',range(1,9)),('word','development',range(1,9)),('word','held',[9,10])]:
        inputs=[]
        counts=Counter()
        for p in people:
            path=f'{suite}-{p}.npz'
            old=np.load(WORK/'cross052'/path)
            new=np.load(WORK/'cross053'/path)
            keys,out,flags=new['keys'],new['outputs'],new['kind']
            assert np.array_equal(keys,old['keys'])
            assert np.array_equal(out[:,0],old['outputs'][:,1])
            assert np.array_equal(out[:,0],out[:,1]) and np.array_equal(flags%4,old['kind'])
            inputs.extend(keys[:,4])
            for i in np.flatnonzero(flags>=4):
                item=keys[i].tolist()
                target=[None,'0109','0198','2498'][flags[i]//4]
                assert out[i,1]['result']==b'----' and not out[i,1]['compare']
                rows.append([name,*item,target])
                counts[target]+=1
        frozen=ref['inputs'] if suite=='motion' else ref[name]['inputs']
        assert sha256(''.join(inputs).encode()).hexdigest()==frozen
        result[name]=dict(n=len(inputs),different_primary=0,local=counts,inputs=frozen)
    assert sum(x['n'] for x in result.values())==47581
    with (HERE/'partial.csv').open('w',newline='',encoding='utf8') as f:
        w=csv.writer(f)
        w.writerow(['suite','person','mode','group','target','sha256','word'])
        w.writerows(rows)
    return result


def test():
    head,*rows=records('windows.jsonl')
    assert head==dict(before=BEFORE,after=AFTER,model=MODEL)
    cases=list(csv.DictReader((TEST/'cases.csv').read_text('utf8').splitlines()))
    tail=[r for r in rows if r['kind']=='tail']
    assert len(tail)==80 and len(rows)==444
    by_term={}
    for row,r in zip(cases,tail,strict=True):
        assert (row['row'],row['group'],row['action'])==(r['key'],r['group'],r['target'])
        assert r['n']==44 and r['good']>=8
        name=row['term'] if r['group']=='target' else 'control'
        stats=by_term.setdefault(name,Counter())
        stats['n']+=1
        if r['predict']:stats['direct_'+r['predict']]+=1
        if r['word']:stats['local_'+r['word']]+=1
        if r['Suggestion']:stats['suggestion_'+r['Suggestion']]+=1
    result=dict(tail=by_term)
    for kind in ('word','sentence'):
        dev=[r for r in rows if r['kind']==kind and r['group']=='match']
        assert len(dev)==26
        result[kind]=dict(matched=sum(r['word']==r['target']for r in dev),wrong=sum(bool(r['word'])and r['word']!=r['target']for r in dev),
                          direct=sum(bool(r['predict'])for r in dev))
    external=[r for r in rows if r['kind']=='external']
    assert len(external)==296 and not any(r.get('word') for r in external)
    assert sum(r['group']=='known' and r.get('predict')==r['target'] for r in external)==33
    return result


if __name__=='__main__':
    data=dict(before=BEFORE,after=AFTER,model=MODEL,catalog=digest(ROOT/'content/sign_catalog_300.json'),**test(),frames=compare())
    g=WORK/'tail053/greet'/AFTER/'paired.jsonl'
    reference=HERE.parent/'greetings051/paired051.jsonl'
    events=[]
    orig=reference.read_bytes().splitlines()
    cur=g.read_bytes().splitlines()
    assert len(orig)==len(cur)==451 and json.loads(cur[0])['after']['SignRecognizer.cs']==AFTER
    for old,new in zip(map(json.loads,orig[1:]),map(json.loads,cur[1:]),strict=True):
        if old!=new:
            assert new['after']['retry']=='仅识别到相似片段，请对照示范'
            assert old==dict(new,after=dict(new['after'],retry=old['after']['retry']))
            events.append(new)
    data['greetings']=dict(reference=digest(reference),current=digest(g),count=450,changed=events)
    data['checksums']={file:digest(HERE/file) for file in ('windows.jsonl','partial.csv','scenes.json','pixels.json')}
    (HERE/'summary.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n','utf8')
    print(data['frames'],data['tail'],len(events))
