# P2-REF-SLOG3-INPUT-CHAIN-01 QA

- 版本：QA 对象 tip `f825a7f4412f8a9e054d0b83285e7e85b61860d2`（`f825a7f`；含本 QA 提交；实现+review 基线 `49662b8`）；PR [#64](https://github.com/yxsj-tst/yx-color-workbench/pull/64) 分支 `codex/p2-ref-slog3-input-chain-01`；`origin/main...49662b8` diff **无 `contracts/`**。
- 环境：本机 Windows 10.0.26300；Python 3.12。G0 合成 CPU reference；无 OBS / GPU / 设备。
- 执行者/独立性：独立 QA。`implementation_context`=`cursor-author.p2-ref-slog3-input-chain-01`（与审查包一致）；review `cursor-review.p2-ref-slog3-input-chain-01.r64`；本 QA `cursor-qa.p2-ref-slog3-input-chain-01.q64`；`independence=independent`。不是作者，也不是独立 reviewer。未改 `product/` 实现，未 merge，未 attest，未发 GitHub PR 评论，未改 `P2-REF-SLOG3-INPUT-CHAIN-01-review.json`（SHA256 `9b48cf03a22a9c51687f73efcef4332fc6d78ec469d423b3de03ef8519b01834`，与本 QA 开始前一致）。审查证据仍为 `decision=pass`、`open_findings=0`。

| AC | 前提/操作/预期 | 实际结果/证据 | pass/fail/not_run/blocked/not_applicable |
|---|---|---|---|
| AC-01 | `slog3-input-chain/v0.1`；归一化 S-Log3 浮点；`run_slog3_input_chain_v01` 只调 `normalize_slog3_v01` 与 `load_to_working_matrix`/`apply_primary_matrix`；默认 `S-Gamut3-D65`，可选 `S-Gamut3.Cine-D65` | 走读 `tools/slog3_input_chain.py` L11 `POLICY_ID`、L42-64 `run_slog3_input_chain_v01` 仅 `normalize_slog3_v01` + `load_to_working_matrix` + `apply_primary_matrix`；默认/可选 primary；`product/tests/test_slog3_input_chain.py` 经 unittest 覆盖 | pass |
| AC-02 | 固定 JSON：published 黑/18% 灰/白、clip>1 混合码、S-Gamut3.Cine 灰 + 1 非法负值；双精度中间量；传播 `clipped_flag` | `tests/reference/slog3-input-chain-v0.1.json` 6 向量 + `invalid_vectors` 负通道；QA `python -B tools/verify_slog3_input_chain.py` → 6/6、`invalid_chain_input_rejections=1`、`max_abs_error=0`（`P2-REF-SLOG3-INPUT-CHAIN-01-qa-verify-run.txt`） | pass |
| AC-03 | `checks.json` portable validator；`product/tests` 绿；`docs/04`/`docs/05`/README 诚实；stage-trace 登记 `slog3_input_chain` 与 executable path；无 `contracts/` | `tools/ci/checks.json` 含 `verify_slog3_input_chain.py`；作者四份 `author-*-run.txt` 无 `FF FE`（UTF-8）；`python -m unittest discover -s product/tests -p test_*.py` → **287** OK（`P2-REF-SLOG3-INPUT-CHAIN-01-qa-unittest-run.txt`）；`python -B tools/ci/run_checks.py --suite portable` pass（`P2-REF-SLOG3-INPUT-CHAIN-01-qa-portable-ci-run.txt`，`OBS_runtime_device_delivery=not_run`）；`python -B tools/verify_stage_trace.py` → **19** stages、**17** edges、**13** paths（`P2-REF-SLOG3-INPUT-CHAIN-01-qa-stage-trace-verify-run.txt`）；README/`docs/04` L38/`docs/05` L43 不声称 P2 Gate/`isolation_pass`/相机 HDMI/OBS/F05；`git diff origin/main...49662b8 -- contracts/` 空 | pass |
| AC-04 | verifier 末行 `stage_status=synthetic_cpu_slog3_input_chain_not_camera_hdmi_not_p2_gate`；JSON `status` 同语义 | 走读 `slog3-input-chain-v0.1.json` `status` 与 `honesty`（`p2_gate`/`isolation_pass`/`hardware_chain` false）；QA verify 末行 `stage_status=synthetic_cpu_slog3_input_chain_not_camera_hdmi_not_p2_gate`；`stage-trace-v0.1.json` 含 `slog3_input_chain` 与 `slog3_input_chain_executable` | pass |

- 必跑命令：
  - `git pull` tip `49662b8ed905af80da2cd0880dd69e2abad1c761`（实现+review 基线）。
  - `python -B tools/verify_slog3_input_chain.py` → 6/6，`invalid_chain_input_rejections=1`，`max_abs_error=0`。
  - `python -m unittest discover -s product/tests -p test_*.py` → **287** OK。
  - `python -B tools/ci/run_checks.py --suite portable`：pass（`OBS_runtime_device_delivery=not_run`）。
  - `python -B tools/verify_stage_trace.py` → 19 stages，17 edges，13 paths。
- 正常/异常/回归、兼容、恢复/隐私检查范围：本 QA **独立复跑** verifier、portable CI、`product/tests` 与 stage-trace；并对 AC-01/AC-04 做实现与 JSON 走读。未声称相机/HDMI/OBS 真链、`isolation_pass`、P2 Gate 全项或 F05。
- 未测及原因/缺陷关联：`--suite windows` / native CI；GitHub Actions 单独核对；相机/HDMI/OBS 硬件；整数 S-Log3 码经 range-expand 的整链（本链起点为已归一化浮点，stage-trace 已标明）。
- 失败：无。
- Gate JSON：`docs/engineering/evidence/P2-REF-SLOG3-INPUT-CHAIN-01-qa.json` 仅含 assessment 键集合；运行日志见 `P2-REF-SLOG3-INPUT-CHAIN-01-qa-*-run.txt`（UTF-8，非 UTF-16）。
- 当前结论与允许推进范围：**QA pass**（`open_findings=0`）。合成 CPU S-Log3→工作域可执行输入链 reference 在本机命令与 AC 走读通过；**不**构成 P2 Gate 关闭、硬件链路签收、`isolation_pass`、F05、合并或发布授权。
- 负责人验收/部署授权另行记录：未授权。