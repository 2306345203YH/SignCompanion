# 日常词与国家通用手语的对照依据

本目录记录选词依据。可播放词数取决于实际随包提供的片段。索引匹配、第三方参考页和教师审核是三件独立的事。

## 如何核对

1. [教育部发布说明](https://www.moe.gov.cn/jyb_xwfb/gzdt_gzdt/s5987/201805/t20180521_336625.html)与[《国家通用手语常用词表》](https://www.moe.gov.cn/jyb_xwfb/moe_2082/siju/yywzxxgls/ztzl_yywzgfbz/201807/W020180725666828831381.pdf)用于核对标准及词目。公开 PDF 只含部分图解和索引，无法凭它逐段认证全部动作。
2. [NationalCSL-DP v3](https://figshare.com/articles/media/NationalCSL-DP/27261843/3) 的 `gloss.csv` 提供四位片段编号和原词名。对照 [CNSL-bench 释义](https://github.com/rzhao-zhsq/CNSL-bench/blob/main/data/cnsl_bench.json)及[手语词典派生索引](https://github.com/tuzengji/chinese-sign-language-dictionary)，核对同形词、多义词和地区变体。词典派生库声明仅限非商业使用，本目录没有收录该库图片、数据库或全文。
3. `word_index.json` 以 `id` 对应 [300 词目录](../sign_catalog_300.json)。`exact` 表示匹配原词，`alias` 记录同形或近义映射的适用含义，`sequence` 表示按顺序示范多个动作，`missing` 保留空列表。组合演示仅供逐词学习，不能据此判断连续手语语法和流畅度。
4. 使用 Python 3.10 以上版本，按照[内容重建说明](../README.md)备齐正面、侧面序列与原始词表 `.work/gloss.csv`，运行 `python tools/official/check_index.py` 离线检查初始索引与最终目录的 300 条记录、顺序、编号、词目、示范者源文件、视频路径、模型对应关系、侧面示范者、侧面源帧数和外链。该检查不评定动作质量。

## 容易误播的词

| 词 | 对照结论 |
| --- | --- |
| 你好 | 1925 指向对方，再以 2092 伸拇指。新版取自[同一人的两个片段](../../tools/research/experiments/greeting/README.md)。参考[浙江特殊教育职业学院问候对话](https://www.zcse.edu.cn/info/1696/41871.htm)和[第三方连贯示范](https://gysy.org.cn/dictionary/68)。 |
| 没关系 | 使用 2009 的安慰义。3423 表示没有关联。原词后缀区分义项或打法，不代表必须连播。 |
| 绿色、电、问题、哪里 | 分别核对 2533 茶、5130 闪电、4825 问号、0109 什么的共用含义。仅从手部动作不能唯一还原汉语词。 |
| 米饭、害怕 | 5954 是粮食义。1188 为危险的第二种打法，释义含害怕。 |
| 不客气 | [浙江特殊教育职业学院第十六课](https://www.zcse.edu.cn/info/1696/50291.htm)对照文本支持先 5089 客气，再 0927 不。[第三方示范](https://gysy.org.cn/dictionary/78)顺序相反。教学组合优先参考校方课程。 |
| 客厅、房间 | 5648 的词典条目同时收录客厅义。5726 收录房、房子，与[房间示范](https://gysy.org.cn/dictionary/280)同为双手搭屋顶。 |
| 加油、救命、听不见 | 1398 表示给汽车加油。急救、聋人等近似词不足以准确传达当事人呼救或当前听不见的状态。 |

## 日期和问候的补录参考

[浙江特殊教育职业学院第十五课](https://www.zcse.edu.cn/info/1696/49911.htm)可对照具体日期及祝福语。参考 0687 的星期打法时，数字手型需要与另一只手接触。3556 的月份打法要求一手保持数字手型，另一手比划月份。单独播放星期一或一月，再接数字，会破坏两手的同时动作。

| 候选 | 限定条件 |
| --- | --- |
| 十二月 | 5400 腊月中只有后段表示十二月。3 号正面序列第 9 至 16 帧可见叠指、分指、另一手向左撇和回位。整段含农历限定。 |
| 晚安 | [晚安示范](https://gysy.org.cn/dictionary/71)可对照 1406 晚上与 0264 安。1 号正面 3188 安全的第 5 至 10 帧可供核对“安”，第 11 帧起另含“全”。 |
| 请慢走 | [慢走示范](https://gysy.org.cn/dictionary/73)可对照 0369 与 1887 的顺序，未包含敬语“请”。 |
| 辛苦了、麻烦你、打扰了 | [辛苦](https://gysy.org.cn/dictionary/89)、[麻烦](https://gysy.org.cn/dictionary/85)、[打扰](https://gysy.org.cn/dictionary/84)是单词示范。参照[带语境的对照记录](phrase_evidence.md)，应用采用 0911、2133、4923 表达相应语境的关键词。完整问候或请求的表情和指向仍需教师核实。 |

`external_references.json` 收集[公益手语词典](https://gysy.org.cn/dictionary)的独立学习页。19 个链接均在本机通过公开页面查找、解码并抽帧核对。页面形象呈数字人外观，未核实真人拍摄、官方审校或再分发许可。手机测试版本从 16 个日期条目的公开 HTTPS 地址在线播放。晚安、房间、十二月优先使用本地材料。安装包未保存外站视频文件。原始索引和[含补录的 300 词目录](../sign_catalog_300.json)分别保留，统计以补录后的目录为准。
