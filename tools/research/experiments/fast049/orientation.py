"""Check 12/16 Hz on 14 annotated samples, separately test handedness and wrist recheck."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import argparse
import json

import rates
from wrist import redo
from rates import previous, base, cv, classify, samples, np, observer_pair


def flip_landmarks(data):
    seq = np.frombuffer(data,dtype='<f4',offset=4).reshape(-1,262).copy()
    pose = seq[:,130:].reshape(-1,33,4)
    for row in seq:
        for offset in (0,65):
            if row[offset+1]>0:
                row[offset] = 1-row[offset]
                xs = row[offset+2:offset+65:3]
                xs[:] = 1-xs
    present = pose[:,0,3]>0
    pose[present,:,0] = 1-pose[present,:,0]
    # Only landmarks 11-22 enter this C# predictor.
    pose[:,11:23] = pose[:,11:23].reshape(-1,6,2,4)[:,:,::-1].reshape(-1,12,4)
    return data[:4]+seq.tobytes()


def compute(row, mirror):
    cv.cv2.setNumThreads(1)
    rates.RATES = (12,16)
    if mirror:
        samples.fetch.RESOLVE = samples.fetch.RESOLVE.replace('huggingface.co','hf-mirror.com')
        cv.CE = cv.CE.replace('huggingface.co','hf-mirror.com')
    result = []
    for meta,images in rates.decode(row,rates.source(row)):
        cv.FPS = meta['hz']
        source = base.replay.landmarks(images)
        versions = dict(normal=source,reflected=flip_landmarks(source),
                        mirrored=base.replay.landmarks([np.ascontiguousarray(img[:,::-1]) for img in images]))
        if meta['hz']==16:
            seq = np.frombuffer(source,dtype='<f4',offset=4).reshape(-1,262).copy()
            with cv.create_detector() as detector:
                for i,frame in enumerate(images):
                    if seq[i,1]>0:
                        continue
                    hands = redo(detector,frame,seq[i,130:].reshape(33,4),1.25)
                    if hands is not None:
                        seq[i,:130] = hands
            versions['wrist'] = source[:4]+seq.tobytes()
        result.append((meta,versions))
    return result


def run(rows,path,mirror):
    with observer_pair() as (observers,stack):
        pool = stack.enter_context(ProcessPoolExecutor(3))
        output = stack.enter_context(path.open('x',encoding='utf8',newline='\n'))
        for windows in pool.map(compute,rows,[mirror]*len(rows)):
            for meta,versions in windows:
                for mode,data in versions.items():
                    out,trace = classify(observers,data)
                    print(json.dumps(dict(**meta,mode=mode,out=out,trace=trace),ensure_ascii=False,
                                     allow_nan=False),file=output,flush=True)
            print(meta['key'],flush=True)


def check(path,rows):
    old = previous()
    results = list(map(json.loads,path.read_bytes().splitlines()))
    sheet = {(x['key'],x['window'],x['hz'],x['mode']):x for x in results}
    assert len(sheet)==len(results)==14*2*7
    for row in rows:
        for window in ('phone','core'):
            ref = old[row['key'],window]
            for hz in (12,16):
                normal = sheet[row['key'],window,hz,'normal']
                if hz==12:
                    assert normal['out']==ref['after'] and normal['frames']==ref['frames']
                else:
                    assert sheet[row['key'],window,hz,'wrist']['out']['detected']>=normal['out']['detected']
                for mode in ('reflected','mirrored'):
                    variant = sheet[row['key'],window,hz,mode]
                    assert variant['frames']==normal['frames']
                    if mode=='reflected':
                        assert all(variant['out'][k]==normal['out'][k] for k in ('detected','n','good'))
    print(len(results),'orientation decisions',cv.digest(path))


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('path',type=Path)
    parser.add_argument('--run',action='store_true')
    parser.add_argument('--mirror',action='store_true')
    args = parser.parse_args()
    rows = [r for r in samples.cases() if r['label'] not in ('side','unclear')]
    assert len(rows)==14
    rows.sort(key=lambda r:r['label'] not in ('hello','pair'))
    if args.run:
        run(rows,args.path,args.mirror)
    check(args.path,rows)
