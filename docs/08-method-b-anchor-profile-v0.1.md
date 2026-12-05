# P2 Method B 锚点原型 profile v0.1

状态：项目自有的可执行比较基线，不是 ITU-R BT.2446-1 Method B 的唯一或规范实现，也不是最终画面外观批准。它只用于让下一轮 CPU reference、素材比较和 GPU 原型有同一个明确起点。

## 为什么需要项目 profile

BT.2446-1 §5.2 明确了 Method B 的处理顺序、低段 1:1、约 55 cd/m² 的 knee、75% HLG 映射到示例 86% SDR signal，以及输出 BT.709 色彩体积等约束；报告没有给出该示例高光曲线的完整方程或系数。BT.2407 同样明确不存在一个同时满足全部目标的通用最佳 gamut mapping，并把矩阵硬裁切和多类高级映射作为不同取舍。

因此 v0.1 明确标为 `yx-method-b-anchor-profile-v0.1`：它命中已知 Method B 锚点，但高光插值和色域压缩是本项目原创、可替换的原型选择。未来如果选择别的曲线或色域方法，应新建 profile 版本并保留同输入对照，不能静默改常数。

## 固定参考条件

- 输入：BT.2100 HLG，BT.2020/D65，normalized full-range floating signal。
- HLG display EOTF：`Lw=291 cd/m²`、`β=0`、`γ=1.03`，按 [HLG 显示 EOTF 契约](06-hlg-ootf-and-method-b.md)执行。
- 输出显示参考：BT.709/D65，BT.1886，`Lw=100 cd/m²`、`Lb=0 cd/m²`。
- alpha 不属于本轮 profile RGB 数值链；通道级规则见并列合成 CPU 策略 `alpha-policy/v0.1`（`tools/alpha_policy.py`）；跨 stage reject/clip/preserve 登记见 `out-of-range/v0.1`（`tools/out_of_range.py`）；本轮 Method B verifier 仍只验证直通 RGB。
- 非有限和负 HLG code 拒绝；`E'>1` 在 HLG 解码阶段保留，tone map 在目标峰值以上输出 100 cd/m² 并记录 highlight clipped。

## 亮度映射

输入 HLG 经 EOTF 得到 BT.2020 display-linear RGB（cd/m²），再转 XYZ。只改变 XYZ 的 Y，保持原始 `u'v'`，等价于在非零 Y 时按 `Yout/Yin` 缩放 XYZ。

固定锚点：

| 锚点 | 输入显示亮度 | 输出显示亮度 |
|---|---:|---:|
| knee | 55 cd/m² | 55 cd/m² |
| 75% HLG（按本 profile EOTF 实算） | 74.09229312124313 cd/m² | `100 × 0.86^2.4 = 69.62998201252866` cd/m² |
| nominal HLG peak | 291.00000807316985 cd/m² | 100 cd/m² |

映射分三段：

1. `Yin ≤ 55`：`Yout=max(0,Yin)`，保持 1:1。
2. knee 到 reference-white：三次 Hermite，knee 斜率 `m0=1`。
3. reference-white 到 nominal peak：第二段三次 Hermite，peak 斜率 `m2=0`。

两段共享的 reference-white 斜率使用相邻割线斜率的 harmonic mean：

```text
d0 = (y1-y0)/(x1-x0)
d1 = (y2-y1)/(x2-x1)
m1 = 2*d0*d1/(d0+d1)
```

本组得到 `m1=0.23676547429416755`。这种曲线满足三个锚点、knee 一阶连续、reference-white 一阶连续，并在 nominal peak 平滑变平。它不是 BT.2446 所述 logarithmic 示例的复刻；选择 Hermite 是为了用最少自由参数建立可审查的数值基线。

## BT.709 色彩体积基线：`gamut-hard/v0`

映射后的 XYZ 转成 normalized BT.709 linear RGB，其中 `1.0=100 cd/m²`。如果三通道均在 `[0,1]` 内，则保持不变。越界时，以同亮度中性点 `N=(Y709,Y709,Y709)` 为起点，沿 `N→RGB` 的直线缩小色度：

```text
RGBout = N + t × (RGBin - N)
```

