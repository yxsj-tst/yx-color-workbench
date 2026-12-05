# P7-ISOL-F02-PATH 案例机 F02 断线/重连写门禁

状态：merged（PR #43 → `main` @ `dec2a59`，2026-12-05）

- 用户/问题与可观察目标：在本机案例机上证明 docs/119 §2.1.2（A2 F02）：断线或切换目标后写入停止；重连并重新确认前不得写；重确认后写入恢复。产品路径经 `WorkbenchUiBridge.commit_grade_to_obs` 与 `RuntimeWritePath`，**不得**在门禁关闭时调用原生 `submit`。
- 范围与非目标：
  - 范围：OBS **30** portable；pipe 关闭 + shell 断线；重连未确认/已确认对比；`set_target(confirmed=False)` 阻断；A2 runbook F02 诚实 pass/fail；`isolation_pass=false`；F01 证据可携携带、F03–F05 `not_run`。
  - 非目标：`isolation_pass=true`；F03–F05 实操；签名/客户安装；改 `contracts/`。
- 产品Gate/授权依据：docs/119 §2.1.2；README F02 下一优先；F01 merged @ `fb28947`。
- AC：
  - AC-01：隔离 portable OBS 30 启动；已有非本机 portable `obs64` 则拒绝。
  - AC-02：pipe 关闭且 shell `set_connection(False)` 后，`commit_grade_to_obs` → S1 `rejected`，`reason=disconnected`，无原生 submit。
  - AC-03：重连 pipe 但未 `set_target`/`set_signal` 重确认 → `rejected`，`reason=target_unconfirmed`（或等价未确认 reason）。
  - AC-04：重连并完成目标/信号重确认后 → `accepted`。
  - AC-05：`set_target(confirmed=False)` 后 commit 保持 `rejected` 直至再次确认。
  - AC-06：runbook 导出 F02 pass/fail + `event_log_ref`；F01 pass 自 `--f01-summary` 携带；F03–F05 `not_run`；`isolation_pass=false`。
  - AC-07：无 `contracts/` 改动；portable CI + 产品单测绿。
- 分支/Issue/PR：`codex/p7-isol-f02-disconnect-write-gate` · https://github.com/yxsj-tst/yx-color-workbench/pull/43 · tip `f8d3a69`；merge commit `dec2a59`
- 合并/发布授权：已合并 PR #43 → `main`（`dec2a59`，2026-12-05）；**不构成** `isolation_pass`；F03–F05 仍 not_run。
- 作者测试：
  - 构建：`powershell -NoProfile -File tools/build_cwb_grade_command_gpu_probe.ps1` → DLL SHA256 `C34E6F8339F18FB29C1F7370B90505396A9E23D50C41537C5CEA405B79DA9CD8`。
  - 案例机：`python tools/run_p7_isol_f02_disconnect_write_gate.py --run f02a1` → `f02=pass`（disconnect/reconnect/target_unconfirmed 各 phase 见 `phase-results.json`）；`isolation_pass=false`；证据 `docs/engineering/evidence/p7-isol-f02-f02a1/summary.json`、`events.json`（UTF-8 JSON 包装）。
  - 导出：`python tools/export_p7_isol_f02_result.py --summary docs/engineering/evidence/p7-isol-f02-f02a1/summary.json --f01-summary docs/engineering/evidence/p7-isol-f01-q41a1/summary.json --portable-ci-ok --windows-ci-ok` → `docs/engineering/evidence/P7-ISOL-F02-authorized-probe.json`（F01 pass 携带，F02 pass，F03–F05 not_run）。
  - 单测：`python -m unittest discover -s product/tests -p test_*.py` → **180** OK。
  - portable：`python -B tools/ci/run_checks.py --suite portable` → pass。
  - 限制：client/OBS revision 对齐仍依赖案例中 baseline 先 commit、重确认前不 bump；未签/未装；F03–F05/OBS33 未做。
- 独立review：`cursor-review.p7-isol-f02-path.r43`；reviewed tip `117a8d0`；`P7-ISOL-F02-PATH-independent-review.md`；evidence `P7-ISOL-F02-PATH-review.json`；decision=pass，open_findings=0。
- QA记录/版本/结论：独立 QA `cursor-qa.p7-isol-f02-path.q43`；tip `21711a3`；`P7-ISOL-F02-PATH-qa.md`；evidence `P7-ISOL-F02-PATH-qa.json`；decision=pass，`open_findings=0`；案例机独立复跑 `q43a1`（非仅读作者 `f02a1`）；审查 `P7-ISOL-F02-PATH-review.json` 未改。
- 未验证项与交接：F03–F05；OBS33；签名/F05；P2 真机