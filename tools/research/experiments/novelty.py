"""Sample pseudo-novel classes strictly within signers 1-8 to compare abstention."""
import sys
sys.dont_write_bytecode = True
from compare import HERE, data, np, distances, kernel_scores, REAL, CLASS_COUNT, IDS, json


def folds(distance, width, y, who):
    targets = np.eye(CLASS_COUNT+1)[np.minimum(y,CLASS_COUNT),:CLASS_COUNT]
    k = np.exp(-distance / width)
    pred = kernel_scores(k.copy(),targets,who)
    near = np.where(who[:,None]==who,np.inf,distance).min(1)
    d_ood = np.empty_like(near)
    ood = np.empty_like(pred)
    for fold in range(4):
        excluded = (y<REAL) & (y % 4 == fold)
        # Drop 9001 from training when its source clips are held out.
        omit_composite = any(IDS.index(key) % 4 == fold for key in ('1925','2092'))
        allowed = ~excluded & (y != REAL) if omit_composite else ~excluded
        for signer in range(1,9):
            # Exclude both the signer and all words in its held-out group.
            train = np.flatnonzero((who!=signer)&allowed)
            test = np.flatnonzero((who==signer)&excluded)
            kk = k[np.ix_(train,train)]
            kk.flat[::len(kk)+1] += .01
            from scipy.linalg import solve
            weights = solve(kk, targets[train], assume_a='pos',overwrite_a=True)
            ood[test] = k[np.ix_(test,train)]@weights
            d_ood[test] = distance[np.ix_(test,train)].min(1)
    real = y<REAL
    return (pred[real],near[real],y[real]),(ood[real],d_ood[real],y[real]),(pred[~real],near[~real])


def results(a,b):
    scores,dist,truth = a
    ood,d_ood,_ = b
    hit = scores.argmax(1)==truth
    for tag,p in [('base',lambda s,d:np.minimum.reduce([s[:,0]-.21,s[:,0]-s[:,1]-.07,(55-d)/100])),
                  ('gap',lambda s,d:s[:,0]-s[:,1]),
                  ('diff',lambda s,d:s[:,0]-.5*s[:,1]),
                  ('first',lambda s,d:s[:,0]),
                  ('energy',lambda s,d:s[:,0]/np.linalg.norm(s,axis=1)),
                  ('ratio',lambda s,d:s[:,0]/np.maximum(s[:,1],.001)),
                  ('weighted',lambda s,d:s[:,0]*np.exp(-d/50)),
                  ('sim',lambda s,d:s[:,0]+.005*d),
                  ('consensus',lambda s,d:s[:,0]/np.linalg.norm(s,axis=1) + s[:,0]-.5*s[:,1])]:
        f = p(-np.sort(-scores,axis=1),dist)
        g = p(-np.sort(-ood,axis=1),d_ood)
        threshold = 0 if tag=='base' else np.sort(f[hit])[-1353]
        accept = f >= threshold
        yield dict(tag=tag,threshold=float(threshold),top1=int(hit.sum()),
                   correct=int((accept&hit).sum()),wrong=int((accept&~hit).sum()),
                   unknown_accept=int((g>=threshold).sum()))


def run():
    x,y,who = data()
    b = distances(x[:,:,:30])
    h = distances(x[:,:,30:])
    entries = []
    for hand_weight in [1,.5]:
        base, novel, _ = folds(b+hand_weight*h,140*(1+hand_weight),y,who)
        for row in results(base,novel):
            row['hand_weight'] = hand_weight
            print(row,flush=True)
            entries.append(row)
    (HERE/'novelty.json').write_text(json.dumps(entries,indent=2)+'\n')


if __name__ == '__main__':
    run()