选择最大的 `t∈[0,1]`，使全部输出通道落在 `[0,1]`。`Y709=0.2126R+0.7152G+0.0722B`，因此这条直线理论上保持 BT.709 linear luminance；落在范围内的颜色不变，越界颜色落到 RGB cube 表面。数值距边界 `≤1e-12` 时先吸附到 0/1，避免浮点噪声错误触发压缩。

这条策略在本项目中命名为 `gamut-hard/v0`。它是一条容易审查的 baseline，不宣称感知 hue 恒定，也不等同于逐通道 RGB clamp。保持本 profile tone curve 不变的 BT.2407 Annex 5、`beta=0.2` `gamut-soft-a5/v0` 对照已经建立，使差异可归因于 gamut mapping。研究依据与边界见 [Method B 亮度曲线与 BT.2020→BT.709 色域研究](07-method-b-tone-and-gamut-research.md)，数值对照见 [`gamut-soft-a5/v0`](09-method-b-gamut-soft-a5-v0.md)。

## 输出编码

v0.1 采用零黑位 BT.1886 inverse EOTF：

```text
E' = (L / 100)^(1/2.4)
```

色彩体积压缩后通道已在 `[0,1]`。v0.1 主 profile 止于浮点 `sdr_signal`。

### 后续独立阶段：8-bit limited RGB（v0.1）

在 `sdr_signal` 之后，项目另建 **合成 CPU reference** `sdr-output-quant-limited/v0.1`，把 full-range normalized inverse-BT.1886 RGB 打成 studio/legal **8-bit RGB 码值**（不是 Y′CbCr，不是平台编码器）：

```text
code = round(16 + signal × 219)   # 逐通道，再夹到 [16,235]
signal' = (code - 16) / 219       # 往返 unpack，用于对照
```

`signal` 超出 `[0,1]` 或舍入后越界时 **clip + `clipped_flag`**（与现有 full-range `quantize` 连续性一致，不 silently 丢弃）。固定向量与 Method B anchor 6 点串联见 `tests/reference/sdr-output-quant-limited-v0.1.json`；验证：

```powershell
python -B tools/verify_sdr_output_quant_limited.py
```

该阶段只证明码值打包自洽；**不**关闭 P2 Gate、**不**代表 OBS/采集卡 limited 链路已测、**不**含抖动或 Y′CbCr。

### 可执行 CPU 链：HLG → anchor → limited RGB（v0.1）

并列编排策略 `method-b-sdr-chain/v0.1`（`tools/method_b_sdr_chain.py`、`tests/reference/method-b-sdr-chain-v0.1.json`）将 **本 profile 的 `pipeline`（只读）** 与 `sdr-output-quant-limited/v0.1` 串为一条可复现合成 CPU 链；固定向量覆盖 anchor 6 锚点与 quant 码值；非法负 HLG 在 pipeline 入口拒绝（`invalid_hlg_signal`）。可选从同一 `sdr_signal` **并列**打包 Y′CbCr，**不**在 RGB quant 之后串链。

```powershell
python -B tools/verify_method_b_sdr_chain.py
```

该链只证明 CPU double-reference 串联自洽；**不**关闭 P2 Gate、**不**代表 OBS 编码或平台 delivery。

### 后续独立阶段：BT.709 limited 8-bit Y′CbCr（v0.1）

在 **同一** `sdr_signal`（full-range normalized inverse-BT.1886 R′G′B′）之后，项目另建并列 **合成 CPU reference** `sdr-output-ycbcr-limited/v0.1`，按 BT.709 数字 Y′CbCr 惯例把信号打成 studio/legal **8-bit Y′CbCr 码值**（不是 OBS 编码器、不是平台交付证明）：

```text
Y′ = 0.2126 R′ + 0.7152 G′ + 0.0722 B′
Cb = (B′ − Y′) / (2(1−0.0722)) + 0.5
Cr = (R′ − Y′) / (2(1−0.2126)) + 0.5
Y_code  = round(16 + Y′ × 219)   → 夹 [16,235]
Cb/Cr_code = round(128 + (C − 0.5) × 224) → 夹 [16,240]
```

