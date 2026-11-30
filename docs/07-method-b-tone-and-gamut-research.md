# Method B 亮度曲线与 BT.2020→BT.709 色域研究

状态：官方一手资料研究结论；用于决定下一步原型边界，不是 ITU 规范的替代文本，不是产品算法批准，也没有把项目自选公式冒充为 ITU 唯一公式。

## 结论先行

可以进入下一步，建立一个**原创、版本化、可执行的 Method B 原型候选**，但必须同时接受两个边界：

1. **不能从 BT.2446-1 §5.1 的 inverse tone curve 精确、唯一地重建 §5.2 的 HDR→SDR curve。** 报告只给出曲线类别、折点、连续性要求和若干锚点；§5.3 更明确说明两条曲线不是彼此的精确反函数。
2. **BT.2407 没有指定唯一最佳的 BT.2020→BT.709 算法。** 它给出一个完全明确但容易产生伪色/丢细节的矩阵硬裁剪，以及六种高级示例。Annex 5 的保亮度 `Yu'v'` 方法与 Method B 的显示光链最接近，也最容易形成可执行候选，但它的 soft clipping 不是 BT.2446-1 §5.2.4 所述 hard clipping，不能称为“Method B 唯一色域公式”。

因此建议把候选明确命名为类似 `method-b-inspired/v0`，把 tone curve、色域策略、BT.1886 黑位和信号范围全部写入版本清单。它是“受 ITU Method B 锚点约束的项目实现”，不是“ITU 精确 reference implementation”。

## 资料版本与证据等级

本研究只使用以下 ITU 官方资料：

