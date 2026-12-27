# 手语随行 · SignCompanion

## 0.6.2 本地人物版

使用本地角色构建后，打开应用即可看到“你叫什么名字”的实时三维演示。也可以输入已收录的词和短句，停顿约半秒自动演示，也可按「播放」或键盘完成键。用「转视角」检查手形、暂停后点「下一帧」，或切到「真人对照」查看动作来源。

300 个日常词中，297 个支持离线人物演示。「加油（鼓劲）」「救命」「听不见」缺少核实后的动作。加上「姓名」、15 条补充表达和 4 个同形词，人物共可演示 317 个词条。输入「周二谢谢」或「十一月星期日」也能离线播放。只有选择部分日期的「联网对照」时才访问外部视频。

「手语识别」默认用前置相机。点「切到后置」可以对准身边的人。让双手和双肩入镜，看到双手骨架后按提示放下双手，再抬手做一个词，放下双手结束。结果显示为中文字幕。播报默认开启，使用 Android 本机中文语音。没有安装离线中文语音时可继续看字幕。按词识别。摄像头卡顿时清除旧骨架。手形采样过少且匹配分较低时仅供对照，并提示放慢动作重试。手机摄像头和扬声器尚待实测。

[人物版方案与验证](手语翻译手机应用方案.md) · [本地角色转换](tools/character/README.md) · [动作数据](tools/avatar/README.md) · [手机验收](tools/android/README.md)

受模型使用条款限制，仓库不含个人 PMX、纹理及带角色的 APK。缺少角色时应用仍可播放参考视频。下面的 GitHub 下载链接对应旧的真人视频版。

## 0.5.4 公开研究预览

输入中文，逐词查看真人手语示范。也可以用手机前置相机尝试识别单个手语动作。

