"""Train on NationalCSL-DP 1–8 and CSL-Robust-T 1–10. Use the phone's feature extractor."""
import argparse
import csv
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import struct
import subprocess
from tempfile import TemporaryDirectory

import numpy as np
from scipy.linalg import solve
from scipy.spatial.distance import pdist, squareform

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
WORK = ROOT/'.work'
MODEL = ROOT/'unity/Assets/Resources/SignModel.bytes'
DEFAULT_RUNTIME = HERE/'bin/Release/net8.0/Replay.dll'
RUNTIME = DEFAULT_RUNTIME
DIM = 1424
WIDTH = 126
ROBUST = 1000  # Training-only offset, never a phone label.
IDS = (HERE/'labels.txt').read_text().split()
SOURCE_IDS = set((HERE/'train.txt').read_text().split())
EXCLUSIONS = sorted(SOURCE_IDS - set(IDS) - {'5400'})
assert len(IDS) == len(set(IDS)) == 237 and set(IDS) - SOURCE_IDS == {'9001'}
assert len(EXCLUSIONS) == 16 and '5400' not in IDS


def clip(who, code, hand_source='points', join=None):
    if code == '9001':
        pieces = []
        for part in ['1925', '2092']:
            data = clip(who, part, hand_source)
            pose = data[:, 130:].reshape(len(data), 33, 4)
            active = np.flatnonzero(pose[:, [15, 16], 1].min(1) < .72)
            if len(active):
                data = data[max(0,active[0]-1):active[-1]+2]
            if join is not None:
                peak=data[:,130:].reshape(len(data),33,4)[:,[15,16],1].min(1).argmin()
                if part=='1925': data=data[:peak+1]
                elif join=='peak': data=data[peak:]
            pieces.append(data)
        return np.concatenate(pieces)
    p = f'{who}/{code}.npy'
    hands, pose = (np.load(WORK/folder/p) for folder in [hand_source,'pose'])
    return np.hstack([hands.reshape(len(hands),130),pose.reshape(len(pose),132)])


def replay(videos, model=None, *, aspect=1.0):
    # Experiments with archived sources set a different RUNTIME explicitly.
    if RUNTIME == DEFAULT_RUNTIME:
        inputs = (HERE/'Replay.csproj', HERE/'Replay.cs', ROOT/'unity/Assets/Scripts/SignRecognizer.cs')
        if not RUNTIME.exists() or any(p.stat().st_mtime_ns > RUNTIME.stat().st_mtime_ns for p in inputs):
            subprocess.run(['dotnet','build',inputs[0],'-c','Release','--nologo'],check=True)
    with TemporaryDirectory(dir=WORK) as folder:
        source, output = Path(folder)/'frames.dat', Path(folder)/'output.dat'
        with source.open('wb') as out:
            for video in videos:
                out.write(struct.pack('<i', len(video)))
                out.write(video.astype('<f4').tobytes())
        command = ['dotnet',RUNTIME,source,output]
        if model is not None:
            command.extend([model,str(aspect)])
        subprocess.run(command, check=True)
        if model is not None:
            return np.fromfile(output, dtype=[('accepted','?'),('top','S4',3),('score','<f4'),('gap','<f4'),('nearest','<f4'),('compare','?')])
        result = []
        with output.open('rb') as stream:
            while flag := stream.read(1):
                result.append(np.frombuffer(stream.read(DIM*4), dtype='<f4') if flag == b'\1' else None)
        return result


def fit(d, labels):
    k = np.exp(-d / WIDTH)
    extra = labels >= ROBUST
    k.flat[::len(k)+1] += .01 + .20*extra
    classes = np.minimum(labels % ROBUST,len(IDS))
    targets = np.eye(len(IDS)+1)[classes,:len(IDS)]
    targets[extra] *= np.where(labels[extra,None] >= 2*ROBUST, .75, .85)
    return solve(k, targets, assume_a='pos', overwrite_a=True)


def height_units(v):
    # Express 480 x 640 coordinates in height units before feature extraction.
    for hand in (2,67):
        v[:,hand:hand+63:3]*=.75
        v[:,hand+2:hand+63:3]*=.75
    v[:,130::4]*=.75
    v[:,132::4]*=.75
    return v


