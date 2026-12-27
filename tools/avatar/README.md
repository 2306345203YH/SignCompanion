# 人物手语动作库

Unity 从 [SignMotion.bytes](../../unity/Assets/Resources/SignMotion.bytes) 读取关键帧。来源为 Siyuan Jing 等的 [NationalCSL-DP v3](https://doi.org/10.6084/m9.figshare.27261843.v3) 正面图像，沿用[署名及修改说明](../../unity/Assets/StreamingAssets/NOTICES/NationalCSL-DP.txt)和 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。本次将本地教学片段转换为肩、肘、腕和手指位置。

## 覆盖范围

[逐片统计](coverage.csv)中的 277 个正面片段对应原有 300 个本地词条，合计 4,644 帧。每帧左右手分开统计。手腕高于肩线下方 1.2 倍肩宽时计入抬手样本。

| 样本 | 直接测量 | 短缺口修复 | 缺少手形 | 合计 |
| --- | ---: | ---: | ---: | ---: |
| 全部手部 | 8,466 | 606 | 216 | 9,288 |
| 抬手时 | 2,630 | 211 | 0 | 2,841 |

此表衡量关键点可用性。单目深度、遮挡、转腕及快速变换的手形仍可能有偏差，需手语使用者复核。词条共用相同示范时复用同一组关键帧。线上示范、侧面教学片段及另行编排的动作不参与统计。运行时 [SignAnimator](../../unity/Assets/Scripts/SignAnimator.cs) 中显式编排的词优先使用对应动作。

另行编排的「姓名」及[星期和月份](dates.md)加入运行时演示。19 个日期词中有 3 个已有本地视频，另 16 个新增离线人物动作。人物共支持 317 个词条。词条总数包含共享动作的不同词义。

## 生成与核验

在项目根目录使用 Python 3.13、NumPy 2.4.6、OpenCV 5.0.0 和 MediaPipe 0.10.35。复核现有文件时只需运行最后一行，无需安装 MediaPipe 或重新提取。

```powershell
python -B tools/avatar/extract.py
python -B tools/avatar/pack.py
python -B tools/avatar/check.py
```

1. [提取脚本](extract.py)使用仓库中的 [MediaPipe 模型](../../unity/Assets/StreamingAssets/NOTICES/MediaPipe.txt)及 Python 接口 [Pose Landmarker](https://github.com/google-ai-edge/mediapipe/blob/master/mediapipe/tasks/python/vision/pose_landmarker.py)、[Hand Landmarker](https://github.com/google-ai-edge/mediapipe/blob/master/mediapipe/tasks/python/vision/hand_landmarker.py)。逐帧检查全图、腕部和上身裁切，缓存到 `.work/avatar/measurements3d`。更换模型或提取参数时应移走旧缓存。
2. [打包脚本](pack.py)核验源片摘要，按姿态和手形匹配两侧，结合手部世界坐标与图像坐标估计指节位置。手腕和肘的深度受臂长约束。连续缺少不超过三帧且前后有测量值时，对齐手掌旋转后再插值。仅紧邻测量值的单边缺帧可沿用相邻手形。其余缺失位置交由人物使用放松手形。
3. [独立读取检查](check.py)核对本地词库映射、视频帧数与帧率、肩部方向、活动幅度、手掌法线、逐片统计和“你好”“什么”的关键帧。结果不能替代人物渲染和真机验收。

## 文件格式

字节序为小端。文件头为四个 ASCII 字节 `SGM1` 和一个 32 位整数片段数。每个片段依次存放 .NET BinaryReader 可读的文件名主干、32 位整数帧数、32 位浮点帧率和所有帧。每帧先人物自身右侧，再左侧。每侧依次为一个可靠度和 23 组三维坐标，均为 32 位浮点数。索引 0 为肩、1 为肘、2 为腕，3 至 22 对应 MediaPipe 手部点 1 至 20。原点为双肩中点，单位为肩宽。X 向画面右，Y 向上，Z 远离观察者。

可靠度反映匹配和补帧方式。直接测量为 0.4 至 1，双侧插值为 0.32，沿用相邻手形为 0.2，缺失为 0。这些分值不能用于估计手语动作的正确率。
