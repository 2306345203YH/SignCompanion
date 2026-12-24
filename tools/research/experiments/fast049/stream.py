"""Diagnose the effect of cropping landmarks after tracking the complete utterance."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import struct

import rates
from orientation import flip_landmarks
from rates import base, cv, samples, classify, np, observer_pair


def stream(row,mirror):
    cv.cv2.setNumThreads(1)
    rates.RATES = (12,16)
    if mirror:
        cv.CE = cv.CE.replace('huggingface.co','hf-mirror.com')
    result = []
    for meta,images in rates.decode(row,rates.source(row)):
        if meta['window']!='phone':
            continue
        cv.FPS = meta['hz']
        source = base.replay.landmarks(images)
        versions = dict(normal=source,reflected=flip_landmarks(source),
                        mirrored=base.replay.landmarks([np.ascontiguousarray(img[:,::-1]) for img in images]))
        sub = [n for n in meta['frames'] if int(row['first'])<=n<=int(row['last'])]
        assert len(sub)>=8
        first = meta['frames'].index(sub[0])
        for mode,data in versions.items():
            short = struct.pack('<i',len(sub))+data[4+first*1048:4+(first+len(sub))*1048]
            result.append((meta,mode,sub,data,short))
    return result


def run(rows,path,mirror,full):
    with observer_pair() as (observers,stack):
        pool = stack.enter_context(ProcessPoolExecutor(3))
        output = stack.enter_context(path.open('x',encoding='utf8',newline='\n'))
        for windows in pool.map(stream,rows,[mirror]*len(rows)):
            for meta,mode,sub,data,short in windows:
                out,trace = classify(observers,data)
                ref = full[meta['key'],meta['hz'],mode]
                assert ref['frames']==meta['frames'] and ref['out']==out and ref['trace']==trace
                out,trace = classify(observers,short)
                record = dict(key=meta['key'],mode=mode,hz=meta['hz'],frames=sub,out=out,trace=trace)
                print(json.dumps(record,ensure_ascii=False,allow_nan=False),file=output,flush=True)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('direction',type=Path)
    parser.add_argument('path',type=Path)
    parser.add_argument('--run',action='store_true')
    parser.add_argument('--mirror',action='store_true')
    args = parser.parse_args()
    rows = [r for r in samples.cases() if r['batch']=='ce']
    full = {(x['key'],x['hz'],x['mode']):x for x in map(json.loads,args.direction.read_bytes().splitlines())
            if x['window']=='phone'}
    if args.run:
        run(rows,args.path,args.mirror,full)
    results = list(map(json.loads,args.path.read_bytes().splitlines()))
    sheet = {(x['key'],x['hz'],x['mode']):x for x in results}
    assert len(sheet)==len(results)==7*2*3
    for row in rows:
        for hz in (12,16):
            for mode in ('normal','mirrored','reflected'):
                k = (row['key'],hz,mode)
                assert sheet[k]['frames']==[n for n in full[k]['frames'] if int(row['first'])<=n<=int(row['last'])]
    print(len(results),'in-stream core decisions',cv.digest(args.path))
