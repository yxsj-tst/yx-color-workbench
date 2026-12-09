# YX Color Workbench

一个从零定义的 OBS 直播调色工作台，先服务内部调试团队，再部署到客户设备。

**当前阶段：P7 进行中；S1–S6 + A1–A4 已合入；ADR 0008 已接受；UI-S1..S9 已合入（S9 即调色预览与 OBS LUT 工作流：PR #76 → `5b120a6`；后续 OBS 输入源列表与推送时自动建「应用 LUT」滤镜 PR #78 → `852e7d9`）；案例机 F01–F04 产品路径已合入（OBS 30；`isolation_pass` 仍 false；F05 仍 not_run）。** 负责人 2026-12-05 确认：当前不推进签名供应商选定/采购，也不做客户机安装；本机即案例机。下一优先是 P2 真机关单；案例机 Magewell 已取得不启动 OBS 的 DirectShow 活跃输入证据（接口协商 4K59.94 NV12 8-bit limited，窗口内观察到成对重复帧、上游源率未确认；相机型号/PP/InfoFrame/色彩解释仍未知）。F05（安装/升级/回滚）在无签名与客户安装授权前保持 not_run；未跑通 F01–F05 全套不得记 `isolation_pass`。F05 等仍是隔离原型证据，不是客户交付物。这里是新项目仓库，不是 `yx-grade` 或 `yx-grade-v2` 的续版。旧仓库和历史研究只作为可追溯的资料、经验和反例，不作为代码、契约、色彩算法或界面的默认基线。P2 真机未关。

## 已确认的产品边界

- 调色台由内部调试团队使用；客户设备提供本产品配置的备份与恢复能力。
- 第一版优先完成单机位现场服务闭环，同时为未来多机位保留扩展空间。
- 最低支持 OBS Studio 30.0，以最新稳定版作为兼容目标；当前隔离证据覆盖 30.0.0 / 33.0.3，正式支持清单在发布前复核。
- 产品围绕 OBS 直播调色流程，包括设备摸底、输入信号确认、调色、检查、保存、交付和恢复。
- 第一版的节目交付目标为 SDR Rec.709。HLG、S-Log2、S-Log3 等属于输入支持范围的规划问题，不代表 HDR 节目输出承诺。
- 开播画面测试目前暂缓。合成向量通过不等同于相机、采集卡、OBS 或平台链路已验证。

## 当前规划状态

