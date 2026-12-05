# P7-ISOL-F01-PATH QA

- 版本：QA 对象 tip `7f0afdfe1d78281023588eef4fa2b41bacc30d49`（`7f0afdfe`）；PR [#41](https://github.com/yxsj-tst/yx-color-workbench/pull/41) 分支 `codex/p7-isol-f01-grade-save-kill-path`；`origin/main...HEAD` diff 14 路径、**无 `contracts/`**。
- 环境：本机 Windows 10.0.26300；Python 3.12；portable OBS **30** 位于 `review/runtime-private`；`cwb-grade-command-gpu.dll` SHA256 `2F569AED0F681B5FAA61007DFD63453F2D00CFE5B35E988547D5CAC6E7AF555A`。QA 开始前无非测试 `obs64` 进程。
- 执行者/独立性：独立 QA。`implementation_context`=`cursor-author.p7-isol-f01-path`；review `cursor-review.p7-isol-f01-path.r41`；本 QA `cursor-qa.p7-isol-f01-path.q41`；`independence=independent`。不是作者，也不是独立 reviewer。未改 `product/` 代码，未 merge，未发 GitHub 评论。审查证据 `P7-ISOL-F01-PATH-review.json` 仍为 `decision=pass`、`open_findings=0`（SHA256 `78c02f88831a72250b86f2af8f64f1b3203ff082899c9edbd9de96e0f29e0108`），本记录不改该文件。

| AC | 前提/操作/预期 | 实际结果/证据 | pass/fail/not_run/blocked/not_applicable |
|---|---|---|---|
| AC-01 | 仅 `review/runtime-private` portable OBS 30 启动；已有非测试 `obs64` 则拒绝 | QA 前 `obs64` 未运行。`python tools/run_p7_isol_f01_grade_save_kill.py --run q41a1` exit 0；`summary.json` `obs_version=30.0.0`、`obs_exit_code=0`。脚本 gate 与 review 一致（`tools/run_p7_isol_f01_grade_save_kill.py` L35–51、L106–107）。 | pass |
| AC-02 | bind/confirm → 调 CDL/一级 → **运行时适配器** commit；证据含 `obs_version`、`binding_id`、`grade_state` hash、commit 结果 | `RuntimeWritePath` + `WorkbenchUiBridge`（`product/yx_cwb_ui/runtime_path.py`）；`p7-isol-f01-q41a1/summary.json`：`binding_id`、`grade_state_sha256`、`commit.outcome=accepted`；`write_gate=blocked`、`native_capture_ok=false` 诚实记录。 | pass |
| AC-03 | 杀工作台后 OBS 仍在；读回证明最后提交 | `workbench_killed=true`；`readback.pipe_ok`/`scene_ok`/`matches_commit=true`；`obs_exit_code=0`（`summary.json`）。 | pass |
| AC-04 | F01 诚实 pass/fail；`isolation_pass=false`；F02–F05 `not_run` | `f01_result=pass`，`isolation_pass=false`，`f02_f05=not_run`；导出后 `P7-ISOL-F01-authorized-probe.json` 顶层 `isolation_pass=false`，F01 pass、F02–F05 `not_run`；`release_sha=7f0afdfe…`（当前 tip）。 | pass |
| AC-05 | 无 `contracts/`；portable + 产品单测绿；claims 区分 runtime 连接与 commit 布线 | `git diff origin/main...HEAD -- contracts/` 空。`python -B tools/ci/run_checks.py --suite portable` pass（`P7-ISOL-F01-PATH-qa-portable-ci-run.txt`）。`product/tests` 全量 `test_*.py` → **178 OK**（`P7-ISOL-F01-PATH-qa-unittest-run.txt`）。注：字面命令 `discover -s product -q` 本机 **0 tests / exit 5**；有效门禁为 `product/tests`（与任务卡/审查一致）。`bridge.py`：`obs_connected_runtime` 仅 `RuntimeWritePath` 且 `connected` 时为 true；`obs_grade_commit_wired` 独立布线声明。 | pass |

- 必跑命令：
  - `git pull` tip `7f0afdfe1d78281023588eef4fa2b41bacc30d49`（含 review 提交 `7f0afdf`）。
  - `python -B -m unittest discover -s product -q`：0 tests，exit 5（见上）。
  - `python -B -m unittest discover -s product/tests -p test_*.py -q`：178 OK。
  - `python -B tools/ci/run_checks.py --suite portable`：pass。
  - `python tools/run_p7_isol_f01_grade_save_kill.py --run q41a1`：F01 pass（`P7-ISOL-F01-PATH-qa-f01-run.txt`）。
  - `python tools/export_p7_isol_f01_result.py --summary docs/engineering/evidence/p7-isol-f01-q41a1/summary.json --portable-ci-ok --windows-ci-ok`：更新 authorized-probe。
- 正常/异常/回归、兼容、恢复/隐私检查范围：本 QA 独立复跑案例机 F01 全流（非仅读作者 `f01a5`）。commit 仍映射 `awaiting_save_confirmation`；读回以 pipe+场景为准。kill 模型仍为脚本内占位进程 + 运行时 pipe，非完整 Qt 工作台二进制。
- 未测及原因/缺陷关联：F02–F05；OBS 33 F01；`--suite windows` CI；签名/客户安装；P2 真机。未将 `isolation_pass` 设为 true（任务禁止）。
- 失败：无。
- 当前结论与允许推进范围：**QA pass**（`open_findings=0`）。F01 案例机路径在本机复现通过；不构成顶层 `isolation_pass`、F02–F05 验收、合并或发布授权。
- 负责人验收/部署授权另行记录：未授权。