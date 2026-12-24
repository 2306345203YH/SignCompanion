"""Verify each release against its own references and compare every sampled window offline."""
import csv
from collections import Counter
import sys
from hashlib import sha256
import json
import math
from pathlib import Path

here = Path(__file__).resolve().parent
manifest = here / "windows.csv"
expected = list(csv.DictReader(manifest.read_text("utf8").splitlines()))


def read_release(version, digest, camera):
    report = here / f"clinic{version}.json"
    assert sha256(report.read_bytes()).hexdigest() == digest, report
    data = json.loads(report.read_text("utf8"))
    prior = json.loads((here.parent / f"external/final_{version}.json").read_text("utf8"))
    assert all(data["sha256"][name] == value for name, value in prior["sha256"].items())
    assert data["versions"] == prior["versions"]
    assert data["sha256"]["SignCamera.cs"] == camera
    return data


old = read_release("035", "891e979ef4f22bc23bc66505d36e5671194cb4dace78de57d9f606c16fcce9b9",
                   "ba109792eb2f04598fdfad05b8806d6f34a064d2933de665d9f6cbec1920833e")
archive = read_release("036", "f954ccaa4ed69f7c1275570a08ef5c648bb4dad2312193c6b4131a3ca885078d",
                       "797a98764b888f4fa4d33922676ffc6394748b97a3d7245002440beab9fafc0a")
latest = read_release("037", "0c95523253b99ecbe7f70a2a7ee8a2a4e4d3aa91c9107645d23499618fc92794",
                      "4f93cb96dd04de3727a23f1167bd330d99d53ed3e55ad9cd9b1d7da96d267af7")
hashes = archive["sha256"]
assert old.keys() == archive.keys() and old["sha256"].keys() == hashes.keys()
assert {key for key in archive if archive[key] != old[key]} == {"sha256"}
assert {name for name in hashes if hashes[name] != old["sha256"][name]} == {
    "SignCamera.cs", "SignRecognizer.cs", "sign_catalog_300.json"}
assert latest.keys() == archive.keys() and latest["sha256"].keys() == hashes.keys()
assert {key for key in latest if latest[key] != archive[key]} == {"sha256", "items"}
assert {name for name in hashes if hashes[name] != latest["sha256"][name]} == {
    "SignCamera.cs", "SignModel.bytes", "sign_catalog_300.json"}
assert hashes["windows.csv"] == "c20c8046156ec945d804d89438292c2092adabfa36c77fdf34f7292b3501632c"
for f in (manifest, here / "greetings.py", here.parent / "external/Replay.cs", here.parent / "external/evaluate.py"):
    assert hashes[f.name] == sha256(f.read_bytes()).hexdigest(), f
assert archive["metadata_sha256"] == "5803628d13dcaab980d5bca0f16902085632c585f625d19a5ab9ed9a6f3d6c3a"
assert (archive["target"], archive["size"], archive["seconds"], archive["pad"], archive["fps"]) == (
    "9001", [480, 640], 3.6, 0.4, 12)
assert len(archive["items"]) == len(set(x["sha256"] for x in expected)) == 5
windows = ("phone", "context", "core")
for item, current, mark in zip(archive["items"], latest["items"], expected, strict=True):
    assert current.keys() == item.keys()
    assert all(current[k] == item[k] for k in item if k not in windows)
    for key in windows:
        before, after = item[key], current[key]
        assert 0 <= after["score"] <= 1
        assert after == dict(before, score=after["score"])
        assert (after["score"] != before["score"]) == (after["good"] >= 8)
    assert (item["row"], item["sha256"], item["term"]) == (int(mark["row"]), mark["sha256"], mark["term"])
    core, ctx, phone = (item[k] for k in ("core", "context", "phone"))
    assert int(mark["first"]) == core["frames"][0] and int(mark["last"]) >= core["frames"][-1]
    assert phone["n"] == 44 and 0 <= phone["start"] <= ctx["start"] < ctx["stop"] <= phone["stop"]
    assert math.isclose(ctx["start"], core["start"] - 0.4, abs_tol=1e-6)
    assert math.isclose(ctx["stop"], core["stop"] + 0.4, abs_tol=1e-6)
    start = max(0, min((core["start"] + core["stop"] - 3.6) / 2, item["source"]["seconds"] - 3.6))
    assert math.isclose(phone["start"], start, abs_tol=2e-6)
    assert math.isclose(phone["stop"], start + 3.6, abs_tol=2e-6)
    for result in (core, ctx, phone):
        n, frames = result["n"], result["frames"]
        assert len(frames) == n and frames == sorted(set(frames))
        assert 1 <= frames[0] <= frames[-1] <= item["source"]["frames"]
        assert 0 <= result["good"] <= n and 0 <= result["detected"] <= n
        assert len(bytes.fromhex(result["rgb_sha256"])) == 32
        if result["good"] < 8:
            assert result["predict"] is None
        if result["predict"] is None:
            assert result["retry"] and not result["terms"]
        if result["predict"] == "9001":
            assert set(result["terms"]) == {"你好", "您好"}
