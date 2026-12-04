# P7-ADR-0008-MERGED-DOCS QA

- 版本commit/产物hash、环境：审查 tip `5939ea1f641cf7c76db783682943f4a154e5aa06`（本 QA 证据提交前）；`origin/main` = `262b4a1807a3392d840ba1c18ceba81e213f683d`。PR #22 head/base 与上述 SHA 一致（head `codex/p7-adr-0008-mark-merged`，OPEN，MERGEABLE；`baseRefOid`/`headRefOid` 与本地一致）。Windows 10.0.26300；Python 3.12.10。`git diff --name-only origin/main...HEAD` 在审查 tip 只有 `README.md` 与 `docs/engineering/tasks/P7-ADR-0008.md`。无 `product/`、无 `contracts/`。`git diff --check origin/main...HEAD` 退出码 0。
- 执行者/独立性：独立 QA；不是 `5939ea1` 的作者（作者 `1997deng-alt`；实现提交上的 `Co-authored-by: Cursor` 不是本 QA 上下文）。本会话同时写了独立审查，两个角色分开记录。`implementation_context` = `cursor-author.p7-adr-0008-merged-docs`；本 QA `context` = `cursor-qa.p7-adr-0008-merged-docs.q22`；同会话审查 `context` = `cursor-review.p7-adr-0008-merged-docs.r22`。三者互不相同。未改产品代码，未改本 PR 已有文档，未启动 OBS/GPU/UI，未 merge。审查记录见 `P7-ADR-0008-merged-docs-independent-review.md`；本记录不改那份文件。

| AC | 前提/操作/预期 | 实际结果/证据 | pass/fail/not_run/blocked/not_applicable |
|---|---|---|---|
| AC-01 | 文档状态与 `origin/main` 一致：P7-ADR-0008 为 PR #21 合入 `main` @ `262b4a1`；README 写 S1–S6 + A1–A4 + ADR 0008（`proposed`）已合入，下一步是授权后的隔离 OBS 实跑填证、签名供应商选定/采购、ADR 负责人接受（均另授权），尚未做 | `git log -1` 对 `262b4a1807a3392d840ba1c18ceba81e213f683d` 的说明是 `Merge pull request #21 from yxsj-tst/codex/p7-adr-0008-workbench-ui-stack`。`gh pr view 21`：MERGED，mergeCommit 即该 SHA。S1–S6 与 A1–A4、ADR 0008 的合并提交在 `origin/main` 祖先中：#5–#10、#13、#15、#17、#19、#21。README 与 `P7-ADR-0008.md` 的新句子与此一致，并把下一步写成尚未做的授权项；ADR 仍 `proposed`。 | pass |
| AC-02 | 不宣称 `isolation_pass`、OBS 运行、G2 隔离验收、客户安装、ADR 已接受、UI 已交付、供应商已选定或已签名交付已通过；仍保留客户安装另授权，且 P2 真机未关 | README 仍以「客户安装另授权；P2 真机未关。」收句；下一优先写「授权后的隔离 OBS 实跑填证（另授权）、签名供应商选定/采购（另授权）、ADR 负责人接受（另授权）与客户安装另授权；未授权不得记 `isolation_pass`」。P7 行写「ADR 0008（`proposed`，未接受≠已交付）已合入；无隔离授权不得记 pass，无 OBS 时最高 `engineering_ready`；签名候选已登记但未选定/未采购；隔离 OBS 实跑填证、ADR 接受与客户安装另授权」。`P7-ADR-0008.md` 写「不构成 ADR 已接受、UI 已交付、隔离 OBS 验收或客户安装通过」，以及「ADR 未接受；无 UI 实现；未跑隔离 OBS；未签客户安装」「docs/119 §2.1 实跑填证、签名采购与 ADR 负责人接受（均另授权）」。portable 套件末行 `OBS_runtime_device_delivery=not_run`。 | pass |

- 必跑命令：
  - `git fetch origin main`：pass。
  - `git rev-parse HEAD`（审查 tip）：`5939ea1f641cf7c76db783682943f4a154e5aa06`。
  - `git rev-parse origin/main`：`262b4a1807a3392d840ba1c18ceba81e213f683d`。
  - `git diff --name-only origin/main...HEAD`（审查 tip）：`README.md`、`docs/engineering/tasks/P7-ADR-0008.md`。无 `product/`、无 `contracts/`。
  - `python -B -m unittest discover -s product/tests -p "test_*.py" -v`：Ran 134 tests in 0.083s，OK。
  - `python -B tools/ci/run_checks.py --suite portable`：pass。末行 `ci_suite=portable: passed; OBS_runtime_device_delivery=not_run`。
  - `git diff --check origin/main...HEAD`：pass（退出码 0，无输出）。
- 正常/异常/回归、兼容、恢复/隐私检查范围：本 diff 只有两份状态文档。回归覆盖现有 `product/tests` 全套与 portable CI，用来确认文档提交没有带上产品或契约改动后的失败。未启动 OBS，也未做客户安装、供应商选定或 ADR 接受。
- 未测及原因/缺陷关联：按约束未启动 OBS、GPU、独立窗口或客户安装；这些未被本 diff 宣称为通过。未重放 PR #21 合并当时的 merge-preflight 快照；PR #21 上已有 review pass（comment `7421958850`）、qa pass（`7421959478`）、authorization `approve-merge`（`7421960172`），时间都早于 `mergedAt`。无失败项。
- 当前结论与允许推进范围：**QA pass**。AC-01、AC-02 均通过。只确认这份纯文档状态更新可以进入负责人签收；不代表 OBS/G2/客户机/供应商选定/ADR 接受/UI 已交付通过，不授权合并或发布。
- 负责人验收/部署授权另行记录：pending。
