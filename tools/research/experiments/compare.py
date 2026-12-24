"""Development set only: signers 1–8, with signer-disjoint regression folds."""
from pathlib import Path
import json
import os
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
os.environ['OPENBLAS_NUM_THREADS'] = '4'
sys.dont_write_bytecode = True
import numpy as np
from scipy.linalg import solve
from scipy.spatial.distance import pdist, squareform

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from train_recognizer import EXCLUSIONS, clip, DIM, RUNTIME

# Reproduce the 0.3.2 experiments with the original label order.
IDS = (HERE.parent/'labels_032.txt').read_text().split()

REAL = IDS.index('9001')
CLASS_COUNT = len(IDS)
SIGNERS = range(1,9)
TOTAL = REAL * len(SIGNERS)
NEGATIVE = len(EXCLUSIONS) * len(SIGNERS)


def data():
    cache = HERE/'features.npz'
    if not cache.exists():
        with TemporaryDirectory(dir=HERE) as tmp:
            source, dest = Path(tmp)/'input',Path(tmp)/'features'
            entries = [(signer,i,k) for signer in SIGNERS for i,k in enumerate(IDS+EXCLUSIONS)]
            with source.open('wb') as f:
                for signer,i,k in entries:
                    frames = clip(signer,k)
                    f.write(struct.pack('<i',len(frames)))
                    f.write(frames.astype('<f4').tobytes())
            subprocess.run(['dotnet',RUNTIME,source,dest],check=True)
            features,labels,people = [],[],[]
            with dest.open('rb') as f:
                for signer,i,k in entries:
                    flag = f.read(1)
                    assert flag in (b'\0',b'\1')
                    if flag == b'\1':
                        features.append(np.frombuffer(f.read(4*DIM),dtype='<f4'))
                        labels.append(i)
                        people.append(signer)
            np.savez(cache,X=features,Y=labels,P=people)
    d = np.load(cache)
    assert np.array_equal(np.unique(d['P']), np.array(SIGNERS))
    return d['X'].reshape(-1,8,178),d['Y'],d['P']


def distances(x):
    return squareform(pdist(x.reshape(len(x),-1),metric='cityblock'))


def kernel_scores(k,targets,people,ridge=.01):
    # Block leave-out identity for ridge. The withheld sample labels cancel exactly.
    k.flat[::len(k)+1] += ridge
    inverse = solve(k,np.eye(len(k)),assume_a='pos',overwrite_a=True)
    regression = inverse @ targets
    pred = np.empty_like(regression)
    for who in SIGNERS:
        idx = np.flatnonzero(people==who)
        pred[idx] = targets[idx] - solve(inverse[np.ix_(idx,idx)],regression[idx],assume_a='pos')
    return pred


def report(name, scores, nearest, labels, min_score=.21, min_gap=.07):
    rank = np.argsort(-scores,axis=1)
    top = rank[:,0]
    score = scores.max(1)
    gap = score - np.partition(scores,-2,axis=1)[:,-2]
    keep = (score>=min_score)&(gap>=min_gap)&(nearest<=55)
    valid = labels<REAL
    neg = labels>=CLASS_COUNT
    hit = top==labels
    n_out = int((keep&valid).sum())
    ok = int((keep&valid&hit).sum())
    metrics = dict(name=name, top1=int((hit&valid).sum()),top3=int(((rank[:,:3]==labels[:,None]).any(1)&valid).sum()),
                   accepted=n_out, correct=ok, wrong=n_out-ok, false_accept=int((neg&keep).sum()),
                   synthetic_ok=int(((labels==REAL)&keep&hit).sum()))
    print(name, 'top1/3',metrics['top1'],metrics['top3'],'accepted correct/wrong',ok,n_out-ok,
          'negative errors',metrics['false_accept'], 'composite',metrics['synthetic_ok'],flush=True)
    return metrics


def run():
    x,y,who = data()
    targets = np.eye(CLASS_COUNT+1)[np.minimum(y,CLASS_COUNT),:CLASS_COUNT]
    body,hand = x[:,:,:30],x[:,:,30:]
    print(x.shape,'real',TOTAL,'negative',NEGATIVE,flush=True)
    b = distances(body)
    h = distances(hand)
    d = b+h
    nearest = np.where(who[:,None]==who,np.inf,d).min(1)
    entries = []
    def add(name,k):
        pred = kernel_scores(k,targets,who)
        entries.append(report(name,pred,nearest,y))
    for w in [.3,.5,1.,1.5,2.,3.]:
        add('hand-scaled '+str(w), np.exp(-(b+w*h)/(140*(1+w))))
    for width in [28,70,140,280]:
        add('sum '+str(width), .5*np.exp(-b/width)+.5*np.exp(-h/width))
    for width in [28,56,140,560,1120]:
        add('joint '+str(width),np.exp(-d/width))
    (HERE/'scales.json').write_text(json.dumps(entries,indent=2)+'\n')


if __name__ == '__main__':
    run()