path = here / 'clinic038.json'
assert sha256(path.read_bytes()).hexdigest() == '18b361ecf1974ffdcf2c81322cb3a73a6e399bec4448c221c9bb107711a639bc'
candidate = json.loads(path.read_text('utf8'))
assert candidate.keys() == latest.keys()
assert {key for key in candidate if latest[key]!=candidate[key]} == {'sha256','items'}
replay = here.parent/'error_sources/results039.jsonl'
assert sha256(replay.read_bytes()).hexdigest() == 'd643025f180260959eb5a08984a1580661f4751793ffde2770dc6ce7ef48dbcd'
projects = json.loads(replay.read_text('utf8').splitlines()[0])['projects']
assert candidate['sha256'] == dict(latest['sha256'], **projects[1])
path = here / 'clinic039.json'
assert sha256(path.read_bytes()).hexdigest() == 'c000097d139ebc9a9ba782bbce03582b9f3f17b8a605bb13d6cc1a491676ac81'
current = json.loads(path.read_text('utf8'))
assert candidate.keys() == current.keys()
assert {key for key in candidate if candidate[key]!=current[key]} == {'sha256','items'}
assert current['sha256'] == dict(candidate['sha256'], **projects[2])
path = here / 'clinic040.json'
assert sha256(path.read_bytes()).hexdigest() == '8491e0c4d16ce0a29d4990488619acb33fe5d9d81180ccfb51feae33ad12aeb0'
release = json.loads(path.read_text('utf8'))
assert release.keys() == current.keys()
assert all(release[k] == current[k] for k in current if k not in ('items','sha256'))
files = ['Scripts/SignRecognizer.cs','Resources/SignModel.bytes','StreamingAssets/catalog/sign_catalog_300.json']
assets = here.parents[3]/'unity/Assets'
paired040 = here.parent/'error_sources/results040.jsonl'
assert sha256(paired040.read_bytes()).hexdigest() == 'e09b841225d60eea91311f3d4a4fbfba8f9bee843fa7bc0516d9a3a2d9e2bc6c'
assert release['sha256'] == dict(current['sha256'], **json.loads(paired040.read_text('utf8').splitlines()[0])['projects'][3])
for start, end, version in ((latest,candidate,8), (candidate,current,9), (current,release,10)):
    for before,after in zip(start['items'],end['items'],strict=True):
        assert before.keys() == after.keys()
        assert all(before[k] == after[k] for k in before if k not in windows)
        for key in windows:
            previous, new = before[key],after[key]
            assert 0 <= new['score'] <= 1
            assert (previous['score'] != new['score']) == (previous['good'] >= 8)
            if version == 10 and previous['good'] >= 8:
                assert new['score'] < previous['score']
            expected = dict(previous,score=new['score'])
            if key == 'core' and version == 8 and after['row'] == 106:
                assert previous['retry'] == '动作未确定，请完整做一次并放下双手'
                expected['retry'] = '尚未确认，可对照下方示范或重试'
            if key == 'core' and version == 9 and after['row'] in (106,497):
                expected.update(predict=None, terms=[], retry='动作未确定，请完整做一次并放下双手')
            assert new == expected, (version,after['row'],key)
