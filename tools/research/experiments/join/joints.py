"""Development signers 1–8, with no use of held-out evaluation videos."""
import os
import sys
from pathlib import Path
os.environ['OPENBLAS_NUM_THREADS']='4'
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from min_frames import count_active
import train_recognizer as tr
from train_recognizer import np, clip, IDS, EXCLUSIONS, WORK
OUT=WORK/'join'
tr.RUNTIME=OUT/'runtime'/'bin'/'Replay'/'release'/'Replay.dll'
SIGNERS=range(1,9)
G=IDS.index('9001')
assert G==236 and len(IDS)==237


def part(signer,code):
    v=clip(signer,code,'upper_hands')
    wrists=v[:,130:].reshape(-1,33,4)[:,[15,16],:2]
    active=np.flatnonzero(wrists[:,:,1].min(1)<.72)
    region=slice(max(0,active[0]-1),active[-1]+2)
    wrist=wrists[region,wrists[:,:,1].min(0).argmin()]
    return v[region],wrist


def variants(p):
    a,u=part(p,'1925')
    b,v=part(p,'2092')
    assert np.array_equal(np.concatenate((a,b)),clip(p,'9001','upper_hands'))
    peak_a=int(u[:,1].argmin())
    peak_b=int(v[:,1].argmin())
    for i,j in [(1,0),(0,1),(1,1),(2,1),(1,2),(2,2)]:
        yield f'cut{i}{j}',np.concatenate((a[:max(peak_a+1,len(a)-i)],b[min(peak_b,j):]))
    ia,ib=np.indices((len(u),len(v)))
    use=(ia>=peak_a)&(ib<=peak_b)&(u[:,1,None]<.62)&(v[:,1]<.62)
    dist=np.linalg.norm(u[:,None]-v,axis=-1)
    i,j=np.unravel_index(np.where(use,dist,np.inf).argmin(),dist.shape)
    assert use[i,j]
    yield 'near',np.concatenate((a[:i+1],b[j:]))
    yield 'peak',np.concatenate((a[:peak_a+1],b[peak_b:]))
    yield 'longA',np.concatenate((a[:i+1],a[i:i+1],b[j:]))
    yield 'longB',np.concatenate((a[:i+1],b[j:j+1],b[j:]))
    yield 'peakA',np.concatenate((a[:peak_a+1],b[1:]))
    yield 'peakB',np.concatenate((a[:-1],b[peak_b:]))
    yield 'before',np.concatenate((a[:peak_a+1],b[max(0,peak_b-1):]))
    yield 'after',np.concatenate((a[:peak_a+2],b[peak_b:]))
    yield 'flat',np.concatenate((a[:peak_a+2],b[max(0,peak_b-1):]))
    yield 'keepA',np.concatenate((a[:peak_a+1],a[peak_a:peak_a+1],b[peak_b:]))
    yield 'keepB',np.concatenate((a[:peak_a+1],b[peak_b:peak_b+1],b[peak_b:]))
    yield 'pause',np.concatenate((a[:peak_a+1],a[peak_a:peak_a+1],b[peak_b:peak_b+1],b[peak_b:]))
    yield 'delayA',np.concatenate((a[:peak_a+1],b))
    yield 'delayB',np.concatenate((a,b[peak_b:]))
    yield 'reverse',np.concatenate((b[:-1],a[1:]))
    yield 'sameA',np.concatenate((a[:-1],a[1:]))
    yield 'sameB',np.concatenate((b[:-1],b[1:]))


def build():
    OUT.mkdir(exist_ok=True)
    labels=IDS+EXCLUSIONS
    assert not set(labels)&set((tr.HERE/'background_033.txt').read_text().split())
    entries=[(p,idx,'base',clip(p,k,'upper_hands')) for p in SIGNERS for idx,k in enumerate(labels)]
    entries.extend((p,G if key not in ['reverse','sameA','sameB'] else -1,key,v) for p in SIGNERS for key,v in variants(p))
    p,y,tag,videos=zip(*entries)
    # Redirect replay's TemporaryDirectory into the experiment folder only.
    tr.WORK=OUT
    vectors=tr.replay(videos)
    assert len(vectors)==len(entries)
    kept=np.array([x is not None for x in vectors])
    assert kept[np.array(tag)!='base'].all()
    f=np.array([count_active(v) for v in videos])[kept]
    x=np.stack([v for v in vectors if v is not None])
    print(len(x),int(kept[np.array(tag)=='base'].sum()))
    np.savez(OUT/'table.npz',x=x,y=np.array(y)[kept],p=np.array(p)[kept],frames=f,tag=np.array(tag)[kept])


if __name__=='__main__':build()
