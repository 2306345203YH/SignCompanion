# Unity Android 应用

## 0.6.2 本地人物版

版本号 30。先按[角色说明](../tools/character/README.md)从本地 PMX 导出角色，再打开 Unity 并运行 `Sign Companion → Configure Android and Build APK`。导出的模型和贴图被 Git 忽略。缺少角色时只能查看真人参考。含角色的安装包禁止再分发。

在[原有构建命令](#构建和复测)中使用 `SignAvatarCheck.Run` 或 `SignPlaybackCheck.Run` 作为入口、移除 `-quit`，可分别验收人物和真人演示。相机、骨架和播报的测试见[新版手机验收](../tools/android/README.md)。人物版首次启动演示“你叫什么名字”。识别页在双手校准后自动采集单词，已替代旧版手动录制。

## 0.5.4 历史说明

[手语随行 0.5.4](https://github.com/2306345203YH/SignCompanion/releases/download/v0.5.4/SignCompanion-0.5.4.apk) · [内容目录](../content/README.md) · [识别报告](../tools/research/README.md)

- 包名 `com.syfanyi.signcompanion`，版本号 27，最低 Android 9（API 28），目标 API 36，ARM64。安装包为测试签名。
- Hub 位于 `C:\Program Files\Unity Hub`，编辑器位于 `C:\Program Files\Unity\Hub\Editor\6000.5.5f1\Editor`。运行时界面为 uGUI，视频由 VideoPlayer 输出到 RawImage。
- 应用使用相机和联网权限。只在用户打开识别页时请求相机。首次录制前每秒最多 4 次检测双肩，提示居中、调整距离、[上下调整镜头](../tools/research/experiments/framing/vertical046.md)、摆正手机或转身正对镜头。点击开始后等待预览任务结束，丢弃其结果并重建姿态检测器，再开始倒计时。一次准备 0.75 秒、采集 3.6 秒。图像在本地处理，离开页面关闭相机。仅外部日期示范需要访问公益手语网站。
- [SignCamera.cs](Assets/Scripts/SignCamera.cs) 将采集帧送入 [HandTracker.java](Assets/Plugins/Android/HandTracker.java)，MediaPipe Tasks Vision 0.10.35 同帧提取手和姿态。[SignRecognizer.cs](Assets/Scripts/SignRecognizer.cs) 直接使用本地模型推理。[0.5.4 的词外筛查](../tools/research/experiments/verify054/README.md)复用 4,106 个原始模板的距离，结合 637 条对照轨迹，在普通词确认前检查是否需要重做。0.5.3 用 [SpotWord](../tools/research/experiments/tail053/README.md) 检查原本会重试的输入。识别到的局部动作由 PartialWord 单独传递，保留未确认标记。0.5.2 根据[可见手指、嘴部和胸前轨迹](../tools/research/experiments/motion052/README.md)复核部分单词，沿用本地姿态关键点。0.5.0 调整[单词确认条件](../tools/research/experiments/decision050/README.md)，沿用[普通词时序复核](../tools/research/experiments/temporal047/README.md)，其耗时与耗电需真机实测。[倾斜校正](../tools/research/experiments/tilt/README.md)使用动作全程的双肩角度，6° 至 25° 之间进行反向旋转。惯用左手模式在提取关键点前水平翻转，预览仍保持取景方向。识别输出标明可能的含义，匹配分未经概率校准。未确认时可能提供两个候选动作、[一个相似示范](../tools/research/experiments/suggestion046/README.md)或[局部问候提示](../tools/research/experiments/spot051/README.md)。点击后仍显示“未确认”。进入后台后清除结果。含“不是”时还会显示“是不是”的示范，点开后可以反复切换，重试时清空。模型返回 9001 时，若前后两段都能辨认，优先展示对应问候并列出其余三个对照。若只能确认大类，显示“可能是问候”。模型使用[手部轨迹复核](../tools/research/experiments/hello045/README.md)，在整段和分段证据都支持时显示“你好”。对已经确认的泛问候，若前段最像“你”且仅一段达到细分标准，会[调整一帧分界后复核](../tools/research/experiments/direction044/README.md)。0.4.8 还按[食指和拇指先后出现的时刻](../tools/research/experiments/gesture048/README.md)重新检查分段。0.4.9 增加了[仅左腕抬起时的复核](../tools/research/experiments/hand049/README.md)和[短动作提示](../tools/research/experiments/fast049/README.md)。0.5.1 的局部提示区分“你好”和“早上好”。前者提示核对食指朝向，后者提示核对张开五指后是否竖起拇指。
- “你好”“您好”支持[全幅与近景](../content/official/hello051.md)。仅切换 RawImage 取景区域，暂停时帧号不变。切换正侧面会重播，保留当前放大选择。
- [素材与模型说明](Assets/StreamingAssets/NOTICES/)随包保存。该版本用于本地测试，尚未完成全量手语审核或商业发布授权。

## 构建和复测

从项目根目录运行。先关闭同一工程的 Unity 编辑器。仓库未附带个人模型，未执行角色转换时仍可构建并检验真人对照。若本机没有 Rig.bytes，包内检查会明确跳过角色比对。人物渲染验证和手机自动验收需要本地角色。构建入口会从随包目录重新生成主场景，并核对主表 300 个词条、15 条补充表达、4 个同形词及对应的视频与识别编号。首次构建还需要联网获取 Gradle 和 Unity 依赖。

```powershell
$editor = 'C:\Program Files\Unity\Hub\Editor\6000.5.5f1\Editor'
$apk = 'D:\SYFANYI\unity\build\ChineseSignCompanion.apk'
$android = "$editor\Data\PlaybackEngines\AndroidPlayer"
Start-Process -FilePath "$editor\Unity.exe" -WindowStyle Hidden -Wait -ArgumentList @('-batchmode','-quit','-buildTarget','Android','-projectPath','D:\SYFANYI\unity','-executeMethod','UnityProjectBootstrap.ConfigureAndBuild','-logFile','D:\SYFANYI\unity-standard.log')
Get-Content unity/unity-build-report.txt
python tools/check_apk.py
& "$android\SDK\build-tools\36.0.0\aapt.exe" dump badging $apk
& "$android\OpenJDK\bin\java.exe" -jar "$android\SDK\build-tools\36.0.0\lib\apksigner.jar" verify --verbose $apk
Start-Process -FilePath "$editor\Unity.exe" -WindowStyle Hidden -Wait -ArgumentList @('-batchmode','-buildTarget','Android','-projectPath','D:\SYFANYI\unity','-executeMethod','SignPlaybackCheck.Run','-logFile','D:\SYFANYI\unity-playback.log')
Select-String -Path unity-playback.log -Pattern 'Verified local playback|Verified side playback|PLAYBACK PASS|PLAYBACK FAIL'
```

[编辑器测试](Assets/Editor/SignPlaybackCheck.cs)要求图形设备。0.6.1 逐个打开 301 个真人对照入口（含姓名）和 73 个双视角入口，实测画面、切换与恢复、暂停、单帧、半速、缺词、词库筛选及翻页。真人对照模式单独查询“你好”和“您好”从侧面开始，两个视角都[放大约三分之一](../content/official/lingua046.md)。暂停时切换全幅和近景，验证帧号不变。第一步指向对方，第二步竖起拇指。“电灯多少钱”依次播放“灯、价格”。另以模拟输出检查[四组同形词](../content/official/senses_044.md)、三个示范切换、“不是 / 是不是”、“没关系 / 没有关联”、短暂指向时的“你 / 那里”、四种问候、“多少 / 麻烦你”“三 / 卫生间”候选提示、候选切换、“生病”和“你好”的相似示范正侧面回看、“早上好”的正面回看及未确认标记、“什么 / 哪里”“可以 / 能”的双视角回看、“哪些 / 哪几个”的对照和“是 / 十”的局部提示、三组嘴部和胸前动作对照、惯用手和取景提示。编辑器没有调用 Android 相机。见 Unity 运行日志和[分词用例](../content/official/senses_050.md)。构建日志对应 0 个错误、0 个警告。本次播放检查通过。UnityEditor.Search 在建立索引时报告越界，未标色彩参数的视频由 Windows 播放器使用默认颜色。Android 16 大屏设备可能忽略竖屏设置。

## 真机验收

0.6.2 请按[人物版验收流程](../tools/android/README.md)验证自动分段、双手校准、前后镜头、骨架和语音回调。以下保留视频版验收记录，旧版的手动开始及倒计时不适用于 0.6.2。

### 0.5.4 旧版流程

可用[验收工具与说明](../tools/android/README.md)检查安装包和指定设备。先在电脑上运行 `python -X utf8 -B tools/android/check_phone.py --check-apk`。测试包将首帧就绪、相机就绪、开始采集、完成推理或帧数不足、关闭相机写入本机 Android 日志。事件中没有拍摄帧、关键点、输入词或识别结果。相机授权和动作须由手机前的测试者操作。

在授权的 Android 调试手机上运行以下命令。没有设备时以桌面回放为限。

```powershell
$adb = "$android\SDK\platform-tools\adb.exe"
& $adb devices
& $adb install -r $apk
& $adb shell am start -W -n com.syfanyi.signcompanion/com.unity3d.player.UnityPlayerGameActivity
```

1. 断网启动，检查“你好”先指后竖拇指。“再见”应挥手。“我不明白”应分成“我”和“不明白”。“你好谢谢”自动逐词播，“手机会”应提示手动分词。“谢谢，听不见”应整段停止并说明缺词。
2. 测中文输入、重播、暂停、半速播放和返回。支持[按帧定位](https://docs.unity3d.com/cn/current/ScriptReference/Video.VideoPlayer-canSetTime.html) 的本地视频暂停时，右侧按钮改为「下一帧」，最后一帧禁用。点「继续」应恢复之前的速度。联网测试“星期二”，检查切回本地视频。断网测试外部视频提示。
3. 拒绝相机后仍能播放。重新授权、退到后台再返回、切换页面，检查前摄方向、画面比例、相机释放及重启。
4. 用左、右两种模式分别测试手势，确认切换时清空旧结果，采集中途不可切换。首次录制前分别测试侧身、偏离画面、过近、过远和居中。立刻按开始时确认预览建议不会覆盖倒计时或识别结果。单人完整入镜，记录不同手机的可处理帧率、光照、取景、正确、误答和拒识。分别测试自然“你好”、单独“你”“好”“谢谢”、近义词、陌生词和无动作。训练者与最终验收者分开。
