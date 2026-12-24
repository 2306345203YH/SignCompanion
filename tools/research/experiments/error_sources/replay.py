"""Replay frozen external cases, keeping only decisions and diagnostic numbers on disk."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from hashlib import sha256
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'cross_sources'))
import extended
from extended import probe, read, cv

SOURCES = ['external/final_037.json', 'cross_sources/final037.json', 'cross_sources/extended037.json']


def insert(source, marker, before):
    assert source.count(marker) == 1, marker
    return source.replace(marker, before + '\n        ' + marker)


def instrument(source):
    # Purely observational. Leave the original classifier, public Predict and gates in place.
    split = 'public string GreetingTerm' in source
    thumb_gate = split or 'return top[0] == "9001" && !raisedThumb ? null : top[0];' in source
    assert thumb_gate == ('out bool raisedThumb' in source)
    thumb_field = 'raisedThumb, ' if thumb_gate else ''
    thumb_check = 'if (failed.Count == 0 && top[0] == "9001" && !raisedThumb) failed.Add("thumb");'
    source = insert(source, 'internal string Classify(', '''
    internal object Trace = new { failed = new[]{"body"} };
    ''')
    split_info = ''
    ranks = ''
    if 'bool SupportsHello(' in source:
        source = insert(source, 'bool SupportsHello(', 'internal double? HelloScore; internal object NewCut;')
        source = insert(source, 'return score >= .30;', 'HelloScore=score;')
        source = insert(source, 'bool both = clearLeft', '''
                NewCut = new { cut, left=Segment(0,cut+1,true), right=Segment(cut,frames.Count-cut,false) };''')
        ranks = 'rank = new[]{logits[k],logits[k-1],logits[k-2]}, '
    if split:
        # The two diagnostic halves are also measured on non-greetings. Reviewed
        # records whether the actual classifier reached the production check.
        source = insert(source, 'bool CheckGreeting(', '''
    internal bool Reviewed;
    object Segment(int start, int length, bool left)
    {
        double[] values = Part(start,length);
        if (values == null) return null;
        int target = -1, other = -1, second = -1;
        for (int i=0; i<labels.Length; i++)
        {
            if (labels[i]=="9001") continue;
            bool expected = left ? Greeting(labels[i])!=null : labels[i]=="2092";
            if (!expected) {
                if (other<0 || values[i]>values[other]) other=i;
            } else if (target<0 || values[i]>values[target]) {
                second=target;
                target=i;
            } else if (second<0 || values[i]>values[second]) second=i;
        }
        return new { id=labels[target], score=values[target],
                     next=second<0 ? (double?)null : values[second],
                     other=labels[other], rival=values[other] };
    }
    ''')
        source = insert(source, 'int middle = first + (last-first+1)/2;', 'Reviewed=true;')
        for marker, replacement in [
            ('out int first, out int last)\n    {', 'out int first, out int last, List<int> thumbFrames=null)\n    {'),
            ('raisedThumb = true;', '{ raisedThumb = true; thumbFrames?.Add(i); }'),
            ('float[] feature = Features(frames,', 'var thumbFrames = new List<int>();\n        float[] feature = Features(frames,'),
            ('out int first, out int last);', 'out int first, out int last, thumbFrames);')]:
            assert source.count(marker) == 1, marker
            source = source.replace(marker, replacement)
        source = insert(source, 'if (handFrames < 2 || nearest > maxDistance || score < minScore) return null;', '''
        int mid=first+(last-first+1)/2;
        var parts = new { first, mid, last, thumbFrames,
            left=Segment(0,mid+1,true), right=Segment(mid,frames.Count-mid,false) };''')
        split_info = 'parts, '
    source = insert(source, 'if (feature == null) return null;', '''
        Trace = new { ''' + thumb_field + '''failed = new[]{"feature"} };''')
    source = insert(source, 'if (handFrames < 2 || nearest > maxDistance || score < minScore) return null;', '''
        var failed = new List<string>();
        double joint = logits[k] - .5 * logits[k-1];
        if (handFrames < 2) failed.Add("hand");
        if (nearest > maxDistance) failed.Add("distance");
        if (score < minScore) failed.Add("score");
        if (gap < minGap) failed.Add("gap");
        if (joint < .32) failed.Add("joint");
        ''' + (thumb_check if thumb_gate else '') + '''
        Trace = new { top, handFrames, nearest, gap, joint, ''' + ranks + thumb_field + split_info + '''failed };''' + ('''
        if (failed.Count == 0 && top[0]!="9001" && joint < .36 &&
            logits[k-1] >= .20 && logits[k-1] >= 2 * logits[k-2]) failed.Add("guard");''' if ranks else ''))
    return source


def build(project, folder, *, trace=True):
    assets = project/'unity/Assets'
    folder.mkdir()
    model = assets/'Resources/SignModel.bytes'
    code = assets/'Scripts/SignRecognizer.cs'
    source = code.read_text('utf8')
    if trace:
        source = instrument(source)
    (folder/code.name).write_text(source, encoding='utf8')
    replay = (cv.HERE/'Replay.cs').read_text('utf8')
    assert replay.count('score, retry }') == 1
    fields = 'model.Trace, model.Comparison' if trace else 'model.Comparison'
    split = 'public string GreetingTerm' in source
    if split:
        fields += ', model.GreetingTerm'
        if trace: fields += ', model.Reviewed'
    hello = trace and 'bool SupportsHello(' in source
    if hello: fields += ', model.HelloScore, model.NewCut'
    replay = replay.replace('score, retry }','score, retry, ' + fields + ' }')
    # Length-delimited sequences on one pipe per model. EOF ends the session.
    marker = 'int n = input.ReadInt32();'
    assert replay.count(marker) == 1
    replay = replay.replace(marker, """
