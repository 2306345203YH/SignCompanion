# 0.5.4 疑问词与地点指示动作核对

**看“哪些”和“哪几个”时，先看竖食指横摆出现在动作的哪一段。** “哪些”示范在横摆前有分处点指，“哪几个”示范在横摆后会张开五指。只看到中间的横摆，不能断定对方问的是“什么”或“哪里”。

## 五个整词的播放范围

词头链接指向 [CNSL-bench 的词典对照资料](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/README.md)。各片保留 [NationalCSL-DP v3](https://doi.org/10.6084/m9.figshare.27261843.v3) 该机位提供的全部图像帧。以下帧号从 1 开始，同一动作的不同机位分别计数。

| 查询词与编号 | 示范者与正面视频 | 连续观看时的核对点 |
|---|---|---|
| [哪些 · 0858](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L3682) | 07 号，[15 帧](../../unity/Assets/CSL/Phrases/0858.mp4) | 第 4–7 帧食指在身前移动并点指，第 7 帧指尖向下。第 8–10 帧转为竖食指横摆。前半段有运动模糊，无法逐次计数 |
| [哪几个 · 1919](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L3683) | 05 号，[15 帧](../../unity/Assets/CSL/Phrases/1919.mp4) | 第 4–6 帧先摆食指，第 7–9 帧转掌朝内、张开五指。词目写明各指交替点动，逐帧只能辨认短暂的指形变化 |
| [谁 · 5637](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L4708) | 01 号，[22 帧](../../unity/Assets/CSL/Phrases/5637.mp4) | 第 8–13 帧手指从下巴附近绕过脸侧、额前，再回到下巴附近。第 14–17 帧竖食指轻晃 |
| [为什么 · 3492](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L5272) | 07 号，[12 帧](../../unity/Assets/CSL/Phrases/3492.mp4) | 第 4–7 帧拇指和食指分开，手腕转动并伴随头部倾斜。词目要求左右转动两下，帧间隔较大，很难只看截图数清次数 |
| [怎样 · 4525](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L6204) | 07 号，[20 帧](../../unity/Assets/CSL/Phrases/4525.mp4) | 第 7–8 帧双手在脸颊两侧变换高低，拇指与食指张成角。第 10–12 帧双掌翻向上，向两边摊开 |

原始词表把 0858、1919 分别记作“哪些1-1”和“哪些1-2”。词典在第二种打法后附“哪几个”，因此把两个查词入口分开，便于逐一回看。这两种打法都可以表达“哪些”，不能据此推断说话人一定在强调数量。“哪几个”整词使用 1919，“几个”沿用旧条目。本轮保留完整词头，没有开放单字“哪”参与任意分词，也没有增加“怎么、如何、什么样”的快捷查法。

## “哪里、那里、这里”看什么

| 词头 | 正面与左侧面分别能确认的动作 |
|---|---|
| [哪里、什么 · 0109](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L4453) | 07 号[正面](../../unity/Assets/CSL/0109.mp4)第 5–8 帧竖起食指横摆并偏头，[左侧面](../../unity/Assets/CSL/Left/0109.mp4)第 6–8 帧能看到伸指位置。两个查询共用这个词目。此次查阅的两份词表中未找到另列“哪里”的独立编号。询问事物或地点要结合上下文判断 |
| [那里 · 5742](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L3684) | 05 号[正面](../../unity/Assets/CSL/5742.mp4)第 8、10 帧向外点出。[左侧面](../../unity/Assets/CSL/Left/5742.mp4)第 9、11 帧看伸出的手臂，第 10 帧看回收 |
| [这里 · 4652](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L6275) | 01 号[正面](../../unity/Assets/CSL/4652.mp4)第 6、8 帧食指向下点出。新增同一人的[左侧面](../../unity/Assets/CSL/Left/4652.mp4)第 7、9 帧向下点，第 8 帧抬回。示范中的指向适用于眼前场景，实际交流中指向可随地点改变 |

## 验证与限制

- [上版问句末词复测](../../tools/research/experiments/test053/rates.md)的第 153、117 条均标注为“哪些”，在部分或全部采样率下出现过 0109 的相似动作提示。能看到横摆的局部相似性，无法用这个片段证明整词识别正确。五个新增词仅用于播放，均未写入识别标签。
- [词库检查](../../tools/official/check_index.py)核对原始词头、片段编号、补充视频哈希、源帧数量、侧面示范者和 Unity 镜像。[生成脚本](../../tools/build_signs.py)按 256 × 256、每秒 6 帧编码，再按帧顺序解码对照。此次增加的五段正面共 84 帧，另加 15 帧侧面。低帧率下部分细小指动仍不清楚，均保留待手语使用者复核的标记。
- [分词回归](../../tools/official/check_split.py)运行实际 C# 查词代码。与 0.5.3 相比，原有 96,718 个去重的双词输入返回相同队列，新增 3,135 个双词输入全部按原两个词及先后顺序入队。另从 6,707 个对照词头提取 8,179 个不重复的连续汉字段，逐个比较两版查词结果，仅表中五个整词从缺片变为可查。查词测试不评价整句的自然手语语序或相机识别率。
