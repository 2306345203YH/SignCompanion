# 0.4.5 训练来源核查

**CSL-Robust-T 的 09、10 号可以按作者第 13 折作为开发候选。** 这两人原先没有参加本项目的 CSL-Robust 训练、验证或测试。[候选清单](candidates.csv)共 424 段，完整解码 35,132 帧。没有证据证明这两人与 NationalCSL-DP 的人员互斥。此处只记录来源、文件与标签。[后续训练](../robust/develop045.md)采用 414 段。

## 来源、许可与词号

Siyuan Jing，2026，[CSL-Robust v1](https://doi.org/10.6084/m9.figshare.34992793.v1)，Figshare，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。[版本 API](https://api.figshare.com/v2/articles/34992793/versions/1)的许可字段为空，[DataCite 记录](https://api.datacite.org/dois/10.6084/m9.figshare.34992793.v1)的 rightsList 和随附原始 XML 均为 CC BY 4.0，XML 的 SHA-256 与[上次查证](../robust/SOURCES.md)相同。文件号、目录、长度、MD5 逐一与发布记录吻合。下表的 SHA-256 为本地计算，[下载索引](archives.csv)保留原始 URL 和 MD5。视频仅留在本地研究目录，未核实向公众展示可识别人物的额外许可。

| 原包 | Figshare 文件号 | 字节 | SHA-256 |
|---|---|---:|---|
| 09.zip | [71379346](https://ndownloader.figshare.com/files/71379346) | 346,804,389 | `72f986fdcdf3414e2cea6b4917fdd2c0d51a5cb8da0f03668efa6008912668e2` |
| 10.zip | [71379322](https://ndownloader.figshare.com/files/71379322) | 131,552,181 | `6140a46134ad0595ca9316641fdaa9e05c14c6653baba7cc4f3fd325cdf330e5` |

作者说明从国家通用手语词汇中选出 1,000 个高频词，13 位表演者在一年左右覆盖 80 多个场景。该数字描述全库，未见逐片场景编号，无法据此计算新增场景数。R、E、O 均从 T 扰动而来，不能计为新增人员。两个压缩包都位于 `CSL-Robust-T`，各自严格含 000 至 999 共 1,000 个 MP4。

按[原始中文词表](../robust/mapping.csv)保留三位词号。四位动作号沿用[原开发映射](../robust/training043.csv)，同名词仍需动作复核。每人取相同的 212 个词号，分组如下。

| 分组 | 每人 | 合计 | 核查要点 |
|---|---:|---:|---|
| known | 125 | 250 | 005“你”对应 1925，020“好”对应 2092。两段均为单词，不能计为自然连续的“你好” |
| outside | 86 | 172 | 用于检查词外误报。先排除可表达现有词义的同形手语 |
| homonym | 1 | 2 | 060“比较”继承旧表的 outside 占位，实际按 group 单列，不能当作普通负样本 |

017“什么”、141“快”、404“客户”沿用[已复核的词义关系](../robust/recovery043.md)，分别为 0109、0477、5648。原词号 976“加油”未列入。不能把原开发组某人的可用性判定直接复制给新表演者。表内任一行均不表示已通过动作质量或关键点覆盖审核。

## 留出与重复检查

- [作者脚本](https://ndownloader.figshare.com/files/71376367)的默认验证人数为 2，按测试者之前两人轮换。核对脚本原文和 SHA-256，未运行第三方脚本。第 13 折中 T 组 01–10 用于训练、11–12 用于验证、13 用于测试。项目此前只用 01–08 开发，沿用[原留出分组](../robust/holdout/README.md)，不根据留出结果筛片。
- 逐字节计算 13 包共 13,000 个原始 MP4 的 SHA-256，得到 12,999 个不同摘要。唯一重复为 13/033“还”与 13/045“又”，均在 212 个目标之外。新两人的 2,000 条原片与旧 11,000 条均无交集，424 条候选也互不重复。另核对 01–08 原索引的 8,000 条摘要和[原验证测试清单](../robust/holdout/results044.csv)的 636 条摘要，全部一致。
- 对照[外部回放 255 条](../error_sources/results044.jsonl)、[连续问候 5 条](../clinic/clinic044.json)和[新闻片段 120 条](../natural042/results042.jsonl)，380 个外部摘要与全体 T 组无交集。此检查无法排除异码、裁剪、相近动作、背景或人员重复。
- NationalCSL-DP 的[原论文](https://www.nature.com/articles/s41597-025-04986-x)描述 10 名乐山师范学院学生在绿幕双机位下采集。其[版本 DOI](https://api.datacite.org/dois/10.6084/m9.figshare.27261843.v3)与 CSL-Robust 的交存者 ORCID 相同。两库均有学生参与，未查到公开的人员对应关系。对照 125 个同编号动作的 1,250 份 NationalCSL-DP 正面 JPEG 序列，同一动作下均与新增 MP4 帧数不同。压缩、抽帧与格式差异无法证明独立性。09、10 只在各自库内有含义，NationalCSL-DP 的 09、10 仍属原留出组。未进行人物识别。
- 解码 09 号 20,092 帧和 10 号 15,040 帧，均为 512 × 512 且显示时间戳严格递增。163 段 H.264，261 段 HEVC。214 段平均帧率不等于 30，范围为 26.002 至 30 帧/秒，复用[原检测流程](../robust/prepare.py)时应按时间戳采样。候选视频容器和视频流均无创建时间，压缩目录中的日期不能证明拍摄日期。

## 其他来源筛查

本轮未发现另一套同时满足独立人员可核查、可追溯的孤立词视频、适用的开放许可及国家通用手语词义可复核的现成高覆盖语料。[教育部的词表说明](https://www.moe.gov.cn/s78/A19/moe_814/201805/t20180521_336624.html)指出新规范调整了原《中国手语》的部分打法。仅按中文词名匹配会把同名异义和异形手语混在一起。

| 候选 | 实际访问与判断 |
|---|---|
| [CSL-Web482 原图](https://doi.org/10.6084/m9.figshare.31220788.v1)、[扩展图](https://doi.org/10.6084/m9.figshare.31220857.v1)、[测试图](https://doi.org/10.6084/m9.figshare.31218427.v2) | 只通过 HTTP 206 读取 ZIP 中央目录与类别表、配置，不取图片。原包 32,175 张 JPEG，中文类别 482 个，匹配项目的 75 个词条、74 个编号。扩展包 37,200 张、测试包 3,000 张，两者配置均列 346 类。测试包有 3,000 个文件的长度和 CRC32 与原包相同，另有 1,200 个与扩展包相同。此处仅作重复风险预警。DataCite 虽标 CC BY 4.0，但发布者说明来自网络视频截帧，无可核人员、原片边界及原视频单独许可 |
| [NMFs-CSL](https://ustc-slr.github.io/datasets/2020_nmfs_csl/) 与 [SLR500](https://ustc-slr.github.io/datasets/2015_csl/) | 前者为 1,067 个手机采集词，后者为 500 词、50 人各 5 次。[前者协议](https://ustc-slr.github.io/datasets/2020_nmfs_csl/Release%20Agreement-NMFs-CSL.pdf)和[后者协议](https://ustc-slr.github.io/datasets/2015_csl/Release-Agreement-csl2015.pdf)均能访问，限机构研究，条款还涉及拟商用算法训练。未获授权，不作为本轮开放训练来源 |
| [DEVISIGN-L](https://vipl.ict.ac.cn/homepage/ksl/data_ch.html)、[MV-CISL](https://eie.tyut.edu.cn/info/1018/3741.htm)、[CCLS](https://github.com/glq-1992/CCLS_all) | 分别为 2,000 词 8 人、60 词 20 人、654 词含模板拼接。均要求研究申请或限定用途。MV-CISL 页面所链接的[首份表格](https://eie.tyut.edu.cn/1.pdf)此次返回研究生培养管理办法，不能用作授权凭据 |
| [MVCSL](https://github.com/capybara79/MVCSL)、[多模态语料](https://github.com/zhengzhiwen123/SL_datasets)、[MVSign](https://huggingface.co/datasets/naaaaapi/MVSign) | 前两项网盘网页返回提取码页，README 未给出足以纳入模型的许可。MVSign 有 5 位原生使用者，平台标 CC BY-NC 4.0，下载需人工审核，未见可按孤立词切分的表格 |
| [ModelScope 手语词典网](https://www.modelscope.cn/datasets/sorrymaker04/Spreadthesign_CSL_Dataset/summary)、[CSL-OpenWorld](https://huggingface.co/datasets/hulala/CSL-OpenWorld-pose)、[CSL-Clinic](https://huggingface.co/datasets/rzhao/CSL-Clinic) | 第一项站点元数据标 Apache 2.0，但与此前用于评估的 [CSL-Lex](../cross_sources/README.md)同指向 SpreadTheSign，未证明上游许可与人员独立。第二项限制为学术和非营利研究。第三项仅公开 500 条测试句，已用于外部回放 |
| [武汉市数据局披露的天津鲸言平台](https://whsj.wuhan.gov.cn/whssjyxsdshjxmalj/ylbz/202605/t20260523_2768168.shtml) | 资料称符合国家通用手语标准，实行逐项合同授权。可优先询问能否提供按词号、表演者和拍摄场景分组的真人片段，以及训练和模型发布许可。没有签约或获取资料 |

若后续补录，优先采集有明确同意的真人手机孤立词和独立连续问候，保留匿名表演者编号、拍摄场景、原始词号、起止帧及授权范围。先由国家通用手语使用者对照手形、朝向、运动、表情和词义核定，再按人员和原片分组划分训练与测试。同一人、同一原片的衍生片段或机位不跨组。

## 复验

在根目录执行。第一行仅用项目索引和历史归档。第二行还会访问 Figshare 和 DataCite，并对本机保存的 13 个 T 组压缩包、原始分组脚本、正面序列及 424 条新候选进行检查。需要 Python 3.11 以上和项目现有的 requests、PyAV。

```powershell
python -B -X utf8 tools/research/experiments/data045/verify.py
python -B -X utf8 tools/research/experiments/data045/verify.py --publisher --archives --decode
```

本地复核另存[下载脚本](../../../../.work/data045/fetch.py)、[索引生成脚本](../../../../.work/data045/audit.py)与[网络图像包元数据比对](../../../../.work/data045/compare_meta.py)。它们均不提取关键点或拟合模型。
