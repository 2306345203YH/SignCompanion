"""Research-only transfer probe. Process the archive, labels and video in RAM only."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import csv
import io
import json
import hashlib
import struct
import subprocess
import shutil
import sys
import zlib

import requests

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'external'))
import evaluate as cv

VERSION='ea706694402a770d022b5f6018fc31df389f1d9a'
URL=f'https://huggingface.co/datasets/harry-merry/csl-lex/resolve/{VERSION}/csl-lex.zip'
# Frozen before replay. Each tuple is the archive file id, app term, action id.
CASES=[
    (357725,'你好','9001'),(357723,'对不起','1902'),(393894,'你','1925'),
    (471829,'好','2092'),(371405,'家','5726'),(358130,'朋友','5008'),
    (393627,'一','5504'),(354125,'二','2694'),(393890,'我','1928'),
    (393903,'我们','0488'),(386472,'汽车','2776'),(353662,'桌子','2346'),
    (393275,None,None),(357436,None,None),(471655,None,None),(354083,None,None)
]


def read_range(a,b):
    with requests.get(URL,headers={'Range':f'bytes={a}-{b}'},stream=True,timeout=(10,40)) as response:
        if response.status_code!=206 or response.headers['Content-Range']!=f'bytes {a}-{b}/964065202':
            raise ValueError((response.status_code,response.headers.get('Content-Range')))
        return response.content


def directory():
    # Offsets of central directory and manifest pinned to this revision.
    data=read_range(963381886,964065179)
    out={}
    i=0
    while i<len(data):
        assert data[i:i+4]==b'PK\x01\x02'
        n,x,c=struct.unpack_from('<HHH',data,i+28)
        key=data[i+46:i+46+n].decode().replace('\\','/')
        offset=struct.unpack_from('<I',data,i+42)[0]
        out[key]=(offset,*struct.unpack_from('<III',data,i+16))
        i+=46+n+x+c
    assert len(out)==9624
    return out


def read_file(record):
    offset,crc,size,original=record
    data=read_range(offset,offset+size+149)
    assert data[:4]==b'PK\x03\x04'
    n,x=struct.unpack_from('<HH',data,26)
    start=30+n+x
    entry=zlib.decompress(data[start:start+size],-15)
    assert zlib.crc32(entry)==crc and len(entry)==original
    return entry


def probe(folder,report):

    entries=json.loads((folder/'sign_catalog_300.json').read_text('utf8'))['records']
    words={r['term']:r['recognition_id'] for r in entries}
    manifest=directory()
    text=read_file(manifest['csl-lex/metadata/manifest.csv']).decode('utf8')
    metadata={r['video']:r for r in csv.DictReader(io.StringIO(text))}
    assert len(metadata)==9617
    with ThreadPoolExecutor(4) as jobs:
        batch=[]
        for key,term,expected in CASES:
            path=f'videos/{key}.mp4'
            row=metadata[path]
            label=row['caption'].split("传达:'")[-1].split("'")[0]
            if expected:
                assert term==label and words[term]==expected
            else:
                assert label not in words
            batch.append((key,expected,row,jobs.submit(read_file,manifest['csl-lex/'+path])))
        for key,expected,row,future in batch:
            raw=future.result()
            assert hashlib.sha256(raw).hexdigest()==row['sha256']
            source,windows=cv.decode(raw)
            result=cv.measure(windows['phone'],folder)
            print(key,expected,result['predict'],result['detected'],result['n'],flush=True)
            report['items'].append(dict(key=key,expected=expected,source=source,sha256=row['sha256'],
                                       split=row['split'],phone=result))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--snapshot',type=Path,required=True)
    parser.add_argument('--report',type=Path,required=True)
    args=parser.parse_args()
    if args.report.exists(): raise FileExistsError(args.report)
    with TemporaryDirectory(dir=cv.ROOT/'.work/cross_sources') as tmp:
        folder=Path(tmp)
        files=['SignRecognizer.cs','SignModel.bytes','sign_catalog_300.json']
        for name in files:shutil.copy(args.snapshot/name,folder)
        shutil.copy(cv.HERE/'Replay.cs',folder)
        (folder/'Replay.csproj').write_text('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup>'
            '<OutputType>Exe</OutputType><TargetFramework>net8.0</TargetFramework></PropertyGroup></Project>')
        subprocess.run(['dotnet','build','-c','Release','--nologo'],cwd=folder,check=True)
        paths=[*folder.glob('*.cs'),folder/files[1],folder/files[2],cv.MODEL,cv.POSE_MODEL,Path(cv.__file__),
               cv.HERE.parents[1]/'extract_hands.py',Path(__file__)]
        report=dict(version=VERSION,fps=cv.FPS,seconds=cv.WINDOW,size=[480,640],
                    sha256={p.name:cv.digest(p) for p in paths},items=[])
        probe(folder,report)
        with args.report.open('x',encoding='utf8') as out:
            json.dump(report,out,ensure_ascii=False,indent=2)
            out.write('\n')


if __name__=='__main__':main()

