"""Match held-out 0.4.6 sign IDs across sources. No training or threshold changes."""
from collections import Counter
import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE.parents[1]
ROBUST = HERE.parent / 'robust/holdout'


def rows(path):
    with path.open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream))


def main():
    paired = [json.loads(line) for line in (HERE.parent / 'error_sources/paired046.jsonl').read_text('utf8').splitlines()]
    model = paired[0]['after']
    summary = json.loads((ROBUST / 'summary046.json').read_bytes())['builds']['v046']
    evaluation = json.loads((DATA / 'evaluation_046.json').read_bytes())
    assert model['SignRecognizer.cs'] == summary['SignRecognizer.cs'] == evaluation['classifier_sha256']
    assert model['SignModel.bytes'] == summary['SignModel.bytes'] == evaluation['model_sha256']
    words = {r['动作编号']: r for r in rows(DATA / '逐词复测_046.csv') if r['动作编号'] != '9001'}
    senses = json.loads((DATA.parents[1] / 'content/senses.json').read_bytes())['records']
    for sense in senses:
        row = words[sense['recognition_id']]
        assert sense['term'] not in row['中文词条'].split(' / ')
        row['中文词条'] += ' / ' + sense['term']
    national = [r for r in rows(DATA / 'evaluation_046.csv') if r['kind'] == 'isolated']
    robust = [r for r in rows(ROBUST / 'results046.csv') if r['group'] in ('known', 'added')]
    external = [r for r in paired[1:] if not r['source'].startswith('clinic/') and r['expected'] in words]
    assert (len(words), len(national), len(robust), len(external)) == (236, 472, 375, 182)
    assert len({r['sha256'] for r in robust + external}) == len(robust) + len(external)
    output = []
    counts = Counter()
    for key, row in words.items():
        n = [r for r in national if r['reference'] == key]
        r = [s for s in robust if s['recognition_id'] == key]
        e = [s for s in external if s['expected'] == key]
        assert {s['subject'] for s in n} == {'9','10'} and len(n) == 2
        assert not r or (len(r) == 3 and {s['person'] for s in r} == {'11','12','13'})
        sources = [[s['prediction'] for s in n],
                   [s['v046_ids'] if s['v046'] in ('correct','wrong') else None for s in r],
                   [s['after']['predict'] for s in e]]
        data = {'动作编号': key, '词条': row['中文词条']}
        for source, guesses in zip(('同库', '多场景', '外部'), sources, strict=True):
            right = guesses.count(key)
            wrong = sum(bool(g) and g != key for g in guesses)
            data[source + '次数'] = len(guesses)
            data[source + '命中'] = right if guesses else ''
            data[source + '误答'] = wrong if guesses else ''
            data[source + '未确认'] = len(guesses) - right - wrong if guesses else ''
        assert data['同库命中'] == int(row['正确次数']) and data['同库误答'] == int(row['误答次数'])
        data['外部片号'] = ' / '.join(str(s['key']) for s in e)
        if not (r and e):
            tag = '未覆盖三组'
        elif all(g == key for batch in sources for g in batch):
            tag = '全部命中'
        elif not any(key in batch for batch in sources):
            tag = '均未命中'
        else:
            tag = '部分命中'
        data['三组结果'] = tag
        output.append(data)
        counts[tag] += 1
    assert counts == {'未覆盖三组':143, '全部命中':4, '均未命中':9, '部分命中':80}
    with (HERE / '跨来源逐词复测_046.csv').open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=output[0].keys())
        writer.writeheader()
        writer.writerows(output)
    for source in ('同库', '多场景', '外部'):
        print(source, [sum(r[source + k] for r in output if r['三组结果'] != '未覆盖三组')
                       for k in ('次数','命中','误答','未确认')])
    for tag in ('全部命中','均未命中'):
        print(tag, [r['词条'] for r in output if r['三组结果'] == tag])


if __name__ == '__main__':
    main()