[下载 Android 0.5.4 测试包](https://github.com/2306345203YH/SignCompanion/releases/download/v0.5.4/SignCompanion-0.5.4.apk) · [“你好”双视角预览](content/official/你好-双视角.mp4) · [应用方案](手语翻译手机应用方案.md) · [300 词视频核对表](content/300词示范核对表.md) · [词库 CSV](content/sign_catalog_300.csv) · [识别测试](tools/research/README.md) · [跨来源逐词复测](tools/research/experiments/temporal047/跨来源逐词复测.csv) · [手机验收表](tools/android/首轮验收.csv)

在 Android 9 或更高版本的 ARM64 手机上安装 APK。用 Unity 构建，打开后默认播放“你好”。当前为研究预览版，尚未完成手机实测及手语教师逐条审核。

**现在适合查词和对照学习，相机识别仍处于实验阶段。** 输入“电灯多少钱”可依次查看“灯、价格”。“是不是”“热水”等 [15 个补充词和短语](content/phrases.json)都有独立的真人视频。“你好”先指向对方，再竖起拇指，可暂停逐帧看。点击「看全幅」可查看抬手和收手，再点「放大手势」可在同一帧查看手形。[两段外部“你好”](tools/research/experiments/transfer050/README.md)和[五段真实对话](tools/research/experiments/clinic/README.md)仍未识别成功。

输入“我想你”会依次播放“我、想念、你”。“我想回家”选“想要”，单独查“想”表示思考。[0.5.0 新增的三个词义](content/official/senses_050.md)还包括“回到家”和“没有关联”。分词只处理列出的常见搭配。

[示范动作核对](content/official/lingua046.md)把“你好”和“您好”两个视角的动作放大约三分之一。给“请、生病、医生、医院、报警、药、疼”补齐侧面，替换“生病”和“疼”的正面。可用“医生 / 医院”比较在额前交叉手指后，是否继续用双手搭成屋顶。

[识别到局部动作](tools/research/experiments/tail053/README.md)时，可查看“什么 / 哪里”“可以 / 能”或“是”和“十”的对照。这些片段都标为未确认。出现“什么 / 哪里”时，可点开[“哪些”和“哪几个”](content/official/question054.md)核对起手动作。

识别页会提醒向上或向下调整镜头。结果不明确时可[点开相似示范](tools/research/experiments/suggestion046/README.md)，请结合语境确认。外部录像中曾把“同事”提示为“不是”。[局部问候](tools/research/experiments/spot051/README.md)会提示片段可能有“你好”或“早上好”。点开示范仍显示“未确认”。请核对食指朝向和手形，留意赞许动作。

新增[“哪些、哪几个、谁、为什么、怎样”](content/official/question054.md)五段完整示范和“这里”的同人侧面视频。五个新词可以查词播放，未增加独立识别编号。

0.4.9 新增[13 段侧面示范](content/official/review_049.md)，覆盖 16 个日常词条。查“要”时从侧面看掌心向上、手收向身体，查“吃饭”时可对照手靠近嘴的路线。

[识别回放](tools/research/experiments/motion052/README.md)中，镜像画面答对 130/472，误答 3 次。实际左手使用者的表现待测。[自然问候](tools/research/experiments/greetings051/README.md)的 48 个主窗口没有直接答案，默认设置下有 4 条局部提示。143 条非问候短句在两种采样率下均只提示重试。

## 在手机上用

1. 在「文字转手语」输入“你好谢谢”或“我不明白”。优先播放完整词条，也能自动逐词播放。遇到不认识的字、缺少视频或分词有歧义时整段停止。可以用空格指定词界，支持暂停、重播、半速播放。播放本地视频时，若设备支持逐帧查看，点「暂停」再点「下一帧」，可看清指尖弯动。73 个词条可切换正面与侧面，切换后从头播放。单独输入“你好”或“您好”先看侧面，跟着两步提示看食指和拇指。多词连播及问候对照先看正面。
2. 点「词库」浏览 300 个日常词、15 条补充表达和 4 个同形词。点「识别词」看有识别编号的 260 个词条。相同动作可能有多种含义，模型对应 236 种单词动作和 1 类组合问候。
3. 打开「手语识别」并允许相机访问。默认以右手为主，左手为主时可点「惯用右手」改为「惯用左手」。按取景提示调整距离和位置，正对相机，头、上身和双手完整入镜。点「开始识别」，等待预览切换完成，先垂手，看到提示再做一个词，做完放下双手。结果可回看示范。相机画面在手机上处理，不保存、不上传。
4. 识别出问候后，可点开“你好、早上好、下午好、晚上好”逐个对照。匹配分表示与问候大类的相似程度。共有 45 组易混动作对照。如果手部位置或运动路线与初步结果冲突，可对照[“吃饭和二”“累和辛苦”“害怕和难过”](content/official/meaning052.md)。出现未确认提示时，可能有两个候选、一个相似示范，或局部动作提示。候选含“不是”时还会列出“是不是”，请结合表情和语境判断。“没关系”和“没有关联”请核对双手拉开一次还是两次。请勿单独依赖本应用传达求救或医疗信息。

## 实际范围

- 原有 300 词中 281 条离线播放，16 个星期或月份从公益手语联网播放。鼓劲义的“加油”、“救命”、“听不见”[缺少可核实的示范](content/official/lookup051.md)。加上 15 条[补充表达](content/phrases.json)和 4 条[同形词](content/senses.json)，共有 300 个离线入口。包内 340 段视频共 5,665 帧，73 个入口可切换正面和侧面。
- [“你好”](unity/Assets/CSL/1925-2092.mp4)按[逐帧记录](content/official/natural036.md)剪辑同一人的两段动作，先指向对方，再竖起拇指。默认从[侧面](unity/Assets/CSL/Left/9001.mp4)查看指向。可在[全幅与近景](content/official/hello051.md)间切换。挥手用于“再见”。[“谢谢”](unity/Assets/CSL/1325.mp4)和[“感冒”](unity/Assets/CSL/1404.mp4)改用重复动作更清楚的[真人示范](content/official/verification_034.md)。“辛苦了”“麻烦你”“打扰了”采用[特定语境下的关键词](content/official/phrase_evidence.md)。
- [多场景录像](tools/research/experiments/verify054/README.md)中，验证组命中 135/250，另一人命中 95/125，共 230/375，无直接误答。外部录像的 184 个词内动作答对 33 个、未确认 151 个。另 15 条相符动作答对 4 条，10 条变体未答对。[另测的 11 段动作](tools/research/experiments/test054/README.md)只命中 2 段。
- [同库两人复测](tools/research/README.md)中，472 次单词动作有 313 次命中编号，159 次未确认。扣除要求核对含义的 3 次，剩余 310 次。600 个词外动作有 14 次误报。新加的词外筛查将 240 段已知近似词的误答从 16 次降到 7 次。[另 144 段未见词](tools/research/experiments/unseen054/results.md)仍有 3 次误答。多组旧录像参与过参数选择，结果不能推算新用户的手机识别率。
- [40 条新问句及 40 条对照](tools/research/experiments/test053/README.md)按末尾 3.6 秒、每秒 12 帧回放。目标组 19 条给出与末词相符的局部提示，没有直接答出末词。对照组有 1 条“哪些”提示为“什么 / 哪里”。尚不支持整句翻译。

- [0.4.1 选片](content/official/verification_041.md)调整“他／她”“那里”“好”“买”“同事”“客厅”，增加“同事 / 不是”对照。识别时会同时提示“客户 / 客厅”。
- [0.4.0 选片](content/official/verification_040.md)更新“不喜欢”“我爱你”“时间表”，增加“喜欢 / 不喜欢”的侧面和对照。两种角度均看不清“不喜欢”的两次下划，界面已注明。
- [0.3.9 四段示范](content/official/verification_039.md)展示“菜”和“蔬菜”的撮指次数、“下午好”的手形变化及“生日快乐”的两次上提。识别到“一月”时可点开“十二月”对照。后者仅供观看，无法独立识别。
- 真人帧来自 [NationalCSL-DP v3](https://figshare.com/articles/media/NationalCSL-DP/27261843/3)。[素材说明](content/README.md)记录了剪辑、速度与授权边界。

## 构建与许可

用 Unity 6000.5.5f1 打开 `unity` 目录，安装 Android Build Support 及配套 SDK、NDK 和 OpenJDK。选择 **Sign Companion → Configure Android and Build APK**，生成 `unity/build/ChineseSignCompanion.apk`。详见[构建与复测步骤](unity/README.md)。

本项目自编代码采用 [MIT 许可证](LICENSE)。第三方素材、模型和字体沿用各自许可，详见[署名及修改说明](unity/Assets/StreamingAssets/NOTICES/)。

- 真人示范及部分识别特征来自 Siyuan Jing 等的 [NationalCSL-DP v3](https://doi.org/10.6084/m9.figshare.27261843.v3)，部分识别特征来自 [CSL-Robust v1](https://doi.org/10.6084/m9.figshare.34992793.v1)。数据署名依据 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。演示者未为本应用背书，商业使用及肖像授权范围仍需单独核实。
- 手部与姿态检测使用 [MediaPipe](unity/Assets/StreamingAssets/NOTICES/MediaPipe.txt)。界面使用 [Noto Sans SC](https://github.com/google/fonts/tree/main/ofl/notosanssc) 的常规字重，依照 [SIL OFL 1.1](unity/Assets/StreamingAssets/NOTICES/NotoSansSC-OFL.txt) 分发。
- 在线示范由第三方词典提供，仓库及安装包仅保存引用。历史实验记录中的 `.work` 路径指向本地缓存，未随源码上传。