path = here / 'clinic041.json'
assert sha256(path.read_bytes()).hexdigest() == '1d129efdf2c5541ea9f6f87f168123ddc064be48f3010b5e276224e0aafeed59'
updated = json.loads(path.read_text('utf8'))
assert updated.keys() == release.keys()
assert all(updated[k] == release[k] for k in release if k not in ('items','sha256'))
paired041 = here.parent/'error_sources/results041.jsonl'
assert sha256(paired041.read_bytes()).hexdigest() == '3411f85334c78e5f0bcec2a9ff81353b04aa5d9149d3e72ce320d6e7742b9d64'
assert updated['sha256'] == dict(release['sha256'], **json.loads(paired041.read_text('utf8').splitlines()[0])['projects'][4])
path = here / 'clinic042.json'
assert sha256(path.read_bytes()).hexdigest() == '66424276b8822e97d056102ee9c84411c3d07fd20f65f758b3320c332ed72fef'
next_release = json.loads(path.read_text('utf8'))
assert next_release.keys() == updated.keys()
assert all(next_release[k] == updated[k] for k in updated if k not in ('items','sha256'))
paired042 = here.parent/'error_sources/results042.jsonl'
assert sha256(paired042.read_bytes()).hexdigest() == '1c2c041e012c98104e1c7ad13e74ca230d301f0fed8ac99cdd09473d5bac756e'
header = json.loads(paired042.read_text('utf8').splitlines()[0])
updated_hashes = dict(updated['sha256'], **header['projects'][5])
updated_hashes['SignCamera.cs'] = '98994f8c150bec68c0a02d8c9913990e9855f2892c5a8d86050da822644ed5cc'
assert next_release['sha256'] == updated_hashes
path = here / 'clinic043.json'
assert sha256(path.read_bytes()).hexdigest() == 'c7f983066ec30a12a4721ae27dd25af0194feb29029e28bb885fc57855135ce5'
current_release = json.loads(path.read_text('utf8'))
assert current_release.keys() == next_release.keys()
assert all(current_release[k] == next_release[k] for k in next_release if k not in ('items','sha256'))
paired043 = here.parent/'error_sources/results043.jsonl'
assert sha256(paired043.read_bytes()).hexdigest() == 'b088dd553572ba03bc1a358511ccb52235e6cc1756d072f24f259f4d7bcd3df9'
header043 = json.loads(paired043.read_text('utf8').splitlines()[0])
assert current_release['sha256'] == dict(next_release['sha256'], **header043['projects'][6])
path = here / 'clinic044.json'
assert sha256(path.read_bytes()).hexdigest() == 'e34b8fda9f015ed1f0788cb40023bbe0b77876f51f299b80b02baf0a13405880'
latest044 = json.loads(path.read_text('utf8'))
assert latest044.keys() == current_release.keys()
assert all(latest044[k] == current_release[k] for k in current_release if k!='sha256')
paired044 = here.parent/'error_sources/results044.jsonl'
assert sha256(paired044.read_bytes()).hexdigest() == 'c2c44362e470b4b68d70c9a595e2a2b5db934c67bbd84ab1a9f48bf4b1633258'
header044 = json.loads(paired044.read_text('utf8').splitlines()[0])
assert latest044['sha256'] == dict(current_release['sha256'], **header044['projects'][7])
path = here / 'clinic045.json'
assert sha256(path.read_bytes()).hexdigest() == '86a395d60be3e715a8bea97bf1f5ee8733e4ef8c0023579eeb1f20c9a0feed5f'
latest045 = json.loads(path.read_text('utf8'))
assert latest045.keys() == latest044.keys()
assert all(latest045[k] == latest044[k] for k in latest044 if k not in ('items','sha256'))
paired045 = here.parent/'error_sources/results045.jsonl'
assert sha256(paired045.read_bytes()).hexdigest() == 'c198d69bb0da4a24df11d2c28058426c9997668d427ebb56881a1a2b4931095e'
header045 = json.loads(paired045.read_text('utf8').splitlines()[0])
assert latest045['sha256'] == dict(latest044['sha256'], **header045['projects'][8])
snapshot = here.parents[3]/'.work/before_046/unity/Assets'
if snapshot.exists():
    for name in files+['Scripts/SignCamera.cs']:
        assert latest045['sha256'][Path(name).name] == sha256((snapshot/name).read_bytes()).hexdigest()
