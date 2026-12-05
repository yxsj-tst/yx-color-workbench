# P7-ISOL-F03-PATH-MERGED-DOCS QA

- 版本：PR [#46](https://github.com/yxsj-tst/yx-color-workbench/pull/46)；分支 `codex/p7-isol-f03-mark-merged`；作者实现 tip `0421c03d16242c8abdd16d4f53071c0b0b1a0f3b`（`0421c03`）；base `034e9e688bd64a961c21da06f9cfc7c437bad3fd`（PR #45 merge）；QA 拉取 tip `9ae4b537bbea0cae0144466b969126a1973eda4c`（`9ae4b53`，含独立 review 提交）。`origin/main...9ae4b53` 仅 README 与 `docs/`（含 review 证据路径），**无 `product/`、`contracts/`**。
- 环境：本机 Windows 10.0.26300；Python 3.12；只读 git 走查 + portable CI；未启动 OBS / 案例机 F03 重跑。
- 执行者/独立性：独立 QA。`implementation_context`=`cursor-author.p7-isol-f03-mark-merged`；review `cursor-review.p7-isol-f03-mark-merged.r46`；本 QA `cursor-qa.p7-isol-f03-mark-merged.q46`；`independence=independent`。不是作者，也不是独立 reviewer。审查证据 `P7-ISOL-F03-PATH-MERGED-DOCS-review.json` 仍为 `decision=pass`、`open_findings=0`（SHA256 `3da53df7f7eb5cc84ab7c9face2de64501a86886e63a9595141df40a1e029494`），本记录不改该文件。未 merge，未发 GitHub 评论。

| AC | 前提/操作/预期 | 实际结果/证据 | pass/fail/not_run/blocked/not_applicable |
|---|---|---|---|
| AC-01 | `P7-ISOL-F03-PATH.md` 与 README：`merged`；含 PR #45 与 `034e9e6`；F01+F02+F03 pass、`isolation_pass=false`、F04–F05 `not_run` | 任务卡状态 `merged`；合并句 PR #45 → `main` @ `034e9e6`（`origin/main` 首提交为该 merge）。README 开篇：案例机 F01+F02+F03 产品路径已合入（OBS 30）；`isolation_pass` 仍 false；F04–F05 仍 not_run。P7 里程碑含 `PR #45 → 034e9e6` 与同义隔离边界（OBS 30 F01+F02+F03 pass，F04–F05 not_run，`isolation_pass` 仍 false）。未把 F03 pass 写成 `isolation_pass` 或关闭 F04–F05。 | pass |
| AC-02 | `git diff origin/main...HEAD` 无产品代码；无 `product/`、`contracts/` | `--name-only`：`README.md`、`docs/engineering/tasks/P7-ISOL-F03-PATH.md`、`docs/engineering/tasks/P7-ISOL-F03-PATH-MERGED-DOCS*.md`、`docs/engineering/evidence/P7-ISOL-F03-PATH-MERGED-DOCS-review.json`。`git diff origin/main...HEAD -- product/ contracts/` 空。 | pass |

- 必跑/辅助命令：
  - `git pull` tip `9ae4b53`。
  - `git diff origin/main...HEAD --name-only`：docs-only（见上）。
  - `python -B tools/ci/run_checks.py --suite portable`：pass（`P7-ISOL-F03-PATH-MERGED-DOCS-qa-portable-ci-run.txt` UTF-8；`OBS_runtime_device_delivery=not_run`）。
- 正常/异常/回归、兼容、恢复/隐私检查范围：G0 文档状态核对；未改写 `P7-ISOL-F03-authorized-probe.json` 或 claims 真值语义。
- 未测及原因/缺陷关联：未重跑案例机 F03、未读 probe JSON 字节（文档刀范围）。F04–F05 isolation 仍 not_run。
- 失败：无。
- 当前结论与允许推进范围：**QA pass**（`open_findings=0`）。证据可留在 PR #46；不构成 `isolation_pass`、合并或发布授权。
- 负责人验收/部署授权另行记录：未授权。