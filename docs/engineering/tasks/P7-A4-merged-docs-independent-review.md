# P7-A4-MERGED-DOCS review

- 对象commit或patch摘要/原始任务与设计：
  - PR #20 https://github.com/yxsj-tst/yx-color-workbench/pull/20 ，分支 `codex/p7-a4-mark-merged`，tip `9664e87dd008224eb8becdbd609d4cd1d9ae17e5`（`git rev-parse HEAD`，短号 `9664e87`）。相对 `origin/main` 只有一个提交：`docs(a4): mark A4 merged; next is authorized OBS fill-in and vendor pick`。提交作者是 `1997deng-alt`；`Co-authored-by: Cursor` 属于该实现提交，不是本审查上下文。
  - `git fetch origin main` 之后 `origin/main` = `9b67e8e5b53cf175923123cfc5594929890c10e2`。`git merge-base origin/main HEAD` 与此相同。PR #20 的 `baseRefName` 为 `main`，`headRefOid` 与本地 HEAD 相同；state `OPEN`，`mergeable` `MERGEABLE`，非 draft。
  - `git diff --name-only origin/main...HEAD` 只有 `README.md` 与 `docs/engineering/tasks/P7-A4.md`（均为修改）。无 `product/`、无 `contracts/`。`git diff --check origin/main...HEAD` 退出码 0。
  - 变更只把 P7-A4 标为已合并，并写明 S1–S6 + A1–A4 已在 `main`，下一步是授权后的隔离 OBS 实跑填证与签名供应商选定/采购（均另授权，尚未做）。
- 执行者/上下文/独立性（self_review或independent）：**independent**。本会话同时担任独立审查与独立 QA，两个角色分开记录；这不是作者自审。
  - 审查者不是 `9664e87` 的作者。未改产品代码，未改本 PR 已有的 README 与 `P7-A4.md`，未 merge（审查撰写时；证据与 QA 记录随后同会话提交）。
  - 实现上下文 `implementation_context` = `cursor-author.p7-a4-merged-docs`。
  - 本审查 `context` = `cursor-review.p7-a4-merged-docs.r20`。
  - 同会话 QA `context` = `cursor-qa.p7-a4-merged-docs.q20`。三者互不相同。
  - 证据：`docs/engineering/evidence/P7-A4-merged-docs-review.json`。
- 检查范围（AC符合性/实现正确性）：
  - AC-01 状态是否与 `origin/main` 以及 PR #19 的合并事实一致；
  - AC-02 diff 有没有把 `isolation_pass`、OBS 运行、G2 隔离验收、客户安装、供应商已选定或已签名交付写成已通过，以及客户安装另授权、P2 真机未关是否仍在。
- 发现：无。open findings = 0。

### AC-01 状态准确

| 文档说法 | 核对 | 结论 |
|---|---|---|
| `P7-A4.md`：`merged（PR #19 → main @ 9b67e8e）` | `9b67e8e5b53cf175923123cfc5594929890c10e2` 的提交说明是 `Merge pull request #19 from yxsj-tst/codex/p7-a4-signing-vendor-gate`。`gh pr view 19`：state `MERGED`，`mergeCommit.oid` 即该 SHA，`mergedAt` `2026-12-04T19:14:23Z`。 | 准确 |
| README：S1–S6 + A1–A4（§2 门禁/步骤书/engineering_ready 导出/签名候选门禁）已合入 `main` | `origin/main` 祖先中的合并提交：PR #5 S1 `9bfeb66`、#6 S2 `508244c`、#7 S3 `1c3f912`、#8 S4 `a38e535`、#9 S5 `57c745f`、#10 S6 `2902c73`，以及 PR #13 A1 `6b2dca3`、PR #15 A2 `aff82c0`、PR #17 A3 `492e94f`、PR #19 A4 `9b67e8e`（即 `origin/main`）。括号写的是门禁/步骤书/engineering_ready 导出/签名候选门禁，没有写成隔离 OBS 实跑填证完成或供应商已选定。 | 准确 |
| 下一优先是授权后的隔离 OBS 实跑填证（另授权）、签名供应商选定/采购（另授权）与客户安装另授权；未授权不得记 `isolation_pass` | docs/119 §2 是批准后的完成定义；§2.1 为隔离 OBS 功能验收；§6.3 为签名候选。文档把实跑填证与供应商选定/采购写成尚未做、需要另授权，并明确不得记 `isolation_pass`。 | 准确 |
| 已合并（review/QA/authorization 签收 + merge-preflight eligible → 手动合并） | PR #19 的 issue comments：review `7421475057` decision `pass`（`2026-12-04T19:09:53Z`）、qa `7421475724` decision `pass`（`19:09:55Z`）、authorization `7421476450` decision `approve-merge`（`19:09:57Z`），都早于 `mergedAt`。本审查没有重放当时的 merge-preflight 快照；该句与三条签收以及随后的手动合并提交一致，不单列发现。同句写明不构成供应商已选定、已签名交付、隔离 OBS 验收或客户安装通过。 | 准确 |

### AC-02 无越权宣称

相对 `origin/main` 的新句子：

- README 仍以「客户安装另授权；P2 真机未关。」收句。下一优先写成「授权后的隔离 OBS 实跑填证（另授权）、签名供应商选定/采购（另授权）与客户安装另授权；未授权不得记 `isolation_pass`」。P7 行写成「无隔离授权不得记 pass，无 OBS 时最高 `engineering_ready`；签名候选已登记但未选定/未采购；隔离 OBS 实跑填证与客户安装另授权」。
- `P7-A4.md` 保留目标句「本刀不采购、不安装、不代签、不授权客户安装」与风险 G1「不宣称已选定供应商或已签名交付」。合并行写明「不构成供应商已选定、已签名交付、隔离 OBS 验收或客户安装通过。」未验证项仍是「未选定供应商；未签名；未跑隔离 OBS；未签客户安装。」交接指向 docs/119 §2.1 实跑填证与签名采购，并写「均另授权」。
- 两份 diff 都没有把 `isolation_pass`、OBS 运行、G2 隔离验收、客户安装、vendor-selected 或 signed-delivery 写成已通过。`isolation_pass` 只出现在「未授权不得记」的约束语境里，不是本刀的通过声明。

- 修复复核与版本：无。首次独立审查，tip `9664e87`。
- 未检查/未测及原因：
  - 未重放 PR #19 合并当时的 merge-preflight 快照（见 AC-01 末行，不构成发现）。
  - 未启动 OBS、GPU、独立窗口或客户安装；未做供应商选定或签名。这些不在本 diff 的声明里，也不能由文档合入推断为通过。
  - 产品回归与 portable 套件记在同会话的 QA 记录里，本审查不代替那份 QA。
- 结论：**reviewed**。本记录是独立审查，不代替 QA，也不构成 PR #20 的合并或发布授权。可以进入负责人签收；签收通过之前不要合并。
