# P7-SCOPE-CASE-MACHINE-MERGED-DOCS 合并后任务卡状态

状态：in_progress（独立 review reviewed；QA 待办）

- 用户/问题与可观察目标：把 `P7-SCOPE-CASE-MACHINE.md` / README 标为已合并并写上 PR #39 / `6632fb2`，不改产品代码。
- 范围与非目标：仅任务卡与 README；不改 `product/`、`contracts/`、claims。
- AC-01：状态 `merged`；含 PR #39 与 tip `6632fb2`；保留 `isolation_pass=false` 与案例机范围（不推进签名/客户安装）。
- AC-02：无产品代码 diff。
- 分支/Issue/PR：`codex/p7-scope-case-machine-mark-merged` · https://github.com/yxsj-tst/yx-color-workbench/pull/40 · 审查对象 tip `7226e2d`
- 作者测试：docs-only；`git diff --name-only origin/main...7226e2d` 仅 `README.md` 与 `docs/engineering/tasks/`。
- 独立review：reviewed（`P7-SCOPE-CASE-MACHINE-MERGED-DOCS-independent-review.md`；evidence `P7-SCOPE-CASE-MACHINE-MERGED-DOCS-review.json`；`cursor-review.p7-scope-case-machine-mark-merged.r40`；审查 tip `7226e2d`；open_findings=0）。
- QA记录/版本/结论：QA pass（`P7-SCOPE-CASE-MACHINE-MERGED-DOCS-qa.md`；evidence `P7-SCOPE-CASE-MACHINE-MERGED-DOCS-qa.json`；`cursor-qa.p7-scope-case-machine-mark-merged.q40`；`open_findings=0`）。
- 合并/发布授权：未授权；本记录不合并本 PR，不发签收评论。
