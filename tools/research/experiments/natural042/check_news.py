"""Verify the frozen protocol and decisions without downloading CSL-News or opening clips."""
from collections import Counter
from hashlib import sha256
from math import ceil
import csv
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent


def rows(name):
    with (HERE/name).open(encoding='utf8') as f:
        return {r['row']:r for r in csv.DictReader(f)}


def check(report):
    first, *results = map(json.loads, report.read_text('utf8').splitlines())
    for name in ['protocol.md','index.csv','observations.csv','context.csv','followup.csv','probe_news.py','fetch.py']:
        assert sha256((HERE/name).read_bytes()).hexdigest() == first['sources'][name], name
    assert len(first['projects']) == 2 and first['projects'][0] != first['projects'][1]
    baseline = json.loads((HERE.parent/'error_sources/results041.jsonl').read_text('utf8').splitlines()[0])
    assert first['versions'] == baseline['versions'] and first['projects'][0] == baseline['projects'][-1]
    assert first['projects'][1] == dict(first['projects'][0], **{
        'SignRecognizer.cs':'b1b87ec009f3786e34da569cbefda428a47996599db9fcc368d2180fa4156869'})
    short = rows('index.csv')
    notes = rows('observations.csv')
    ctx,extra = rows('context.csv'),rows('followup.csv')
    assert [len(x) for x in (short,notes,ctx,extra)] == [108,48,25,20]
    assert len({r['sha256'] for r in (short | ctx | extra).values()}) == 153
    assert set(notes) == {n for n,r in short.items() if r['text'] not in ('好。','谢谢。')}
    records = {}
    for n,r in short.items():
        grade = notes[n]['grade'] if n in notes else 'control'
        label = '你好或您好' if r['text'] in ('你好。','您好。') else (r['text'] if grade=='control' else '其他问候')
        records[n] = ('short',label,grade,r | notes[n] if n in notes else r)
    for group,table in [('context',ctx),('followup',extra)]:
        print(group,'visual',Counter(r['grade'] for r in table.values()))
        for n,r in table.items():
            if r['grade'] != 'unclear':
                records[n] = (group,group+'-'+r['grade'],r['grade'],r)
    assert len(results) == len(records) == 120
    decisions = {}
    for (n,(group,label,grade,src)),result in zip(records.items(),results):
        assert (result['row'],result['group'],result['grade'],result['sha256']) == (n,group,grade,src['sha256'])
        key = 'phone' if group=='short' else 'context'
        assert ('core' in result) == (grade in ('pair','side'))
        for field in ([key,'core'] if 'core' in result else [key]):
            a,b = result[field]
            assert 'GreetingTerm' not in a
            assert b['GreetingTerm'] in (None,'你好','早上好','下午好','晚上好')
            if b['GreetingTerm'] is not None:
                assert b['predict'] == '9001'
            assert all(a[k] == b[k] for k in ('n','good','detected'))
            assert 0 <= a['detected'] <= a['good'] <= a['n'] <= 44
            if field == 'core':
                assert a['n'] == ceil((int(src['last'])-int(src['first'])+1)*12/30)
            if field == 'context':
                assert a['n'] == 44
            for v in a,b:
                assert not (v['predict'] and v['Comparison'])
                if v['good'] < 8:
                    assert v['predict'] is None and not v['Comparison']
            k = label if field!= 'core' else 'core-'+grade
            decisions.setdefault(k,[]).append((a,b))
            if 'core' in result:
                print(n,grade,field,a['n'],a['good'],a['detected'],a['predict'],b['predict'],b['GreetingTerm'],b['Comparison'])
    for label,items in decisions.items():
        print(label,len(items),end=' ')
        for group in zip(*items):
            print(Counter('direct-'+v['predict'] if v['predict'] else ('compare' if v['Comparison'] else 'retry') for v in group),end=' ')
        print('terms',Counter(b['GreetingTerm'] for a,b in items if b['predict']=='9001'))
    print('decisions',sum(map(len,decisions.values())))


if __name__ == '__main__':
    report = Path(sys.argv[1]) if len(sys.argv)>1 else HERE/'results042.jsonl'
    if len(sys.argv) == 1:
        assert sha256(report.read_bytes()).hexdigest() == '5e8c85062ab5d502b4b3a7dcf0d1f0f0c815c512bec7969666ca87ff3e8feefa'
    check(report)

