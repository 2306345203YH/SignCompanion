# 0.5.4 新增孤立词取样协议

这组录像可检查未用过的片段，无法证明表演者独立。只作本机研究评估。CSL-Lex 的再发布许可未核实，视频、检查图和关键点均不随程序或报告分发，不用于训练。没有根据预测、置信度或新版本代码挑选样本。

## 筛选与去重

1. 在 [CSL-Lex 固定版本](https://huggingface.co/datasets/harry-merry/csl-lex/tree/ea706694402a770d022b5f6018fc31df389f1d9a) 的 9,617 条清单中，先排除 [旧回放](../transfer050/paired050.jsonl) 和[旧选片](../transfer050/cases.csv)涉及的 262 个源视频编号，包括曾因词义不明而未计分的“米”和“重”。
2. 对照 [CNSL-bench 固定版](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json) 和 [236 个动作编号](../../labels.txt)，不含合成词号 9001。去除义项序号，将词目与括号中的别名分别精确匹配来源标签。命中 42 条。“完了”354124 与旧片“结束”354123 的原视频字节相同，排除。其余 41 条共对应 33 个候选动作号，按来源顺序锁定 [cases.csv](cases.csv)，其中 action 只表示待核对的编号。
3. 在新片之间以及与旧版 296 个窗口之间筛查疑似重编码。以每帧身体前 17 个点的归一化二维坐标比较姿态，计算每帧到对方最相似帧的平均绝对差，再按时间平均，取两个方向的较大值。两对低于 0.005，分别为“资金”与“钱”0.001889、“家庭”与“家”0.001585。两者均按疑似重叠排除。阈值依本次差值分布选取，无法排除所有剪辑或复拍。
4. 按每段 9 个等间隔位置对照应用示范，疑点另取更密集的采样或查词条描述。按可见手形、位置、方向、顺序与词义，在读取任何预测前锁定 [review.csv](review.csv)。这是内部初筛，未经手语教师审定。

## 判分

主测仅限 match 的 11 段、10 个动作号。“开车”与“方向盘”共用 2776，答对动作号不代表区分了这两个词义。按每个窗口一次直接判断计数，返回对应编号为命中，明确返回其他编号为误答，重试和候选提示计未确认。其余 22 条 variant、3 条 context、3 条 unclear 仅分组观察，2 条 overlap 排除。不能把这些片段直接视为词外负例。

## 本机复核

沿用 [旧版解码](../external/evaluate.py) 和[关键点提取](../error_sources/replay.py)。按显示方向居中裁为 3 比 4，缩放至 480 × 640，取中间最多 3.6 秒，12 Hz 采样。每条只取一个窗口。文件位于 `.work/test054/inputs/{key}`，前四字节是小端帧数，后接每帧 262 个小端 float32。[windows.jsonl](windows.jsonl) 保存帧数和摘要。

从项目根目录运行。核对清单需本机既有的 `.work/standard041/cnsl_bench.json`、`.work/transfer050/manifest.csv`，查重需原先的 `.work/transfer050/input` 缓存。输入已在本机时可跳过 prepare.py。重新提取默认使用来源站点，本机曾用 `--mirror` 复用 `.work/context045/download.py` 并核验原片摘要。

```powershell
$env:PYTHONPATH = (Resolve-Path .work/python).Path
python -B -X utf8 tools/research/experiments/test054/freeze.py
python -B -X utf8 tools/research/experiments/test054/prepare.py
python -B -X utf8 tools/research/experiments/test054/audit.py
```
