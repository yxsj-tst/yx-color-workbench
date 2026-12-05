# P7-ISOL-F02-PATH-MERGED-DOCS QA

- 版本：PR [#44](https://github.com/yxsj-tst/yx-color-workbench/pull/44)；分支 `codex/p7-isol-f02-mark-merged`；作者实现 tip `d9ae0fdaa35afc7bde7acac5b0d2233ce14a1656`（`d9ae0fd`）；base `dec2a599f72e95941aed600045c6d2bce980c09b`（PR #43 merge）；QA 拉取 tip `48f69f0ed65d57640b4b6efb1a5c52bd1b266baa`（`48f69f0`，含独立 review 提交）。`origin/main...48f69f0` 仅 README 与 `docs/`（含 review 证据路径），**无 `product/`、`contracts/`**。
- 环境：本机 Windows 10.0.26300；Python 3.12；只读 git 走查 + portable CI；未启动 OBS / 案例机 F02 重跑。
- 执行者/独立性：独立 QA。`implementation_context`=`cursor-author.p7-isol-f02-mark-merged`；review `cursor-review.p7-isol-f02-mark-merged.r44`；本 QA `cursor-qa.p7-isol-f02-mark-merged.q44`；`independence=independent`。不是作者，也不是独立 reviewer。审查证据 `P7-ISOL-F02-PATH-MERGED-DOCS-review.json` 仍为 `decision=pass`、`open_findings=0`（SHA256 `ef3d6a0a8d93d9404193677e94436753a849b5bb6a20ec48cc795c7ef5fa4139`），本记录不改该文件。未 merge，未发 GitHub 评论。

| AC | 前提/操作/预期 | 实际结果/证据 | pass/fail/not_run/blocked/not_applicable |
|---|---|---|---|
| AC-01 | `P7-ISOL-F02-PATH.md` 与 README：`merged`；含 PR #43 与 `dec2a59`；F01+F02 pass、`isolation_pass=false`、F03–F05 `not_run` | 任务卡状态 `merged`；合并句 PR #43 → `main` @ `dec2a59`（`origin/main` 首提交为该 merge）。README 开篇：案例机 F01+F02 产品路径已合入（OBS 30）；`isolation_pass` 仍 false；F03–F05 仍 not_run。P7 里程碑含 `PR #43 → dec2a59` 与同义隔离边界（OBS 30 F01+F02 pass，F03–F05 not_run，`isolation_pass` 仍 false）。未把 F01+F02 pass 写成 `isolation_pass` 或关闭 F03–F05。 | pass |
| AC-02 | `git diff origin/main...HEAD` 无产品代码；无 `product/`、`contracts/` | `--name-only`：`README.md`、`docs/engineering/tasks/P7-ISOL-F02-PATH.md`、`docs/engineering/tasks/P7-ISOL-F02-PATH-MERGED-DOCS*.md`、`docs/engineering/evidence/P7-ISOL-F02-PATH-MERGED-DOCS-review.json`。`git diff origin/main...HEAD -- product/ contracts/` 空。 | pass |

- 必跑/辅助命令：
  - `git pull` tip `48f69f0`。
  - `git diff origin/main...HEAD --name-only`：docs-only（见上）。
  - `python -B tools/ci/run_checks.py --suite portable`：pass（`P7-ISOL-F02-PATH-MERGED-DOCS-qa-portable-ci-run.txt` UTF-8；`OBS_runtime_device_delivery=not_run`）。
- 正常/异常/回归、兼容、恢复/隐私检查范围：G0 文档状态核对；未改写 `P7-ISOL-F02-authorized-probe.json` 或 claims 真值语义。
- 未测及原因/缺陷关联：未重跑案例机 F02、未读 probe JSON 字节（文档刀范围）。F03–F05 isolation 仍 not_run。
- 失败：无。
- 当前结论与允许推进范围：**QA pass**（`open_findings=0`）。证据可留在 PR #44；不构成 `isolation_pass`、合并或发布授权。
- 负责人验收/部署授权另行记录：未授权。