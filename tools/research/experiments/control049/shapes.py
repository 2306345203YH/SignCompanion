"""Diagnostic hand shapes on the first six co-occurrence clips, independent of sign answers."""
import argparse
import json
from hashlib import sha256
from pathlib import Path

from replay049 import fetch, sample, cv, replay


def observed(seq):
    np = cv.np
    rows = np.frombuffer(seq,dtype='<f4',offset=4).reshape(-1,262)
    counts = dict(index=0, thumb=0)
    for row in rows:
        found = set()
        for hand in row[:130].reshape(2,65):
            if not hand[1]:
                continue
            points = hand[2:].reshape(21,3)
            delta = (points - points[0])*[.75,1,.75]
            norm = np.linalg.norm(delta)
            if not norm:
                continue
            vectors = delta/norm
            tips = vectors[4::4]
            length = np.linalg.norm(tips,axis=1)
            if tips[0,1]>-.25 and length[1]-length[2:].mean()>=.12:
                found.add('index')
            elif tips[0,1]<=-.25 and tips[1:,1].min()-tips[0,1]>=.10 and length[0]>=.30:
                found.add('thumb')
        for key in found:
            counts[key] += 1
    return counts


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive',type=Path)
    parser.add_argument('--mirror',action='store_true')
    args = parser.parse_args()
    records = [json.loads(line) for line in args.archive.read_bytes().splitlines()[1:]]
    cv.cv2.setNumThreads(1)
    assert cv.FPS==12
    for row in sample.cases()[:6]:
        old, = [r for r in records if r['number']==row['number'] and r['fps']==12]
        source, windows = cv.decode(fetch(row,args.mirror))
        seq = replay.landmarks(windows['phone'])
        assert source == old['source'] and sha256(seq).hexdigest()==old['input_sha256']
        print(row['number'],old['n'],old['detected'],observed(seq),flush=True)
