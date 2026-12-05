# P7-ISOL-F01-PATH 案例机 F01 grade→save→kill 路径

状态：merged（PR #41 → `main` @ `fb28947`，2026-12-05）

- 用户/问题与可观察目标：在本机案例机上打通 docs/119 §2.1.1（A2 F01）的**产品路径**：选定目标 → 确认信号 → 调节 CDL/一级 → 运行时提交 → 杀工作台进程 → OBS 保持最后提交。UI-S7/S8 只证明共享纹理，不构成 F01。
- 范围与非目标：
  - 范围：OBS **30** portable 案例机；运行时 commit 适配（非仅 in-process `UiWritePath`）；kill workbench；读回证明最后提交；诚实记录 F01 `pass`/`fail`；摘要保持 `isolation_pass=false`，F02–F05 `not_run`。
  - 非目标：`isolation_pass=true`；关闭 F02–F05；OBS 33（另刀）；签名/客户机安装；改 `contracts/`；把 UI-S7/S8 写成 isolation。
- 产品Gate/授权依据：docs/119 §2.1.1；2026-12-05 案例机范围（PR #39）；README 下一优先隔离边界。
- AC：
  - AC-01：隔离 portable OBS 30 启动（`review/runtime-private`）；若已有非测试 `obs64` 则拒绝。
  - AC-02：脚本流：bind/confirm → 调 CDL/一级 → **经运行时适配器** save/commit（非仅 in-process）；证据含 `obs_version`、`binding_id`、`grade_state` content_hash、commit 结果。
  - AC-03：杀工作台进程后 OBS 仍在；读回证明最后提交持久。
  - AC-04：A2 runbook 记录 F01 为诚实 `pass`/`fail`；顶层 `isolation_pass=false`；F02–F05 仍 `not_run`。
  - AC-05：无 `contracts/` 改动；portable + product unittest 绿；claims 区分 `obs_grade_commit_wired` 与 `obs_connected_runtime`。
- 分支/Issue/PR：`codex/p7-isol-f01-grade-save-kill-path` · https://github.com/yxsj-tst/yx-color-workbench/pull/41 · tip `6a63788`；merge commit `fb28947`
- 作者测试：
  - 构建：`powershell -NoProfile -File tools/build_cwb_grade_command_gpu_probe.ps1` → `cwb-grade-command-gpu.dll` SHA256 `2F569AED0F681B5FAA61007DFD63453F2D00CFE5B35E988547D5CAC6E7AF555A`。
  - 案例机：`python tools/run_p7_isol_f01_grade_save_kill.py --run f01a5` → `f01=pass`，`readback=True`，`isolation_pass=false`；证据 `docs/engineering/evidence/p7-isol-f01-f01a5/summary.json`。
  - 导出：`docs/engineering/evidence/P7-ISOL-F01-authorized-probe.json`（F01 pass，F02–F05 not_run，`isolation_pass=false`）。
  - 单测：`python -m unittest discover -s product/tests -p test_*.py` → 178 tests OK。
  - 限制：案例机 quarantine 其他 C02 GPU 探针 DLL；GPU `capture_ok` 未钉；OBS33/F02–F05 未做。
- 独立review：`cursor-review.p7-isol-f01-path.r41`；reviewed tip `931db39`；decision=pass，open_findings=0。
- QA记录/版本/结论：`cursor-qa.p7-isol-f01-path.q41`；案例机复跑 `q41a1`；decision=pass，open_findings=0。
- 合并/发布授权：已合并 PR #41 → `main`（`fb28947`，2026-12-05）；**不构成** `isolation_pass`；F02–F05 仍 not_run。
- 未验证项与交接：F02–F05；OBS 33 F01；签名/F05 安装；P2 真机。