- P0 产品范围：已确认。
- P1 现场流程：已完成流程级定义。
- P2 色彩契约：进行中（**Gate 未关**）。Y′CbCr→BT.2020 scene-linear、线性原色转换和 HLG display EOTF/OOTF 已有固定向量；hard baseline 6/6、Annex 5 soft-gamut 13/13 通过；另有 Sony 公开曲线合成 **S-Log3→scene-linear** 与 **S-Log2→scene-linear** reference（`verify_slog3_normalize.py`、`verify_slog2_normalize.py`，非相机/HDMI）；另有 **ITU-R BT.709-6 OETF/逆 OETF** 合成 CPU reference（`verify_bt709_oetf.py`，非 BT.1886 显示 EOTF、非 limited Y′CbCr）；另有 **RGB 整数码范围展开** 合成 CPU reference（`verify_range_expand.py`，输入 full/narrow 展开、非 Y′CbCr 解码、非 limited 交付打包）；另有 **S-Cinetone camera-rendered look** 合成 CPU **identity** 输入路径（`verify_scinetone_look.py`，`scinetone-look/v0.1`；无 scene-linear 逆、工作域串联 `not_applicable`；非 HDMI 标签证明）；另有可执行 **S-Cinetone 输入链** `scinetone-input-chain/v0.1`（`verify_scinetone_input_chain.py`：range-expand→look identity，终点非工作域）；**ITU BT.709 逆 OETF 不充当 S-Cinetone 逆曲线**，本仓库不伪造其 OETF/逆公式；Method B 浮点 `sdr_signal` 之后另有合成 **8-bit limited RGB** CPU reference（`verify_sdr_output_quant_limited.py`，非平台编码/Y′CbCr 输出）与并列 **BT.709 limited 8-bit Y′CbCr** CPU reference（`verify_sdr_ycbcr_limited.py`，非 OBS 编码/非平台交付），以及 **colored HLG super-white** 策略 `color-superwhite/v0`（`verify_color_superwhite.py`，非 ITU/非外观 Gate）；另有并列 **alpha 通道** 合成 CPU 策略 `alpha-policy/v0.1`（`verify_alpha_policy.py`；RGB 阶段正交直通、非显示合成）。匿名合成 A/B 套件已建立；另从用户 OBS SDR 录像固定了 10 帧私有现场场景验证板，用于检查中性起点、调整余量和伪影，不规定固定人物效果。案例机已记录一次 OBS 30 portable SDR 合成源中性 `rec709_sdr` 写读证据（`P2-CASE-SDR-NEUTRAL-01`；采集/相机当日缺席）。原始 HLG 输入和 Sony→Magewell→OBS 真机链路仍未关闭。
- P3 领域与状态模型：负责人已批准规划 Gate，四份 v0 领域契约冻结。P4 仍须验证 OBS 身份持久性、revision、原子事务、只读重连和输入变化检测。
- P4 技术原型：**2026-12-03 有条件通过**（[F06 签收](docs/95-f06-consolidated-signoff.md)）。F01–F04 范围内有条件通过；F05 为 W1b 有条件（正式 T2 未验证通过，失败事实保留）。不等于 P2 关闭或产品发布。
- P5：**2026-12-03 有条件通过**（路径 α；[docs/110](docs/110-p5-workbench-specification.md) §11；走查 [docs/114](docs/114-p5-walkthrough-results-2026-12-03.md)；F/备份→P6；无真实 OBS）。
- P6：**2026-12-03 通过**（[docs/116](docs/116-p6-engineering-and-delivery-specification.md) §11；[docs/117](docs/117-delivery-backup-format-v0.md) accepted）。
- P7：**2026-12-03 批准**（[docs/119](docs/119-p7-implementation-approval-pack.md) §7）。S1–S6 + A1–A4 已合入；ADR 0008 已接受；UI-S1..S7 已合入（PR #35 → `6dc113e`）；UI-S8 已合入（PR #37 → `4244885`）；UI-S9 已合入（PR #76 → `5b120a6`；v0–v16 调色、节点图、OBS LUT 推送、批量静帧与打包试用版；618 产品测试 + portable + 12 项 hosted CI 通过）；UI-S9 后续 OBS 输入源列表（`GetInputList`，不含场景/分组）与推送时自动建「应用 LUT」滤镜已合入（PR #78 → `852e7d9`；627 产品测试 + portable + hosted CI 通过）；案例机范围收口已合入（PR #39 → `6632fb2`；PR #40/#42 mark-merged）；F01 产品路径已合入（PR #41 → `fb28947`）；F02 断线/重连写门禁已合入（PR #43 → `dec2a59`）；F03 预览生命周期已合入（PR #45 → `034e9e6`）；F04 备份/恢复 B01–B06 已合入（PR #47 → `81135ee`；OBS 30 F01–F04 pass，F05 not_run，`isolation_pass` 仍 false）。

详见：

