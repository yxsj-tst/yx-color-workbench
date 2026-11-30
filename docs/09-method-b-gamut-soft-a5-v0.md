# P2 `gamut-soft-a5/v0` 对照候选

状态：CPU/double 数学 reference 已完成；用于和 `gamut-hard/v0` 做单变量比较。它参考 ITU-R BT.2407-0 Annex 5，但放入本项目自有 Method B 锚点曲线后的组合属于项目候选，不是 ITU-R BT.2446 的规范实现，也没有通过授权素材外观审定。

## 本轮只改变什么

保持以下条件不变：

- HLG EOTF：`Lw=291 cd/m²`、`gamma=1.03`、`beta=0`。
- Method B 项目锚点亮度曲线：55 cd/m² knee、75% HLG reference-white、100 cd/m² SDR peak。
- 输出：BT.709/D65、零黑位 BT.1886、float64 reference。

唯一替换项是色域策略：

- 对照 A：`gamut-hard/v0`，BT.709 linear RGB 中沿同亮度中性轴投影到 cube 边界。
- 对照 B：`gamut-soft-a5/v0`，在 constant-Y effective gamut 与 CIE 1976 `u'v'` 中执行 Annex 5 径向 soft clip，`beta=0.2`。

因此本轮差异可归因于 gamut mapping；没有同时改变 tone curve、量化、输出范围或 GPU 实现。

## 可执行几何

对 tone-mapped luminance `Y∈(0,1)`：

1. 分别用 BT.2020、BT.709 的 RGB cube `[0,1]^3` 与 constant-Y 平面求交。
2. 枚举 cube 的 12 条边并求交点，转成 `u'v'`，绕 D65 白点排序形成 effective gamut polygon。
3. 从白点沿输入色方向分别求 source、target polygon 的最近正向交点。
4. 定义 `r=|wc|/|wp709|`、`alpha=|wp2020|/|wp709|-1`。
5. 用 `beta=0.2` 的 quadratic Bézier soft clip 得到 `f(r)`，在 target-boundary 半径上重建输出 `u'v'`，保持 Y 不变。
6. 转回 XYZ、BT.709 linear RGB，再执行零黑位 inverse BT.1886。

端点 `Y=0` 输出黑，`Y=1` 输出白；无彩色轴保持不变。边界吸附容差为 `1e-12`，只允许修正浮点噪声，不用作普通裁剪。

## Bézier 的稳定计算

Annex 5 式 (5-4) 的中段包含平方项：

```text
f(r) = r - alpha/(beta-alpha)^2
             * [beta-sqrt(beta^2+(alpha-beta)*(r+beta-1))]^2
```

直接计算在 `alpha≈beta` 时容易发生消减。本 reference 使用等价参数式：

```text
t = (r + beta - 1) / (beta + sqrt(beta^2 + (alpha-beta)*(r+beta-1)))
f(r) = r - alpha*t^2
```

验证器分别检查 `r=1-beta` 与 `r=1+alpha` 的函数值和一阶导数；去掉平方项无法满足这些接合条件。

## 固定向量与对照结果

13 条向量覆盖：黑、灰轴、reference white、nominal peak、中性 super-white 截顶、soft-clip 恒等区的红/蓝、发生软压缩的绿/黄/青/品红，以及超过 source boundary 后落到 target boundary 的蓝/红。另以固定种子对 `[0,1.1]³` 取 2,000 个随机 HLG 输入，检查有限值、目标范围和亮度保持。

部分 hard/soft 最大线性分量差：

| 向量 | 路径 | 最大绝对差 |
|---|---|---:|
| moderate red | identity | `1.67e-16` |
| moderate green | soft clip | `0.00798138` |
| yellow | soft clip | `0.00978678` |
| magenta | soft clip | `0.01764979` |
| blue beyond source boundary | boundary | `0.00006739` |
| red beyond source boundary | boundary | `0.00020494` |

这些差值只证明两个候选在指定合成输入上的数值行为不同，不代表差值越大或越小就越好。下一阶段必须用可授权静帧观察肤色、红橙、黄绿、蓝紫、LED 高饱和背景、渐变连续性和细节保持。

## 验证

执行：

```powershell
python -B tools/verify_method_b_gamut_soft_a5.py
```

本轮输出原文：

```text
method_b_soft_a5_vectors: count=13, passed=13, failed=0
soft_clip_checks: alpha_profiles=4, joins=2, values_and_first_derivatives=passed
effective_gamut_checks: standards=2, luminance_planes=12, polygon_vertices_and_rays=passed
randomized_domain_checks: seed=2407, samples=2000, finite_range_and_luminance=passed
mapping_paths: compressed=6, identity_or_neutral=7
max_abs_error=0
profile_status=project_owned_annex5_comparison_not_normative_method_b
```

本验证不覆盖量化可逆性、输出 legal/full range、GPU 精度、连续帧、真实相机/采集卡、OBS 或平台二次变换。

## 一手来源

- [ITU-R BT.2407-0 Annex 5](https://www.itu.int/dms_pub/itu-r/opb/rep/R-REP-BT.2407-2017-PDF-E.pdf)：effective gamut、constant-Y 投影、式 (5-4)、`beta=0.2` 和算法步骤。
- [ITU-R BT.2446-1 §5.2](https://www.itu.int/dms_pub/itu-r/opb/rep/R-REP-BT.2446-1-2021-PDF-E.pdf)：Method B 的 HDR→SDR 阶段顺序与 colour-volume reduction 位置。
