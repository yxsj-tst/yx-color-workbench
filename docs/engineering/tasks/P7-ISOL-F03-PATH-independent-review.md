# P7-ISOL-F03-PATH review

- 对象commit或patch摘要/原始任务与设计：PR #45（https://github.com/yxsj-tst/yx-color-workbench/pull/45），分支 `codex/p7-isol-f03-preview-lifecycle`。审查 tip `d66b3e469ca95c55a8d36395895d25f357e4078e`，对照 `git diff origin/main...d66b3e4`、`P7-ISOL-F03-PATH.md`、`P7-ISOL-F03-PATH-review-package.md`、案例机证据 `docs/engineering/evidence/p7-isol-f03-f03a1/` 与 `P7-ISOL-F03-authorized-probe.json`。
- 执行者/上下文/独立性：implementation `cursor-author.p7-isol-f03-path`；审查 `cursor-review.p7-isol-f03-path.r45`；independent。审查者非作者实现上下文。
- 检查范围（AC符合性/实现正确性）：
  - **AC-01**：`tools/run_p7_isol_f03_preview_lifecycle.py` 在 `review/runtime-private` 下比对运行中 `obs64.exe` 可执行路径，已有同 portable 实例则 `SystemExit` 拒绝（L34-48、L231-232）。`summary.json` 记录 OBS 30.0.0、`obs_pid`、`obs_exit_code=0`。
  - **AC-02**：runbook 阶段 `open_preview_session(with_frame=False)` → `observe_no_frame_reason`：`status=unavailable`，`reason=no_frame`，`preview_mode=graded`，`capture_id_or_reason=no_frame`（summary、phase-results）。与 `WorkbenchUiBridge.open_preview_session` + S4 一致；单测 `test_open_without_frame_is_unavailable_no_frame`（`test_ui_preview.py`）。
  - **AC-03**：live open 后被动时钟越过 `DEFAULT_HEARTBEAT_TIMEOUT_MS` → `preview_snapshot`：`unavailable`/`heartbeat_timeout`（L166-174）；单测 `test_heartbeat_timeout_marks_unavailable`。
  - **AC-04**：`reconnect_preview_session` 产出 `token_changed=true`；`grade_hash_unchanged` 与 `obs_grade_hash_unchanged`（事件 `updates` 相对 baseline 不增，代理 OBS state 稳定）均为 true（summary phases、`metrics.grade_hash_anchor`）。
  - **AC-05**：`close_preview_session` → `unavailable`/`unbound`，`session_token=null`；`grade_hash_unchanged`；`obs_updates_delta=0`（L199-214、phase_checks）。`close_preview_session` 仅清 texture + S4 close，不调用 `commit_grade_to_obs`（`bridge.py` L196-200）。
  - **AC-06**：`f03_result=pass`，`isolation_pass=false`，`f04_f05=not_run`；`P7-ISOL-F03-authorized-probe.json` 中 F01/F02 `pass`（自 `--f01-summary`/`--f02-summary` 携带）、F03 `pass`、F04/F05 `not_run`，`event_log_ref` 指向 `events.json`（UTF-8 JSON 包装）。
  - **AC-07**：`git diff origin/main...d66b3e4` 无 `contracts/` 路径（仅 evidence、task 文档、F03 runner/exporter）。审查者本地 `python -m unittest discover -s product/tests -p test_*.py` → **180** OK；`python -B tools/ci/run_checks.py --suite portable` → pass。
- 发现：
  - **信息**（非阻塞）：`P7-ISOL-F03-authorized-probe.json` 的 `release_sha` 为 `2dc8ed8`（导出时 HEAD），与审查 tip `d66b3e4` 不一致；案例机 `f03a1` 证据与当前 bridge/S4/runner 逻辑一致，E01 仅反映导出时记录的 SHA。
  - **信息**（非阻塞）：OBS grade 稳定性在 runner 中以事件日志 `updates` 峰值代理，而非每步重读 pipe state_hash；与任务卡「限制」一致，满足 AC-04/05 的可观察代理定义。
- 修复复核与版本：无待修复阻塞项。结论针对 tip `d66b3e4`。
- 未检查/未测及原因：未重跑案例机 F03（`run_p7_isol_f03_preview_lifecycle.py`）、未重建 OBS portable/DLL、未重导 probe。未验证 `windows` CI suite（作者导出时 `--windows-ci-ok`）。未发 GitHub 评论，未授权合并。
- 结论：**reviewed**（decision=pass，open_findings=0）。不代替 QA，也不构成合并或发布授权。