# P2-REF-SLOG2-INPUT-CHAIN-01 QA

- 版本：QA 对象 tip `a83de50ede3918b03289caf30d6bc0b7e49e4a5b`（`a83de50`；含独立 review `r65` pass 提交）；PR [#65](https://github.com/yxsj-tst/yx-color-workbench/pull/65) 分支 `codex/p2-ref-slog2-input-chain-01`；`origin/main...HEAD` diff **无 `contracts/`**。
- 环境：本机 Windows 10.0.26300；Python 3.12。G0 合成 CPU reference；无 OBS / GPU / 设备。
- 执行者/独立性：独立 QA。`implementation_context`=`cursor-author.p2-ref-slog2-input-chain-01`（与审查包一致）；review `cursor-review.p2-ref-slog2-input-chain-01.r65`；本 QA `cursor-qa.p2-ref-slog2-input-chain-01.q65`；`independence=independent`。不是作者，也不是独立 reviewer。未改 `product/` 实现，未 merge，未 attest，未改 `P2-REF-SLOG2-INPUT-CHAIN-01-review.json`（SHA256 `98bd5e04cc64894383c5ea40e8341f8b6962f86dbe498a1b6125b321c92418ca`，与本 QA 开始前一致）。审查证据仍为 `decision=pass`、`open_findings=0`。

| AC | 前提/操作/预期 | 实际结果/证据 | pass/fail/not_run/blocked/not_applicable |
|---|---|---|---|
| AC-01 | `slog2-input-chain/v0.1`；归一化 S-Log2 浮点；`run_slog2_input_chain_v01` 仅调 `normalize_slog2_v01` 与 `load_to_working_matrix`/`apply_primary_matrix`；默认 `S-Gamut3-D65`，可选 `S-Gamut3.Cine-D65` | 走读 `tools/slog2_input_chain.py` L11 `POLICY_ID`、L42-64 `run_slog2_input_chain_v01` 编排与 `clipped_flag` 传播；`product/tests/test_slog2_input_chain.py` 覆盖 18% 灰、clip、Cine 空间、未知 primary、固定向量重放、非法负值与 slog2-normalize 一致 | pass |
| AC-02 | 固定 JSON：published 黑/18% 灰/白、clip>1 彩色、S-Gamut3.Cine 18% 灰；非法负值拒绝；传播 `clipped_flag` | `tests/reference/slog2-input-chain-v0.1.json` **6** 向量 + **1** 条 `invalid_vectors`（负通道）；QA `python -B tools/verify_slog2_input_chain.py` → 6/6、`invalid_chain_input_rejections=1`、`max_abs_error=0`（`P2-REF-SLOG2-INPUT-CHAIN-01-qa-verify-run.txt`，UTF-8） | pass |
| AC-03 | portable CI 含 verifier；`product/tests` 绿；诚实文档；stage-trace 登记；无 `contracts/` | `tools/ci/checks.json` 含 `verify_slog2_input_chain.py`；四份 `P2-REF-SLOG2-INPUT-CHAIN-01-author-*-run.txt` 首字节无 `FF FE`（UTF-8 抽检）；`python -B -m unittest discover -s product/tests -p test_*.py -q` → **293** OK（`P2-REF-SLOG2-INPUT-CHAIN-01-qa-unittest-run.txt`）；`python -B tools/ci/run_checks.py --suite portable` pass（`P2-REF-SLOG2-INPUT-CHAIN-01-qa-portable-ci-run.txt`，`OBS_runtime_device_delivery=not_run`）；`python -B tools/verify_stage_trace.py` → **20** stages、**17** edges、**14** paths（`P2-REF-SLOG2-INPUT-CHAIN-01-qa-stage-trace-verify-run.txt`）；README L142/`docs/04` L39/`docs/05` L43 不声称 P2 Gate/`isolation_pass`/相机 HDMI/OBS/F05；`git diff origin/main...HEAD -- contracts/` 空（`P2-REF-SLOG2-INPUT-CHAIN-01-qa-contracts-diff-run.txt`） | pass |
| AC-04 | JSON `status` 与 verifier 末行 `stage_status` 同为 `synthetic_cpu_slog2_input_chain_not_camera_hdmi_not_p2_gate` | 走读 `slog2-input-chain-v0.1.json` `status` 与 `honesty`（`p2_gate`/`hardware_chain`/`isolation_pass` 均为 false）；QA verify 末行 `stage_status=synthetic_cpu_slog2_input_chain_not_camera_hdmi_not_p2_gate`；`stage-trace-v0.1.json` 含 `slog2_input_chain` 与 `slog2_input_chain_executable` | pass |

- 必跑命令：
  - `git pull` tip `a83de50ede3918b03289caf30d6bc0b7e49e4a5b`。
  - `python -B tools/verify_slog2_input_chain.py` → 6/6，`invalid_chain_input_rejections=1`，`max_abs_error=0`。
  - `python -B -m unittest discover -s product/tests -p test_*.py -q` → **293** OK。
  - `python -B tools/ci/run_checks.py --suite portable`：pass（`OBS_runtime_device_delivery=not_run`）。
  - `python -B tools/verify_stage_trace.py` → 20 stages，17 edges，14 paths。
- 正常/异常/回归、兼容、恢复/隐私检查范围：本 QA **独立复跑** verifier、portable CI、`product/tests` 与 stage-trace；并对 AC-01/AC-04 做实现与 JSON 走读。未声称相机/HDMI/OBS、`isolation_pass`、P2 Gate 全项或 F05。
- 未测及原因/缺陷关联：`--suite windows` / native CI；GitHub Actions 单独核对；相机/OBS/HDMI 硬件；P2 Gate 全项。
- 失败：无。
- Gate JSON：`docs/engineering/evidence/P2-REF-SLOG2-INPUT-CHAIN-01-qa.json` 仅含 assessment 键集合；运行日志见 `P2-REF-SLOG2-INPUT-CHAIN-01-qa-*-run.txt`（UTF-8，非 UTF-16）。
- 当前结论与允许推进范围：**QA pass**（`open_findings=0`）。合成 CPU S-Log2→工作域可执行输入链 reference 在本机命令与 AC 走读通过；**不**构成 P2 Gate 关闭、硬件链路签收、`isolation_pass`、F05、合并或发布授权。
- 负责人验收/部署授权另行记录：未授权。