def robust_samples(signers):
    rows = []
    for name in ('training043.csv','additional045.csv'):
        with (HERE/'experiments/robust'/name).open(encoding='utf8') as f:
            for r in csv.DictReader(f):
                person = int(r['person'])
                if not 1 <= person <= 10 or (person > 8) != (name == 'additional045.csv'):
                    raise ValueError('Unexpected CSL-Robust training participant')
                if r['use'] in ('train','whole') and person in signers:
                    rows.append(r)
    who = np.array([int(r['person']) for r in rows])
    y = np.array([IDS.index(r['target']) if r['target']!='outside' else 999 for r in rows])
    videos = []
    for r in rows:
        folder = 'train043/full' if r['use']=='whole' else 'score040/points'
        if int(r['person']) > 8:
            folder = 'fit045/points'
        videos.append(height_units(np.load(WORK/folder/f"{r['person']}-{r['source']}.npy")))
    features = np.stack(replay(videos))
    assert features.shape==(len(rows),DIM) and np.isfinite(features).all()
    with (HERE/'experiments/robust/training.csv').open(encoding='utf8') as f:
        original = {r['source'] for r in csv.DictReader(f)}
    # Keep the same class indices, with lower training weight on the new variants.
    group = np.array([1 if r['source'] in original or r['source'] in ('017','141') else 2 for r in rows])
    return features,y+group*ROBUST,who


def portrait_features(x,y,people):
    codes=IDS+EXCLUSIONS
    videos=[]
    for person,label in zip(people,y,strict=True):
        if label==IDS.index('9001'): continue
        v=np.load(WORK/f'posture037/points/{person}-{codes[label]}.npy')
        videos.append(height_units(v))
    other=x.copy()
    missing=[]
    for i,r in zip(np.flatnonzero(y!=IDS.index('9001')),replay(videos),strict=True):
        if r is None:
            missing.append(f'{people[i]}/{codes[y[i]]}')
        else:
            other[i]=r
    print('Kept only original detection for',missing,flush=True)
    return other,missing


def month_contrast(person):
    # 5400 is 腊月. Only its last sign indicates 十二月. See verification_039.md.
    first = (12,11,9,12,12,10,10,9)[person-1]
    video = clip(person,'5400')[first-1:first+7]
    assert len(video)==8
    return video


def table(signers, scales, *, original_only=False):
    labels = IDS + EXCLUSIONS
    records = [(who,i,clip(who,code,'upper_hands')) for who in signers for i,code in enumerate(labels)]
    records.extend((who,IDS.index('9001'),clip(who,'9001','upper_hands',join))
                   for who in signers for join in ['delayA','peak'])
    people,classes,videos = zip(*records)
    vectors = replay(videos)
    assert len(vectors) == len(videos)
    kept = np.array([v is not None for v in vectors])
    x = np.stack([v for v in vectors if v is not None])
    assert np.isfinite(x).all()
    y = np.array(classes)[kept]
    who = np.array(people)[kept]
    print(len(signers), 'signers,', len(IDS), 'labels,', len(x), '/', len(vectors), 'valid clips', flush=True)
    if not original_only:
        portrait,_=portrait_features(x,y,who)
        # Two detections of each training performance, one template on the phone.
        x=x+.375*(portrait-x)
    # Keep these partial clips out of the vocabulary. fit() gives them zero targets.
    month = np.stack(replay([month_contrast(person) for person in signers]))
    assert month.shape == (len(signers),DIM) and np.isfinite(month).all()
    x = np.vstack([x,month])
    y = np.r_[y,np.full(len(signers),len(labels))]
    who = np.r_[who,signers]
    print(len(x),'templates including',len(month),'month contrasts')
    if not original_only:
        extra,targets,people=robust_samples([*signers,9,10])
        x=np.vstack([x,extra])
        y=np.r_[y,targets]
        who=np.r_[who,people]
        print(len(x),'templates including',len(extra),'from CSL-Robust')
    return x, y, who, squareform(pdist(x*scales,'cityblock'))