catalog = json.loads((assets/'StreamingAssets/catalog/sign_catalog_300.json').read_text('utf8'))['records']
for start,end in ((release,updated),(updated,next_release),(next_release,current_release),(latest044,latest045)):
    for before,after in zip(start['items'],end['items'],strict=True):
        assert before.keys() == after.keys()
        assert all(before[k] == after[k] for k in before if k not in windows)
        for key in windows:
            previous, new = before[key],after[key]
            assert 0 <= new['score'] <= 1 and bool(new['retry']) == (new['predict'] is None)
            assert new == dict(previous, **{k:new[k] for k in ('score','predict','terms','retry')})
            if new['predict'] is not None:
                assert new['terms'] and new['terms']==[r['term'] for r in catalog if r['recognition_id']==new['predict']]
            else:
                assert not new['terms']
            if new['good'] < 8:
                assert new == previous
print("Versions 0.3.5 through 0.4.5 share 15 windows. Counts for 0.4.5")
for key in windows:
    results = [item[key] for item in latest045["items"]]
    found = sum(r["predict"] == "9001" for r in results)
    retry = sum(r["predict"] is None for r in results)
    print(key, "greeting", found, "retry", retry, "other", len(results) - found - retry,
          "insufficient", sum(r["good"] < 8 for r in results),
          "hand", sum(r["detected"] for r in results), "total", sum(r["n"] for r in results))

sys.path.insert(0,str(here.parent/'error_sources'))
from check import score
checks = (
    ('042',next_release,'41a0da2bad317713b6e7f9ed09625ba8cbbcb71efc9e36135e84f14ddb434f74',header['replay']),
    ('043',current_release,'6ebbf64708ed81bac03b13299df297eb6540b32ea0241dda059d9f94562ec205',header043['replay']),
    ('044',latest044,'db3d516b9824157f4badcbaccb1b34ff2fabde5c5c927afd50e4a63fbbfa045e',header044['replay']),
    ('045',latest045,'a2c530362772b562c041e4bbdac27716607955afa8e886bc563826c382b73225',
     sha256((here.parent/'error_sources/replay.py').read_bytes()).hexdigest()),
)
for version,report,digest,script in checks:
    diagnostic = here / f'trace{version}.json'
    assert sha256(diagnostic.read_bytes()).hexdigest() == digest
    trace = json.loads(diagnostic.read_text('utf8'))
    assert trace['source'] == sha256((here / f'clinic{version}.json').read_bytes()).hexdigest()
    script_hash = sha256((here / 'diagnose.py').read_bytes()).hexdigest() if version == '045' else (
        'f60cde3853ebe836c99da4fb2b666801d6eeaaa71143d51ed7dc39333154362d')
    assert trace['diagnostic'] == script_hash
    assert trace['replay'] == script
    if version == '045':
        assert all(w['HelloScore'] is w['NewCut'] is None and not w['Reviewed'] and
                   not w['Comparison'] and w['predict'] is None for w in trace['windows'])
    if version == '044':
        previous = json.loads((here/'trace043.json').read_bytes())
        assert trace['windows'] == previous['windows']
        assert not any(w['Reviewed'] for w in trace['windows'])
    control = [(i,k) for i in report['items'] for k in windows]
    for result,(item,key) in zip(trace['windows'], control, strict=True):
        assert result['row'] == item['row'] and result['window'] == key
        assert all(result[name] == item[key][name] for name in ('n','good','detected','predict','retry','score'))
        assert result['n'] == result['good']
        assert (result['Trace']['failed'] == ['body']) == (result['good'] < 8)
        assert bool(result['Trace']['failed']) == (result['predict'] is None)
        if result['good']>=8:
            score((item['row'],key),'9001',result,Counter(),thumb_gate=True,split=True,extended=version=='045')
        else:
            assert result['GreetingTerm'] is None and result['Reviewed'] is False
            if version == '045':
                assert result['HelloScore'] is result['NewCut'] is None
    print(version, '15 production windows matched diagnostic replay')
