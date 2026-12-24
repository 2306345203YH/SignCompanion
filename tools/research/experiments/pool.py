"""Test frame summaries and speed-invariant distances. Only development signers 1–8."""
import sys
sys.dont_write_bytecode = True
from compare import HERE, data, np, distances, kernel_scores, report, CLASS_COUNT, json


def groups(x):
    # Spatial body (elbows/wrists + hand proxy joints), hand bones, finger lengths
    return [x[:,:,:30], x[:,:,30:104], x[:,:,104:]]


def variants(x):
    b, l, r = groups(x)
    limbs = b[:,:,:12].reshape(-1,8,4,3).copy()
    limbs[:,:,:2,:2] /= .7
    limbs[:,:,:,2] /= .175
    wrist = limbs[:,:,2:,:]
    active = np.minimum(wrist[:,:,0,1],wrist[:,:,1,1])
    relative = wrist[:,:,1,:]-wrist[:,:,0,:]
    joints = b[:,:,16:28].reshape(-1,8,3,2,2)/.6 + wrist[:, :, None, :, :2]
    angle = limbs[:,:,2:,:] - limbs[:,:,:2,:]
    angle /= np.maximum(np.linalg.norm(angle,axis=3,keepdims=True),1.e-3)
    proxy = (joints[:,:,:,0,:] - joints[:,:,:,1,:])
    side = wrist[:,:,0,:2] + wrist[:,:,1,:2]
    components = [wrist,active,relative,angle,proxy,side]
    fingers = []
    for hand in [l,r]:
        bones = hand[:,:,:60].reshape(-1,8,5,4,3)
        directions = bones / np.maximum(np.linalg.norm(bones,axis=-1,keepdims=True),.001)
        radians = np.sum(directions[:,:,:,1:]*directions[:,:,:,:-1], axis=-1)
        ends = bones.sum(axis=3)
        pair_d = np.linalg.norm(ends[:,:,:,None,:] - ends[:,:,None,:,:],axis=-1)
        def flatten(v): return v.reshape(len(v),8,-1)
        fingers.append(np.concatenate([flatten(directions),flatten(radians),flatten(pair_d)*5],axis=-1))
    v = np.concatenate([g.reshape(len(x),8,-1) for g in components],axis=2)
    hand = np.concatenate([l,r],axis=2)
    for tag,z in [('wrist',wrist),('motion',v),('bend',np.concatenate(fingers,axis=-1)),('hand',hand),('body',b)]:
        z = z.reshape(len(z),8,-1)
        if tag not in ['body','hand']:
            yield tag, z
        yield tag + '-mean', z.mean(1)
        yield tag + '-range', z.max(1)-z.min(1)
        yield tag + '-relative', z-z.mean(1,keepdims=True)
        yield tag + '-delta', np.diff(z,axis=1)
        yield tag + '-endpoints', z[:,[0,-1]]


def run():
    x,y,who = data()
    b,l,r = groups(x)
    targets = np.eye(CLASS_COUNT+1)[np.minimum(y,CLASS_COUNT),:CLASS_COUNT]
    bd,hd = distances(b),distances(x[:,:,30:])
    d = bd+hd
    nearest = np.where(who[:,None]==who,np.inf,d).min(1)
    baseline = (bd+.5*hd)/210
    entries = []
    def add(name,k):
        pred = kernel_scores(k,targets,who)
        entries.append(report(name,pred,nearest,y))
    add('base',np.exp(-baseline))
    for name,group in variants(x):
        extra = distances(group)
        # Fixed scales, derived from development samples only; denominator kept for mobile export.
        weight = .3*baseline.mean()/extra.mean()
        add(name,np.exp(-(baseline+weight*extra)/1.3))
        entries[-1]['weight'] = float(weight)
    (HERE/'pool.json').write_text(json.dumps(entries,indent=2)+'\n')


if __name__ == '__main__':
    run()
