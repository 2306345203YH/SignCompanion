"""Summarize an archived run. Compare only identical inputs, no pooling of controls into recall."""
import argparse
from collections import Counter
import json
from pathlib import Path

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('reports',nargs='+',type=Path)
args=parser.parse_args()
reference=None
for path in args.reports:
    data=json.loads(path.read_text('utf8'))
    inputs=[(r['key'],r['expected'],r.get('sha256')) for r in data['items']]
    protocol=(inputs,data['fps'],data['seconds'],data['size'],data['versions'],
              {k:v for k,v in data['sha256'].items() if k not in ('SignModel.bytes','SignRecognizer.cs','sign_catalog_300.json')})
    if reference is not None and reference!=protocol:
        raise ValueError(f'{path} 的输入文件、测试程序或环境有变化，无法直接对比')
    reference=protocol
    groups={'target':Counter(),'unknown':Counter(),'multiple':Counter()}
    print(path)
    for item in data['items']:
        key=item['key']
        target=item['expected']
        group='target' if target else 'multiple' if key in ('clinic-172','clinic-462') else 'unknown'
        if 'unavailable' in item:
            groups[group]['unavailable']+=1
            print(key,item['unavailable'])
            continue
        row=item['phone']
        outcome='retry' if not row['predict'] else 'correct' if row['match'] else 'incorrect'
        groups[group][outcome]+=1
        print(key,target,row['predict'],outcome,row['detected'],row['n'])
    for name,counts in groups.items():
        if counts: print(name,dict(counts))
