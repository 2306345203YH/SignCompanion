"""Replay matched external clips through unmodified Unity C# and verify the frozen decisions."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
WORK = ROOT/'.work/transfer050'
SNAPSHOT = ROOT/'.work/before_050'
ARCHIVE = HERE.parent/'error_sources/paired049.jsonl'
PREVIOUS = 'd7a193d500a7bb0c00d6245a0afd0878e64956670251b8a759ad52d093985fb1'
CASES = '866e63ee36adc9a8eb4dfbe52f71e5289b5a3725844dd88dbdced6456144de9d'
INPUTS = {'original': '08af9d0a70ac2cf32591b8befc4eb31a493aca26f3c0e49a6b47c204203b4d13',
          'fresh': '8c6cb4cb07ac9d352ae2076951a94040357f74c69f89e8707f9ee1ac85f897be'}
LABELS = {'train': '0b17fbf12805430a43fa6c6a6972b8d5f0cee23232ea4b458cdc660d4d9fbbb7',
          'dev': 'c4802e5c2f1c46ffc0c12b4c74d52d0f42dfd450dbacef4ccc1f9f889c680776',
          'test': '4a517b05b276caca58742f3c5249eedeb2e2537c8bfb5dc654e7230cf3e7cf82'}
ASSETS = ('Scripts/SignRecognizer.cs','Resources/SignModel.bytes','StreamingAssets/catalog/sign_catalog_300.json')


def checked(data, expected):
    if sha256(data).hexdigest() != expected:
        raise ValueError(f'SHA-256 mismatch, expected {expected}')
    return data


def table(data):
    return csv.DictReader(io.StringIO(data.decode('utf-8-sig')))


def records():
    header,*old = map(json.loads,checked(ARCHIVE.read_bytes(),PREVIOUS).splitlines())
    assert len(old) == 270
    for row in old:
        row['before'] = row.pop('after')
        row['group'] = row['source'] if row['source'].startswith('clinic/') else 'known' if row['expected'] else 'controls'
    cases = list(table(checked((HERE/'cases.csv').read_bytes(),CASES)))
    assert len({r['sha256'] for r in cases}) == len(cases) == 28
    assert not {r['sha256'] for r in old} & {r['sha256'] for r in cases}
    fresh = [dict(source='CSL-Lex' if r['key'].isdigit() else 'CE-CSL',key=r['key'],
                  sha256=r['sha256'],group=r['group'],expected=r['action']) for r in cases if r['group'] != 'exclude']
    return header['after'],old,fresh


def check_selection(base, old, directory):
    assets = SNAPSHOT/'unity/Assets'
    words = defaultdict(set)
    for name,digest in [('sign_catalog_300.json','76bf66bb5dd6376e113cd1144fb0bbb5cd8f9041b2ff643885d7f6410abeb8db'),
                        ('senses.json','4f1a8e23aec0dca76f52ebe21ec587630473e9602f80f7e908039d655c21738c')]:
        data = checked((assets/'StreamingAssets/catalog'/name).read_bytes(),digest)
        for x in json.loads(data)['records']:
            if x['recognition_id']:
                for key in ('term','gloss'):
                    words[x[key]].add(x['recognition_id'])
    previous = {r['sha256'] for r in old}
    candidates = []
    manifest = base.read(base.probe.read_file,directory['csl-lex/metadata/manifest.csv'])
    for r in table(checked(manifest,'93c6ec46847e47af1d41ec5cfb3d19b3a3ed8ae7e4ca7ccfa3c29bc75c7c1539')):
        term = r['caption'].split("传达:'")[-1].split("'")[0]
        if r['sha256'] not in previous and len(words[term]) == 1:
            candidates.append((Path(r['video']).stem,term,r['split'],r['sha256']))
    for split,digest in LABELS.items():
        data = base.read(base.cv.get,base.cv.CE+f'label/{split}.csv')
        for r in table(checked(data,digest)):
            term = r['Gloss'].rstrip('/。！？.!?，,')
            key = r['Translator']+r['Number'].split('-')[1]
            if len(words[term]) == 1 and not any(i['key'] == key and split == 'train' for i in old):
                candidates.append((key,term,split,None))
    for r,(key,label,split,digest) in zip(table((HERE/'cases.csv').read_bytes()),candidates,strict=True):
        assert (key,label,split) == (r['key'],r['label'],r['split'])
        assert {r['action']} == words[label]
        assert digest is None or r['sha256'] == digest
        checked((assets/'CSL'/(r['action']+'.mp4')).read_bytes(),r['reference'])


def new_inputs(base, old, fresh):
    directory = base.read(base.probe.directory)
    check_selection(base,old,directory)
    def extract(row):
        key = row['key']
        if key.isdigit():
            data = base.read(base.probe.read_file,directory[f'csl-lex/videos/{key}.mp4'])
        else:
            data = base.read(base.cv.get,base.cv.CE+f'video/train/{key[0]}/train-{key[1:]}.mp4')
        _,windows = base.cv.decode(checked(data,row['sha256']))
        return base.replay.landmarks(windows['phone'])
    with ThreadPoolExecutor(6) as pool:
        yield from pool.map(extract,fresh)


def samples(name, stream, cache):
    folder = WORK/'input'
    index = folder/(name+'.sha256')
    if cache:
        hashes = checked(index.read_bytes(),INPUTS[name])
        for i in range(0,len(hashes),32):
            digest = hashes[i:i+32].hex()
            yield checked((folder/digest).read_bytes(),digest)
    else:
        folder.mkdir(exist_ok=True,parents=True)
        hashes = bytearray()
        for data in stream:
            digest = sha256(data)
            hashes.extend(digest.digest())
            (folder/digest.hexdigest()).write_bytes(data)
            yield data
        index.write_bytes(checked(hashes,INPUTS[name]))

def run(path, project, cache, original):
    sys.path.insert(0,str(ARCHIVE.parent))
    import paired046 as base
    import paired049 as previous
    before,old,fresh = records()
    assert before == previous.FROZEN
    base.cv.cv2.setNumThreads(1)
    _,_,clinic = previous.records()
    def hashes():
        return {Path(p).name:base.cv.digest(project/'unity/Assets'/p) for p in ASSETS}
    after = hashes()
    streams = {'original':(old,base.inputs(list(base.replay.cases()),clinic))}
    if not original:
        streams['fresh'] = (fresh,new_inputs(base,old,fresh))
    WORK.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=WORK) as tmp, \
            base.build(SNAPSHOT,Path(tmp)/'old',before,True) as a, \
            base.build(project,Path(tmp)/'new',after,True) as b, path.open('x',encoding='utf8',newline='\n') as out:
        print(json.dumps(dict(before=before,after=after,archive=PREVIOUS,cases=CASES)),file=out)
        for name,(rows,stream) in streams.items():
            for row,data in zip(rows,samples(name,stream,cache),strict=True):
                for version,result in zip(('before','after'),base.replay.classify([a,b],data),strict=True):
                    decision = dict(**result['decision'],top=result['top'])
                    if version in row:
                        assert decision == row[version],row['key']
                    row[version] = decision
                print(json.dumps(row,ensure_ascii=False,allow_nan=False),file=out)
        for worker in (a,b):
            worker.stdin.close()
            assert worker.wait() == 0
    assert hashes() == after


def check(path,original):
    before,old,fresh = records()
    data = path.read_bytes()
    if path.resolve() == HERE/'paired050.jsonl':
        checked(data,'1dd7431cc1406ac7c77e4f3cb91266415f1a7c119d60ef920ba82093c640e06a')
    meta,*results = map(json.loads,data.splitlines())
    assert meta == dict(before=before,after=meta['after'],archive=PREVIOUS,cases=CASES)
    if not original:
        archive = json.dumps([r['before'] for r in results[len(old):]],sort_keys=True)
        checked(archive.encode(),'d42cfc846ae940edfa165e52a53fe763e6c5788e64853efcf4296df65de93809')
    counts = defaultdict(Counter)
    for row,ref in zip(results,old if original else old+fresh,strict=True):
        if 'before' not in ref:
            ref['before'] = row['before']
        assert row == dict(ref,after=row['after'])
        target = ref['expected']
        for version in ('before','after'):
            d = row[version]
            assert all(d[k] == row['before'][k] for k in ('n','good','detected'))
            answer = d['predict']
            assert (answer is None) == bool(d['retry'])
            assert sum(bool(d[k]) for k in ('predict','Comparison','Suggestion','PartialGreeting')) <= 1
            counts[ref['group'],version].update(
                total=1,correct=int(target is not None and answer==target),
                wrong=int(answer is not None and answer!=target),retry=int(answer is None),
                top1=int(target in d['top'][:1]),top3=int(target in d['top']),
                pair=int(bool(d['Comparison'])),pair_hit=int(target in d['Comparison']),
                single=int(bool(d['Suggestion'])),single_hit=int(target is not None and d['Suggestion']==target),
                partial=int(d['PartialGreeting']),frames=d['n'])
        if row['before']['predict'] != row['after']['predict']:
            print(ref['group'],ref['key'],target,row['before']['predict'],'->',row['after']['predict'])
    for k,c in counts.items():
        print(*k,dict(c))
    print('SHA256',sha256(path.read_bytes()).hexdigest())


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('report',type=Path)
    parser.add_argument('--run',type=Path,help='Root of the Unity project to compare with the frozen 049 snapshot')
    parser.add_argument('--cache',action='store_true',help='Reuse checksummed inputs under .work/transfer050')
    parser.add_argument('--original',action='store_true',help='Run the original 270 windows only')
    args = parser.parse_args()
    if args.run:
        run(args.report,args.run.resolve(),args.cache,args.original)
    check(args.report,args.original)

