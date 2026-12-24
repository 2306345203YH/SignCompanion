# 相机预览与识别方向检查

**48 组输入共 4,970,416 个像素，全部符合预期。** 右手模式下识别画面与预览方向一致。左手模式下，只有识别画面会在转正后左右翻转。每组都能检出再多一次的左右翻转。

在项目根目录运行。依赖 Python、NumPy、.NET 8 及[安卓裁剪测试](../README.md#android-双肩定位复测)使用的 Unity 6000.5.5f1 内置 JDK 17、Android SDK 36 和 Gradle 缓存中的 MediaPipe 0.10.35。所有编译产物和合成帧写入临时目录。

```powershell
python -B -X utf8 tools/research/experiments/tracking/orientation048/check.py
```

1. [Capture.cs](Capture.cs)用桌面替身模拟 Unity 接口，在预览和录制阶段分别执行原版 [SignCamera.cs](../../../../../unity/Assets/Scripts/SignCamera.cs) 的 `Tick`、`Submit`，核对传给 Java 的方向、翻转标志、宽高比、预览边界和录制状态。每个像素携带唯一序号，宽高取 47×32、33×59、640×480，组合四个直角方向、竖直翻转开关、左手模式开关。
2. [Orient.java](Orient.java)使用录制时提交的像素和参数，直接调用 [HandTracker.orient](../../../../../unity/Assets/Plugins/Android/HandTracker.java)。脚本另核对 `submit` 转发参数的顺序。
3. [check.py](check.py)从预览像素中心反推 Unity 旋转前的纹理坐标，按 `RawImage.uvRect` 取样，再与独立的数组旋转、翻转结果逐像素比较。最后按惯用手设置核对 Java 输出。

前提是设备给出的相机纹理符合 [Unity 旋转角定义](https://docs.unity3d.com/6000.0/Documentation/ScriptReference/WebCamTexture-videoRotationAngle.html)及上下翻转标志。桌面测试没有调用手机相机、Unity 渲染器、真实 JNI 或 MediaPipe 推理。前摄若在交付纹理时已额外左右翻转，预览和识别可能同时反向。请在实机用带可读文字的卡片和单手动作核对方向。
