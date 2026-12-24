"""Select extra CE-CSL controls without reading any recognition outputs."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import csv
import json
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0,str(HERE.parent/'control049'))
import sample049 as sample


def supplement():
    source = json.loads((ROOT/'.work/control049/metadata.json').read_bytes())
    assert source['sha'] in sample.CE
    info = {r['rfilename']:r for r in source['siblings']}
    previous = sample.cases()
    kept = {r['number'] for r in previous}
    groups = sample.select()
    rows = []
    for kind in ('both','good'):
        per_signer = Counter()
        for r in sorted(groups[kind],key=lambda x:(x['count'],x['number'])):
            if r['number'] in kept or (kind=='good' and per_signer[r['signer']]>=2):
                continue
            per_signer[r['signer']] += 1
            item = info[r['video']]
            assert item['lfs']['size']==item['size']
            rows.append({**r,'size':item['size'],'sha256':item['lfs']['sha256']})
    assert Counter(r['kind'] for r in rows)==dict(both=4,good=19)
    assert len({r['sha256'] for r in rows+previous})==143
    return rows


if __name__=='__main__':
    rows = supplement()
    path = HERE/'extra.csv'
    with path.open('w',encoding='utf8',newline='') as out:
        writer = csv.DictWriter(out,fieldnames=rows[0],lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    print(len(rows),sha256(path.read_bytes()).hexdigest())
