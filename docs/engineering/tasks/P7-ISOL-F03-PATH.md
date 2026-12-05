# P7-ISOL-F03-PATH 案例机 F03 预览 F04 语义

状态：merged（PR #45 → `main` @ `034e9e6`，2026-12-05）

- 用户/问题与可观察目标：在本机案例机上证明 docs/119 §2.1.3（A2 F03）：经 `WorkbenchUiBridge` + `UiPreviewSession`/S4 观察无帧/心跳超时/重连/关闭语义；OBS 侧 grade 不因预览重连或关闭而复位；预览关闭不得触发原生 grade submit。
- 范围与非目标：
  - 范围：OBS **30** portable；产品桥接预览生命周期四步；`RuntimeWritePath` baseline commit 锚定 grade hash；A2 runbook F03 诚实 pass/fail；`isolation_pass=false`；F01+F02 证据自 summary 携带、F04–F05 `not_run`。
  - 非目标：`isolation_pass=true`；F04–F05 实操；签名/客户安装；改 `contracts/`；OBS 33。
- 产品Gate/授权依据：docs/119 §2.1.3；README 下一优先 F03；F02 merged @ `dec2a59`。
- AC：
  - AC-01：隔离 portable OBS 30 启动；已有非本机 portable `obs64` 则拒绝。
  - AC-02：`open_preview_session(with_frame=False)` → `unavailable`/`no_frame`；证据含 `preview_mode`、`capture_id_or_reason`。
  - AC-03：live 会话被动超时 → `unavailable`/`heartbeat_timeout`（旧帧不得标 live）。
  - AC-04：`reconnect_preview_session` → 新 `session_token`；客户端与 OBS 侧 grade content_hash 相对 baseline 不变。
  - AC-05：`close_preview_session` → `unbound`；grade hash 不变；事件日志 `updates` 计数相对 close 前不增（无预览关闭触发的原生写）。
  - AC-06：runbook 导出 F03 pass/fail + F01/F02 携带；F04–F05 `not_run`；`isolation_pass=false`。
  - AC-07：无 `contracts/` 改动；portable CI + 产品单测绿。
- 分支/Issue/PR：`codex/p7-isol-f03-preview-lifecycle` · https://github.com/yxsj-tst/yx-color-workbench/pull/45 · tip `20a0c7c`；merge commit `034e9e6`
- 合并/发布授权：已合并 PR #45 → `main`（`034e9e6`，2026-12-05）；**不构成** `isolation_pass`；F04–F05 仍 not_run。
- 作者测试：
  - 构建：`powershell -NoProfile -File tools/build_cwb_grade_command_gpu_probe.ps1` → DLL SHA256 `2D538574EDF5AA20B67B417887AEB636AD43EBCBDEDA709FF01591857D4A8F4B`。
  - 案例机：`python tools/run_p7_isol_f03_preview_lifecycle.py --run f03a1` → `f03=pass`（no_frame/heartbeat_timeout/reconnect_token/close_unbound 各 phase 见 `phase-results.json`）；`isolation_pass=false`；证据 `docs/engineering/evidence/p7-isol-f03-f03a1/summary.json`、`events.json`（UTF-8）。
  - 导出：`python tools/export_p7_isol_f03_result.py --summary docs/engineering/evidence/p7-isol-f03-f03a1/summary.json --f01-summary docs/engineering/evidence/p7-isol-f01-q41a1/summary.json --f02-summary docs/engineering/evidence/p7-isol-f02-q43a1/summary.json --portable-ci-ok --windows-ci-ok` → `docs/engineering/evidence/P7-ISOL-F03-authorized-probe.json`（F01+F02 pass 携带，F03 pass，F04–F05 not_run）。
  - 单测：`python -m unittest discover -s product/tests -p test_*.py` → **180** OK。
  - portable：`python -B tools/ci/run_checks.py --suite portable` → pass。
  - 限制：OBS grade 稳定性以 baseline commit `state_hash` + 事件 `updates` 计数代理（单 pipe 会话不重开 query）；未签/未装；F04–F05/OBS33 未做。
- 独立review：`cursor-review.p7-isol-f03-path.r45`；reviewed tip `d66b3e4`；`P7-ISOL-F03-PATH-independent-review.md`；evidence `P7-ISOL-F03-PATH-review.json`；decision=pass，open_findings=0。
- QA记录/版本/结论：独立 QA `cursor-qa.p7-isol-f03-path.q45`；tip `635975e`；`P7-ISOL-F03-PATH-qa.md`；evidence `P7-ISOL-F03-PATH-qa.json`；decision=pass，`open_findings=0`；案例机独立复跑 `q45a1`（非仅读作者 `f03a1`）；probe 重导出自 `q45a1` + F01/F02 summary；审查 `P7-ISOL-F03-PATH-review.json` 未改。
- 未验证项与交接：F04–F05；OBS33；签名/F05；P2 真机