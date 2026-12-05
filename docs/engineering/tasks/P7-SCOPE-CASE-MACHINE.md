# P7-SCOPE-CASE-MACHINE 案例机范围收口

状态：in_progress（作者实现中）

- 用户/问题与可观察目标：负责人 2026-12-05 确认当前不推进签名供应商选定/采购，也不做客户机安装；本工作站即案例机。把该决定写入 README 当前阶段与 P7 里程碑条，避免后续任务继续把签名/客户安装写成下一优先。
- 范围与非目标：
  - 范围：仅 `README.md` 阶段句与 P7 条。
  - 非目标：改 `product/`、`contracts/`、claims、`isolation_pass`、F01–F05 实跑、签名采购执行、客户机安装、发布。
- AC：
  - AC-01：README 开篇写明 2026-12-05 负责人确认：不推进签名选定/采购、不做客户机安装、本机=案例机；下一优先为本机隔离/`isolation_pass` 边界与 P2；仍保留 `isolation_pass` 仍 false / 未跑通不得记 pass。
  - AC-02：P7 里程碑条同步该范围收口；不把 F01–F05 / isolation_pass / 客户交付写成已关。
  - AC-03：diff 仅文档（README）；无产品代码。
- 分支/Issue/PR：`codex/p7-scope-case-machine-no-signing` · https://github.com/yxsj-tst/yx-color-workbench/pull/39 · tip `6a06bcb`
- 作者测试：docs-only；`git diff --name-only origin/main...HEAD` 仅 `README.md`（后续审查证据提交可追加 `docs/engineering/`）。
- 独立review：reviewed（`P7-SCOPE-CASE-MACHINE-independent-review.md`；evidence `P7-SCOPE-CASE-MACHINE-review.json`；`cursor-review.p7-scope-case-machine.r39`；审查 tip `262c2a0`；open_findings=0）。
- QA记录/版本/结论：QA pass（`P7-SCOPE-CASE-MACHINE-qa.md`；evidence `P7-SCOPE-CASE-MACHINE-qa.json`；`cursor-qa.p7-scope-case-machine.q39`；QA 对象 tip `0ba7b7a`；portable `OBS_runtime_device_delivery=not_run`；`open_findings=0`）。**不授权合并 / `isolation_pass` / 签名采购 / 客户安装。**
- 合并/发布授权：未授权；本刀不构成 `isolation_pass` / F01–F05 / 签名采购 / 客户安装。
- 未验证项与交接：F01–F05 正式复验、`isolation_pass`、P2 真机关单仍开；签名/客户安装按本决定当前不做。
