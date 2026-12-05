# P7-UI-S9-GRADE-PREVIEW 本地图片调色预览

状态：ready_to_try（作者实现、中文界面与自测完成；独立 review/QA 待执行；未推送）

- 用户/问题与可观察目标：工作台已有调色参数与 `grade_state.v0` CPU 调色链，但界面没有画面；本任务在 C2 区加载一张静态图片，按当前 grade_state 显示 raw / graded，并可导出全分辨率 graded PNG。不接 OBS、不采集设备、不启动相机。
- 范围与非目标：QImage 加载与缩放、NumPy 向量化快路径（与 `yx_cwb_s2.apply.apply_grade_state` 等价）、debounce 渲染、raw/graded 与全局 `preview_mode` 同步、导出 PNG。非目标为 OBS 实时画面/GPU 纹理、LUT 文件导入、视频/相机采集、色彩语义确认、P2/P4/P7 Gate。
- 风险G0/G1/G2及理由：G1。纯本地 CPU 预览，不改渲染管线、协议、持久化或 OBS；不采集、不写设备。
- 授权依据：用户 2026-12-05 明确选择“本地图片实时预览”作为调色能力的第一层。
- BA/交互/接口设计与异常、状态owner：C2 区“Load image… / Export graded PNG… / raw|graded”；滑杆变更后 60 ms debounce 渲染；没有图像或保存失败时状态栏显示错误，不崩溃；grade 状态仍由 bridge/S2 拥有，预览只读。
- 冻结契约/兼容/数据/回退影响：不改 `contracts/`、不改 grade_state schema；新增 `numpy==2.2.6` 到 `requirements-ui.txt`（仅 UI/预览依赖）；删除 C2 控件与两个新模块即可回退。
- AC-01：加载 PNG/JPEG 后 raw 显示原图；graded 与权威 `apply_grade_state` 等价（随机状态对比 `atol=1e-9`）。
- AC-02：曝光、白平衡、对比、饱和、CDL 饱和、LUT 开关改动后，预览在 debounce 后更新；本机 720 px 预览单次 ≤100 ms。
- AC-03：导出 graded PNG 为源图全分辨率；无图像或保存失败有明确错误。
- AC-04：不接 OBS/不采集设备；全量 product tests 与 portable 通过；预览/导出不含敏感数据或外部上传。`r`n- AC-05：界面中文（标题、阶段、控件、按钮、状态与错误），深色主题，技术诊断区默认隐藏；「显示调试」可展开。`r`n- AC-06：调色板块覆盖 grade_state.v0 全部可编辑字段：一级、CDL（slope/offset/power 各 RGB + 饱和）、输入（黑位/白位/伽马/增益）、输出（黑位/白位/软限幅）、LUT；中文分页。`r`n- AC-07：三路色轮（Lift/Gamma/Gain）映射到 CDL offset/power/slope，带亮度滑杆；双击色轮复位。`r`n- AC-08：示波器可在直方图/波形/矢量间切换并随画面刷新；分屏对比左原图右调色；导出始终为完整调色图。`r`n- AC-23：产品内推送 LUT 到 OBS：`yx_cwb_ui.obs_push`（obs-websocket v5，含鉴权、输入/滤镜枚举、`SetSourceFilterSettings`）；实机 OBS 30.0.0 上场景初始 LUT 路径为空，由产品推送后截图与预览对比 max 2/255、mean 0.33/255、>2 像素 0；假连接测试 7 项。`r`n- AC-22：OBS GPU LUT 实机验证（2026-12-05 负责人明确授权）：便携 OBS 30.0.0 + obs-websocket 5.3.3，图片源挂 OBS 内置 `clut_filter` 加载 65³ `.cube`；截图与 NumPy 预览对比 max 2/255、mean 0.33/255、>2 像素 0；工具 `tools/run_obs_lut_gpu_case.py`，证据 `docs/engineering/evidence/P7-UI-S9-obs-lut-gpu.json`（截图/期望图/源图/状态）。说明：验证的是 OBS 内置 GPU LUT 滤镜，不是自研 OBS 插件。`r`n- AC-21：`grade_state.v3`：二级层新增局部色相偏移（-180..180°），S2/NumPy 等价比对；v2→v3 升级补 0°；界面二级页签新增“局部色相偏移”。`r`n- AC-20：示波器新增 RGB 波形与伪色；“按住看原图”按钮临时显示原图、松开回调色。`r`n- AC-19：曲线改为单调三次（Fritsch-Carlson）插值：控制点精确、段内不过冲、平坦段保持平坦；S2/NumPy/编辑器画线共用同一数学，随机像素 1e-12 等价；修复 v2 在 NumPy 路径漏应用曲线的问题。`r`n- AC-18：HLG 输入：按 Method B 基线（291 cd/m²、gamma 1.03、锚点曲线到 100 cd/m²、BT.1886 2.4、709 gamut map）转 SDR；与仓库参考管线逐点一致（1e-12），纯 Python/NumPy 等价。`r`n- AC-17：二级多层管理：层选择（最多 4 层）、新增/删除、吸管与窗口框选作用于当前层、mask 视图叠加所有启用层。`r`n- AC-16：Power Window 可在预览画面直接拖矩形框选，松手写入二级层窗口（自动启用）；框选时显示黄色矩形。`r`n- AC-15：二级调色界面：二级页签（启用、限定器、Power Window、局部曝光/饱和）、预览吸管取样写入色相/饱和/亮度区间、mask 红色叠加视图。`r`n- AC-14：`grade_state.v2` 二级调色：限定器（色相中心/宽度、饱和度区间、亮度区间、软度）、矩形 Power Window（左右上下 + 羽化）、局部曝光/饱和；管线顺序 CDL → 二级 → LUT → 输出；纯 Python 与 NumPy 等价；v1→v2 升级保留空二级列表。`r`n- AC-13：输入 profile：未确认 / Rec.709 SDR / S-Log2（S-Gamut）/ S-Log3（S-Gamut3.Cine）/ S-Cinetone（相机 look）；S-Log3 用 Sony 公开曲线 + 公开原色矩阵 + BT.709 OETF 转到显示域，S-Cinetone 旁路不伪造逆变换，HLG 明确不提供直到参考条件固定。`r`n- AC-12：撤销/重做（状态历史栈，Ctrl+Z / Ctrl+Shift+Z，按钮同步）与预设保存/载入（grade_state JSON，载入时校验/升级）。`r`n- AC-11：界面接入 v1：曲线页签（主/R/G/B 可拖控制点、双击加点、右键删点）、`.cube` 导入写入 LUT 引用（name/sha256/size）并按真实 LUT 渲染、`.cube` 导出、bridge 默认 v1。`r`n- AC-10：`grade_state.v1` 落地：主/RGB 曲线、`.cube` LUT 引用（name/sha256/size）、真实 LUT 采样、v0→v1 升级函数；v0 保留给历史证据与旧备份。S2 参考链与 NumPy 快路径都有 v1 等价测试。`r`n- AC-09：把当前调色链烘焙为 3D LUT（17/33/65），提供标准 `.cube` 导出（蓝最慢、红最快）；烘焙近似误差有测试边界。CPU 预览仍走精确链：实测 720p 直接渲染约 71 ms，LUT 采样约 108 ms，LUT 路径留给 OBS GPU 单次采样。
- 依赖与待拍板项：LUT 仍是现有占位 look，不是文件加载；真实 OBS GPU 输出与本地 CPU 参考可能有差异，需后续 GPU 任务对齐。
- 分支/Issue/PR：`codex/p7-ui-s9-grade-preview`；Issue 待建（需授权）；PR 待建。
- 作者测试与原始输出：定向 `test_grade_render.py` 8 OK、`test_grade_lut.py` 6 OK、`test_ui_grade_preview.py` 13 OK、`test_ui_color_scopes.py` 7 OK、`test_ui_grade.py` 8 OK、`test_s2_grade_state_v1.py` 14 OK、`test_ui_curve_lut.py` 7 OK；全量 `python -B -m unittest discover -s product/tests -p "test_*.py"` → 477 OK。LUT 基准：33³ 烘焙约 7.7 ms、65³ 约 75.6 ms；720p 直接链约 70.7 ms，LUT 采样约 107.5 ms（CPU 不更快，故预览保持直接链）（2 项既有 DXGI skip）；`python -B tools/ci/run_checks.py --suite portable` → pass。性能：720 px 预览约 70 ms/次；3840×2160 导出约 2.2 s。
- 独立review记录/版本/结论：pending。
- QA记录/版本/结论：pending。
- 合并/发布授权：pending；不构成 OBS 运行、P2 Gate 关闭、`isolation_pass` 或客户安装。
- 未验证项与交接：视频、相机/OBS 实时画面、GPU 纹理、3D LUT 文件、外观评审、跨机器性能。
