"""Score Unity's C# runtime on held-out signers, counting refusals in the denominator."""
import argparse
import csv
from hashlib import sha256
import json

import numpy as np
from train_recognizer import clip, replay, HERE, IDS, MODEL, EXCLUSIONS


def metrics(rows, truth):
    accepted = rows['accepted']
    top = rows['top'].astype('U4')
    hit = top[:,0] == truth
    n = len(rows)
    count = int(accepted.sum())
    correct = int((hit & accepted).sum())
    return dict(total=n, no_features=int((top[:,0]=='----').sum()),
                top1=int(hit.sum()), top3=int((top==truth[:,None]).any(axis=1).sum()),
                accepted=count, rejected=n-count, rejection_rate=round(1-count/n, 4),
                correct_accepted=correct, wrong_accepted=count-correct,
                precision=round(correct/count, 4) if count else None,
                correct_output_rate=round(correct/n, 4))


def evaluate(model, signers, export, stride=1):
    real = [k for k in IDS if k != '9001']
    unseen = (HERE/'unseen.txt').read_text().split()
    assert len(set(unseen)) == len(unseen) == 50 and not set(unseen).intersection(IDS + EXCLUSIONS)
    samples = [(p,k) for p in signers for k in IDS + EXCLUSIONS + unseen]
    clips = [clip(p,k,'upper_hands')[::stride] for p,k in samples]
    test = [(p,k) for p,k in samples]
    for who in signers:
        for code in ['1325','4046','9001','1925','2092','5648']:
            source = clip(who,code,'upper_hands')
            missing = source.copy()
            missing[:,:130] = 0
            peak = np.argmin(source[:,130+16*4+1])
            for kind,case in [('blank',np.zeros_like(source)), ('no_hands',missing),
                              ('static',source[[peak]*len(source)]), ('rest',source[[0]*len(source)]),
                              ('one_frame',source[[peak]])]:
                clips.append(case)
                test.append((who,kind))
    results = replay(clips,model)
    assert len(results) == len(clips)
    speakers, keys = map(np.array,zip(*test))
    real_mask = np.isin(keys,real)
    runtime = HERE.parents[1]/'unity/Assets/Scripts/SignRecognizer.cs'
    summary = dict(model_sha256=sha256(model.read_bytes()).hexdigest(), frame_step=stride,
                   classifier_sha256=sha256(runtime.read_bytes()).hexdigest(),
                   labels=len(IDS), holdout=signers,
                   isolated=metrics(results[real_mask],keys[real_mask]),
                   per_signer={}, simulation={}, outside={}, synthetic_controls={})
    original = (HERE/'labels_032.txt').read_text().split()
    old = real_mask & np.isin(keys,original)
    extra = real_mask & ~old
    summary['previous_catalog'] = metrics(results[old],keys[old])
    summary['new_words'] = metrics(results[extra],keys[extra])
    review = real_mask & results['compare']
    summary['comparison'] = dict(offered=int(review.sum()),
        includes_target=int((results['top'][review,:2].astype('U4')==keys[review,None]).any(1).sum()),
        outside=int(results['compare'][np.isin(keys,unseen)].sum()))
    assert not np.any(results['compare'] & results['accepted'])
    for who in signers:
        sel = real_mask & (speakers == who)
        summary['per_signer'][str(who)] = metrics(results[sel],keys[sel])
    for k in ['9001','1925','2092','1325','4046']:
        sel = keys==k
        summary['simulation' if k=='9001' else k] = metrics(results[sel],keys[sel])
    def rejects(mask):
        return dict(total=int(mask.sum()),accepted=int(results['accepted'][mask].sum()))
    summary['outside'] = rejects(np.isin(keys,unseen))
    summary['outside']['labels'] = unseen
    summary['known_negatives'] = rejects(np.isin(keys,EXCLUSIONS))
    summary['known_negatives']['labels'] = EXCLUSIONS
    for k in ['blank','no_hands','static','rest','one_frame']:
        summary['synthetic_controls'][k] = rejects(keys==k)
    report = 'evaluation' if export else f'stride_{stride}'
    (HERE/f'{report}.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf8')
    if export:
        catalog = json.loads((HERE.parents[1]/'content/sign_catalog_300.json').read_text('utf8'))['records']
        names = {key: ' / '.join(e['term'] for e in catalog if e['recognition_id']==key) for key in IDS}
        assert all(names.values())
        with (HERE/'逐词复测.csv').open('w',encoding='utf-8-sig',newline='') as out:
            writer = csv.writer(out)
            writer.writerow(['动作编号','中文词条','材料',*[f'表演者 {who}' for who in signers],'正确次数','误答次数','未确认次数'])
            for key in IDS:
                rows = results[keys==key]
                predictions = [r['top'][0].decode() if r['accepted'] else None for r in rows]
                assert len(rows)==len(signers)
                labels = []
                for p,r in zip(predictions,rows,strict=True):
                    if p is not None:
                        labels.append('正确' if p==key else '误答为'+names[p])
                    elif r['compare']:
                        labels.append('候选含目标' if key in r['top'][:2].astype('U4') else '候选缺目标')
                    else:
                        labels.append('重试')
                correct, retry = predictions.count(key), predictions.count(None)
                writer.writerow([key,names[key],'分段拼接' if key=='9001' else '真实单词',*labels,
                                 correct,len(rows)-retry-correct,retry])
        with (HERE/'evaluation.csv').open('w',encoding='utf8',newline='') as out:
            writer = csv.writer(out)
            writer.writerow(['subject','reference','kind','prediction','top1','top2','top3','match','gap','distance','comparison'])
            for (who, code), row in zip(test,results):
                kind = ('isolated' if code in real else 'composite' if code=='9001' else
                        'out_of_vocab' if code in unseen else 'known_negative' if code in EXCLUSIONS else 'control')
                top = row['top'].astype('U4')
                writer.writerow([who,code,kind,top[0] if row['accepted'] else '',*top,row['score'],row['gap'],row['nearest'],int(row['compare'])])
    print(json.dumps(summary,ensure_ascii=False,indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--stride', type=int, default=1)
    args = parser.parse_args()
    evaluate(MODEL,[9,10],args.stride==1,args.stride)