def develop(x, y, who, dist):
    raw = squareform(pdist(x,'cityblock'))
    pred = np.empty((len(y),len(IDS)))
    nearest = np.empty(len(y))
    for person in np.unique(who):
        train = np.flatnonzero(who != person)
        test = np.flatnonzero(who == person)
        weights = fit(dist[np.ix_(train,train)], y[train])
        d = dist[np.ix_(test, train)]
        pred[test] = np.exp(-d / WIDTH) @ weights
        nearest[test] = raw[np.ix_(test,train)].min(1)
    top = np.argsort(-pred,axis=1)[:,:3]
    score = pred.max(1)
    gap = score - np.partition(pred,-2,axis=1)[:,-2]
    y = y % ROBUST
    hit = top[:,0] == y
    valid = y < len(IDS)
    print('Valid development top-1/top-3',hit[valid].mean(), (top==y[:,None]).any(1)[valid].mean())
    print('Score, gap, nearest distribution')
    for v in [score,gap,nearest]:
        print(np.round(np.percentile(v,[5,10,25,50,75,90,95,99]),3))
    for low, min_gap in [(.04,.005),(.06,.01),(.08,.015),(.10,.02),(.12,.03),(.15,.04),(.18,.05),(.21,.07)]:
        ok = (score>=low)&(gap>=min_gap)&(nearest<=55)
        print(low, min_gap, 'accepted accuracy', np.round(hit[ok & valid].mean(),4), 'coverage', np.round(ok[valid].mean(),4), 'negative acceptance', np.round(ok[~valid].mean(),4))
    for code in ['1925','2092','9001','1325','4046']:
        mask = y==IDS.index(code)
        print(code,list(zip(np.array(IDS)[top[mask,0]].tolist(),score[mask].round(3).tolist())))


def save_model(x,y,dest,dist,scales,*,signers=None,temporal=False):
    assert np.unique(y[y < len(IDS)]).size == len(IDS), [k for i,k in enumerate(IDS) if i not in y]
    weights = fit(dist,y)
    if signers is not None:
        from experiments.hello045.train import extension
        greeting = extension(signers)
    with BytesIO() as f:
        f.write(struct.pack('<4siii4f', b'CSL3', DIM, len(x), len(IDS), WIDTH, .21, .07, 55))
        f.write(''.join(IDS).encode('ascii'))
        f.write(scales.astype('<f4').tobytes())
        f.write(x.astype('<f4').tobytes())
        f.write(weights.astype('<f4').tobytes())
        if signers is not None:
            f.write(greeting)
        if temporal:
            verifier = (HERE/'experiments/temporal047/verifier.bin').read_bytes()
            if sha256(verifier).hexdigest() != 'ce6629e02bc316b077e35be95cc0e07411bcbcc61ea977e3f4c1f86a4583fb8a':
                raise ValueError('Unexpected temporal classifier')
            if sha256(f.getbuffer()).hexdigest() != '5a13c8fba369684e388bf40d84da80d93da15d2d36c322d7a164411a8b79e0f4':
                raise ValueError('Temporal classifier requires the matching base model')
            f.write(verifier)
            outside = (HERE/'experiments/verify054/outside.bin').read_bytes()
            if sha256(outside).hexdigest() != '952fa74f09f0427545c6a9f368ffe9105f00120565df6217113fe1d0f2b57651':
                raise ValueError('Unexpected outside classifier')
            f.write(outside)
        dest.write_bytes(f.getbuffer())
    print(dest.name,dest.stat().st_size,sha256(dest.read_bytes()).hexdigest())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--develop', nargs='+', type=int)
    args = parser.parse_args()
    signers = list(range(1,9)) if args.develop is None else args.develop
    if not set(signers).issubset(range(1,9)):
        raise ValueError('Training signers must be in 1–8')
    subprocess.run(['dotnet','build',HERE/'Replay.csproj','-c','Release','--nologo'],check=True)
    scales = np.load(HERE/'feature_scales.npy',allow_pickle=False).reshape(DIM)
    assert np.isfinite(scales).all() and (scales>0).all()
    x,y,who,dist = table(signers,scales)
    if args.develop is not None:
        develop(x,y,who,dist)
        save_model(x,y,WORK/'Development.bytes',dist,scales,signers=signers,temporal=signers==list(range(1,9)))
    else:
        save_model(x,y,MODEL,dist,scales,signers=signers,temporal=True)


if __name__ == '__main__':
    main()
