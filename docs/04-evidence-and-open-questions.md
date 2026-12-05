# 证据边界与待验证项

## 证据等级

- **用户已确认**：产品范围、权限或现场决定；不得扩展出用户未确认的实现细节。
- **标准/厂商文档**：只能证明文档所述的格式、公式、菜单或 API 能力；标明版本、条件和适用范围。
- **静态分析/观察**：说明观察对象和版本；推断要单独标注。
- **合成数值验证**：记录输入向量、公式版本、命令、原始输出、误差和阶段终点。
- **真实链路验证**：记录相机型号/固件/菜单、HDMI 模式、采集卡型号/固件/SDK、USB 路径、OBS 版本/源格式、信号范围、测试素材和结果。
- **原型建议**：用于设计比较，不是最终算法或产品外观批准。
- **未知/待测**：不以机型名称、PP 槽位、设备宣传页或经验设置补齐未知信号字段。

支持等级应从“已登记”逐步升级到“菜单已核对、信号已测、reference 已核验、完整链路已验证、现场支持”；证据条件不满足时保持受限或未知。

## 已有数值证据及边界

- Y′CbCr range、BT.2020 NCL 矩阵和 HLG inverse OETF 已在独立 CPU reference 中串联核对：6/6 合成向量通过，最大绝对误差 0。
- 覆盖 Full/Narrow 的数字输入和数学阶段；终点为 BT.2020 场景线性 RGB。
- D65 下 BT.709、Sony S-Gamut3 和 S-Gamut3.Cine 到 BT.2020 的 NPM 转换矩阵已按官方 chromaticity 重算；9/9 固定 RGB 向量与 4/4 矩阵核对通过，最大绝对误差约 `4.44e-16`。详细条件、输出和来源见 [工作域与原色转换契约](05-working-domain-and-primary-conversion.md)。
- BT.2100-3 HLG inverse OETF + OOTF 显示参考向量已核对：6 个信号在 `Lw=291 cd/m²` 下对 `γ=1.03` 与 `γ=0.994` 两组计算全部通过。Method B 文本中的约 78 cd/m² 锚点与 `γ=1.03` 的直接公式结果（74.0923 cd/m²）不相同，差异已记录，未强行调数值。详见 [HLG 显示 EOTF 与 Method B 契约](06-hlg-ootf-and-method-b.md)。
- BT.2446-1 Method B 的整体阶段顺序已核对，但报告未给该方法示例曲线的完整参数方程，因此项目候选必须继续明确标注原创 tone curve 与版本，不能声称是 ITU 唯一实现。
- 已建立明确标为项目自有的 `yx-method-b-anchor-profile-v0.1`：以双段 Hermite 命中 knee/reference-white/peak 锚点，以 BT.709 linear neutral-axis boundary desaturation 作色域基线，接零黑位 inverse BT.1886；6/6 合成向量通过，曲线 10,001 点单调性、3 个锚点和 2 个一阶连续接缝通过。它是比较基线，不把缺失的 ITU 参数伪装成规范值。
- 官方资料研究确认 BT.2446-1 未给出可唯一复建的 Method B forward 高光方程，BT.2407 也未指定唯一最佳 gamut mapping。当前已有 `gamut-hard/v0` 与保持 tone curve 不变的 Annex 5、`beta=0.2` `gamut-soft-a5/v0`；后者 13/13 固定向量、4 组 Bézier 接缝、12 个 effective-gamut 亮度平面和 2,000 个固定种子随机输入通过。详见 [Method B 亮度与色域研究](07-method-b-tone-and-gamut-research.md)及 [`gamut-soft-a5/v0` 对照](09-method-b-gamut-soft-a5-v0.md)。
- **SDR limited 8-bit RGB 打包 reference（`P2-REF-SDR-QUANT-LIMITED-01`）**：在 Method B anchor 浮点 `sdr_signal` 之后，合成 CPU 阶段 `sdr-output-quant-limited/v0.1` 用 `code=round(16+signal×219)` 夹 `[16,235]`（studio/legal RGB，非 Y′CbCr）；超范围 clip+`clipped_flag`；unpack 往返码值误差 ≤1。14/14 固定向量 + 220 个边界码通过 `tools/verify_sdr_output_quant_limited.py`。这是传输码值 reference，**不**关闭 P2 Gate、**不**证明平台编码或 OBS limited 输出链路。
- **SDR BT.709 limited 8-bit Y′CbCr 打包 reference（`P2-REF-SDR-YCBCR-LIMITED-01`）**：在同一 `sdr_signal`（full-range inverse-BT.1886 R′G′B′）之后，合成 CPU 阶段 `sdr-output-ycbcr-limited/v0.1` 用 BT.709 系数矩阵得 Y′/Cb/Cr，再 `Y=round(16+Y′×219)` 夹 `[16,235]`、`Cb/Cr=round(128+(offset−0.5)×224)` 夹 `[16,240]`；矩阵遵循 BT.709/BT.601 数字 Y′CbCr 惯例，输入域与 rounding/clip 语义见 JSON `project_owned`。16/16 固定向量 + 220 luma + 225 chroma 边界往返通过 `tools/verify_sdr_ycbcr_limited.py`。**不是** OBS 编码器实测、**不是**平台推流交付证明、**不**关闭 P2 Gate。
- **彩色 HLG super-white 策略（`P2-REF-COLOR-SUPERWHITE-01`）**：Method B tone map 之后，合成 CPU 阶段 `color-superwhite/v0` 规定：中性等亮 `HLG>1` 仍走 `gamut-hard/v0` 峰值→白；彩色且任一通道 `>1` 时沿 **tone-mapped Y** 中性轴去饱和至 BT.709 cube（映射亮度触顶则收成白），并记录 `chroma_reduced`；非有限/负 HLG 拒绝。6/6 固定向量 + 1 条非法输入拒绝通过 `tools/verify_color_superwhite.py`。**不是** ITU 规范值、**不是**外观审定 Gate、**不**声称 HLG 硬件采集、**不**关闭 P2 Gate。
- **S-Log3 → scene-linear 归一化（`P2-REF-SLOG3-NORMALIZE-01`）**：合成 CPU 阶段 `slog3-normalize/v0.1` 按 Sony Technical Summary 附录公开公式，将 **归一化 full-range S-Log3 code**（0–1，等价 10-bit/1023）逐通道解码为 scene-linear reflection；`>1` code **clip+`clipped_flag`**（项目策略，非 Sony 原文）；解码后线性超范围不 clamp；可选串联既有 S-Gamut3 / S-Gamut3.Cine→BT.2020 矩阵。11/11 固定向量 + 1 条非法输入向量（非有限另由单元测试覆盖）+ 2 个公开锚点通过 `tools/verify_slog3_normalize.py`。**不是** HDMI/legal-range 标签证据、**不**声称相机/OBS 真链、**不**关闭 P2 Gate。
- **S-Log2 → scene-linear 归一化（`P2-REF-SLOG2-NORMALIZE-01`）**：合成 CPU 阶段 `slog2-normalize/v0.1` 按 Sony **S-Log2 Technical Paper V1.0** 公开 IRE 基转换（`Reflection = IRE_scene × 0.9`；CV→IRE 用 Black=64、WV=876）将 **归一化 full-range S-Log2 code** 逐通道解码为 scene-linear reflection；`>1` code **clip+`clipped_flag`**（项目策略）；解码后线性超范围不 clamp；可选串联同上矩阵。11/11 固定向量 + 1 条非法输入 + 4 个公开锚点（含 Sony 表格 CV 347/582）通过 `tools/verify_slog2_normalize.py`。**不是** HDMI/legal-range 证据、**不**声称相机/OBS 真链、**不**关闭 P2 Gate。
- **BT.709 OETF / 逆 OETF（`P2-REF-BT709-OETF-01`）**：合成 CPU 阶段 `bt709-oetf/v0.1` 按 **ITU-R BT.709-6** 公开分段 OETF（`L≥0.018` 走高幂支；逆 OETF 在 `V_cut=0.081` 处分支）与逐通道逆 OETF；`>1` 输入 **clip+`clipped_flag`**（项目 INFERENCE，非 ITU 原文）；逆 OETF 后线性超范围不 clamp；可选串联既有 BT.709-D65→BT.2020 矩阵。16/16 固定向量 + 1 条非法输入（非有限另由单元测试覆盖）+ 5 条往返向量通过 `tools/verify_bt709_oetf.py`。**不是** BT.1886 Method B 显示 EOTF、**不是** limited Y′CbCr、**不**声称 S-Cinetone 逆曲线（相机渲染 look，无公开逆 OETF）、**不**关闭 P2 Gate。
- **RGB 整数码范围展开（`P2-REF-RANGE-EXPAND-01`）**：合成 CPU **输入**阶段 `range-expand/v0.1` 将 8/10-bit **RGB 整数码**从显式 **full** 或 **narrow/partial/legal** 展开为归一化浮点；narrow 用 `black=16<<(bit_depth-8)`、`white=235<<scale`、`normalized=(code-black)/(219*scale)`，**不**在展开前 clamp，超白/低于黑保留在浮点并打 `below_nominal_black` / `above_nominal_white`。**不是** Y′CbCr 解码路径（该路径已有别处 reference）、**不是** `sdr-output-quant` / Y′CbCr **交付打包**、**不**关闭 P2 Gate。7/7 固定向量 + 3 条非法拒绝通过 `tools/verify_range_expand.py`。
- **S-Cinetone camera-rendered look 输入路径（`P2-REF-SCINETONE-LOOK-01`）**：合成 CPU 阶段 `scinetone-look/v0.1` 将 **显式 range-expand 之后**的归一化 RGB 浮点视为 **项目假定**的相机渲染 Rec.709-ish viewing look（Sony 帮助页描述 Gamma/Color Mode look，**无**采用的公开逆 OETF）；逐通道 **identity** 输出 `look_rgb`（`>1` **clip+`clipped_flag`**，项目 INFERENCE）；拒绝负值与非有限 → `invalid_scinetone_signal`；**不**做 scene-linear / Log / HLG 解码；**不**串联 BT.709-D65→BT.2020 工作域（`working_domain=not_applicable_no_published_inverse`）。4/4 固定向量 + 1 条非法输入（非有限另由单元测试覆盖）通过 `tools/verify_scinetone_look.py`。**不是** HDMI/legal 标签证据、**不**声称相机/OBS 真链、**不**关闭 P2 Gate；未来实测逆变换须新 policy id。
- **S-Cinetone 可执行 CPU 输入链（`P2-REF-SCINETONE-INPUT-CHAIN-01`）**：合成 CPU 编排策略 `scinetone-input-chain/v0.1`（`tools/scinetone_input_chain.py`、`tests/reference/scinetone-input-chain-v0.1.json`）将 **range-expand/v0.1** → **scinetone-look/v0.1** 串为一条可复现链；8-bit RGB 整数码 + 显式 full/narrow；传播 narrow 超范围标志与 look `clipped_flag`；终点为 **look RGB**，`scene_linear_decode=false`，**不**进入工作域。6/6 固定向量 + 1 条非法码拒绝通过 `tools/verify_scinetone_input_chain.py`。**不是**相机/HDMI/OBS 真链、**不**伪造 S-Cinetone 逆 OETF、**不**关闭 P2 Gate（闭合 P2 项 3 的 **一条** look 输入链 reference，非全项）。
- **合成 CPU stage trace 注册表（`P2-REF-STAGE-TRACE-01`）**：metadata 策略 `stage-trace/v0.1`（`tools/stage_trace.py`、`tests/reference/stage-trace-v0.1.json`）按 **有序** 列出仓库内已有合成 CPU 阶段（policy id、role、`in_domain`/`out_domain`、status）与 **诚实 applicability**：哪些 path 可串联（Rec.709/Log/HLG Method B/并列量化）、哪些 **不** 串联（S-Cinetone→工作域 scene-linear **禁止**；`sdr-output-quant-limited` 与 `sdr-output-ycbcr-limited` 在 `sdr_signal` 之后 **并列**、彼此非串链）。`tools/verify_stage_trace.py` 校验 JSON 完整性、声明边合法性与样本非法边拒绝。**不是**新颜色数学、**不是** OBS/相机/HDMI 硬件链、**不**关闭 P2 Gate。
- **参考白亮度锚点（`P2-REF-REFERENCE-WHITE-01`）**：合成 CPU 策略 `reference-white/v0.1`（`tools/reference_white.py`、`tests/reference/reference-white-v0.1.json`）登记 **项目自有** 的命名亮度锚：HLG 信号参考白 `0.75`（BT.2100 / BT.2446 Method B 示例惯例）；在既有 `yx-method-b-anchor-profile-v0.1` 的 `γ=1.03` 显示 EOTF 路径下，HLG `0.75` 的显示亮度 **重算** 为约 `74.09 cd/m²`（与 BT.2446 文稿「约 78」不同，已记录）；SDR 漫射白 `100 cd/m²` 与 full-range `sdr_signal=1.0`；Method B anchor pipeline 在 HLG 参考白处 **只读重算** `sdr_signal`（约 `0.86` 量级，非 ITU 规范唯一值）。含 `scale_scene_relative_to_reference_white` 与非法 reference 拒绝。5/5 固定向量 + 1 条非法拒绝通过 `tools/verify_reference_white.py`。**不是** ITU Method B 缺失参数的规范发明、**不是**硬件/OBS 链、**不**关闭 P2 Gate。
- **Alpha 通道策略（`P2-REF-ALPHA-POLICY-01`）**：合成 CPU 阶段 `alpha-policy/v0.1`（`tools/alpha_policy.py`、`tests/reference/alpha-policy-v0.1.json`）规定 RGB 颜色数学 **仅作用 RGB**；alpha 为 **正交直通**（`apply_color_stage_passthrough_alpha` 在 RGB 阶段后原样返回 alpha），除非某阶段 policy 明文另有说明。合法 alpha 为有限 `[0,1]` 浮点；`<0`/非有限 → `invalid_alpha`；`>1` **clip+`clipped_flag`**（项目 INFERENCE）。默认 **straight**（非预乘）；辅助 **premultiply** / **unpremultiply**（`alpha==0` 保留 rgb=0 并打 `zero_alpha`）。6/6 固定向量 + 1 条非法拒绝通过 `tools/verify_alpha_policy.py`。**不是**显示合成/over 混合、**不是** OBS 预乘纹理交付、**不**覆盖 Method B profile 内 RGB 链（见 [docs/08](08-method-b-anchor-profile-v0.1.md)）、**不**关闭 P2 Gate。
- **超范围策略注册表（`P2-REF-OUT-OF-RANGE-01` + `P2-REF-OUT-OF-RANGE-02`）**：合成 CPU metadata 策略 `out-of-range/v0.1`（`tools/out_of_range.py`、`tests/reference/out-of-range-v0.1.json`）按 **stage** 登记既有模块的 out-of-range / invalid 处理（`reject_non_finite` / `reject_negative` / `reject_invalid_mode` / `clip_gt1_flag` / `preserve_superrange_linear` / `preserve_narrow_excursion_flags` / `passthrough_alpha` 等）；`tools/verify_out_of_range.py` 对 probe 输入 **只调用** 既有 stage API（range-expand、BT.709、S-Log2/3、alpha、limited quant、color-superwhite、S-Cinetone look、**delivery-premultiply**、**display-over**），**不**发明新颜色数学。10 stage / 29 probe 通过（含交付预乘与显示 over 的 mode/alpha/RGB 拒绝与 `>1` clip）。**不是**全 stage 穷尽清单、**不是**硬件/OBS 链、**不**关闭 P2 Gate。
- **Rec.709 SDR 输入可执行 CPU 链（`P2-REF-REC709-INPUT-CHAIN-01`）**：合成 CPU 编排策略 `rec709-input-chain/v0.1`（`tools/rec709_input_chain.py`、`tests/reference/rec709-input-chain-v0.1.json`）将 **range-expand/v0.1** → **bt709-oetf/v0.1 逆** → **BT.709-D65 `to_working_matrix`** 串为一条可复现链；8/10-bit RGB 整数码 + 显式 full/narrow；传播 narrow 超范围标志与 OETF `clipped_flag`；**不**发明新 transfer 公式。5/5 固定向量 + 1 条非法码拒绝通过 `tools/verify_rec709_input_chain.py`。**不是**相机/HDMI/OBS 真链、**不**关闭 P2 Gate（闭合 P2 项 3 的 **一条** 输入链 reference，非全项）。
- **HLG Method B → limited RGB 可执行 CPU 链（`P2-REF-METHOD-B-SDR-CHAIN-01`）**：合成 CPU 编排策略 `method-b-sdr-chain/v0.1`（`tools/method_b_sdr_chain.py`、`tests/reference/method-b-sdr-chain-v0.1.json`）将 **HLG 归一化浮点 RGB** → **只读** `yx-method-b-anchor-profile-v0.1` anchor pipeline（`sdr_signal`）→ **sdr-output-quant-limited/v0.1** 8-bit studio/legal RGB 码；传播 quant `clipped_flag`；固定向量含 Method B anchor 6 锚点 + 1 条非法 HLG 拒绝；可选从同一 `sdr_signal` **并列**输出 `sdr-output-ycbcr-limited/v0.1`（非 RGB quant 之后串链）。6/6 向量 + 1 条非法 HLG 通过 `tools/verify_method_b_sdr_chain.py`。**不是** OBS 编码器、**不是**平台交付、**不**关闭 P2 Gate（闭合 P2 项 3/4 的 **一条** HLG→SDR limited RGB 输出链 reference，非全项）。
- **S-Log3 → 工作域可执行 CPU 输入链（`P2-REF-SLOG3-INPUT-CHAIN-01`）**：合成 CPU 编排策略 `slog3-input-chain/v0.1`（`tools/slog3_input_chain.py`、`tests/reference/slog3-input-chain-v0.1.json`）将 **归一化 full-range S-Log3 浮点码** → **slog3-normalize/v0.1** → **S-Gamut3-D65**（默认）或 **S-Gamut3.Cine-D65** `to_working_matrix`；传播 `clipped_flag`；起点为已归一化 S-Log3 浮点（**不**经 range-expand）；**不**发明新 transfer 公式。6/6 固定向量 + 1 条非法负值拒绝通过 `tools/verify_slog3_input_chain.py`。**不是**相机/HDMI/OBS 真链、**不**关闭 P2 Gate（闭合 P2 项 3 的 **一条** Log 输入链 reference，非全项）。
- **S-Log2 → 工作域可执行 CPU 输入链（`P2-REF-SLOG2-INPUT-CHAIN-01`）**：合成 CPU 编排策略 `slog2-input-chain/v0.1`（`tools/slog2_input_chain.py`、`tests/reference/slog2-input-chain-v0.1.json`）将 **归一化 full-range S-Log2 浮点码** → **slog2-normalize/v0.1** → **S-Gamut3-D65**（默认）或 **S-Gamut3.Cine-D65** `to_working_matrix`；传播 `clipped_flag`；起点为已归一化 S-Log2 浮点（**不**经 range-expand）；**不**发明新 transfer 公式。6/6 固定向量 + 1 条非法负值拒绝通过 `tools/verify_slog2_input_chain.py`。**不是**相机/HDMI/OBS 真链、**不**关闭 P2 Gate（闭合 P2 项 3 的 **一条** Log 输入链 reference，非全项）。
- **HLG Method B soft → limited RGB 可执行 CPU 链（`P2-REF-METHOD-B-SOFT-SDR-CHAIN-01`）**：合成 CPU 编排策略 `method-b-soft-sdr-chain/v0.1`（`tools/method_b_soft_sdr_chain.py`、`tests/reference/method-b-soft-sdr-chain-v0.1.json`）将 **HLG 归一化浮点 RGB** → **只读** `gamut-soft-a5/v0` pipeline（`sdr_signal`）→ **sdr-output-quant-limited/v0.1**；可选并列 Y′CbCr；7/7 向量 + 1 条非法 HLG 通过 `tools/verify_method_b_soft_sdr_chain.py`。**不是**外观审定 Gate、**不是** OBS/平台交付、**不**关闭 P2 Gate（闭合 P2 项 3/4 的 **一条** soft 输出链 reference，非全项）。
- **彩色 HLG super-white → limited RGB 可执行 CPU 链（`P2-REF-COLOR-SUPERWHITE-SDR-CHAIN-01`）**：合成 CPU 编排策略 `color-superwhite-sdr-chain/v0.1`（`tools/color_superwhite_sdr_chain.py`、`tests/reference/color-superwhite-sdr-chain-v0.1.json`）将 **HLG 归一化浮点 RGB** → **只读** `color-superwhite/v0`（`sdr_signal`）→ **sdr-output-quant-limited/v0.1**；传播 `policy_path`/`chroma_reduced` 与 quant `clipped_flag`；可选并列 Y′CbCr；6/6 向量 + 1 条非法 HLG 通过 `tools/verify_color_superwhite_sdr_chain.py`。**不是**外观审定 Gate、**不是** OBS/平台交付、**不**关闭 P2 Gate（闭合 P2 项 3/4 的 **一条** colored-superwhite 输出链 reference，非全项）。
- **交付预乘策略（`P2-REF-DELIVERY-PREMULTIPLY-01`）**：合成 CPU 策略 `delivery-premultiply/v0.1`（`tools/delivery_premultiply.py`、`tests/reference/delivery-premultiply-v0.1.json`）规定交付侧 RGBA **默认 straight**，可选 **premultiplied**（只调用 `alpha-policy/v0.1` 的 `premultiply_rgb` / `unpremultiply_rgb` / passthrough）；**limited RGB/Y′CbCr 打包仍不携带 alpha**；**不**做显示 over。6/6 向量 + 2 条非法拒绝通过 `tools/verify_delivery_premultiply.py`。**不是** OBS 纹理交付实测、**不是**显示合成 Gate、**不**关闭 P2 Gate（闭合 P2 项 2 的 **交付预乘** 约定）。
- **显示 over 合成（`P2-REF-DISPLAY-OVER-01`）**：合成 CPU 策略 `display-over/v0.1`（`tools/display_over.py`、`tests/reference/display-over-v0.1.json`）实现 Porter-Duff / CSS-compatible **src-over**；alpha 校验与 premul 助手只调 `alpha-policy/v0.1`；支持 straight / premultiplied 源，dst 按 straight。6/6 向量 + 3 条非法拒绝通过 `tools/verify_display_over.py`。**不是** OBS 纹理合成实测、**不是**外观 Gate、**不**关闭 P2 Gate（闭合 P2 项 2 的 **显示 over** 合成约定）。
- **HLG Method B hard/soft 数值差可执行比较（`P2-REF-METHOD-B-HARD-SOFT-DELTA-01`）**：合成 CPU 编排策略 `method-b-hard-soft-delta/v0.1`（`tools/method_b_hard_soft_delta.py`、`tests/reference/method-b-hard-soft-delta-v0.1.json`）对同一 **HLG 归一化浮点 RGB** 并行跑 **只读** Method B hard anchor 与 `gamut-soft-a5/v0`，记录 linear / `sdr_signal` 最大绝对差与 tone-mapped luma 匹配；可选并列 limited RGB 码差（`comparison_pack_not_serial_delivery`）。7/7 向量 + 1 条非法 HLG 通过 `tools/verify_method_b_hard_soft_delta.py`。**不是**外观审定 Gate、**不是** OBS/平台交付、**不**关闭 P2 Gate（仅闭合 hard/soft **数值差** 可复现比较，非项 5 外观）。
- 尚未完成 hard/soft 候选的授权素材外观审定，也未覆盖 GPU、连续帧稳定性或真实相机采集链（量化 reference 已覆盖 CPU limited RGB 与 BT.709 limited Y′CbCr 打包，不含抖动/GPU/OBS 编码实测）。
- 已生成 3 类、每类 A/B 两张的项目原创合成审定图，并建立盲测 key、评分表和 4 个原始输入素材槽位。用户自述为本人 OBS 录像的 SDR 人物/舞台参考已仅在 Git 忽略目录导入；合成图和已处理 SDR 参考均不能单独关闭 HLG hard/soft 外观 Gate。
- 合成审定图仍把彩色 HLG 输入限制在 `[0,1]`（另保留中性 `1.1` super-white），以免在未扩展 asset 生成器前混用旧假设；`color-superwhite/v0` 已定义 colored super-white 的 CPU reference，但**未**据此关闭外观 Gate，也**未**把 colored super-white 纳入当前合成套件默认输入域。
- 已盘点 7 段用户在 OBS 中录制的本机素材，其中四段可覆盖单人肤色/暗部、多人舞台、不同服装、LED 与强蓝光现场条件；但所有文件均是 8-bit limited BT.709 OBS 输出，只能作为 SDR 现场场景样本，不能重新解释为 HLG 输入或用于关闭 hard/soft HLG 映射 Gate。
- 已从三段干净录像固定 10 个代表时间点并生成 Git 忽略的私有 SDR 现场场景验证板；一段带分屏/色彩图的 4K 技术合成录像已排除。固定帧用于检查中性起点、调整余量和伪影风险，不定义统一人物肤色；最终人物观感由调试老师结合现场决定。
- **案例机 OBS-only SDR 证据（2026-12-05，`P2-CASE-SDR-NEUTRAL-01`）**：本机 portable OBS 30 + 有文档的合成 SDR Rec.709 GPU 源（`fixture_id=p2-case-sdr-neutral-01-v0`），经产品桥确认信号、中性 `rec709_sdr` `grade_state` 运行时提交与 pipe/scene 读回；设备摸底当日 **无** Magewell/相机 PnP 匹配。摘要旗标 `sdr_obs_case_evidence=true`，`p2_gate=false`，`hlg_log_hardware=false`。这证明案例机上 OBS+产品 SDR 中性起点写读路径，**不**关闭 P2 Gate、**不**证明 Sony→Magewell→OBS 或 HLG/Log 硬件。

