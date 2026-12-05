# P7-ISOL-F04-PATH review

- 对象commit或patch摘要/原始任务与设计：PR #47（https://github.com/yxsj-tst/yx-color-workbench/pull/47），分支 `codex/p7-isol-f04-backup-restore`。审查 tip `4a9b2abd844ecd50212a595858cb087fa7fc6ecb`，对照 `git diff origin/main...4a9b2ab`、`P7-ISOL-F04-PATH.md`、`P7-ISOL-F04-PATH-review-package.md`、案例机证据 `docs/engineering/evidence/p7-isol-f04-f04a1/` 与 `P7-ISOL-F04-authorized-probe.json`。语义为 docs/119 A2 F04 `backup_restore_b01_b06`（S5 客户备份/恢复），**非** F03 预览/独立窗口路径。
- 执行者/上下文/独立性：implementation `cursor-author.p7-isol-f04-path`；审查 `cursor-review.p7-isol-f04-path.r47`；independent。审查者非作者实现上下文。
- 检查范围（AC符合性/实现正确性）：
  - **AC-01**：`tools/run_p7_isol_f04_backup_restore_b01_b06.py` `_obs_running_from_host` 比对 `review/runtime-private/bin/64bit/obs64.exe` 路径，已有同 portable 实例则 `SystemExit("refusing: portable obs64 already running (AC-01)")`（L46-61、L318-319）。`summary.json`：`obs_version=30.0.0`、`obs_exit_code=0`。
  - **AC-02**：`RuntimeWritePath.connect_write_session` + `WorkbenchUiBridge.commit_grade_to_obs`（L131-156）；`seed_grade.outcome=accepted`，`grade_hash=a7f4370…` 与后续恢复哈希一致。
  - **AC-03**：`build_delivery_backup`（L160-169）、`verify_delivery_backup` + 包 SHA 与 sidecar 一致性（L176-197）；`dual_hash_ok=true`，`backup_sha256=cf0370f8…` 写入 summary 与 `backup.yxcb.sha256`（证据目录 UTF-8 only）。
  - **AC-04**：`RestoreSession.begin_restore` / `commit_restore`（L215-244）；读回 `restore_readback`：`pipe_ok=true`（`known_receipt` + `result_state_hash` 匹配，`restore-readback-pipe.json`）；OBS 退出后 scene filter `yx_cwb.grade_state_sha256` 与 `expected_hash`/`obs_seed_hash` 一致（L556-564）。**诚实限制**：案例机仅一次原生 grade commit；`pre_restore_mutate` 为 client 漂移；`restore_apply_obs.outcome=skipped`/`restored_hash_matches_obs_seed` 时未执行第二次 pipe commit，但 pipe/scene 读回仍对照恢复后 hash（与任务卡「限制」一致）。
  - **AC-05**：`probe_b01_b06_negative_codes`（`tools/p7_isol_f04_negatives.py`）在 runbook 尾声调用；`negative_codes` 非空（7 项），`required_negative` 六码集合为子集（L548-575）；含 `external_hash_mismatch`（坏 sidecar 探针）。B06 为 `simulate_crash_during_apply` + `reopen_after_crash` → `restore_point`，非杀 OBS 进程（与作者披露一致）。
  - **AC-06**：`f04_result=pass`，`isolation_pass=false`，`f05=not_run`；`P7-ISOL-F04-authorized-probe.json`：F01/F02/F03 `pass`（自 prior summary 携带）、F04 `pass`（含 `notes`/`backup_sha256`/`negative_codes`）、F05 `not_run`；`customer_install_authorized=false`；exporter 拒绝 `isolation_pass=true`（`export_p7_isol_f04_result.py` L156-159）。
  - **AC-07**：`git diff origin/main...4a9b2ab` 无 `contracts/`。审查者本地 `python -m unittest discover -s product/tests -p test_*.py` → **183** OK；`python -B tools/ci/run_checks.py --suite portable` → pass。
- 发现：
  - **信息**（非阻塞）：`P7-ISOL-F04-authorized-probe.json` 的 `release_sha` 为 `45483cd`（导出时记录的 base/release SHA），与审查 tip `4a9b2ab` 不一致；案例机 `f04a1` 证据与当前 runner/S5 逻辑一致。
  - **信息**（非阻塞、诚实边界）：完整 `.yxcb` 包在 `review/runtime-private/p7-isol-f04-f04a1/backup.yxcb`；Git 证据树仅 sidecar/JSON。负例 B01–B06 为内存 S5 合成探针，不重启 OBS。未签名、未客户安装、F05/OBS33 未声称。
- 修复复核与版本：无待修复阻塞项。结论针对 tip `4a9b2ab`。
- 未检查/未测及原因：未重跑案例机 `run_p7_isol_f04_backup_restore_b01_b06.py`、未重建 OBS portable/DLL。未验证 `windows` CI suite（作者导出时 `--windows-ci-ok`）。未发 GitHub 评论，未授权合并。
- 结论：**reviewed**（decision=pass，open_findings=0）。不代替 QA，也不构成合并、签名、客户安装或 `isolation_pass` 授权。