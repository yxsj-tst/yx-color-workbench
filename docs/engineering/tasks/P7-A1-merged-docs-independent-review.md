# P7-A1-MERGED-DOCS review

- 对象commit或patch摘要/原始任务与设计：
  - PR #14 https://github.com/yxsj-tst/yx-color-workbench/pull/14 ，分支 `codex/p7-a1-mark-merged`，tip `f10fc3e7ce530a098b20555b7c516288776c9b96`（`git rev-parse HEAD`，短号 `f10fc3e`）。相对 `origin/main` 只有一个提交：`docs(a1): mark A1 merged; next is §2.1 isolation OBS run`。提交作者是 `1997deng-alt`；`Co-authored-by: Cursor` 属于该实现提交，不是本审查上下文。
  - `git fetch origin main` 之后 `origin/main` = `6b2dca3d84a5a844324012023e0edf20f1a2e8eb`。`git merge-base origin/main HEAD` 与此相同。PR #14 的 `baseRefOid` 与此相同，`headRefOid` 与本地 HEAD 相同；state `OPEN`，`mergeable` `MERGEABLE`，非 draft。
  - `git diff --name-only origin/main...HEAD` 只有 `README.md` 与 `docs/engineering/tasks/P7-A1.md`（均为修改）。无 `product/`、无 `contracts/`。`git diff --check origin/main...HEAD` 退出码 0。
  - 变更只把 P7-A1 标为已合并，并写明 S1–S6 + A1 已在 `main`，下一步是 docs/119 §2.1 隔离 OBS 实跑（另授权）。
- 执行者/上下文/独立性（self_review或independent）：**independent**。本会话同时担任独立审查与独立 QA，两个角色分开记录；这不是作者自审。
  - 审查者不是 `f10fc3e` 的作者。未改产品代码，未改本 PR 已有的 README 与 `P7-A1.md`，未 commit，未 push，未 merge。
  - 实现上下文 `implementation_context` = `cursor-author.p7-a1-merged-docs`。
  - 本审查 `context` = `cursor-review.p7-a1-merged-docs.r14`。
  - 同会话 QA `context` = `cursor-qa.p7-a1-merged-docs.q14`。三者互不相同。
  - 证据：`docs/engineering/evidence/P7-A1-merged-docs-review.json`。
- 检查范围（AC符合性/实现正确性）：
  - AC-01 状态是否与 `origin/main` 以及 PR #13 的合并事实一致；
  - AC-02 diff 有没有把 `isolation_pass`、OBS 运行、G2 隔离验收或客户安装写成已通过，以及客户安装另授权、P2 真机未关是否仍在。
- 发现：无。open findings = 0。

### AC-01 状态准确

| 文档说法 | 核对 | 结论 |
|---|---|---|
| `P7-A1.md`：`merged（PR #13 → main @ 6b2dca3）` | `6b2dca3d84a5a844324012023e0edf20f1a2e8eb` 的提交说明是 `Merge pull request #13 from yxsj-tst/codex/p7-a1-isolation-acceptance-pack`。`gh pr view 13`：state `MERGED`，`mergeCommit.oid` 即该 SHA，`mergedAt` `2026-12-04T17:52:56Z`。 | 准确 |
| README：S1–S6 + A1（§2 验收门禁骨架）已合入 `main` | `origin/main` 祖先中的合并提交：PR #5 S1 `9bfeb66`、#6 S2 `508244c`、#7 S3 `1c3f912`、#8 S4 `a38e535`、#9 S5 `57c745f`、#10 S6 `2902c73`，以及 PR #13 A1 `6b2dca3`（即 `origin/main`）。括号写的是 A1 的 §2 门禁骨架，没有写成 §2.1 实跑完成。 | 准确 |
| 下一优先是 §2.1 隔离 OBS 实跑（另授权）与签名/客户安装另授权 | docs/119 §2 是批准后的完成定义；§2.1 为隔离 OBS 功能验收，第 5 条是隔离机上的安装/升级/回滚。文档把这一步写成尚未做、需要另授权。 | 准确 |
| 已合并（review/QA/authorization 签收 + merge-preflight eligible → 手动合并） | PR #13 的 issue comments：review `7419296615` decision `pass`（`2026-12-04T17:40:53Z`）、qa `7419297392` decision `pass`（`17:40:55Z`）、authorization `7419298099` decision `approve-merge`（`17:40:57Z`），都早于 `mergedAt`。本审查没有重放当时的 merge-preflight 快照；该句与三条签收以及随后的手动合并提交一致，不单列发现。同句写明不构成隔离 OBS 验收或客户安装通过。 | 准确 |

### AC-02 无越权宣称

相对 `origin/main` 的新句子：

- README 仍以「客户安装另授权；P2 真机未关。」收句。下一优先写成「§2.1 隔离 OBS 实跑（另授权）」以及「签名/客户安装另授权」。P7 行写成「无 OBS 时最高 `engineering_ready`，不得宣称隔离验收通过；§2.1 实跑与客户安装另授权」。
- `P7-A1.md` 保留「风险 G1：…不宣称 G2 隔离验收通过或客户安装。」合并行写明「不构成隔离 OBS 验收或客户安装通过。」未验证项仍是「未跑隔离 OBS；未签客户安装。」交接指向 docs/119 §2.1，并写「另授权」。
- 两份 diff 都没有把 `isolation_pass`、OBS 运行、G2 隔离验收或客户安装写成已通过。`isolation_pass` 只出现在未改动的门禁规则里（无授权时不得自动给出；AC-03 要求 `isolation_pass=false`），不是本刀的通过声明。

- 修复复核与版本：无。首次独立审查，tip `f10fc3e`。
- 未检查/未测及原因：
  - 未重放 PR #13 合并当时的 merge-preflight 快照（见 AC-01 末行，不构成发现）。
  - 未启动 OBS、GPU、独立窗口或客户安装。这些不在本 diff 的声明里，也不能由文档合入推断为通过。
  - 产品回归与 portable 套件记在同会话的 QA 记录里，本审查不代替那份 QA。
- 结论：**reviewed**。本记录是独立审查，不代替 QA，也不构成 PR #14 的合并或发布授权。可以进入负责人签收；签收通过之前不要合并。
