# Android 手机验收

适用于手语随行 0.6.2 本地人物版。手机自动验收和人物画面回放需要事先[准备本地角色](../character/README.md)。使用本项目的 Unity Android SDK、JDK、Python、OpenCV 和 NumPy。请在项目根目录执行命令。

## 只在电脑上检查

```powershell
python -X utf8 -B tools/android/test_phone.py -v
python -X utf8 -B tools/android/check_phone.py --check-apk
python -X utf8 -B tools/android/voice/check_voice.py
python -X utf8 -B tools/research/experiments/tracking/check_android.py
python -X utf8 -B tools/research/experiments/tracking/check_lifecycle.py
python -X utf8 -B tools/research/experiments/tracking/orientation048/check.py
```

- 第一条用模拟设备验证手机脚本。覆盖四组竖屏尺寸、安全区、人物动作检测、[真人问候取景](../../content/official/lingua046.md)、镜头顺序与截屏范围。若本机有 Unity 导出的 `.work/phrase060/phrase{1,4,8}.jpg`，还会检查三张实际人物帧。
- 第二条运行[包内资源检查](../check_apk.py)，核对签名、应用标识、启动入口、相机权限、ARM64 和流程事件。APK 需按[Unity 说明](../../unity/README.md)构建。
- 第三条编译播报插件，模拟缺中文引擎、仅在线语音、初始化、播放、出错、停止和关闭。它不能验证手机是否发声。
- 最后三条验证 Java 裁剪、线程生命周期、Unity 预览方向、骨架投影、双手校准与镜头切换。若本机有 9、10 号关键点缓存，最后一条还会用 10 Hz 输入连续回放 604 段动作，每段后添加 8 帧放手，并检查两组 5 Hz 的隔帧采样。缺缓存时明确打印跳过。详见[方向测试](../research/experiments/tracking/orientation048/README.md)。

## Unity 画面回放

使用仓库自带的三段视频可复测竖屏流程。运行 `python -B tools/android/prepare_portrait.py`，再用 Unity Android 批处理入口 `SignConversationCheck.RunPortrait`，不要加 `-quit`。脚本使用 MediaPipe 0.10.35、NumPy 和 OpenCV，连续处理 70 帧，保留同一姿态检测器的跟踪状态。Unity 接收横向图像和 90° 旋转参数，检查校准、双手骨架、放手及「谢谢」「帮助」「你好」字幕。每词只允许一次播报请求。截图在 `.work/phrase060/portrait`。这是已收录示范的回放，未接入设备摄像头或扬声器。

已有 09 号 `csl` 原图压缩包和 `pose`、`upper_hands` 关键点缓存时，先执行 `python tools/android/prepare_replay.py`，再用 Unity 安卓编辑器批处理入口 `SignConversationCheck.Run`。缓存与截图位于被忽略的 `.work`，不会装进应用。该测试把先前检测的关键点与对应的图像送入实际预览和分类代码，检查输入后自动演示、双手校准、骨架渲染像素、连续两个词以及字幕和发声请求。它不经过物理摄像头和系统扬声器。

## 在指定手机上运行

选择有前后摄像头、已装离线中文语音包的 Android 9 或以上 ARM64 手机，解锁并保持竖屏。下方 DEVICE_SERIAL 填已授权 USB 调试的手机序列号。脚本仅在指定设备上运行 `adb install -r` 安装或升级应用，保留应用数据。

```powershell
python -X utf8 -B tools/android/check_phone.py --serial DEVICE_SERIAL
```

1. 应用默认演示“你叫什么名字”。脚本在人物演示区检查背景和对比度，要求上身区域至少有三帧两两不同，每对画面至少 3% 的采样点灰度差超过 32。目测顺序应是指向对方、姓名、什么。请核对两手在“姓名”时的相对位置和“什么”的左右摆动。
2. 脚本点击「手语识别」。若有系统弹窗，请本人确认是否允许相机权限。脚本不修改系统权限。等待前置就绪后，脚本自动切换至后置。
3. 被拍摄人正对后置镜头，让头、上身和双肩入镜，举起双手并保持片刻。观察两手骨架是否跟随指尖。单手不应通过首次校准，两个手腕都抬起且分别对齐身体的腕部关键点，连续三帧后出现放下手的提示。
4. 放下手，再抬手做一个词，例如“谢谢”，做完放下手。应用自动分段，无需按钮。若未确认，可重试。脚本最多等待 60 秒接收播报请求，再等待 15 秒接收语音引擎的开始和完成回调。请核对字幕、实际听到的中文与所做动作是否一致。
5. 收到完成回调后约 3 秒，脚本切回前置，再返回「文字转手语」。脚本确认相机关闭和人物恢复演示。脚本在相机阶段失败时会尝试停止指定设备当前用户的本应用，若调试连接中断请自行退出。

核心事件顺序如下。前置镜头可能在切换前已经检测到手，后置镜头也可在未确认后重复动作。

