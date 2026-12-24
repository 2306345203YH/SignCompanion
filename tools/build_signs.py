"""Create the Android test catalog from indexed NationalCSL-DP camera frames."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
import csv, json, re, shutil, subprocess, zipfile
import numpy as np
import cv2

parser = ArgumentParser(description=__doc__)
parser.add_argument('--phrases-only', action='store_true', help='Rebuild only the supplementary phrase clips and manifest')
args = parser.parse_args()
assets = Path('unity/Assets')
out = assets/'CSL'
out.mkdir(exist_ok=True)
index = json.loads(Path('content/official/word_index.json').read_text(encoding='utf8'))
records = index['records']
assert len(records)==len({r["term"] for r in records})==len({r["id"] for r in records})==300
supplement = {
    '辛苦了':('alias',['0911'],['辛苦'],'辛苦 · 慰劳对方时使用'),
    '麻烦你':('alias',['2133'],['麻烦'],'麻烦 · 用于请对方帮忙'),
    '打扰了':('alias',['4923'],['打扰'],'打扰 · 用于礼貌地引起注意'),
    '晚安':('sequence',['1406','0264'],['晚上','安'],'分词示范'),
    '房间':('alias',['5726'],['家'],'双手搭成屋顶，房的含义'),
    '请慢走':('sequence',['3903','0369','1887'],['请','慢','走'],'分词示范'),
    '客厅':('alias',['5648'],['客户'],'双掌向上前后交替，再搭屋顶，与客户同形'),
    '不客气':('sequence',['5089','0927'],['客气','不'],'回应感谢，分词示范'),
    '十二月':('excerpt',['5400'],['十二月'],'截取腊月的月份动作，第 9 至 16 帧'),
}
streams = {e['term']:e for e in json.loads(Path('content/csl_streams.json').read_text(encoding='utf8'))}
# Prefer demonstrations with trackable hands in the encoded, isolated clip.
signers = {
    '3153':'07', '1682':'05',
    '0477':'04', '0109':'07', '0526':'02', '2441':'05', '6514':'05', '3185':'05',
    '5094':'05', '1925':'05', '1719':'08', '5373':'05', '3645':'07',
    '1996':'04', '6645':'05', '2979':'03', '5291':'07', '1779':'07',
    '5610':'05', '6664':'04', '0356':'02', '2488':'08', '2102':'04',
    '2092':'05', '6450':'05', '5648':'05', '1830':'04', '1201':'01', '3672':'02', '4639':'06', '3439':'07', '0317':'08',
    '1962':'08', '3993':'01', '2455':'08', '1325':'05', '1404':'05',
    '0881':'04', '1188':'05', '5716':'07', '5742':'05', '2310':'05',
    '6654':'05', '1928':'07', '5051':'07', '1902':'07', '0963':'02', '1931':'02',
}
sequence_signers = {'你好':'05','您好':'05','蔬菜':'02','下午好':'07','生日快乐':'07','我爱你':'07','时间表':'02'}
motion_notes = {
    '可以':'掌心向外立起，四指弯一下，配合肯定表情',
    '能':'表示能够，掌心向外，四指弯一下',
    '会':'并指触额再向前伸，会议请查开会',
    '二':'食指和中指分开，示范中两指向上',
    '辛苦了':'慰劳对方，拳靠左臂，再到嘴边捻指',
    '累':'右拳往左肘窝处捶一下，头偏向一旁',
    '请':'双掌朝上，同时移向一侧',
    '生病':'左掌朝上，右手并指按左手腕内侧',
    '医院':'拇指和食指在额前交叉，再用双手搭成屋顶',
    '医生':'拇指和食指在额前交叉成十字',
    '报警':'双掌上下相对，从嘴前向前上方移，再在额前开合手指',
    '药':'拇指和食指捏圈，从嘴边移向喉部',
    '疼':'拇指和食指相捏，在嘴边左右晃，做出难受的表情',
    '三':'中指、无名指和小指伸直分开，保持手形',
    '卫生间':'拇指和食指弯曲，另三指直立，掌心朝前，左右轻晃',
    '厕所':'拇指和食指弯曲，另三指直立，掌心朝前，左右轻晃',
    '马上':'表示立刻，拇指和食指捏圈，快速向一侧划动',
    '快一点':'表示迅速，拇指和食指捏圈，快速向一侧划动',
    '哪里':'竖起食指左右摆动，配合疑问表情，和“什么”同形',
    '学生':'左手竖起拇指，右手用小指外侧碰左手指背两次',
    '他们':'食指指向侧方，再并指掌心朝下，水平转半圈',
    '困':'掌心朝自己，张开五指向前握拳，同时低头闭眼',
    '睡觉':'手掌贴脸，头向手掌一侧轻靠，闭上眼睛',
    '好':'拇指竖起并保持，其余四指弯曲',
    '同事':'食中指分开向前，再用右拳轻击左拳',
    '喜欢':'拇指食指弯曲，向下巴点两下并微微点头',
    '不喜欢':'拇指从嘴角向前下划两次并摇头，片中次数不清',
    '我爱你':'先指自己，右手轻抚左拇指，再指向对方',
    '时间表':'右食指向下转，双手搭成方格，右手下移',
    '菜':'五指撮合，指尖朝上，手稍抬起时张开',
    '蔬菜':'撮指上移并张开，做两次。示范重复同一段',
    '生日快乐':'打完「生日」，双手掌心向上提两次',
    '下午好':'食指向下，五指张开再竖拇指',
    '早上好':'五指撮合，向上划弧张开，再竖拇指',
    '晚上好':'四指向拇指合拢，再竖拇指',
    '晚安':'四指合向拇指，再平掌下按',
    '不可以':'表示外界禁止，食指向下甩',
    '不能':'表示自身条件不允许，小指向下甩',
    '星期一':'左手立掌，右手食指碰左手掌心',
    '一月':'左食指横伸，右食指在下方撇动',
    '十二月':'左手食指中指先叠再分，右食指在下方撇动',
    '上班':'先向上指，再用右拳敲左拳',
    '下班':'先向下指，再用右拳敲左拳',
    '第一':'右食指碰左拇指再向上移',
    '第二':'表示其次，右食指敲左食指尖',
    '是':'食指和中指相叠，指尖朝前上方，向下一顿',
    '价格':'问价先表示钱，再用五指交替点动表示多少',
    '钱':'左拇指和食指捏圈，右食指点一下左拇指',
    '付款':'先表示钱，再掌心向上向前送',
    '灯':'五指朝下，先撮合再张开',
    '千':'伸出食指，在空中写千，表示一千',
    '爸爸':'父亲，拇指贴近嘴唇',
    '妈妈':'母亲，食指竖起贴近嘴唇',
    '恭喜':'庆贺时双手作揖',
    '祝福':'作揖后，拇指和食指弯曲靠近下巴',
    '不是':'食指和中指相叠，左右摇两下，片中次数不清',
    '我':'食指指向自己的胸口',
    '你':'手背向上，食指指向对方',
    '那里':'食指朝所指地点点两下，中间稍收回',
    '起床':'左掌平托，右手伸拇指和小指，由平躺翻到立起',
    '危险':'左食指朝前，右手伸拇指和小指，小指抵住左食指左右摆动',
    '洗澡':'五指张开，双手在胸前交替上下擦动',
    '身体':'双掌贴胸，一起向下移一次',
    '难过':'伤心时低头，手虚握拳在胸前绕一圈',
    '害怕':'五指弯曲朝胸前按动，注意惊惧表情',
    '五':'示范中掌心向外，五指张开停住',
    '八':'拇指和食指张开，其余三指收拢',
    '他':'伸食指指向侧方第三人，性别依语境',
    '她':'同「他」，伸食指指向侧方第三人',
    '多少':'问数量，掌心朝自己，五指分开，指尖交替点动',
    '对不起':'并指到额侧，再伸小指向胸前点几下',
    '帮助':'双掌朝外，斜向前按两下',
    '热':'表示炎热，张开手指从额前向外抹',
    '高兴':'掌心向上，双手同时上提两次',
    '开心':'同「高兴」，双手掌心向上，同时上提两次',
    '想':'表示思考，食指在太阳穴旁绕圈',
    '知道':'食指在太阳穴旁点两下',
    '明白':'同「知道」，食指在太阳穴旁点两下',
    '贵':'拇指和食指先靠拢，落到另一手掌上时张开',
    '重要':'食指伸直，拇指收在食指根部，手背向下落到掌上',
    '买':'右手背轻拍左掌，再向自己收回',
    '卖':'右手背轻拍左掌，再向外送出',
    '容易':'拇指伸出，食指在太阳穴旁向下弯两次',
    '头':'食指指一下头部',
    '完成':'双掌立起，指尖向拇指收拢，再向下甩开',
    '结束':'同「完成」，双掌立起，收指后向下甩开',
    '全部':'双手向下划弧，掌心转向上，手腕靠拢',
    '我们':'先指自己，再掌心朝下横着划半圈',
    '走路':'食指和中指向下，交替向前走',
    '明天':'食指从太阳穴旁向前移',
    '你们':'食指先指向对方，再并指横划半圈',
    '嘴':'张口，食指沿嘴部绕一圈',
    '水':'食指尖贴下唇，表示少量水',
    '要':'掌心朝上向自己收一下，也可表示需要',
    '想要':'表示想得到，掌心向上收一下',
    '需要':'掌心向上，向自己轻收两下',
    '吃饭':'食指和中指像筷子一样往嘴边拨',
    '饭':'表示进餐，用两指往嘴边拨',
    '喝水':'手像握住杯子，模拟喝水',
    '休息':'双手交叉贴胸，手背向外',
    '休假':'同「休息」，双手交叉贴胸',
    '昨天':'竖起食指向头侧后方划去',
    '刚才':'捏指向后动两下，注意重复动作',
    '现在':'双掌朝上，轻轻向下移',
    '十':'食指和中指相叠停住，注意与「是」区分',
    '一':'在身前竖起食指',
    '回家':'向外挥手再搭屋顶，表示即将回家',
    '工作':'先搭工字再碰拳，也可表示上班',
    '车站':'转方向盘后两指立在掌上，指汽车站',
    '没关系':'双手套环再拉开两次，表示不要紧',
    '小心':'先捏拇指和小指，再用双手比心',
    '自己':'食指立在左胸旁，片中碰胸次数不清',
    '手机':'手在耳旁做接听动作，也可指打手机',
    '麻烦你':'在嘴前弯指点动，用于请求帮忙',
    '这里':'在身前向下指点两次',
    '有':'掌心朝上，食指内弯，片中次数不清',
    '没有':'五指捏成圈，左右晃动',
}
for r in records:
    if r['term'] in supplement:
        r['kind'],r['clips'],r['glosses'],r['note']=supplement[r['term']]
    if r['term'] in ['你好','您好']:
        r['note']='先指向对方，再竖起拇指'
    if r['term']=='谢谢': r['note']='拇指向前弯动两次'
    if r['term']=='感冒': r['note']='拇指和食指张开，对着鼻子向下甩两次'
    if r['term']=='再见': r['note']='举手，手掌向外左右挥动'
    if r['term'] in motion_notes: r['note']=motion_notes[r['term']]
    r['gloss']=' · '.join(re.sub(r'\d-\d$', '',g) for g in r['glosses'])
    r['video_status']='reference' if r['clips'] else 'missing'
    r['review_status']='pending_signer_review'
    r['license_status']='NationalCSL-DP v3 / research preview' if r['clips'] else ''
    r['video_file']='CSL/'+'-'.join(r['clips'])+'.mp4' if r['clips'] else ''
    r['signer']='01' if r['clips'] else ''
    if r['term'] in sequence_signers: r['signer']=sequence_signers[r['term']]
    if r['kind'] in ('exact','alias') and r['clips'][0] in signers:
        r['signer']=signers[r['clips'][0]]
    if r['kind']=='excerpt': r['signer']='03'
    r['recognition_id']=r['clips'][0] if r['kind'] in ('alias','exact') else ('9001' if r['term'] in ('你好','您好') else '')
    if not r['clips'] and r['term'] in streams:
        item=streams[r['term']]
        r.update(kind='online',video_status='online',video_file=item['stream'],license_status='External reference only',
                 note='公益手语 · 在线数字人示范',gloss=item['title'])

def encode(r,folder='.work/csl',destination=assets):
    frames=[]
    for key in r['clips']:
        source=Path(folder,str(int(r['signer'])),key+'.zip')
        with zipfile.ZipFile(source) as z:
            names=sorted(z.namelist())
            assert names==[f'{i+1:05}.jpg' for i in range(len(names))]
            if r['kind']=='excerpt':
                assert key=='5400' and len(names)==20
                names=names[8:16]
            seq=[cv2.imdecode(np.frombuffer(z.read(n),np.uint8),1) for n in names]
            assert all(f.shape==(256,256,3) for f in seq)
            if r['clips']==['1925','2092']:
                # The thumbs-up starts two frames later in the left camera.
                if key=='1925': seq=seq[3:9]
                else: seq=seq[5:14] if folder=='.work/csl_left' else seq[3:12]
            elif len(r['clips'])>1:
                # Shorten rests between isolated words, leaving one frame before/after motion.
                pose=np.load(f".work/pose/{int(r['signer'])}/{key}.npy")
                active=np.flatnonzero(pose[:,[15,16],1].min(axis=1)<.72)
                if len(active): seq=seq[max(0,active[0]-1):active[-1]+2]
            frames.extend(seq)
    target=destination/r['video_file']
    subprocess.run(['ffmpeg','-loglevel','error','-y','-f','rawvideo','-s','256x256','-pix_fmt','bgr24','-r','6','-i','pipe:0',
                    '-an','-c:v','libx264','-threads','1','-pix_fmt','yuv420p','-crf','15','-profile:v','baseline',
                    '-movflags','+faststart',str(target)],input=np.asarray(frames).tobytes(),check=True)
    reader=cv2.VideoCapture(str(target))
    count=0
    while True:
        ok,img=reader.read()
        if not ok: break
        assert img.shape==(256,256,3) and np.mean(cv2.absdiff(img,frames[count]))<9, target
        count+=1
    reader.release()
    assert count==len(frames)>2, target
    return count

if args.phrases_only:
    manifest=Path('content/phrases.json')
    phrases=json.loads(manifest.read_bytes())['records']
    if len(phrases)!=15 or len({r['video_file'] for r in phrases})!=15:
        raise ValueError('Expected 15 distinct phrase videos')
    with TemporaryDirectory() as temp:
        stage=Path(temp)
        (stage/'CSL/Phrases').mkdir(parents=True)
        for r in phrases:
            key,=r['clips']
            if not re.fullmatch('[0-9]{4}',key) or r['video_file']!=f'CSL/Phrases/{key}.mp4':
                raise ValueError(r['video_file'])
            frames=encode(r,destination=stage)
            if frames!=r['frames'] or sha256((stage/r['video_file']).read_bytes()).hexdigest()!=r['sha256']:
                raise ValueError(f'Frame count or SHA-256 mismatch for {key}')
        (out/'Phrases').mkdir(exist_ok=True)
        for r in phrases:
            shutil.copyfile(stage/r['video_file'],assets/r['video_file'])
        catalog=assets/'StreamingAssets/catalog'
        catalog.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(manifest,catalog/manifest.name)
    print('Verified phrases:',len(phrases),'clips',sum(r['frames'] for r in phrases),'frames')
    raise SystemExit

files={r['video_file']:r for r in records if r['clips']}
with ThreadPoolExecutor(5) as pool:
    print('Verified decoded frames:',sum(pool.map(encode,files.values())))
print(Counter(r['kind'] for r in records),len(files),'MP4')
left_signers={'6450':'05','5648':'05','1830':'04','1201':'04','2462':'01','9001':'05','1925':'05','2092':'05','1325':'05','1404':'05',
              '1188':'06','5742':'05','2310':'05','6654':'05','1902':'03','5094':'05',
              '0488':'01','3386':'01','5291':'07','0881':'04','1928':'07','3587':'01',
              '0963':'02','1931':'02','3993':'01','6254':'01','1887':'01','4542':'01',
              '0109':'07','2441':'05','6514':'05','3185':'05','0198':'01','0356':'02',
              '3903':'01','3153':'07','2102':'04','1284':'01','2308':'01','5984':'01','1682':'05',
              '1224':'01','3645':'07','1406':'01','0317':'08','4910':'01','0999':'01','3388':'01',
              '1879':'01','0396':'01','2832':'01','1597':'01','0869':'01','6105':'01',
              '0911':'01','2694':'01','2455':'08',
              '5610':'05','2498':'01','2958':'01','5554':'01','5877':'01','4652':'01'}
views=[]
(out/'Left').mkdir(exist_ok=True)
for r in files.values():
    key=r['recognition_id']
    if key not in left_signers: continue
    path='CSL/Left/'+key+'.mp4'
    view=dict(r,signer=left_signers[key],video_file=path)
    count=encode(view,'.work/csl_left')
    views.append(dict(recognition_id=key,signer=view['signer'],video_file=path,frames=count))
assert {r['recognition_id'] for r in views}==set(left_signers)
print('Verified left views:',len(views),'clips',sum(v['frames'] for v in views),'frames')
side=Path('content/side_views.json')
side.write_text(json.dumps(dict(views=views),indent=2)+'\n',encoding='utf8')
shutil.copy(side,assets/'StreamingAssets/catalog')
doc={'schema_version':'0.3.0','source':'Siyuan Jing, NationalCSL-DP v3, https://doi.org/10.6084/m9.figshare.27261843.v3',
    'sign_language':'国家通用手语','records':records}
base=Path('content/sign_catalog_300')
base.with_suffix('.json').write_text(json.dumps(doc,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
with base.with_suffix('.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(records[0]))
    w.writeheader()
    for r in records: w.writerow({k:'|'.join(v) if isinstance(v,list) else v for k,v in r.items()})
for ext in ['.csv','.json']:shutil.copy(base.with_suffix(ext),assets/'StreamingAssets/catalog')

senses=[]
for term,key,note in [
    ('什么','0109','竖起食指左右摆动，留意疑问表情，与哪里同形'),
    ('客户','5648','双掌向上前后交替，再搭屋顶，与客厅同形'),
    ('快','0477','拇指和食指捏圈，快速向一侧划动'),
    ('数量','6304','掌心朝自己，五指分开交替点动，表示数量')]:
    origin=next(r for r in records if r['recognition_id']==key)
    senses.append(dict(origin,id='sense-'+key,term=term,category='同形词',
                       kind='alias',note=note))
sense_path=Path('content/senses.json')
sense_path.write_text(json.dumps(dict(doc,records=senses),ensure_ascii=False,indent=2)+'\n',encoding='utf8')
shutil.copy(sense_path,assets/'StreamingAssets/catalog')
