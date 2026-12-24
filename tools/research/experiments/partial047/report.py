"""Summarise changes in user-visible responses on the fixed development replay."""
import csv
from hashlib import sha256
import json

import numpy as np
from paired import HERE, WORK, REF, PEOPLE, NEW, SOURCE, PACKED, POSITIVE, digest


def summarize():
    tables = [np.load(WORK/f'fold{p}.npz') for p in PEOPLE]
    keys,output = [np.concatenate([t[k] for t in tables]) for k in ('keys','outputs')]
    person,mode,group,key,hashes = keys.T
    unique = np.zeros(len(keys),bool)
    unique[np.unique(hashes,return_index=True)[1]] = True
    assert len(keys)==REF['samples'] and unique.sum()==REF['unique']
    assert sha256(''.join(hashes).encode()).hexdigest()==REF['inputs']
    old,new = output.T
    assert (old['partial']==new['partial']).all()
    assert (old['term']==new['term']).all()
    def status(out):
        return np.select([out['result']!=b'----',out['compare'],out['partial'],out['suggestion']!=b'----'],
                         ['direct','compare','partial','single'],default='retry')
    before,after = status(old),status(new)
    top = old['top'].astype('U4')
    same = top=='9001'
    assert (before[same]==after[same]).all()
    up = (before!='direct') & (after=='direct')
    down = (before=='direct') & (after!='direct')
    assert np.array_equal(up|down,before!=after)
    assert not (same & (up|down)).any()
    def count(mask):
        return int(mask.sum())
    def stats(mask):
        def totals(states):
            return {k:count(mask & (states==k)) for k in ('direct','compare','partial','single','retry')}
        return dict(n=count(mask),before=totals(before),after=totals(after),
                    added=count(mask & up),removed=count(mask & down),
                    greetings=count(mask & (old['result']==b'9001')),hello=count(mask & (old['term']==1)),
                    time=count(mask & (old['term']>1)))
    triples = np.isin(mode,['nat3','robust3'])
    context = (mode=='context') & ~np.char.endswith(key,'/fast')
    pending = (group=='r_hello') & (person=='8')
    target = np.isin(group,POSITIVE) & ~pending
    single = np.isin(group,['single','r_single'])
    time = (group=='time') | ((group=='last') & np.isin(key,['1224','3645','1406'])) | ((group=='r_last') & (key=='218'))
    other = ~(target | pending | single | triples | time | context)
    catalog = np.isin(group,['catalog','phrase'])
    controls = triples | context | other
    buckets = dict(hello=target & ~context, adjacent=target & context, adjacent_negative=context & ~target,
                   pending=pending, time=time, singles=single, triples=triples,
                   catalog=catalog, pairs=other & ~catalog, controls=controls,
                   total=unique, other=~(target | pending | triples))
    for g in ['you_other','other_good','separated','first','last','r_first','r_last','order','prefix','suffix',
              'outside_first','outside_last','ambiguous']:
        buckets[g] = (group==g) & controls
    results = {k:stats(v & unique) for k,v in buckets.items()}
    assert sum(results[k]['n'] for k in ('hello','pending','time','singles','controls'))==REF['unique']
    for tag in ('hello','adjacent','adjacent_negative','pending','other','singles','triples','you_other','other_good','separated'):
        ref = REF['stats'][tag]
        item = results[tag]
        assert item['n']==ref['n'] and item['greetings']==ref['greet'] and item['hello']==ref['hello']
        assert item['before']==dict(direct=ref['n']-ref['retry']-ref['compare'],compare=ref['compare'],
            partial=ref['hints'],single=ref['suggestion'],retry=ref['retry']-ref['hints']-ref['suggestion'])
    rows = csv.DictReader((HERE.parent/'robust/training043.csv').read_text('utf8').splitlines())
    robust = {(str(int(r['person'])),r['source']):r['target'] for r in rows}
    def parts(i):
        g,k = group[i],key[i].split('/')[0]
        if g in ('first','r_first','outside_last'):
            k = ('1925' if g=='first' else '005')+'+'+k
        elif g in ('last','r_last','outside_first'):
            k += '+'+('2092' if g=='last' else '020')
        ids = k.split('+')
        if mode[i] in ('robust','robust3','unknown'):
            ids = [robust[person[i],x] for x in ids]
        if context[i]:
            ids = ['5008',*ids] if '/pre' in key[i] else [*ids,'1325']
        return ids
    with (WORK/'changes.csv').open('w',encoding='utf8',newline='') as f:
        writer = csv.writer(f,lineterminator='\n')
        writer.writerow(['person','mode','group','key','sha256','before','after','top','source_ids','matches_part'])
        for i in np.flatnonzero(unique & (up|down)):
            labels = parts(i)
            writer.writerow([*keys[i],before[i],after[i],top[i],'+'.join(labels),int(top[i] in labels)])
    report = dict(source=SOURCE,model=PACKED,previous=REF['source'],runtime=REF['runtime'],
        folds=[digest(NEW/f'fold{p}.bytes') for p in PEOPLE],inputs=REF['inputs'],raw=stats(np.ones(len(keys),bool)),
        changes=digest(WORK/'changes.csv'),stats=results)
    (WORK/'summary.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
    for k in ('total','controls','hello','adjacent','triples','singles'):
        print(k,results[k])


if __name__=='__main__':
    summarize()
