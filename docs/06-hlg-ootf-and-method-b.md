# P2 HLG 显示 EOTF 与 Method B 衔接契约

状态：可执行的 HLG EOTF/OOTF reference 草案；Method B 流程已按 ITU 原文梳理，但 Method B tone curve 与 gamut reduction 的精确实现尚未固定，故还没有完整 Method B→SDR 金标准。不是产品代码，也不是最终外观批准。

## HLG 场景光到显示光

Method B 的输入是 BT.2100 HLG 编码信号。其第一步 HLG display EOTF 包含 `HLG inverse OETF → HLG OOTF`，输出是**线性显示 RGB 光**，单位 cd/m²。项目的公共工作域则是 scene-linear BT.2020 RGB。两者不能混称为“线性 RGB”：如果前一阶段已经解出 scene-linear，继续 Method B 时只运行 OOTF；若仍是 HLG code，则运行完整 EOTF。禁止对 display-linear 值再次解码 OETF 或重复套 OOTF。

本 reference 固定 BT.2020/D65、black lift `β=0`、`Lw=291 cd/m²`，并分别核对 `γ=1.03` 与 `γ=0.994` 两个公式情形。`γ=1.03` 是 BT.2446-1 §5.2.1 提到的工作值；`γ=0.994` 只作为差异诊断，不被选为产品或 Method B 默认值。

HLG inverse OETF 使用 BT.2100-3 Table 5：

```text
E = E'² / 3                                  if 0 ≤ E' ≤ 0.5
E = (exp((E' - c) / a) + b) / 12            if E' > 0.5
a = 0.17883277
b = 1 - 4a
c = 0.5 - a × ln(4a)
```

BT.2020 scene luminance 与 OOTF：

```text
Ys = 0.2627 Rs + 0.6780 Gs + 0.0593 Bs
E = inverse_OETF(max(0, (1 - beta) × E' + beta))
alpha = Lw
Fd = alpha × Ys^(gamma - 1) × E
```

`β` 是 EOTF 的输入 black-lift 参数，不能作为 OOTF 的 display-light 加数。按本组 reference `β=0`、`Lw=291`，因此 `alpha=291 cd/m²`，输入调整为原 HLG code。对全黑输入单独定义 OOTF 输出为零，避免 `0^(gamma-1) × 0` 的浮点形式产生 NaN。真实设备 black level、β 与 display peak 仍需标定。

本组接受有限的 `E' ≥ 0`，不把上界裁在 1；`E' > 1` 的 super-white 继续使用指数支，记录超范围状态。负值、非有限值和显示黑位 lift 的通用处理不在此 reference 里定义。

## 已发现的 75% HLG 参考白差异

BT.2446-1 §5.2.1 将 `Lw=291 cd/m²` 的 75% HLG Reference White 描述为约 `78 cd/m²`，并称 `γ=1.03` 是适合该峰值的工作值。按 BT.2100-3 Table 5 的 OETF/OOTF 明确公式计算，`E'(0.75)` 解码为 `0.26496256042100724`；在 `γ=1.03` 下得到 `74.09229312124313 cd/m²`，在 `γ=0.994` 下得到 `77.72100249509724 cd/m²`。后者是为了复核 78 nits 而设置的诊断数值；BT.2446-1 §5.1.5 在相邻的 SDR→HLG 简化路径中提到 `γ=0.994`，不能把它误当作 §5.2 Method B 的 gamma。故“78 cd/m²”与“γ=1.03”不应被写成同一精确 expected。此处保留实算输出与报告文本，后续若需要消除差异，应核实 report 的显示系统/黑位/舍入条件，不自行改公式凑锚点。

## BT.2446-1 Method B 流程

ITU-R BT.2446-1 §5.2、Fig.5 定义显示参考的处理顺序：

1. HLG 编码信号 → HLG display EOTF → BT.2020 linear display light（cd/m²）。
2. BT.2020 RGB → CIE 1931 XYZ → CIE 1976 `Yu'v'`。
3. 只映射亮度 `Y`，`u'v'` 保持不变。亮度曲线在低段为 HDR/SDR display light 1:1，约 `55 cd/m²` / 78% SDR signal 处进入压缩，示例高光段是 logarithmic，折点导数匹配为 1。
4. 按 §5.2.4 做 BT.709 色彩体积 reduction。报告说明让越界颜色去饱和并落到 BT.709 色域表面；同时提示 Yu'v'、Lab 等空间可能带来特定色相偏移，并指出 ICtCp 方案的测试没有观察到色相偏移。
5. `Yu'v' → XYZ → BT.709 RGB display light → inverse BT.1886 EOTF`，输出 SDR BT.709 非线性信号。

Method B 的规范章节描述了曲线形状、断点和 75% HLG → 86% SDR signal 的**示例结果**，但没有给出该 Method B 示例曲线的显式参数方程/完整曲线系数。不得把 Method C §6 的式 (5) 或其 `k1..k4` 参数拿来冒充 Method B。Method C 是另一方法，输入系统与参数也不同。BT.2446 对 Method B gamut reduction 同样未给出本项目可直接照抄的一套完整实现/参数，所以它需要独立选择和向量。

因此当前可执行验证边界止于 HLG EOTF/OOTF 显示光与 reference anchors。要建立完整 SDR expected，需另定并标出 Method B tone curve 可执行版本、BT.709 gamut reduction 算法、BT.1886 黑位/编码条件，随后再计算 XYZ/Yu'v' 和 SDR RGB 输出。未确定前，只把“78% knee、75% HLG 对应示例约 86% SDR、输出目标 BT.709”记录为来源锚点，不设精确数值回归阈值。

## 执行记录（2026-11-29）

命令：`python -B tools/verify_hlg_display_eotf.py`

```text
hlg_display_eotf_vectors: count=6, passed=6, failed=0
gamma_profiles: count=2, passed=2, failed=0
max_abs_error=0
range_policy_check: superwhite_preserved
```

JSON 解析和 `git diff --check` 通过。核对器用 Python `math` 独立计算；expected 数值由另一份 JavaScript 双精度计算静态录入。数值只验证所述公式，不验证相机实际 HDMI 信号、屏幕显示或最终 SDR 外观。

## 一手来源

- [ITU-R BT.2100-3，Table 5 与 Notes 5c–5i](https://www.itu.int/dms_pubrec/itu-r/rec/bt/R-REC-BT.2100-3-202502-I%21%21PDF-E.pdf)：HLG OETF、OOTF、EOTF 与 HLG 系统 gamma。
- [ITU-R BT.2446-1，§5.2.1–§5.2.5](https://www.itu.int/dms_pub/itu-r/opb/rep/R-REP-BT.2446-1-2021-PDF-E.pdf)：Method B 的显示光输入、Yu'v' 亮度映射、BT.709 色彩体积缩减与 SDR 输出顺序。
