"""Paired vertical framing study on 01–08 only. Run at the project root."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from hashlib import sha256
import argparse
import json
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import collect as c
from collect import np, cv2
import train_recognizer as tr

ROOT = c.WORK.parent
WORK = c.WORK/'android046'
CACHE = WORK/'points'
BASE = c.WORK/'before_046'
FOLDS = c.WORK/'fit045/combined'
FRAMING = c.HERE/'development.json'
CODES = json.loads(FRAMING.read_bytes())
WORDS, OUTSIDE = CODES['words'][:10], CODES['outside'][:4]
LEVELS = (96, 270, 544)
PEOPLE = tuple(range(1,9))
JOBS = [(p,k) for k in WORDS+OUTSIDE for p in PEOPLE]
OLD = BASE/'unity/Assets/Scripts/SignCamera.cs'
MODEL = json.loads((BASE/'tools/research/experiments/robust/develop045.json').read_bytes())['045']
assert WORDS == c.CORE and len(OUTSIDE)==4


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def track(job):
    import mediapipe as mp
    p,k = job
    assert job in JOBS
    path = CACHE/f'{p}-{k}.npz'
    if path.exists():
        return
    opt = mp.tasks.vision.PoseLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(c.POSE_MODEL)),
        running_mode=mp.tasks.vision.RunningMode.VIDEO,num_poses=1)
    with ZipFile(c.FRAMES/str(p)/(k+'.zip')) as z:
        frames = [cv2.imdecode(np.frombuffer(z.read(n),np.uint8),1) for n in sorted(z.namelist())]
    ids = np.pad(np.linspace(0,len(frames)-1,min(22,len(frames))).round().astype(int),(2,2),mode='edge')
    outputs = np.zeros((len(LEVELS),len(ids),262),np.float32)
    preview = np.zeros((len(LEVELS),2,132),np.float32)
    for j,y in enumerate(LEVELS):
        transform = np.array([[480/256,0,0],[0,480/256,y-480*.42]])
        images = []
        for frame in frames:
            bgr = cv2.warpAffine(frame,transform,(480,640),borderMode=cv2.BORDER_CONSTANT)
            rgb = cv2.cvtColor(bgr,cv2.COLOR_BGR2RGB)
            images.append((rgb,mp.Image(image_format=mp.ImageFormat.SRGB,data=rgb)))
        # A newly created body detector for preview and another for recording.
        for live in [False,True]:
            with mp.tasks.vision.PoseLandmarker.create_from_options(opt) as pose:
                for t,i in enumerate(ids if live else [0,1]):
                    rgb,image = images[i]
                    q = pose.detect_for_video(image,t*(83 if live else 250))
                    if not q.pose_landmarks:
                        continue
                    v = [v for point in q.pose_landmarks[0] for v in (point.x,point.y,point.z,point.visibility)]
                    if live:
                        outputs[j,t,130:] = v
                        outputs[j,t,:130] = c.detect(c.detector,rgb,outputs[j,t,130:].reshape(33,4)).ravel()
                    else:
                        preview[j,t] = v
    tmp = path.with_suffix('.tmp')
    with tmp.open('wb') as stream:
        np.savez(stream,outputs=outputs,preview=preview)
    tmp.replace(path)


def guide(file):
    body = file.read_text('utf8')
    return body[body.index('    public static string FramingHint'):body.index('    void Update()')]


def hints(folder,candidate):
    a,b = guide(OLD).replace('FramingHint','Before'), guide(candidate).replace('FramingHint','After')
    (folder/'Check.csproj').write_text('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup>'
        '<TargetFramework>net8.0</TargetFramework><OutputType>Exe</OutputType></PropertyGroup></Project>')
    (folder/'Check.cs').write_text('''using System;
using System.IO;
using Mathf=System.MathF;
static class Check {
    '''+a+b+'''
    static void Main(string[] args) {
        using var stream = new BinaryReader(File.OpenRead(args[0]));
        using var outp = new StreamWriter(args[1]);
        var pose = new float[132];
        while (stream.BaseStream.Position < stream.BaseStream.Length) {
            for (int i=0;i<132;i++) pose[i] = stream.ReadSingle();
            outp.WriteLine(Before(pose,.75f)+"|"+After(pose,.75f));
        }
    }
}
''',encoding='utf8')
    rows = [np.load(CACHE/f'{p}-{k}.npz')['preview'] for p,k in JOBS]
    zoom = np.concatenate([np.load(c.CACHE/f'{p}-{k}.npy')
                           for p in PEOPLE for k in CODES['words']+CODES['outside']],axis=1)
    assert zoom.shape==(4,6581,262)
    np.vstack((np.array(rows).reshape(-1,132),zoom[:,:,130:].reshape(-1,132))).astype('<f4').tofile(folder/'in.dat')
    run(['dotnet','run','-c','Release','--',folder/'in.dat',folder/'out.txt'],cwd=folder,check=True)
    answers = np.array([s.split('|') for s in (folder/'out.txt').read_text('utf8').splitlines()])
    q = answers[:len(rows)*len(LEVELS)*2].reshape(len(rows),len(LEVELS),2,2)
    def counts(g):
        return [dict(Counter(x if x==y else 'unstable' for x,y in g[:,:,i])) for i in range(2)]
    detail = {str(y):dict(zip(('before','after'),counts(q[:,j]))) for j,y in enumerate(LEVELS)}
    others = answers[len(rows)*len(LEVELS)*2:].reshape(4,-1,2)
    return detail,{str(z):int(sum(r[:,0]!=r[:,1])) for z,r in zip(c.ZOOMS,others)}


def replay(p):
    fold = FOLDS/f'fold{p}.bytes'
    assert digest(fold)==MODEL['folds'][p-1]
    source = [np.load(CACHE/f'{p}-{k}.npz')['outputs'] for k in WORDS+OUTSIDE]
    videos = [v for batch in source for v in batch]
    result = tr.replay(videos,fold,aspect=.75)
    visible = np.array([(v[:,[177,181]].min(1)>=.5).sum()>=8 for v in videos])
    recognized = result['accepted'] & visible
    words = np.repeat(WORDS+OUTSIDE,len(LEVELS))
    known = np.isin(words,WORDS)
    match = result['top'][:,0].astype('U4')==words
    return np.stack([recognized & known & match,recognized & known & ~match,~recognized & known,recognized & ~known,
                     ~visible,[(v[:,1]>0).sum() for v in videos],list(map(len,videos))]).reshape(7,-1,len(LEVELS)).sum(axis=1)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--camera',type=Path,default=ROOT/'unity/Assets/Scripts/SignCamera.cs')
    args = ap.parse_args()
    CACHE.mkdir(parents=True,exist_ok=True)
    if any(not (CACHE/f'{p}-{k}.npz').exists() for p,k in JOBS):
        with ProcessPoolExecutor(6,initializer=c.begin) as pool:
            for i,_ in enumerate(pool.map(track,JOBS),1):
                if i%8==0: print(i,len(JOBS),flush=True)
    code = BASE/'unity/Assets/Scripts/SignRecognizer.cs'
    assert digest(code)==MODEL['classifier']
    with TemporaryDirectory(dir=WORK) as tmp:
        folder = Path(tmp)
        results,changes = hints(folder,args.camera)
        (folder/'Check.cs').write_bytes((BASE/'tools/research/Replay.cs').read_bytes())
        (folder/'SignRecognizer.cs').write_bytes(code.read_bytes())
        run(['dotnet','build','-c','Release','--nologo'],cwd=folder,check=True)
        tr.RUNTIME = folder/'bin/Release/net8.0/Check.dll'
        with ThreadPoolExecutor(3) as pool:
            rows = np.sum(list(pool.map(replay,PEOPLE)),axis=0).T
    for j,key in enumerate(LEVELS):
        results[str(key)]['replay'] = dict(zip(('correct','wrong','uncertain','outside_alarms',
            'insufficient_pose','frames_with_hand','frames'),map(int,rows[j])))
    sig = sha256()
    for p,k in JOBS:
        with np.load(CACHE/f'{p}-{k}.npz') as data:
            for name in ('preview','outputs'):
                sig.update(data[name].astype('<f4').tobytes())
    out = dict(guide_before=sha256(guide(OLD).encode()).hexdigest(),
               guide_after=sha256(guide(args.camera).encode()).hexdigest(),
               inputs=sig.hexdigest(),classifier=MODEL['classifier'],
               groups=results,zoom_changes=changes,words=WORDS,outside=OUTSIDE,people=PEOPLE)
    name = 'framing046.json'
    (WORK/name).write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')
    if (c.HERE/name).exists():
        assert json.loads((WORK/name).read_bytes())==json.loads((c.HERE/name).read_bytes())
    print(json.dumps(results,ensure_ascii=False))


if __name__=='__main__':
    main()
