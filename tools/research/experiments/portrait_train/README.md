# 0.3.7 竖屏训练与跨人复测

复现旧对照需使用 0.3.7 的识别代码，保存在本机 .work/before_038。0.3.8 的差异见[肘腕取样对照](../boundary/README.md)。

同一段正面实拍做两次关键点检测，训练时将两组特征合成一个模板。0.3.7 给竖屏检测 37.5% 权重。开发集直接答对的单词增加 13 次，误答不变。9、10 号复测多答对 8 次、少误答 1 次，但 600 条陌生动作多误报 1 次。两次检测复用了同一动作，没有增加独立样本或表演者。手机仍只做一次检测。

## 训练与选择

- 数据来自 [NationalCSL-DP v3](https://doi.org/10.6084/m9.figshare.27261843.v3) 1–8 号表演者。每人有 236 个单词和 16 个已知负类，共 2016 个正面序列，29408 帧。原始图像为 256 × 256。
- [第二次检测](collect.py)将每张原图缩放到 480 × 480，上下各补 80 像素黑边。每段重新创建 VIDEO 模式的姿态检测器，时间戳从 2700 毫秒起，每帧间隔 100 毫秒。逐帧在上身区域检测手部。[特征提取](../../train_recognizer.py)将横坐标和深度乘 0.75，按画面高度统一尺度，再调用同一套 [C# 识别代码](../../../../unity/Assets/Scripts/SignRecognizer.cs)。
- 训练集另有每人 3 段[拼接问候](../join/README.md)，共 2040 段。保留原始检测能提取特征的 2010 段。问候保持原特征。其余按 `原特征 + α × (竖屏特征 − 原特征)` 合并。3 号的“请”、5 和 7 号的“今天”无法生成第二组特征，保留原检测，在报告的 `no_secondary` 单列。
- [开发对照](compare.py)每折用七个人拟合，余下一人用原始检测的关键点回放。每个系数都轮换八折。特征尺度及混合系数使用过开发样本，开发结果可能偏高。按全部单词动作计数，无特征也计入未确认。首选命中仅指内部分数最高的词与标签一致。

| 竖屏权重 | 首选命中 / 1888 | 直接答对 / 误答 / 未确认 | 背景误报 / 1600 | 模拟移除类误报次数 | 问候变化命中 / 80 |
|---|---:|---:|---:|---:|---:|
| 0 | 1664 | 1198 / 3 / 687 | 42 | 149 | 66 |
| 25% | 1673 | 1209 / 3 / 676 | 42 | 152 | 66 |
| 37.5% | 1674 | 1211 / 3 / 674 | 40 | 153 | 65 |

[逐折数据](results.json)按 1–8 号顺序保存。三组原拼接问候均为 8/8，已知负类均为 0/128 误报。背景词为 200 个真实的未训练词。模拟移除类实验轮流从训练折移除约四分之一单词，若包含“你”或“好”则同时移除拼接问候，再用该折留出人的被移除单词测试误报。该项使用有原始特征的样本，通过 Python 计算阈值，不能并入背景词或留出人员的陌生词结果。

## 竖屏速度和延迟模拟

[开发词单](../framing/development.json)含每人 30 个单词、14 个词外动作。固定每秒请求 24 帧，动作速度为每秒 8、10、12 张源图，处理耗时分别模拟 50 和 90 毫秒。六组均复用同一批 240 个单词和 112 个词外动作。下表汇总六组重放次数。报告内各条件数组依次为答对、误答、词外误报，可与[常速](../capture/camera037.json)和[快慢速](../capture/speeds037.json)交叉核对。

| 竖屏权重 | 直接答对 / 1440 | 误答 / 1440 | 词外误报 / 672 |
|---|---:|---:|---:|
| 0 | 839 | 8 | 3 |
| 25% | 844 | 7 | 5 |
| 37.5% | 848 | 6 | 5 |

37.5% 在开发单词和六组模拟中答对最多，模拟误答最少，代价是模拟移除类误报和竖屏词外误报增加，拼接问候变化少答对 1 次。六组都是像素和时间模拟，未覆盖真实摄像头、设备负载或预览到录制之间的切换。

## 9、10 号复测

选定系数后，使用全部 1–8 号拟合。9、10 号未用于拟合或选择系数，已多次用于不同版本检查。以下[原始画幅对照](heldout.json)每个单词有两段测试视频，每人各一段。单词部分不包含拼接问候，候选对照计入未确认。

| 版本 | 内部首选 / 472 | 直接答对 / 误答 / 未确认 | 候选包含目标 / 对照 | 陌生词直接误报 / 600 | 陌生词出现候选 / 600 |
|---|---:|---:|---:|---:|---:|
| [0.3.6](../../evaluation_036.json) | 414 | 292 / 5 / 175 | 45 / 45 | 19 | 20 |
| [0.3.7](../../evaluation_037.json) | 418 | 300 / 4 / 168 | 44 / 45 | 20 | 18 |

两版均另有 1/32 条已知负类误报和 2/2 条拼接问候命中。单词中 11 次由未确认变为答对，3 次由答对变为未确认，分别是 9 号的“嘴”和 10 号的“医生”“会”。10 号的“想”从误答“知道”变成未确认，但提供的两个候选仍都不含“想”。词外新增误报是 9 号的 0694 被判断为“爱”。详见[三批陌生词与候选复核](../confirm/README.md)。其他来源及真实使用场景须另测。

## 训练数据准备

在工程根目录运行，先按[研究说明](../../README.md)配置 Python、NumPy、SciPy、Pillow、OpenCV、MediaPipe、模型文件和 .NET 8。已有对应原图与关键点缓存时可直接跳过提取。缓存只核对有限的形状和数值条件，原图、检测代码或依赖版本变化时宜在独立工作副本重建。

```powershell
python -B tools/csl_frames.py '1,2,3,4,5,6,7,8' tools/research/train.txt
python -B tools/csl_frames.py '1,2,3,4,5,6,7,8' tools/research/background_033.txt
python -B tools/research/extract_points.py --pose --workers 9
python -B tools/research/extract_hands.py --workers 9
python -B tools/research/extract_hands.py --workers 9 --extra background_033.txt
python -B tools/research/experiments/portrait_train/collect.py
```

`collect.py` 将 2016 个逐帧关键点文件写到 `.work/posture037/points`。只复现训练时，至此已具备输入。开发对照另外需要两组模拟缓存，按以下顺序生成。

```powershell
python -B tools/research/experiments/capture/cadence.py
python -B tools/research/experiments/capture/speeds.py
python -B tools/research/experiments/portrait_train/compare.py
```

`compare.py` 临时编译 Replay，将每个系数对应的全量开发模型写到 `.work/posture037/model_*.bytes`，覆盖本目录的 `results.json`。0 权重应复现 0.3.6 的模型。37.5% 模型与应用 `unity/Assets/Resources/SignModel.bytes` 一致，SHA-256 为 `d9ae6d4760a7216fa222be400b1e814653af442553003141835ce4fb496499b8`。

正式训练命令 `python -B tools/research/train_recognizer.py` 会覆盖 Unity 模型。若仅复核当前模型，保留原文件，按[研究说明](../../README.md)准备 9、10 号关键点后执行以下命令。

```powershell
dotnet build tools/research/Replay.csproj -c Release
python -B -X utf8 tools/research/evaluate_recognizer.py
python -B -X utf8 tools/research/check_novel.py
```

以上命令生成当前版的评估报告和逐条结果。`heldout.json` 是两版同批输入的对照归档，这些命令不会重新生成该文件。
