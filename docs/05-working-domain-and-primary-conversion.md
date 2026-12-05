# P2 工作域与线性原色转换契约

状态：原型计算契约草案；依据已批准的 ADR 0006 候选收敛到线性 BT.2020/D65，用于独立 CPU reference 验证。它不是最终画面外观或产品算法批准。

## 本轮决定范围

- 原型工作域采用 scene-linear BT.2020 primaries、D65 white、浮点 RGB。选择依据是此前端到端合成 reference 已输出 BT.2020 scene-linear RGB，且 BT.2020、BT.709 与 Sony S-Gamut3/S-Gamut3.Cine 均使用 D65；本段转换不需要白点适应。
- 这只是共同计算坐标，不是 HDR 输出承诺，也不意味着所有相机信号已恢复为 scene-referred 光量。输入 transfer 解码和 HLG OOTF 等阶段需各自定义。
- ACEScg/AP1 仅保留为可比较候选，不因旧项目用过它就默认继承。AP1 白点为 ACES white (0.32168, 0.33767)，与 D65 不同；切换候选会引入 chromatic adaptation 和不同工作域语义，需单独契约与向量。
- 首版 SDR Rec.709 输出仍需后续独立定义 tone mapping、gamut mapping、显示编码和量化；本契约不把宽色域线性 RGB 直接裁切为 Rec.709。

## 输入色度与矩阵

色度采用 CIE 1931 xy。BT.2020、BT.709 坐标来自 ITU-R 建议；Sony 坐标来自 Sony Technical Summary。数值和固定矩阵保存在 [向量文件](../tests/reference/working-domain-vectors.json)。

矩阵建立方式（SMPTE RP 177 的 RGB-to-XYZ normalized primary matrix 思路）：对每个 primary `(x,y)` 建列向量 `(x/y, 1, (1-x-y)/y)`；由三原色列组成未缩放矩阵 `P`。由白点 `(xw,yw)` 构成 `W=(xw/yw, 1, (1-xw-yw)/yw)`，求 `S=P⁻¹W`，将 P 的三列分别乘以对应尺度，得到 RGB→XYZ 矩阵 `NPM`。反向矩阵为 `NPM⁻¹`。

源线性 RGB 转到本工作域：

```text
RGB_BT2020 = inverse(NPM_BT2020_D65) × NPM_source_D65 × RGB_source
```

同为 D65 的输入使用恒等白点变换。向量按 RGB 排列，矩阵以 row-major 记录并左乘列向量。转换作用于已解码到线性域的 RGB；不得将其用于 Y′CbCr 或非线性 R′G′B′。

## 数值与边界策略

- 原色转换阶段不得 clamp。负值和大于 1 的数值是矩阵转换可能产生的合法中间结果；转换结果需原样传递并保留越界诊断信息。
- 不在本阶段做 tone mapping、gamut mapping、白点创意偏移或通道裁切。
- 公式输入中的 NaN/Infinity 应拒绝；后续输入契约需为该错误状态定义稳定表现。
- 矩阵固定向量采用 double 精度。当前 checker 的数值比较限为 `1e-12`，只用于此 reference 的回归，不构成 GPU 或真实链路阈值。

## 验证与未覆盖内容

执行：

```powershell
python -B tools/verify_working_domain.py
```

验证器独立从 chromaticity 计算 NPM 和转换矩阵，再对比文件内固定矩阵与 RGB vectors。它还检查 RGB 基向量、D65 中性轴、BT.2020 恒等变换和线性往返。Expected 矩阵先由单独的 JavaScript 双精度矩阵推导脚本计算并静态录入；Python verifier 不生成或改写 expected。

