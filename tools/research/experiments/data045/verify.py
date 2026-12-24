"""Verify 09–10 metadata offline. --archives also inspects the local T archives."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import csv
from hashlib import file_digest, sha256
import json
from pathlib import Path
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
EXP = HERE.parent
WORK = HERE.parents[3]/'.work'
R = EXP/'robust'
sys.path.insert(0, str(R))
from audit_sources import ORCID, check_file, inspect_video, publisher, sources


def read(p):
    with p.open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))


def validate():
    base = sources()
    for file, digest in [
        (HERE/'archives.csv', 'a29694eebb76fd31aa2526536222d255c9f6534c44e14b66bd9297ea7f4236c0'),
        (HERE/'candidates.csv', 'f96f4d6ce3d13f5b474227499ac8ced6d48f6ece0d34b3b47ee9e07289f557f3'),
        (R/'training043.csv', 'b4dc10a1048b949ea9c14c3a67f459739c527caed09855ed89f238236be15a67'),
        (R/'holdout/results044.csv', '2cfdfb3bd0e1bb3733d7ae14d4282d9b1af44413fb7408340304edfab76e4f79'),
        (EXP/'error_sources/results044.jsonl', 'c2c44362e470b4b68d70c9a595e2a2b5db934c67bbd84ab1a9f48bf4b1633258'),
        (EXP/'clinic/clinic044.json', 'e34b8fda9f015ed1f0788cb40023bbe0b77876f51f299b80b02baf0a13405880'),
        (EXP/'natural042/results042.jsonl', '5e8c85062ab5d502b4b3a7dcf0d1f0f0c815c512bec7969666ca87ff3e8feefa')]:
        assert sha256(file.read_bytes()).hexdigest() == digest, file
    added = read(HERE/'archives.csv')
    holdout = read(R/'holdout/archives.csv')
    original = base[1:-1] + added + holdout
    assert [r['name'] for r in original] == [f'{i:02}.zip' for i in range(1,14)]
    assert all(r['folder'] == 'CSL-Robust-T' for r in original)
    assert [r['file_id'] for r in added] == ['71379346','71379322']
    labels = {r['#id']:r['label_zh'] for r in read(R/'mapping.csv')}
    old = read(R/'training043.csv')
    codes = {r['source']:r['target'] for r in old}
    assert len(old) == 1696 and len(codes) == 212 and '976' not in codes
    assert codes['060'] == 'outside' and codes['404'] == '5648'
    assert {r['person'] for r in old} == {f'{i:02}' for i in range(1,9)}
    assert all(codes[r['source']] == r['target'] for r in old)
    rows = read(HERE/'candidates.csv')
    assert len(rows) == len({r['sha256'] for r in rows}) == 424
    for person in ('09','10'):
        group = [r for r in rows if r['person'] == person]
        assert [r['source'] for r in group] == sorted(codes)
        assert Counter(r['group'] for r in group) == Counter(known=125,outside=86,homonym=1)
        for r in group:
            k = r['source']
            assert r['path'] == f'{person}/{k}.mp4'
            assert r['label_zh'] == labels[k] and r['candidate'] == codes[k]
            assert r['group'] == ('homonym' if k == '060' else 'outside' if codes[k] == 'outside' else 'known')
    held = read(R/'holdout/results044.csv')
    assert {r['person'] for r in held} == {'11','12','13'}
    assert len(held) == 636 and set(codes) == {r['id'] for r in held}
    assert all(r['label_zh'] == labels[r['id']] for r in held)
    external = json.loads((EXP/'clinic/clinic044.json').read_bytes())['items']
    for name in ('error_sources/results044.jsonl','natural042/results042.jsonl'):
        external.extend(map(json.loads, (EXP/name).read_text('utf8').splitlines()[1:]))
    assert len(external) == 380
    assert len({r['sha256'] for r in rows + held + external}) == 424 + 636 + 380
    print('424 candidate files, 636 held out, 380 external. No shared SHA-256.')
    return base, added, holdout, rows, held, external


def inspect(archive, wanted, decode):
    name = archive['name']
    person = int(name[:2])
    root = 'corpus040/robust' if person < 9 else 'data045/robust' if person <= 10 else 'hold040'
    path = WORK/root/name
    if person <= 10:
        check_file(path, archive)
    else:
        assert path.stat().st_size == int(archive['bytes'])
        with path.open('rb') as f:
            assert file_digest(f, 'md5').hexdigest() == archive['md5']
    digests, counts = {}, Counter()
    with ZipFile(path) as z:
        names = [f.filename for f in z.infolist() if not f.is_dir()]
        assert sorted(names) == [f'{person:02}/{k:03}.mp4' for k in range(1000)]
        for member in names:
            raw = z.read(member)
            digests[member] = sha256(raw).hexdigest()
            if member in wanted:
                entry = wanted[member]
                assert len(raw) == int(entry['bytes'])
                assert f'{z.getinfo(member).CRC:08x}' == entry['crc32']
                if decode:
                    before = counts['frames']
                    inspect_video(raw, counts)
                    assert counts['frames']-before == int(entry['frames'])
    return digests, counts


def compare_dp(rows):
    # These are JPEG sequences from a separate corpus. Compare metadata only.
    meta = json.loads((WORK/'data045/dp_doi.json').read_bytes())['data']['attributes']
    assert meta['doi'] == '10.6084/m9.figshare.27261843.v3'
    assert meta['creators'][0]['nameIdentifiers'][0]['nameIdentifier'] == ORCID
    targets = {r['candidate'] for r in rows if r['group'] == 'known'}
    assert len(targets) == 125
    lengths = {}
    for who in range(1,11):
        for code in targets:
            with ZipFile(WORK/'csl'/str(who)/(code+'.zip')) as z:
                images = [e.filename for e in z.infolist() if not e.is_dir()]
                assert images and all(i.endswith('.jpg') for i in images)
                lengths[who,code] = len(images)
    for r in rows:
        if r['group'] != 'known': continue
        assert all(lengths[who,r['candidate']] != int(r['frames']) for who in range(1,11))
    print('1250 same-label DP sequences checked. Different frame counts do not establish signer independence.')


def archives(base, added, holdout, rows, held, external, decode):
    compare_dp(rows)
    check_file(WORK/'corpus040/meta/loso-source.txt', base[-1])
    root = WORK/'corpus040/robust'
    assert sha256((root/'index.csv').read_bytes()).hexdigest() == 'db93aa8ecd48755ea5cb93a0918a4d2b239066edb0a34fa773fe6b2ba930d18f'
    expected = {r['path']:r['sha256'] for r in read(root/'index.csv') + rows}
    expected.update({r['person']+'/'+r['id']+'.mp4':r['sha256'] for r in held})
    assert len(expected) == 8000 + 424 + 636
    wanted = {r['path']:r for r in rows}
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(lambda x: inspect(x, wanted, decode), base[1:-1] + added + holdout))
    files = {p:s for group,_ in results for p,s in group.items()}
    assert all(files[p] == h for p,h in expected.items())
    assert len(files) == 13000 and len(set(files.values())) == 12999
    assert files['13/033.mp4'] == files['13/045.mp4'] == '5ac1ddc0df924f32bed79772bd5b47103dd868fe2707083527700972cee918b9'
    assert not {'13/033.mp4','13/045.mp4'} & set(expected)
    assert not set(files.values()) & {r['sha256'] for r in external}
    print('13 T archives verified. The only duplicate is 13/033 and 13/045, outside the 212 labels.')
    if decode:
        counts = sum((c for _,c in results), Counter())
        assert counts == Counter(h264=163,hevc=261,non30=214,frames=35132), counts
        print('Verified all 35132 candidate frames at 512 x 512 with increasing timestamps.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--publisher', action='store_true')
    parser.add_argument('--archives', action='store_true')
    parser.add_argument('--decode', action='store_true')
    args = parser.parse_args()
    if args.decode and not args.archives:
        parser.error('--decode requires --archives')
    audit = validate()
    if args.publisher:
        publisher(audit[0] + audit[1] + audit[2])
    if args.archives:
        archives(*audit, args.decode)
