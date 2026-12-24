from collections import defaultdict, Counter
from hashlib import sha256
import csv
import io
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
LABELS = {
    'dev': 'c4802e5c2f1c46ffc0c12b4c74d52d0f42dfd450dbacef4ccc1f9f889c680776',
    'test': '4a517b05b276caca58742f3c5249eedeb2e2537c8bfb5dc654e7230cf3e7cf82',
    'train': '0b17fbf12805430a43fa6c6a6972b8d5f0cee23232ea4b458cdc660d4d9fbbb7',
}
TF = 'https://raw.githubusercontent.com/woshisad159/TFNet/ee7cb6a253a711e8f3699a1e8e0943179268060c/data/CE-CSL/'
CE = 'https://huggingface.co/datasets/freshlittlelemon/CE-CSL/resolve/46756d780b2360923642c09ac036b5d4969c1b4f/'


def metadata():
    for split, digest in LABELS.items():
        path = ROOT/'.work/fresh048'/(split+'.csv')
        if not path.exists():
            import requests
            response = requests.get(TF+path.name, timeout=(10, 60))
            response.raise_for_status()
            data = response.content
        else:
            data = path.read_bytes()
        assert sha256(data).hexdigest() == digest
        for row in csv.DictReader(io.StringIO(data.decode('utf-8-sig'))):
            yield row


def select():
    groups = defaultdict(list)
    for row in metadata():
        number, signer = row['Number'], row['Translator']
        split = number.split('-')[0]
        gloss = row['Gloss']
        labels = [re.sub(r'(?<=\D)\d+$', '', x) for x in gloss.split('/') if re.search(r'\w', x)]
        if not 2 <= len(labels) <= 6 or re.search('您好|你好|你们好|早上好|早安|大家好|晚上好|下午好|晚安|问候|欢迎|打招呼|招呼|问好|身体好|你还好|家人好|见到你|好久不见|好吗|好啊|新年好|早晨好|早上|下午|晚上|早晨', ''.join(labels)+' '+row['Chinese Sentences']):
            continue
        you = bool({'你', '您', '你们'} & set(labels))
        good = '好' in labels
        if not (you or good):
            continue
        kind = 'both' if you and good else ('you' if you else 'good')
        video = f'video/{split}/{signer}/{number}.mp4'
        groups[kind].append(dict(number=number, signer=signer, kind=kind, count=len(labels), video=video,
                                 gloss_sha256=sha256(gloss.encode()).hexdigest()))
    return groups


def chosen():
    groups = select()
    result = []
    for kind in ('both', 'you', 'good'):
        counts = Counter()
        items = []
        for row in sorted(groups[kind], key=lambda r: (r['count'], r['number'])):
            items.append((counts[row['signer']], row['count'], row['number'], row))
            counts[row['signer']] += 1
        result.extend(x[-1] for x in sorted(items)[:40])
    return result


INPUTS = HERE/'inputs.csv'
LOCK = 'bf18f0e5cfbd9f04418180f976c267d8742eda84efebaf9e994ffbcc0402d6e5'


def cases():
    data = INPUTS.read_bytes()
    assert sha256(data).hexdigest() == LOCK
    rows = list(csv.DictReader(io.StringIO(data.decode('utf8'))))
    old = json.loads((HERE.parent/'external/final_037.json').read_bytes())['items']
    prior = list(csv.DictReader((HERE.parent/'fresh048/windows.csv').read_text('utf8').splitlines()))
    assert len(rows) == len({r['sha256'] for r in rows}) == len({r['video'] for r in rows}) == 120
    assert not {r['sha256'] for r in prior+old} & {r['sha256'] for r in rows}
    assert not {r['video'] for r in prior} & {r['video'] for r in rows}
    assert Counter(r['kind'] for r in rows) == dict(both=40, you=40, good=40)
    for row, expected in zip(rows, chosen(), strict=True):
        assert all(row[k] == str(v) for k,v in expected.items())
    return rows


if __name__ == '__main__':
    print(len(cases()), 'fixed inputs', LOCK)