- [Report ITU-R BT.2446-1 (03/2021) 发布页](https://www.itu.int/pub/R-REP-BT.2446-1-2021)；[官方 PDF](https://www.itu.int/dms_pub/itu-r/opb/rep/R-REP-BT.2446-1-2021-PDF-E.pdf)。本研究引用 2021 年 `-1` 版，不使用已被替代的 2019 年 `-0` 版。
- [Report ITU-R BT.2407-0 (10/2017) 发布页](https://www.itu.int/pub/R-REP-BT.2407-2017)；[官方 PDF](https://www.itu.int/dms_pub/itu-r/opb/rep/R-REP-BT.2407-2017-PDF-E.pdf)。
- [Recommendation ITU-R BT.1886-0 (03/2011) 入口](https://www.itu.int/rec/R-REC-BT.1886-0-201103-I/en)；[官方 PDF](https://www.itu.int/dms_pubrec/itu-r/rec/bt/R-REC-BT.1886-0-201103-I%21%21PDF-E.pdf)。

文中标签含义：

- **VERIFIED**：能在上述 ITU 原文中直接定位。
- **INFERENCE**：由 VERIFIED 事实推导出的工程判断，ITU 没有原样规定。
- **OPEN**：在进入可执行 reference 前仍需项目明确选择或补验证。

## BT.2446-1 Method B：不能由 inverse curve 精确重建 forward curve

### VERIFIED：官方真正给了什么

BT.2446-1 §5（印刷页 11）把 Method B 描述为一对 tone mapping / inverse tone mapping 方法。§5.1 是 SDR→HDR，§5.2 是 HDR→SDR；设计目标包括降低 round-trip 损失，但“成对”和“互补”不等于解析意义上的互逆。

§5.1.5（印刷页 13–14）的简化 HLG inverse tone mapping 给出以下约束：

- SDR 端用 BT.1886，名义峰值 `Lw = 100 cd/m²`；HLG EOTF 端用 `Lw = 291 cd/m²`。
- 为配合 inverse tone mapper，报告给出的工作 gamma 是约 `1.03`；`0.994` 是未加入 inverse tone mapping 时为建立 1:1 关系而算出的情形，二者不能混成同一参数。
- 显示光曲线在折点前为 1:1；示例折点是 `78% SDR signal ≈ 55 cd/m²`。
- 折点后示例采用 exponential highlight expansion，并延伸到 `123 cd/m²` 的 SDR super-white。
- 折点处导数设为 1，以保持平滑；100% SDR 无彩色信号约映到 83% HLG，在文中工作条件下约为 `114 cd/m²`。
- 报告明确允许采用其他函数，只要折点平滑且高光扩展幅度相近。

§5.2（印刷页 14–17）的 HDR→SDR 顺序是：

1. HLG display EOTF 得到 BT.2100/BT.2020 primaries 的线性显示光；工作示例使用 `Lw = 291 cd/m²`、gamma 约 `1.03`。PQ 输入要先按 BT.2408 §6 转到 HLG，不能直接把 PQ code value 塞进该链。
2. 线性 RGB → CIE XYZ → CIE 1976 `Yu'v'`。
3. 只对 `Y` 做 tone mapping，`u'v'` 旁路。到约 `55 cd/m²` / 78% SDR signal 为 1:1；其后示例使用 logarithmic compression；折点处导数为 1；75% HLG Reference White 的示例输出是 86% SDR signal。
4. 将越过 BT.709 colour volume 的颜色去饱和到体积表面或内部。
5. `Yu'v' → XYZ → BT.709 RGB display light → inverse BT.1886 EOTF`。

这里的文字使用“over a large part of the signal range”的 complement，并把 logarithmic 说成“similar to” inverse mapper 的 exponential inverse；它没有给出 exponential/logarithmic 的解析式、底数、尺度或完整系数。Fig. 4 和 Fig. 6 是示意/样例曲线，不能从位图数字化得到“精确 ITU 系数”。

最直接的否定证据在 §5.3（印刷页 17）：报告明确说 §§5.1/5.2 的 tone mapper 与 inverse tone mapper **not the exact inverse of one another**。两条曲线只在 78% SDR 折点之前精确跟随；折点之后 expansion 与 compression 逐渐分离，双转换后的峰值还会略降。§5.2.4 的 colour-volume hard clip 又是多对一操作，也不可能由亮度 inverse curve 恢复被丢掉的 HDR 色度。

### INFERENCE：能做什么，不能声称什么

可以自行选一个满足上述约束的解析族并固定参数。例如项目可评估下面这个原创、`C1` 连续的候选族（仅为设计方向，不是 ITU 公式）：

```text
T_k(x) = x                                      , x <= b
T_k(x) = b + ln(1 + k * (x - b)) / k           , x > b
```

其中 `x`、`T_k(x)` 都是 cd/m² 显示光，`b` 由 78% SDR 经项目锁定的 BT.1886 参数算出，`k > 0` 用一个明确的高光锚点求解。其代数反函数在高段是 exponential，且折点值和一阶导数都连续。这解释了为什么它适合作为原创候选，但不证明 ITU 的 Fig. 4/6 使用了这个方程。

候选名称和文档必须保留 `inspired` / `candidate` 含义；不得命名为 `itu_method_b_exact`，不得说它是从 Fig. 4 “恢复”的唯一公式，也不得把 Method C §6 的明确公式或系数移植过来冒充 Method B。

### OPEN：tone curve 进入实现前必须锁定

- 折点到底以 `78% SDR code` 经 BT.1886 计算为准，还是直接把报告的近似 `55 cd/m²` 当常量；两者只能选一个作为机器契约。
- 高光拟合用哪个锚点：75% HLG→86% SDR、100% SDR→约 83% HLG，还是另加 peak/super-white 端点；不得同时强行满足不相容的近似文本。
- HLG `Lw`、gamma、输入超范围策略，以及 PQ→HLG 的前置版本。
- 单调性、最大输出、负值、NaN/Infinity 和超白处理。
- 必须用固定向量验证折点左右值连续、导数连续、锚点误差、单调性和 round-trip 误差；图上读点只能用于视觉复核，不能成为 expected 的来源。

## BT.2407：可执行方法、参数与限制

### VERIFIED：报告没有选出唯一最佳方法

BT.2407-0 §1 和 §4（印刷页 1、5）明确指出，缩小色域必然要在多个目标之间取舍，没有 universal gamut mapping，也无法选出一个 single best option。六个 Annex 是帮助理解行业选项的高级示例，不是 ITU 指定的唯一算法。该报告标题脚注还限定讨论对象为 SDR TV；把它放进 HDR→SDR 链时，必须明确是在 tone mapping 后的 SDR 显示光/colour-volume 阶段使用。

### VERIFIED：§2 矩阵 + RGB hard clip 完全明确，但质量代价最大

§2（印刷页 1–3）给出最直接流程：

```text
BT.2020 normalized nonlinear RGB
→ 按 BT.2087 选 display-referred EOTF 或 scene-referred inverse OETF
→ linear BT.2020 RGB
→ BT.2020-to-BT.709 linear matrix
→ linear BT.709 RGB
→ 对应 inverse EOTF 或 OETF
→ output hard clip
```

报告列出的合成矩阵为：

```text
[ 1.6605  -0.5876  -0.0728 ]
[-0.1246   1.1329  -0.0083 ]
[-0.0182  -0.1006   1.1187 ]
```

它是 BT.2087 中 BT.709→BT.2020 变换的反向，外加输出 hard clip；硬件最省，且 BT.709 gamut 内颜色不会改变，多次转换也较稳定。§2.4 同时明确警告：把小于 0 或大于 1 的 RGB 分量直接裁到 `[0,1]` 会造成明显 hue shift 和 spatial-detail loss。它适合做最低基线/失败对照，不宜未经主观和极端向量测试就作为高质量默认。

### VERIFIED：Annex 5 是最贴近 Method B 链的高级候选

BT.2407 Table 1（印刷页 5）把 Annex 5 列为：功能较简单、`Yu'v'`、不做 hue/lightness mapping、参数化、理论上可逆、不保证与 BT.2087 round-trip，并且不使用 content gamut。Annex 5（印刷页 34–39）进一步给出：

1. 在线性光上由 RGB 算 XYZ、亮度 `Y` 和 CIE 1976 `u'v'`；可按应用选择 scene-referred 或 display-referred。放入 Method B 时应选择 display-referred，不能混用。
2. 对当前 `Y`，分别求 constant-`Y` 平面与 BT.2020/BT.709 合法 RGB cube `[0,1]^3` 的交集，得到随亮度变化的 effective source/target gamut。不能只用二维原色三角形：报告指出当 `Y` 增大时有效边界会从三角形变成四边形/五边形，接近白点时再次成为翻转三角形。
3. 从共同白点 `w` 沿输入色方向，求与两个 effective gamut boundary 的交点 `p2020`、`p709`。
4. 令 `alpha = |w p2020| / |w p709| - 1`，报告实验固定 `beta = 0.2`。
5. 对归一化径向距离 `r` 应用式 (5-4) 的二次 Bézier soft clip：

```text
f(r) = r
       when r <= 1 - beta

f(r) = r - alpha / (beta - alpha)^2
           * [beta - sqrt(beta^2 + (alpha - beta) * (r + beta - 1))]^2
       when 1 - beta < r <= 1 + alpha

f(r) = 1
       when r > 1 + alpha
```

注意：平方项是二次 Bézier 延伸成立所必需的。为避免 `alpha≈beta` 时直接公式的数值消减，CPU reference 使用等价参数形式：`t=(r+beta-1)/(beta+sqrt(...))`、`f(r)=r-alpha*t²`，并验证两个接点的值与一阶导数。

6. 沿同一白点射线，以 target boundary 距离乘 `f(r)` 得到输出 `u'v'`；保持输入 `Y`，再反算 BT.709 线性 RGB。

报告选择 `u'v'` 而不是 `xy` 的理由，是两个 effective gamut 在 `u'v'` 中更对齐，soft clipping 所需压缩较少。Annex 5 的实验实现使用 `33×33×33` 3D LUT 和 display-referred linear-light 输入；这是报告的实现实例，不是所有实现都必须采用的 LUT 尺寸。

### VERIFIED：Annex 5 的参数含义和已知限制

- `beta` 越大，越多 target gamut 被预留给超出 target 的源色，可逆性更好；代价是本来能够准确表示的 target-boundary 颜色也更早被压缩。
- 报告实验使用 `beta = 0.2`，但明确说理想值应随输出 bit depth 选择。有限精度量化对理论一一映射/可逆性的影响仍待研究。
- 报告观察到极饱和亮黄色仍可能 hue shift，且还没有 comparative subjective tests。
- BT.2407 §4 没有指定 Method B 应选哪个 Annex；BT.2446-1 §5.2.4 只提到 BT.2407 中更复杂的技术曾表现良好，没有锁定 Annex 5。

### INFERENCE：把 Annex 5 几何变成可测试 CPU reference

报告给了数学构造和 soft-clip 方程，但没有给项目可直接复制的源码。原创 reference 可以采用以下确定性计算几何步骤：枚举 RGB cube 的 12 条边；在每条边上解 constant-`Y` 线性方程；保留边参数落在 `[0,1]` 的交点；转换到 `u'v'`；绕白点排序形成 effective polygon；再做白点射线与 polygon edge 的最近正向交点。该步骤是对官方几何描述的项目实现推导，必须标记为 **INFERENCE**，并通过退化平面、顶点/边重合、`Y=0/1`、无彩色轴和随机 RGB 往返向量验证。

### OPEN：色域候选需要两个版本，而不是偷换概念

- `gamut-hard/v0`：按 BT.2446-1 §5.2.4 的目的，在 constant-`Y` effective BT.709 boundary 上做白点径向 hard projection。它比逐通道 RGB clamp 更符合“desaturating to the colour-volume surface”，但 `Yu'v'` 已知可能让红橙偏粉、黄绿偏绿、蓝色轻微偏移。
- `gamut-soft-a5/v0`：使用 BT.2407 Annex 5、`beta=0.2` 的 soft clip，保留更多径向差异。它是独立高级候选，不是 BT.2446 Method B hard clip 的同义替换。
- ICtCp：BT.2446-1 §5.2.4 说测试中未观察到 hue shift，但该节没有给完整的 ICtCp colour-volume boundary 算法和参数，当前不能仅凭这句话形成可执行 reference。
- 需要固定输入是 display-referred 还是 scene-referred、RGB 数值范围、输出 bit depth、量化位置、边界容差以及超范围/非有限值策略。

## BT.1886：Method B SDR 端必须显式锁定的参数

### VERIFIED

BT.1886 Annex 1（印刷页 2–3）定义 reference EOTF：

```text
L = a * max(V + b, 0)^gamma
gamma = 2.4
a = (Lw^(1/gamma) - Lb^(1/gamma))^gamma
b = Lb^(1/gamma) / (Lw^(1/gamma) - Lb^(1/gamma))
```

`L` 是屏幕亮度 cd/m²，`V` 是归一化输入电平，`Lw`、`Lb` 分别是白位和黑位亮度。对 BT.709 10-bit nominal-range code，报告给出 `V = (D - 64) / 876`，reference black/white 分别是 `D=64/940`。BT.2446 Method B 指定了 `Lw=100 cd/m²`，但没有在 §5 把 `Lb` 写死。

### INFERENCE

inverse BT.1886 可由上式代数解为：

```text
V = (L / a)^(1/gamma) - b
```

之后再按已声明的信号范围和量化规则处理。这是项目对 Annex 1 的代数反解，不是 BT.1886 另列的一条新规范公式。若候选取 `Lb=0`，才可化简为 `L = 100 * V^2.4`；不能在未声明黑位时默认使用这个简式。

### OPEN

原型必须把 `Lb` 写入版本参数。`Lb=0` 适合作为数值 reference 的首个明确候选，但不代表真实显示器黑位已经标定。若日后改为实测 `Lb`，那是新的版本和新的 expected，不能静默替换。

## 建议的下一步原型契约

建议只做 CPU/double reference，先不进 GPU，也不同时调外观。首个版本可固定为：

```text
id: method-b-inspired/v0
input: HLG BT.2100, declared range policy
hlg_display: Lw=291 cd/m², gamma=1.03
tone: project-log-c1/v0
tone_break: derived from SDR code 0.78 through locked BT.1886
tone_anchor: explicitly named and numerically stored
gamut: gamut-hard/v0
sdr_display: BT.1886, Lw=100 cd/m², Lb=0 cd/m²
precision: float64 reference
provenance: ITU anchors + original project formula
```

随后再增加一个只替换色域策略的对照版本 `method-b-inspired-a5/v0`，使用 Annex 5 soft clip；这样 tone curve 不变，差异可归因于 gamut mapping。不要在同一轮同时换 tone curve、色域空间和量化策略。

最低验收向量应覆盖：黑、灰轴、折点左右、75% HLG reference white、100% HLG、super-white 策略、BT.2020/BT.709 三原色及二次色、刚好在/刚好超出 effective BT.709 boundary 的颜色、极亮黄、红橙、黄绿、天空蓝，以及随机合法 RGB。至少检查：有限值、单调性、折点值/导数连续、`Y` 保持误差、输出 RGB 合法性、hue-angle drift、hard/soft 对照和 SDR→HDR→SDR round-trip。

最终措辞应是：**“这是依据 ITU-R BT.2446-1 Method B 流程与锚点、并参考 BT.2407 几何构造而设计的原创候选。”** 不应是：**“这是 ITU Method B 的唯一/精确公式。”**

## 最终证据判定表

| 问题 | 判定 | 等级 |
|---|---|---|
| 能否由 §5.1 inverse curve 精确重建 §5.2 forward curve？ | 不能；§5.3 明说不是 exact inverse，且高光段无解析式/完整系数 | VERIFIED |
| 能否做一个满足 Method B 锚点的原创解析曲线？ | 能，但公式族、锚点解释和版本都属于项目设计 | INFERENCE |
| BT.2407 是否给出唯一 BT.2020→BT.709 方法？ | 否；§4 明说不能选出 single best option | VERIFIED |
| 是否存在报告内相对闭合、可执行的高级候选？ | 有，Annex 5 提供 effective gamut + Bézier soft clip，实验 `beta=0.2` | VERIFIED |
| Annex 5 是否就是 BT.2446 Method B §5.2.4？ | 不是；前者 soft clip，后者描述 hard clip，ITU 未指定 Annex | VERIFIED |
| 下一步能否开做？ | 能；先做 versioned CPU reference 和固定向量，名称必须保留 candidate/inspired | INFERENCE |