- [项目章程](docs/01-project-charter.md)
- [现场调试流程](docs/02-field-workflow.md)
- [规划 Gate](docs/03-planning-gates.md)
- [证据边界与待验证项](docs/04-evidence-and-open-questions.md)
- [工作域与原色转换契约（原型草案）](docs/05-working-domain-and-primary-conversion.md)
- [HLG 显示 EOTF 与 Method B 衔接契约](docs/06-hlg-ootf-and-method-b.md)
- [Method B 亮度曲线与 BT.2020→BT.709 色域研究](docs/07-method-b-tone-and-gamut-research.md)
- [Method B 锚点原型 profile v0.1](docs/08-method-b-anchor-profile-v0.1.md)
- [`gamut-soft-a5/v0` 对照候选](docs/09-method-b-gamut-soft-a5-v0.md)
- [Hard/Soft 外观审定协议](docs/10-appearance-review-protocol.md)
- [OBS 录像素材接收与适用边界](docs/11-obs-recording-intake.md)
- [SDR 现场场景验证板 v0](docs/12-sdr-field-scenario-board.md)
- [中性起点与现场调节权限契约 v0](docs/13-neutral-start-and-field-control-contract.md)
- [场次、机位、OBS 源与调色绑定契约 v0](docs/14-session-camera-source-binding-contract.md)
- [确认点、撤销与崩溃恢复契约 v0](docs/15-checkpoint-undo-and-crash-recovery-contract.md)
- [版本兼容与迁移契约 v0](docs/16-version-compatibility-and-migration-contract.md)
- [P3 跨契约 Gate 审定清单](docs/17-p3-cross-contract-gate-review.md)
- [P4 首个原型执行卡](docs/18-p4-first-prototype-plan.md)
- [P4 身份探针首轮记录（30.1.2 部分验证）](docs/19-p4-identity-probe-results.md)
- [OBS 30.0 与最新稳定版 SDK 核心对比](docs/21-obs-sdk-core-api-comparison.md)
- [P4 身份探针双端运行结果](docs/22-p4-identity-endpoint-results.md)
- [P4 测试滤镜身份与复制冲突双端结果](docs/23-p4-filter-identity-results.md)
- [P4 场景集合上下文调查与候选方案缺陷](docs/24-p4-collection-context-findings.md)
- [P4 真实前端插件：新建、保存、切换及重启双端结果](docs/25-p4-frontend-event-probe-results.md)
- [P4 原生改名、复制、导入双端结果与重复身份风险](docs/26-p4-collection-rename-duplicate-import-results.md)
- [P4 副本显式登记与实际 settings 写入门禁](docs/27-p4-explicit-context-registration-and-write-gate.md)
- [P4 登记中断恢复矩阵与退出清理待查项](docs/28-p4-registration-interruption-recovery-results.md)
- [OBS 退出残留：官方 GitHub Issue / PR 核对](docs/29-obs-exit-github-issue-research.md)
- [P4 中断方式对照与零线程子进程发现](docs/30-p4-exit-injection-comparison.md)
- [P4 退出中断与系统崩溃事件关联](docs/31-p4-exit-crash-event-correlation.md)
- [P4 隔离宿主调试器退出异常栈](docs/32-p4-debugger-exit-stack.md)
- [P4 自进程终止恢复矩阵双端复验](docs/33-p4-self-termination-recovery-matrix.md)
- [P4 隔离探针 DLL 实际覆盖失败复现](docs/34-p4-actual-dll-overwrite-result.md)
- [P4 探针 DLL 残留映像映射归属](docs/35-p4-dll-mapped-object-owners.md)
- [P4 残留对象的外部句柄持有者](docs/36-p4-residual-process-handle-owners.md)
- [P4 原路径 DLL 占用解除复核](docs/37-p4-dll-lock-release-confirmation.md)
- [P4 人工恢复决策与验收设计](docs/38-p4-manual-recovery-decision-design.md)
- [P4 采用当前状态原型双端结果](docs/39-p4-adopt-current-prototype-results.md)
- [P4 继续登记原型双端结果](docs/40-p4-continue-registration-prototype-results.md)
- [P4 继续登记二次中断与重试结果](docs/41-p4-continue-interruption-retry-results.md)
- [P4 产品状态快照与 revision 命令基础原型](docs/42-p4-product-snapshot-revision-prototype.md)
- [P4 先建恢复点的显式恢复原型](docs/43-p4-explicit-restore-prototype-results.md)
- [P4 恢复中断重连对账与持久性缺口](docs/44-p4-restore-reconnect-reconciliation.md)
- [P4 进程重启范围的保存完成确认](docs/45-p4-process-save-completion-confirmation.md)
- [P4 真实测试滤镜的完整身份门禁](docs/46-p4-full-filter-identity-gates.md)
- [P4 完整身份真实滤镜的故障矩阵复验](docs/47-p4-full-identity-fault-matrices.md)
- [P4 统一命令结果接口设计](docs/48-p4-command-result-interface-design.md)
- [P4 命令结果编解码与隔离响应适配器](docs/49-p4-command-result-codec-and-adapter.md)
- [P4 严格请求解析与隔离接纳分发](docs/50-p4-strict-request-admission-dispatch.md)
- [P4 严格请求接入隔离 OBS 执行侧](docs/51-p4-obs-request-execution-adapter.md)
- [P4 恢复资源注册与保护点接纳](docs/52-p4-restore-resource-admission.md)
- [P4 资源恢复的只读重连对账与保存确认](docs/53-p4-resource-recovery-save-confirmation.md)
- [P4 控制进程登记加载与验收缺口](docs/54-p4-catalog-reload-and-evidence-gaps.md)
- [P4 完成记录写入失败与响应丢失](docs/55-p4-completion-failure-and-response-loss.md)
- [P4 控制会话最小契约与只读管道实验](docs/56-p4-control-session-readonly-contract.md)
- [P4 控制会话接入运行中的隔离 OBS](docs/57-p4-live-obs-readonly-control.md)
- [P4 Windows 对端身份与只读权限门禁](docs/58-p4-windows-peer-identity-gate.md)
- [P4 GPU 恒等纹理渲染与像素读回基线](docs/59-p4-gpu-identity-texture-baseline.md)
- [P4 原生源与滤镜链恒等验证](docs/60-p4-native-source-filter-identity.md)
- [P4 持续源跨帧与滤镜开关验证](docs/61-p4-persistent-source-frame-validation.md)
- [P4 settings 到 GPU uniform 的跨帧验证](docs/62-p4-settings-to-gpu-uniform.md)
- [P4 GPU 参数保存与新进程重载](docs/63-p4-gpu-settings-process-reload.md)
- [P4 接纳门禁与 GPU 实验衔接](docs/64-p4-admission-gate-gpu-bridge.md)
- [P4 GPU 执行失败与确认丢失的只读对账](docs/65-p4-gpu-execution-failure-reconciliation.md)
- [P4 收口表、证据归属与退出条件](docs/66-p4-closeout-plan.md)
- [C01 第一段：GPU 命令与保存证据关联](docs/67-p4-gpu-command-save-association.md)
- [CR07：历史已确认结果与较新观察分离](docs/68-p4-historical-result-current-observation.md)
- [CR06：GPU 完成记录发布失败边界](docs/69-p4-gpu-completion-publication-failure.md)
- [CR11：完成确认响应丢失与只读查回](docs/70-p4-gpu-completion-response-loss.md)
- [C01 收口复核与 C02 前置](docs/71-p4-c01-exit-evidence-review.md)
- [C02 接缝与字段归属](docs/72-c02-write-seam-and-field-ownership.md)
- [C02-S1 原生写入守卫结果](docs/73-c02-native-write-guard-results.md)
- [C02-S2a 安装锚点与实际滤镜绑定检查](docs/74-c02-native-binding-resolver-results.md)
- [C02-S2b 真实前端上下文观察与失效](docs/75-c02-real-frontend-context-adapter.md)
- [C02-S2c 真实前端到同一原生 GPU 写入口](docs/76-c02-real-frontend-single-gpu-entry.md)
- [C02-S3a 本机可信会话接入原生 GPU 入口](docs/77-c02-native-local-session-to-gpu.md)
- [C02-S3b 严格命令与原生进程内回执](docs/78-c02-native-strict-command-and-volatile-receipts.md)
- [原生命令与 C01 保存确认正常重启闭环](docs/79-c02-native-command-save-restart-confirmation.md)
- [当前原生链路完成证据缺失与不匹配](docs/80-c02-completion-evidence-missing-and-mismatch.md)
- [当前原生链路完成记录发布失败](docs/81-c02-completion-publication-failure.md)
- [P4 有限收口审查与六包导航](docs/82-p4-finite-closeout-review.md)
- [F01 当前管道确认丢失与只读重连](docs/83-f01-confirmation-response-loss-reconnect.md)
- [F01 持久历史A与较新B当前观察分离](docs/84-f01-persistent-historical-A-current-B.md)
- [F01 证据归并与保存/批准/交付边界审查](docs/85-f01-evidence-and-approval-boundary-review.md)
- [F02-01 版本化响应与真实客户端严格消费](docs/86-f02-versioned-response-strict-consumer.md)
- [F02-02 查询数据边界与接纳证据收口](docs/87-f02-query-boundary-and-admission-closeout.md)
- [F03-01 owner顺序与单写者基线](docs/88-f03-owner-order-and-single-writer-baseline.md)
- [F03-02 运行中失效与真实读取恢复](docs/89-f03-runtime-invalidation-and-read-recovery.md)
- [F04-01 最小独立预览契约与帧门禁模型](docs/90-f04-minimal-preview-contract.md)
- [F04-02 独立预览窗口候选与五类生命周期证据](docs/91-f04-preview-window-and-lifecycle-evidence.md)
- [F04-03 真实 OBS 场景渲染到独立窗口的双版本证据](docs/92-f04-native-frame-path-evidence.md)
- [F05 测量卡（已批准 v4）](docs/93-f05-measurement-card-proposal.md)
- [F05 性能结果：4K60 三档双版本](docs/94-f05-performance-results.md)
- [F05 按批准卡重测：未通过](docs/96-f05-remeasure-approved-metrics.md)
- [F05 候选 #2：进程内显示窗口预览](docs/97-f05-display-preview-results.md)
- [F05 复测：T2 在本机不可复现](docs/98-f05-t2-environment-instability.md)
- [F05 卡 v4 下的确认复测](docs/99-f05-card-v3-confirmation.md)
- [F05 第三轮：T2 在本机仍不可验证](docs/100-f05-third-round-t2-unverifiable.md)
- [F06 统一签收材料（P4 有限清单）](docs/95-f06-consolidated-signoff.md)
- [P5 MVP 相对 JYYS 的减法对照](docs/108-p5-mvp-vs-jyys-diff.md)
- [优化执行单（JYYS 结构观察，2026-12-03）](docs/109-optimization-plan-from-jyys-2026-12-03.md)
- [P5 调色台工作台规格（正式正文）](docs/110-p5-workbench-specification.md)
- [P5 走查记录表](docs/111-p5-walkthrough-checklist.md)
- [P5 走查结果（α 第二轮可签）](docs/114-p5-walkthrough-results-2026-12-03.md)
- [P5 走查原型](docs/prototypes/p5-walkthrough-console.html)
- [PR #4 审阅清单](docs/115-pr4-review-checklist.md)
- [工作区权威与合并卫生](docs/112-workspace-authority-and-merge-hygiene.md)
- [预览会话头草案 v0](docs/113-preview-session-header-draft-v0.md)
- [P6 工程与交付规格](docs/116-p6-engineering-and-delivery-specification.md)
- [交付备份格式草案 v0](docs/117-delivery-backup-format-v0.md)
- [P7 实现批准包](docs/119-p7-implementation-approval-pack.md)
- [ADR 0007 预览共享纹理传输（已接受）](docs/adr/0007-preview-shared-texture-transport.md)

P2 当前已有 Y′CbCr→BT.2020 scene-linear RGB 的合成向量验证记录；新增原色转换矩阵与向量只证明矩阵数学和坐标录入，不证明真实输入链路、HLG OOTF 或最终 SDR 映射。验证命令：`python -B tools/verify_working_domain.py`。并列 **stage trace** 注册表 `stage-trace/v0.1`（`tests/reference/stage-trace-v0.1.json`）只登记已知合成 CPU 阶段与诚实串联/非串联边界，不执行颜色数学、不关闭 P2 Gate；验证：`python -B tools/verify_stage_trace.py`。**参考白亮度锚** `reference-white/v0.1`（`tests/reference/reference-white-v0.1.json`）只链接 HLG `0.75`、anchor profile 显示 cd/m² 与 SDR 漫射白命名值，不重写 ITU Method B 参数；验证：`python -B tools/verify_reference_white.py`。并列 **alpha-policy/v0.1** 定义 RGB 颜色阶段对 alpha 的正交直通与 premultiply 辅助；验证：`python -B tools/verify_alpha_policy.py`（非 OBS 预乘交付、非合成 over）。并列 **out-of-range/v0.1** 注册表汇总各 stage 的超范围/非法处理并由 probe 交叉核对既有 API（含 delivery-premultiply / display-over）；验证：`python -B tools/verify_out_of_range.py`（非全 stage 穷尽、非硬件、不关闭 P2 Gate）。并列 **rec709-input-chain/v0.1** 将 range-expand、BT.709 逆 OETF 与 BT.709-D65→工作域矩阵编排为一条可执行合成 CPU 输入链；验证：`python -B tools/verify_rec709_input_chain.py`（非相机/HDMI/OBS、不关闭 P2 Gate）。并列 **method-b-sdr-chain/v0.1** 将 HLG 浮点 RGB 经只读 Method B anchor pipeline 再接 limited RGB 打包；验证：`python -B tools/verify_method_b_sdr_chain.py`（非 OBS 编码/非平台交付、不关闭 P2 Gate）。并列 **slog3-input-chain/v0.1** 将归一化 S-Log3 浮点经 slog3-normalize 与 S-Gamut3/S-Gamut3.Cine→工作域矩阵编排为可执行输入链；验证：`python -B tools/verify_slog3_input_chain.py`（非相机/HDMI/OBS、不关闭 P2 Gate）。并列 **slog2-input-chain/v0.1** 同理编排 S-Log2；验证：`python -B tools/verify_slog2_input_chain.py`（非相机/HDMI/OBS、不关闭 P2 Gate）。并列 **method-b-soft-sdr-chain/v0.1** 将 HLG 经只读 `gamut-soft-a5/v0` 再接 limited RGB 打包；验证：`python -B tools/verify_method_b_soft_sdr_chain.py`（非外观 Gate/非 OBS、不关闭 P2 Gate）。并列 **method-b-hard-soft-delta/v0.1** 对同一 HLG 并行只读 hard anchor 与 soft-a5 并记录数值差；验证：`python -B tools/verify_method_b_hard_soft_delta.py`（非外观 Gate/非 OBS、不关闭 P2 Gate）。并列 **color-superwhite-sdr-chain/v0.1** 将 HLG 经只读 `color-superwhite/v0` 再接 limited RGB 打包；验证：`python -B tools/verify_color_superwhite_sdr_chain.py`（非外观 Gate/非 OBS、不关闭 P2 Gate）。并列 **delivery-premultiply/v0.1** 用 alpha-policy 助手准备交付 RGBA（默认 straight / 可选 premul）；验证：`python -B tools/verify_delivery_premultiply.py`（非显示 over/非 OBS、不关闭 P2 Gate）。并列 **display-over/v0.1** 为 Porter-Duff src-over（alpha-policy 校验/premul）；验证：`python -B tools/verify_display_over.py`（非 OBS 纹理合成、不关闭 P2 Gate）。

## 原创与证据原则

第三方产品只用于了解公开功能与交互现象；不复制、翻译、反编译或搬运其代码、着色器、LUT、图标、文案、配色或专有公式。每个设备支持结论必须注明证据等级；厂商菜单能力不能单独证明完整 HDMI 采集链路可用。


## GitHub 与本地验证边界

远程仓库为私有仓库 [yxsj-tst/yx-color-workbench](https://github.com/yxsj-tst/yx-color-workbench)（CODEOWNERS 路由至 `@1997deng-alt`）。本次初始版本包含新项目规划、领域契约、隔离原型源码、合成图及可分享的审查/验证摘要；当前进度见上方记录。P4 为有条件通过，不等于无条件产品发布。

`review/intake/private/` 与 `review/runtime-private/` 保留在本机，不上传客户/现场录像、私有验证帧、OBS便携宿主、SDK、编译DLL、完整运行原始数据。部分文档中的本地证据链接和验收命令需要这些已有本机资产；仅克隆GitHub仓库不能直接复现全部OBS运行证据，也不等于已建立GitHub CI。

`.gitattributes` 保留文件原始字节，避免换行转换破坏已固定的SHA256。重新生成证据时使用新的运行标签，保留旧产物及原始结论；交接、技能安装和其他仓库文件不属于本次提交范围。


## 工程管理入口

Codex执行规则见 [AGENTS.md](AGENTS.md)，任务、BA/设计、分支/PR、测试、独立review/QA与发布制度见 [工程流程](docs/engineering/README.md)。当前治理基线状态及本地验证见 [ENG-001](docs/engineering/tasks/ENG-001.md)；远端CI/保护是否已启用以该记录为准，不能由配置文件存在推断。权威检出：本目录（见 docs/112）。P4–P6 Gate 与 P7 批准状态见上方「当前阶段」；推送/合并需授权与 merge-preflight，不自动合并。客户安装另授权。








