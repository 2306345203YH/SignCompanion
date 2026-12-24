"""Replay the frozen 0.5.3 question tails at two additional camera rates."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import io
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from check import records, CASES, RECORDS
from freeze import HERE, WORK, sha, fetch

sys.path.insert(0,str(HERE.parent/'tail053'))
import windows

OUT=WORK/'rates'
RATES=(16,8)


def extract(pair):
    import av
    import cv2
    import numpy as np
    cv2.setNumThreads(1)
    sys.path.insert(0,str(HERE.parent/'error_sources'))
    import replay
    case,ref=pair
    dest=OUT/(case['row']+'.json')
    if dest.exists():
        item=json.loads(dest.read_bytes())
        assert item['video']==ref['video_sha256']
        assert all(sha((OUT/s['name']).read_bytes())==s['sha256'] for s in item['samples'])
        return item
    raw=fetch(case['file'])
    assert sha(raw)==ref['video_sha256']
    imgs,ts=[],[]
    with av.open(io.BytesIO(raw)) as video:
        for f in video.decode(video.streams.video[0]):
            a=np.rot90(f.to_ndarray(format='rgb24'),f.rotation//90)
            h,w=a.shape[:2]
            size=min(w//3,h//4)
            x,y=(w-3*size)//2,(h-4*size)//2
            imgs.append(cv2.resize(a[y:y+4*size,x:x+3*size],(480,640),interpolation=cv2.INTER_LINEAR))
            ts.append(f.time)
    pts=np.array(ts)-ts[0]
    assert len(pts)==ref['n'] and np.all(np.diff(pts)>0) and round(float(pts[-1]),6)==ref['span_s']
    samples=[]
    for hz in (12,*RATES):
        times=pts[-1]-np.arange(int(3.6*hz)+1)/hz
        idx=np.searchsorted(pts,times[::-1]+1e-9,side='right')-1
        assert idx[0]>=0 and idx[-1]==len(pts)-1 and np.all(np.diff(idx)>0)
        frames=(idx+1).tolist()
        if hz==12:
            assert frames==ref['frames']
            continue
        # Each subprocess runs just one case at a time. landmarks creates a fresh
        # tracker, calling detect_for_video with round(i*1000/cv.FPS).
        replay.cv.FPS=hz
        data=replay.landmarks([imgs[i] for i in idx])
        assert len(data)==4+len(idx)*262*4 and int.from_bytes(data[:4],'little')==len(idx)
        name=f"{case['row']}-{hz}"
        (OUT/name).write_bytes(data)
        samples.append(dict(name=name,hz=hz,frames=frames,sha256=sha(data)))
    assert samples[1]['frames']==samples[0]['frames'][1::2]
    item=dict(video=ref['video_sha256'],samples=samples)
    dest.write_text(json.dumps(item),'utf8')
    print(case['row'],'ready',flush=True)
    return item


def main():
    pairs=records()
    OUT.mkdir(exist_ok=True)
    rows=[]
    with ProcessPoolExecutor(9) as pool,TemporaryDirectory(dir=OUT) as folder,windows.build(Path(folder)) as worker:
        for (case,ref),item in zip(pairs,pool.map(extract,pairs),strict=True):
            for sample in item['samples']:
                data=(OUT/sample['name']).read_bytes()
                assert sha(data)==sample['sha256']
                worker.stdin.write(data)
                worker.stdin.flush()
                result=json.loads(worker.stdout.readline())
                assert result['n']==len(sample['frames'])
                rows.append(dict(row=ref['row'],group=case['group'],target=case['action'],**sample,**result))
        worker.stdin.close()
        assert worker.wait()==0
    assert len(rows)==160
    report=dict(before=windows.BEFORE,after=windows.AFTER,model=windows.MODEL,cases=CASES,records=RECORDS,items=rows)
    file=HERE/'rates.json'
    data=(json.dumps(report,ensure_ascii=False,indent=2)+'\n').encode()
    if not file.exists():
        file.write_bytes(data)
    assert file.read_bytes()==data
    print('verified',sha(data))
    compare(report)


def compare(report):
    normal=windows.HERE/'windows.jsonl'
    assert sha(normal.read_bytes())=='c161f4e0fcfb8a1726185e2d053ff11a2028d8baef14e03455f2fc46fcb749da'
    header,*baseline=map(json.loads,normal.read_bytes().splitlines())
    assert header==dict(before=windows.BEFORE,after=windows.AFTER,model=windows.MODEL)
    assert all(header[k]==report[k] for k in header)
    assert report['cases']==CASES and report['records']==RECORDS
    assert len(report['items'])==len({r['sha256'] for r in report['items']})==160
    pairs=records()
    sample={12:baseline[:80]}
    sample.update({hz:[v for v in report['items'] if v['hz']==hz]for hz in RATES})
    for hi,lo in zip(sample[16],sample[8],strict=True):
        assert hi['frames'][1::2]==lo['frames']
    hit={}
    for hz,rows in sample.items():
        words=Counter()
        seen=set()
        for r,(c,w) in zip(rows,pairs,strict=True):
            i=w['row']
            assert r['group']==c['group'] and r['target']==c['action']
            if hz==12:
                assert int(r['key'])==i and r['sha256']==w['input_sha256']
            else:
                assert r['row']==i and r['frames'][-1]==w['n']
                assert r['frames']==sorted(set(r['frames'])) and r['frames'][0]>0
                assert r['name']==str(i)+'-'+str(hz)
                assert r['n']==len(r['frames'])==int(3.6*hz)+1
            assert not r.get('insufficient')
            if r['word']:
                assert r['guidance']=='仅识别到相似片段，请对照示范'
                assert not any([r['predict'],r['PartialGreeting'],r['Comparison'],r['Suggestion']])
                if r['word']==r['target']:
                    words[r['word']]+=1
                    seen.add(i)
                else:
                    print(hz,'other prompt',i,r['group'],r['word'])
            if r['predict'] or r['Comparison'] or r['Suggestion'] or r['PartialGreeting']:
                print(hz,'existing',i,r['group'],r['predict'],r['Comparison'],r['Suggestion'],r['PartialGreeting'])
        hit[hz]=seen
        print(hz,'matches',len(seen),words,'shoulders',sum(r['good'] for r in rows))
    print('all',sorted(set.intersection(*hit.values())))
    for hz in RATES:
        print(hz,'new',sorted(hit[hz]-hit[12]),'lost',sorted(hit[12]-hit[hz]))
    print('any',sorted(set.union(*hit.values())))
    print('frequencies',Counter(sum(i in h for h in hit.values())for i in set.union(*hit.values())))


if __name__=='__main__':
    if sys.argv[1:]==['--check']:
        data=(HERE/'rates.json').read_bytes()
        assert sha(data)=='c6bec2a2357eedbd539ddec9562d6018d7d82a50584feab58c07c9f9704966d0'
        compare(json.loads(data))
    else:
        main()
