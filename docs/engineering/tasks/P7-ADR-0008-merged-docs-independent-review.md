# P7-ADR-0008-MERGED-DOCS review

- 对象commit或patch摘要/原始任务与设计：
  - PR #22 https://github.com/yxsj-tst/yx-color-workbench/pull/22 ，分支 `codex/p7-adr-0008-mark-merged`，tip `5939ea1f641cf7c76db783682943f4a154e5aa06`（`git rev-parse HEAD`，短号 `5939ea1`）。相对 `origin/main` 只有一个提交：`docs(adr): mark ADR-0008 merged; next is authorized OBS/vendor/accept`。提交作者是 `1997deng-alt`；`Co-authored-by: Cursor` 属于该实现提交，不是本审查上下文。
  - `git fetch origin main` 之后 `origin/main` = `262b4a1807a3392d840ba1c18ceba81e213f683d`。`git merge-base origin/main HEAD` 与此相同。PR #22 的 `baseRefName` 为 `main`，`headRefOid` 与本地 HEAD 相同；state `OPEN`，`mergeable` `MERGEABLE`，非 draft。
  - `git diff --name-only origin/main...HEAD` 只有 `README.md` 与 `docs/engineering/tasks/P7-ADR-0008.md`（均为修改）。无 `product/`、无 `contracts/`。`git diff --check origin/main...HEAD` 退出码 0。
  - 变更只把 P7-ADR-0008 标为已合并，并写明 S1–S6 + A1–A4 + ADR 0008（`proposed`）已在 `main`，下一步是授权后的隔离 OBS 实跑填证、签名供应商选定/采购、ADR 负责人接受与客户安装（均另授权，尚未做）。
- 执行者/上下文/独立性（self_review或independent）：**independent**。本会话同时担任独立审查与独立 QA，两个角色分开记录；这不是作者自审。
  - 审查者不是 `5939ea1` 的作者。未改产品代码，未改本 PR 已有的 README 与 `P7-ADR-0008.md`，未 merge（审查撰写时；证据与 QA 记录随后同会话提交）。
  - 实现上下文 `implementation_context` = `cursor-author.p7-adr-0008-merged-docs`。
  - 本审查 `context` = `cursor-review.p7-adr-0008-merged-docs.r22`。
  - 同会话 QA `context` = `cursor-qa.p7-adr-0008-merged-docs.q22`。三者互不相同。
  - 证据：`docs/engineering/evidence/P7-ADR-0008-merged-docs-review.json`。
- 检查范围（AC符合性/实现正确性）：
  - AC-01 状态是否与 `origin/main` 以及 PR #21 的合并事实一致；
  - AC-02 diff 有没有把 `isolation_pass`、OBS 运行、G2 隔离验收、客户安装、ADR 已接受、UI 已交付、供应商已选定或已签名交付写成已通过，以及客户安装另授权、P2 真机未关是否仍在。
- 发现：无。open findings = 0。

### AC-01 状态准确

| 文档说法 | 核对 | 结论 |
|---|---|---|
| `P7-ADR-0008.md`：`merged（PR #21 → main @ 262b4a1）` | `262b4a1807a3392d840ba1c18ceba81e213f683d` 的提交说明是 `Merge pull request #21 from yxsj-tst/codex/p7-adr-0008-workbench-ui-stack`。`gh pr view 21`：state `MERGED`，`mergeCommit.oid` 即该 SHA，`mergedAt` `2026-12-04T19:32:54Z`。 | 准确 |
| README：S1–S6 + A1–A4 + ADR 0008（`proposed`）已合入 `main` | `origin/main` 祖先中的合并提交：PR #5–#10（S1–S6）、#13 A1、#15 A2、#17 A3、#19 A4、#21 ADR 0008 `262b4a1`（即 `origin/main`）。文档写 ADR 仍 `proposed`，没有写成 accepted 或 UI 已交付。 | 准确 |
| 下一优先是授权后的隔离 OBS 实跑填证（另授权）、签名供应商选定/采购（另授权）、ADR 负责人接受（另授权）与客户安装另授权；未授权不得记 `isolation_pass` | docs/119 §2 / §2.1 / §5.5 / §6.3。文档把实跑填证、供应商选定/采购、ADR 接受写成尚未做、需要另授权，并明确不得记 `isolation_pass`。 | 准确 |
| 已合并（review/QA/authorization 签收 + merge-preflight eligible → 手动合并） | PR #21 的 issue comments：review `7421958850`、qa `7421959478`、authorization `7421960172`（均在 `mergedAt` 之前），merge-preflight 曾返回 `eligible_for_manual_merge` 后手动合并。同句写明不构成 ADR 已接受、UI 已交付、隔离 OBS 验收或客户安装通过。 | 准确 |

### AC-02 无越权宣称

相对 `origin/main` 的新句子：

- README 仍以「客户安装另授权；P2 真机未关。」收句。下一优先写成「授权后的隔离 OBS 实跑填证（另授权）、签名供应商选定/采购（另授权）、ADR 负责人接受（另授权）与客户安装另授权；未授权不得记 `isolation_pass`」。P7 行写成「ADR 0008（`proposed`，未接受≠已交付）已合入；无隔离授权不得记 pass，无 OBS 时最高 `engineering_ready`；签名候选已登记但未选定/未采购；隔离 OBS 实跑填证、ADR 接受与客户安装另授权」。
- `P7-ADR-0008.md` 保留非目标「把 ADR 标为 accepted」与风险 G1「不宣称 UI 已交付或 ADR 已接受」。合并行写明「不构成 ADR 已接受、UI 已交付、隔离 OBS 验收或客户安装通过。」未验证项仍是「ADR 未接受；无 UI 实现；未跑隔离 OBS；未签客户安装。」交接指向 docs/119 §2.1 实跑填证、签名采购与 ADR 负责人接受，并写「均另授权」。
- 两份 diff 都没有把 `isolation_pass`、OBS 运行、G2 隔离验收、客户安装、ADR accepted、UI 已交付、vendor-selected 或 signed-delivery 写成已通过。`isolation_pass` 只出现在「未授权不得记」的约束语境里，不是本刀的通过声明。ADR 正文未改，仍为 `proposed`。

- 修复复核与版本：无。首次独立审查，tip `5939ea1`。
- 未检查/未测及原因：
  - 未重放 PR #21 合并当时的 merge-preflight 快照（见 AC-01 末行，不构成发现）。
  - 未启动 OBS、GPU、独立窗口或客户安装；未做供应商选定、签名或负责人接受 ADR。这些不在本 diff 的声明里，也不能由文档合入推断为通过。
  - 产品回归与 portable 套件记在同会话的 QA 记录里，本审查不代替那份 QA。
- 结论：**reviewed**。本记录是独立审查，不代替 QA，也不构成 PR #22 的合并或发布授权。可以进入负责人签收；签收通过之前不要合并。
