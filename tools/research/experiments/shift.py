"""Neighboring frame kernels to compensate for annotation timing variance."""
import sys
sys.dont_write_bytecode = True
from compare import HERE, data, np, distances, kernel_scores, report, CLASS_COUNT, json
from scipy.spatial.distance import cdist


def run():
    x,y,who = data()
    targets = np.eye(CLASS_COUNT+1)[np.minimum(y,CLASS_COUNT),:CLASS_COUNT]
    d = distances(x)
    nearest = np.where(who[:,None]==who,np.inf,d).min(1)
    x[:,:,30:] *= .50
    base = distances(x)
    entries = []
    def add(name,k):
        pred = kernel_scores(k,targets,who)
        entries.append(report(name,pred,nearest,y))
    add('base',np.exp(-base/210))
    for jump in [1,2]:
        shorter = x.shape[1]-jump
        left = x[:,:shorter].reshape(len(x),-1)
        right = x[:,jump:].reshape(len(x),-1)
        dist = cdist(left,right,metric='cityblock')*8/shorter
        ll = distances(left)*8/shorter
        rr = distances(right)*8/shorter
        for temperature in [25,75,210]:
            shifted = np.exp(-dist/temperature)
            pool = .25*(np.exp(-ll/temperature)+np.exp(-rr/temperature)+shifted+shifted.T)
            for alpha in [.35, .75]:
                add(f'shift={jump}, t={temperature}, a={alpha}', (1-alpha)*np.exp(-base/210)+alpha*pool)
    (HERE/'shift.json').write_text(json.dumps(entries,indent=2)+'\n')


if __name__ == '__main__':
    run()
