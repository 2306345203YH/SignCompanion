# 0.4.5 单词与词外动作的开发组回放

**新模型减少了部分直接误答，代价是更多单词需要对照。** 合计 2,878 个词内片段中，旧版答对 1,796 个、误答 8 个，新版答对 1,791 个、误答 5 个。两项候选中包含目标的次数从 216 增至 247。每次只计一个结果。开发组用于选择方法，另见[跨人复测](holdout/README045.md)和[外部录像](../error_sources/README.md)。

## 同一批输入，分别编译两版 Unity 分类器

| 样本 | 数量 | 直接命中，旧 → 新 | 误答，旧 → 新 | 仅给候选，旧 → 新 | 其中含目标 | 仅重试，旧 → 新 |
|---|---:|---:|---:|---:|---:|---:|
| NationalCSL-DP 单词 | 1,888 | 1,242 → 1,231 | 3 → 1 | 160 → 178 | 157 → 174 | 483 → 478 |
| CSL-Robust-T 单词 | 990 | 554 → 560 | 5 → 4 | 62 → 76 | 59 → 73 | 369 → 350 |
| 原库 16 个训练对照词 | 128 | — | 0 → 1 | 1 → 1 | — | 127 → 126 |
| 原库 200 个背景词 | 1,600 | — | 43 → 37 | 45 → 43 | — | 1,512 → 1,520 |
| 另 288 个开发词 | 2,304 | — | 65 → 59 | 58 → 61 | — | 2,181 → 2,184 |
| 多场景词外动作 | 688 | — | 5 → 4 | 5 → 3 | — | 678 → 681 |

[结果与每折摘要](develop045.json)来自两次独立的 C# 回放。“不是”只核对动作编号。含目标的候选也需要用户判断。词外动作给出任何编号均按误答计。新出现的训练对照误报是 06 号“一会儿”匹配为“有”。多场景保留原取景窗口，包含未提取出有效特征的四个词内和两个词外输入。用于拟合的长片不替换评测窗口。

## 数据范围

- 原库 01–08 及多场景训练包 01–08 各按编号同时留出一人做八折。新增多场景训练包 09、10 在各折都参与拟合。两个库的编号各自独立，同号或异号均不能证明是否为同一人。NationalCSL-DP 的 09、10 和 CSL-Robust 的 11、12、13 未用于调参和训练。
- 从经[摘要核对的训练包](../data045/README.md)新增 424 段。按[清单](additional045.csv)排除 2 段同形词、[4 段待复核](selection045.md)、4 段未提取到有效特征的输入，剩 243 个词内和 171 个词外动作。主模型的 4,106 行由原库 2,020 行和多场景 2,086 行组成。单独的[问候复核](../hello045/README.md)仅来自两库 01–08。
- 普通词沿用原距离、分差和基础分数限制。记前三项原始分为 a、b、c。联合分 a − b/2 在 [0.32, 0.36) 时，若 b ≥ 0.20 且 b ≥ 2c，停止直接回答，交给原双候选流程判断。此时两项证据明显强于第三项，但第一项仍接近门槛。开发阶段比较过多组判据，不能将改善推断为真实手机上的准确率。

## 从项目根目录复现

在[原训练数据](README.md)基础上准备 [09、10 号压缩包](../data045/README.md)，保留上版工程快照、开发背景词清单和 0.4.4 八折模型。以下步骤会覆盖本地计算缓存。训练主模型前要先生成问候训练输入。

```powershell
$env:OPENBLAS_NUM_THREADS='2'
python -B -X utf8 tools/research/experiments/robust/additional045.py
python -B -X utf8 tools/research/experiments/hello045/prepare.py
python -B -X utf8 tools/research/train_recognizer.py
python -B -X utf8 tools/research/experiments/robust/develop045.py --fit
```

[回放脚本](develop045.py)以 `.work/before_045` 及 `.work/direction044/camera/folds` 为基线，检查旧分类器和八个模型摘要。新模型输出到 `.work/fit045/combined`，fold0 与正式模型逐字节相同。跳过训练时省略 `--fit`。[288 个补充开发词编号](extra045.txt)与早期开发缓存 `.work/match038/extra.txt` 逐项相同。原缓存缺失时，运行回放前可先从公开原片重建所需关键点。

```powershell
python -B tools/csl_frames.py '1,2,3,4,5,6,7,8' tools/research/experiments/robust/extra045.txt
python -B tools/research/extract_points.py --workers 9 --pose
python -B tools/research/extract_hands.py --workers 9 --extra experiments/robust/extra045.txt
```

这些本地数据和历史快照不随 APK 分发。
