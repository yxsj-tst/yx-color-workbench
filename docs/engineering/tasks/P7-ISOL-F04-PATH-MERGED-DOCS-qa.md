# P7-ISOL-F04-PATH-MERGED-DOCS QA

- 版本：PR [#48](https://github.com/yxsj-tst/yx-color-workbench/pull/48)；分支 `codex/p7-isol-f04-mark-merged`；作者实现 tip `870083ce51f8094b4f8cf682b28a0a2fdeeab9b8`（`870083c`）；base `81135ee6222d170d2d44891d646b8ed51b83c171`（PR #47 merge，`origin/main` tip）；QA 核对 tip `87c7c65756bb3eb86ab41c1812e831906bcb2275`（`87c7c65`，含独立 review；同会话旧 QA 证据由本独立复验记录替代）。`origin/main...87c7c65` 仅 README 与 `docs/`，**无 `product/`、`contracts/`**。
- 环境：本机 Windows 10.0.26300；Python 3.12；只读 git 走查 + portable CI（UTF-8 日志）；未启动 OBS / 案例机 F04 重跑。
- 执行者/独立性：独立 QA。`implementation_context`=`cursor-author.p7-isol-f04-mark-merged`；review `cursor-review.p7-isol-f04-mark-merged.r48`；本 QA `cursor-qa.p7-isol-f04-mark-merged.q48b`；`independence=independent`。不是作者，也不是独立 reviewer。审查证据 `P7-ISOL-F04-PATH-MERGED-DOCS-review.json` 仍为 `decision=pass`、`open_findings=0`（SHA256 `36f3d6b6784f131d5b20cb8221a87e2ee4b9dc1a648cafd7ceb5f7286c583276`，本机复算一致），本记录不改该文件。未 merge，未发 GitHub 评论。

| AC | 前提/操作/预期 | 实际结果/证据 | pass/fail/not_run/blocked/not_applicable |
|---|---|---|---|
| AC-01 | `P7-ISOL-F04-PATH.md` 与 README：`merged`；含 PR #47 与 `81135ee`；F01–F04 pass、`isolation_pass=false`、F05 `not_run`；下一优先不为 F04 | `P7-ISOL-F04-PATH.md` L3：`merged（PR #47 → main @ 81135ee`）。README L5：案例机 F01–F04 已合入（OBS 30），`isolation_pass` 仍 false，F05 仍 not_run；下一优先 P2 真机关单（非 F04）。README L25：F04 已合入 `PR #47 → 81135ee`；OBS 30 F01–F04 pass，F05 not_run，`isolation_pass` 仍 false。`git merge-base --is-ancestor 81135ee origin/main` → 0。 | pass |
| AC-02 | `git diff origin/main...HEAD` 无产品代码；无 `product/`、`contracts/` | `git diff origin/main...87c7c65 --name-only`：`README.md`、`docs/engineering/tasks/P7-ISOL-F04-PATH.md`、`docs/engineering/tasks/P7-ISOL-F04-PATH-MERGED-DOCS*.md`、`docs/engineering/evidence/P7-ISOL-F04-PATH-MERGED-DOCS-{review,qa}.json`、`docs/engineering/evidence/P7-ISOL-F04-PATH-MERGED-DOCS-qa-portable-ci-run.txt`。`git diff origin/main...87c7c65 -- product/ contracts/` 空。 | pass |

- 必跑/辅助命令：
  - `git fetch origin`；核对 `origin/main` = `81135ee`。
  - `git diff origin/main...87c7c65 --name-only` / `-- product/ contracts/`（见 AC-02）。
  - `python -B tools/ci/run_checks.py --suite portable`：pass（`P7-ISOL-F04-PATH-MERGED-DOCS-qa-portable-ci-run.txt`，UTF-8；`ci_suite=portable: passed; OBS_runtime_device_delivery=not_run`）。
- 正常/异常/回归、兼容、恢复/隐私检查范围：G0 文档状态核对；`P7-ISOL-F04-authorized-probe.json` 不在 PR diff 内，claims 真值语义未改。
- 未测及原因/缺陷关联：未重跑案例机 F01–F04、未读 probe JSON 字节（文档刀范围）。F05 isolation 仍 not_run。
- 失败：无。
- 当前结论与允许推进范围：**QA pass**（`open_findings=0`）。证据可留在 PR #48；不构成 `isolation_pass`、合并或发布授权。
- 负责人验收/部署授权另行记录：未授权。