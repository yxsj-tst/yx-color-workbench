# P7-UI-S1 工作台 Qt 壳骨架（ADR 0008 / docs/110 A–E）

状态：in_progress

- 用户/问题与可观察目标：按已接受 ADR 0008 落地第一刀 PySide6 工作台壳：docs/110 区域 A–E 可见；SOP 阶段切换驱动右栏；写 OBS 门禁只读自 `yx_cwb_s3.WorkbenchShell`；不接真实 OBS/共享纹理。
- 范围与非目标：
  - 范围：`product/yx_cwb_ui`（bridge/window/app）、`requirements-ui.txt`（PySide6==6.8.1）、UI 单测、本任务卡、README 阶段句。
  - 非目标：共享纹理接线；S2 调色控件实装；隔离 F01–F05 pass；客户备份入口；签名/安装；改 `contracts/`；改 S3 裁决语义。
- 产品Gate/授权依据：ADR 0008 accepted；docs/110 §2–3；负责人「开 UI」。
- 风险：本机/CI 需 PySide6；窗口测用 offscreen；不宣称 isolation_pass 或 UI 已交付完成。
- BA/交互/接口设计与异常、状态owner：
  - 控件只调用 `WorkbenchUiBridge`；业务规则仍在 S3 shell。
  - 预览区仅占位；claims 恒假：obs runtime / shared texture / isolation_pass / customer install。
  - 调色阶段只显示 grade controls placeholder，不写 OBS。
- AC-01：A–E 区域存在；B 列出 9 个 SOP 阶段；切换阶段更新 D 标题/kind。
- AC-02：写门禁与 S3 一致；未就绪时 footer `write_obs=False`。
- AC-03：依赖钉扎 `PySide6==6.8.1`；bridge 单测无需显示；window 单测 offscreen。
- AC-04：不宣称 isolation_pass / 共享纹理已通 / 客户安装；diff 无 `contracts/`。
- 依赖与待拍板项：后续 UI 刀接 S1/S2/S4；F01–F05 仍待 E2E。
- 分支/Issue/PR：`codex/p7-ui-s1-workbench-shell` · https://github.com/yxsj-tst/yx-color-workbench/pull/26
- 作者测试与原始输出：`docs/engineering/tasks/P7-UI-S1-verification.txt`（UI **6** OK；全产品 **140** OK；portable pass）
- 独立review：reviewed（`P7-UI-S1-independent-review.md`；evidence `P7-UI-S1-review.json`；`cursor-review.p7-ui-s1-workbench-shell.r26`；作者 tip `6c1f862`；`open_findings=0`）。**不代替 QA / isolation_pass**。
- QA记录/版本/结论：QA pass（`P7-UI-S1-qa.md`；evidence `P7-UI-S1-qa.json`；`cursor-qa.p7-ui-s1-workbench-shell.q26`；UI **6** / 全产品 **140** OK；`open_findings=0`）。**不代替 isolation_pass / 客户安装**。
- 合并/发布授权：pending
- 未验证项与交接：无真实 OBS；无共享纹理；F01–F05 仍 not_run；未签客户安装。
