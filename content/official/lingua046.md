# 0.4.6 问候取景和易混手语复核

**“你好”先看侧面的食指方向，再看正面的拇指和表情。** 手机把两个视角中的人放大约三分之一。另为七个词补了同一示范者的左侧面，其中“生病”和“疼”同步换了正面。300 个词中仍有加油、救命、听不见三项待补。

## “你好”的两步动作

[双视角预览](你好-双视角.mp4)把应用中两段示范按相同帧号上下排列，2.5 秒后半速重播，便于在手机上对照。APK 内仍可在两个角度间切换。原片来自 [NationalCSL-DP v3](../../unity/Assets/StreamingAssets/NOTICES/NationalCSL-DP.txt)，限本地研究预览。

05 号示范者的[左侧面](../../unity/Assets/CSL/Left/9001.mp4)和[正面](../../unity/Assets/CSL/1925-2092.mp4)各 15 帧，每秒 6 帧。以下帧号从 1 开始，手的左右按示范者本人表述。

| 帧 | 可以观察的动作 |
|---|---|
| 3–6 | [你](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L3754)从抬手到食指指向对方。侧面第 4–6 帧能看清指尖向前伸出，正面因指尖朝镜头，手指显得短。 |
| 7–12 | [好](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L2138)从竖拇指到开始收手。第 8–11 帧的拇指最清楚，正面还能看到嘴角变化。 |

这两段分别取自 1925 和 2092。第 6 与第 7 帧之间有剪接，头发和姿势会变化。它可供逐词学习，缺少自然连贯问候的过渡。源视频、帧数与速度均未改动。

[Unity 播放器](../../unity/Assets/Scripts/SignAppController.cs)只给 9001 设置局部取景。按原图 256×256 像素的左上角起算，两边都从上方第 8 像素偏移处取 192×192，侧面左边偏移 11 像素，正面左边偏移 32 像素。逐帧核对后，动作手与脸在第 3–12 帧可见。起势和收手时垂下的手和部分前臂会出框。放大不会增加手指纹理，也无法消除第 7 帧等处的运动模糊。

[手机检查程序](../../tools/android/check_phone.py)按侧面取景比对内置示范，要求先看到指向再看到竖拇指。[离线测试](../../tools/android/test_phone.py)覆盖 4 种竖屏尺寸各 15 帧，核对帧号和按键坐标。未取景、误用正面偏移、上下坐标起点弄反、左右镜像均应报错。可在项目根目录运行 `python -B tools/android/test_phone.py`。测试使用模拟界面和实际 MP4，手机解码和相机仍需真机确认。

## 七个双视角词

逐项按[国家通用手语核对依据](README.md)查词。词名链接至固定版本的参考释义。两个机位独立计帧。

| 词和示范者 | 正面重点 | 左侧面重点 |
|---|---|---|
| [请](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L4175) 01 号 | [第 6–9 帧](../../unity/Assets/CSL/3903.mp4)双掌朝上并一起向一侧移动，注意邀请时的表情。 | [第 7–10 帧](../../unity/Assets/CSL/Left/3903.mp4)看伸掌，双手部分重叠。 |
| [生病](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L449) 07 号 | [第 5–7 帧](../../unity/Assets/CSL/3153.mp4)左掌向上，右手并指按左腕内侧。原 01 号接触点较难分辨。 | [第 5–7 帧](../../unity/Assets/CSL/Left/3153.mp4)看指尖接近并压到手腕。 |
| [医生](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L5887) 04 号 | [第 6–7 帧](../../unity/Assets/CSL/2102.mp4)拇指和食指在额前交叉。 | [第 8–10 帧](../../unity/Assets/CSL/Left/2102.mp4)看手与前额的距离，正面更易看清十字形。 |
| [医院](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L5891) 01 号 | [第 9–10 帧](../../unity/Assets/CSL/1284.mp4)也在额前交叉，接着看第 12–14 帧双手搭屋顶。 | [第 9–14 帧](../../unity/Assets/CSL/Left/1284.mp4)看双手从额前到胸前上方的位置变化，屋顶轮廓有遮挡。 |
| [药](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L5830) 01 号 | [第 7–11 帧](../../unity/Assets/CSL/5984.mp4)张口，手指捏圈，做服药动作。 | [第 8–11 帧](../../unity/Assets/CSL/Left/5984.mp4)看手从嘴边移向喉部。 |
| [疼](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L4910) 05 号 | [第 5–8 帧](../../unity/Assets/CSL/1682.mp4)手指在嘴边相捏并左右晃动。较原 01 号更易看清皱眉和难受的表情。 | [第 7–10 帧](../../unity/Assets/CSL/Left/1682.mp4)看手与嘴的位置。这里选用“疼痛①”，其他地区有不同表达。 |
| [报警](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L240) 01 号 | [第 7–8 帧](../../unity/Assets/CSL/2308.mp4)双掌上下相对，从嘴前向前上方移动，第 9–11 帧看右手到额前打开。 | [第 8–12 帧](../../unity/Assets/CSL/Left/2308.mp4)看前伸和上移。词目要求手指开合两下，片中看不清完整次数，仍需真人复核。 |

