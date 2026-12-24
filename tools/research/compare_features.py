"""Development-only feature ablation. No model is exported. Subjects 9 and 10 never used."""
import sys
import numpy as np
from scipy.spatial.distance import cdist
from extract_points import WORK, OUT


def normalized_pose(skeleton):
    shoulders = skeleton[:, [11, 12], :2]
    scale = np.linalg.norm(shoulders[:, 0] - shoulders[:, 1], axis=1).mean()
    if not scale:
        raise ValueError('No shoulders')
    return (skeleton[:, :, :3] - skeleton[:, [11, 12], :3].mean(axis=(0, 1))) / scale


def features(skeleton, hands, threshold=.82, samples=8):
    pose = normalized_pose(skeleton)
    wrists = pose[:, [15, 16]]
    m = np.where(wrists[:, :, 1].min(axis=1) < threshold)[0]
    if not len(m):
        m = [wrists[:, :, 1].min(axis=1).argmin()]
    begin, end = m[0], m[-1]
    ts = np.linspace(begin, end, samples)
    def interp(a, t=ts):
        left = np.floor(t).astype(int)
        right = np.ceil(t).astype(int)
        w = t[:, None, None] - left[:, None, None]
        return a[left] * (1-w) + a[right] * w
    skeleton_xy = interp(pose[:, 13:17, :2])
    skeleton_xy[:, 0:2] *= .7
    z = interp(pose[:, 13:17, 2:3]) * .35
    wrist_delta = np.diff(skeleton_xy[:, 2:4], axis=0)
    tip = interp(pose[:, 17:23, :2] - pose[:, [15, 16, 15, 16, 15, 16], :2]) * 1.2
    right_left = [[], []]
    for t in range(begin, end+1):
        ps = hands[t, hands[t,:,1] > 0, 2:].reshape(-1,21,3)
        if not len(ps):
            continue
        d = cdist(skeleton[t, [15, 16], :2], ps[:, 0, :2])
        while np.min(d)<.16:
            k, h = np.unravel_index(d.argmin(), d.shape)
            d[k,:] = d[:,h] = np.inf
            if wrists[t, k, 1] >= .8:
                continue
            shape = ps[h] - ps[h,0]
            shape /= np.linalg.norm(shape)
            right_left[k].append((t,shape))
    shape_feat = np.zeros((2,samples,21,3))
    ext = np.zeros((2,samples,5,1))
    for k, seq in enumerate(right_left):
        if not seq:
            continue
        times = [x[0] for x in seq]
        shapes = np.array([x[1] for x in seq])
        q = np.interp(ts, times, np.arange(len(times)))
        shape_feat[k] = interp(shapes, q)
        bend = np.linalg.norm(shapes[:,[4,8,12,16,20]] - shapes[:, [1,5,9,13,17]], axis=2)
        ext[k] = interp(bend[:, :, None], q)
    return [v.reshape(-1) for v in [skeleton_xy, wrist_delta, z, tip, shape_feat, ext]]


def feature_table(people, selected=None, **opts):
    keys = sorted(set.intersection(*[
        {p.stem for p in (OUT / str(who)).glob('*.npy') if (WORK/'pose'/str(who)/p.name).exists()}
        for who in people]))
    if selected is not None:
        keys = sorted(set(keys) & set(selected))
    records = []
    for who in people:
        for key in keys:
            file = f'{who}/{key}.npy'
            records.append(features(np.load(WORK/'pose'/file), np.load(OUT/file), **opts))
    return keys, [np.stack(col) for col in zip(*records)]


def run(people):
    if not set(people).issubset(set(range(1,9))):
        raise ValueError('Development signers only')
    keys, data = feature_table(people)
    n = len(keys)
    print(len(people), 'signers x', n, 'categories')
    for distance in ['cityblock', 'sqeuclidean']:
        results = []
        for i in range(len(people)):
            test = np.arange(n) + i*n
            train = np.setdiff1d(np.arange(len(people)*n), test)
            distances = np.stack([cdist(col[test], col[train], distance) for col in data])
            if distance == 'cityblock':
                distances *= np.array([1, 1, 1, 1, .17, .35])[:,None,None]
            for weights in [[1,0,0,0,0,0],[1,.5,.5,.5,0,0],[1,.5,.5,.5,.15,.5],
                             [1,.5,.5,.5,.5,1],[1,.5,.5,.5,1,2],[1,.5,.5,.5,2,4]]:
                d = np.einsum('i,ijk->jk', weights, distances)
                d = d.reshape(n, len(people)-1, n)
                choices = [d.min(axis=1), d.mean(axis=1), np.sort(d,axis=1)[:,:2].mean(axis=1)]
                results.append([[np.mean(np.argmin(a,axis=1)==np.arange(n)),
                                 np.mean(np.any(np.argsort(a, axis=1)[:,:3]==np.arange(n)[:,None],axis=1))] for a in choices])
        print(distance, '(average top1/top3 at 1NN, mean, 2NN)')
        print(np.round(np.array(results).reshape(len(people),6,6).mean(axis=0)*100,1))


if __name__ == '__main__':
    run([int(p) for p in sys.argv[1:]])