## P2 必须关闭的项目

1. 选定线性工作域原色与白点，说明这只是计算域还是最终显示外观；定义各输入色域到工作域的矩阵和反变换。
2. 明确 HLG OETF/OOTF、S-Log2/3 归一化、Rec.709/S-Cinetone 输入路径、参考白、范围转换、stage trace 和超范围策略（**alpha** 见 `alpha-policy/v0.1`；**交付预乘** 见 `delivery-premultiply/v0.1`，只编排 alpha-policy 助手、limited 打包仍无 alpha、非 OBS；**显示 over** 见 `display-over/v0.1`，Porter-Duff src-over、非 OBS 纹理合成；**跨 stage 超范围注册表** 见 `out-of-range/v0.1`，合成 CPU probe only、已交叉核对交付预乘/显示 over 边界、仍非全 stage 穷尽、非硬件）。
3. 将各数学阶段串成可复现的 CPU double reference，固定 expected 来源、端点/断点测试和误差门槛。
4. 将线性工作域处理连接到 SDR Rec.709 输出；完成高光映射、色域映射、量化/范围输出的契约与验证。
5. 对 BT.2446 Method B/C 使用公开规范和明确参考条件建立对照，取得可授权素材上的外观评估；原型基线不能代替用户对最终外观的确认。
6. 保持合成 reference 与真实设备证据分开。实际相机→HDMI→Magewell→OBS 的 transfer、primaries、matrix、range、bit depth 与处理位置需按设备组合记录。

