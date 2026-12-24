"""Single-hand feature reflection using only the eight development performers."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from compare import np, json, kernel_scores, distances, CLASS_COUNT, REAL
from train_recognizer import WORK
from validate_background import score


def reflect(x):
    x=x.reshape(-1,8,178)
    z=x.copy()
    z[:,:,:12]=x[:,:,:12].reshape(-1,8,2,2,3)[:,:,:,::-1].reshape(-1,8,12)
    z[:,:,0:12:3]*=-1
    z[:,:,12:28]=x[:,:,12:28].reshape(-1,8,4,2,2)[:,:,:,::-1].reshape(-1,8,16)
    z[:,:,12:28:2]*=-1
    z[:,:,29]*=-1
    z[:,:,30:104],z[:,:,104:]=x[:,:,104:],x[:,:,30:104]
    for start in [30,104]: z[:,:,start:start+60:3]*=-1
    return z


if __name__=='__main__':
    data=np.load(WORK/'upper_dev.npz')
    x,y,p,f=[data[k] for k in ('x','y','p','frames')]
    scale=np.load(WORK/'upper_weights.npy')
    targets=np.eye(CLASS_COUNT+1)[np.minimum(y,CLASS_COUNT),:CLASS_COUNT]
    ood=np.load(WORK/'background033.npz')
    total=np.concatenate([x,ood['x'].reshape(-1,8,178)])
    left=total[:,:,7].min(1)<.82
    right=total[:,:,10].min(1)<.82
    reflected=reflect(total)
    assert np.array_equal(total,reflect(reflected))
    rows={}
    for name,mask in [('none',np.zeros(len(left),bool)),('left_only',left&~right),('mirror_all_singles',left^right)]:
        a=total.copy()
        a[mask]=reflected[mask]
        train=a[:len(x)]
        pred=kernel_scores(np.exp(-distances(train*scale)/120),targets,p)
        nearest=np.where(p[:,None]==p,np.inf,distances(train)).min(1)
        def ok(s,near,frames):
            top,second=np.sort(s,axis=1)[:,[-1,-2]].T
            return (top>=.21)&(top-second>=.07)&(near<=55)&(frames>=2)&(top-.5*second>=.32)
        accepted=ok(pred,nearest,f)
        hit=pred.argmax(1)==y
        keep=(y<REAL)
        singles=keep&(left^right)[:len(x)]
        row=dict(changed=int(sum(mask[:len(x)])),top1=int(sum(hit&keep)),correct=int(sum(hit&accepted&keep)),
                 wrong=int(sum(~hit&accepted&keep)),negative=int(sum(accepted&(y>REAL))),
                 single=int(sum(singles)),single_correct=int(sum(hit&accepted&singles)),
                 single_wrong=int(sum(~hit&accepted&singles)))
        if name!='mirror_all_singles':
            other=a[len(x):].reshape(-1,1424)
            s,d,_=score(train.reshape(-1,1424),y,p,other,ood['who'],scale.ravel())
            row['out_of_vocab']=int(sum(ok(s,d,ood['frames'])))
        rows[name]=row
        print(name,row,flush=True)
    (Path(__file__).with_name('dominant.json')).write_text(json.dumps(rows,indent=2)+'\n')
