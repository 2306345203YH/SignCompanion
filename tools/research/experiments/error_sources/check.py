"""Validate diagnostics against the archived 0.3.7 inputs, counting all retries in the denominator."""
from collections import Counter
import csv
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
from statistics import mean
import sys

HERE = Path(__file__).resolve().parent
LABELS = {r['动作编号']: r['中文词条'] for r in csv.DictReader(
    (HERE.parents[1]/'逐词复测.csv').read_text('utf-8-sig').splitlines())}
GROUPS = ['external/final_037.json', 'cross_sources/final037.json', 'cross_sources/extended037.json']
LEGACY_REPLAY = '5585640c1d0c12f026d7ddfbe521aa5eeb8e3f9f7038beefa1cf01845cd8af80'
THUMB_REPLAY = '4a4485e888d03a3be321a6a7b65175ce7dc2d2939ae73be7ba6ecb42f6790283'
REPLAY_041 = '3a9c162a076ebd969cf6d3de3df49ba51c3c7e6c01a7f6b0b715600642bebe33'
REPLAY_042 = 'ef37e509ef56ac80608d45066bad93db9af2a8e462b727501ed5c4a61cce1329'
REPLAY_043 = '8e25a7a8373e29e6b731fcdd192dfcd204bb30f5b1f5acaaada3bd76ea52adda'
REPLAY_044 = '4abdf5d0bf701f532e76c8a6345656d74a0b89dcba6ec3eedc853e313ae36994'
GREETINGS = {'1925':'你好', '1224':'早上好', '3645':'下午好', '1406':'晚上好'}


def segments(part):
    left, right = part['left'],part['right']
    for side,labels in ((left,set(GREETINGS)),(right,{'2092'})):
        if side is None: continue
        assert side['id'] in labels and side['other'] in LABELS.keys()-labels-{'9001'}
        assert isfinite(side['score']) and isfinite(side['rival'])
        assert (side['next'] is None) == (side is right)
        if side is left: assert isfinite(side['next']) and side['next'] <= side['score']
    return left,right


def check_parts(result, expected, extended=False, can_compare=False):
    trace = result['Trace']
    part = trace['parts']
    first,mid,last = (part[k] for k in ('first','mid','last'))
    assert 0 <= first < last < result['good'] and mid == first+(last-first+1)//2
    assert trace['raisedThumb'] == bool(part['thumbFrames'])
    assert all(mid <= i <= last for i in part['thumbFrames'])
    eligible = trace['top'][0]=='9001' and trace['raisedThumb'] and (
        not expected or expected==['joint'])
    supported = False
    if extended:
        score = result['HelloScore']
        called = eligible and trace['handFrames']>=3 and (trace['joint']>=.25 or not can_compare)
        assert (score is not None) == called
        if called:
            assert isfinite(score)
            supported = score >= .30
    reviewed = eligible and (trace['joint']>=.25 or supported)
    assert result['Reviewed'] is reviewed
    left,right = segments(part)
    if not reviewed or left is None or right is None:
        if reviewed and expected: expected.append('parts')
        if extended: assert result['NewCut'] is None
        assert result['GreetingTerm'] is None
        return
    term = GREETINGS[left['id']]
    a,b = left['score'],right['score']
    x,y = max(left['rival'],left['next']),right['rival']
    conflict = any(s['rival']>=.28 and s['rival']-s['score']>=.12 for s in (left,right))
    usual = not expected or (trace['joint']>=.25 and term=='你好' and min(a,b)>=.15 and min(a-.5*x,b-.5*y)>=.05)
    hello = supported and (usual or not can_compare) and term=='你好' and a>left['next'] and (
        min(a,b)>=.10 and min(a-.5*x,b-.5*y)>=.03)
    clear_left,clear_right = a>=.21 and a-x>=.10, b>=.21 and b-y>=.10
    specific = hello or clear_left and clear_right
    if conflict or not (usual or hello): expected.append('parts')
    else: expected.clear()
    if extended:
        cut = result['NewCut']
        refine = not expected and not hello and term=='你好' and clear_left!=clear_right
        assert (cut is not None) == refine
        if refine:
            assert cut['cut'] == mid + (1 if clear_left else -1)
            l,r = segments(cut)
            specific = (l is not None and r is not None and l['id']=='1925' and
                        min(l['score'],r['score'])>=.21 and l['score']-max(l['next'],l['rival'])>=.10 and
                        r['score']-r['rival']>=.10)
    assert result['GreetingTerm'] == (term if specific and not expected else None)