## 设备与系统待验证

- Magewell USB Capture HDMI 4K Pro 的 YUY2/XRGB、8/10-bit、4K60 模式和主板 USB 接口带宽/CPU/GPU负载。
- HLG、S-Log2、S-Log3 经过相机 HDMI、采集卡和 OBS 后的实际信号，不假设卡会自动转 SDR 或保留 HDR 元数据。
- MWCapture SDK 获取 10-bit 帧与 HDMI InfoFrame 的能力及其与普通 OBS UVC/DirectShow 路径边界。
- Sony Camera Remote SDK 各目标型号、固件和属性的读写能力；控制 SDK 不代表视频链路验证。
- 直播伴侣/平台接收 1080p60 SDR Rec.709 的输入范围、二次变换和最终输出；开播测试仍暂缓。

## 状态与权限边界

- 人物观感由调试老师结合现场决定，不设跨直播间固定肤色；系统只提供中性起点和现场调整能力。
- 输入解释默认 `unconfirmed`，未知时技术转换旁路；不根据相机型号静默猜 HLG/Log。
- OBS 侧最后有效实时状态在调色台关闭、断线和重连期间保持，连接行为不得改变直播画面。
- 客户仅拥有交付备份与受限恢复权限；完整调节、输入解释和现场确认属于调试团队。
- 上述规则已有 [机器契约](../contracts/neutral-start-field-control-v0.json)，但尚未经过 OBS 运行时、崩溃恢复或并发连接验证。

## 来源归档

原始来源与历史分析继续保存在本机 OBS 调色知识库中，目录为 `D:\Users\Administrator\Documents\yx-color-knowledge-base`。本仓库只收录新项目的规划基线，不复制旧项目实现或大批重复素材。新增结论需要将来源、状态和验证边界写入相应文档。
