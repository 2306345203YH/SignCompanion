"""Compare packaged Unity resources, source videos and the evaluated model byte for byte."""
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile, ZIP_STORED
import json

root=Path(__file__).resolve().parents[1]
assets=root/'unity/Assets'
streams=assets/'StreamingAssets'
apk=root/'unity/build/ChineseSignCompanion.apk'
report=json.loads((root/'tools/research/evaluation.json').read_text('utf8'))
with ZipFile(apk) as z:
    assert z.testzip() is None
    assert 'lib/arm64-v8a/libmediapipe_tasks_jni.so' in z.namelist()
    assert any(b'com/syfanyi/signcompanion/HandTracker' in dex and b'beginCapture\0' in dex
               for dex in (z.read(i) for i in z.namelist() if i.endswith('.dex')))
    assert any(b'com/syfanyi/signcompanion/SignVoice' in dex and b'android/speech/tts/TextToSpeech' in dex
               for dex in (z.read(i) for i in z.namelist() if i.endswith('.dex')))
    rig=assets/'Resources/LocalCharacter/Rig.bytes'
    required=['SignMotion.bytes','5584.mp4']
    if rig.is_file():
        required.append('LocalCharacter/Rig.bytes')
    else:
        print('SKIP private character comparison: no local Rig.bytes')
    for name in required:
        data=(assets/'Resources'/name).read_bytes()
        assert any(data in z.read(i) for i in z.infolist()
                   if len(data)<=i.file_size<len(data)+1024),name
    print('Resources PASS',', '.join(required),'and Android TTS')
    for f in streams.rglob('*'):
        if not f.is_file() or f.suffix=='.meta': continue
        dest='assets/'+f.relative_to(streams).as_posix()
        assert z.read(dest)==f.read_bytes(),dest
        if f.suffix=='.task':
            assert z.getinfo(dest).compress_type==ZIP_STORED
        if f.parent.name=='catalog':
            assert (root/'content'/f.name).read_bytes()==f.read_bytes(),f.name
    model=(assets/'Resources/SignModel.bytes').read_bytes()
    assert sha256(model).hexdigest()==report['model_sha256']
    assert sha256((assets/'Scripts/SignRecognizer.cs').read_bytes()).hexdigest()==report['classifier_sha256']
    assert any(model in z.read(i) for i in z.infolist() if len(model)<i.file_size<len(model)+1024)
    catalog=json.loads(z.read('assets/catalog/sign_catalog_300.json'))['records']
    assert len(catalog)==len({e['term'] for e in catalog})==300
    mapped={e['recognition_id'] for e in catalog if e['recognition_id']}
    assert mapped==set((root/'tools/research/labels.txt').read_text().split())
    resources=z.read('assets/bin/Data/sharedassets0.resource')
    files={e['video_file'] for e in catalog if e['video_status']=='reference'}
    side=json.loads(z.read('assets/catalog/side_views.json'))['views']
    assert {r['recognition_id'] for r in side}=={
        '9001','1925','2092','1325','1404','1188','5742','2310','6654','1902','5094',
        '0488','3386','5291','0881','1928','3587','0963','1931','3993','6254','1887','4542','1201','2462','6450','5648','1830','0109','2441','6514','3185','0198','0356',
        '3903','3153','2102','1284','2308','5984','1682',
        '1224','3645','1406','0317','4910','0999','3388','1879','0396','2832','1597','0869','6105','0911','2694','2455','5610','2498','2958','5554','5877','4652'}
    assert all(r['recognition_id'] in mapped and r['frames']>0 for r in side)
    phrases=json.loads(z.read('assets/catalog/phrases.json'))['records']
    assert len(phrases)==15 and len({e['term'] for e in catalog+phrases})==315
    assert sum(e['frames'] for e in phrases)==254
    senses=json.loads(z.read('assets/catalog/senses.json'))['records']
    assert len(senses)==4 and len({e['term'] for e in catalog+phrases+senses})==319
    assert {e['term']:e['recognition_id'] for e in senses}=={'什么':'0109','快':'0477','客户':'5648','数量':'6304'}
    for e in senses:
        assert any(e['recognition_id']==r['recognition_id'] and e['video_file']==r['video_file'] and
                   e['signer']==r['signer'] for r in catalog)
    for e in phrases:
        assert not e['recognition_id'] and sha256((assets/e['video_file']).read_bytes()).hexdigest()==e['sha256']
        files.add(e['video_file'])
    files.update(r['video_file'] for r in side)
    assert len(side)==63 and sum(r['frames'] for r in side)==1021
    assert len(files)==340
    for name in files:
        assert (assets/name).read_bytes() in resources,name
    assert resources.count(b'ftypisom')==len(files)
    print('APK resources PASS',len(files),'MP4',len(catalog),'entries',len(phrases),'phrases',len(senses),'shared terms',len(mapped),'labels')
print('SHA-256',sha256(apk.read_bytes()).hexdigest())
