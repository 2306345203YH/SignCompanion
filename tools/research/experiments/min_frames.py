"""Reproduce the C# wrist association and count frames with an active hand."""
import sys
sys.dont_write_bytecode = True
from compare import HERE, np, IDS, EXCLUSIONS, REAL, clip, json


def count_active(video):
    pose = video[:,130:].reshape(-1,33,4)
    hands = video[:,:130].reshape(-1,2,65)
    valid = np.all(pose[:,[11,12],3]>=.5,axis=1)
    pose = pose[valid]
    hands = hands[valid]
    shoulders = pose[:,[11,12],:2]
    center = shoulders.mean((0,1))
    scale = np.linalg.norm(shoulders[:,0]-shoulders[:,1],axis=-1).mean()
    total = 0
    for body,detected in zip(pose,hands):
        wrists = body[[15,16],:2]
        available = detected[detected[:,1]>0,2:].reshape(-1,21,3)
        d = np.linalg.norm(wrists[:,None,:]-available[None,:,0,:2],axis=2)
        for _ in range(len(available)):
            k,h = np.unravel_index(np.argmin(d),d.shape)
            if d[k,h]>=.62*scale:
                break
            d[k,:] = d[:,h] = np.inf
            if wrists[k,1]-center[1] >= .8*scale:
                continue
            if np.linalg.norm(available[h]-available[h,0])<.1*scale:
                continue
            total += 1
            break
    return total


if __name__ == '__main__':
    d = np.load(HERE/'scored.npz')
    frames = np.array([count_active(clip(p,IDS[y])) for p,y in zip(d['persons'],d['labels'])])
    cframes = np.array([count_active(clip(p,(IDS+EXCLUSIONS)[y])) for p,y in zip(d['cpersons'],d['clabels'])])
    print('single active frame', int((frames==1).sum()),'absent',int((frames==0).sum()))
    rows = []
    for minimum in [1,2,3]:
        for cutoff in [.21,.25,.27,.28,.285,.29,.295,.30,.31]:
            row = dict(minimum=minimum,cutoff=cutoff)
            for key,dist,counts in [('known','kdist',frames),('unknown','udist',frames),('controls','cdist',cframes)]:
                s = d[key]
                high = s.max(1)
                second = np.partition(s,-2,axis=1)[:,-2]
                keep = (counts>=minimum)&(high>=.21)&(high-second>=.07)&(d[dist]<=55)&(high-.5*second>=cutoff)
                if key=='known':
                    hit = s.argmax(1)==d['labels']
                    row['correct'] = int((keep&hit).sum())
                    row['wrong'] = int((keep&~hit).sum())
                elif key=='unknown':
                    row['unknown_accept'] = int(keep.sum())
                else:
                    synthetic = d['clabels']==REAL
                    hit = s.argmax(1)==REAL
                    row['synthetic_correct'] = int((keep&synthetic&hit).sum())
                    row['synthetic_wrong'] = int((keep&synthetic&~hit).sum())
                    row['negative_accept'] = int((keep&~synthetic).sum())
            print(row,flush=True)
            rows.append(row)
    (HERE/'min_frames.json').write_text(json.dumps(rows,indent=2)+'\n')
