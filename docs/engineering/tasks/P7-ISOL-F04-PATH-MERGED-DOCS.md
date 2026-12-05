# P7-ISOL-F04-PATH-MERGED-DOCS 合并后任务卡状态

状态：in_progress（作者完成；独立 review/QA/合并待办）

- 用户/问题与可观察目标：把 `P7-ISOL-F04-PATH.md` / README 标为已合并并写上 PR #47 / `81135ee`，不改产品代码。
- 范围与非目标：仅任务卡与 README；不改 `product/`、`contracts/`、claims 真值语义。
- AC-01：状态 `merged`；含 PR #47 与 tip `81135ee`；写明 F01–F04 pass、F05 not_run、`isolation_pass=false`。
- AC-02：无产品代码 diff。
- 分支/Issue/PR：`codex/p7-isol-f04-mark-merged` · https://github.com/yxsj-tst/yx-color-workbench/pull/48 · tip 以 PR head 为准
- 作者测试：docs-only；`git diff --name-only origin/main...HEAD` 仅 README 与 `docs/engineering/tasks/`。
- 独立review：reviewed（`P7-ISOL-F04-PATH-MERGED-DOCS-independent-review.md`；evidence `P7-ISOL-F04-PATH-MERGED-DOCS-review.json`；`cursor-review.p7-isol-f04-mark-merged.r48`；审查 tip `870083c`；open_findings=0）。
- QA记录/版本/结论：QA pass（`P7-ISOL-F04-PATH-MERGED-DOCS-qa.md`；evidence `P7-ISOL-F04-PATH-MERGED-DOCS-qa.json`；`cursor-qa.p7-isol-f04-mark-merged.q48b`；QA 前 tip `87c7c65`；portable CI OK（UTF-8）；`open_findings=0`）。
- 合并/发布授权：未授权；本记录不构成 `isolation_pass`。
