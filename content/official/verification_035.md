# 15 个动作的手形与易混词复核

对照 0.3.4 的单词视频，最值得调整的是“知道”“那里”“高兴”。三者都需要让人看出两次动作。“害怕”另有一段侧面示范能分辨两次按胸。以下为选片建议，实际采用的表演者以[应用词库](../sign_catalog_300.csv)为准，尚待熟悉国家通用手语的使用者审核。

## 0.3.5 已用示范

正面采用 4 号的 0881，5 号的 1188、2310 和 6654，7 号的 5716、1928、1779 和 5051，2 号的 5742。连同下文追加的“重要”和“贵”共核对 15 个动作。部分词补充[另一视角](../side_views.json)，点击“看侧面”会从头播放。“害怕”的[正面](../../unity/Assets/CSL/1188.mp4)重在手形与表情，[侧面](../../unity/Assets/CSL/Left/1188.mp4)换用 6 号表现按胸次数。单独的“好”由 1 号示范正面，5 号示范侧面。另有[“你好”侧面](../../unity/Assets/CSL/Left/9001.mp4)方便查看食指前伸与拇指向上的区别。

## 核查方法

- [教育部发布说明](https://www.moe.gov.cn/jyb_xwfb/gzdt_gzdt/s5987/201805/t20180521_336625.html)和[《国家通用手语常用词表》](https://www.moe.gov.cn/jyb_xwfb/moe_2082/siju/yywzxxgls/ztzl_yywzgfbz/201807/W020180725666828831381.pdf)提供规范背景。按 [CNSL-bench 的词目说明](https://github.com/rzhao-zhsq/CNSL-bench/blob/main/data/README.md)用 [JSON 中的 index](https://github.com/rzhao-zhsq/CNSL-bench/blob/main/data/cnsl_bench.json) 查找相同编号，并用[词典派生索引](https://github.com/tuzengji/chinese-sign-language-dictionary)交叉核对词义。下表的四位数是资料库编号。公开索引和派生资料不能替代逐条审签。
- 以 [NationalCSL-DP v3](https://doi.org/10.6084/m9.figshare.27261843.v3) 的 `Participant_NN/front/编号/00001.jpg` 为第 1 帧。左右均指表演者自身。另查 `left` 侧视序列验证前后距离。不同机位须分别计帧，不能假定第几帧同步。
- 原版 13 个 MP4 按[制作程序](../../tools/build_signs.py)的顺序逐帧解码并与原图对照，合计 222 帧，均为 256 × 256、每秒 6 帧。每条帧数一致，逐帧计算 BGR 三通道的像素绝对差均值，最大为 2.465 灰阶。检查未发现丢帧或次序异常。短促动作在原图里就可能难以分辨。
- 只比较 1–8 号表演者的原始画面。按手形、运动方向、次数、接触位置、遮挡和表情选片，未使用留出表演者或模型预测。表中候选均指完整序列，标出的关键帧便于定位，无需据此截断视频。

## 正面示范逐项对照

| 词及编号 | 0.3.4 原片 | 对照结果与建议 |
| --- | --- | --- |
| 难过 0881 | 1 号 22 帧 | 取“难受”的伤心义。第 9–14 帧低头，虚握的拳在胸前绕一圈，15–16 帧又向下绕。建议 4 号 17 帧，第 5–10 帧手背朝外，由胸前向左、下、右再回上方，单圈和低头神情清楚。 |
| 害怕 1188 | 1 号 15 帧 | 该词同“危险”的第二种打法。第 8–10 帧曲指向内贴胸，按动次数不清。5 号 12 帧第 3–7 帧眉头紧皱、嘴微张，五指弯曲朝胸，表情更明确，仍无法确认两次按压。侧面候选见下文。 |
| 五 5513 | 1 号 12 帧 | 保留。第 7–8 帧朝外亮掌，五指展开后保持，表情放松。该数字也有掌心朝内的打法，掌向不足以单独区分“多少”。 |
| 多少 6304 | 1 号 15 帧 | 询问数量。第 6–8 帧掌心向内，五指分开，指间距与屈伸有变化。规范要求指头交替点动，原片细节较短。7 号第 6–8 帧部分手指靠拢并遮眼。建议暂留 1 号，待有更清楚的连续点动素材再换。 |
| 热 2899 | 1 号 17 帧 | 保留。第 7 帧右手举起，第 8–10 帧张指，手背朝外，从额前抹向自身右侧，面部放松。取感到炎热义，同形还可表出汗。 |
| 高兴 5716 | 1 号 22 帧 | 第 8–11 帧有笑容，双手看起来持续上升。建议 7 号 15 帧，第 5、7 帧双掌在下，第 6、8 帧同时向上，掌心向上，两次分明。笑容比 1 号淡，仍需核实表情自然度。 |
| 你 1925 | 5 号 15 帧 | 保留。第 7–9 帧手背朝上，食指朝对方伸出、维持后收回，面向对方。问候“你好”的剪辑位置另见[上次问候核查](verification_034.md)。 |
| 那里 5742 | 1 号 15 帧 | 第 7–9 帧食指向外点两次，中间回弹较小。建议 2 号 12 帧，第 6 帧指向前方、第 7 帧抬起回收、第 8 帧再向前点，侧面第 6–8 帧也能看清。地点决定指向，面向镜头时须结合重复动作和语境。 |
| 起床 3386 | 1 号 17 帧 | 保留。第 7–8 帧左掌平托，右手伸拇指、小指，手背靠在左掌。第 9–11 帧翻立，面部自然。看左手托掌和右手从卧到立的过程。 |
| 危险 2310 | 1 号 20 帧 | 第 8–14 帧左食指朝镜头，支点难辨。建议 5 号 12 帧，第 5–8 帧右手伸拇指、小指，以小指顶住前伸的左食指左右摆动，同时皱眉。侧面第 6–9 帧可核实支点。该词为“危险”的第一种打法。 |
| 想 4489 | 1 号 20 帧 | 限思考义。第 9–14 帧右食指在太阳穴旁连续绕动，能分辨两次起落，表情偏淡。建议保留。此词不宜直接解释成想要或想念。 |
| 知道 6654 | 1 号 15 帧 | 第 7–9 帧食指靠近太阳穴，两次点触难分。建议 5 号 15 帧，第 7 帧点触，第 8 帧明显离开，第 9–10 帧再次接触，神态自然。侧面第 7–9 帧也能辨别间隔。 |
| 我 1928 | 1 号 17 帧 | 第 8 帧食指指向胸口，第 9–10 帧因视角显得像握拳。建议 7 号 15 帧，第 6–8 帧持续看见食指指向自己，微低头。词表另有用手掌拍胸的打法。 |

## “害怕”的侧面复核

对照 1–8 号的左侧视角，6 号的 `Participant_06/left/1188/` 共 19 帧，第 9–10 帧右手抵胸，第 11 帧指尖与上衣之间出现间隙，第 12–13 帧再次贴胸。若需要演示两次按胸，这段侧面序列更清楚。6 号正面共 11 帧，只有第 4–6 帧位于胸前，不能据侧面推断正面也清楚显示两次。若仅使用正面，5 号可改善手形与表情，按动次数仍应列为待复核项。

“难过”和“害怕”不能只凭手在胸前就下结论。前者观察握拳绕圈和低头，后者看分开的曲指、朝胸按动与惊惧表情。即使动作对得上，1188 仍有“危险”义，单个手势未必能唯一还原汉语词。

## 补查“重要”和“贵”

**1779 对应“重要”。** [原始 gloss.csv](https://ndownloader.figshare.com/files/53281958) 的中文列为 `重2-2`，英文列为 `Repeat (sign 2-2)`。按中文词义和实拍动作判断，英文误将 zhòng 读作 chóng。如果需要英文展示，此处可译作 *important*。保留上游原始记录，应用沿用“重要”。

- 教育部《国家通用手语常用词表》[索引第 688 页](https://www.moe.gov.cn/jyb_xwfb/moe_2082/siju/yywzxxgls/ztzl_yywzgfbz/201807/W020180725666828831381.pdf#page=58)将“重❷”和“重要”都指向正文第 617 页，“重❶”另指第 616 页。[第 657 页](https://www.moe.gov.cn/jyb_xwfb/moe_2082/siju/yywzxxgls/ztzl_yywzgfbz/201807/W020180725666828831381.pdf#page=27)的“关键”也指向第 617 页。[第 650 页](https://www.moe.gov.cn/jyb_xwfb/moe_2082/siju/yywzxxgls/ztzl_yywzgfbz/201807/W020180725666828831381.pdf#page=20)的“重复”和[第 655 页](https://www.moe.gov.cn/jyb_xwfb/moe_2082/siju/yywzxxgls/ztzl_yywzgfbz/201807/W020180725666828831381.pdf#page=25)的“反复”均指向第 140 页。“贵”在[第 658 页](https://www.moe.gov.cn/jyb_xwfb/moe_2082/siju/yywzxxgls/ztzl_yywzgfbz/201807/W020180725666828831381.pdf#page=28)，指向第 186 页。
- 动作再对照《国家通用手语词典》的派生材料。[1779 和 5409](https://github.com/rzhao-zhsq/CNSL-bench/blob/main/data/cnsl_bench.json#L6464-L6465)分别表示重要和物体沉重。后者双掌向上一起下沉。[5574 反复](https://github.com/rzhao-zhsq/CNSL-bench/blob/main/data/cnsl_bench.json#L1539)需在另一手掌上反复翻手。[5051 贵](https://github.com/rzhao-zhsq/CNSL-bench/blob/main/data/cnsl_bench.json#L2033)取价格昂贵义，英文 *Expensive* 合适。还可对照[“重要”图解](https://github.com/tuzengji/chinese-sign-language-dictionary/blob/main/images/v4_txt002_324.jpg)与[“贵”图解](https://github.com/tuzengji/chinese-sign-language-dictionary/blob/main/images/v2_txt001_317.jpg)。这些资料转录自同一词典，不能视为多位教师独立审校。

| 片段 | 原片难点 | 7 号正面示范，两段均为 15 帧 |
| --- | --- | --- |
| [1779 重要](../../unity/Assets/CSL/1779.mp4) | 4 号第 5–6 帧上举时右手模糊，第 7 帧才容易看清食指。 | 第 7 帧右食指已伸出，拇指收在食指根部附近。第 8–9 帧右手背向下落到平托的左掌上，拇指仍收着。 |
| [5051 贵](../../unity/Assets/CSL/5051.mp4) | 1 号第 6–7 帧捏指不清，第 8–10 帧张指清楚。 | 第 7 帧拇指和食指靠拢，第 8–10 帧落到左掌时两指张开，食指朝表演者左前方，拇指向上。 |

对照 1–8 号正面原图后，7 号两段从相似的角度展示了拇指收住和张开的差别。两段表情均较平静。第 7 帧适合看起始手形，第 8–9 帧适合看落掌后的拇指。已将两段成片全部 30 帧与 7 号原始图像按顺序比对，最大单帧像素绝对差均值为 2.418。

## 1188 侧面素材来源与复现

[教育部词表索引第 658 页](https://www.moe.gov.cn/jyb_xwfb/moe_2082/siju/yywzxxgls/ztzl_yywzgfbz/201807/W020180725666828831381.pdf#page=28)将“害怕”指向正文第 495 页。[第 679 页](https://www.moe.gov.cn/jyb_xwfb/moe_2082/siju/yywzxxgls/ztzl_yywzgfbz/201807/W020180725666828831381.pdf#page=49)同页码收录了“危险”的两种打法，具体选第二种的依据是[1188 中文释义](https://github.com/rzhao-zhsq/CNSL-bench/blob/main/data/cnsl_bench.json#L5228)。应用中的[正面片段](../../unity/Assets/CSL/1188.mp4)采用 5 号，以下 6 号侧面仅用来复核两次按胸。

1. 在 [NationalCSL-DP 第 3 版文件清单](https://api.figshare.com/v2/articles/27261843/versions/3)按文件 ID 选择 [53410565](https://ndownloader.figshare.com/files/53410565)，共 1,392,112,052 字节。清单中有两份同名的 `Participant_06.zip`，此处选较大的这一份。
2. 从 `Participant_06/left/1188/` 依次读出 `00001.jpg` 到 `00019.jpg`。已再次请求归档字节范围 `745782728–745901247`（含首尾），核实 19 个文件名、ZIP 校验值和每张 JPEG 的原始字节。把 19 份 JPEG 按序直接连接，SHA-256 为 `e3a4076a095c055be9f9f449456d2c51bf7cddb6faad4c09096b32e624301086`。
3. 可在完整 ZIP 所在目录运行下面的 Python 代码核实序列。要重现测试视频，依照[现有编码参数](../../tools/build_signs.py)用 OpenCV 将每张图解码为 BGR 画面交给 FFmpeg。保持原始 256 × 256 和全部 19 帧，每秒 6 帧，不镜像、不插帧。两次接触之间的间隙在第 11 帧。

```python
from hashlib import sha256
from zipfile import ZipFile

prefix = "Participant_06/left/1188/"
names = [f"{prefix}{i:05}.jpg" for i in range(1, 20)]
with ZipFile("Participant_06.zip") as archive:
    assert sorted(n for n in archive.namelist() if n.startswith(prefix) and n.endswith(".jpg")) == names
    frames = [archive.read(n) for n in names]
assert sha256(b"".join(frames)).hexdigest() == "e3a4076a095c055be9f9f449456d2c51bf7cddb6faad4c09096b32e624301086"
```