S-Log3 曲线解码见项目阶段 `slog3-normalize/v0.1`（`tools/slog3_normalize.py`、`tests/reference/slog3-normalize-v0.1.json`）：输入为 Sony Technical Summary 附录定义的 normalized full-range code，输出为逐通道 scene-linear reflection。S-Log2 曲线解码见并列阶段 `slog2-normalize/v0.1`（`tools/slog2_normalize.py`、`tests/reference/slog2-normalize-v0.1.json`）：输入为 Sony S-Log2 Technical Paper V1.0 映射下的 normalized full-range code（经 published CV→IRE），输出同为 scene-linear reflection。整数 RGB **输入**范围展开见并列阶段 `range-expand/v0.1`（`tools/range_expand.py`、`tests/reference/range-expand-v0.1.json`）：8/10-bit **RGB 码**从 full 或 narrow/partial/legal 展开为归一化浮点，narrow 超范围不 clamp（**非** Y′CbCr 解码、**非** limited 交付打包）。Rec.709 传输见并列阶段 `bt709-oetf/v0.1`（`tools/bt709_oetf.py`、`tests/reference/bt709-oetf-v0.1.json`）：按 ITU-R BT.709-6 公开 OETF/逆 OETF 在 scene-linear 与 nonlinear signal 间逐通道转换（**非** BT.1886 显示 EOTF、**非** limited Y′CbCr）。典型串联顺序为 **range-expand → bt709-oetf 逆（或 S-Log normalize）→ 原色矩阵**；并列可执行 Rec.709 SDR 输入链 `rec709-input-chain/v0.1`（`tools/rec709_input_chain.py`、`tests/reference/rec709-input-chain-v0.1.json`）只编排上述三阶段 API；验证 `python -B tools/verify_rec709_input_chain.py`（合成 CPU、非 HDMI/OBS、不关闭 P2 Gate）。并列可执行 S-Log3 输入链 `slog3-input-chain/v0.1`（`tools/slog3_input_chain.py`、`tests/reference/slog3-input-chain-v0.1.json`）从归一化 S-Log3 浮点编排 `slog3-normalize` 与 S-Gamut3/S-Gamut3.Cine→工作域矩阵；验证 `python -B tools/verify_slog3_input_chain.py`（合成 CPU、非相机/HDMI/OBS、不关闭 P2 Gate）。并列可执行 S-Log2 输入链 `slog2-input-chain/v0.1`（`tools/slog2_input_chain.py`、`tests/reference/slog2-input-chain-v0.1.json`）从归一化 S-Log2 浮点编排 `slog2-normalize` 与同上矩阵；验证 `python -B tools/verify_slog2_input_chain.py`（合成 CPU、非相机/HDMI/OBS、不关闭 P2 Gate）。其余各 stage verifier 仍不自动串联 encode/量化阶段。上述线性 Rec.709 RGB 可与上文 BT.709-D65 `to_working_matrix` 串联转入 BT.2020 工作域。**S-Cinetone** 为相机渲染 look，公开资料无逆 OETF。并列输入阶段 `scinetone-look/v0.1`（`tools/scinetone_look.py`、`tests/reference/scinetone-look-v0.1.json`）在 range-expand 之后对 look RGB 做 **identity** 校验与可选 superwhite clip（`transfer=CAMERA_RENDERED_LOOK`，`scene_linear_decode=false`）；可执行编排链 `scinetone-input-chain/v0.1`（`tools/scinetone_input_chain.py`、`tests/reference/scinetone-input-chain-v0.1.json`；验证 `python -B tools/verify_scinetone_input_chain.py`）将 range-expand→scinetone-look 串为 look 终点链，**不**进入工作域；**不**套用 `bt709-oetf/v0.1` 逆 OETF，**不**将 look RGB 当作 scene-linear 接 `to_working_matrix`（`working_domain=not_applicable_no_published_inverse`）。HDMI/legal 标签与真机采集不在这些 reference 范围。

