# 时间对齐和分组特征权重实验

仅用 1–8 号表演者，每轮保留一人。233 个单词共 1864 条，未提取出特征也计入分母。另有 8 条按同一人的“你”和“好”拼接的问候、128 条负样本，分开统计。下列数据用于选择方法和参数，存在乐观偏差。表演者 9、10 未参与本目录实验。

## 原手部提取

| 方案 | 首选正确 | 正确输出 | 误答 |
|---|---:|---:|---:|
| [原始核岭回归](temporal.json) | 1559 | 978 | 6 |
| 手部权重 0.5，窗口 3，DTW 混合比例 0.75 | 1571 | 991 | 5 |
| 手部权重 0.5，带宽 280，全局对齐核混合比例 0.6 | 1572 | 1069 | 11 |
| [分组权重](compact.json)，核宽 210 | 1594 | 1071 | 10 |

[temporal.py](temporal.py) 参考 [tslearn 的全局对齐核](https://github.com/tslearn-team/tslearn/blob/main/tslearn/metrics/softdtw_variants.py)与 [DTW](https://github.com/tslearn-team/tslearn/blob/main/tslearn/metrics/dtw_variants.py)，使用逐帧 L1 成本。对齐每对样本最多要比较 8×8 个时点组合。分组权重保留逐点比较的 8 个时点。未测真机速度。

[weight.py](weight.py) 参考 [Himalaya 核参数优化](https://github.com/gallantlab/himalaya/blob/main/himalaya/kernel_ridge/_hyper_gradient.py)，按时间和关节组学习 42 个正尺度。共享左右手参数，分别关注腕部运动、肘部、手部代理点、指骨和指尖。通过求解核矩阵逆的分块系统得到按人留一预测，优化交叉熵和对数尺度正则。梯度经随机方向中心差分检查。沿用 1424 维特征，推理中仅多一次特征缩放。若还要使用原始未加权距离拒识，需要另保留原始距离的累加。

## 上半身手部提取

读取 [新提取与校准工具](../calibrate_upper.py) 的开发缓存。核宽使用原始学习权重的比例。设置有效手帧数 ≥2、最高分 ≥0.21、前两名相差 ≥0.07、原始最小 L1 距离 ≤55。门槛列指第一名分数减去第二名分数的一半。

| 核宽 | 门槛 | 首选正确 | 正确输出 | 误答 | 模拟陌生词误接收 |
|---:|---:|---:|---:|---:|---:|
| 210 | 0.330 | 1633 | 1128 | 2 | 139 |
| 120 | 0.315 | 1640 | 1174 | 5 | 152 |
| 120 | 0.320 | 1640 | 1159 | 5 | 141 |

以上三种设置的 8 条拼接问候均命中，128 条负样本均拒识。120、0.315 时“你”正确输出 2/8，“好”1/8，“谢谢”4/8，“帮助”8/8。该表揭示通用识别和易混词仍有差距。模拟陌生词将真实单词按标签位置模 4 分四组，依次剔除该组和测试者全部数据，若组内含“你”或“好”也去掉“你好”训练样本。每个真实样本同时具有留人测试和模拟陌生两种记录，不能相加计数。学习尺度已用到 1–8 号样本，因此需另做独立评估。

[decisions.json](decisions.json) 各行依次为正确输出数、误答数、陌生误接收数、已知负样本误接收数、核宽、第二名系数、门槛、六个词正确输出数。六个词依次是你、好、谢谢、那里、再见、帮助。记录筛掉了明显不合格的配置，见 [decisions.py](decisions.py)。

## 复现

根目录运行，依赖 NumPy 和 SciPy。准备好 `.work/upper_dev.npz` 和 `.work/upper_weights.npy` 后按顺序执行。

```powershell
python -B tools/research/experiments/time_methods/upper.py
python -B tools/research/experiments/time_methods/decisions.py
```

原提取路线使用父目录早期 features.npz 缓存与对应的 1–8 号手部、姿态关键点，另需 Numba。原提取和新提取的门槛不能直接混用。

```powershell
python -B tools/research/experiments/time_methods/temporal.py
python -B tools/research/experiments/time_methods/weight.py 0.001 22 check
python -B tools/research/experiments/time_methods/compact.py
python -B tools/research/experiments/time_methods/power.py
python -B tools/research/experiments/time_methods/validate.py
```
