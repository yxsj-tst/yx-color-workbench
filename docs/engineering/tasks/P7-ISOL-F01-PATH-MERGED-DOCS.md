# P7-ISOL-F01-PATH-MERGED-DOCS 合并后任务卡状态

状态：ready_to_merge（独立 review reviewed；QA pass；合并未授权）

- 用户/问题与可观察目标：把 `P7-ISOL-F01-PATH.md` / README 标为已合并并写上 PR #41 / `fb28947`，不改产品代码。
- 范围与非目标：仅任务卡与 README；不改 `product/`、`contracts/`、claims 真值语义。
- AC-01：状态 `merged`；含 PR #41 与 tip `fb28947`；写明 F01 pass、F02–F05 not_run、`isolation_pass=false`。
- AC-02：无产品代码 diff。
- 分支/Issue/PR：`codex/p7-isol-f01-mark-merged` · https://github.com/yxsj-tst/yx-color-workbench/pull/42 · 审查对象 tip `4a61490`
- 作者测试：docs-only；`git diff --name-only origin/main...4a61490` 仅 README 与 `docs/engineering/tasks/`。
- 独立review：reviewed（`P7-ISOL-F01-PATH-MERGED-DOCS-independent-review.md`；evidence `P7-ISOL-F01-PATH-MERGED-DOCS-review.json`；`cursor-review.p7-isol-f01-mark-merged.r42`；审查 tip `4a61490`；open_findings=0）。
- QA记录/版本/结论：QA pass（`P7-ISOL-F01-PATH-MERGED-DOCS-qa.md`；evidence `P7-ISOL-F01-PATH-MERGED-DOCS-qa.json`；`cursor-qa.p7-isol-f01-mark-merged.q42`；QA 前 tip `748efa3`；portable CI OK；`open_findings=0`）。
- 合并/发布授权：未授权；本记录不构成 `isolation_pass`。