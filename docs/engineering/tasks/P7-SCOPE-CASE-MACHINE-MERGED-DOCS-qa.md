# P7-SCOPE-CASE-MACHINE-MERGED-DOCS QA

- 版本commit/产物hash、环境：PR #40；作者实现 tip `c2ed2deebea0920f0736573e89911207396412b1`（README + 任务卡 merged 标记）、审查包 tip `7226e2d14c8610eabb69045a1f8bb30f5247db68`；独立审查 tip `72655a80e634ade6b60a152c5ec3af89cb88233b`；`origin/main` = `6632fb26807233ec0389c86fc7ae158ac23dbf4f`（PR #39 merge）。本机 git 只读核对 + portable CI；无 OBS/GPU。
- 执行者/独立性：独立 QA（非作者、非本 PR 独立审查执行者）。`implementation_context` = `cursor-author.p7-scope-case-machine-mark-merged`；本 QA `context` = `cursor-qa.p7-scope-case-machine-mark-merged.q40`。审查证据 `P7-SCOPE-CASE-MACHINE-MERGED-DOCS-review.json`（tip `72655a8`）`decision=pass`、`open_findings=0`；SHA256 `886CB07B31E3F47CE9473C1A3ACF2B83E78E825664D918AC978975C8A6AA5139` 已核对。未改 `review.json`；未启动 OBS；未执行客户安装或签名采购。

| AC | 前提/操作/预期 | 实际结果/证据 | pass/fail/not_run/blocked/not_applicable |
|---|---|---|---|
| AC-01 | 读 `P7-SCOPE-CASE-MACHINE.md` 与 README。状态为 `merged`；含 PR #39 与 merge commit `6632fb2`；保留 `isolation_pass=false`、案例机范围（不推进签名/客户安装），不把 F01–F05 / 客户交付写成已关。 | `P7-SCOPE-CASE-MACHINE.md` 状态 `merged（PR #39 → main @ 6632fb2，2026-12-05）`；合并/发布授权句写明**不构成** `isolation_pass` / F01–F05 / 签名采购 / 客户安装；未验证项保留。README L5：`isolation_pass` 仍 false；2026-12-05 负责人确认本机=案例机、不推进签名/客户安装。README L25：案例机范围收口已合入（PR #39 → `6632fb2`）；F01–F05 仍 not_run、无 isolation_pass。 | pass |
| AC-02 | `git diff origin/main...HEAD --name-only` 不含 `product/` 与 `contracts/`。 | 变更仅 `README.md` 与 `docs/engineering/`（任务卡、审查包、evidence）；无产品代码路径。 | pass |

- 必跑命令（G0）：
  - `git diff --name-only origin/main...7226e2d`：`README.md`、`docs/engineering/tasks/P7-SCOPE-CASE-MACHINE.md`、`docs/engineering/tasks/P7-SCOPE-CASE-MACHINE-MERGED-DOCS.md`、`docs/engineering/tasks/P7-SCOPE-CASE-MACHINE-MERGED-DOCS-review-package.md`。
  - `git diff --check origin/main...HEAD`：pass。
  - `python -B tools/ci/run_checks.py --suite portable`：pass；末行 `ci_suite=portable: passed; OBS_runtime_device_delivery=not_run`。
- 正常/异常/回归、兼容、恢复/隐私检查范围：G0 文档走查；核对 merged 状态句、PR/commit 引用，未把 F01–F05、客户安装或签名写成已关。无客户数据、无持久化。
- 未测及原因/缺陷关联：未跑 `windows` 套件（G0 文档刀；portable 已绿）。未启动 OBS。F01–F05 / `isolation_pass` / P2 真机仍 not_run（上游交接）。开放缺陷 0。
- 当前结论：**QA pass**。证据可留在 PR #40。**不授权合并、发布、`isolation_pass`、签名采购或客户安装。**
- 负责人验收/部署授权另行记录：未合并 PR #40，未发 GitHub 签收评论。