while (true)
{
    byte[] size = input.ReadBytes(4);
    if (size.Length == 0) break;
    int n = BitConverter.ToInt32(size);
    model.Reset();
""" + ('    model.Trace = new { failed = new[]{"body"} };\n' if trace else '')
        + ('    model.HelloScore = null; model.NewCut = null;\n' if hello else '')
        + ('    model.Reviewed = false;\n' if trace and split else '')) + '\n}\n'
    (folder/'Replay.cs').write_text(replay, encoding='utf8')
    shutil.copy(model, folder)
    (folder/'Replay.csproj').write_text('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup>'
        '<OutputType>Exe</OutputType><TargetFramework>net8.0</TargetFramework></PropertyGroup></Project>')
    subprocess.run(['dotnet','build','-c','Release','--nologo'], cwd=folder, check=True)
    return {p.name:cv.digest(p) for p in (code,model,assets/'StreamingAssets/catalog/sign_catalog_300.json')}


def cases():
    seen = set()
    for path in SOURCES:
        archive = json.loads((HERE.parent/path).read_text('utf8'))
        assert (archive['fps'],archive['seconds'],archive['size']) == (cv.FPS,cv.WINDOW,[480,640])
        for p in [cv.MODEL,cv.POSE_MODEL,Path(cv.__file__),cv.HERE/'Replay.cs',HERE.parents[1]/'extract_hands.py']:
            assert archive['sha256'][p.name] == cv.digest(p), p
        for r in archive['items']:
            assert r['sha256'] not in seen
            seen.add(r['sha256'])
            yield path, r


def landmarks(frames):
    # Same video-mode detectors and input layout as external/evaluate.py:measure.
    vision = cv.mp.tasks.vision
    options = vision.PoseLandmarkerOptions(
        base_options=cv.mp.tasks.BaseOptions(model_asset_path=str(cv.POSE_MODEL)),
        running_mode=vision.RunningMode.VIDEO,num_poses=1)
    seq = cv.np.zeros((len(frames),262),dtype='<f4')
    with cv.create_detector() as hands, vision.PoseLandmarker.create_from_options(options) as body:
        for i,rgb in enumerate(frames):
            image = cv.mp.Image(image_format=cv.mp.ImageFormat.SRGB,data=rgb)
            pose = body.detect_for_video(image,round(i*1000/cv.FPS))
            if pose.pose_landmarks:
                seq[i,130:] = [v for p in pose.pose_landmarks[0] for v in (p.x,p.y,p.z,p.visibility)]
                seq[i,:130] = cv.detect(hands,rgb,seq[i,130:].reshape(33,4)).ravel()
    return struct.pack('<i',len(seq))+seq.tobytes()


def detect(case):
    path, request, row = case
    raw = read(*request)
    assert sha256(raw).hexdigest() == row['sha256']
    source, windows = cv.decode(raw)
    assert source == row['source']
    return path, row, landmarks(windows['phone'])


def classify(workers, data, verify_trace=False):
    for worker in workers:
        worker.stdin.write(data)
        worker.stdin.flush()
    outputs = [json.loads(worker.stdout.readline()) for worker in workers]
    if verify_trace:
        # Last worker is the same frozen classifier with no diagnostics added.
        plain = outputs.pop()
        assert plain == {k:v for k,v in outputs[-1].items() if k not in ('Trace','Reviewed','HelloScore','NewCut')}
    for result in outputs:
        if result.get('Reviewed'):
            failed = result['Trace']['failed']
            assert failed in ([], ['joint'])
            if result['predict'] == '9001':
                failed.clear()
            else:
                failed.append('parts')
    return outputs


def replay(workers, path, row, data):
    outputs = classify(workers, data, verify_trace=True)
    for idx, result in enumerate(outputs):
        old = row['phone']
        for k in ['n','good','detected','predict','score','retry']:
            if idx == 0 or k in ('n','good','detected'):
                assert result[k] == old[k], (row['key'],k,result[k],old[k])
        assert bool(result['Trace']['failed']) == (result['predict'] is None)
        if result['Comparison']:
            assert result['Comparison'] == result['Trace']['top'][:2] and result['predict'] is None
    return dict(source=path,key=row['key'],expected=row['expected'],sha256=row['sha256'],outputs=outputs)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('projects',nargs='+',type=Path,help='0.3.7 project first, then optional comparison projects')
    parser.add_argument('--report',required=True,type=Path,help='Output JSONL with resumable decisions')
    args = parser.parse_args()
    if len(args.projects) > 9:
        parser.error('Use consecutive snapshots from 0.3.7 through 0.4.5')
    cv.cv2.setNumThreads(1)
    all_rows = list(cases())
    assert len(all_rows) == 255
    with TemporaryDirectory() as tmp, ExitStack() as stack:
        folders = [Path(tmp)/str(i) for i in range(len(args.projects))]
        projects = [build(p,f) for p,f in zip(args.projects,folders)]
        folders.append(Path(tmp)/'plain')
        plain = build(args.projects[-1],folders[-1],trace=False)
        assert plain == projects[-1]
        archive = json.loads((HERE.parent/SOURCES[0]).read_text('utf8'))
        assert all(archive['sha256'][k] == v for k,v in projects[0].items())
        versions = dict(mediapipe=cv.mp.__version__,av=cv.av.__version__,opencv=cv.cv2.__version__)
        assert versions == archive['versions']
        header = dict(projects=projects,versions=versions,replay=cv.digest(Path(__file__)),
                      sources={s:cv.digest(HERE.parent/s) for s in SOURCES})
        report = args.report
        if not report.exists():
            report.write_text(json.dumps(header)+'\n',encoding='utf8')
        first,*done = report.read_text('utf8').splitlines()
        assert json.loads(first) == header
        assert len(done) <= len(all_rows)
        baseline = (HERE/'results044.jsonl').read_bytes()
        assert sha256(baseline).hexdigest() == 'c2c44362e470b4b68d70c9a595e2a2b5db934c67bbd84ab1a9f48bf4b1633258'
        previous, *history = map(json.loads, baseline.splitlines())
        shared = min(len(previous['projects']),len(projects))
        assert projects[:shared] == previous['projects'][:shared]
        assert len(history) == len(all_rows) and previous['sources'] == header['sources']
        assert previous['versions'] == header['versions']

        def verify(item, index):
            expected = history[index]
            assert len(item['outputs']) == len(projects)
            assert dict(item,outputs=item['outputs'][:shared]) == dict(
                expected, outputs=expected['outputs'][:shared]), item['key']

        for index, line in enumerate(done):
            verify(json.loads(line), index)
        workers = [stack.enter_context(subprocess.Popen(
            ['dotnet',folder/'bin/Release/net8.0/Replay.dll',folder/'SignModel.bytes'],
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,cwd=folder)) for folder in folders]
        count = len(done)
        urls, directory = {}, {}
        with report.open('a',encoding='utf8') as out, ThreadPoolExecutor(4) as pool:
            for group in SOURCES:
                batch=[]
                for path,row in all_rows[len(done):]:
                    if group != path: continue
                    k=row['key']
                    if path==SOURCES[0]:
                        if not urls: urls=read(lambda: {i:u for i,_,u in cv.sources(False)})
                        request=(cv.get,urls[k])
                    else:
                        if not directory: directory=read(probe.directory)
                        request=(probe.read_file,directory[f'csl-lex/videos/{k}.mp4'])
                    batch.append((path,request,row))
                for sample in pool.map(detect,batch):
                    item = replay(workers,*sample)
                    verify(item, count)
                    count += 1
                    print(json.dumps(item,ensure_ascii=False), file=out, flush=True)
                    print(item['key'],item['expected'],item['outputs'][-1]['Trace'],flush=True)
        assert count == len(all_rows)
        for worker in workers:
            worker.stdin.close()
            if worker.wait() != 0:
                raise subprocess.CalledProcessError(worker.returncode,worker.args)
