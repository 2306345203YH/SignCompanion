"""Cross-validate camera/feature changes on training subjects only."""
from compare import CLASS_COUNT, REAL, TOTAL, IDS, EXCLUSIONS, SIGNERS, HERE, clip, distances, kernel_scores, json, np
from train_recognizer import replay, WORK
from min_frames import count_active
from novelty import folds


def data():
    codes=IDS+EXCLUSIONS
    clips=[clip(p,k,'upper_hands') for p in SIGNERS for k in codes]
    vectors=replay(clips)
    keep=np.array([v is not None for v in vectors])
    count=np.array([count_active(c) for c in clips])[keep]
    x=np.stack([v for v in vectors if v is not None]).reshape(-1,8,178)
    y=np.tile(np.arange(len(codes)),len(SIGNERS))[keep]
    who=np.repeat(SIGNERS,len(codes))[keep]
    return x,y,who,count


def validate(x,y,who,count,width, detailed=False):
    d=distances(x)
    if detailed:
        known,novel,ctrl=folds(d,width,y,who)
        outputs,nearest,truth=known
        s=np.empty((len(y),CLASS_COUNT))
        s[y<REAL]=outputs
        s[y>=REAL]=ctrl[0]
    else:
        targets=np.eye(CLASS_COUNT+1)[np.minimum(y,CLASS_COUNT),:CLASS_COUNT]
        s=kernel_scores(np.exp(-d/width),targets,who)
    nearest=np.where(who[:,None]==who,np.inf,d).min(1)
    def accepts(scores,near,frames):
        best=scores.max(1)
        runner=np.partition(scores,-2,axis=1)[:,-2]
        return (frames>=2)&(best>=.21)&(best-runner>=.07)&(near<=55)&(best-.5*runner>=.285)
    real=y<REAL
    hit=y==s.argmax(1)
    ok=accepts(s,nearest,count)
    out=dict(features=int(real.sum()),eligible=int(((count>=2)&real).sum()),top1=int((hit&real).sum()),
             top3=int(((np.argsort(-s,axis=1)[:,:3]==y[:,None]).any(1)&real).sum()),
             correct=int((hit&real&ok).sum()),wrong=int((~hit&real&ok).sum()),
             greeting=int((hit&(y==REAL)&ok).sum()),negatives=int(((y>REAL)&ok).sum()))
    if detailed:
        out['novel']=int(accepts(novel[0],novel[1],count[real]).sum())
        out['short_words']={}
        for key in ['1925','2092','1325','5742','4046','5094']:
            mask=y==IDS.index(key)
            out['short_words'][key]=[int((mask&hit).sum()),int((mask&hit&ok).sum()),int((mask&~hit&ok).sum())]
    print(out,flush=True)
    return out


if __name__=='__main__':
    x,y,p,frames=data()
    np.savez(WORK/'upper_dev.npz',x=x,y=y,p=p,frames=frames)
    (HERE/'upper_validation.json').write_text(json.dumps(validate(x,y,p,frames,280,True),indent=2)+'\n')