```text
AVATAR_READY → AVATAR_PLAY
CAMERA_FRONT → CAMERA_READY → CAMERA_CLOSED
CAMERA_REAR → CAMERA_READY → HANDS_READY → CAPTURE_STARTED → CAPTURE_DONE → SPEECH_REQUEST → SPEECH_STARTED → SPEECH_DONE → CAMERA_CLOSED
CAMERA_FRONT → CAMERA_READY → CAMERA_CLOSED → AVATAR_PLAY
```

`CAPTURE_INSUFFICIENT` 表示采集画面或双肩可见帧数不足 8，脚本会判为未通过。只出现 `CAPTURE_DONE` 意味着推理已返回。脚本要求依次出现播报请求、开始与完成事件。出现 `SPEECH_UNAVAILABLE`、`SPEECH_ERROR` 或 `SPEECH_STOPPED` 均不通过。引擎回调无法证明设备音量足够或译义正确。

脚本根据人物页截图推算按钮位置，切入相机至恢复播放期间不请求截图。请勿手动换页。脚本不保存图像、不清空设备日志、不输出识别词，只检查本次进程的状态事件和异常类别。另请手动核对前后置镜头实际方向、骨架是否跟随预览、举起一只手时另一侧骨架是否消失，以及关闭播报、无离线中文语音时是否仍能显示字幕。

## 记录首轮识别

[首轮验收表](首轮验收.csv)保留 31 个单词、2 个问候和 2 个无动作对照。每台手机、每位使用者单独保存一份，记录前后镜头、校准、骨架、字幕与实际播报，不填写姓名。首次测试自然表达时先做动作，再看示范。分开记录实际惯用手和软件设置。区分直接回答、泛问候、语境确认、双候选、单示范、局部问候、局部词和重试，后七种不当作明确词义命中。无动作时记录是否误答。设备及采集失败如实注明，重试结果另记。

此表特意包含[既往成功和失败的动作](../research/experiments/suggestion046/README.md)，另见[既往逐词结果](../research/experiments/temporal047/跨来源逐词复测.csv)。名单沿用上版，用于定位问题，不能代替在新用户上的正式盲测。

## 另行手动核对

真机查词时依次播放“什么、客户、快、数量”，核对[同形词](../../content/official/senses_044.md)的动作和提示。出现局部“你好”提示时应标明未确认、核对食指朝向和可能是赞许。出现局部“早上好”提示时点开相似示范，应显示未确认并播放张手后竖拇指的示范。点「真人对照」后单独查“你好”观察指向和竖拇指的先后，暂停后在「看全幅」与「放大手势」之间切换，手形和进度应保持不变。切换视角后重播，保留取景选择。再看“困”和“睡觉”的正面、侧面，比较握拳和贴脸。再切换“是”和“菜”的正面、侧面。检查“不是”的叠指横摇和次数提示。试查“医生、医院、请、生病、药、疼、报警”并切换正侧面。对照“二与吃饭”“累与辛苦”“难过与害怕”，核对两段示范和未确认提示。再分别做“爸爸、妈妈、水”，检查食指方向和拇指是否能看清。看到局部提示时，对照“什么 / 哪里”“可以 / 能”“是 / 十”，检查播放页切换侧面仍标为“未确认”。记录从完整句子里找到的相似片段，不能计为整句译文。相机实测要把泛问候、具体问候、候选、单示范、局部提示和重试分开记录。局部提示和相似示范点开后应保持“未确认”，切换角度也应保留。

在播放页输入“电灯多少钱”，核对先播灯，然后按钱、多少的动作顺序演示价格。“多少 钱”应分成两段。检查“热水”“是不是”和“二手市场”各播放完整的一段，“热水笔”提示指定词界。把“不是”和“是不是”分开做，识别若命中 3439，必须能看到两个含义和语境提醒，可来回打开对应示范。分别演示“多少”和“麻烦你”、“三”和“卫生间”。出现这两组候选时，确认有动作区别提示，能分别打开两段示范。记录结果时区分明确词义、待确认、误答和重试。

自动流程结束后再打开识别页。让人像在画面中偏高或偏低，观察[上下取景提示](../research/experiments/framing/vertical046.md)，回到适中位置。给出任意结果后切到后台再回来，核对不再显示原结果，惯用手设置不变。正面、侧身、转回正面各停留片刻。看清两肩且肩距偏小、深度差明显时，应提示转身。双肩不可见时应提示完整入镜。实际提示受光照和角度影响，见[侧身样本](../research/experiments/profile/README.md)。每次正式识别都正对手机，分别测试校准后首轮、同一页连续两轮、切换惯用手后的一轮。记录自动录制的开始延迟、误答和重试。

页面布局或视频变化时，请同步核查 [SignAppController.cs](../../unity/Assets/Scripts/SignAppController.cs) 和 [脚本测试数据](test_phone.py)。UI 控件为 Unity 自绘，点击定位参考 [uiautomator2 的前台检查](https://github.com/openatx/uiautomator2/blob/master/uiautomator2/__init__.py)和 [adbutils 的设备选择方式](https://github.com/openatx/adbutils)。设备操作使用 [Android 官方 adb 命令](https://developer.android.com/tools/adb)，日志过滤参见 [logcat 源码](https://android.googlesource.com/platform/system/logging/+/refs/heads/main/logcat/logcat.cpp)。
