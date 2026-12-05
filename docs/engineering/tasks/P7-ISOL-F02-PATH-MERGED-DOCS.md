# P7-ISOL-F02-PATH-MERGED-DOCS 合并后任务卡状态

状态：in_progress（独立 review reviewed；QA 待办；合并未授权）

- 用户/问题与可观察目标：把 `P7-ISOL-F02-PATH.md` / README 标为已合并并写上 PR #43 / `dec2a59`，不改产品代码。
- 范围与非目标：仅任务卡与 README；不改 `product/`、`contracts/`、claims 真值语义。
- AC-01：状态 `merged`；含 PR #43 与 tip `dec2a59`；写明 F01+F02 pass、F03–F05 not_run、`isolation_pass=false`。
- AC-02：无产品代码 diff。
- 分支/Issue/PR：`codex/p7-isol-f02-mark-merged` · https://github.com/yxsj-tst/yx-color-workbench/pull/44 · 审查对象 tip `d9ae0fd`
- 作者测试：docs-only；`git diff --name-only origin/main...d9ae0fd` 仅 README 与 `docs/engineering/tasks/`。
- 独立review：reviewed（`P7-ISOL-F02-PATH-MERGED-DOCS-independent-review.md`；evidence `P7-ISOL-F02-PATH-MERGED-DOCS-review.json`；`cursor-review.p7-isol-f02-mark-merged.r44`；审查 tip `d9ae0fd`；open_findings=0）。
- QA记录/版本/结论：QA pass（`P7-ISOL-F02-PATH-MERGED-DOCS-qa.md`；evidence `P7-ISOL-F02-PATH-MERGED-DOCS-qa.json`；`cursor-qa.p7-isol-f02-mark-merged.q44`；QA 前 tip `48f69f0`；portable CI OK；`open_findings=0`）。
- 合并/发布授权：未授权；本记录不构成 `isolation_pass`。