系数来源 ITU-R BT.709-6；Cb/Cr 偏移缩放形式与 ITU-R BT.601/BT.709 数字接口惯例一致。项目自有约定（录入 JSON `project_owned`）：输入为 Method B 浮点 E′ 而非 `sdr-output-quant-limited` 的 RGB 码；舍入用 Python `round()`；超范围或量化越界 **clip + `clipped_flag`**。与 limited RGB 阶段正交，二者不串联为单一规范输出。

固定向量与 Method B anchor 6 点串联见 `tests/reference/sdr-output-ycbcr-limited-v0.1.json`；验证：

```powershell
python -B tools/verify_sdr_ycbcr_limited.py
```

该阶段只证明 BT.709 limited Y′CbCr 打包自洽；**不**关闭 P2 Gate、**不**证明 OBS 编码或平台 delivery。

## 彩色 super-white：`color-superwhite/v0`

在 **同一** tone curve 与 BT.2020→BT.709 矩阵之后、`gamut-hard/v0` 之前或与之衔接的项目策略（非 ITU 授权）：

- **HLG∈[0,1] 的彩色**：继续 `gamut-hard/v0` neutral-axis 压缩，输出与 `verify_method_b_anchor_profile.py` 一致。
- **中性等亮 `HLG>1`**：沿用现有峰值→白路径。
- **彩色且任一通道 `HLG>1`**：以 tone-mapped 亮度对应的 BT.709 linear 中性 `(Y,Y,Y)` 为锚，沿中性轴缩小色度直至落入 `[0,1]³`；若 mapped Y 触顶则输出 `(1,1,1)`。记录 `policy=color-superwhite/v0` 与 `chroma_reduced`。
- **非有限或负 HLG**：拒绝（`invalid_hlg_signal`）。

```powershell
python -B tools/verify_color_superwhite.py
```

该策略只为合成 reference 与后续生成器扩展提供明确行为；**不**关闭 P2 Gate、**不**关闭外观审定、**不**声称 HLG 采集硬件已验证。

## 验证范围

执行：

```powershell
python -B tools/verify_method_b_anchor_profile.py
```

固定向量覆盖 black、50% HLG 中性、75% HLG reference white、100% HLG nominal peak、一组蓝色越界和一组红色越界。验证器还密集采样亮度曲线，检查单调性、三个锚点、接缝一阶连续；色域阶段检查范围内颜色不变、输出全部在 target cube、亮度保持和越界颜色确实触及边界。

本验证只证明 v0.1 profile 的数学自洽。它不证明外观优于其它方法、不证明符合平台编码、不证明真实相机/采集链正确，也不关闭 P2。

并列 **参考白亮度锚** 策略 `reference-white/v0.1`（`tools/reference_white.py`）**只读** 引用本 profile 的 HLG 显示 EOTF 与 `pipeline()`，在 HLG `0.75` 处报告显示亮度与 `sdr_signal`，不把本 Hermite 曲线标为 ITU 唯一 Method B。验证：`python -B tools/verify_reference_white.py`。

本轮输出原文：

```text
method_b_anchor_vectors: count=6, passed=6, failed=0
tone_curve_checks: anchors=3, monotonic_samples=10001, c1_joins=2
gamut_mapped_vectors=2
max_abs_error=5.6843418860808015e-14
profile_status=project_owned_comparison_baseline_not_normative_ITU_method
```

## 一手来源

- [ITU-R BT.2446-1 §5.2](https://www.itu.int/dms_pub/itu-r/opb/rep/R-REP-BT.2446-1-2021-PDF-E.pdf)：Method B 阶段、显示参考、knee、reference-white 示例与 BT.709 colour-volume reduction。
- [ITU-R BT.2407-0](https://www.itu.int/dms_pub/itu-r/opb/rep/R-REP-BT.2407-2017-PDF-E.pdf)：BT.2020→BT.709 简单矩阵/硬裁切的局限、mapping-space 选择和不存在通用最佳方法的结论。
- [ITU-R BT.1886](https://www.itu.int/rec/R-REC-BT.1886/en)：SDR reference display EOTF。
