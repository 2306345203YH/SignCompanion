# 0.5.1 局部问候与易混动作

**相机只在未确认时补充可能的局部问候。** [自然录像](../greetings051/README.md)中，默认方向、12 Hz 的 48 段主窗口原有两条“你好”提示，另有两条可提示“早上好”。四条都需要对照，没有把长句判成单个问候。

[识别器](../../../../unity/Assets/Scripts/SignRecognizer.cs)先按原流程判定整个动作。仅在未作答、没有双候选、旧问候判定未触发且没有单个相似示范时，再检查同一只手的连续手形。至少两帧竖拇指，回看此前的指向或高位张手。前者检查腕部位置、移动方向和问候模板，后者分段核对“早上”和“好”。完整采集仍需至少 8 帧，局部至少 6 帧。沿用原模型。左侧动作以镜像特征复核。

[相机](../../../../unity/Assets/Scripts/SignCamera.cs)将结果传给[示范对照页](../../../../unity/Assets/Scripts/SignAppController.cs)。局部提示会引导核对指向或张手后竖拇指的过程，不提供确定答案的回看按钮。核对“你好”也需留意赞许手势。中文转视频页可在[全幅与手形近景](../../../../content/official/hello051.md)间切换。

## 配对复测

| 输入 | 0.5.0 与本版的差异 |
|---|---|
| [自然录像与非问候对照](../greetings051/README.md) | 48 段主窗口中有 3 段晨间问候，H03507、K04016 新增局部提示，D01708 没有。143 条非问候短句在两种采样率下均只提示重试 |
| [外部录像](summary.json) | 按样本摘要与[原 296 个窗口](../transfer050/paired050.jsonl)比较。仅 [CSL-Clinic 497](../clinic/README.md) 的 20 帧短上下文新增“你好”局部提示，原句为“您好”。5 个完整主窗口均无答案。184 段词内动作仍为 31 次正确、3 次误答、150 次未确认 |
| [分人和留出复测](summary.json) | 7,598 次开发单词、1,106 次留出测试、38,877 次动作回放共 47,581 次，记录的分类输出均相同。动作回放按输入去重后 38,454 次 |
| [多场景原片与拼接](multi.json) | 636 段原片、972 次拼接和 252 条补充样本的输出不变。[逐项结果](multi.csv)中 375 个词内动作答对 229 个。另取的 240 个词外动作仍有 16 个误答 |
| [相机画面对照](pixels.json) | 同一批 672 个动作的原样、水平翻转及左右倾斜共 2,688 次，分类输出不变。镜像词内 130/472 正确，3 次误答 |

[首轮方案](rejected.csv)在拼接测试中多出 10 次局部提示。按 [CSL-Robust 编号](../robust/mapping.csv)，005＋020 为“你＋好”两次。另 8 次是“他＋好”“那里＋好”“你们＋好”，来自 4 个唯一输入。开发动作回放另有“那里＋好”和“那里＋好＋谢谢”两次。限制腕部横向距离，排除换形前明显下移的情况，以上新增提示均消失。该选择牺牲两个正确提示，保留了自然录像中的改善。以上样本参与过调试，结果不能外推为新用户的准确率。起始采样时刻变化也会影响提示。

## 在研究工作区重放

依赖 0.5.0 快照、原版回放缓存、分人模型、已获访问权的研究数据和 .NET 8。自然录像另按[独立复测步骤](../greetings051/README.md)执行。由项目根目录运行下面的命令。

```powershell
$env:PYTHONPATH = (Resolve-Path .work/python).Path
$tests = "tools/research/experiments/spot051"
New-Item -ItemType Directory -Force .work/spot051
python -B -X utf8 "$tests/compare051.py"
python -B -X utf8 "$tests/scenes.py"
python -B -X utf8 "$tests/camera.py"
python -B -X utf8 tools/research/experiments/transfer050/paired.py .work/spot051/ext51b.jsonl --run . --cache
python -B -X utf8 "$tests/report.py"
```
