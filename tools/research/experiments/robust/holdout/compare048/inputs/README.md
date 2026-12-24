# 0.4.8 多场景词外对照和同形词挑战

这里归档的是预测前冻结的输入清单和生成程序。共 252 段 CSL-Robust-T 原片，其中 240 段词外对照和 12 段同形词挑战。三名示范者均参加过既往评估，新片未出现在旧固定回放的 212 个词号中。这里的新片只能说明视频、词号与既有输入不同，无法验证全新表演者或全新拍摄来源。

## 来源与限制

- Siyuan Jing，2026，[CSL-Robust v1](https://doi.org/10.6084/m9.figshare.34992793.v1)。从本机留存的 [Figshare 版本元数据](https://api.figshare.com/v2/articles/34992793/versions/1)核对 11、12、13 号 T 组压缩包，分别对应 71379331、71379328、71379361。原始三位词号和中文名来自[作者词表](../../../mapping.csv)。依据[本机留存的 DataCite 元数据](https://api.datacite.org/dois/10.6084/m9.figshare.34992793.v1)记录 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。本次只在本地解码、裁切和提取关键点，不打包或公开分发录像、关键点、人物影像。
- 本次采用发布者给出的第 13 折，将 01–10 号用于训练，11、12 号用于验证，13 号用于测试。本组按人保留原划分。其余 R、E、O 三套由 T 原片经过扰动生成。CSL-Lex 有[再分发限制和身份不明的问题](../../../../cross_sources/README.md)。本次没有引入这些来源。
- 005“你”、020“好”、795“谢谢”均已用于此前的 11–13 号验证或测试，不能再次计作新样本。没有找到符合条件的全新“你”“好”“谢谢”录像。没有使用新闻素材、旧版识别结果或任何预测分数来选择输入。
- 核对本地 NationalCSL-DP 的 `.work/gloss.csv` 动作号与 [CNSL-bench 词目](https://github.com/rzhao-zhsq/CNSL-bench/blob/main/data/cnsl_bench.json)。手形分组依据词目文字，不代表逐段录像的真实手形均已人工核实。已尽量排除已知同形和近义项，剩余词义、手势差异仍需人工复核。

## 预先冻结的选择规则

[freeze.py](freeze.py)根据[固定训练清单](../../../training043.csv)剔除每人使用过的 212 个原始词号，核对 09、10 号增补清单，再从余下的 788 个词号选取下列两组。选完先保存 [cases.csv](cases.csv) 与 [frozen.json](frozen.json)，随后单独执行提取。三人使用同一份 84 个词号，完整保留样本，无按模型表现筛选或重抽。

1. `same` 共 4 个词号 × 3 人。把 236 个识别词在 CNSL-bench 中的词目及括号内同形词与原始标签逐字核对，再用 NationalCSL-DP 主词目确认编号。仅四项与已有动作号对应。

| 词号 | 原词 | 动作编号 | 已知的应用词义限制 |
|---|---|---|---|
| 013 | 不 | 0927 | 不能直接推定意愿“不要” |
| 176 | 喝 | 3504 | 不能判定喝的是水 |
| 320 | 数 | 6304 | 不能判定为“多少”的问句 |
| 899 | 难受 | 0881 | 不能断定是身体不适或情绪难过 |

这 12 段仅作同形词核对。字段 `target` 为动作编号，按编号一致、不一致和未回答单列。核对编号不表示用户所见词义准确，不合并到已验证正例或词外误报。参见[此前 01–08 号同形词复核](../../../aliases.md)。

2. `outside` 共 80 个词号 × 3 人。保留至少两个汉字的标签，只取原库中去除编号后有唯一对应词目的词。排除程序目录 `tools/research/*.txt` 中已列出的动作编号、应用词目与分词、同形词、与已确认词义的直接交集。另在抽取前保守排除 962 教师、420 良好、198 简单、391 必要、926 开水、785 完整、093 正常、062 方法、071 大家等与已知词义容易混淆的词。每条 `target=outside`，`gloss_id` 仅供查看原词目，不作预测目标。
3. 去除词目“【”后的附注，以描述中是否出现“食指”或“食、”以及“拇指”或“拇、”为准，分为 `ix`、`th`、`ixth`、`neutral` 四层。按 `SHA-256("held048:" + 三位词号)` 字节升序，各取前 20 个词号。三人各 20 条，共每层 60 条。含食指或拇指描述的占 180 / 240。分层有意偏向易误触手形，不按实际词频加权。
4. 由本机 01–08 号全库文件索引、09–10 号原始压缩包、11–13 号既用的 636 条源文件，得到 10,636 个对照原片 SHA-256。新 252 个摘要互异，与对照组无交集。该检查不能排除同一人的重复出演、重编码或动作相似。
5. `outside` 组应分别报告直接返回具体词、泛问候、双项对照、单项示范、局部提示和仅重试。建议同时分开报告 11–12 号验证组及 13 号测试组，保留所有未答输入作为分母。

## 提取、加载与核验

使用已有 [CSL-Robust 采集代码](../../../holdout/replay_holdout.py) 的 `init` 和 `measure`。核对采集脚本、检测器和版本，取画面中央 3∶4 区域，缩放至 480×640，按时间戳以 12 帧每秒采样，超过 3.6 秒时取中间窗口。

脚本按当时冻结的文件和路径原样归档。复现时将本目录内的 `freeze.py`、`prepare.py` 和 `verify.py` 按原始字节放到项目根目录的 `.work/held048/`。需要本地三份 T 压缩包（`.work/hold040/11.zip` 至 `13.zip`）、训练压缩包和文件索引、[输入依赖和 SHA-256](frozen.json)中列出的原始词表与授权记录。模型输入文件及原视频只保留在本地工作目录。从项目根目录运行。已有冻结输入时只需运行 `verify.py` 核验。完整复现使用同一份本地源文件、Python 3.11 及以上和项目检测环境。以下命令均不调用手语分类器。

```powershell
python -B -X utf8 .work/held048/freeze.py
python -B -X utf8 .work/held048/prepare.py
python -B -X utf8 .work/held048/verify.py
```

[inputs.csv](inputs.csv) 与 `clips.bin` 严格同序，均已核对原片 SHA-256。二进制直接兼容项目 [Replay.cs](../../../../../Replay.cs) 的输入格式，宽高比参数 `0.75`。每段以小端 int32 帧数开头，随后是每帧 262 个小端 float32，前 130 项为双手，后 132 项为人体。文件无其他头部。总数和摘要见 [ready.json](ready.json)。

```python
from pathlib import Path
import csv, struct
import numpy as np

root = Path('.work/held048')
with (root/'clips.bin').open('rb') as data, (root/'inputs.csv').open(encoding='utf8') as index:
    for row in csv.DictReader(index):
        count, = struct.unpack('<i',data.read(4))
        assert count == int(row['samples'])
        points = np.frombuffer(data.read(count*262*4),dtype='<f4').reshape(count,262)
    assert not data.read(1)
```
