# P7-ADR-0008-ACCEPT 工作台 UI 栈 ADR 接受（docs/119 §5.5）

状态：in_progress

- 用户/问题与可观察目标：负责人接受 ADR 0008（Qt 6 + PySide6 为调试师工作台默认壳）；记录接受日期；明确接受 ≠ UI 已交付、≠ `isolation_pass`、≠ 客户安装/签名采购。
- 范围与非目标：
  - 范围：`docs/adr/0008-workbench-ui-toolkit.md` 状态与正文、本任务卡、README/docs/119 阶段措辞。
  - 非目标：实现真实 UI；接入共享纹理；代跑隔离 OBS 五条填证（另刀）；购证/签名；客户安装；改 `contracts/`；改 A1–A4 产品逻辑。
- 产品Gate/授权依据：docs/119 §5.5；ADR 0008 提案已合入；2026-12-04 负责人「按建议：接受 ADR」。
- 风险 G1：纯接受记录；作者自检；不宣称 UI 已交付或隔离已通过。
- BA/交互/接口设计与异常、状态owner：
  - ADR frontmatter 必须 `status: accepted`，并写 Accepted 日期。
  - 正文保留否决 Electron 默认壳 / HTML 升交付；接受 ≠ 安装/签名承诺。
- AC-01：ADR 0008 `status: accepted`；写明接受日期与「接受 ≠ UI 已交付」。
- AC-02：与 P5/P6/0007/119 无硬冲突；否决表仍含 Electron 默认与 HTML 升交付。
- AC-03：README/任务卡不写 UI 已交付、不写 `isolation_pass` 已通过；可写 ADR 已接受。
- AC-04：diff 无 `product/`、无 `contracts/`。
- 依赖与待拍板项：隔离 OBS 实跑填证（本会话已授权，另刀）；签名采购与客户安装仍另授权；UI 实现另开刀。
- 分支/Issue/PR：`codex/p7-adr-0008-accept`
- 作者测试与原始输出：`docs/engineering/tasks/P7-ADR-0008-ACCEPT-verification.txt`（ADR `accepted`；全产品 **134** OK）
- 独立review：pending
- QA记录/版本/结论：pending
- 合并/发布授权：pending
- 未验证项与交接：无 UI 实现；隔离 OBS 填证另刀；未签客户安装。