def score(key, truth, result, counts, thumb_gate=False, split=False, extended=False):
    trace = result['Trace']
    gates = trace['failed']
    answer = result['predict']
    pair = result['Comparison']
    assert bool(gates) == (answer is None) == bool(result['retry'])
    assert result['good'] >= 8 and result['good'] <= result['n']
    assert ('raisedThumb' in trace) == thumb_gate, key
    if thumb_gate:
        assert type(trace['raisedThumb']) is bool, key
    assert ('Reviewed' in result) == ('GreetingTerm' in result) == split
    assert ('HelloScore' in result) == ('NewCut' in result) == extended
    if gates == ['feature']:
        if extended: assert result['HelloScore'] is result['NewCut'] is None
        assert 'top' not in trace and not pair and not result['score']
        if split: assert result['GreetingTerm'] is None and result['Reviewed'] is False
        top = []
    else:
        top = trace['top']
        assert len(top) == len(set(top)) == 3 and set(top) <= LABELS.keys()
        assert 0 < trace['handFrames'] <= result['detected']
        assert answer is None or answer == top[0]
        assert 0 <= result['score'] <= 1 and trace['nearest'] >= 0 and trace['gap'] >= 0
        if 0 < result['score'] < 1:
            assert abs(trace['joint']*2 - trace['gap'] - result['score']) < 1e-6
        expected = [name for name, failed in (
            ('hand', trace['handFrames'] < 2), ('distance', trace['nearest'] > 55),
            ('score', result['score'] < .21), ('gap', trace['gap'] < .07),
            ('joint', trace['joint'] < .32)) if failed]
        if thumb_gate and not expected and top[0] == '9001' and not trace['raisedThumb']:
            expected.append('thumb')
        can_compare = False
        assert ('rank' in trace) == extended
        if extended:
            a,b,c = trace['rank']
            assert all(map(isfinite,(a,b,c))) and a >= b >= c
            assert abs(max(0,min(1,a))-result['score']) < 1e-6
            assert abs(a-b-trace['gap']) < 1e-6 and trace['joint']==a-.5*b
            can_compare = b>=.15 and a+b-c>=.41
            if not expected and top[0]!='9001' and trace['joint']<.36 and b>=.20 and b>=2*c:
                expected.append('guard')
        if split: check_parts(result,expected,extended,can_compare)
        assert gates == expected, key
        if extended:
            eligible = bool(gates) and (set(gates) <= {'gap','joint','guard'} or gates==['joint','parts'])
            assert pair == (top[:2] if can_compare and eligible else []), key
        else:
            assert not pair or (pair == top[:2] and (set(gates) <= {'gap','joint'} and gates or
                               split and gates == ['joint','parts']))
    assert bool(pair) == (result['retry'] == '尚未确认，可对照下方示范或重试')
    counts['total'] += 1
    counts['correct' if truth and truth == answer else 'wrong' if answer else 'retry'] += 1
    counts['pair'] += bool(pair)
    counts['pair_hit'] += truth in pair
    counts['top1'] += truth in top[:1]
    counts['top3'] += truth in top
    counts['top1_retry'] += truth in top[:1] and not answer
    counts['distance_only'] += gates == ['distance']
    counts['joint_only'] += gates == ['joint']
    counts['joint_only_hit'] += gates == ['joint'] and truth in top[:1]
    counts.update(gates)


