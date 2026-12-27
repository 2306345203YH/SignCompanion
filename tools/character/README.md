# 本地手语人物

仅适用于用户提供的椛暗式-言和 ver1.0。模型作者为椛暗、流云景。模型包的 `中文readme.png` 允许改造，禁止再配布和改造后再配布。请勿将 PMX、纹理、导出后的角色文件或含此模型的 APK 上传到公共仓库或 Releases。

在项目根目录保留原包的 `椛暗式-言和ver1.0/椛暗式-言和ver1.0.pmx` 与同目录的 `tex/`。在 Python 3.13 环境下运行以下命令。

```powershell
python -m pip install pymeshio==3.0.1 numpy
python tools/character/convert.py
```

[pymeshio](https://github.com/ousttrue/pymeshio) 读取 PMX。脚本将 7 张原始贴图与 `Rig.bytes` 写到本地忽略目录 `unity/Assets/Resources/LocalCharacter/`。当前资产有 60,049 个顶点、118 个骨骼、10 组材质以及 12 个面部表情。打开 Unity 后由 [SignCharacter](../../unity/Assets/Scripts/SignCharacter.cs) 创建蒙皮网格。

以左右上臂起点间距为一个单位，二者中点为原点。正面相机位于负 Z 轴，画面向右为正 X，向上为正 Y。肘和腕从扭转辅助骨中独立出来，辅助骨只影响蒙皮。为便于观察手形，角色保留原外套，收短袖口并改用深蓝色高领内搭。画面只使用上身，省略远离取景区域的下肢网格。头发与外套跟随躯干或头部，未模拟布料物理。SDEF 顶点使用双骨线性蒙皮，在大幅屈肘和手指紧握时仍可能出现局部穿插。
