"""Try one tightly cropped hand detection when the normal upper-body crop found nothing."""
from concurrent.futures import ProcessPoolExecutor
import argparse
import json
from pathlib import Path

from rates import samples, base, cv, previous, classify, np, observer_pair

SIZES = (1.25,1.65,2.1)


def redo(detector, frame, pose, ratio):
    if min(pose[11,3],pose[12,3]) < .5:
        return None
    h,w = frame.shape[:2]
    pixels = pose[:,:2]*[w,h]
    span = np.linalg.norm(pixels[11]-pixels[12])
    if pixels[16,1]>=.5*(pixels[11,1]+pixels[12,1])+.82*span:
        return None
    size = min(w,h,int(span*ratio+.5))
    if size<32:
        return None
    cx,cy = pixels[[16,18,20,22]].mean(axis=0)
    x = max(0,min(w-size,int(cx-size*.5+.5)))
    y = max(0,min(h-size,int(cy-size*.5+.5)))
    crop = np.ascontiguousarray(frame[y:y+size,x:x+size])
    found = detector.detect(cv.mp.Image(image_format=cv.mp.ImageFormat.SRGB,data=crop))
    result = np.zeros((2,65),dtype='<f4')
    for j,(side,hand) in enumerate(zip(found.handedness,found.hand_landmarks,strict=True)):
        result[j,:2] = [{'Left':0,'Right':1}[side[0].category_name],side[0].score]
        result[j,2:] = [v for p in hand for v in ((p.x*size+x)/w,(p.y*size+y)/h,p.z*size/w)]
    return result.ravel()


def trial(row, mirror):
    cv.cv2.setNumThreads(1)
    if mirror:
        samples.fetch.RESOLVE = samples.fetch.RESOLVE.replace('huggingface.co','hf-mirror.com')
        cv.CE = cv.CE.replace('huggingface.co','hf-mirror.com')
    result = {}
    for name,(indices,frames) in samples.decode(row).items():
        source = base.replay.landmarks(frames)
        data = np.frombuffer(source,dtype='<f4',offset=4).reshape(-1,262)
        variants = []
        with cv.create_detector() as detector:
            for ratio in SIZES:
                new = data.copy()
                attempts, added = [], []
                for i,frame in enumerate(frames):
                    if data[i,1]>0:
                        continue
                    hands = redo(detector,frame,data[i,130:].reshape(33,4),ratio)
                    if hands is None:
                        continue
                    attempts.append(indices[i])
                    if hands[1]>0:
                        new[i,:130] = hands
                        added.append(indices[i])
                variants.append((source[:4]+new.tobytes(),attempts,added))
        result[name] = (indices,source,variants)
    return result


def run(rows,path,mirror):
    rows.sort(key=lambda r: r['key'] not in ('N663186','N669848','N492009'))
    old = previous()
    with observer_pair() as (observers,stack):
        pool = stack.enter_context(ProcessPoolExecutor(3))
        output = stack.enter_context(path.open('x',encoding='utf8',newline='\n'))
        for row,windows in zip(rows,pool.map(trial,rows,[mirror]*len(rows)),strict=True):
            key = row['key']
            for window,(indices,source,variants) in windows.items():
                ref = old[key,window]
                decision, _ = classify(observers,source)
                assert decision==ref['after'] and indices==ref['frames']
                for ratio,(data,attempts,added) in zip(SIZES,variants,strict=True):
                    out,debug = classify(observers,data)
                    record = dict(key=key,label=row['label'],window=window,ratio=ratio,
                                  attempts=attempts,added=added,out=out,trace=debug)
                    print(json.dumps(record,ensure_ascii=False,allow_nan=False),file=output,flush=True)
            print(key,flush=True)


def check(path):
    old = previous()
    results = list(map(json.loads,path.read_bytes().splitlines()))
    assert {(x['key'],x['window'],x['ratio']) for x in results}=={(k,w,f) for k,w in old for f in SIZES}
    assert len(results)==len(old)*len(SIZES)
    for r in results:
        ref = old[r['key'],r['window']]
        assert set(r['added']) <= set(r['attempts']) <= set(ref['frames'])
        assert r['out']['detected']==ref['after']['detected']+len(r['added'])
        if not r['added']:
            assert r['out']==ref['after']
    print(len(results),'wrist rechecks',cv.digest(path))


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('path',type=Path)
    parser.add_argument('--run',action='store_true')
    parser.add_argument('--mirror',action='store_true')
    args = parser.parse_args()
    if args.run:
        run(samples.cases(),args.path,args.mirror)
    check(args.path)