[三](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L6679)和[厕所、卫生间](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L609)也容易看混。对比[数字三](../../unity/Assets/CSL/2659.mp4)第 7–9 帧稳定伸出的三指，与[厕所](../../unity/Assets/CSL/6149.mp4)第 7–8 帧靠近脸侧的手。后者应有轻微横摆，现有画面太短，难以看全往返。这两段仅调整文字提示。

## 取材和回放检查

比较 [NationalCSL-DP v3](https://doi.org/10.6084/m9.figshare.27261843.v3) 的 9 个编号、01–08 号示范者、正面和左侧面共 144 段。解码 927 帧正面和 990 帧侧面，抽帧比较并放大核对候选的相邻手形。两段新正面 25 帧，七段新侧面 112 帧，全部保留原帧顺序。按[项目编码参数](../../tools/build_signs.py)生成 MP4 后逐帧回读，单帧平均像素绝对差最大 2.525 以内，范围 0–255。

把 72 段正面按同样参数编码并提取关键点，送入 0.4.5 版 C# 识别器。选中的七组正面均回放为预期编号。示范者属于训练组，回放只检查片段和词号能否对应。未用侧面评估正面识别，尚无独立手语使用者确认全部动作。

## 继续保留的缺口

- **整段问候**　复查 CSL-Robust 训练组 01–10 号的 005 和 020。对人物、衣着、背景相符的 01、06、09 号试接两段正面。01 号取 005 的第 11–38 帧和 020 的第 27–55 帧，512×512、共 57 帧，按每秒 24 帧预览。0.4.5 版识别器在完整帧和两种隔帧回放中均输出“你好”，另两组均拒识。01 号仍有剪接，缺少同人侧面和明确的赞赏表情。[素材授权核查](../../tools/research/experiments/robust/SOURCES.md)未确认肖像传播范围，样片仅供本地比较。
- **加油，鼓劲义**　继[前八人](verification_040.md)后，按[训练组后两人的归档](../../tools/research/experiments/data045/README.md)再查[976](../../tools/research/experiments/robust/mapping.csv)。09 号共 97 帧，第 25、37 帧手在鼻侧，第 49–61 帧食指移向另一手。10 号共 91 帧，第 12–23 帧手在鼻侧，第 46–57 帧食指伸入另一手虎口。两片动作均与[车辆加燃油](https://github.com/rzhao-zhsq/CNSL-bench/blob/89331a3c3fe0c83b825722863ef49477ac9e384d/data/cnsl_bench.json#L2515)相符。英文标签虽写 cheer on，不能据此给鼓劲配片。
- **救命、听不见**　[前次核查](review_045.md)和[会话例证](phrase_evidence.md)中，救助他人、失聪、没听清等表达都不能直接代替当事人紧急求助或当下听不到声音。尚未核实适合再使用的准确整段。
