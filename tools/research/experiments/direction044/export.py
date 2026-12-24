"""Export 0.4.4 on the frozen 1,968 rows and verify that only the specific cue changes."""
from hashlib import sha256
from io import StringIO
import csv,json
from recheck import HERE,ROOT,W,REF,check


def main():
    source=HERE.parent/'sequence042/rows043.csv'
    path=W/'paired043.csv'
    hashes=json.loads((HERE/'paired043.json').read_bytes())
    assert check.digest(source)==REF['results'] and check.digest(path)==hashes['results']
    assert check.digest(ROOT/'unity/Assets/Scripts/SignRecognizer.cs')==hashes['after']
    assert hashes['before']==REF['classifier'] and hashes['folds']==REF['folds']
    assert check.digest(ROOT/'tools/research/Replay.cs')==REF['runtime']
    subset=[r for r in csv.DictReader(path.read_text('utf8').splitlines()) if r['mode'] in check.MODES]
    rows=list(csv.DictReader(source.read_text('utf8').splitlines()))
    assert len(subset)==len(rows)==1968
    for r,new in zip(rows,subset,strict=True):
        assert all(r[k]==new[k] for k in r.keys()&new.keys())
        assert r['detail']==new['before']
        if new['before']!=new['after']:
            assert r['output']=='9001' and not r['detail'] and new['after']=='你好'
            assert r['group'] in ('hello','joined')
            r['detail']=new['after']
    out=StringIO()
    writer=csv.DictWriter(out,fieldnames=list(rows[0]),lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    data=out.getvalue().encode('utf8')
    report=dict(classifier=hashes['after'],runtime=REF['runtime'],folds=REF['folds'],
                results=sha256(data).hexdigest(),counts=check.summary(rows))
    for target,content in [(HERE/'rows044.csv',data),(HERE/'summary044.json',(json.dumps(report,indent=2)+'\n').encode())]:
        if target.exists(): assert target.read_bytes()==content
        else: target.write_bytes(content)
    print('1,968 frozen rows, paired results',report['results'])


if __name__=='__main__':
    main()

