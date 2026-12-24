# 0.5.0 易混手语和词义核对

**要先看动作用在哪里，再看它往哪儿动。** 例如，“你”指人，“那里”朝地点点两下。单看伸出的食指不够。“要”和“需要”还有重叠的打法，识别时不宜强行二选一。

以 0.4.9 为检查起点，按[国家通用手语对照办法](README.md)比对 [CNSL-bench 固定版索引](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/README.md)和 [NationalCSL-DP v3](../../unity/Assets/StreamingAssets/NOTICES/NationalCSL-DP.txt) 示范。词名链接到对应释义原始行，数字链接到本地正面或左侧面视频。每秒 6 帧，各机位从 1 独立计数，左右按示范者本人表述。下列手机提示为建议文案，尚待手语教师审核。

## 最容易影响理解的动作

| 词目 | 建议手机提示 | 实拍依据与使用范围 |
|---|---|---|
| 你好、您好 · [你](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L3754)＋[好](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L2138) | 先指向对方，再竖拇指，留意表情 | 组合片[正 4–6](../../unity/Assets/CSL/1925-2092.mp4)、[侧 4–6](../../unity/Assets/CSL/Left/9001.mp4)见前指，[正 8–11](../../unity/Assets/CSL/1925-2092.mp4)见拇指和笑意。第 6、7 帧间有剪接。[问候课例](https://www.zcse.edu.cn/info/1696/41871.htm)可对照场景。[自然句对照](../../tools/research/experiments/fresh048/windows.csv)中的近况询问和“好朋友”也有相似片段，勿凭两步断定问候。 |
| [你、您](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L3754)与[那里](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L3684) | 你指向对方，那里朝地点点两下 | [侧 6–9](../../unity/Assets/CSL/Left/1925.mp4)伸向对方后保持。[侧 9–11](../../unity/Assets/CSL/Left/5742.mp4)先指、稍收、再指。指向随对象改变，不能规定“那里”固定朝某一边。“你”还可摊掌指向对方。 |
| [这里](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L6275)与[走路](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L6628) | 这里向下点两下，走路用两指交替 | [正 5–8](../../unity/Assets/CSL/4652.mp4)食指两次下点。[正 5–9](../../unity/Assets/CSL/1887.mp4)食指和中指朝下，像双腿迈步。 |
| [我](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L5323)、[我们](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L5324)、[自己](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L6588) | 我指自己，我们再平划半圈 | [正 6–8](../../unity/Assets/CSL/1928.mp4)指胸前。[正 6–12](../../unity/Assets/CSL/0488.mp4)指完后掌心朝下横划。[正 7–9](../../unity/Assets/CSL/0225.mp4)食指立在左胸旁，词目要求碰两下，片中次数不清。 |
| [他、她](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L4821)、[你们](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L3756)、[他们](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L4822) | 你们先指对方，他们先指侧方，再划半圈 | [正 5–7](../../unity/Assets/CSL/6450.mp4)侧指第三者，不能辨别性别。[正 9–15](../../unity/Assets/CSL/6571.mp4)先指对方再横划。[正 5–11](../../unity/Assets/CSL/2441.mp4)先侧指，再在身体一侧划动。 |
| [要、想要](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L5837)与[需要](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L5684) | 掌心朝上，收一下也可表示需要 | [侧 3–5](../../unity/Assets/CSL/Left/0317.mp4)向自己收一次。另一打法“需要①”轻收两下，[正 5–8](../../unity/Assets/CSL/5610.mp4)看掌心和手肘，正面纵深不明显。两种都能表达需要。 |
| [水①](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L4709)与[嘴](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L3039) | 嘴沿唇绕圈，少量水用食指贴下唇 | [正 7–12](../../unity/Assets/CSL/1167.mp4)张口，指尖沿嘴周移动。[正 7–9](../../unity/Assets/CSL/1879.mp4)指尖朝下唇停住，[侧 8–10](../../unity/Assets/CSL/Left/1879.mp4)看接近位置。此处指少量或小面积的水，[大面积的水](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L4710)另有打法。 |
| [爸爸](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L1710)、[妈妈](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L3659)与[一](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L6677) | 爸爸用拇指，妈妈竖食指贴唇 | [正 5–7](../../unity/Assets/CSL/0396.mp4)拇指靠近嘴唇。[正 8–10](../../unity/Assets/CSL/2832.mp4)食指竖直靠唇，和“水①”斜指下唇对照。[正 6–7](../../unity/Assets/CSL/5504.mp4)食指在身前，不贴嘴。 |
| [回家①](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L2350)与[同学①](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L5043) | 即将回家先外挥，再搭屋顶 | [侧 7–9](../../unity/Assets/CSL/Left/0869.mp4)从胸前挥出，[正 11–13](../../unity/Assets/CSL/0869.mp4)双手搭屋顶。[正 7–13](../../unity/Assets/CSL/1104.mp4)先分指，后双掌向内摊开。[已经到家或嘱咐回家](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L2351)有向内收的另一打法。 |
| [休息、休假](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L5672) | 双手交叉贴胸，休息或休假看语境 | [正 5–6](../../unity/Assets/CSL/6105.mp4)交叉，[侧 5–8](../../unity/Assets/CSL/Left/6105.mp4)贴近上胸再放下。[请假](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L4176)前面另有动作，单凭这段无法判断是否在向别人请假。 |
| [十](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L6686)与[是](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L4593) | 十叠指停住，是叠指向下一顿 | [正 5–8](../../unity/Assets/CSL/1658.mp4)食指、中指相叠保持。[正 6–8](../../unity/Assets/CSL/0198.mp4)与[侧 7–9](../../unity/Assets/CSL/Left/0198.mp4)有向前下方的顿动。数字十还可以用拇指、食指搭十字。 |
| [不是](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L517)与[是不是、是否](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L4597) | 叠指左右摇，提问还要看疑问表情 | [正 6–8](../../unity/Assets/CSL/3439.mp4)可见回摆，[正 6–8](../../unity/Assets/CSL/Phrases/2384.mp4)另见偏头。两词都要求左右晃两下，片中无法可靠计次。偏头本身不足以判为疑问。 |
| [好](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L2138)与[谢谢](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L1766) | 好竖拇指停住，谢谢向前弯两下 | [正 5–8](../../unity/Assets/CSL/2092.mp4)拇指伸直。[侧 7–11](../../unity/Assets/CSL/Left/1325.mp4)拇指伸、弯、再伸、再弯。两段均可见笑意。 |
| [有](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L6046)、[没有②](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L3497)与[零](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L6676) | 有弯食指，没有捏圈晃，零捏圈停住 | [侧 6–9](../../unity/Assets/CSL/Left/4910.mp4)能看出食指向内弯，难数清词目要求的两次。[正 6–10](../../unity/Assets/CSL/0999.mp4)指圈横摆，[正 6–8](../../unity/Assets/CSL/4079.mp4)指圈停住。 |
| [没关系➋](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L3488) | 双手套环再拉开两次，表示不要紧 | [正 6–11](../../unity/Assets/CSL/2009.mp4)两次分开。[没有关联](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L3487)是另一义项，不能将安慰语直接用于说明人或事没有关联。 |

## 三段离线补充示范

**表达思念时可直接查“想念”，人已经到家时可查“回到家”，说明彼此无关时可查“没有关联”。** 三个入口仅供查词播放。识别编号留空，未把它们计作相机新增类别。

| 原词释义 | 补充视频 | 逐帧核对和选片理由 |
|---|---|---|
| [想念、思念、怀念](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L5514) | [想念 3330](../../unity/Assets/CSL/Phrases/3330.mp4) · 07 号，15 帧 | 第 6–8 帧食指在太阳穴旁绕动，第 9–10 帧换成张掌贴额，第 11 帧离开。额旁的指向变化和后续拍额均可见，低帧率下无法确认绕动圈数。[想、思考](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L4751)没有后面的拍额。 |
| [回家②](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L2351) | [回到家 2940](../../unity/Assets/CSL/Phrases/2940.mp4) · 07 号，15 帧 | 第 5 帧拇指与小指伸出，第 6–7 帧手向胸前收，第 9–10 帧双手搭屋顶。第 5、7 帧都能分清伸出的两指。这里取已经到家义，同一词目还可用于嘱咐别人回家。对照[即将回家](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L2350)先向外挥。 |
| [没关系➊](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L3487) | [没有关联 3423](../../unity/Assets/CSL/Phrases/3423.mp4) · 01 号，17 帧 | 第 6–7 帧双手的拇指、食指相套，第 8–9 帧向两侧拉开一次。与同一人示范的[不要紧](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L3488)对照，后者第 9 帧重新套环后再次拉开。 |

使用[原图获取脚本](../../tools/csl_frames.py)核查 3330 的 01–08 号正面素材，另对比 2940 和 3423 的 01、04、07 号素材。按[项目编码脚本](../../tools/build_signs.py)保留所选三段的所有 47 帧，未裁剪、拼接或插帧。成片逐帧解码并与原图比对，单帧所有像素和颜色通道的平均绝对差最大约为 2.43（以 255 为满值）。[补录清单](../../.work/senses050/additions.json)保存原始词名、示范者、帧数和 SHA-256。

另查 01 号 5278 原图，第 6–10 帧掌心朝下横移，交替点指的细节较难辨认。[水②](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L4710)仍仅作释义对照。

## 共用动作和相近动作

[300 词目录](../sign_catalog_300.csv)中 256 个词关联 237 个识别编号，其中 18 个编号各自对应多个词，共 37 个词。加入[同形词](../senses.json)后，260 个入口仍为 237 个编号，其中 21 个编号对应多个词，共 44 个词。上表和下表覆盖这 21 个编号。给定动作有时能确认手形，却不能决定中文用词。

| 词目 | 建议手机提示 | 可核对的帧和语境 |
|---|---|---|
| [再见、回头见](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L6181)与[不、不要](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L494) | 挥手可告别，也可劝阻，注意表情 | [正 6–10](../../unity/Assets/CSL/4046.mp4)手举到头旁，[正 7–11](../../unity/Assets/CSL/0927.mp4)手在胸前。片中高度有别，实际表达还要看告别或劝阻的场景。 |
| [丈夫、妻子](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L32) | 双拇指相对弯动，所指配偶看语境 | [正 9–12](../../unity/Assets/CSL/4861.mp4)双手靠近，拇指相对。单独截取这一步无法确定指谁。 |
| [家、家里、房间](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L2518)与[客户、客厅](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L3004) | 客户或客厅先交替移掌，再搭屋顶 | [正 6–9](../../unity/Assets/CSL/5726.mp4)只有屋顶形。“房间”是房的相关用法。[侧 9–11](../../unity/Assets/CSL/Left/5648.mp4)双掌交替，[正 9–11](../../unity/Assets/CSL/5648.mp4)收成屋顶。 |
| [卫生间、厕所](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L609)与[三](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L6679) | 三保持手形，卫生间轻晃 | [正 7–8](../../unity/Assets/CSL/2659.mp4)后三指直立。[正 7–8](../../unity/Assets/CSL/6149.mp4)手在脸侧，帧数太少，难以确认完整晃动。 |
| [饭、吃饭](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L1561)与[餐厅、饭店](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L4561) | 用两指往嘴边拨，接屋顶表示餐厅 | [正 5–8](../../unity/Assets/CSL/3388.mp4)像用筷子吃饭。[正 7–12](../../unity/Assets/CSL/2492.mp4)进餐后接屋顶，这里的饭店限用餐场所。 |
| [喝、喝水](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L2145)与[渴](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L2995) | 喝模仿端杯，渴在喉前开合手指 | [正 6–8](../../unity/Assets/CSL/3504.mp4)手移向嘴边，喝的内容看语境。[正 7–9](../../unity/Assets/CSL/5807.mp4)张嘴，手在喉前。 |
| [快、马上、快一点](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L3064) | 拇食指捏圈快划，表示立刻或加快 | [正 6–8](../../unity/Assets/CSL/0477.mp4)手快速横移，须结合语境分辨时间和速度。 |
| [数量、多少](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L4688)与[价格、多少钱](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L2535) | 先比钱再动手指，表示问价 | [正 6–8](../../unity/Assets/CSL/6304.mp4)朝自己张开五指并点动。[正 8–9](../../unity/Assets/CSL/5421.mp4)有[钱](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L4086)的手势，[正 11–14](../../unity/Assets/CSL/5421.mp4)再示数量。 |
| [绿色、茶](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L636) | 右手向上捋过左手，颜色或茶看语境 | [正 8–11](../../unity/Assets/CSL/2533.mp4)右手过左手四指，也可能表示叶或茶叶。 |
| [哪里、什么](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L4453) | 竖食指左右摆，看是在问地点还是事物 | [正 6–8](../../unity/Assets/CSL/0109.mp4)食指向旁摆，头略偏。问地点时还需结合指向和上下文。 |
| [读书、看书](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L1368) | 双掌向内像捧书，视线朝手 | [正 8–11](../../unity/Assets/CSL/5142.mp4)看摊开的双手。这里取阅读义。 |
| [完成、结束](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L5184)与[开始](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L2930) | 完成收指下甩，开始双掌斜上分开 | [正 5–8](../../unity/Assets/CSL/5291.mp4)两手先收指、再往下甩开。[正 6–8](../../unity/Assets/CSL/3308.mp4)两手分开上移。 |
| [高兴、开心](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L1800)与[现在](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L5488) | 掌心都朝上，高兴上提，现在下移 | [正 5–8](../../unity/Assets/CSL/5716.mp4)两次上提并微笑，[正 7–10](../../unity/Assets/CSL/6618.mp4)朝下轻动。看运动方向，勿把掌心翻转。 |
| [昨天](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L6659)与[刚才](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L1773) | 昨天竖食指后划，刚才捏指往后动两下 | [正 5–8](../../unity/Assets/CSL/4466.mp4)一指划至头侧后方。[正 9–13](../../unity/Assets/CSL/2187.mp4)在肩前做短促的重复动作。 |
| [知道、明白](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L6361)与[不知道②](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L534) | 知道用食指，不知道可用小指点太阳穴 | [正 7–10](../../unity/Assets/CSL/6654.mp4)食指触、离、再触。[正 8–9](../../unity/Assets/CSL/3147.mp4)小指在额侧，难数清词目的两下。 |
| [不明白、不会](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L533)与[会](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L2364) | 不懂横过前额并弯指，会从额前伸出 | [正 7–9](../../unity/Assets/CSL/4639.mp4)手从额前向侧方移动并收指，也表示不知道。[正 5–9](../../unity/Assets/CSL/5554.mp4)指尖从额前向前移。 |
| [可以、能](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L2994)与[不可以](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L526)、[不能](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L527) | 外界不许甩食指，自身做不到甩小指 | [正 6–7](../../unity/Assets/CSL/2498.mp4)立掌后四指弯下。[正 7–9](../../unity/Assets/CSL/2958.mp4)食指下甩，[正 7–9](../../unity/Assets/CSL/5877.mp4)小指下甩。中文“不能”可能表达这两种意思。 |
| [工作、上班①](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L1858)、[上班②](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L4398)与[下班①](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L5456) | 上班可先搭工字或上指，下班先下指 | [正 7–12](../../unity/Assets/CSL/2130.mp4)先搭工字，[正 6–10](../../unity/Assets/CSL/3670.mp4)先上指，[正 4–8](../../unity/Assets/CSL/0158.mp4)先下指。三段最后都碰拳。 |
| [买](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L3439)与[卖](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L3443) | 右手背拍左掌，买往回收，卖往外送 | [侧 8–10](../../unity/Assets/CSL/Left/3993.mp4)右手收近身体，[侧 6–8](../../unity/Assets/CSL/Left/6254.mp4)移过左手向前伸。 |
| [手机](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L4615)与[零](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L6676) | 手机像在耳边接听，零在身前捏圈 | [正 7–11](../../unity/Assets/CSL/4187.mp4)手在耳旁，既可指手机又可指打手机。[正 6–8](../../unity/Assets/CSL/4079.mp4)在身前捏圈。 |
| [汽车](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L4050)与[车站](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L743) | 转方向盘后两指立在掌上，指汽车站 | [正 7–15](../../unity/Assets/CSL/2776.mp4)可指车或开车。[正 7–12](../../unity/Assets/CSL/5894.mp4)先有驾驶动作。词目中火车站的起手不同。 |
| [累](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L3151)与[紧张](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L2757) | 累捶肘窝，紧张两手指尖相碰 | [正 5–7](../../unity/Assets/CSL/2455.mp4)右拳碰左臂。[正 7–10](../../unity/Assets/CSL/6363.mp4)两手靠近，上下相对。 |
| [欢迎②](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L2303)与[开会](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L2926) | 欢迎在头两侧转腕，开会双手弯指 | [正 6–9](../../unity/Assets/CSL/5816.mp4)双手在头旁转动。[正 7–10](../../unity/Assets/CSL/5060.mp4)手指弯曲、打开、再弯曲。 |
| [害怕](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L5228)与[危险①](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L5227) | 按胸可指害怕或危险，看表情和场景 | [正 4–7](../../unity/Assets/CSL/1188.mp4)手在胸前按动。该词属于“危险②”。[正 4–8](../../unity/Assets/CSL/2310.mp4)右手小指在左食指上晃动。 |

## 识别与查词的边界

[0.4.9 识别回放](../../.work/before_050/tools/research/evaluation.csv)中，以下六组各有两次并列候选。嘴和水、昨天和刚才、你们和他们、高兴和现在、谢谢和好、妈妈和一。并列提示是待确认状态，不能当成直接答对或直接误答。另有三次直接误答值得核查。

| 测试词 → 直接回答 | 回看时应强调 |
|---|---|
| 09 号“你” → “那里” | 对照上表侧面中是否有第二次指点，以及所指对象是人还是地点。 |
| 09 号[安心](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L57) → [小心](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L5561) | 小心先捏拇指和小指，再比心。[正 6–7](../../unity/Assets/CSL/2420.mp4)单手起势，[正 10–12](../../unity/Assets/CSL/2420.mp4)双手成心形。“安心”词目第一步是平掌下按。 |
| 10 号[哭](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L3051) → [麻烦你](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L3411) | 麻烦在嘴前弯指点动。“哭”词目从眼部向下划。[正 6–9](../../unity/Assets/CSL/2133.mp4)只展示“麻烦”，[请求语境另见例句](phrase_evidence.md)。 |

后两项是词库外输入。这里只检查现有回放记录、词目和应用示范，未用测试者画面选片。提示词的改进不能据此折算为识别率的提高。

### 可复查的分词结果

[本机核查脚本](../../.work/senses050/check.py)从 [0.4.9 控制器](../../.work/before_050/unity/Assets/Scripts/SignAppController.cs)提取六条别名、整词查询和分词代码，用 .NET 8 回放，不启动相机。固定版元数据与本机副本的 SHA-256 一致，均为 `5ac137d41af740172ff3bbeeeb37190c6246f64f009de6986f8e521246f864d0`。

从 6,707 条原词名及括号内别义中提取 8,179 个不重复的连续汉字串，另取 314 个可用查词入口两两相接的 98,593 个不同字符串，加上指定例句后去重，共执行 106,759 次查询。8,179 个词名片段中有 232 个能播放，均直接命中含对应原编号的条目。此项只查编号和拆词结果，不能验证句子是否达意。

- **“我想你”有歧义。** 0.4.9 回放结果为“我／想／你”。其中 [想](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L4751) 的[正 9–15](../../unity/Assets/CSL/4489.mp4)在太阳穴旁绕圈，表达思考。[想念](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L5514)还要拍前额。若要表达思念，这三段逐词播放不完整。“我想要水”会分为“我／想要／水”，其中“想要”按掌心向上收回的动作示范。
- **“电灯多少钱”已正确选片。** 结果为“灯／价格”。[电灯](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L1244)的[正 9–13](../../unity/Assets/CSL/3299.mp4)先撮指后朝下张开。无需先插入表示[电或闪电](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L4384)的折线动作。价格片已包含先钱后多少的顺序。
- **“一百”“一千”已有整词映射。** [一百](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L6695)的[正 8–10](../../unity/Assets/CSL/0831.mp4)看食指横挥，[一千](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L6696)的[正 8–11](../../unity/Assets/CSL/1996.mp4)看食指书空。“二十”不能沿用“二、十”拆播，[词目另有弯指动作](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L6687)。冻结版查询“二十”无结果。

仅在冻结版词表后追加这三段清单，再用同一控制器重测。原有 308 个可播放词条两两连接，去重后 94,861 个输入的结果全部不变。新输入“我想念你”得到“我／想念／你”，“我回到家”得到“我／回到家”，“没有关联”直接选中 3423。只增加查词入口时，“我想你”仍选思考义。这个试验只比较词表，未包含后续控制器改动。

## 0.5.0 实际查词结果

**连写“我想你”会选中“想念”，连写“我想回家”会选中“想要”。** 如果要分开查“想”和“你”，在两字之间加空格。下表中的斜线表示切换到下一段示范。

| 输入 | 播放顺序 | 原因 |
|---|---|---|
| 我想你、我想念你 | 我／想念／你 | “想”后是人称词，且这一段到此结束。直接写“想念”也会匹配。 |
| 想 你 | 想／你 | 空格分开查词，“想”按思考义示范。 |
| 我想，你 | 我／想／你 | 逗号也会切断前后词的联系。 |
| 我想回家 | 我／想要／回家 | “想”后接“回家”，采用即将回家的示范。 |
| 我回到家 | 我／回到家 | 直接选用手向内收的 2940。 |
| 我想要水、我想喝水 | 我／想要／水、我／想要／喝水 | “想要”优先整词匹配。“想喝水”则根据最后一个词选片。 |
| 我想要你 | 我／想要／你 | 保留完整的“想要”。 |
| 我想你回家 | 我／想／你／回家 | “你”后还有“回家”，规则不推断说话人想表达思念还是希望对方回家。 |
| 我想你 未收录 | 不播放 | 后半段无法完整匹配，已选的前半段也会清空。 |

[当前控制器](../../unity/Assets/Scripts/SignAppController.cs)只在同一段里，单字“想”后恰好剩一个已收录词时，按下列名单选义。直接输入“思念”“怀念”也能查到“想念”，输入“思考”则保留思考义。

- 11 个词触发“想念”，包括你、我、他、她、你们、他们、爸爸、妈妈、家、家人、朋友。
- 9 个词触发“想要”，包括回家、喝水、吃饭、睡觉、休息、水、咖啡、茶、牛奶。

[自动化测试](../../tools/official/check_split.py)提取各版实际的整词查找、分隔符处理、分词和失败时的清空逻辑。0.4.2 至 0.4.9 在原始 88,208 个组合中保留[之前确认的 10 处变化](review_043.md)。0.5.0 在这组输入中另有上述 20 处变化，共 30 处。独立对比 0.4.9 与 0.5.0 时，94,861 个组合中仅上述 20 处改变，两组对比均无新增拒绝。两组包含相同输入，不能相加。另有 62 项指定查询全部通过。

可在项目根目录运行 `python -B -X utf8 tools/official/check_split.py`，需要 .NET 8 和本机的 `.work/before_043`、`.work/before_050` 两份快照。另运行 `python -B -X utf8 tools/official/check_index.py`，已通过原目录 300 词、19 个外链条目和 54 段侧面共 886 帧的索引检查。

测试核对应用选出的词和顺序。名单之外的“想知道”仍会播放“想／知道”。上下文、语序和自然过渡需要另行核实，不能把查询通过数当作句子翻译准确率。
