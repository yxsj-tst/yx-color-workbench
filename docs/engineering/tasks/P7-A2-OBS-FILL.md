# P7-A2-OBS-FILL 授权隔离 OBS 探活与诚实填证（docs/119 §2.1）

状态：in_progress

- 用户/问题与可观察目标：负责人已授权隔离 OBS 填证；在本机记录 OBS 宿主探活与 A2 runbook 快照。F01–F05 产品闭环未齐时必须 `not_run`，**不得**记 `isolation_pass`。
- 范围与非目标：
  - 范围：`tools/export_authorized_isolation_probe.py`、本任务卡族、探活证据 JSON、README 阶段句。
  - 非目标：实现 Qt UI；伪造 F01–F05 pass；客户安装；签名采购；改 `contracts/`；改 A1–A4 裁决语义为可假绿。
- 产品Gate/授权依据：docs/119 §2.1；A2 步骤书；2026-12-04 负责人「按建议」含隔离 OBS 填证授权。
- 风险 G1→实机探活：只读探测 OBS 可执行文件版本/哈希；不启动调色闭环；不宣称隔离验收通过。
- BA/交互/接口设计与异常、状态owner：
  - `isolation_authorized=true` 仅表示授权，不自动变 pass。
  - 缺产品 E2E 时五条 `not_run`；`verdict.status=engineering_ready`；`isolation_pass=false`。
- AC-01：证据含本机 OBS 版本行与 exe sha256；版本为 30.1.2（本宿主）。
- AC-02：runbook 五条均为 `not_run`；`isolation_authorized=true`；`isolation_pass=false`。
- AC-03：README/任务卡不写 `isolation_pass` 已通过；写明阻塞在 UI/E2E。
- AC-04：不授权客户安装；不改 `contracts/`。
- 依赖与待拍板项：Qt UI 与滤镜级 E2E 另刀后才能冲击 F01–F05 pass；签名/客户安装仍另授权。
- 分支/Issue/PR：`codex/p7-a2-obs-fill-authorized` · https://github.com/yxsj-tst/yx-color-workbench/pull/25
- 作者测试与原始输出：`docs/engineering/tasks/P7-A2-OBS-FILL-verification.txt`（宿主 OBS 30.1.2；`engineering_ready`；`isolation_pass=false`；全产品 **134** OK）
- 独立review：reviewed（`P7-A2-OBS-FILL-independent-review.md`；evidence `P7-A2-OBS-FILL-review.json`；`cursor-review.p7-a2-obs-fill-authorized.r25`；`open_findings=0`）。**不代替 QA / isolation_pass**。
- QA记录/版本/结论：QA pass（`P7-A2-OBS-FILL-qa.md`；evidence `P7-A2-OBS-FILL-qa.json`；`cursor-qa.p7-a2-obs-fill-authorized.q25`；134 OK；`open_findings=0`）。**不代替 isolation_pass / 客户安装**。
- 合并/发布授权：pending
- 未验证项与交接：F01–F05 未实跑通过；无 UI；未签客户安装。下一刀优先 Qt UI/E2E。