合成 CPU **阶段串联 applicability**（metadata，非执行器）见并列注册表 `stage-trace/v0.1`：`tests/reference/stage-trace-v0.1.json`；验证 `python -B tools/verify_stage_trace.py`。典型 Rec.709/Log 输入 path 在 JSON `paths` 中列出；S-Cinetone look path **不**接 `working_domain_primary`；HLG Method B anchor path 在 `hlg_display_eotf` 与 `method_b_anchor` 之间登记 **参考白锚点** metadata 阶段 `reference-white/v0.1`（不单独执行像素变换）；Method B `sdr_signal` 之后 limited RGB 与 limited Y′CbCr 为 **parallel_outputs**。并列可执行 HLG→SDR limited RGB 链 `method-b-sdr-chain/v0.1`（`tools/method_b_sdr_chain.py`、`tests/reference/method-b-sdr-chain-v0.1.json`）只编排 anchor pipeline（只读）与 `sdr-output-quant-limited`；验证 `python -B tools/verify_method_b_sdr_chain.py`（合成 CPU、非 OBS 编码/非平台交付、不关闭 P2 Gate）。并列 soft 路径可执行链 `method-b-soft-sdr-chain/v0.1`（`tools/method_b_soft_sdr_chain.py`、`tests/reference/method-b-soft-sdr-chain-v0.1.json`）只编排 `gamut-soft-a5/v0`（只读）与 limited RGB 打包；验证 `python -B tools/verify_method_b_soft_sdr_chain.py`（合成 CPU、非外观 Gate/非 OBS、不关闭 P2 Gate）。并列 hard/soft **数值差** 比较 `method-b-hard-soft-delta/v0.1`（`tools/method_b_hard_soft_delta.py`、`tests/reference/method-b-hard-soft-delta-v0.1.json`）对同一 HLG 并行只读 hard anchor 与 soft-a5，记录 delta；验证 `python -B tools/verify_method_b_hard_soft_delta.py`（合成 CPU、非外观 Gate/非 OBS、不关闭 P2 Gate）。并列 colored-superwhite 可执行链 `color-superwhite-sdr-chain/v0.1`（`tools/color_superwhite_sdr_chain.py`、`tests/reference/color-superwhite-sdr-chain-v0.1.json`）只编排 `color-superwhite/v0`（只读）与 limited RGB 打包；验证 `python -B tools/verify_color_superwhite_sdr_chain.py`（合成 CPU、非外观 Gate/非 OBS、不关闭 P2 Gate）。并列 **alpha** 策略 `alpha-policy/v0.1`（`tools/alpha_policy.py`、`tests/reference/alpha-policy-v0.1.json`）规定 RGB 颜色阶段不修改 alpha（正交直通），并提供 straight / premultiply / unpremultiply 辅助；**不是**显示合成。并列 **交付预乘** `delivery-premultiply/v0.1`（`tools/delivery_premultiply.py`、`tests/reference/delivery-premultiply-v0.1.json`）只编排上述助手准备交付 RGBA（默认 straight）；limited 打包仍无 alpha；验证 `python -B tools/verify_delivery_premultiply.py`（非显示 over/非 OBS、不关闭 P2 Gate）。并列 **显示 over** `display-over/v0.1`（`tools/display_over.py`、`tests/reference/display-over-v0.1.json`）为 Porter-Duff src-over（alpha-policy 校验/premul）；验证 `python -B tools/verify_display_over.py`（合成 CPU、非 OBS 纹理合成、不关闭 P2 Gate）。跨 stage **超范围** 行为登记见 `out-of-range/v0.1`（`tools/out_of_range.py`、`tests/reference/out-of-range-v0.1.json`）；验证 `python -B tools/verify_out_of_range.py`（probe 既有 stage API，含 delivery-premultiply / display-over 的 mode/alpha/RGB 边界；非全 stage 穷尽、非新数学、非硬件）。各数值 verifier 仍不自动端到端串联。命名亮度锚与 scene-relative 缩放见 `reference-white/v0.1`：`python -B tools/verify_reference_white.py`。

这组数值验证不能证明相机到采集卡到 OBS 的信号标签、HLG OOTF、S-Log 硬件链路的 range/元数据、色彩外观、肤色效果、4K60 性能或最终 SDR 输出。P2 仍未关闭。外部坐标来源只用于标准参数，不代表设备型号支持已认证。

## 一手来源

- [ITU-R BT.2020-2，Table 3 System colorimetry](https://www.itu.int/dms_pubrec/itu-r/rec/bt/R-REC-BT.2020-2-201510-I%21%21PDF-E.pdf)：BT.2020 primaries 与 D65。
- [ITU-R BT.709-6](https://www.itu.int/dms_pubrec/itu-r/rec/bt/R-REC-BT.709-6-201506-I%21%21PDF-E.pdf)：BT.709 primaries 与 D65。
- [Sony Technical Summary: Color Primaries and conversion matrix](https://www.sony.jp/ls-camera/knowledge/pdf/TechnicalSummary_for_S-Gamut3Cine_S-Gamut3_S-Log3_V1_00.pdf)：S-Gamut3 与 S-Gamut3.Cine primaries、D65。Sony 发布的负 y 蓝原色色度按原值保留。
- [ACEScg Specification](https://docs.acescentral.com/encodings/acescg/)：AP1 primaries 和 ACES white；该白点等于 ACES2065-1 white。
- [SMPTE EG 432-1:2010](https://pub.smpte.org/pub/eg432-1/eg0432-1-2010.pdf)，Annex K：概述 RP 177 的 NPM 计算步骤；本契约按独立标量实现该通用计算方法，未复制第三方代码。

## 本轮执行记录（2026-11-29）

命令：`python -B tools/verify_working_domain.py`

```text
working_domain_vectors: count=9, passed=9, failed=0
matrix_checks: count=4, passed=4, failed=0
max_abs_error=4.4408920985006262e-16
max_error_case=matrix.S-Gamut3.Cine-D65
clamp_policy_check: negative_and_superrange_preserved
```

JSON 解析检查通过；`python -m py_compile tools/verify_working_domain.py` 通过；`git diff --check` 未报告空白错误。以上仅是本地数值 reference 验证。
