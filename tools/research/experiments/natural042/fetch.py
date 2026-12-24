"""Inspect only the protocol samples from CSL-News. No clips are written."""
import csv
from functools import lru_cache
import hashlib
import io
import json
from pathlib import Path
import struct
import time
import zlib

import av
import requests

HERE=Path(__file__).resolve().parent
WORK=HERE.parents[3]/'.work/sources042'
REPO='ZechengLi19/CSL-News'
REVISION='3a0601210333fe760efd09b5d9e2ae5f341ce339'
BASE='https://huggingface.co'
RESOLVE=f'{BASE}/datasets/{REPO}/resolve/{REVISION}/'
TEXTS={'你好。':30,'您好。':13,'你们好。':1,'大家好。':3,'下午好。':1,'好。':30,'谢谢。':30}


def labels():
    path=WORK/'csl-news.csv'
    if not path.is_file():
        r=requests.get(RESOLVE+'data/train/CSL_News_Labels.csv',timeout=120)
        r.raise_for_status()
        path.write_bytes(r.content)
    if hashlib.sha256(path.read_bytes()).hexdigest()!='683e2c71bc48d9cb6210118799836c7afa4a11269a41bab1dfa4fbbb1d0cee79':
        raise ValueError('Different label file')
    rows={}
    positions={}
    with path.open(encoding='utf8') as f:
        for i,r in enumerate(csv.DictReader(f)):
            positions[r['video']]=i
            if r['text'] in TEXTS:
                rows[i]={'row':i,'video':r['video'],'text':r['text']}
    assert i==722714 and len(rows)==108
    assert all(sum(r['text']==k for r in rows.values())==v for k,v in TEXTS.items())
    return rows,positions


def get_bytes(archive,span):
    url=RESOLVE+f'archive_{archive:03}.zip'
    for attempt in range(4):
        try:
            with requests.get(url,headers={'Range':f'bytes={span}'},stream=True,timeout=(8,45)) as r:
                r.raise_for_status()
                if r.status_code!=206:
                    raise ValueError('Range request required')
                a,b=map(int,r.headers['Content-Range'].split(' ')[1].split('/')[0].split('-'))
                data=r.content
                if len(data)!=b-a+1 or (not span.startswith('-') and f'{a}-{b}'!=span):
                    raise ValueError('Incorrect file range')
                return data
        except requests.RequestException:
            if attempt==3:raise
            time.sleep(2**attempt)


@lru_cache(None)
def directory(archive):
    assert 1<=archive<=436
    path=WORK/f'{archive:03}.dir'
    if path.is_file():
        data=path.read_bytes()
    else:
        data=get_bytes(archive,'-245760')
        assert data[-22:-18]==b'PK\x05\x06'
        count,size=struct.unpack_from('<HI',data,len(data)-12)
        assert size<=len(data)-22
        data=data[-(22+size):]
        path.write_bytes(data)
    count,size=struct.unpack_from('<HI',data,len(data)-12)
    i=0
    index={}
    for _ in range(count):
        assert data[i:i+4]==b'PK\x01\x02'
        crc,packed,raw,n,e,c=struct.unpack_from('<IIIHHH',data,i+16)
        offset,=struct.unpack_from('<I',data,i+42)
        name=data[i+46:i+46+n].decode()
        if name in index:
            assert index[name][1:]==(packed,raw,crc)
        else:
            index[name]=(offset,packed,raw,crc)
        i+=46+n+e+c
    assert i==size
    return index


def locate(rows,positions):
    for row in rows.values():
        idx=row['row']
        archive=round(idx*436/722715+.5)
        for _ in range(16):
            d=directory(archive)
            if row['video'] in d:
                row['archive']=archive
                break
            first=positions[next(iter(d))]
            delta=(idx-first)/len(d)
            archive+=int(delta//1)
        if 'archive' not in row:raise LookupError(row['video'])
        yield row


def read(row):
    name=row['video']
    i=int(row['archive'])
    offset,packed,raw,crc=directory(i)[name]
    assert 0<raw<50*1024**2 and 0<packed<50*1024**2
    segment=get_bytes(i,f'{offset}-{offset+30+len(name.encode())+packed-1}')
    method,=struct.unpack_from('<H',segment,8)
    n,e=struct.unpack_from('<HH',segment,26)
    assert segment[:4]==b'PK\x03\x04' and segment[30:30+n].decode()==name
    assert e==0 and method==8
    data=zlib.decompress(segment[30+n:],wbits=-15)
    assert len(data)==raw and zlib.crc32(data)==crc
    digest=hashlib.sha256(data).hexdigest()
    if 'sha256' in row and row['sha256']!=digest:raise ValueError(name)
    return data


def decode(data):
    with av.open(io.BytesIO(data)) as src:
        v=src.streams.video[0]
        frames=[f.to_ndarray(format='rgb24') for f in src.decode(video=0)]
        assert frames and len(frames)==v.frames
        return frames,float(v.average_rate)


def load():
    with (HERE/'index.csv').open(encoding='utf8') as f:
        records=list(csv.DictReader(f))
    assert len(records)==108 and len({r['sha256'] for r in records})==108
    return records

