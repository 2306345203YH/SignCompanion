# CSL-Robust 训练词目复查

**“不、喝、数量”有 29 段可试训。** 若全部采用，CSL-Robust-T 为现有 236 个单词动作提供的正例由 1,229 段增至 1,258 段，覆盖的动作由 125 个增至 128 个。其余 108 个没有在这批训练资料中找到可确认的补充片段。应用可识别的单词总数未增加。识别效果需另做分人验证。

[逐词覆盖表](coverage.csv)列出全部 236 个动作的旧正例数、候选数和合计。[候选清单](candidates.csv)沿用训练字段，`use=train` 表示本轮可试训，`pending` 暂缓。未修改原训练清单或应用模型。

## 来源与筛选

只取 [CSL-Robust v1](https://doi.org/10.6084/m9.figshare.34992793.v1) T 组 01–10。按 [01–08 来源表](../robust/sources.csv)和 [09–10 来源表](../data045/archives.csv)校验十包 SHA-256 和完整文件名，逐人各有 000 至 999 号 MP4。原包与关键点只在本机研究目录使用。发布者和署名见[原始来源核查](../robust/SOURCES.md)及[补充核查](../data045/README.md)。

1. 对照 [01–08 原训练清单](../robust/training043.csv)和 [09–10 补充清单](../robust/additional045.csv)。十组共 2,120 行、212 个来源号。单词正例包括普通取样 1,226 段和完整长片 3 段。其余单词有 14 段待核和 7 段特征不足，另有词外对照等记录。合成问候 9001 不计入单词。
2. 将余下 788 个来源号的[中文标签](../robust/mapping.csv)与[模型动作编号](../../labels.txt)对应的 NationalCSL-DP 原始词头逐字比对，去掉打法编号。例如“喝水”按原词头“喝”查。再独立对照 [CNSL-bench 词头及括号内别名](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json)，两次均只得到下表四组。不将“教师”直接当成“老师”，两者词典编号分别为 4332 和 1597。
3. 对照[已有 01–08 取帧记录](../robust/recovery043.md)、[近义词记录](../robust/aliases.md)、本次 01–10 原片抽帧和应用正面示范。检查手形、掌向、轨迹及[识别结果文字](../../../../unity/Assets/Scripts/SignAppController.cs)，不按分类分数挑片。未经国家通用手语教师审定。

| 来源与词目 | 可试训 | 原片观察与限制，帧号从 1 起 |
|---|---:|---|
| 013 → [0927 不](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L494) | 9 | 01–09 竖掌向外，有横向摆动，09 第 27–35 帧可见转向。10 第 12–26 帧举掌后几乎停住，横摆不清，暂缓。应用显示“不 / 不要”，需要语境才能确定是否表示不要。 |
| 176 → [3504 喝](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L2145) | 10 | 09 第 36–52 帧持杯状送至唇部，10 第 1 帧手已抬起，第 3–15 帧可见上移靠近嘴部。应用显示“喝 / 喝水”，动作无法确定饮料种类。 |
| 320 → [6304 数](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L4688) | 10 | 掌心向内，手指交替点动。09 第 28–46 帧幅度较小，10 第 2–20 帧较清楚。含义为“数量 / 多少”，仅凭手部不能判断疑问语气。 |
| 899 → [0881 难受](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L3714) | 0 | 05 第 17–46 帧、09 第 10–47 帧手指较开地贴胸，和虚握动作有差异。应用只显示“难过”，无法覆盖身体不适的语境。整组暂缓，也不作词外负例。 |

## 手机取样与复验

沿用[原取样程序](../robust/prepare.py)的 3∶4 中心裁切、最长 3.6 秒、每秒 12 帧。前三组共 30 段，原片摘要互不重复。取样合计 928 帧，排除 10/013 后为 898 帧。通过 [Unity 特征提取器](../../../../unity/Assets/Scripts/SignRecognizer.cs)的离线副本记录活动区间内实际匹配到手的帧数，未加载分类模型。29 段每段 3–24 帧，均提取出 1,424 维有限数值。原清单 7 段特征不足的单词仍只有 0–1 帧有效手帧，维持排除。

仅核对开发资料。后续交叉验证按人员整组排除，不能把同一录像的不同取样分到训练和验证两边。跨库人员是否重叠尚不清楚。

项目根目录执行以下命令。需有 .NET 8、本机训练包及原 7 段关键点缓存、`.work/gloss.csv` 和 `.work/standard041/cnsl_bench.json`。首条 Python 命令会重建候选关键点，已有缓存时可单独使用第二条。两种方式均重验原包并生成两张 CSV。

```powershell
$env:PYTHONPATH = (Resolve-Path .work/python).Path
python -B -X utf8 tools/research/experiments/coverage050/audit.py
python -B -X utf8 tools/research/experiments/coverage050/audit.py --cached
```

研究缓存为 `.work/coverage050/points/{person}-{source}.npy`。同原训练程序，先用 `height_units` 把横向坐标和深度转换为图高单位，再提取特征。训练时应排除 `pending`。

## 新来源

本轮未确认可以直接加入移动原型的其他独立孤立词库。中科大的 [SLR500](https://ustc-slr.github.io/datasets/2015_csl/) 和 [NMFs-CSL](https://ustc-slr.github.io/datasets/2020_nmfs_csl/) 均要求高校或研究机构正式员工签署申请，仅限研究用途。后者含手机拍摄资料，适合有相应授权后再核对词目。其他来源的人员重合和授权问题见[项目既有调查](../data045/README.md)。