def by_action(rows, archive, index):
    # Same vocabulary and equal weight per action despite different performance counts.
    assert sha256(archive.read_bytes()).hexdigest() == (
        'c7dac12fb4fc4470f3484bf9f92d0184a181dddbc8b06888e3f734192caff292',
        'ba9a99c1191ac912527373138c439d00d5f23b18349fd1f5fc405eefcf1697af',
        '3462eb51191079dbab9cd151ac20ad4feacecb138e9eabfeafddefbc95605e0f',
        'ac30f1f2aa437adeacef3e3e7bad3beaefe1a361cb9ca65e53cdde28a2ffd723',
        '51848d54c0b17c7019f84bed4c2631922b5f4ba736f3e390e86499a8496d2c3a',
        '45d960f1c04de7a40ac8566eafc5eff2b3c810391a4ca0a5847e253b474c2c27',
        '93b757aa4bbc1effc70dcea57281fc108f509f836bc4a23ed7b4007fcf1431ab',
        '93b757aa4bbc1effc70dcea57281fc108f509f836bc4a23ed7b4007fcf1431ab',
        '480398a9cadd38e941b15caf8dc5e500b5e2fe481c304a5200ea3a3e7474163c')[index]
    keys = {r['expected'] for r in rows} - {None,'9001'}
    assert len(keys) == 149
    external, same = [], []
    for r in rows:
        if r['expected'] not in keys: continue
        result = r['outputs'][index]
        ranked = [] if result['Trace']['failed'] == ['feature'] else result['Trace']['top']
        external.append((r['expected'],ranked,result['predict']))
    for r in csv.DictReader(archive.read_text('utf-8-sig').splitlines()):
        if r['kind']=='isolated' and r['reference'] in keys:
            same.append((r['reference'],[r['top1'],r['top2'],r['top3']],r['prediction']))
    assert all(sum(s[0]==k for s in same) == 2 for k in keys)
    for name,data in [('same',same),('external',external)]:
        hits = {k:[] for k in keys}
        for k,top,answer in data:
            hits[k].append((k in top[:1],k in top,k==answer,bool(answer) and k!=answer,not answer))
        rates = [tuple(map(mean,zip(*examples))) for examples in hits.values()]
        print(name,len(data),len(keys),'macro %',dict(zip(
            ['top1','top3','correct','wrong','retry'],[round(100*mean(x),2) for x in zip(*rates)])))


