# CSL-Robust 开发数据来源与复核

**仅取训练组 T 的 01 至 08 号示范者。** 共 8,000 段孤立词视频，每人 1,000 个原始词号。官方包提供真人录像与骨架提取代码，本目录保存原始词表、文件索引、程序、评测记录和说明。视频及关键点留在本地研究环境，不进入应用或公开分发材料。

## 发布与许可

Siyuan Jing (2026). [CSL-Robust, version 1](https://doi.org/10.6084/m9.figshare.34992793.v1). Figshare. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。[原始词表](mapping.csv)按原字节保存，未改动标签。文件编号和 MD5 来自 [Figshare 固定版本 API](https://api.figshare.com/v2/articles/34992793/versions/1)。[来源索引](sources.csv)仅列实际使用的八个训练包、词表及作者的划分脚本，补入本地计算的 SHA-256。

直接读取 [发布页](https://figshare.com/articles/dataset/CSL-Robust/34992793/1)时收到 HTTP 202 且无正文，版本 API 的 `license` 字段为空。许可依据为 [Figshare 交存的 DOI 原始元数据](https://api.datacite.org/dois/10.6084/m9.figshare.34992793.v1)。版本号、标题、发布者和 URL 对应同一记录，`rightsList` 和 `xml` 解码后的原始 `rights` 字段均标明 CC BY 4.0。Figshare 的[字段定义](https://info.figshare.com/user-guide/figshare-metadata-schema-overview/)说明 license 映射到 DataCite 的 rights 字段。此次保存的原始 XML 的 SHA-256 为 `8ac09b579ac570297d673f14b1c6f92601c7fed48b7d97188330293a00597cf2`。未另行核实可识别人物肖像的传播授权，不据此在应用中展示这些录像。

## 人员与测试隔离

作者介绍了 13 位参与者、超过 80 个场景和约一年的拍摄周期。[作者原始划分程序](https://ndownloader.figshare.com/files/71376367)位于 `Code/Validation/STGCN/make_loso_manifest.py`。该脚本按人轮换，测试者之前的两人用作验证。只检查脚本文本及哈希，未运行下载的第三方程序。

本次固定参考第 13 折。作者把 T 组 01 至 10 号用于训练，T 组 11、12 号用于验证，T、R、E、O 四组的 13 号全部用于测试。0.4.5 补入[09、10 号训练包](../data045/README.md)。下文的早期开发阶段只取 T 组 01 至 08 号，开发时未获取 09 至 13 号的媒体，冻结模型后另取[11 至 13 号做评估](holdout/README.md)，未取 R、E、O 三种扰动组。各组包含同名压缩包，必须同时确认 `folder_structure[file_id]` 等于 `CSL-Robust-T`，不能仅按文件名下载。目录格式为 `<两位示范者编号>/<三位原始词号>.mp4`，例如 `01/084.mp4` 对应“朋友”。不同数据集的人员编号不可直接对齐。

**不能据此断言示范者与原有训练或评测人员互斥。** [NationalCSL-DP 的 DOI 记录](https://api.datacite.org/dois/10.6084/m9.figshare.27261843)和本数据均由同一 [ORCID](https://orcid.org/0000-0001-8064-8226) 的作者交存。[原项目论文](https://pmc.ncbi.nlm.nih.gov/articles/PMC12009393/)记载前者在绿幕环境下使用两台相机，后者说明为多场景拍摄。公开资料没有给出跨库身份对照。本次 8,000 个容器和视频流未见 `creation_time`，ZIP 条目日期均为 2026-11-04，不能据此推定拍摄日期。逐文件 SHA-256 与原有[外部回放 255 条](../error_sources/results039.jsonl)及[自然问候 5 条](../clinic/clinic039.json)的交集为空。该检查只能排除逐字节完全相同的文件，不能排除重编码、剪辑或人员重复。

## 标签与动作

词表 #id 为 000 至 999。按 0.3.9 的 300 词目录逐字比较有 89 个词名相同，88 个已有动作编号。另有 0 至 10 和 100 共 12 个阿拉伯数字可与中文数字对照。词名相同或数字等值都需要动作复核，不能据此自动赋予应用标签。

**976 排除作鼓劲义“加油”。** 英文原标签为 `cheer on`。本项目逐人观察 01 至 08 号的动作，均出现手靠近鼻部转动，随后食指插入另一手虎口的顺序，与给车辆加油的示范一致。仅凭词表会把歧义动作分配给错误词义。原始 CSV 保留原值，此条不可用作鼓劲示范、训练正例或验收样本。

## 复核办法

从以上固定版本 API 查找 [sources.csv](sources.csv) 的 file_id，逐项比对文件夹、文件名、字节数、MD5 和下载地址。仅按索引中的八个 T 组地址取得原 ZIP，存入项目外独立的研究目录并保留文件名，无需解压。八包合计 2,055,834,676 字节。以下命令从仓库根目录执行，最后一条的目录参数指向本地已经取得的训练包。

```powershell
python -B -X utf8 tools/research/experiments/robust/audit_sources.py
python -B -X utf8 tools/research/experiments/robust/audit_sources.py --publisher
python -B -X utf8 tools/research/experiments/robust/audit_sources.py --archives 'D:\research\CSL-Robust-T' --decode
```

第一条仅用 Python 标准库检查映射和索引。第二条使用 requests 在线比对版本元数据和许可字段，不访问媒体。第三条逐包核对字节数、MD5、SHA-256、目录、ZIP CRC 和视频摘要唯一性。可省略 `--decode` 做快速核对。完整解码使用 PyAV 17.1.0，逐段检查帧数、尺寸和时间戳。

| 实测项 | 结果 |
|---|---|
| 完整解码 | 8,000 段，740,381 帧，512 × 512 |
| 每段帧数 | 30 至 379 帧，中位数 90 帧 |
| 编码 | H.264 共 5,673 条，HEVC 共 2,327 条 |
| 平均帧率 | 24 至 30 fps，其中 900 条不等于 30 fps |
| 摘要与时序 | 8,000 个不同的 SHA-256，每段显示时间戳严格递增 |

采样时按实际时间戳换算，不能假定所有录像精确为 30 fps。这些数字只说明本地材料的结构和解码情况，不能代表手语正确率或手机识别效果。
