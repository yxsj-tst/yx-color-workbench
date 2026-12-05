# P7-SCOPE-CASE-MACHINE QA

- 版本commit/产物hash、环境：PR #39；QA 对象 tip `0ba7b7ae61e1ba29f77e015181556c23dbf43ba5`（含作者 README `6a06bcb`、任务卡 `262c2a0`、独立审查 `0ba7b7a`）；`origin/main` = `fd4eaf39a8d6f1682297c71c23b3824eb5105a0b`。Windows 10.0.26300；Python 3.12。无 `product/`、无 `contracts/`。`git diff --check origin/main...0ba7b7a` 退出码 0。
- 执行者/独立性：独立 QA（非作者、非独立审查执行者）。`implementation_context` = `cursor-author.p7-scope-case-machine`；本 QA `context` = `cursor-qa.p7-scope-case-machine.q39`。审查证据 `P7-SCOPE-CASE-MACHINE-review.json`（tip `0ba7b7a`）`decision=pass`、`open_findings=0`；SHA256 `27F78378D4F1256C254EA17E02FB282BBDD94AC75EDB5649B5D704850B1E1752` 已核对。未改 `review.json`；未启动 OBS/GPU；未执行客户安装或签名采购。

| AC | 前提/操作/预期 | 实际结果/证据 | pass/fail/not_run/blocked/not_applicable |
|---|---|---|---|
| AC-01 | 读 README 开篇（当前阶段句）。须含 2026-12-05 负责人确认：不推进签名选定/采购、不做客户机安装、本机=案例机；下一优先为本机隔离/`isolation_pass` 与 P2；保留 `isolation_pass` 仍 false 与「未跑通不得记 pass」。 | `README.md` L5：P7 进行中；`isolation_pass` 仍 false；2026-12-05 确认不推进签名供应商选定/采购与客户机安装；本机即案例机；下一优先为案例机隔离/`isolation_pass`（F01–F05 正式复验另开刀）与 P2 真机关单；未跑通不得记 `isolation_pass`；F04/F05 仍为隔离原型证据。 | pass |
| AC-02 | 读 P7 里程碑条。须同步范围收口，不把 F01–F05 / `isolation_pass` / 客户交付写成已关。 | `README.md` L25：P7 批准句含 UI-S8 已合入与 `isolation_pass` 仍 false；F01–F05 仍 not_run、无 isolation_pass；2026-12-05 不推进签名采购与客户机安装（本机=案例机）。 | pass |
| AC-03 | `git diff --name-only origin/main...HEAD` 无 `product/`、`contracts/` 或产品源码；实施范围句落在 README。 | 相对 `origin/main` 变更均为 Markdown：`README.md`（产品阶段句/P7 条）及 `docs/engineering/` 任务卡与审查证据（任务卡已注明可追加）；无产品代码路径。 | pass |

- 必跑命令（G0）：
  - `git diff --name-only origin/main...0ba7b7a`：`README.md`、`docs/engineering/evidence/P7-SCOPE-CASE-MACHINE-review.json`、`docs/engineering/tasks/P7-SCOPE-CASE-MACHINE-independent-review.md`、`docs/engineering/tasks/P7-SCOPE-CASE-MACHINE-review-package.md`、`docs/engineering/tasks/P7-SCOPE-CASE-MACHINE.md`。
  - `git diff --check origin/main...0ba7b7a`：pass。
  - `python -B tools/ci/run_checks.py --suite portable`：pass；末行 `ci_suite=portable: passed; OBS_runtime_device_delivery=not_run`。
- 正常/异常/回归、兼容、恢复/隐私检查范围：文档走查；核对案例机范围收口与里程碑未误标 isolation/F01–F05/客户交付已关。README L160 长期「客户安装另授权」治理用语与开篇「当前不做客户机安装」并存，不冲突。
- 未测及原因/缺陷关联：F01–F05 正式复验、`isolation_pass` 实跑、P2 真机关单、签名采购、客户机安装（任务交接项；本刀非目标）。`windows` 套件未跑（G0 文档刀；portable 已绿）。
- 当前结论：**QA pass**。证据可留在 PR #39。**不授权合并、发布、`isolation_pass`、签名采购或客户安装。**
- 负责人验收/部署授权另行记录：pending。