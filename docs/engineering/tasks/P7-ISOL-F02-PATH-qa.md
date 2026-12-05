# P7-ISOL-F02-PATH QA

- 版本：QA 对象 tip `21711a3bc6e9322a9d09749b18315d3ca84b07fa`（`21711a3`）；PR [#43](https://github.com/yxsj-tst/yx-color-workbench/pull/43) 分支 `codex/p7-isol-f02-disconnect-write-gate`；`origin/main...HEAD` diff 13 路径、**无 `contracts/`**。
- 环境：本机 Windows 10.0.26300；Python 3.12；portable OBS **30** 位于 `review/runtime-private`；`cwb-grade-command-gpu.dll` SHA256 `C34E6F8339F18FB29C1F7370B90505396A9E23D50C41537C5CEA405B79DA9CD8`（与作者一致）。QA 开始前无非测试 `obs64` 进程。
- 执行者/独立性：独立 QA。`implementation_context`=`cursor-author.p7-isol-f02-path`；review `cursor-review.p7-isol-f02-path.r43`；本 QA `cursor-qa.p7-isol-f02-path.q43`；`independence=independent`。不是作者，也不是独立 reviewer。未改 `product/` 代码，未 merge，未发 GitHub 评论。审查证据 `P7-ISOL-F02-PATH-review.json` 仍为 `decision=pass`、`open_findings=0`（SHA256 `7280802c33dace9b77eecdb08d4c522b57e292e469a0e1d64358aecd0002ef4b`），本记录不改该文件。

| AC | 前提/操作/预期 | 实际结果/证据 | pass/fail/not_run/blocked/not_applicable |
|---|---|---|---|
| AC-01 | 仅 `review/runtime-private` portable OBS 30 启动；已有非测试 `obs64` 则拒绝 | QA 前 `obs64` 未运行。`python tools/run_p7_isol_f02_disconnect_write_gate.py --run q43a1` exit 0；`p7-isol-f02-q43a1/summary.json` `obs_version=30.0.0`、`obs_exit_code=0`。脚本 portable `obs64` gate 与 review 一致（`tools/run_p7_isol_f02_disconnect_write_gate.py` L33–48、L148–151）。 | pass |
| AC-02 | pipe 关闭且 shell 断线后 `commit_grade_to_obs` → S1 `rejected`，`reason=disconnected`，无原生 submit | `disconnect_reject`：`outcome=rejected`，`reason=disconnected`（`phase-results.json`）。`p7-isol-f02-q43a1/events.json` 断线阶段 `journal_save` `native_receipts=0`。行为与 `WorkbenchUiBridge` / `RuntimeWritePath` 及单测 `test_runtime_path_commit_skips_native_when_disconnected` 一致（review 已走读）。 | pass |
| AC-03 | 重连 pipe 但未目标/信号重确认 → `rejected`，`reason=target_unconfirmed` | `reconnect_without_confirm`：`outcome=rejected`，`reason=target_unconfirmed`（`summary.json` / `phase-results.json`）。 | pass |
| AC-04 | 重连并完成目标/信号重确认后 → `accepted` | `reconnect_reconfirm`：`outcome=accepted`，`reason=awaiting_save_confirmation`。 | pass |
| AC-05 | `set_target(confirmed=False)` 后 commit 保持 `rejected` 直至再次确认 | `target_unconfirmed`：`outcome=rejected`，`reason=target_unconfirmed`。 | pass |
| AC-06 | runbook 导出 F02 pass/fail + `event_log_ref`；F01 pass 携带；F03–F05 `not_run`；`isolation_pass=false` | `f02_result=pass`，`isolation_pass=false`，`f03_f05=not_run`；`event_log_ref`→`p7-isol-f02-q43a1/events.json`（UTF-8 校验通过）。导出 `P7-ISOL-F02-authorized-probe.json`：`release_sha=21711a3…`，F01 pass（`--f01-summary` `p7-isol-f01-q41a1`）、F02 pass、F03–F05 `not_run`。作者 `f02a1` 相位结论与 QA `q43a1` 一致（独立 binding/run_id，同一相位表）。 | pass |
| AC-07 | 无 `contracts/`；portable CI + 产品单测绿 | `git diff origin/main...HEAD -- contracts/` 空。`python -B tools/ci/run_checks.py --suite portable` pass（`P7-ISOL-F02-PATH-qa-portable-ci-run.txt`）。`product/tests` 全量 `test_*.py` → **180 OK**（`P7-ISOL-F02-PATH-qa-unittest-run.txt`）。 | pass |

- 必跑命令：
  - `git pull` tip `21711a3bc6e9322a9d09749b18315d3ca84b07fa`。
  - `python -B -m unittest discover -s product/tests -p test_*.py -q`：180 OK。
  - `python -B tools/ci/run_checks.py --suite portable`：pass。
  - `python tools/run_p7_isol_f02_disconnect_write_gate.py --run q43a1`：F02 pass（`P7-ISOL-F02-PATH-qa-f02-run.txt`）。
  - `python tools/export_p7_isol_f02_result.py --summary docs/engineering/evidence/p7-isol-f02-q43a1/summary.json --f01-summary docs/engineering/evidence/p7-isol-f01-q41a1/summary.json --portable-ci-ok --windows-ci-ok`（`P7-ISOL-F02-PATH-qa-export-run.txt`）。
- 正常/异常/回归、兼容、恢复/隐私检查范围：本 QA **独立复跑**案例机 F02 全相位（非仅读作者 `f02a1`）。断线/未确认/重确认门禁与 review 走读一致；commit 仍映射 `awaiting_save_confirmation`，`write_gate=blocked` 诚实记录。
- 未测及原因/缺陷关联：F03–F05；OBS 33；`--suite windows` CI；签名/客户安装；P2 真机。未将 `isolation_pass` 设为 true（任务禁止）。
- 失败：无。
- 当前结论与允许推进范围：**QA pass**（`open_findings=0`）。F02 案例机路径在本机复现通过；不构成顶层 `isolation_pass`、F03–F05 验收、合并或发布授权。
- 负责人验收/部署授权另行记录：未授权。