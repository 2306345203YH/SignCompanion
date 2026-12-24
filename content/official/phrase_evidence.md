# 日常短语的手语动作与语境核对

“辛苦了”“麻烦你”“打扰了”有连续会话用例支持，适合在下列语境演示对应词。建议保留原词名和待复核标记。鼓劲义“加油”有地方手语例句，尚缺国家通用手语依据。“救命”和“听不见”尚缺可靠的完整示范。

## 核对方法

- 原词与动作对照 [NationalCSL-DP v3](https://figshare.com/articles/media/NationalCSL-DP/27261843/3) 和 [CNSL-bench 释义](https://github.com/rzhao-zhsq/CNSL-bench/blob/main/data/cnsl_bench.json)。下文四位编号均指 1 号示范者的原始正面图像序列，帧号从 1 开始。其他示范者、裁剪或变速后的视频需重新定位。
- 请求和问候的语境取自 [CE-CSL 的中文句子、手语词序和备注](https://huggingface.co/datasets/freshlittlelemon/CE-CSL/blob/main/label/train.csv)。按原视频解码顺序从 1 起数，列出的帧号是人工抽查的位置。语料没有给每个词标注精确起止帧。不同拍摄画面可能镜像，核对时看相对位置、方向、次序与手形。
- [语料论文第 5 至 6 页及表 V](https://arxiv.org/pdf/2409.11960#page=5)说明地方打法会在 `Note` 中标出。备注只针对列出的词。空白也不能代替国家通用手语教师的审校。以下例句视频仅供研究核对，未复制进应用。

## 可限定语境演示的三个词

### 辛苦了 · cn-018 · 0911 辛苦

**适用场景为慰劳对方。** 0911 第 6–7 帧用拳碰对侧肘部，第 8–10 帧拇指与食指捏合至嘴边。单独一个“辛苦”也能描述劳累，播放时应说明语境。

- [A · 00036](https://huggingface.co/datasets/freshlittlelemon/CE-CSL/blob/main/video/train/A/train-00036.mp4) 以“一路辛苦了吧”问候旅人。第 75–78 帧碰肘，84–94 帧手指移至唇边。句中“辛苦”保留两段动作，地方词备注只涉及“一路”。
- [J · 03883](https://huggingface.co/datasets/freshlittlelemon/CE-CSL/blob/main/video/train/J/train-03883.mp4) 为让对方受累表达歉意。末词标作“辛苦”，第 148–152 帧拳碰对侧手臂，161–170 帧指尖到下巴，位置比 0911 略低。
- [E · 02176](https://huggingface.co/datasets/freshlittlelemon/CE-CSL/blob/main/video/train/E/train-02176.mp4) 的“你辛苦了”只有两个手语词。第 10 帧指向对方，23–37 帧拳碰对侧手臂，未见清晰的唇边捻指。它支持这一词义，完整动作主要参照 A 的例句。明确表达“你”时，指向对方的动作仍独立存在。

### 麻烦你 · cn-019 · 2133 麻烦

**适用场景为礼貌请人帮忙。** 2133 第 6–9 帧单手五指弯曲，指尖向内，在口鼻前点动。单凭手形无法判断说话者是在请求帮助，还是在抱怨事情难办。表情和后续请求同样重要。

- [L · 04950](https://huggingface.co/datasets/freshlittlelemon/CE-CSL/blob/main/video/train/L/train-04950.mp4) 和 [L · 04951](https://huggingface.co/datasets/freshlittlelemon/CE-CSL/blob/main/video/train/L/train-04951.mp4) 请对方稍候，两句的词序均为“麻烦 / 等 / 等”。前一段第 47–63 帧、后一段第 48–63 帧均有弯指朝向口鼻的动作，随后转入等待。均为同一位示范者。
- [浙江特殊教育职业学院第十六课](https://www.zcse.edu.cn/info/1696/50291.htm)的通知请求也用“麻烦”起句，后续动词带方向。[CSL-Clinic 另一位示范者](https://huggingface.co/datasets/rzhao/CSL-Clinic/blob/main/test/video/2022_10_30_21_02_IMG_7867.mp4)在第 62–83 帧用弯指靠近口鼻，约第 94 帧转为指向。其[词序标注](https://huggingface.co/datasets/rzhao/CSL-Clinic/blob/main/test/metadata.csv)保留了“您”。这些例句支持词级示范，不能推断所有句子都可省略指向动作。

### 打扰了 · cn-024 · 4923 打扰

**仅用于开口询问前引起对方注意。** 4923 第 7–8 帧一手切入另一手的指缝处，第 9–10 帧双手分向两侧并收指，第 11–12 帧再朝中间移动、张开手指。

- [G · 03407](https://huggingface.co/datasets/freshlittlelemon/CE-CSL/blob/main/video/train/G/train-03407.mp4) 的“打扰一下”仅标注一个词“打扰”。第 29–34 帧双手交接，38–42 帧分开，47–51 帧向中间张开。两段动作及次序与 4923 相符。
- [G · 03408](https://huggingface.co/datasets/freshlittlelemon/CE-CSL/blob/main/video/train/G/train-03408.mp4) 询问咨询台位置，第 29、36–42、48–55 帧依次出现上述动作。[G · 03409](https://huggingface.co/datasets/freshlittlelemon/CE-CSL/blob/main/video/train/G/train-03409.mp4) 询问行李领取区，第 21、28、35–41 帧可见同样次序。三条均出自同一人，尚不足以覆盖做客告别、事后致歉等用法。

## 暂缺国家通用手语依据的表达

### 加油 · cn-025 · 鼓劲义

[海南残运会简报末尾的「手语天空」第 5 项](https://m.jiemian.com/article/6729031.html)以鼓励运动员为例，展示单手握拳屈肘向内弯一次。4411 原词“力”第 4–7 帧是拳从前下方收向肩部。以下两句的拳都先抬得更高，再收至肩旁。

- [G · 03046](https://huggingface.co/datasets/freshlittlelemon/CE-CSL/blob/main/video/train/G/train-03046.mp4) 为他人打气，第 111–117 帧拳抬至头旁，第 123–134 帧收至肩旁。
- [K · 04000](https://huggingface.co/datasets/freshlittlelemon/CE-CSL/blob/main/video/train/K/train-04000.mp4) 鼓励对方继续，第 16–20 帧举拳，第 23–29 帧下收。
- 两句在 `Note` 中都明确标注“加油”，按论文说明属于地方打法。4411 可对比动作，不能凭相似性把“力”直接认作标准鼓劲词。1398 原词“加油”表示车辆补充燃油。[G · 03108](https://huggingface.co/datasets/freshlittlelemon/CE-CSL/blob/main/video/train/G/train-03108.mp4) 第 155–170 帧双手模拟向车内加油，语境和动作均与鼓劲不同。

### 救命 · cn-254 与听不见 · cn-300

[CE-CSL 训练集标注](https://huggingface.co/datasets/freshlittlelemon/CE-CSL/blob/main/label/train.csv)中，H · 03551 描述已经获救，K · 04175 请求他人救助第三人，两者都缺少当事人紧急呼救的完整示范。D · 01899 描述没听清，F · 02634 表示听不懂，也都无法证明当下听不到声音。应保留缺词提示，避免用“急救”“聋人”或自行拼接的片段代替。

另核对了 [CSL-News 的新闻切片](https://huggingface.co/datasets/ZechengLi19/CSL-News)。[数据集论文第 5 页](https://arxiv.org/pdf/2501.15187#page=5)说明文本来自广播音轨自动识别，按标点分段，无法据此确定具体手语词的起止位置。

| 新闻片段与压缩包 | 抽帧观察 | 采用判断 |
| --- | --- | --- |
| `Common-Concerns_20240104_55537-55887_237418.mp4` · 182 | 讲述有人喊救命。第 1 至 350 帧等距抽取 10 帧，译员均未举手。 | 无法确定呼救手势。 |
| `Common-Concerns_20240317_28762-28962_258087.mp4` · 071 | 提及网络卡顿而听不到声音。第 1 至 200 帧等距抽取 10 帧，译员均未举手。 | 文字命中，动作未核实。 |
| `20240313_Dragon-TV__48862-49037_432474.mp4` · 075 | 提及地面听不到飞机声。第 154–175 帧手靠近耳侧、手指成圈后摆动。 | 缺少逐词标注，无法区分“听不见”和“没有声音”，不据此拼接。 |

