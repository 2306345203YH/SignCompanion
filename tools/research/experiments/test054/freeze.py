"""Reproduce the pre-inference CSL-Lex selection and compare to the locked table."""
from collections import defaultdict
import csv
from hashlib import sha256
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
PREVIOUS = HERE.parent/'transfer050'
ROOT = HERE.parents[3]


def checked(path, expected):
    data = path.read_bytes()
    assert sha256(data).hexdigest() == expected, path
    return data.decode('utf8')


def word(row):
    return re.search("传达:'([^']+)'", row['caption'])[1]


manifest = checked(ROOT/'.work/transfer050/manifest.csv',
                   '93c6ec46847e47af1d41ec5cfb3d19b3a3ed8ae7e4ca7ccfa3c29bc75c7c1539')
dictionary = checked(ROOT/'.work/standard041/cnsl_bench.json',
                     '5ac137d41af740172ff3bbeeeb37190c6246f64f009de6986f8e521246f864d0')
labels = checked(HERE.parents[1]/'labels.txt',
                 '3c415089a3cc18b0fcda48e598879ba0d39065967f6ef78ddefa59392feb8d73')
gloss = {str(row['index']).zfill(4): row['gloss'] for row in json.loads(dictionary)}
aliases = defaultdict(list)
assert len(labels.split()) == 237 and labels.split()[-1] == '9001'
for action in labels.split()[:-1]:
    for term in re.split('[（）、]', re.sub('[①②③④➊➋➌➍]', '', gloss[action])):
        if term:
            aliases[term].append(action)

previous = {str(json.loads(line)['key']) for line in (PREVIOUS/'paired050.jsonl').read_bytes().splitlines()[1:]}
previous.update(row['key'] for row in csv.DictReader((PREVIOUS/'cases.csv').read_text('utf8').splitlines()))
source = list(csv.DictReader(manifest.splitlines()))
old = {row['sha256'] for row in source if Path(row['video']).stem in previous}
new = [row for row in source if Path(row['video']).stem not in previous and word(row) in aliases]
assert len(source) == 9617 and len(old) == 262 and len(new) == len({r['sha256'] for r in new}) == 42
assert [Path(r['video']).stem for r in new if r['sha256'] in old] == ['354124']
table = checked(HERE/'cases.csv', 'e810582d797840a89cbd6809409bc5c137662f730ed990339a3d21c2ddd7b466')
for r, actual in zip((r for r in new if r['sha256'] not in old), csv.DictReader(table.splitlines()), strict=True):
    action, = aliases[word(r)]
    ref = ROOT/'unity/Assets/CSL'/(action+'.mp4')
    assert actual == dict(key=Path(r['video']).stem, label=word(r), action=action, gloss=gloss[action],
                          split=r['split'], sha256=r['sha256'], reference=sha256(ref.read_bytes()).hexdigest())
print('41 clips verified against source, dictionary and prior selections')
