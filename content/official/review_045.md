# 0.4.5 易混动作和三个待补词

**“不是”改看横向回摆，“是”从侧面看向下顿动，“菜”从侧面看撮指后上移。** “不是”的新片能看出方向变化，仍看不清完整的两次摇动。加油、救命、听不见仍没有找到词义、动作和使用范围都能确认的真人整段。

## 看哪一帧

按[国家通用手语资料和编号核对办法](README.md)查词。帧号从 1 开始，每个机位独立计数。正面指的是镜头正对示范者，左右手都按示范者本人表述。

| 词和视频 | 示范者与片长 | 如何看 |
|---|---|---|
| [不是 · 正面](../../unity/Assets/CSL/3439.mp4) | 07 号，11 帧 | 看第 6–8 帧。相叠的食指和中指从画面左侧移向中央，随后稍往回摆。按原图左边缘起算，指尖横坐标约为 92、125、115 像素。旧 05 号第 7–9 帧均在 145 像素附近，最后一帧有拖影，几乎看不到横移。 |
| [是 · 正面](../../unity/Assets/CSL/0198.mp4)和[新增左侧面](../../unity/Assets/CSL/Left/0198.mp4) | 01 号，15 帧和 15 帧 | 正面第 6–8 帧先看食、中指相叠。侧面第 7 帧手靠近身体，8–9 帧向前下方顿动。正面不易看出的前后距离，在侧面可以对照手和胸口的位置。 |
| [菜 · 正面](../../unity/Assets/CSL/0356.mp4)和[新增左侧面](../../unity/Assets/CSL/Left/0356.mp4) | 02 号，9 帧和 10 帧 | 两个机位都看第 5–6 帧。先把五指撮在一起，再边上移边张开。正面看五指形状，侧面看指尖高度和手掌离身体的距离。 |

[“不是”的词目](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L517)要求左右晃两下，现有三帧只足以观察方向变化，不能精确计次。第 6 帧和第 8 帧手指也有运动模糊。请结合语境和表情区分[“是不是”](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L4597)，不要根据同一个手形直接断定句意。[“是”的提示](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L4593)强调的是下顿。

[“菜”与“蔬菜”](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L566)要看动作次数。[蔬菜示范](../../unity/Assets/CSL/0356-0356.mp4)保留原来的 02 号正面第 4–8 帧，播放两遍共 10 帧。成片第 2、7 帧出现撮指，第 3、8 帧上移张开。两次使用相同画面，这段只能演示重复次数，无法展示自然连做时的过渡。

## 保留现有示范

| 容易混淆的词 | 对照提示 |
|---|---|
| [买](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L3439)和[卖](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L3443) | 01 号均先用右手背轻拍左掌，之后只看右手。[买的侧面](../../unity/Assets/CSL/Left/3993.mp4)第 8–9 帧右手移回身前，[卖的侧面](../../unity/Assets/CSL/Left/6254.mp4)第 6–8 帧右手越过左掌继续向外。 |
| [他、她、他们](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L4821-L4822)和[那里](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L3684) | 05 号[他](../../unity/Assets/CSL/6450.mp4)第 6–7 帧食指指向侧方第三人。[他们](../../unity/Assets/CSL/2441.mp4)第 6 帧同样指向侧方，第 8–11 帧还要掌心向下水平转半圈。[那里的侧面](../../unity/Assets/CSL/Left/5742.mp4)第 9、11 帧两次指向地点，10 帧稍收回。指向随对象的位置而变。 |
| [五](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L6681)、[多少](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L4688)和菜 | 01 号[五](../../unity/Assets/CSL/5513.mp4)第 7–9 帧张开五指后停住。[多少](../../unity/Assets/CSL/6304.mp4)第 6–8 帧掌心朝自己、指间距变化。询问数量应看指尖交替点动。五也可以掌心朝内，不能单凭掌向判断。原库正面都难以逐指计数，侧面指尖重叠。菜先有撮指再张开。 |

## 三个待补词

重新在 [CNSL-bench](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json) 的 6,707 项词目和描述中检索，并在内存中核对[词典派生库](https://github.com/tuzengji/chinese-sign-language-dictionary)的 6,699 条动作说明和 8,687 条释义。只用文字确认含义，未将原书图文加入软件。使用这两份索引无法穷尽所有自然会话用法。

| 需要表达的意思 | 补查结果 |
|---|---|
| 加油，为对方鼓劲 | [1398](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L2515)用于车辆加燃油，容易混淆的 [CSL-Robust 976](verification_040.md)也已核过。“打气”出现在[喷雾器](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L3896)、[气筒](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L4045)的动作说明里。[鼓励](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L1950)、[喝彩](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L2173)各有对应动作，[已有口号用例](phrase_evidence.md)涉及地方打法，尚不能确定本场景的国家通用打法。 |
| 救命，遇险者发出紧急呼救 | [救](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L2837)和[救助](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L2840)未明确表示当事人发出紧急呼救。已有会话中让人救第三者、事后叙述获救等片段，也难确定遇险者的完整动作。 |
| 听不见，当时听不到声音 | 补查[失聪的两种打法](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L3325-L3326)和[既有材料](coverage_041.md)。临时听不到声音不能推断说话人失聪，没听清或没听懂又是不同情况。 |

另查 [CSL 与 SLR500 的发布页](https://ustc-slr.github.io/datasets/2015_csl/)，获取数据需按发布方协议办理。未从资料页核实这三种语境和可随应用分发的真人片段。此次未加入新的外部视频。

## 来源与复核

取自 [NationalCSL-DP v3](https://doi.org/10.6084/m9.figshare.27261843.v3)。对上表涉及的 10 个编号，各比较 01–08 号正面和左侧面，共 160 段。解码检查正面 1,050 帧和侧面 1,140 帧，先抽看各段，再放大候选的相邻手形。未用 09、10 号选片。对照旧版目录和 MP4 核验原片人员，另逐帧比对蔬菜的重复片段。

三个候选共 36 帧。每条保留全部原始帧及帧序，使用[项目编码参数](../../tools/build_signs.py)生成 256×256、每秒 6 帧的 MP4。逐帧回读后的单帧平均像素绝对差最大约 2.55，取值范围 0–255。07 号“不是”和两条新增侧面的配套正面均通过 0.4.4 的 C# 回放，编号分别为 3439、0198、0356。示范者属于训练组，回放仅查对应关系。侧面不作正面相机测试，手语表达仍待使用者复核。

在根目录补齐[原片和依赖](../README.md)时，可单独复取本轮变更的三个源片。

```powershell
python -B tools/csl_frames.py 7 '3439'
python -B tools/csl_frames.py 1 '0198' --left
python -B tools/csl_frames.py 2 '0356' --left
```
