# P7-A1-MERGED-DOCS QA

- 版本commit/产物hash、环境：`f10fc3e7ce530a098b20555b7c516288776c9b96`；`origin/main` = `6b2dca3d84a5a844324012023e0edf20f1a2e8eb`。PR #14 head/base 与上述 SHA 一致（head `codex/p7-a1-mark-merged`，OPEN，MERGEABLE）。Windows 10.0.26300；Python 3.12.10。`git diff --name-only origin/main...HEAD` 只有 `README.md` 与 `docs/engineering/tasks/P7-A1.md`。无 `product/`、无 `contracts/`。`git diff --check origin/main...HEAD` 退出码 0。
- 执行者/独立性：独立 QA；不是 `f10fc3e` 的作者（作者 `1997deng-alt`；实现提交上的 `Co-authored-by: Cursor` 不是本 QA 上下文）。本会话同时写了独立审查，两个角色分开记录。`implementation_context` = `cursor-author.p7-a1-merged-docs`；本 QA `context` = `cursor-qa.p7-a1-merged-docs.q14`；同会话审查 `context` = `cursor-review.p7-a1-merged-docs.r14`。三者互不相同。未改产品代码，未改本 PR 已有文档，未启动 OBS/GPU/UI，未 commit，未 push，未 merge。审查记录见 `P7-A1-merged-docs-independent-review.md`；本记录不改那份文件。

| AC | 前提/操作/预期 | 实际结果/证据 | pass/fail/not_run/blocked/not_applicable |
|---|---|---|---|
| AC-01 | 文档状态与 `origin/main` 一致：P7-A1 为 PR #13 合入 `main` @ `6b2dca3`；README 写 S1–S6 + A1 已合入，下一步是 docs/119 §2.1 隔离 OBS 实跑（另授权） | `git log -1` 对 `6b2dca3d84a5a844324012023e0edf20f1a2e8eb` 的说明是 `Merge pull request #13 from yxsj-tst/codex/p7-a1-isolation-acceptance-pack`。`gh pr view 13`：MERGED，mergeCommit 即该 SHA。S1–S6 与 A1 的合并提交在 `origin/main` 祖先中：#5 `9bfeb66`、#6 `508244c`、#7 `1c3f912`、#8 `a38e535`、#9 `57c745f`、#10 `2902c73`、#13 `6b2dca3`。README 与 `P7-A1.md` 的新句子与此一致，并把下一步写成尚未做的 §2.1。 | pass |
| AC-02 | 不宣称 `isolation_pass`、OBS 运行、G2 隔离验收或客户安装已通过；仍保留客户安装另授权，且 P2 真机未关 | README 仍以「客户安装另授权；P2 真机未关。」收句；下一优先写「§2.1 隔离 OBS 实跑（另授权）」与「签名/客户安装另授权」。P7 行写「无 OBS 时最高 `engineering_ready`，不得宣称隔离验收通过；§2.1 实跑与客户安装另授权」。`P7-A1.md` 写「不构成隔离 OBS 验收或客户安装通过」，保留「不宣称 G2 隔离验收通过或客户安装」，以及「未跑隔离 OBS；未签客户安装」「docs/119 §2.1（另授权）」。portable 套件末行 `OBS_runtime_device_delivery=not_run`。 | pass |

- 必跑命令：
  - `git fetch origin main`：pass。
  - `git rev-parse HEAD`：`f10fc3e7ce530a098b20555b7c516288776c9b96`。
  - `git rev-parse origin/main`：`6b2dca3d84a5a844324012023e0edf20f1a2e8eb`。
  - `git diff --name-only origin/main...HEAD`：`README.md`、`docs/engineering/tasks/P7-A1.md`。无 `product/`、无 `contracts/`。
  - `python -B -m unittest discover -s product/tests -p "test_*.py" -v`：Ran 115 tests in 0.040s，OK。
  - `python -B tools/ci/run_checks.py --suite portable`：pass。仓库卫生 669 文件、frozen pins 7；CI 单测 29 OK；portable 向量与契约检查通过。末行 `ci_suite=portable: passed; OBS_runtime_device_delivery=not_run`。
  - `git diff --check origin/main...HEAD`：pass（退出码 0，无输出）。
- 正常/异常/回归、兼容、恢复/隐私检查范围：本 diff 只有两份状态文档。回归覆盖现有 `product/tests` 全套与 portable CI，用来确认文档提交没有带上产品或契约改动后的失败。未启动 OBS，也未做客户安装。
- 未测及原因/缺陷关联：按约束未启动 OBS、GPU、独立窗口或客户安装；这些未被本 diff 宣称为通过。未重放 PR #13 合并当时的 merge-preflight 快照；PR #13 上已有 review pass（comment `7419296615`）、qa pass（`7419297392`）、authorization `approve-merge`（`7419298099`），时间都早于 `mergedAt`。无失败项。
- 当前结论与允许推进范围：**QA pass**。AC-01、AC-02 均通过。只确认这份纯文档状态更新可以进入负责人签收；不代表 OBS/G2/客户机通过，不授权合并或发布。
- 负责人验收/部署授权另行记录：pending。本次 QA 未提交这些文件。
