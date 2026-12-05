# P7-ISOL-F03-PATH QA

- 版本：QA 对象 tip `635975ed45546ff31e5a83b7dc7c3177d2c120a5`（`635975e`）；PR [#45](https://github.com/yxsj-tst/yx-color-workbench/pull/45) 分支 `codex/p7-isol-f03-preview-lifecycle`；`origin/main...HEAD` diff 10 路径、**无 `contracts/`**。
- 环境：本机 Windows 10.0.26300；Python 3.12；portable OBS **30** 位于 `review/runtime-private`；`cwb-grade-command-gpu.dll` SHA256 `2D538574EDF5AA20B67B417887AEB636AD43EBCBDEDA709FF01591857D4A8F4B`（与作者一致）。QA 开始前无非测试 `obs64` 进程。
- 执行者/独立性：独立 QA。`implementation_context`=`cursor-author.p7-isol-f03-path`；review `cursor-review.p7-isol-f03-path.r45`；本 QA `cursor-qa.p7-isol-f03-path.q45`；`independence=independent`。不是作者，也不是独立 reviewer。未改 `product/` 代码，未 merge，未发 GitHub 评论。审查证据 `P7-ISOL-F03-PATH-review.json` 仍为 `decision=pass`、`open_findings=0`（SHA256 `c70a9a841620da0c343752b8901948b6b845bc3785ca01e18c9e599fb292b8cd`），本记录不改该文件。

| AC | 前提/操作/预期 | 实际结果/证据 | pass/fail/not_run/blocked/not_applicable |
|---|---|---|---|
| AC-01 | 仅 `review/runtime-private` portable OBS 30 启动；已有非测试 `obs64` 则拒绝 | QA 前 `obs64` 未运行。`python tools/run_p7_isol_f03_preview_lifecycle.py --run q45a1` exit 0；`p7-isol-f03-q45a1/summary.json` `obs_version=30.0.0`、`obs_exit_code=0`。脚本 portable `obs64` gate 与 review 一致（`tools/run_p7_isol_f03_preview_lifecycle.py` L34–48、L231–232）。 | pass |
| AC-02 | `open_preview_session(with_frame=False)` → `unavailable`/`no_frame`；证据含 `preview_mode`、`capture_id_or_reason` | `observe_no_frame_reason`：`status=unavailable`，`reason=no_frame`，`preview_mode=graded`，`capture_id_or_reason=no_frame`（`summary.json` / `phase-results.json`）。与 review 走读及 `test_ui_preview.py` `test_open_without_frame_is_unavailable_no_frame` 一致。 | pass |
| AC-03 | live 会话被动超时 → `unavailable`/`heartbeat_timeout`（旧帧不得标 live） | `observe_stale_frame_not_live`：`status=unavailable`，`reason=heartbeat_timeout`，`capture_id_or_reason=heartbeat_timeout`。 | pass |
| AC-04 | `reconnect_preview_session` → 新 `session_token`；客户端与 OBS 侧 grade content_hash 相对 baseline 不变 | `reconnect_without_resetting_obs`：`token_changed=true`，`grade_hash_unchanged=true`，`obs_grade_hash_unchanged=true`；`token_before`≠`token_after`。 | pass |
| AC-05 | `close_preview_session` → `unbound`；grade hash 不变；事件日志 `updates` 计数相对 close 前不增 | `close_preview_without_filter_reset`：`reason=unbound`，`capture_id_or_reason=unbound`，`session_token=null`，`obs_updates_delta=0`，`grade_hash_unchanged=true`。 | pass |
| AC-06 | runbook 导出 F03 pass/fail + F01/F02 携带；F04–F05 `not_run`；`isolation_pass=false` | `f03_result=pass`，`isolation_pass=false`，`f04_f05=not_run`；`event_log_ref`→`p7-isol-f03-q45a1/events.json`（UTF-8 校验通过）。导出 `P7-ISOL-F03-authorized-probe.json`：`release_sha=635975e…`，F01 pass（`--f01-summary` `p7-isol-f01-q41a1`）、F02 pass（`p7-isol-f02-q43a1`）、F03 pass、F04–F05 `not_run`。作者 `f03a1` 相位结论与 QA `q45a1` 一致（独立 binding/run_id，同一相位表与 `phase_checks`）。 | pass |
| AC-07 | 无 `contracts/`；portable CI + 产品单测绿 | `git diff origin/main...HEAD -- contracts/` 空。`python -B tools/ci/run_checks.py --suite portable` pass（`P7-ISOL-F03-PATH-qa-portable-ci-run.txt`，UTF-8）。`product/tests` 全量 `test_*.py` → **180 OK**（`P7-ISOL-F03-PATH-qa-unittest-run.txt`）。 | pass |

- 必跑命令：
  - `git pull` tip `635975ed45546ff31e5a83b7dc7c3177d2c120a5`。
  - `python -B -m unittest discover -s product/tests -p test_*.py -q`：180 OK。
  - `python -B tools/ci/run_checks.py --suite portable`：pass。
  - `python tools/run_p7_isol_f03_preview_lifecycle.py --run q45a1`：F03 pass（`P7-ISOL-F03-PATH-qa-f03-run.txt`）。
  - `python tools/export_p7_isol_f03_result.py --summary docs/engineering/evidence/p7-isol-f03-q45a1/summary.json --f01-summary docs/engineering/evidence/p7-isol-f01-q41a1/summary.json --f02-summary docs/engineering/evidence/p7-isol-f02-q43a1/summary.json --portable-ci-ok --windows-ci-ok`（`P7-ISOL-F03-PATH-qa-export-run.txt`）。
- 正常/异常/回归、兼容、恢复/隐私检查范围：本 QA **独立复跑**案例机 F03 全相位（非仅读作者 `f03a1`）。无帧/心跳超时/重连 token/关闭 unbound 与 review 走读一致；grade 稳定性以 baseline `state_hash` 锚定 + 事件 `updates` 计数代理。
- 未测及原因/缺陷关联：F04–F05；OBS 33；`--suite windows` CI（export 仅声明 `windows_ci_ok`，本 QA 未实跑 windows suite）；签名/客户安装；P2 真机。未将 `isolation_pass` 设为 true（任务禁止）。
- 失败：无。
- 当前结论与允许推进范围：**QA pass**（`open_findings=0`）。F03 案例机路径在本机复现通过；不构成顶层 `isolation_pass`、F04–F05 验收、合并或发布授权。
- 负责人验收/部署授权另行记录：未授权。