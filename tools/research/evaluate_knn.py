"""Compare prototype blending and kernel ridge on signer-held-out development clips."""
import sys
import numpy as np
from scipy.spatial.distance import cdist
from scipy.linalg import solve
from compare_features import feature_table
from pathlib import Path


def encode(cols, samples):
    body, delta, z, tip, hand, ext = cols
    skeleton = body.reshape(-1, samples, 4, 2)
    shape = hand.reshape(-1, 2, samples, 21, 3)
    thumb = np.linalg.norm(shape[:, :, :, 4:5]-shape[:, :, :, [8, 12, 16, 20]], axis=-1)
    bones = shape[:, :, :, 1:] - shape[:, :, :, [0,1,2,3,0,5,6,7,0,9,10,11,0,13,14,15,0,17,18,19]]
    bend = np.linalg.norm(shape[:, :, :, [4,8,12,16,20]], axis=-1)
    rel = (skeleton[:, :, 3] - skeleton[:, :, 2])
    return np.concatenate([v.reshape(len(body), -1) * w for v, w in
        [(body,1), (delta,.5), (z,.5), (tip,.5), (ext,1.5), (thumb,.5), (bones,1), (bend,2), (rel,2)]], axis=1)


def score(labels, dist):
    top = np.argsort(dist, axis=1)[:,:3]
    return np.round([100*np.mean(labels==top[:,0]), 100*np.mean(np.any(labels[:,None]==top,axis=1))],2)


def evaluate(people, threshold=.82, samples=8, quiet=False):
    if not set(people).issubset(set(range(1, 9))):
        raise ValueError('Development signers only')
    keys, cols = feature_table(people, selected=Path(__file__).with_name('train.txt').read_text().split(),
                               threshold=threshold, samples=samples)
    n = len(keys)
    X = encode(cols, samples)
    N = len(X)
    labels = np.arange(N) % n
    print(f'{len(people)} signers, {n} words, threshold={threshold}, samples={samples}, dimensions={X.shape[1]}', flush=True)
    dist = cdist(X, X, metric='cityblock')
    results = {}
    for i in range(len(people)):
        test = np.arange(n) + i*n
        train = np.setdiff1d(np.arange(N),test)
        d = dist[test][:,train]
        nn = np.sort(d.reshape(n, -1, n), axis=1)
        def save(name, values):
            results.setdefault(name, []).append(values)
        save('1nn', nn[:,0])
        save('1nn + .25*2nd', nn[:,0] + .25*nn[:,1])
        save('mean',nn.mean(1))
        save('median',np.median(nn,axis=1))
        train_dist = dist[train][:, train]
        alternatives = train_dist.copy().reshape(len(train), -1, n)
        alternatives[np.arange(len(train)), np.arange(len(train)) // n] = np.inf
        sigma = np.median(alternatives.min(axis=(1,2)))
        print('held out', people[i], 'sigma', round(sigma,3), flush=True)
        for temp in [.1,.25,.5,1,2,5,10]:
            gamma = 1/(sigma*temp)
            save(f'vote {temp}', -np.exp(-nn*gamma).sum(1))
            if temp < .25:
                continue
            k = np.exp(-train_dist*gamma)
            y = np.tile(np.eye(n),(len(people)-1,1))
            w = solve(k+.01*np.eye(len(train)), y, assume_a='pos')
            save(f'krr {temp}', -np.exp(-d*gamma) @ w)
    for key, values in results.items():
        if quiet and key not in ['1nn', 'vote 0.1', 'krr 2']:
            continue
        print(key, score(labels, np.concatenate(values)), flush=True)


if __name__ == '__main__':
    evaluate([int(v) for v in sys.argv[1:]])
