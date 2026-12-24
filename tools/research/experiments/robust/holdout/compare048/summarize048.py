"""Aggregate old and new answers. Keep source videos and repeated synthetic pairs separate."""
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def states(rows):
    result = dict(n=len(rows))
    for v in ('v047','v048'):
        counts = Counter(r[v] for r in rows)
        detail = Counter(r[v+'_term'] for r in rows if r[v+'_term'])
        result[v] = dict(outputs=dict(counts),terms=dict(detail))
    return result


def summarize():
    ref = json.loads((HERE.parent/'summary047.json').read_bytes())
    changes = []
    data = {}
    def load(name):
        key = name+'048.csv'
        path = HERE/key
        data[key] = sha256(path.read_bytes()).hexdigest()
        with path.open(encoding='utf8') as f:
            rows = list(csv.DictReader(f))
        for r in rows:
            if any(r['v047'+k]!=r['v048'+k] for k in ('','_ids','_term')):
                changes.append([name,r['person'],r['group'],r['pair'] if name=='greetings' else r['id'],r['key'] if name=='greetings' else '',r['source'],r['v047'],r['v047_term'],r['v048'],r['v048_term']])
        return rows
    old,new,pairs = map(load,('results','fresh','greetings'))
    for split,people in [('validation',('11','12')),('test',('13',)),('total',('11','12','13'))]:
        result = {}
        for g in ('known_expanded','outside_clean','homonym','same','outside','th','ix','ixth','neutral'):
            rows = [r for r in old+new if r['person'] in people and
                    (r['group']==g or (g=='known_expanded' and r['group'] in ('known','added')) or
                     ('stratum' in r and r['stratum']==g))]
            result[g] = states(rows)
            if split!='total' and g in ref[split]:
                assert result[g]['v047']['outputs']==ref[split][g]['v047']['outputs']
        data[split] = result
    data['pairs'] = {}
    for g in [*ref['pairs'],'contrast','all']:
        rows = [r for r in pairs if g=='all' or r['group']==g or (g=='contrast' and r['group']!='hello')]
        unique = {r['source']:r for r in rows}
        assert all(unique[r['source']][k]==r[k] for k in rows[0] if k.startswith('v0') for r in rows)
        rec = dict(raw=states(rows),unique=states(list(unique.values())))
        if g in ref['pairs']:
            assert all(rec[k]['v047']==ref['pairs'][g][k]['v047'] for k in ('raw','unique'))
        data['pairs'][g] = rec
    with (HERE/'changes048.csv').open('w',encoding='utf8',newline='') as f:
        w = csv.writer(f,lineterminator='\n')
        w.writerow(['set','person','group','id_or_pair','key','source','v047','v047_term','v048','v048_term'])
        w.writerows(changes)
    data['changes'] = len(changes)
    (HERE/'summary048.json').write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n',encoding='utf8',newline='\n')
    print('Changes',len(changes))


if __name__=='__main__':
    summarize()
