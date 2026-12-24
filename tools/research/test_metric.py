"""Compare nearest-neighbor metrics for development signers. No data exported."""
import sys
import numpy as np
from scipy.spatial.distance import cdist
from compare_features import feature_table


def evaluate(people):
    if not set(people).issubset(set(range(1, 9))):
        raise ValueError('Development signers only')
    keys, cols = feature_table(people)
    n = len(keys)
    count = len(people)
    print(f'{count} signers, {n} words', flush=True)
    body, delta, z, tip, hand, ext = cols
    total = n*count
    elbow_wrist = body.reshape(total, 8, 4, 2)
    shifted = elbow_wrist - elbow_wrist.mean(axis=1, keepdims=True)
    shape = hand.reshape(total, 2, 8, 21, 3)
    thumb = np.linalg.norm(shape[:, :, :, 4:5]-shape[:, :, :, [8, 12, 16, 20]], axis=-1)
    bone = shape[:, :, :, [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20]] - shape[:, :, :, [0, 1, 2, 3, 0, 5, 6, 7, 0, 9, 10, 11, 0, 13, 14, 15, 0, 17, 18, 19]]
    bend = np.linalg.norm(shape[:, :, :, [4, 8, 12, 16, 20]] - shape[:, :, :, [0]], axis=-1)
    rel = (elbow_wrist[:, :, 3] - elbow_wrist[:, :, 2])
    parts = [body, delta, z, tip, hand, ext, shifted, thumb, bone, bend, rel]
    arrays = [cdist(v.reshape(total, -1), v.reshape(total, -1), metric='cityblock').astype(np.float32) for v in parts]
    d = np.stack(arrays).reshape(len(parts), count, n, count, n)
    for i in range(count):
        d[:, i, :, i, :] = 1e6
    ref = np.tile(np.arange(n), count)
    def score(dist):
        k = dist.reshape(total, count, n)
        a = np.argmin(k.min(1), axis=1)
        b = np.argsort(k.min(1), axis=1)[:, :3]
        c = np.argmin((np.partition(k, 1, axis=1)[:, :2]).mean(1), axis=1)
        e = np.argmin(k.min(1) + .1 * np.partition(k, 1, axis=1)[:, 1], axis=1)
        return np.round(100 * np.array([(a==ref).mean(), (b==ref[:,None]).any(axis=1).mean(), (c==ref).mean(), (e==ref).mean()]), 2)
    weights = np.array([1,.5,.5,.5,.17,.7,0,0,0,0,0], dtype=np.float32)
    def combine(w):
        return np.einsum('i,ijklm->jklm', w, d)
    print('base', score(combine(weights)), flush=True)
    for _ in range(2):
        for j in [6, 1, 2, 3, 7, 8, 9, 10, 4, 5]:
            opts = [0, .05, .1, .2, .3, .5, 1, 1.5, 2, 3]
            candidates = []
            for value in opts:
                w = weights.copy()
                w[j] = value
                metrics = score(combine(w))
                candidates.append((metrics[0]+.35*metrics[1]+.10*metrics[2], value, metrics))
            _, weights[j], result = max(candidates)
            print('term', j, weights[j], result, flush=True)
    print('weights', weights, flush=True)

if __name__ == '__main__':
    evaluate([int(v) for v in sys.argv[1:]])
