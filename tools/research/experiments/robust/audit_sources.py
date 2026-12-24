"""Audit the designated CSL-Robust development files. No video is fetched or extracted."""
import argparse
from base64 import b64decode
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import csv
import hashlib
from io import BytesIO
import json
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
DOI = '10.6084/m9.figshare.34992793.v1'
ORCID = 'https://orcid.org/0000-0001-8064-8226'
GROUP = 'CSL-Robust-T'
FILES = [f'{i:02d}.zip' for i in range(1, 9)]
ROOT_URL = 'https://ndownloader.figshare.com/files/'


def check_file(path, row):
    assert path.stat().st_size == int(row['bytes']), path
    with path.open('rb') as stream:
        sha256 = hashlib.sha256()
        md5 = hashlib.md5()
        while chunk := stream.read(1 << 20):
            sha256.update(chunk)
            md5.update(chunk)
    assert sha256.hexdigest() == row['sha256'] and md5.hexdigest() == row['md5'], path


def sources():
    with (HERE/'sources.csv').open(encoding='utf8') as f:
        rows = list(csv.DictReader(f))
    assert [r['name'] for r in rows] == ['mapping.csv', *FILES, 'make_loso_manifest.py']
    assert [r['folder'] for r in rows] == ['', *([GROUP] * 8), 'Code/Validation/STGCN']
    assert all(r['url'] == ROOT_URL + r['file_id'] for r in rows)
    check_file(HERE/'mapping.csv', rows[0])
    with (HERE/'mapping.csv').open(encoding='utf8') as f:
        labels = list(csv.DictReader(f))
    assert [r['#id'] for r in labels] == [f'{k:03d}' for k in range(1000)]
    assert len({r['label_zh'] for r in labels}) == 1000
    assert labels[976] == {'#id': '976', 'label_zh': '加油', 'label_en': 'cheer on'}
    return rows


def publisher(rows):
    import requests
    with requests.Session() as session:
        session.mount('https://', requests.adapters.HTTPAdapter(max_retries=3))

        def get(url):
            response = session.get(url, timeout=(12, 45))
            response.raise_for_status()
            return response.json()

        ref = get('https://api.datacite.org/dois/' + DOI)['data']['attributes']
        record = get('https://api.figshare.com/v2/articles/34992793/versions/1')
        assert ref['doi'] == record['doi'] == DOI
        assert ref['url'] == record['url_public_html']
        assert ref['publisher'] == 'figshare' and ref['version'] == '1'
        assert ref['creators'][0]['nameIdentifiers'][0]['nameIdentifier'] == ORCID
        assert ref['rightsList'][0]['rightsIdentifier'] == 'cc-by-4.0'
        xml = ElementTree.fromstring(b64decode(ref['xml']))
        assert xml.findtext('{*}identifier').lower() == DOI
        rights = xml.find('{*}rightsList/{*}rights')
        assert rights.text == 'CC BY 4.0'
        assert rights.get('rightsURI') == 'https://creativecommons.org/licenses/by/4.0/'
        assert record['is_public'] and not record['is_embargoed'] and not record['download_disabled']
        assert record['license']['name'] in (None, 'CC BY 4.0'), record['license']
        for r in rows:
            item, = [v for v in record['files'] if str(v['id']) == r['file_id']]
            assert record['folder_structure'][r['file_id']] == r['folder']
            assert item['name'] == r['name'] and item['download_url'] == r['url']
            assert str(item['size']) == r['bytes'] and item['computed_md5'] == r['md5']
        print('Verified publisher XML, DOI, folder, file IDs, sizes and MD5 metadata.')


def inspect_video(raw, counts):
    import av
    with av.open(BytesIO(raw)) as container:
        stream, = container.streams.video
        stream.thread_count = 1
        assert stream.width == stream.height == 512 and 24 <= stream.average_rate <= 30
        counts['non30'] += stream.average_rate != 30
        counts[stream.codec_context.name] += 1
        counts['dated'] += 'creation_time' in container.metadata or 'creation_time' in stream.metadata
        previous, n = None, 0
        for frame in container.decode(video=0):
            assert frame.width == frame.height == 512
            assert frame.pts is not None and (previous is None or previous < frame.pts)
            previous = frame.pts
            n += 1
        assert n == stream.frames and n > 0
        counts['frames'] += n


def inspect_archive(root, row, decode):
    path = root/row['name']
    check_file(path, row)
    videos, counts = set(), Counter()
    with ZipFile(path) as archive:
        names = sorted(x.filename for x in archive.infolist() if not x.is_dir())
        assert names == [f'{path.stem}/{i:03d}.mp4' for i in range(1000)], path
        for name in names:
            raw = archive.read(name)
            videos.add(hashlib.sha256(raw).hexdigest())
            if decode:
                inspect_video(raw, counts)
    print(path.name, len(names), 'verified', flush=True)
    return videos, counts


def archives(root, rows, decode):
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(lambda r: inspect_archive(root, r, decode), rows[1:-1]))
    seen = set().union(*(videos for videos, _ in results))
    assert len(seen) == 8000
    if decode:
        total = sum((counts for _, counts in results), Counter())
        assert total == Counter(non30=900, h264=5673, hevc=2327, frames=740381), total
        print(dict(total))


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--publisher', action='store_true', help='Check the publisher metadata online.')
    cli.add_argument('--archives', type=Path, help='Directory containing 01.zip through 08.zip.')
    cli.add_argument('--decode', action='store_true', help='Use PyAV to verify all frames and timestamps.')
    args = cli.parse_args()
    if args.decode and not args.archives:
        cli.error('--decode requires --archives')
    files = sources()
    print('Verified 1000 labels and the development file list.')
    if args.publisher:
        publisher(files)
    if args.archives:
        archives(args.archives, files, args.decode)
