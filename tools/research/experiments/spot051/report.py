"""Check unchanged decisions, plus the new clinic/context suggestion."""
from collections import Counter
import json
from pathlib import Path

import numpy as np
from compare051 import DATA, HERE, ROOT, REF, SOURCE, CODE, digest
from experiments.decision050.report import stats


def paired_windows():
    def load(path):
        return [json.loads(line) for line in path.read_text('utf8').splitlines()]
    old, *before = load(HERE.parent/'transfer050/paired050.jsonl')
    new, *after = load(ROOT/'.work/spot051/ext51b.jsonl')
    assert old['after']['SignRecognizer.cs']==REF['source']
    assert new['after']=={**old['after'], 'SignRecognizer.cs':SOURCE}
    assert len(before)==len(after)==296
    changes=[]
    for x,y in zip(before,after,strict=True):
        assert x=={**y,'after':x['after']}
        if x!=y:
            changes.append({**y,'before':x['after']})
            assert y['after']=={**x['after'],'PartialGreeting':True,'retry':'片段可能是「你好」'}
    assert [(r['group'],r['key']) for r in changes]==[('clinic/context',497)]
    return dict(groups=Counter(r['group'] for r in before),changes=changes)


if __name__=='__main__':
    assert digest(ROOT/CODE)==SOURCE
    result=dict(source=SOURCE,previous=REF['source'],model=REF['model'],external=paired_windows())
    for name,kind,people in [('raw','motion',range(1,9)),('development','word',range(1,9)),('held','word',[9,10])]:
        packs=[np.load(DATA/f'{kind}-{i}.npz') for i in people]
        outputs=np.concatenate([p['outputs'] for p in packs])
        keys=np.concatenate([p['keys'] for p in packs])
        assert not any(p['kind'].any() for p in packs)
        assert np.array_equal(outputs[:,0],outputs[:,1])
        counts=stats(outputs)
        assert counts['after']==REF[name]['after'] and counts['n']==REF[name]['n']
        result[name]=counts
        if name=='raw':
            first=np.unique(keys[:,4],return_index=True)[1]
            assert len(first)==38454
            result['unique_motion']=stats(outputs[first])
            assert result['unique_motion']['after']==REF['motion']['total']['after']
    multi=json.loads((HERE/'multi.json').read_bytes())
    assert multi['builds']['051']['SignRecognizer.cs']==SOURCE
    assert multi['counts']==dict(previous=636,pairs=972,new=252) and not multi['changes']
    assert digest(HERE/'multi.csv')==multi['detail']
    result['scenes']=multi['counts']
    px=json.loads((HERE/'pixels.json').read_bytes())
    assert px['after']==SOURCE and px['before']==REF['source'] and px['model']==REF['model']
    assert digest(HERE/'pixel_changes.csv')==px['changes']
    assert len(px['modes'])==4 and all(m['050']==m['051'] for m in px['modes'].values())
    assert len((HERE/'pixel_changes.csv').read_text('utf8').splitlines())==1
    result['camera_modes']=list(px['modes'])
    (HERE/'summary.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n','utf8')
    print('Verified',sum(result[k]['n'] for k in ('raw','development','held')),'paired inputs')
