"""Signer-held-out scores with a soft score gap and hard ambiguity guard."""
import sys
sys.dont_write_bytecode = True
from compare import HERE, data, np, distances, REAL, json
from novelty import folds


def decisions(rows, threshold, gamma, minimum, max_distance):
    scores, nearest, y = rows
    rank = np.argsort(-scores,axis=1)
    s1 = np.max(scores,axis=1)
    s2 = np.partition(scores,-2,axis=1)[:,-2]
    energy = s1 / np.linalg.norm(scores,axis=1)
    valid = (s1 - .5*s2 + gamma*energy >= threshold) & (s1-s2 >= minimum) & (nearest <= max_distance)
    return valid, rank[:,0] == y


if __name__ == '__main__':
    x,y,persons = data()
    known, unknown, controls = folds(distances(x),280,y,persons)
    entries = []
    np.savez(HERE/'scored.npz',known=known[0],unknown=unknown[0],kdist=known[1],udist=unknown[1],
             labels=known[2],persons=persons[y<REAL],controls=controls[0],cdist=controls[1],
             cpersons=persons[y>=REAL],clabels=y[y>=REAL])
    for threshold, gamma in [(.25,0),(.28,0),(.30,0),(.32,0),(.35,0),(.9,1),(.95,1),(1.,1),(1.05,1),(1.1,1)]:
        for margin, distance in [(.03,65),(.05,60),(.07,55)]:
            ok,hits = decisions(known,threshold,gamma,margin,distance)
            false_accept,_ = decisions(unknown,threshold,gamma,margin,distance)
            row = dict(threshold=threshold, gamma=gamma, margin=margin, max_dist=distance,
                       correct=int((ok&hits).sum()), wrong=int((ok&~hits).sum()),
                       unknown_accept=int(false_accept.sum()))
            print(row,flush=True)
            entries.append(row)
    (HERE/'abstain.json').write_text(json.dumps(entries,indent=2)+'\n')