def check(path):
    header,*rows = map(json.loads, path.read_text('utf8').splitlines())
    for project in header['projects']:
        assert set(project) == {'SignRecognizer.cs','SignModel.bytes','sign_catalog_300.json'}
        assert all(len(bytes.fromhex(digest)) == 32 for digest in project.values())
    current = sha256((HERE/'replay.py').read_bytes()).hexdigest()
    assert 1 <= len(header['projects']) <= 9
    archived_replays = [LEGACY_REPLAY]*3+[THUMB_REPLAY,REPLAY_041,REPLAY_042,REPLAY_043,REPLAY_044,current]
    assert header['replay'] in (current,archived_replays[len(header['projects'])-1])
    if len(header['projects']) >= 7:
        assert header['projects'][5]['SignRecognizer.cs'] == header['projects'][6]['SignRecognizer.cs']
    if len(header['projects']) >= 8:
        assert header['projects'][6]['SignModel.bytes'] == header['projects'][7]['SignModel.bytes']
        assert header['projects'][7]['SignRecognizer.cs'] == 'a2df4aaf0522ddc7126acbda9fa263d63720b464203dda5da10f92a7c7997a01'
        assert header['projects'][7]['sign_catalog_300.json'] == '53b0e2670b613a35f97c57f9293fe12592651533f81d98ab563aee786ee283ec'
    if len(header['projects']) == 9:
        assert header['projects'][8] == {
            'SignRecognizer.cs':'93e15bd15ac8d986ce9e98403eab69fd3f136f29b91b4405a7f914e7d0c89a93','SignModel.bytes':'5a13c8fba369684e388bf40d84da80d93da15d2d36c322d7a164411a8b79e0f4',
            'sign_catalog_300.json':'b38348d85af513f8f3e5194efb7a467476394cf0745c143cdf7bde6008034935'}
    expected = []
    for group in GROUPS:
        raw = (HERE.parent/group).read_bytes()
        assert header['sources'][group] == sha256(raw).hexdigest()
        source = json.loads(raw)
        assert all(v == source['sha256'][name] for name,v in header['projects'][0].items())
        if 'versions' in source: assert source['versions'] == header['versions']
        expected.extend((group,r) for r in source['items'])
    assert len(rows) == len(expected) == len({r['sha256'] for r in rows}) == 255
    previous = ['a54d3b0673c91e980136f1d1648761dcb26635f57ca00f67bd7d8e9f7daa9241',
                '94192d2370252ef5a8d7179b192eae8d6c0b21dd84fc415a20a9928ab29abe49',
                'd643025f180260959eb5a08984a1580661f4751793ffde2770dc6ce7ef48dbcd',
                'e09b841225d60eea91311f3d4a4fbfba8f9bee843fa7bc0516d9a3a2d9e2bc6c',
                '3411f85334c78e5f0bcec2a9ff81353b04aa5d9149d3e72ce320d6e7742b9d64',
                '1c2c041e012c98104e1c7ad13e74ca230d301f0fed8ac99cdd09473d5bac756e',
                'b088dd553572ba03bc1a358511ccb52235e6cc1756d072f24f259f4d7bcd3df9',
                'c2c44362e470b4b68d70c9a595e2a2b5db934c67bbd84ab1a9f48bf4b1633258']
    for n in range(1,len(header['projects'])):
        baseline = (HERE/f'results{36+n:03d}.jsonl').read_bytes()
        assert sha256(baseline).hexdigest() == previous[n-1]
        first,*initial = map(json.loads,baseline.splitlines())
        assert first == dict(header,projects=header['projects'][:n],replay=archived_replays[n-1])
        for ref,row in zip(initial,rows,strict=True):
            assert ref == dict(row,outputs=row['outputs'][:n]),row['key']
    for row in rows:
        traces = [output['Trace'] for output in row['outputs']]
        if len(traces) >= 6:
            before,after = row['outputs'][4:6]
            assert before['score'] == after['score']
            assert all(traces[4][k] == traces[5][k] for k in traces[4] if k != 'failed')
            if not after['Reviewed']:
                assert all(before[k]==after[k] for k in ['predict','retry','Comparison'])
        if len(traces) >= 7:
            # 0.4.3 reuses the 0.4.2 feature extractor on the same samples.
            before,after = traces[5:7]
            assert before['raisedThumb'] == after['raisedThumb']
            if 'parts' in before:
                assert before['handFrames'] == after['handFrames']
                for k in ('first','mid','last','thumbFrames'):
                    assert before['parts'][k] == after['parts'][k], row['key']
        if len(traces) >= 8:
            # The shifted cut in 0.4.4 only refines a direct greeting. This
            # frozen set contains no 0.4.3 direct greeting to refine.
            before,after = row['outputs'][6:8]
            assert before['predict'] != '9001' and after == before, row['key']
        if 'handFrames' not in traces[0]:
            assert all(t['failed'] == ['feature'] for t in traces),row['key']
            continue
        if len(traces) >= 2:
            assert traces[0]['handFrames'] == traces[1]['handFrames'],row['key']
        # 0.3.9 accepts a wider wrist-height range on the same detected hands.
        if len(traces) >= 3:
            assert traces[2]['handFrames'] >= traces[1]['handFrames'],row['key']
        if len(traces) >= 4:
            assert traces[3]['handFrames'] == traces[2]['handFrames'],row['key']
    for i,model in enumerate(header['projects']):
        scores = {}
        for row,(group,reference) in zip(rows,expected,strict=True):
            assert row['source'] == group
            for name in ['key','expected','sha256']: assert row[name] == reference[name]
            truth = row['expected']
            assert truth is None or truth in LABELS
            assert len(row['outputs']) == len(header['projects'])
            result = row['outputs'][i]
            for name in ['n','good','detected','predict','score','retry']:
                if i == 0 or name in ['n','good','detected']:
                    assert result[name] == reference['phone'][name], row['key']
            score(row['key'],truth,result,scores.setdefault((group,bool(truth)),Counter()),
                  thumb_gate=i>=3,split=i>=5,extended=i>=8)
        print(model['SignModel.bytes'])
        for key,counts in scores.items(): print(key,dict(counts))
        for is_known in [True,False]:
            counts = sum((v for (_,k),v in scores.items() if k == is_known),Counter())
            print('known' if is_known else 'controls',dict(counts))
        if i == 0:
            assert [scores[group,True]['total'] for group in GROUPS] == [11,12,161]
            assert [scores[group,False]['total'] for group in GROUPS] == [7,4,60]
    return header,rows


def changes(rows):
    for row in rows:
        before,after = row['outputs'][-2:]
        fields = ['predict','Comparison','retry']
        if 'GreetingTerm' in before: fields.append('GreetingTerm')
        if any(before[k]!=after[k] for k in fields):
            print(row['key'],row['expected'],[tuple(v[k] for k in fields) for v in [before,after]])


if __name__ == '__main__':
    if len(sys.argv)>3: raise SystemExit('check.py [report.jsonl [evaluation.csv]]')
    header,rows = check(Path(sys.argv[1]) if len(sys.argv) >= 2 else HERE/'results037.jsonl')
    if len(header['projects']) >= 2: changes(rows)
    if len(sys.argv) == 3:
        by_action(rows,Path(sys.argv[2]),len(header['projects'])-1)
