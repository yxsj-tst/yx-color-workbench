# P7-ISOL-F02-PATH review

- 对象commit或patch摘要/原始任务与设计：PR #43（https://github.com/yxsj-tst/yx-color-workbench/pull/43），分支 `codex/p7-isol-f02-disconnect-write-gate`。审查 tip `117a8d01887473c373b346116e4b8b258180663d`，对照 `git diff origin/main...117a8d0`、`P7-ISOL-F02-PATH.md`、`P7-ISOL-F02-PATH-review-package.md`、案例机证据 `docs/engineering/evidence/p7-isol-f02-f02a1/` 与 `P7-ISOL-F02-authorized-probe.json`。
- 执行者/上下文/独立性：implementation `cursor-author.p7-isol-f02-path`；审查 `cursor-review.p7-isol-f02-path.r43`；independent。审查者非作者实现上下文。
- 检查范围（AC符合性/实现正确性）：
  - **AC-01**：`tools/run_p7_isol_f02_disconnect_write_gate.py` 在 `review/runtime-private` 下比对运行中 `obs64.exe` 可执行路径，已有同 portable 实例则 `SystemExit` 拒绝（L33-48、L148-151）。`summary.json` / `phase-results.json` 记录 OBS 30、`obs_pid` 与干净退出。
  - **AC-02**：`WorkbenchUiBridge.commit_grade_to_obs` 在 `can_write_obs` 关闭时返回 `gate_rejected_grade_submit`，不进入 `submit_grade_state_hash`（`product/yx_cwb_ui/bridge.py` L332-340）。`RuntimeWritePath.submit_grade_state_hash` 对 `evaluate_write_gate` 失败同样早退（`runtime_path.py` L158-164）。单测 `test_runtime_path_commit_skips_native_when_disconnected` 用 FakeClient 断言无 `send_json`。案例机 `disconnect_reject`：`outcome=rejected`，`reason=disconnected`；事件日志 `journal_save` 在关断阶段 `native_receipts=0`。
  - **AC-03**：重连 pipe 且 `set_connection(True)` 但未 `set_target`/`set_signal` 重确认时 `reconnect_without_confirm`：`reason=target_unconfirmed`，`outcome=rejected`（`summary.json`、runbook phase L115-121）。
  - **AC-04**：`_confirm_grade_ready` 后 `reconnect_reconfirm`：`outcome=accepted`，`reason=awaiting_save_confirmation`（phase-results、events 含成功 native 路径 generation）。
  - **AC-05**：`set_target(confirmed=False)` 后 `target_unconfirmed` 阶段保持 `rejected` / `target_unconfirmed`（L131-136、summary）。
  - **AC-06**：`f02_result=pass`，`isolation_pass=false`，`f03_f05=not_run`；`P7-ISOL-F02-authorized-probe.json` 中 F01 `pass`（自 `--f01-summary` 携带）、F02 `pass`、F03–F05 `not_run`，`event_log_ref` 指向 `events.json`（UTF-8 JSON 包装）。
  - **AC-07**：`git diff origin/main...117a8d0` 无 `contracts/` 路径。审查者本地 `python -m unittest discover -s product/tests -p test_*.py` → **180** OK；`python -B tools/ci/run_checks.py --suite portable` → pass。
- 发现：
  - **信息**（非阻塞）：`runtime_path.py` 重复导入 `RESULT_SCHEMA`（L11-12）；文件末行缺换行。
  - **信息**（非阻塞）：`P7-ISOL-F02-authorized-probe.json` 的 `release_sha` 为 `c794c0b`（合入前 main），与实现 tip `117a8d0` 不一致；案例机 `f02a1` 证据与当前 bridge/runtime 逻辑一致，E01 仅反映导出时记录的 SHA。
- 修复复核与版本：无待修复阻塞项。结论针对 tip `117a8d0`。
- 未检查/未测及原因：未重跑案例机 F02（`run_p7_isol_f02_disconnect_write_gate.py`）、未重建 OBS portable、未重导 probe。未验证 `windows` CI suite。未发 GitHub 评论，未授权合并。
- 结论：**reviewed**（decision=pass，open_findings=0）。不代替 QA，也不构成合并或发布授权。