# 国家通用手语孤立词识别复现

本次测试使用 [NationalCSL-DP](https://www.nature.com/articles/s41597-025-04986-x) 第 3 版正面图像序列和 [CSL-Robust v1](experiments/robust/SOURCES.md) 的训练组录像。训练和评估都通过 [Replay.csproj](Replay.csproj) 直接编译 Unity 的 [SignRecognizer.cs](../../unity/Assets/Scripts/SignRecognizer.cs)。测试覆盖文件解码、MediaPipe 特征提取与 C# 分类，实机取景、光照、方向及功耗需要另测。

## 0.5.4 实验识别

[词外筛查复测](experiments/verify054/README.md)按 0.34 复核普通词。已见过的 80 类词外动作在另外三人身上由 16/240 次误答降到 7/240，[未见的 48 类](experiments/unseen054/results.md)仍误答 3/144。多场景保留 230/375 次正确和 0 次误答。开发组少答对“健康”和“培训”各一次。[新增外部单词](experiments/test054/README.md)仅命中 2/11。样本来自桌面回放，部分词和人此前参与过评测。

[自然问句中的局部动作](experiments/tail053/README.md)独立记录。末 3.6 秒、每秒 12 帧，[新样本](experiments/test053/README.md)中 19/40 有与标签相符的局部提示，另 1/40 对照误触。40 个目标问句都未直接答出末词。

[嘴部和胸前轨迹](experiments/motion052/README.md)复核后，外部 184 段中答对 33 段，无直接误答，151 段未确认。另测[34 句自然录像](experiments/newtest052/README.md)，整句均重试，包括末词相符的 26 条。

[0.5.1 局部问候](experiments/spot051/README.md)用手形转折定位片段，在默认方向的[48 条自然录像](experiments/greetings051/README.md)上，局部提示从 2 条增至 4 条。没有新增直接回答。143 条非问候短句在 12 和 24 Hz 下均提示重试。

[0.5.0 普通单词复测](experiments/decision050/README.md)核对了 47,581 次相同输入。增加时序支持度与模板得分的联合判断，短暂指向先显示两个示范。模型权重未变。另见[词义和语境](../../content/official/senses_050.md)及[新增训练片段审核](experiments/coverage050/README.md)。

### 版本变化与跨库结果

[单手方向复核](experiments/hand049/README.md)保留了模型和已有答案。原图水平翻转后重新检测的 472 次动作中，答对 70 → 131，误答仍为 5。原方向和两种倾角都没变化。镜像测试无法替代左手使用者实测。[1,860 次多场景回放](experiments/hand049/multi.json)与 0.4.8 逐字段一致。

[快速问候复测](experiments/fast049/README.md)中，默认模式在四段自然“你好”的主窗口新增两次局部提示，仍无直接命中。[120 条非问候短句](experiments/control049/README.md)在两种采样频率下均只提示重试。

0.4.8 的[问候复核](experiments/gesture048/README.md)沿用[0.4.7 时序模型](experiments/temporal047/README.md)，在已识别问候的情况下按食指和拇指变化重查“你＋好”分界。同库、多场景和外部单词的直接命中数均未变。**旧录像曾参与版本选择，不能代表新用户识别率。**

0.4.7 与 0.4.8 对比的[多词拼接](experiments/gesture048/summary.json)中，616 段含相邻动作的局部问候提示从 170 次增到 182 次，均未确认。434 段“你＋好”由明确提示 167 次增到 189 次。其他对照仍有“你＋棒”被误答为“你好”，“朋友＋你＋棒”触发局部提示。应用只适合试做一个词。

**跨场景测试尚未通过。** [0.5.0 配对复测](experiments/transfer050/README.md)与[0.5.1 对照](experiments/spot051/summary.json)中，184 个词内动作答对 31 个、误答 3 个、未确认 150 个。“二”误答成“吃饭 / 饭”，“难过”两次误答为“害怕”。71 个词外及多词动作没有直接误报，“核能源”仍给出“睡觉”示范。新选的 15 个动作相符样本答对 4 个，10 个变体无一答对。

[CE-CSL](experiments/external/README.md)的 11 条词内视频均未作答。[CSL-Lex](experiments/cross_sources/README.md)在[0.5.2 复测](experiments/motion052/summary.json)首批 12 条答对 5 条、未确认 7 条，扩展组 161 条答对 28 条、未确认 133 条。CE-CSL 的“你好”提示重试，CSL-Lex 的“你好”保留未确认的局部提示。[另 3 段“早上好”](experiments/greetings051/README.md)中，2 条默认主窗口出现局部提示，1 条仍重试。[5 段真实对话](experiments/clinic/README.md)及此前 0.4.2 复测的[5 段较清楚的新闻问候](experiments/natural042/README.md)都未给出答案。外部录像和关键点没有加入训练集或 APK。

[三人多场景复测](experiments/decision050/README.md)对照同一批 636 段原片。11、12 号的 250 段词内动作有 134 次命中、0 次误答，172 段词外误报 0 次。13 号的 125 段词内动作有 95 次命中、0 次误答，86 段词外误报 1 次。3 段来源 060 另列。仍有 2 次仅提示相似示范，结果计入未确认。[另取 48 段生成的 972 组拼接对照](experiments/robust/holdout/compare048/README.md)中，“你＋好”去重后 36 组，明确提示“你好”的从 12 组增至 15 组，仅提示问候的从 9 组减至 6 组。新增均来自 13 号。另取 240 条新词外对照，有 16 条给出库内答案，详见[原片清单](experiments/robust/holdout/compare048/inputs/README.md)。

[0.3.2](evaluation_032.json)、[0.3.3](evaluation_033.json)、[0.3.4](evaluation_034.json)、[0.3.5](evaluation_035.json)、[0.3.6](evaluation_036.json)、[0.3.7](evaluation_037.json)、[0.3.8](evaluation_038.json)、[0.3.9](evaluation_039.json)、[0.4.0](evaluation_040.json)、[0.4.1](evaluation_041.json)、[0.4.2](evaluation_042.json)、[0.4.3](evaluation_043.json)、[0.4.4](evaluation_044.json)、[0.4.5](evaluation_045.json)、[0.4.6](evaluation_046.json)、[0.4.7](evaluation_047.json)、[0.4.8](evaluation_048.json)、[0.4.9](evaluation_049.json)、[0.5.0](evaluation_050.json)和[0.5.1](evaluation.json)的同库对照使用 9、10 号两名表演者，每人每个动作只有一段。NationalCSL-DP 的 9、10 号视频未参与拟合，无法确认跨库人员是否重合，测试集曾多次用于版本验收，包括淘汰[三模板校准](experiments/accept/README.md)。原词复测和扩词后的总数分开列出。

| 单词动作 | 总数 | 首选命中 | 前三命中 | 正确输出 | 误答 | 未确认 |
|---|---:|---:|---:|---:|---:|---:|
| 0.3.2 原词 | 466 | 407 | 440 | 281 | 4 | 181 |
| 0.3.3 原词 | 466 | 406 | 440 | 280 | 4 | 182 |
| 0.3.3 新词 | 6 | 6 | 6 | 4 | 0 | 2 |
| 0.3.3 合计 | 472 | 412 | 446 | 284 | 4 | 184 |
| 0.3.4 原词 | 466 | 406 | 440 | 289 | 5 | 172 |
| 0.3.4 新词 | 6 | 6 | 6 | 4 | 0 | 2 |
| 0.3.4 合计 | 472 | 412 | 446 | 293 | 5 | 174 |
| 0.3.5 原词 | 466 | 408 | 441 | 288 | 5 | 173 |
| 0.3.5 新词 | 6 | 6 | 6 | 4 | 0 | 2 |
| 0.3.5 合计 | 472 | 414 | 447 | 292 | 5 | 175 |
| 0.3.6 合计 | 472 | 414 | 447 | 292 | 5 | 175 |
| 0.3.7 合计 | 472 | 418 | 448 | 300 | 4 | 168 |
| 0.3.8 合计 | 472 | 418 | 447 | 298 | 4 | 170 |
| 0.3.9 合计 | 472 | 423 | 447 | 303 | 3 | 166 |
| [0.4.0](evaluation_040.json) 合计 | 472 | 425 | 452 | 301 | 2 | 169 |
| 0.4.1 与 0.4.2 各计 | 472 | 425 | 453 | 305 | 1 | 166 |
| 0.4.3 与 0.4.4 各计 | 472 | 425 | 453 | 306 | 1 | 165 |
| 0.4.5 合计 | 472 | 429 | 454 | 305 | 1 | 166 |
| 0.4.6 合计 | 472 | 429 | 454 | 305 | 1 | 166 |
| 0.4.7、0.4.8、0.4.9 各 | 472 | 429 | 454 | 311 | 1 | 160 |
| [0.5.0](evaluation_050.json) | 472 | 429 | 454 | 312 | 0 | 160 |
| [0.5.1](evaluation_051.json) | 472 | 429 | 454 | 312 | 0 | 160 |
| [0.5.2](evaluation_052.json) | 472 | 429 | 454 | 313 | 0 | 159 |
| [0.5.3](evaluation_053.json) | 472 | 429 | 454 | 313 | 0 | 159 |
| [0.5.4](evaluation.json) | 472 | 429 | 454 | 313 | 0 | 159 |

按编号命中 313/472（66.31%），分母含 11 次无法提取特征的输入。内部首选命中 429/472，只有符合[确认条件](experiments/verify054/README.md)时才返回编号。159 次未确认中，43 次双候选和 6 次相似示范都含目标。另 1 次指向对照提示“你”和“那里”，109 次重试。

**界面上的语义确认另计。** 3439 需结合表情区分“不是”和“是不是”，2009 需结合次数区分“没关系”和“没有关联”。[结果界面](../../unity/Assets/Scripts/SignAppController.cs)保留示范供核对。扣除上述提示，同库剩 310/472，多场景 134/250 和 94/125。外部 296 个窗口均未直接触发这两类。其他同形词仍按编号计分。

[中文逐词表](逐词复测.csv)中 116 种动作两次都命中，81 种仅命中一次，39 种两次都未命中。该表将单项示范计入重试，另见[含示范的 300 词核对表](../../content/300词示范核对表.md)和[单项明细与变动](experiments/verify054/decisions.csv)。9 号的“零”沿用 0.4.7 的相似示范。单独做“你”时，原先误报“那里”的片段改为指向对照。9001 单列，两段留出拼接的“你好”中，9 号重试，10 号仅提示问候。逐词表的“正确”只表示 10 号匹配了大类，两段都没有具体提示“你好”。

| 词外与对照 | 误报 / 总数 | 仅提供两项对照 |
|---|---:|---:|
| [原陌生词](evaluation.csv) | 2/100 | 3 |
| [第二组](novel_031.json) | 3/100 | 3 |
| [第三组](blind_033.json) | 9/400 | 11 |
| 训练见过的 16 个负类 | 0/32 | 未单列 |
| 空镜、无手、冻结、起手静止和单帧 | 0/60 | 未单列 |

三批词外动作误报共 14/600，另有 17/600 给出双候选，2/600 给出单项相似示范。0.4.3 增加并延续到本版的一次误报是 10 号“舀”（1812）被匹配为“快 / 马上 / 快一点”（0477）。第三批次是用种子 330233 抽取的 200 个词，和 1–8 号使用的 [200 个开发背景词](background_033.txt)分离。编号在试验版评估前固定，随后对当前模型复测，不是首次盲测。逐例 CSV 中 prediction 留空代表未确认，comparison 为 1 代表可对照两项。

## 问候和内置示范

[问候训练对照](experiments/join/README.md)在 1–8 号中按人轮流留出，每条训练问候另增加短停顿和最高点衔接两种拼接。0.3.5 的[按人复测](experiments/join/verify_035.json)中，单词正确输出由 1194/1888 增至 1198/1888，误答从 4 降到 3，开发背景误报由 45/1600 降至 42/1600，已见负类 0/128。模型选择使用了开发数据，不能把这组结果当成新用户测试。

[0.4.3 八折复测](experiments/join/verify_043.json)按开发人员 1–8 号轮流留出。[问候和短语](experiments/join/phrases_043.json)中原始问候拼接 8/8、十种剪辑变化 64/80、时段问候 16/24 获得问候提示，另 152 个短语没有直接误报问候。[分段结果和触发条件](experiments/greeting_parts/README.md)区分了问候大类与具体回答。[三种拍摄处理对照](experiments/sequence042/README.md)中，逐词竖屏的 80 组变化片段少答出 3 组，整段跟踪的 256 组困难组合比 0.4.1 少误报问候 71 组。这些试验使用同一批原片，不能累加样本数。

[0.4.4 的八折对照](experiments/direction044/README.md)使用相同模型，含[1,968 组画面对照](experiments/direction044/rows044.csv)。18,320 次回放中，44 次从泛问候细化为“你好”，去重后为 28 个序列。其余回答未变。整段跟踪组去重后 77 个“你＋好”中，明确提示“你好”的从 10 个增至 15 个，新增均来自 05 和 08 号。01 号的“你＋棒”仍误提示“你好”。不能把一段视频的多种剪辑视作独立人员。

[0.4.5 八折问候测试](experiments/hello045/README.md)共回放 22,941 次，含重复剪辑。去重后 434 个“你＋好”中明确提示“你好”的从 77 个增至 167 个。其中整段跟踪的 77 个从 15 个增至 36 个。另有 21,456 个其他动作中两版均有一次明确提示“你好”，新版为 06 号的“你＋棒”。与同版不带问候复核的模型相比，84 次泛问候细化成“你好”，10 次重试转为“你好”。均属开发结果。

[回放程序](check_playback_signs.py)解码 MP4，重新检测关键点并调用 C#。[237 个正面关联视频](playback_checks.csv)读回编号全部一致，含[新版“你好”](experiments/greeting/README.md)。同一批人参与训练，选片也参考过检测和分类结果。该测试只核对内部一致性。

[其余 25 段正面视频](playback_unmapped.csv)没有独立识别类别。3 个时段问候命中编号 9001，其余 22 段未提供答案或候选。[4 段问候、两位留出人员和 15 条补充表达](experiments/sequence042/examples054.json)另测具体提示。内置四种问候均能给出对应词名。补充表达有 13 条未确认，“是不是”触发 3439，“没有关联”触发 2009，均须人工核对。

```powershell
python tools/research/check_playback_signs.py
python tools/research/experiments/greeting/check_greeting.py
python -B -X utf8 tools/research/experiments/sequence042/examples053.py
```

## 采集模拟

[预览对照](experiments/preview/README.md)发现，即使丢弃预览输出，人体跟踪状态仍会影响后续分类。0.3.7 在每次倒计时前单独创建姿态检测器，并在疑似[侧身](experiments/profile/README.md)时建议正对相机。手机上的冷启动开销未测。

[相机速度和处理间隔](experiments/capture/README.md)在 1–8 号上复测，保留每秒请求 24 帧和提交间隔 62 毫秒。摄像头未能采足 8 帧或双肩可见不足 8 帧时，分别提示采集不足或调整取景，不给出词义。

0.3.4 与 0.3.5 对照使用同一批 9、10 号视频[模拟手机倾斜](experiments/tilt/holdout035.json)，顺时针 12° 时旧版正确 198/472，新版 300/472，逆时针 12° 从 194/472 到 297/472。对应两组词外误报分别从 7/200 到 10/200、4/200 到 8/200。[0.3.6 复测](experiments/tilt/holdout036.json)与 0.3.5 各组计数相同。[0.3.7 复测](experiments/tilt/holdout037.json)两个方向均为 303/472 正确，分别误答 4、3 次，词外误报仍为 10、8 次。[0.3.8 复测](experiments/tilt/holdout038.json)顺时针正确 305 次、逆时针正确 304 次，误答和词外误报与上版相同。[0.3.9 复测](experiments/tilt/holdout039.json)两个方向分别正确 312、306 次，误答 3、2 次，词外误报 9、7 次。[0.4.0 复测](experiments/tilt/holdout040.json)两个方向分别正确 311、305 次，误答 2、3 次，词外误报 8、6 次。[0.4.1 复测](experiments/tilt/holdout041.json)两个方向分别正确 318、307 次，误答 1、2 次，词外误报均为 6 次。[0.4.2 复测](experiments/tilt/holdout042.json)与 0.4.1 同画面输出相同。[0.4.3 复测](experiments/tilt/holdout043.json)两个方向分别正确 319、306 次，误答 1、2 次，词外误报均为 6 次。该测试的短采集窗口与下方 36 帧测试不同。

- [旋转实验](experiments/tilt/README.md)先用 1–8 号的竖屏图像作开发对照。0.4.5 [倾斜模拟复测](experiments/tilt/holdout045.json)顺时针、逆时针各 12° 分别命中 317、306 次，误答 1、2 次。应用在双肩平均倾角为 6° 到 25° 时整体旋转关键点，保持手与身体的对应关系。水平镜像须由用户在录制前指定惯用手，选择左手模式时在检测前将画面左右翻转。默认右手模式保持原始方向。尚未验证天然左利手动作。
- [0.5.4 模拟竖屏取景](experiments/tracking/portrait.json)复用 480×640、3.6 秒窗口的跟踪结果。472 个单词完整窗口正确 319 个，仅取动作正确 321 个，均无误答。200 个词外动作均误报 6 次。可对照[0.5.0](experiments/tracking/portrait_050.json)。
- [隔帧回放](stride_2.json)得到 170 次正确、3 次误答、299 次未确认。其中 34 次给出双候选，33 次含目标。真实手机在分类前另要求至少 8 帧双肩可见。
- [画幅变换](experiments/tracking/README.md)对 606 条动作做三种投影，1818 次词号、提示和两位小数匹配分均一致。
- [0.4.3 模拟竖屏取景](experiments/tracking/portrait_043.json)将原始图像放入 480×640、3.6 秒的窗口，重新跟踪每一帧。472 个单词中正确 313 次、误答 2 次、未确认 157 次，200 条陌生动作误报 8 次。该项复用同库视频。

- [四种取景距离](experiments/framing/README.md)开发测试共 26324 帧。相同的人和动作在较近裁切下检出手的帧数减少。用双肩位置和宽度做预览提示，新增[画面留白对照](experiments/framing/vertical046.md)，提示不影响是否可以开始录制。

0.5.4 的[模型与识别器摘要](experiments/verify054/summary.json)分别为 `1819f3e1c8a045d46d963fc159abec9de4a7d32458716c334b3632f656dea84c` 和 `0d4a00a079d50564cae93df855186d3990bdc7cc04940f9f976dd3febd12863a`。

0.4.7 至 0.5.3 模型 SHA-256 为 `8dd4d7b1aef749e0fd7720fe07882aa4bf09c2d0ef52bd1877c9f78d2f68c07f`。0.4.8 的 SignRecognizer.cs SHA-256 为 `4289b3449a63005f08a779f8b8f84ea1a6e772d4bcfee9d489a98513508688bd`。0.4.9 的 SignRecognizer.cs SHA-256 为 `c6b9d8aa7e6afeeea9b31fe83c52fd50018c1e014dc2d631402ae7370ae83ae0`。0.5.0 的 SignRecognizer.cs SHA-256 为 `f25ddbc43cfbcd4372b8067be7a9c4ccd0fdf473197a337643c10836140a1219`。0.5.1 的 SignRecognizer.cs SHA-256 为 `643d2d8e4d265d9e915ee122c6c6e2f866e109d28679fc5021d28e28b6df2fe6`。0.5.2 的 SignRecognizer.cs SHA-256 为 `603a56bcd7ac0c645e76d3b2416c3b86d83bd7dc3cad3d504e66bae7fcd0ac3d`。0.5.3 的 SignRecognizer.cs SHA-256 为 `727cc3e7c7a670746ad277db629b27c7d6165ef696b103099328210d61a9e631`。

## 复现步骤

在项目根目录运行。已验证环境为 Windows x64、.NET SDK 8.0.423、Python 3.13.13，依赖版本如下。命令会重建本地模型和测试报告，如需保留其他版本应在独立副本中执行。已有缓存可跳过下载与特征提取。另需按 [CSL-Robust 开发集说明](experiments/robust/README.md)准备原 01–08 号数据，按[0.4.5 流程](experiments/robust/develop045.md)补充 09、10 号训练包和问候输入。

```powershell
python -m pip install av==17.1.0 numpy==2.4.6 scipy==1.17.1 pillow==12.2.0 requests==2.34.2 mediapipe==0.10.35 opencv-contrib-python-headless==5.0.0.93
python tools/csl_frames.py '1,2,3,4,5,6,7,8,9,10' tools/research/train.txt
python tools/csl_frames.py '9,10' tools/research/unseen.txt
python tools/csl_frames.py '9,10' tools/research/novel_031.txt
python tools/csl_frames.py '9,10' tools/research/blind_033.txt
python tools/research/extract_points.py --workers 9 --pose
python tools/research/extract_points.py --workers 9
python tools/research/extract_hands.py --workers 9
python tools/research/extract_hands.py --workers 9 --test
python tools/research/experiments/portrait_train/collect.py
python -B tools/research/experiments/robust/prepare.py
python -B tools/research/experiments/robust/recovery043.py
python -B tools/research/experiments/robust/additional045.py
python -B tools/research/experiments/hello045/prepare.py
$env:OPENBLAS_NUM_THREADS='2'
python tools/research/train_recognizer.py
python tools/research/evaluate_recognizer.py
python tools/research/check_novel.py
```

只复测现有模型时，先执行 `dotnet build tools/research/Replay.csproj -c Release`，再执行最后两条。使用 `python tools/research/evaluate_recognizer.py --stride 2` 可隔帧回放，额外写入 stride_2.json。使用 `python tools/research/train_recognizer.py --develop 1 2 3 4 5 6 7 8` 使用全部八人重建含固定时序段和词外筛查段的模型，开发模型写入 .work/Development.bytes。

两个检测器都用项目 `unity/Assets/StreamingAssets` 的文件，`hand_landmarker.task` 的 SHA-256 为 `fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1`，`pose_landmarker_lite.task` 的 SHA-256 为 `59929e1d1ee95287735ddd833b19cf4ac46d29bc7afddbbf6753c459690d574a`。人体用 VIDEO 模式逐词启动，每帧最多一人。以双肩中点为中心裁出边长为肩宽 3.25 倍的正方形，限制在原图内。手用 IMAGE 模式独立逐帧检测，检测和存在阈值均为 0.3，最多两只。原库图像序列的时间戳按帧号递增 40 毫秒，原始图像 256×256，无镜像。

## 训练与判定

[train.txt](train.txt) 固定 253 个来源编号。按 [labels.txt](labels.txt) 的顺序输出 236 个独立动作和 9001。9001 由同签者的 1925 与 2092 拼成，单段保留双腕中任一 y<0.72 的区间及前后各一帧。5400 仅取 1–8 号的月份片段作为额外负例。剩余 16 类只作为负样本，目标向量全零。[unseen.txt](unseen.txt) 为完全未参与训练的 50 类动作。训练用签者 1–8，每人另增两种问候，共 2040 例中 2012 例提取成功，加上 8 条月份负例后共 2020 条模板。这是原库部分。另有下述 2,086 条多场景模板。同库复测用签者 9、10。

0.3.7 在 1–8 号的 2016 条原始序列上做[竖屏重检](experiments/portrait_train/README.md)。对其中能同时提取两套特征的 1983 例，训练时用原始特征的 5/8 与竖屏特征的 3/8 加权。另有 3 例只保留原始特征，24 例拼接问候沿用原方案。共 2010 条模板，模型 13,361,116 字节。比较不同权重只使用开发集。

0.3.8 仅对肘腕位置的取样边界做[帧间插值](experiments/boundary/README.md)，保留上版训练输入和权重比例，重新拟合模型。八人开发组直接正确从 1211 增至 1229，误答从 3 降至 2。留出两人的完整帧正确数从 300 降至 298，[隔帧](stride_2_037.json)从 158 增至 170。陌生词误报从 20 增至 21。未能证明跨场景识别率提高。另测了[替换背景](experiments/room/README.md)，未采用该训练方式。

0.3.9 在[低位手腕对照](experiments/support_hand/README.md)之后，增加[八段月份负例](../../content/official/verification_039.md)。5400 的第二段取每位示范者 8 帧，用全图手部点和原始姿态，不做竖屏混合。其余 2,012 个模板中 1,986 个为双路加权，2 个仅保留原图，24 个为拼接问候。模型 13,427,556 字节。月份对照也按人划分，未保留被测者的任何训练模板。“十二月”不作为输出类别。对于低位手腕，放宽的是动作区间内保留手形的条件，起止检测及作答阈值保持原样。

0.4.1 使用 [1,644 个多场景样本](experiments/robust/README.md)，最终共 3,664 个模板，模型 24,350,292 字节。多场景样本正则系数为 0.21，原正类目标为 0.85，新增 34 类的目标为 0.75，其余为零。动作后半段需有[抬拇指证据](experiments/greeting_end/README.md)才给出泛问候提示，手被遮挡时可能增加重试。0.4.2 沿用此模型，增加[分段复核](experiments/greeting_parts/README.md)。

0.4.3 在 01–08 号新增 23 段“什么、快、客户”及 [5 段恢复的长片](experiments/robust/recovery043.md)。[1,696 行清单](experiments/robust/training043.csv)使用 1,672 段，含 986 个正例和 686 个对照。模型共 3,692 个模板、24,536,324 字节。[分人测试](experiments/robust/develop043.md)中新增的 23 段从 4 次正确升至 14 次，原有 967 段答对数不变。另有[短问候定位实验](experiments/short043/README.md)，新增具体提示主要来自两位表演者，未用于应用。

0.4.4 沿用相同模型。针对已确认的泛问候再做[两步动作复核](experiments/direction044/README.md)，分类器与分折摘要见[对照报告](experiments/direction044/summary044.json)。

0.4.5 [增加 414 个多场景训练片段](experiments/robust/develop045.md)，主分类器现有 4,106 个模板。模型末尾新增 HLO1 问候复核段，含 1,993 个 224 维短整型模板和对应权重。整个模型 28,187,788 字节。[拟合脚本](experiments/hello045/train.py)仅使用两库开发组 01–08。复核只在问候居首且抬拇指、至少三帧检测到手等条件满足时执行，还要检查“你”和“好”两段的表现和时段竞争词。

姿态坐标按双肩中点和肩宽归一化。根据手腕空间距离匹配手部检测，按动作有效区间提取八个时间点。自 0.3.4 起，CSL3 特征将双肘和双腕共 12 维位置分别减去自身八点均值的 75%，保留轨迹及四分之一的位置均值。训练与应用使用同一 C# 实现，旧版 CSL2 模型不可混用。特征含关节、相对腕距、手骨方向、指尖和拇指间距，合计 1424 维。以分组加权 L1 距离、核宽度 126、原样本正则系数 0.01 拟合拉普拉斯核岭回归。没有抬腕动作、没有活动手型或有效帧不足时拒识。推理要求至少两个有效手帧，第一名分数 ≥0.21、领先第二名 ≥0.07、最近样本的未加权 L1 距离 ≤55、时序复核前普通单词要求第一名原始分数减去第二名原始分数的一半 ≥0.320。普通词联合分低于 0.36，第二名至少 0.20 且不低于第三名两倍时转入双候选。问候另行复核，详见[实现与消融](experiments/hello045/README.md)。分数表示匹配程度，没有校准为概率。

0.4.7 在旧模型末尾加入 [TCN1](experiments/temporal047/README.md) 段，共 29,262,252 字节。普通词按时序支持度进一步确认或撤回首选。通过 0.4.6 规则的结果也可能改为待确认。

0.5.4 追加 [OUT1](experiments/verify054/outside.bin)，模型共 32,909,588 字节。训练脚本校验固定片段的摘要。重新拟合与八折复测还需要旧窗口、训练包和各折模型，详见[复现说明](experiments/verify054/README.md)。

训练脚本默认读取[已定版的特征尺度](feature_scales.npy)。0.3.5 以原有 42 组尺度为起点，用[手形分组学习](experiments/hand_weights/README.md)微调手部的 74 组尺度。保留原有分数、距离和间隔门槛。0.3.4 沿用 0.3.3 的 42 组尺度和判定阈值。下述重新估计步骤用于历史实验，重估时须配套当时的特征实现和缓存，不能用于重现本次打包权重。先生成 Replay.dll 和 1–8 号的上身关键点，在项目根目录依次运行以下命令。用开发数据学习 42 组正尺度，并在[按人轮换实验](experiments/time_methods/README.md)中选择门槛。旧版时序对照另需 Numba。开发集指标有参数选择偏差。

```powershell
python tools/csl_frames.py '1,2,3,4,5,6,7,8' tools/research/background_033.txt
python tools/research/extract_points.py --workers 9 --pose
python tools/research/extract_hands.py --workers 9 --extra background_033.txt
python -B tools/research/experiments/upper_validation.py
python -B tools/research/experiments/calibrate_upper.py
python -B tools/research/experiments/time_methods/upper.py
python -B tools/research/experiments/time_methods/decisions.py
```

重估的尺度保存在 `.work/upper_weights.npy`，对比确认后可将其复制到 `tools/research/feature_scales.npy` 再训练。初筛脚本中陌生样本数未按原始距离排除，选型依据为第二轮 decisions.py 的完整条件。

探索性实验和误差记录见 [findings.md](findings.md)。其他 GitHub 样例及初期 Python 特征实验不会进入手机安装包。
