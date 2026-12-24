# 常用词的逐帧抽查与补录依据

## “谢谢”的两次弯指

0.3.4 已采用 5 号表演者的 [1325 完整片段](../../unity/Assets/CSL/1325.mp4)，保留 20 帧。对照 [CNSL-bench 的 1325、2092 词条](https://github.com/rzhao-zhsq/CNSL-bench/blob/main/data/cnsl_bench.json)和[手语热线中的真实交谈记录](https://www.xiongan.gov.cn/2024-11/01/c_1212406387.htm)，应能分辨拇指向前弯动两次。只保持拇指直立容易与“好”混淆。素材来自 [NationalCSL-DP v3](https://doi.org/10.6084/m9.figshare.27261843.v3)，帧号从 1 起算。

| 表演者 | 对照原始正面帧 | 0.3.3 模型读回 |
|---|---|---|
| 1 号 | 第 5 帧伸直，第 6 帧弯曲，第 7 帧恢复幅度较小，第二次弯曲不易看清 | 1325，0.694 |
| 5 号 | 第 6 帧举起伸拇指，第 7 帧弯曲，第 8 帧再次伸直，第 9 帧再次弯曲，伴有微笑 | 1325，0.871 |
| 7 号 | 第 5–8 帧依次伸、弯、伸、弯，手形清晰，笑容较不明显 | 1325，0.846 |

三人均在训练组内。按 [视频生成程序](../../tools/build_signs.py)的 OpenCV 解码和 H.264 编码参数处理，用[回放程序](../../tools/research/check_playback_signs.py)的手部、姿态检测与 C# 分类器读取。上述数值仅是同一模型的匹配分。5 号成片 SHA-256 为 `777961a14abe0ca2d488f854758da4a39f0374edf21b43d1d37c1888b457eb53`。

## “感冒”的两次向下动作

[1404 完整片段](../../unity/Assets/CSL/1404.mp4)在 0.3.4 改用 5 号表演者，共 22 帧。[CNSL-bench 1404](https://github.com/rzhao-zhsq/CNSL-bench/blob/main/data/cnsl_bench.json)描述拇指和食指分开，在鼻前向下甩动两次。第 8–11 帧可分辨两次向下动作。4 号的重复动作不容易分辨。原先 1 号的 17 帧视频在新版模型下未确认，改后与“谢谢”均通过[正式模型回放](../../tools/research/playback_checks.csv)。内部回放只核对模型和示范是否一致，同库两位留出表演者的“感冒”均未确认，标准性与自然度仍需熟悉国家通用手语的使用者复核。

## 其他动作

- [你好](../../unity/Assets/CSL/1925-2092.mp4)第 4–6 帧右手指向对方，第 9–12 帧竖起拇指，符合[问候教学中的顺序](https://www.scst.edu.cn/rwsh/53/5b/c977a21339/pagem.psp)。第 7–8 帧能看出拼接，详见[剪辑说明](../../tools/research/experiments/greeting/README.md)。
- [再见](../../unity/Assets/CSL/4046.mp4)第 6–10 帧掌心朝外，先后向两侧摆动。挥手用于告别。表情相对平淡。
- 逐一检查 0–10 的核心手形。特别核对“三”中指、无名指、小指分开，“六”拇指与小指伸出，“八”拇指及食指伸出，“九”食指弯曲，“十”食指和中指相叠。与上方编号词条对应，未发现应调换的视频。

## 三个缺词

沿用[语境核对](phrase_evidence.md)中的缺词判断。本轮复核[词典派生索引](https://github.com/tuzengji/chinese-sign-language-dictionary)和 CNSL-bench，“加油”1398 仍限加燃油义。“救”4407 对应挽救，“救助”6678 兼有帮助义，两者都缺少当事人紧急呼救的证据。“听”4691、两种“聋”4908 与 6294 也不能自动表示临时听不到声音。

[江苏省残联的应急服务手语采集说明](https://www.jscl.gov.cn/jscl/news/gzdt/202509/t20250918_9006.html)未给出“救命”的逐词视频。[国家应急语言服务团发布的课程介绍](https://chinayjyyfw.blcu.edu.cn/info/1202/1186.htm)可追溯至[国家通用手语系列课程](https://app.touchread.cn/app/cs/bi/1553958546?s=1&m=l&course=MTUxMjIx)，课程简介未提供这三个词的手形或片段定位。没有将课程视频或词典图文纳入应用。

本次仅作技术抽查，仍需由熟悉国家通用手语的使用者或教师核对表情、运动方向、语境和节奏。
