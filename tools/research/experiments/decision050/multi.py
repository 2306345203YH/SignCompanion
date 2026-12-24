from measure import (EXP, ROOT, ThreadPoolExecutor, TemporaryDirectory, WORK,
                     compile_probe, np, run_batch, sha256, source)
from runpy import run_path
import csv
def groups():
    archive=run_path(str(EXP/'robust/holdout/compare048/compare.py'))
    previous,read,fresh,HOLD,NEW=[archive[k] for k in ('previous','read','fresh','HOLD','NEW')]
    assert sha256((NEW/'clips.bin').read_bytes()).hexdigest()==archive['INPUT']
    cases=[(r,False,v)for r,v in fresh()]
    cases.extend(previous.sequences(previous.FRAMES,read(HOLD/'results047.csv'),read(HOLD/'greetings047.csv')))
    refs=[row for f in ('fresh048','results048','greetings048')for row in read(HOLD/'compare048'/(f+'.csv'))]
    for i,((r,pair,v),ref) in enumerate(zip(cases,refs,strict=True)):
        assert sha256(v).hexdigest()==ref['source']
        if i>=888: g,k='pair',ref['group']
        elif i>=252: g,k=ref['group'],ref['recognition_id']
        else:g,k='fresh_'+ref['group'],ref['target']
        yield g,k,v

def add(p):
    return [('new',r['target'],np.load(ROOT/'.work/coverage050/points'/f"{p:02}-{r['source']}.npy"))
        for r in csv.DictReader(open(EXP/'coverage050/candidates.csv',encoding='utf8'))if int(r['person'])==p and r['use']=='train']

def run(mode):
    import measure
    if mode=='expanded':
        measure.OUT=WORK/'adds'
        measure.FOLDS=WORK/'expanded'
        measure.MODEL=measure.FOLDS/'fold0.bytes'
    measure.OUT.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=WORK) as tmp:
        dll=compile_probe(Path(tmp))
        def case(i):
            if i<=10:
                if mode=='expanded':
                    for j,(aspect,batch) in enumerate(source.batches(i) if i<=8 else source.fixed(i)):
                        run_batch(dll,(i,str(j),aspect,batch))
                if i<=8:run_batch(dll,(i,'new',.75,add(i)))
            else:
                run_batch(dll,(0,str(i),.75,scene[(i-11)*186:(i-10)*186]))
        scene=list(groups())
        assert len(scene)==1860
        with ThreadPoolExecutor(11) as pool:
            list(pool.map(case,range(1,21)))

if __name__=='__main__':
    for mode in ('orig','expanded'): run(mode)
