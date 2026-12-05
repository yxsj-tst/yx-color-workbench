# P7-ISOL-F04-PATH QA

- 版本：QA 对象 tip `e535a86bda16b94ced99f62d26120fc0750269d6`（`e535a86`）；PR [#47](https://github.com/yxsj-tst/yx-color-workbench/pull/47) 分支 `codex/p7-isol-f04-backup-restore`；`origin/main...HEAD` diff 14 路径、**无 `contracts/`**（含 review 文档，实现 tip 含 `4a9b2ab`/`af6cce1`）。
- 环境：本机 Windows 10.0.26300；Python 3.12；portable OBS **30** 位于 `review/runtime-private`；`cwb-grade-command-gpu.dll` SHA256 `2D538574EDF5AA20B67B417887AEB636AD43EBCBDEDA709FF01591857D4A8F4B`（与作者/q47a1 一致）。QA 开始前无非测试 `obs64` 进程。
- 执行者/独立性：独立 QA。`implementation_context`=`cursor-author.p7-isol-f04-path`；review `cursor-review.p7-isol-f04-path.r47`；本 QA `cursor-qa.p7-isol-f04-path.q47`；`independence=independent`。不是作者，也不是独立 reviewer。未改 `product/` 代码，未 merge，未改 GitHub 可见性。审查证据 `P7-ISOL-F04-PATH-review.json` 仍为 `decision=pass`、`open_findings=0`（SHA256 `e77aac62adfc6c444bb1542f8bf53f00efe05fe0292b3b76304a44f111a401c5`），本记录不改该文件。

| AC | 前提/操作/预期 | 实际结果/证据 | pass/fail/not_run/blocked/not_applicable |
|---|---|---|---|
| AC-01 | 仅 `review/runtime-private` portable OBS 30 启动；已有非测试 `obs64` 则拒绝 | QA 前 `obs64` 未运行。`python tools/run_p7_isol_f04_backup_restore_b01_b06.py --run q47a1` exit 0；`p7-isol-f04-q47a1/summary.json` `obs_version=30.0.0`、`obs_exit_code=0`。脚本 `_obs_running_from_host` gate 与 review 一致。 | pass |
| AC-02 | 种子 grade：`WorkbenchUiBridge` + `RuntimeWritePath` commit 接受 | `seed_grade.outcome=accepted`，`grade_hash=a7f437001da1d1ad188b5fee6b7bf5820a9ca69e9b3fc6273292bf71f929a250`（与作者 `f04a1` 同种子哈希；独立 `binding_id`）。 | pass |
| AC-03 | `build_delivery_backup` + `verify_delivery_backup` 双哈希一致 | `verify_dual_hash`：`dual_hash_ok=true`，`sidecar_matches_package=true`；QA 独立包 `backup_sha256=cb7c6021e0cdf8bb034a1341b6f35bc49149c69d8468d3cc1ada5e6afceb3968`（与作者 `f04a1` 包哈希不同属预期）。证据树 `backup.yxcb.sha256` UTF-8。 | pass |
| AC-04 | `RestoreSession` begin/commit 后 pipe + scene 读回与恢复 hash 一致 | `restore_begin` allowed；`restore_commit.status=committed`；`restore_readback`：`pipe_ok=true`、`scene_ok=true`；`restore-readback-pipe.json` known_receipt。诚实边界：`restore_apply_obs.outcome=skipped`/`restored_hash_matches_obs_seed`（单次原生 write budget）；与任务卡及 review 披露一致。 | pass |
| AC-05 | B01–B06 负例 `negative_codes` 非空且覆盖 required 集 | `negative_codes` 7 项：`device_mismatch`、`external_hash_mismatch`、`future_schema`、`integrity_mismatch`、`missing_required_resource`、`restore_point`、`streaming_or_recording`；`phase_checks.b01_b06_negatives=true`。 | pass |
| AC-06 | runbook 导出 F04 + F01–F03 携带；F05 `not_run`；`isolation_pass=false` | `f04_result=pass`，`isolation_pass=false`，`f05=not_run`。重导出 `P7-ISOL-F04-authorized-probe.json`：`release_sha=e535a86…`（与 QA tip 一致，修正作者 probe 旧 `45483cd`）；`run_summary.run_id=q47a1`；F01 pass（`p7-isol-f01-q41a1`）、F02 pass（`p7-isol-f02-q43a1`）、F03 pass（`p7-isol-f03-q45a1`）、F04 pass、F05 `not_run`；`customer_install_authorized=false`。 | pass |
| AC-07 | 无 `contracts/`；portable CI + 产品单测绿 | `git diff origin/main...HEAD -- contracts/` 空。`python -B tools/ci/run_checks.py --suite portable` pass（`P7-ISOL-F04-PATH-qa-portable-ci-run.txt`，UTF-8）。`product/tests` 全量 `test_*.py` → **183 OK**（`P7-ISOL-F04-PATH-qa-unittest-run.txt`）。 | pass |

- 必跑命令：
  - `git pull` tip `e535a86bda16b94ced99f62d26120fc0750269d6`（本地已与 `origin/codex/p7-isol-f04-backup-restore` 同步）。
  - `python -B -m unittest discover -s product/tests -p test_*.py -q`：183 OK。
  - `python -B tools/ci/run_checks.py --suite portable`：pass。
  - `python tools/run_p7_isol_f04_backup_restore_b01_b06.py --run q47a1`：F04 pass（`P7-ISOL-F04-PATH-qa-f04-run.txt`）。
  - `python tools/export_p7_isol_f04_result.py --summary docs/engineering/evidence/p7-isol-f04-q47a1/summary.json --f01-summary docs/engineering/evidence/p7-isol-f01-q41a1/summary.json --f02-summary docs/engineering/evidence/p7-isol-f02-q43a1/summary.json --f03-summary docs/engineering/evidence/p7-isol-f03-q45a1/summary.json --portable-ci-ok`（`P7-ISOL-F04-PATH-qa-export-run.txt`；未声明 `--windows-ci-ok`，见未测项）。
- 正常/异常/回归、兼容、恢复/隐私检查范围：本 QA **独立复跑**案例机 F04 全相位（`q47a1`，非仅读作者 `f04a1`）。相位表、种子 grade 哈希、负例码集与 review 走读一致；独立 run 产生新 `binding_id` 与 `backup_sha256`。
- 未测及原因/缺陷关联：F05；OBS 33；`--suite windows` CI（export 未设 `windows_ci_ok`）；签名/客户安装；P2 真机。完整 `.yxcb` 仍在 `review/runtime-private/p7-isol-f04-q47a1/backup.yxcb`（Git 忽略）。未将 `isolation_pass` 设为 true（任务禁止）。
- 失败：无。
- 当前结论与允许推进范围：**QA pass**（`open_findings=0`）。F04 客户备份/恢复 B01–B06 在本机复现通过；不构成顶层 `isolation_pass`、F05 验收、合并或发布授权。
- 负责人验收/部署授权另行记录：未授权。