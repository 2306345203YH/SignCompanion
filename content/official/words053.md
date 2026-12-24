# 0.5.3 问句用词与同人双视角核对

**“可以”和“能”共用一段示范，关键是立掌后四指弯一下。“会”从前额向前伸手。表示开会时要看双手示范。** 查词时可以先看正面辨手形，再看侧面辨手指与手腕的运动方向。

## 三条提示的适用范围

| 词条 | 看哪一帧 | 提示要点与限制 |
|---|---|---|
| [可以 · 2498](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L2994) | 01 号[正面](../../unity/Assets/CSL/2498.mp4)第 6 帧掌心朝外，第 7 帧食指至小指弯下。看[左侧面](../../unity/Assets/CSL/Left/2498.mp4)第 9–10 帧，尤其中指指尖相对指根的位置 | 先立掌再弯四指，配合肯定表情。第 11 帧已经开始放手，单看腕部下落容易把动作看成手掌向下压。片中表情较轻，不能只凭表情判断 |
| [能 · 2498](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L2994) | 同上。原词名“可以”，词目另收“能、能够” | 查“能”时取能够义。同一动作不能独立区分许可和能力。物理学中能量的用法不在本次验证范围内 |
| [会 · 5554](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L2364) | 01 号[正面](../../unity/Assets/CSL/5554.mp4)第 6 帧指尖靠近前额，第 8–9 帧向前伸。[左侧面](../../unity/Assets/CSL/Left/5554.mp4)第 7–8 帧看接近前额，第 9–10 帧看手离开额头，指尖向前 | 原始 gloss.csv 中文为“会”，英文写作 Meeting。视频符合中文词目所示的并指触额再前伸。孤立画面无法单独确定是将来可能发生、具备某种能力还是其他含义。表示会议请查[开会 · 5060](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L2926)，[正面](../../unity/Assets/CSL/5060.mp4)第 7–10 帧是两手同时屈伸手指 |

[诊疗问句末词复测](../../tools/research/experiments/newtest052/README.md)中，标注为“可以、能”的个别片段曾按“前压”描述外观。这里按词目补充四指动作，保留原[逐条记录](../../tools/research/experiments/newtest052/cases.csv)供比较。第 338 条问句末尾用两指横摆，不能据中文句义把它当成 2498 的典型示范。第 4 条“会”涉及未来可能发生的事，主要动作可以对照，词义要结合上下文。

## 其他相近动作

| 对照 | 可见差别 | 容易误解的地方 |
|---|---|---|
| [要 · 0317](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L5837)与[需要 · 5610](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L5684) | 08 号[要的正面](../../unity/Assets/CSL/0317.mp4)和[侧面](../../unity/Assets/CSL/Left/0317.mp4)第 3–4 帧掌心朝上向自己收一次。05 号[需要的正面](../../unity/Assets/CSL/5610.mp4)第 5–8 帧掌心朝上，[侧面](../../unity/Assets/CSL/Left/5610.mp4)第 5→6 帧收近，第 7 帧伸出，第 8 帧再收近 | 词目 0317 也有需要义。两段示范的次数可以比较，中文用词仍可能重合 |
| [不可以 · 2958](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L526)与[不能 · 5877](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L527) | 同为 01 号。前者[正面](../../unity/Assets/CSL/2958.mp4)第 8–9 帧伸出食指，[侧面](../../unity/Assets/CSL/Left/2958.mp4)第 6–8 帧向下甩。后者[正面](../../unity/Assets/CSL/5877.mp4)第 8–9 帧伸出小指，见[侧面](../../unity/Assets/CSL/Left/5877.mp4)第 6–8 帧 | 2958 表示外界条件限制或禁止，5877 表示自身条件不允许。侧面手指会互相遮挡，先看正面分清哪根手指。中文“不行、不能”都有多种用法 |
| [是 · 0198](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L4593)与[不是 · 3439](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L517) | 前者[侧面](../../unity/Assets/CSL/Left/0198.mp4)第 7–9 帧可见叠指向前下方顿动。后者[正面](../../unity/Assets/CSL/3439.mp4)第 6–8 帧可见叠指横移、回摆 | 后者的 07 号侧面第 8–10 帧手指投影重叠，不能补清两次横摆，沿用[正面示范](review_045.md)。问句还应核对[“是不是”的表情和语境](senses_044.md) |
| [什么、哪里 · 0109](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L4453) | 07 号[正面](../../unity/Assets/CSL/0109.mp4)第 5–8 帧可见食指左右移动并带疑问表情。[侧面](../../unity/Assets/CSL/Left/0109.mp4)第 6–8 帧可对照伸指位置 | 这个动作还可表示“哪”。镜头里只有手指时不能确定是在询问事物还是地点 |

## 三个缺片与语境复查

本次另查 [CSL-Clinic 作者公开的测试清单](https://huggingface.co/datasets/rzhao/CSL-Clinic/blob/0fb1a08cadb7065ea49ca81577fed98495ec5314/test/metadata.csv)。按去掉表头后的顺序从 1 起数。检索 500 条手语词序和中文句子，“听、失聪、聋、救、急、鼓劲、加油、鼓励、助威”共匹配四条记录。第 35、472、491 条讨论听力，第 74 条讨论急诊。未找到表示当下没听见、遇险呼救、给人鼓劲的单独示范。[龙岗政府的赛场报道](https://www.lg.gov.cn/gab/zwdt/content/post_12267502.html)提到手语助威，没有给出这个单词的独立动作。本轮继续保留[加油、救命、听不见的缺片说明](lookup051.md)。

按空白分词后统计包含完整词的行数，“可以”27、“能”17、“会”17、“要”31、“需要”1、“不行”10、“是”42、“不是”3、“哪里”7、“什么”86。相同句子可能计入多个词。文字命中不代表画面使用词典的对应打法。只用[研究语料](https://github.com/rzhao-zhsq/CSL-Clinic)核对语境，未将该库问句制作成产品示范。

## 片源和检查

词名链接到 [CNSL-bench 词目](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/README.md)，依据[项目核查办法](README.md)对照 [NationalCSL-DP v3](https://figshare.com/articles/media/NationalCSL-DP/27261843/3) 原词头和示范。帧号从 1 起算，每个机位分别计数。两个机位的起手时间不同，不能按相同帧号直接比较。

新增 5 个同人左侧面，覆盖 6 个查词入口。需要 15 帧、可以与能共 17 帧、不可以 15 帧、会 17 帧、不能 15 帧，合计 79 帧。每段保留全部侧面原帧，未镜像，按[项目编码器](../../tools/build_signs.py)输出 H.264、256 × 256、每秒 6 帧。将 79 帧和同批正面 74 帧逐帧解码，与同人同机位的原图比较。按 OpenCV 三通道 8 位像素计算，153 帧中单帧平均绝对差最大约 2.44。帧序与图像一致性已核对，语义与自然程度仍待手语教师复核。
